# Distinguishing Existing Behavior from Required Behavior

When working with legacy code, one of the hardest tasks is deciding what needs to be preserved and what needs to be fixed. A running program may have accumulated many behaviors over time: some reflect accurate business rules, some are bugs, and some are undocumented yet relied upon by other systems. Treating every current output as right can freeze old bugs into a contract. Relying only on a new requirement while ignoring how the system is currently used can break compatibility.

In Test-Driven Development (TDD), you need to distinguish two questions:

- **What does the system currently do?** This is the behavior observed from the current code and environment.
- **According to requirements, what must the system do?** This is the right behavior to protect according to business rules, acceptance criteria, and agreed contracts.

The two answers may match or differ. A characterization test helps record the first answer. A requirement-based test helps define the second. When they differ, the discrepancy must be understood and decided deliberately before modifying code.

## 1. Distinguishing Observation from Expectation

Start by clearly recording the source of each conclusion:

| Concept | Question | Source of evidence |
|---|---|---|
| Existing behavior | Given this input, what does the current version return or cause? | Running the program, existing tests, logs, data, and callers |
| Required behavior | Under the same conditions, what outcome is expected? | Business rules, acceptance criteria, API contracts, business owner |
| Compatibility behavior to keep | Which components or users rely on the current result? | Callers, integrations, stored data, documentation, operational agreements |
| Undetermined behavior | Are requirements or evidence sufficient to conclude? | Gaps that need clarification from an authorized stakeholder |

For example, a discount function currently returns 5% when an order has at least five items. That is an observation. If the requirement states members receive an additional 2% off, the expected result may be 7%. The fact that the code currently returns 5% does not prove 5% is right; it only indicates a discrepancy to investigate.

Do not use statements like "the system has always done it that way" or "this is definitely a bug" as sole evidence. Tie every statement to inputs, outputs, requirement sources, and actual impact.

## 2. Classifying Current Behavior Before Changing Code

A current behavior can fall into one of the following categories:

| Category | Description | How to handle |
|---|---|---|
| Correct and required | Code satisfies an agreed rule | Protect with tests |
| Wrong compared to requirements | Code produces a result different from acceptance criteria | Write a test for the right result, then fix |
| Undocumented but relied upon by callers | Undocumented behavior currently in use | Evaluate compatibility before changing |
| Unstable behavior | Result depends on time, order, environment, or state | Find the root cause and define the needed contract |
| Unclear behavior | Conflicting evidence or requirements, missing cases | Clarify with the rule owner before freezing |

Some incorrect behavior may still have become an external dependency. For instance, an old API returns error code LEGACY-17 even though new documentation calls for INVALID-ORDER. If clients branch on the old code, changing it immediately can cause integration incidents. The team must decide on migration paths, API versioning, or a compatibility period. Temporarily maintaining behavior for compatibility does not turn it into a correct business rule.

## 3. Using Characterization Tests to Record What Is Happening

A characterization test describes the current program's output for a specific input. It is especially useful when legacy code lacks documentation or is hard to understand and the team needs a foothold before refactoring.

A good characterization test:

- Calls through an observable interface, such as a public API or method used by callers.
- Uses clear and reproducible input data.
- Records meaningful outputs or effects.
- Makes clear that the test records current behavior without concluding that the behavior is right.
- Does not depend unnecessarily on private methods or internal structure.

For example, legacy code calculates discounts by quantity and membership status:

~~~java
public final class LegacyDiscountCalculator {
    public long discountFor(
        long subtotalInCents,
        int itemCount,
        boolean member
    ) {
        if (itemCount >= 10) {
            return subtotalInCents * 10 / 100;
        }
        if (itemCount >= 5) {
            return subtotalInCents * 5 / 100;
        }
        if (member) {
            return subtotalInCents * 2 / 100;
        }
        return 0L;
    }
}
~~~

A test characterizing the current output:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class LegacyDiscountCharacterizationTest {
    private final LegacyDiscountCalculator calculator =
        new LegacyDiscountCalculator();

    @Test
    void recordsCurrentResultForMemberWithFiveItems() {
        long actual = calculator.discountFor(100_000L, 5, true);

        assertEquals(5_000L, actual);
    }
}
~~~

The test above records what is happening: with a subtotal of 100,000, five items, and a member customer, the current output is 5,000. It does not say 5,000 is the right policy. The `itemCount >= 5` branch returns early, so the member discount is not added on top.

When reading a characterization test, keep test labels and names honest. A name like `recordsCurrentResultForMemberWithFiveItems` indicates this is an observation. If it is later confirmed that the right rule is 7%, the test must be updated or converted into a regression test for the new behavior—do not keep the old expectation just because it used to pass.

## 4. Finding the Source of Required Behavior

Do not infer the right behavior solely from the implementation or old tests. Look for authoritative sources:

- Acceptance criteria of the requirement being implemented.
- Business rules confirmed by the product owner or domain expert.
- Published API or event contracts.
- Legal regulations, pricing policies, or approved terms.
- Behavior of active callers and integrations.
- Operational documentation and valid design decisions.

When sources conflict, record the conflict rather than picking an interpretation yourself. For example, documentation says members get an extra 2% off, whereas an old API contract only describes a single discount tier. You need to clarify whether "extra discount" means adding percentages, adding amounts, or taking the higher tier.

### Turning Requirements into Concrete Examples

A requirement can be turned into a table of inputs and expected outputs:

| Subtotal | Item count | Member | Volume discount | Member discount | Expected total discount |
|---:|---:|---|---:|---:|---:|
| 100,000 | 4 | No | 0% | 0% | 0 |
| 100,000 | 4 | Yes | 0% | 2% | 2,000 |
| 100,000 | 5 | No | 5% | 0% | 5,000 |
| 100,000 | 5 | Yes | 5% | 2% | 7,000 |
| 100,000 | 10 | Yes | 10% | 2% | 12,000 |

This table assumes the policy states that the member discount is added on the same subtotal. If the actual rule uses a different calculation order or base, revise the examples per the confirmed requirement. Assumptions such as calculation order, rounding, and maximum discount cap must be explicitly stated because they affect the output.

## 5. Writing Requirement Tests and Identifying Discrepancies

Once the requirement is confirmed, write a test expressing the expected result. This test may fail on the old code; that is useful evidence of the gap between implementation and requirement.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DiscountRequirementTest {
    @Test
    void addsMemberDiscountToVolumeDiscount() {
        LegacyDiscountCalculator calculator =
            new LegacyDiscountCalculator();

        long actual = calculator.discountFor(100_000L, 5, true);

        assertEquals(7_000L, actual);
    }
}
~~~

With the current implementation, the test fails because actual is 5,000 while expected is 7,000. This is not a flaky test: the input and current result are reproducible; the test is exposing an intentional difference between implementation and requirement.

Failure output should be read in three parts:

1. **Expected:** the result according to the confirmed requirement.
2. **Actual:** the result produced by the current version.
3. **Condition:** the input data that exposed the difference.

Do not change expected to 5,000 just to make the test green if the 7,000 requirement has been confirmed. Conversely, if the requirement is unclear, do not pick 7,000 yourself and treat a red test as proof the code is wrong. Resolve the business question first.

## 6. Fixing Code with Red–Green–Refactor

Once the requirement test is confirmed and fails on the current code, fix the smallest part necessary.

A simple implementation might compute the two discounts separately and add them:

~~~java
public final class DiscountCalculator {
    public long discountFor(
        long subtotalInCents,
        int itemCount,
        boolean member
    ) {
        if (subtotalInCents < 0 || itemCount < 0) {
            throw new IllegalArgumentException(
                "subtotal and item count must be non-negative"
            );
        }

        int volumePercent = itemCount >= 10
            ? 10
            : itemCount >= 5 ? 5 : 0;
        int memberPercent = member ? 2 : 0;

        long volumeDiscount = subtotalInCents * volumePercent / 100;
        long memberDiscount = subtotalInCents * memberPercent / 100;

        return Math.min(
            subtotalInCents,
            volumeDiscount + memberDiscount
        );
    }
}
~~~

The requirement test can move to the new class:

~~~java
@Test
void addsMemberDiscountToVolumeDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(
        7_000L,
        calculator.discountFor(100_000L, 5, true)
    );
}
~~~

Once the test passes, continue adding boundary values: four and five items, nine and ten items, member and non-member, zero subtotal, and cases where the total discount is capped. If rounding or calculation order changes, write dedicated examples.

### Distinguishing the Three Steps

| Step | Question | Outcome |
|---|---|---|
| Red | Does the confirmed requirement test expose a gap? | Test fails with meaningful expected/actual |
| Green | Does the minimal change make behavior match the requirement? | New test and related tests pass |
| Refactor | Can the design be made clearer while keeping results? | Code is easier to understand; all tests remain green |

Do not bundle large structural changes with fixing a business rule if they can be separated. Separating steps helps reviewers see which part changes behavior and which only improves design.

## 7. When Old Behavior Is Undocumented but Still Used

A behavior may not match a new requirement yet has become part of the interface callers rely on. For example:

- An external client reads an old error code.
- An accounting report relies on the current rounding behavior.
- An export file has an undocumented column order imported by another system.
- A webhook sends an extra field that a partner consumes.

Before changing it, identify callers, usage frequency, criticality, and upgrade coordination feasibility. You may need to:

1. Maintain compatibility for a transition period.
2. Add a new field or code instead of changing the old one immediately.
3. Create a new API or schema version.
4. Issue deprecation notices and a migration deadline.
5. Migrate callers incrementally and monitor usage.
6. Remove the old behavior once no dependencies remain.

Compatibility tests can protect the old interface during the transition period. Name them clearly to show they protect compatibility, not the final business rule. When the support window ends, update or remove the tests along with removing the old contract.

## 8. Do Not Freeze Every Current Behavior into Tests

A major risk when taking over legacy code is writing characterization tests for every observed output and treating them as the standard. That can make old bugs harder to fix.

Before preserving a current result, ask:

- Is there any requirement or contract confirming this result?
- Do any callers rely on it?
- Is this business behavior, an implementation detail, or an accidental bug?
- If changed, which users or systems are affected?
- Is there a compatible migration path?
- Should the test record the current state temporarily or protect final behavior?

For instance, a function sorting results currently returns a different order across runs because it uses a structure that does not guarantee order. Do not record an accidental ordering as a fixed expected value. Determine whether the requirement needs ordering. If yes, specify a stable sort key; if not, the test should compare the set of results rather than order.

Similarly, do not record current system time, random IDs, or environment-dependent error text as fixed expected values if they are not part of the contract.

## 9. Testing Through Public Interfaces Instead of Internal Details

Characterization tests can become brittle if they call private methods or verify every internal step. Prefer entry points callers actually use:

- Public API of the class.
- Use case or application service.
- Command-line interface.
- Endpoint or message handler.
- Published file or event.

For example, if callers use `DiscountCalculator.discountFor`, test that method. There is no need to verify the call order of private functions like `calculateVolumeDiscount` then `calculateMemberDiscount`, unless those steps have independent contracts.

Testing through the public interface allows internal refactoring while still protecting behavior. When isolation is needed, add narrow tests for a policy or domain object rather than letting one giant test assert every detail.

## 10. Using Representative Data and Edge Cases

To distinguish the current state from requirements, data needs to be small enough to make clear which condition changes the outcome.

For volume discounts:

| Condition | Representative value | What to verify |
|---|---:|---|
| Below first threshold | 4 items | No volume discount |
| Exactly at first threshold | 5 items | Starts 5% discount |
| Just below higher threshold | 9 items | Still 5% discount |
| Exactly at higher threshold | 10 items | Switches to 10% |
| Member | true/false | Member discount applied per requirement |
| Subtotal of 0 | 0 | Total discount is non-negative and does not exceed subtotal |

In each test, vary one main condition and keep other data steady. If a rule requires a combination of conditions, state that combination clearly in the test name or data table.

JUnit 5 supports parameterized tests for cases sharing the same rule:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class VolumeDiscountRequirementTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "4, 0",
        "5, 5000",
        "9, 5000",
        "10, 10000"
    })
    void appliesVolumeDiscountAtTheCorrectThreshold(
        int itemCount,
        long expectedDiscount
    ) {
        assertEquals(
            expectedDiscount,
            calculator.discountFor(100_000L, itemCount, false)
        );
    }
}
~~~

Expected values are written directly from the requirements table, not calculated by calling the same production formula. This avoids having both the test and production code share the same bug.

## 11. Handling Conflicts Between Requirements and Existing Tests

When an old test fails after writing tests for a new requirement, do not delete the old test immediately. Classify it:

| What old test protects | New requirement | Decision to make |
|---|---|---|
| Correct rule; test still valid | Same rule | Keep the test |
| Old behavior is a confirmed bug | Bug-fix requirement | Update test to the right result and keep regression test |
| Old behavior is a compatibility contract | Planned change requirement | Keep compatibility test during transition |
| Test depends on implementation details | Unrelated to contract | Refactor test to check public behavior |
| Old expectation has no confirmed source | Unclear requirement | Clarify before changing expectations |

When updating a test, record the reason in the commit or change description. Reviewers need to know whether the test changed because a business rule changed, an old bug was fixed, or the prior test was locked to the implementation.

## 12. Workflow for Working with Legacy Code

A safe practical workflow:

1. Identify callers and the path of the behavior to change.
2. Read requirements, acceptance criteria, and related contracts.
3. Run the current version with representative data to record behavior.
4. Write characterization tests for meaningful current outcomes.
5. Classify each behavior: right, wrong, compatibility, unstable, or unclear.
6. Clarify all conflicts with the rule owner.
7. Write tests for confirmed requirements; accept red tests if current code is wrong.
8. Make minimal code fixes so requirement tests pass.
9. Run existing tests and classify any old tests that fail.
10. Refactor step by step, keeping tests protecting the public contract.
11. If there are compatibility changes, execute on a schedule and keep appropriate compatibility tests.
12. Document decisions about removed or retained legacy behavior.

## 13. Self-Check List

- [ ] I have separated observed behavior from required behavior.
- [ ] Every conclusion about behavior has a concrete source of evidence.
- [ ] Characterization tests record the current state without asserting it is right.
- [ ] Expected rules have been confirmed with an authoritative source.
- [ ] Edge cases and representative data were chosen deliberately.
- [ ] Requirement tests express expectations independently of the implementation.
- [ ] When expected and actual differ, the cause is classified before fixing.
- [ ] Legacy behaviors with dependent callers have been evaluated for compatibility.
- [ ] Tests focus on public interfaces and observable outcomes.
- [ ] Old tests are kept, updated, or removed with clear reasons.
- [ ] Behavior changes are separated from refactoring whenever possible.
- [ ] Regression tests are kept for confirmed and fixed bugs.

Working safely with legacy code requires distinguishing what the program is doing from what the product must do. Characterization tests record the current state; confirmed requirements define the right result; regression tests protect behavior after fixing. By considering both callers and compatibility contracts, the team can fix bugs intentionally without accidentally turning legacy behavior into a standard or breaking integrations that are still active.
