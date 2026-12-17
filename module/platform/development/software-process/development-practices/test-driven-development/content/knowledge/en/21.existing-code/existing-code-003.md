# Writing Characterization Tests to Describe Current Behavior

When working with legacy code, documentation may be missing, the original author may no longer be on the team, and actual behavior has accumulated over years of edits. Before refactoring, the team often does not fully know what the system is doing: a processing branch might be a business rule, a historical default, or an accidental bug that users have grown used to. Changing structure without understanding behavior can break functionality with no tests to warn you.

A **characterization test** is a test written to record and describe the behavior that the current system actually exhibits. It turns implicit knowledge in the code into runnable examples. In the **Practicing Test-Driven Development with the Red–Green–Refactor Cycle** module, this technique provides a foothold for applying TDD to existing code: first observe and record behavior, then distinguish what to keep from what to fix, and only then refactor in small steps.

## What Are Characterization Tests Used For?

Characterization tests answer the question: "Given this input and state, what output does the current version of the system produce?" They are usually written after code already exists, because the initial goal is to discover and record behavior rather than assert that the behavior is the right design.

These tests are useful when:

- Refactoring a large class or a module with many branches that currently has no tests.
- Replacing a library, framework, database adapter, or external service.
- Extracting part of the logic out of a monolithic application.
- Taking over a system developed by another team.
- Upgrading a runtime or dependency version that could alter behavior.
- Modifying code with a history of regressions or users relying on undocumented details.

A good characterization test helps the team see which changes only alter structure and which alter observable results. It does not by itself decide whether the current result meets requirements. That needs to be checked against business rules, API contracts, real data, and the product owner.

## Distinguishing Current Behavior from Desired Behavior

This is the most important point when writing characterization tests. If the current system has a bug, a test recording that bug can cause the team to unintentionally preserve the bug across multiple refactorings.

Classify what you observe:

| Behavior category | Example | How to handle |
|---|---|---|
| Behavior matching requirements | Shipping fee drops when an order reaches the threshold | Record with tests and keep stable |
| Historical behavior users depend on | Legacy API returns an empty string instead of `null` | Verify the contract and document if compatibility is needed |
| Behavior with unclear intent | Results are sorted in an undocumented order | Gather evidence and ask the business owner before changing |
| Confirmed bug | Fee right at the threshold is still calculated wrong | Write a specification test for the right result, then fix intentionally |
| Internal detail not part of contract | A private method is called twice | Do not freeze with tests if callers cannot observe it |

Keep the two ideas separate in how you name and organize tests:

- **Characterization test:** describes the current output to protect exploration and refactoring.
- **Specification test:** describes the output the system must produce according to confirmed requirements.

During a transition, a characterization test can be replaced by a specification test once the team decides the behavior should change. Do not alter an expected value just to turn a test green without documenting the reason and the requirement behind the decision.

## Process for Discovering Behavior Before Refactoring

A practical process can follow these steps:

1. **Choose a small scope:** start with a method, use case, or data flow that has observable inputs and outputs.
2. **Read related callers and dependencies:** identify who calls the component, what data enters, what state changes, and which external dependencies participate. You do not need to understand the entire system before starting.
3. **Create representative data:** choose normal cases, boundaries, missing data, and likely error situations.
4. **Run the current code to observe:** record return values, post-action state, messages, meaningful ordering, or boundary interactions.
5. **Write tests reproducing the observation:** assertions must be specific and repeatable. Avoid recording results from a run with randomness or uncontrolled environment dependencies.
6. **Classify results:** confirm with requirements or the business owner which behavior must be kept, which needs to change, and which remains unclear.
7. **Refactor step by step:** keep tests protecting behaviors to preserve; for confirmed bugs, add specification tests for the right result before fixing the code.

Do not create hundreds of snapshot tests for the whole system up front. Pick high-risk areas, areas about to change, or areas with many callers. A small set of tests protecting important contracts is usually more useful than a giant snapshot that is hard to maintain.

## Example: Recording Current Behavior of Fee-Calculation Code

Suppose a long-running application has a shipping fee calculator class:

```java
final class LegacyShippingFee {
    int calculate(int subtotal) {
        if (subtotal > 500_000) {
            return 0;
        }
        if (subtotal >= 300_000) {
            return 15_000;
        }
        return 30_000;
    }
}
```

This code has no tests, and the documentation only says "large orders get free shipping." We do not yet know whether "large order" means strictly greater than 500,000 or 500,000 and above. Before modifying it, run the current version with values around the thresholds and record the results:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class LegacyShippingFeeCharacterizationTest {
    private final LegacyShippingFee fee = new LegacyShippingFee();

    @ParameterizedTest(name = "subtotal {0} currently produces fee {1}")
    @CsvSource({
            "299999, 30000",
            "300000, 15000",
            "500000, 15000",
            "500001, 0"
    })
    void recordsCurrentFeeBehavior(int subtotal, int observedFee) {
        assertEquals(observedFee, fee.calculate(subtotal));
    }
}
```

These values reveal a notable detail: an order of exactly 500,000 VND is still charged 15,000 VND; only when the subtotal is strictly greater than 500,000 is it free. This is what the test observed, not a conclusion that the policy is right.

After confirming the business requirement is "orders of 500,000 VND or more get free shipping," write a specification test expressing the desired outcome:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeeSpecificationTest {
    @Test
    void waivesFeeWhenSubtotalIsExactlyAtFreeShippingThreshold() {
        var fee = new LegacyShippingFee();

        assertEquals(0, fee.calculate(500_000));
    }
}
```

This specification test will fail initially. That is a meaningful Red because it shows the gap between current behavior and the confirmed requirement. After fixing the condition to `subtotal >= 500_000`, the specification test turns green. The old characterization test at 500,000 needs to be updated or replaced by the corresponding specification test; keeping the old expected value would force the code to retain the wrong behavior.

This example illustrates using tests to explore and then transition smoothly into TDD. Do not change expected values without a decision on the requirement. If the current behavior is a mandatory compatibility rule, keep it and note it clearly in documentation/contracts.

## Kinds of Behavior That Can Be Recorded

Not every component has a simple return value. Choose what is meaningful to the caller or to external systems.

### Return Values

Record outputs for representative inputs, including boundaries and missing-data cases. For complex data, compare only the fields belonging to the contract to preserve, avoiding whole-object comparisons if it contains random IDs or timestamps.

### Post-Action State

A method may change the state of an aggregate, repository, or dataset. Tests should check the observable state after the action—for instance, an order transitioning from `PENDING` to `CANCELLED` or a record being updated properly.

### Exceptions and Error Outcomes

Record the error type, error code, or error fields that callers rely on. Check exact message text only when that wording is a stable part of the contract; technical messages or translatable wording should generally not be frozen unnecessarily.

### Boundary Interactions

If the meaningful behavior is sending a request to a payment gateway or writing an event, you can record the data sent. Avoid verifying every internal call. Only interactions that callers or external systems depend on should be treated as part of the contract.

### Text or Document Output

For reports, emails, or export formats, you can use snapshots/golden masters to save a baseline output. Before comparing, strip or normalize environment-varying parts such as generation timestamps, random IDs, absolute file paths, and unguaranteed ordering.

## Using Snapshots or Golden Masters Selectively

Snapshot tests save a sample result and compare subsequent runs against it. This technique is useful when output is long or structured, though it carries the risk of turning every difference into a snapshot update without understanding the impact.

For example, a receipt formatter function:

```java
record Receipt(String orderId, long amountCents, String status) {}

final class ReceiptFormatter {
    String format(Receipt receipt) {
        return "Order: " + receipt.orderId() + "\n"
                + "Amount: " + receipt.amountCents() + "\n"
                + "Status: " + receipt.status() + "\n";
    }
}
```

A test can record the exact output:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ReceiptFormatterCharacterizationTest {
    @Test
    void recordsCurrentReceiptLayout() {
        var formatter = new ReceiptFormatter();
        var receipt = new Receipt("ORD-42", 125_000, "PAID");

        String output = formatter.format(receipt);

        assertEquals(
                "Order: ORD-42\nAmount: 125000\nStatus: PAID\n",
                output);
    }
}
```

If consumers or users depend on this format, a snapshot can protect the contract. If whitespace, field ordering, or number formatting does not matter to consumers, check the structure or key fields instead of comparing the entire string. Snapshot changes need human review; never accept bulk updates just because a tool suggests them.

## Recording State and Side Effects

A characterization test can check multiple outcomes belonging to the same behavior. For example, when canceling an unpaid order, the order status changes and an inventory release request is sent. You can use a fake repository together with a small spy to observe boundary effects:

```java
import java.util.ArrayList;
import java.util.List;

interface InventoryPort {
    void releaseReservation(String orderId);
}

final class RecordingInventoryPort implements InventoryPort {
    private final List<String> releasedOrders = new ArrayList<>();

    @Override
    public void releaseReservation(String orderId) {
        releasedOrders.add(orderId);
    }

    List<String> releasedOrders() {
        return List.copyOf(releasedOrders);
    }
}
```

In the test, set up the initial state, invoke the action, and verify the final state and the sent request. If legacy code currently calls `releaseReservation` twice, record that only when it is behavior you need to understand; then verify with the business whether it is a bug to fix or a compatibility quirk. Do not turn internal call counts into a contract if external systems do not depend on them.

## Handling Legacy Code with Hard-to-Control Dependencies

Legacy code often creates database connections directly, reads the system clock, accesses static variables, calls APIs, or reads files. These dependencies make tests hard to repeat. You do not necessarily have to rewrite the entire class before having tests; look for a **seam**—a place where you can alter how a behavior is wired without rewriting all the logic.

Common seams:

- Constructor injection for repositories, gateways, executors, or clocks.
- Parameter injection for data or strategies only needed in a single operation.
- Small wrappers around static APIs or hard-to-replace libraries.
- Adapters at database, network, filesystem, or framework boundaries.
- Fakes/stubs for dependencies when unit tests need to control responses.

For example, legacy code reading time directly:

```java
final class LegacyTrialService {
    boolean isExpired(Instant expiresAt) {
        return Instant.now().isAfter(expiresAt);
    }
}
```

To test time rules deterministically, you can pass `Clock` through the constructor. Before changing, identify and record how the time boundary is handled; the example above only returns `true` when now is after `expiresAt`, so at the exact equal instant it still returns `false`.

```java
import java.time.Clock;
import java.time.Instant;

final class TrialService {
    private final Clock clock;

    TrialService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return clock.instant().isAfter(expiresAt);
    }
}
```

Tests can use `Clock.fixed` to check before, exactly at, and after the deadline. Adding a seam should preserve the observed behavior; if the team wants to change the policy so it expires right at the equal instant, add a separate specification test and document that decision clearly.

Do not create overly broad abstractions just to make tests easy. Add the smallest seam possible, keep the production adapter using current behavior, and verify characterization tests stay green after separating dependencies.

## Strategies for Databases and External Services

If current behavior depends on a database, prefer testing at the appropriate boundary:

- Use a real test database to record SQL, mappings, constraints, and transactions provided by the current adapter.
- Use a fake repository to test application rules once the storage contract is clear enough.
- Use a mock HTTP server or stub to record requests/responses of a network adapter.
- Do not call production services or use real personal data in characterization tests.

For legacy code without seams, a first integration test can be a safe way to record behavior from the outside in. Once a test protects the flow, extract an adapter or pass dependencies through the constructor, then shift most tests to faster unit tests. Keep a few integration tests to continue protecting the real contract.

## Organizing Tests to Be Understandable and Maintainable

Test names should state the observed behavior, not just say "current behavior." For example:

- `chargesReducedFeeAtTheLowerThreshold()`
- `returnsEmptyResultWhenNoMatchingOrderExists()`
- `keepsLegacyStatusCodeForUnknownCustomer()`
- `formatsReceiptWithCurrentFieldOrder()`

If one test has multiple datasets describing the same rule, use `@ParameterizedTest`. If each case represents a distinct behavior, split into separate tests so failure reports are clear.

Keep tests independent:

- Each test prepares the data it needs itself.
- Do not rely on execution order or state left behind by a previous test.
- Do not use current wall-clock time, random numbers, or uncontrolled network data.
- Normalize unstable fields before snapshotting.
- Clean up data and resources created in the test.
- Place assertions on results or effects observable by callers.

Characterization tests must be readable so reviewers understand why a result was recorded. If a test only contains a large unexplained snapshot, add a descriptive name, input data, and a brief note explaining the case's intent.

## Avoiding Turning Old Bugs into Permanent Contracts

Several practices help avoid freezing bugs:

1. Do not treat an observed result as a confirmed requirement.
2. Cross-check against documentation, consumer behavior, operational data, and business owners.
3. Clearly mark which tests are characterization tests and which are specification tests.
4. For confirmed bugs, write a test for the desired behavior and note that the existing test will have to change.
5. When changing an expected value, state the reason and link to the corresponding decision or requirement in the review.
6. Do not assert on private details or unobservable interactions simply because they are easy to record.
7. Do not update snapshots automatically without reviewing the diff and consumer impact.

If you cannot determine which behavior is correct yet, keep exploratory tests scoped to the branch under study, note the uncertainties clearly, and ask the owner before turning it into a long-term contract. Do not use a guess as the standard for the entire system.

## Using Characterization Tests to Pave the Way for TDD

Once you have a set of tests describing the behavior to keep, you can apply Red–Green–Refactor to the next change:

1. **Red – write a specification test for the change:** describe the new behavior or confirmed right result. Run the test and verify it fails because the current code does not meet it.
2. **Green – minimal implementation:** fix the code so the new test passes while characterization tests protecting unrelated behavior stay green.
3. **Refactor – improve structure:** separate responsibilities, create seams, rename, or move code. Rerun both new tests and tests describing preserved behavior.
4. **Update tests intentionally:** if legacy behavior is changed per requirement, replace the corresponding characterization test with the new specification test. Do not edit unrelated tests.
5. **Expand scope:** once the code area has protection, move on to the next branch or collaborator.

Characterization tests make it possible to start TDD in existing code without rewriting the system. They provide the initial safety net; specification tests continue guiding intentional changes.

## Common Mistakes

### Recording Too Many Meaningless Details

Tests verifying private method call order, variable read counts, or internal formats can break during refactoring even when users notice no difference. Focus on return values, public state, and meaningful boundary interactions.

### Capturing Entire Unstable Outputs

Snapshots containing timestamps, UUIDs, machine file paths, or non-deterministic ordering will cause constant diffs. Normalize those fields or check key structures instead of the whole string.

### Using Production Data for Reproduction

Do not put personal data, tokens, or secrets into test fixtures. Create synthetic data with the same structure and characteristics needed for testing.

### Trying to Test Every Branch at Once

A giant test covering an entire class is hard to read and hard to pinpoint failures in. Split by behavior, starting with one important flow and expanding.

### Accepting All Current Behavior

A test recording a bug does not mean the bug must stay. Verify requirements before treating a result as a contract.

### Editing Tests to Make a Refactor Pass

If a test fails after changing structure, determine which behavior changed. Only update tests when the behavior change is intentional and a specification test protects the new outcome.

### Not Running Tests Against the Initial State

A new test may look reasonable yet never have proved it catches a difference. Run the test on the current version and confirm the result matches the observation; only then use it as a baseline.

## Practical Roadmap

| Stage | Activity | Sign of completion |
|---|---|---|
| 1. Choose code area | Pick an old class with small scope and identified callers | Inputs, outputs, and main dependencies are known |
| 2. Observe behavior | Run normal, boundary, and error examples | A table recording actual outputs exists |
| 3. Write characterization tests | Use JUnit 5, assertions, and deterministic data | Tests run repeatably and match the current version |
| 4. Classify results | Cross-check each behavior against requirements and consumers | Know what to keep, what to fix, and what is unclear |
| 5. Create seams | Pass clock, repository, or gateway via substitutable dependencies | Tests do not need to spin up unrelated infrastructure |
| 6. Small refactors | Change structure while preserving protected behavior | Relevant characterization tests stay green |
| 7. Apply TDD to fixes | Write specification tests, fix code, and refactor | New behavior is confirmed; old tests updated intentionally |

## Characterization Test Review Checklist

- Does the test describe an observable behavior meaningful to callers or consumers?
- Does the test name state the condition and recorded outcome clearly?
- Are input data deterministic, inclusive of needed boundary examples, and reproducible?
- Was the test run on the current version to verify the baseline?
- Were observed results classified as keep, fix, or unclear?
- Does the test avoid locking into implementation details not in the contract?
- Have snapshots normalized timestamps, random IDs, and environment data if needed?
- Are hard-to-control dependencies routed through small seams where justified?
- Do behavior changes have specification tests and clear reasons?
- Does the test suite remain independent, repeatable, and fit for its test scope?

Characterization tests turn implicit behavior of legacy code into runnable evidence. When a team records a baseline, clearly separates requirements from historical bugs, and refactors in small steps, these tests become the foundation for bringing TDD into a working system. As a result, the team can improve design while knowing which behaviors are protected and which are being changed intentionally.
