# Choosing a Small Change Point and Identifying Behaviors to Protect

Applying Test-Driven Development (TDD) to an existing codebase is often harder than starting with a new component. Code may lack tests, multiple responsibilities may live in the same class, dependencies may be instantiated directly, and business rules may only be understood through actual behavior. If too many things change at once, it becomes hard for the team to tell whether a new failure comes from the requirement, a refactoring, or an old behavior being accidentally altered.

A safe approach is to pick a small change point, identify the observable behavior that needs to be preserved, and add tests before modifying the implementation. For behavior lacking documentation or tests, characterization tests can be used to record how the system currently operates. Once it is clear what is right according to the business, those tests become a safety net for subsequent changes.

The goal is not to test every line of code before doing work. The goal is to find a slice small enough to understand, observe, and verify independently, then expand step by step.

## 1. Survey the Codebase Before Choosing a Change Point

Before editing, understand the path of the behavior that needs to change. Start from the requirement or reported bug, and trace through the entry point, main calls, and where observable effects are produced.

A quick survey should answer these questions:

- Through which API, controller, command, or job does the user or caller trigger the behavior?
- Which component holds the business decision that needs to change?
- Which objects or classes does data pass through before producing a result?
- Does the behavior read a database, make HTTP calls, send messages, read time, or access files?
- What existing tests cover this flow? Do they run fast or require starting heavy infrastructure?
- What other components call this API or depend on this result?
- Is there any legacy behavior that users rely on even though it is undocumented?

Prioritize reading directly related callers and tests. You do not need to read the entire repository to change a small branch. Search by API name, route, event, or error message, then follow the call paths just enough to understand inputs, outputs, and side effects.

### Mapping the Behavior Briefly

Document the flow at a level useful for the change:

```text
Request / Event
      |
      v
Entry point (controller / handler)
      |
      v
Business rule to change
      |
      +------> Repository / database
      |
      +------> External service
      |
      v
Response / state / events
```

The diagram does not need to describe every class. It only needs to clarify where behavior decisions are made, dependencies that may cause side effects, and outputs that tests can observe.

## 2. Choose a Small Change Point with Clear Boundaries

A good change point typically has inputs, actions, and outputs clear enough to test. Prefer a single business rule or branch instead of starting by rewriting an entire class or module.

For example, a requirement to "support free shipping for orders reaching a threshold" can be broken down into:

1. Locate where shipping fees are currently calculated.
2. Record existing behavior for orders below the threshold and across shipping methods.
3. Confirm the threshold, currency unit, and free-shipping conditions with the business.
4. Add a test for an order reaching the threshold.
5. Modify only the fee calculation branch.
6. Rerun tests for adjacent cases.

That is a small slice: one rule, one decision point, and one set of observable outcomes. Changes like swapping frameworks, changing database schemas, restructuring modules, and adding multiple promotion types should not be bundled into the same slice unless necessary.

### Signs a Change Point Is Too Large

- Many unrelated classes must be modified to finish a small requirement.
- Tests must set up multiple external systems just to verify one rule.
- The change cannot be described in a single sentence about behavior.
- When a test fails, there are too many possible places where the cause could lie.
- One pull request simultaneously changes behavior, architecture, and storage technology.

When you see these signs, split the work into smaller slices. A small preparatory step may be needed to create a test seam, but that step should also have its own goal and separate verification.

## 3. Identify Which Behaviors to Protect

Before writing tests, distinguish three categories of behavior:

1. **Behavior confirmed as correct:** must continue working after the change.
2. **Behavior currently occurring, but unclear whether right or wrong:** needs investigation or confirmation from the business owner before turning it into a contract.
3. **New behavior or behavior to fix:** needs tests expressing the desired outcome; these tests may be Red before implementation.

Not every current behavior should be preserved. The codebase may contain long-standing bugs. Recording a bug as expected behavior without checking locks in the defect and makes fixing it properly harder.

Write behaviors from the caller's or user's perspective:

- For valid inputs, what result or state is returned?
- For invalid inputs, how is the operation rejected?
- When a dependency is unavailable, how does the system respond or recover?
- What side effects must occur exactly once, such as saving an order or emitting an event?
- What side effects must never happen when a condition is not met?

A good descriptive statement might be: "When an order has a value of 500,000 VND or more, standard shipping fee is 0; orders below the threshold still use the current rate schedule." This statement specifies both the new condition and the old behavior to keep.

## 4. Use Characterization Tests to Record Existing Behavior

A characterization test is written to capture the observable behavior of an existing component, especially when a complete specification is missing. Tests help establish a baseline before making changes.

For example, a legacy fee calculator currently behaves as follows:

```java
import java.math.BigDecimal;

final class LegacyShippingFee {
    BigDecimal calculate(BigDecimal subtotal, boolean express) {
        if (subtotal.compareTo(new BigDecimal("500000")) >= 0) {
            return BigDecimal.ZERO;
        }
        return express
            ? new BigDecimal("40000")
            : new BigDecimal("20000");
    }
}
```

Before adding a new rule, you can record the existing cases:

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyShippingFeeTest {
    private final LegacyShippingFee fee = new LegacyShippingFee();

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(new BigDecimal("20000"),
            fee.calculate(new BigDecimal("100000"), false));
    }

    @Test
    void chargesExpressFeeBelowThreshold() {
        assertEquals(new BigDecimal("40000"),
            fee.calculate(new BigDecimal("100000"), true));
    }

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(BigDecimal.ZERO,
            fee.calculate(new BigDecimal("500000"), false));
    }
}
```

These tests freeze three observed behaviors: standard fee below threshold, express fee below threshold, and waived fee at threshold. Before treating them as a contract, confirm with the business that these are the right behaviors. If an existing case turns out to be a bug, do not preserve the bug just to keep tests green; record the decision to fix it and write a test for the desired behavior.

### How Do Characterization Tests Differ from Regression Tests?

- A characterization test describes what the current code actually does, often used when understanding or documentation is lacking.
- A regression test protects a confirmed behavior, especially one that was previously buggy or risks being broken.
- A test for a new requirement describes the desired outcome that must be achieved; before implementation, this test usually fails.

A characterization test can become a regression test once the behavior is confirmed as correct and the team decides to protect it long-term.

## 5. Do Not Turn Every Current Behavior into a Specification

A test can pass while still recording undesirable behavior. For instance, the system might currently waive shipping for a 499,999 VND order due to mistakenly using `subtotal >= 499999`. If the official requirement specifies a 500,000 VND threshold, writing a characterization test for 499,999 and keeping the free result will protect the bug.

When the current state and requirement differ:

1. Record the actual behavior with a temporary test or reproduction evidence.
2. Verify the expected behavior with the business owner, documentation, or an approved decision.
3. Write a test for the expected behavior, accepting a Red test if the current code is wrong.
4. Keep other tests to protect the unchanged behavior.
5. Fix the code and verify both the new test and regression tests pass.

If you cannot determine the expected behavior yet, record the question instead of picking a result yourself. A test should not turn guesswork into a long-term contract.

## 6. Write Tests from the Outside In

With legacy code, start from the public API or entry point that callers actually use. Tests should verify what callers observe rather than private internal structure.

A useful sequence:

1. Create realistic inputs.
2. Call the public API or handler at an appropriate boundary.
3. Check the return value, state, saved data, or emitted events.
4. Verify interactions with dependencies only when that interaction is part of the contract.

For example, if `LegacyShippingFee` is called from `CheckoutService`, a unit test for the policy can check the formula directly; a test for the use case can verify the total amount and fee put into the order. There is no need to test a private method `getFreeShippingFlag()` if the business outcome is already clearly expressed.

### When the Public API Is Too Hard to Use in Tests

Sometimes a constructor requires a database connection or framework startup. That is a sign the component mixes logic with infrastructure. You can create a small seam:

- Pass a repository or client through the constructor.
- Supply time via `Clock`.
- Extract pure calculations into a policy or function that can be called directly.
- Wrap hard-to-replace static APIs with a small adapter.

You do not need to redesign the entire application. Create just enough substitution points to test the behavior being changed, then evaluate further once protective tests are in place.

## 7. Isolate Dependencies While Keeping Tests Meaningful

If the change point calls a repository, payment gateway, or HTTP service, use test doubles to control responses and observe side effects. Choose the kind of double based on the goal:

- Stub returns predefined data to test a branch.
- Fake provides a small working implementation, such as an in-memory repository.
- Mock or spy records interactions when that call is part of the contract.

For example, a use case test that only needs to verify the shipping fee is calculated and saved with the order can use a fake repository. No real database needs to be started for the calculation. If the change involves SQL, transactions, or mappings, add a separate integration test for that adapter.

Avoid mocking every internal method. A test with too many expectations about call order can fail during refactoring even when user behavior has not changed. Prefer checking meaningful outputs and state.

## 8. Establish a Baseline Before Editing

Once you have one or a few representative tests, run them against the current code and record the results. If the existing suite is not green, classify the failures before starting:

- Pre-existing failure from before the change.
- Environment or test configuration error.
- Flaky or order-dependent test.
- New test describing unimplemented behavior.

A baseline helps separate regressions caused by the current change from pre-existing errors. Do not blame every red test after a commit on the recent edit without knowing the initial status.

If the entire suite cannot run quickly, select the relevant test group first, then run a broader scope at an appropriate time. Record the run command and test group in the pull request or work log if team process requires it.

## 9. Split Changes into Verifiable Small Slices

A requirement often has several rules. Splitting by observable behavior gives each TDD cycle a single focus.

Example of adding threshold-based free shipping:

| Slice | Test needed | Minimal change |
|---|---|---|
| 1. Preserve current rates | Standard and express fees below threshold | No logic change yet; record baseline |
| 2. Free at threshold | Order at exact threshold has fee 0 | Add threshold condition |
| 3. Preserve below-threshold behavior | Order just below threshold still uses rate table | Adjust boundary if needed |
| 4. Check boundary values | 0, negative, or null values per contract | Add validation if required |
| 5. Integrate into order | Total and fee saved correctly | Update relevant use case or adapter |

Each slice should have a test that fails for the right reason, a small change to reach Green, and a regression test run. When a slice requires modifying too many components, consider creating a seam or splitting further.

## 10. Protect Adjacent Behaviors and Edge Cases

A change in a condition can alter an adjacent branch. If you change a threshold from 500,000 down to 400,000, a test for a 100,000 order still passes, whereas a test at 450,000 will detect that the free-shipping range changed.

For a numeric threshold, it is usually good to test:

- Value just below the threshold.
- Value exactly at the threshold.
- Value just above the threshold.

For state, check initial state, valid transitions, and rejected transitions. For lists, check empty, single-element, multi-element, and duplicates if the business cares. For time, check before, exactly at, and after the timestamp.

You do not need to test every possible combination. Pick representative values for branches, boundaries, and the risk of the change.

## 11. Use JUnit 5 to Record Existing and New Behavior

For cases sharing the same structure, `@ParameterizedTest` avoids duplication while still displaying each value in the report:

```java
import java.math.BigDecimal;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingThresholdTest {
    private final LegacyShippingFee fee = new LegacyShippingFee();

    @ParameterizedTest
    @CsvSource({
        "499999, 20000",
        "500000, 0",
        "500001, 0"
    })
    void protectsStandardShippingBehaviorAtThreshold(
            String subtotal, String expectedFee) {
        assertEquals(new BigDecimal(expectedFee),
            fee.calculate(new BigDecimal(subtotal), false));
    }
}
```

The parameterized test above describes current behavior around the threshold. Before keeping it long-term, confirm the business policy. If 499,999 is currently free due to a bug, write a test expecting 20,000 and let it fail until fixed properly.

For new behavior, add a test named something like `waivesStandardShippingForEligibleMemberOrder`. The Arrange section creates a below-threshold order and an eligible member customer; Act calls the public fee-calculation API; Assert verifies the fee is 0. If the current API does not yet accept member information, decide the desired signature from the caller's perspective, create the minimal signature so the test compiles, and run the test to confirm the missing behavior. Do not leave a comment-only or assertion-less test method in the suite, as it protects no behavior.

## 12. When Legacy Code Has No Test Seam

Some legacy classes instantiate dependencies directly inside:

```java
class LegacyOrderService {
    Order submit(OrderRequest request) {
        var repository = new JdbcOrderRepository(Database.connect());
        var now = System.currentTimeMillis();
        // Validate, calculate, and save the order in the same method.
        return repository.save(map(request, now));
    }
}
```

Testing this method directly may force connecting to a real database and depending on the current time. Do not immediately rewrite the whole class. You can proceed in steps:

1. Identify the public behavior to protect with a small integration test if no seam exists yet.
2. Extract pure calculation or mapping logic into a directly callable method/class.
3. Pass the repository and `Clock` through a constructor or a factory at instantiation time.
4. Keep the caller's API stable in the first change if possible.
5. Add unit tests for the extracted logic and keep integration tests for persistence.

This is how you introduce test seams step by step. A seam should serve a concrete need, not become a reason to erect extra interfaces without real boundaries.

## 13. Be Careful with Snapshots and Golden Masters

When a system returns large structures or complex formats, snapshot/golden master tests can record current output and compare it on future runs. This is helpful when the structure is not yet fully understood, such as report output or legacy formats.

However, snapshots can lock in details that are not part of the contract:

- Timestamps that change over time.
- Random IDs or unstable ordering.
- Internal metadata that does not affect users.
- Whitespace or insignificant property ordering.
- Sensitive data accidentally written into a snapshot file.

Before accepting a snapshot, normalize unstable values, strip sensitive data, and inspect the diff visually. For important business rules, specific assertions usually explain intent better than a large snapshot file.

## 14. When Should You Refactor First and When Should You Write Tests First?

Prefer writing tests at an existing boundary before changing structure if you can safely invoke and observe the behavior. If tests cannot be created because dependencies are hardcoded, a small refactoring step to introduce a seam may be needed first.

A practical sequence:

1. Find an existing API that can be called without changing production code.
2. If one exists, write characterization tests and verify the baseline.
3. If not, create the smallest seam to observe behavior or substitute dependencies.
4. Verify the seam with an appropriate test or existing integration tests.
5. Write tests for the new behavior.
6. Change logic step by step and rerun the protective tests.

When refactoring before testing, keep structural changes small and do not add multiple business rules at the same time. If possible, separate commits: one commit to create the seam, one commit to add tests, and one commit to change behavior. That helps reviewers tell which change merely reorganizes structure and which changes outputs.

## 15. Practical Workflow for a Change in an Existing Codebase

You can use the following workflow for each requirement:

1. **Read the requirement and callers:** identify entry points, decision components, and observable results.
2. **Choose a small slice:** describe the behavior in one sentence and limit the scope of files/components to change.
3. **Make a test list:** note confirmed behaviors, unclear behaviors, new behaviors, and edge cases.
4. **Run the baseline:** run relevant existing tests to know the starting state.
5. **Write characterization tests:** record confirmed current behavior if not yet protected.
6. **Write tests for the new requirement:** confirm the test goes Red because the behavior is not yet met.
7. **Green:** implement the minimal change.
8. **Run regression tests:** check adjacent behaviors and key callers.
9. **Refactor:** improve names, responsibilities, or seams when there is concrete benefit; rerun tests after each step.
10. **Expand testing:** run a broader suite or integration tests when the change touches database, network, or configuration.

If a test fails, classify the cause before fixing: new bug, altered legacy behavior, wrong test assumption, unstable fixture, or broken environment. Never delete or relax assertions just to turn the pipeline green.

## 16. Checklist for Choosing a Change Point and Behaviors to Protect

| Question | Sign of readiness |
|---|---|
| Are entry points and relevant callers understood? | You know who calls it, what is passed, and which results are observed |
| Is the change point small enough? | One rule or branch can be described concisely |
| Has current behavior been classified? | You know what is right, what is unclear, and what is a bug |
| Is expected behavior grounded? | Backed by requirements or business confirmation, not guesswork |
| Do tests protect the right contract? | They check observable results/effects |
| Has the baseline been recorded? | You know which tests were green/red before the change |
| Are dependencies isolated reasonably? | Fakes/stubs or seams only at necessary boundaries |
| Have adjacent cases been considered? | Tests exist for relevant branches and boundary values |
| Can the change be split smaller? | Each slice has its own goal and evidence |

TDD in an existing codebase starts with understanding and protecting one small behavior. Choosing the right change point gives fast test feedback; distinguishing the current state from desired behavior avoids locking in bugs; characterization and regression tests provide evidence to modify code safely. When each slice is verified individually, the team can improve the system gradually without having to rewrite everything before delivering value.
