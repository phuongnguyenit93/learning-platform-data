# Testing a Component in Isolation or Together with Collaborators

In Test-Driven Development (TDD), tests do not only verify whether code returns a correct value. Tests also define the boundary the team wants to protect: an individual object, a group of collaborating objects, or a flow passing through external infrastructure. The same behavior can be tested in several ways, depending on the degree of dependency isolation and the type of risk to detect.

Two common styles in unit testing are **solitary unit testing** and **sociable unit testing**:

- Solitary unit testing replaces the collaborators of the component under test with test doubles. The test focuses on how that component alone processes inputs, results from dependencies, and required interactions.
- Sociable unit testing uses real objects within a small scope to verify the behavior formed when they coordinate. Tests usually keep simple, pure, deterministic business objects while replacing external dependencies that have side effects.

No single style fits every test. Choose the boundary so that tests accurately reflect behavior, run reliably, are easy to diagnose, and do not lock down implementation details. This lesson explains both styles, illustrates them with Java and JUnit 5, and provides ways to combine them in TDD.

## 1. Understanding the boundary of a test unit

A "unit" in a unit test does not necessarily have to be a single method or a single class. It can be an object together with its direct in-memory collaborators. What matters is that the chosen scope has a clear purpose and does not pull in unintended external infrastructure.

For example, **OrderTotalCalculator** calculates an order total by collaborating with:

- **DiscountPolicy** to calculate discounts.
- **TaxPolicy** to calculate tax.

Collaboration diagram:

~~~text
             Cart
               |
               v
      OrderTotalCalculator
          /          \
         v            v
  DiscountPolicy   TaxPolicy
         \            /
          \          /
           v        v
             Total
~~~

With the solitary style, the test replaces **DiscountPolicy** and **TaxPolicy** with stubs or mocks to focus solely on how the calculator orchestrates them.

With the sociable style, the test uses real implementations of both policies to check the result formed by the discount rule, the tax rule, and the calculator running together.

Both approaches can be unit tests. If a test needs to start PostgreSQL, make HTTP calls over the network, or send messages to a real broker, the test has crossed an infrastructure boundary and is typically classified as an integration test.

## 2. Solitary testing: testing a single component in isolation

In solitary unit testing, the collaborators of the object under test are replaced by test doubles. The goal is to verify that the component processes data correctly and interacts with dependencies according to the defined contract.

For example, **OrderTotalCalculator** must:

1. Compute the subtotal from the line items.
2. Send the subtotal and membership status to **DiscountPolicy**.
3. Subtract the discount from the subtotal.
4. Send the discounted amount to **TaxPolicy**.
5. Add tax to produce the final total.

You can use Mockito to control the return values of the two policies:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderTotalCalculatorSolitaryTest {
    @Mock
    private DiscountPolicy discounts;

    @Mock
    private TaxPolicy taxes;

    private OrderTotalCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new OrderTotalCalculator(discounts, taxes);
    }

    @Test
    void appliesDiscountBeforeCalculatingTax() {
        Cart cart = new Cart(
            List.of(new LineItem("P-1", 2, 10_000L)),
            true
        );
        when(discounts.discountFor(20_000L, true)).thenReturn(2_000L);
        when(taxes.taxFor(18_000L)).thenReturn(1_800L);

        long total = calculator.totalFor(cart);

        assertEquals(19_800L, total);
        verify(discounts).discountFor(20_000L, true);
        verify(taxes).taxFor(18_000L);
    }
}
~~~

The types **Cart**, **LineItem**, **DiscountPolicy**, **TaxPolicy**, and the **OrderTotalCalculator** constructor are illustrative models. Tests need to import the project's corresponding data types. Unused static imports in the snippet can be omitted when applying it.

Here, the two policies are replaced by mocks. The test explicitly specifies:

- The subtotal is 20,000 VND.
- The discount policy returns 2,000 VND.
- The tax policy receives 18,000 VND and returns 1,800 VND.
- The total must be 19,800 VND.

The test also verifies that the calculator passes the right data to each policy. It focuses on the orchestration responsibility of **OrderTotalCalculator**, without checking the internal formulas inside the policies.

### Strengths of solitary testing

- **Fault isolation:** if a test fails, the cause usually lies in the component under test or how it uses its collaborators.
- **Scenario control:** easy to produce rare responses such as timeouts, payment rejections, or malformed data.
- **Fast feedback:** no need to start external systems.
- **Interaction verification:** can verify that the component passes the right arguments or avoids calling a dependency when a condition is invalid.
- **Error-branch testing:** easy to force dependencies to return errors to verify how the component handles them.

### Limitations of solitary testing

Tests can become coupled to how the component coordinates with other objects. Changing internal structure, method names, or call order without changing observable behavior can still break tests. This is a sign that tests are checking implementation details too heavily.

Mocks also reflect only the behavior configured by the test. If the real **DiscountPolicy** has a calculation bug, the solitary test above will not catch it because the policy was replaced. Separate tests for the policies or sociable tests using real implementations are needed.

## 3. Sociable testing: testing a group of real objects

In sociable unit testing, tests keep real collaborators when they are cheap, deterministic, and run in memory. Rather than simulating each object's response, the test verifies the outcome of the small group when the rules work together.

For example, the two policies have simple implementations:

~~~java
interface DiscountPolicy {
    long discountFor(long subtotal, boolean member);
}

final class MemberDiscountPolicy implements DiscountPolicy {
    private final int memberDiscountPercent;

    MemberDiscountPolicy(int memberDiscountPercent) {
        this.memberDiscountPercent = memberDiscountPercent;
    }

    @Override
    public long discountFor(long subtotal, boolean member) {
        if (!member) {
            return 0L;
        }
        return subtotal * memberDiscountPercent / 100;
    }
}

interface TaxPolicy {
    long taxFor(long taxableAmount);
}

final class PercentageTaxPolicy implements TaxPolicy {
    private final int taxPercent;

    PercentageTaxPolicy(int taxPercent) {
        this.taxPercent = taxPercent;
    }

    @Override
    public long taxFor(long taxableAmount) {
        return taxableAmount * taxPercent / 100;
    }
}
~~~

A sociable test uses the real policies:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorSociableTest {
    @Test
    void calculatesTotalUsingRealDiscountAndTaxPolicies() {
        DiscountPolicy discounts = new MemberDiscountPolicy(10);
        TaxPolicy taxes = new PercentageTaxPolicy(10);
        OrderTotalCalculator calculator =
            new OrderTotalCalculator(discounts, taxes);
        Cart cart = new Cart(
            List.of(new LineItem("P-1", 2, 10_000L)),
            true
        );

        long total = calculator.totalFor(cart);

        assertEquals(19_800L, total);
    }
}
~~~

With the data above, the calculation proceeds as follows:

| Step | Calculation | Result |
|---|---|---:|
| Subtotal | 2 × 10,000 | 20,000 |
| Member discount | 10% × 20,000 | 2,000 |
| Taxable amount | 20,000 − 2,000 | 18,000 |
| Tax | 10% × 18,000 | 1,800 |
| Total | 18,000 + 1,800 | 19,800 |

This test exercises the calculator together with the two real policies. If the discount formula, tax formula, or how the calculator coordinates them is wrong, the final result can fail. Readers also see a more complete business rule.

### Strengths of sociable testing

- **Tests real behavior:** real objects collaborate according to their current implementations.
- **Less tied to internal calls:** tests typically verify outcomes instead of invocation counts of individual methods.
- **Catches bugs at object boundaries:** can uncover data-passing or coordination errors between classes in the same group.
- **Readable from a business perspective:** tests show how rules combine to produce an outcome.
- **Less mock maintenance:** no need to configure and verify every pure collaborator.

### Limitations of sociable testing

When multiple real implementations participate, a test failure can originate from any object in the group. Because the scope is broader, isolating the root cause can sometimes take longer.

If the object group grows too large, tests can become slow, hard to set up, and dependent on too much state. When a test begins to require a database, network, or external service, consider separating that part into an integration test.

## 4. Comparing the two styles

| Criterion | Solitary | Sociable |
|---|---|---|
| Scope | One component with test doubles for collaborators | One component and a group of real collaborators |
| Dependencies | Usually replaced by stubs, fakes, or mocks | Keeps real objects within a small scope |
| Common assertions | Results and significant interactions | Observable results or state |
| Speed | Usually very fast | Can also be fast if objects are pure and in-memory |
| Fault localization | Usually easier | May require checking multiple objects |
| Main risk | Over-mocking, tests tied to implementation details | Scope bloat, harder to pinpoint causes |
| Best suited for | Dependencies with side effects or hard to control | Pure business logic, simple and deterministic collaborators |

The two styles are not mutually exclusive schools. A project can use sociable testing for business objects and solitary testing at boundaries with external systems.

## 5. Distinguishing sociable tests from integration tests

Sociable tests typically keep real objects running together in a single process and in memory. They can call one another directly without starting external infrastructure.

Integration tests verify that components work across a real technical boundary, such as:

- A repository with PostgreSQL.
- An application with a message broker.
- An HTTP client with a test server.
- An adapter with a real configured library or service.

For example, **OrderTotalCalculator** using real **MemberDiscountPolicy** and **PercentageTaxPolicy** can still be a sociable unit test. If a test starts PostgreSQL to read prices or write orders, that verification has become an integration test.

| Characteristic | In-memory sociable | Integration |
|---|---|---|
| Collaborating objects | Real implementations in-process | May involve multiple processes or infrastructure |
| Communication | Method calls or shared objects | SQL, HTTP, messages, files, or protocols |
| Goal | Verify coordination rules within a small group | Verify connectivity and technical contracts |
| Environment | Usually lightweight and fast | Requires the corresponding environment or resources |

Exact naming and boundaries can vary across teams. Clearly describe what a test is verifying and which dependencies are real so readers understand the level of protection the test provides.

## 6. Combining both styles in the same system

A test does not need an all-or-nothing choice between all real dependencies and all fake dependencies. You can keep real business rules while replacing external gateways.

For example, a **CheckoutService** can:

- Use a real calculator and real discount and tax policies.
- Use an in-memory fake repository to verify order state.
- Use a stub for the payment gateway to simulate approval or decline.

This is a combined approach: business logic collaborates for real, while the payment boundary is controlled by a test double. This allows testing a meaningful flow without creating real financial transactions.

A simple selection table:

| Dependency | Typical choice | Reason |
|---|---|---|
| Value objects and pure policies | Real objects | Cheap, deterministic, easy to construct |
| Calculation functions or small rule sets | Real objects | Want to test real behavior |
| System clock | Fixed clock or fake clock | Results depend on time |
| Payment gateway | Stub or mock | Avoid real transactions and control responses |
| Repository needing simple state | In-memory fake | Need to read back modified data |
| Database needing SQL/transaction verification | Real database in integration tests | Fakes do not prove database engine behavior |
| Message broker or external service | Test double in unit tests; real environment in integration tests | Separate logic from infrastructure connectivity |

## 7. Choosing a style based on the question to answer

Before writing a test, ask what the test needs to prove:

**If the question is "does this component call its dependency correctly?"** Solitary testing usually fits. Use stubs to specify responses and mocks to verify arguments or contract interactions.

**If the question is "do these rules work together to produce the right result?"** Sociable testing usually fits. Use real in-memory objects to test the behavior emerging from their collaboration.

**If the question is "does the application connect properly to the real database or service?"** Integration tests are needed at that boundary. Test doubles cannot prove that a real system is configured and communicating properly.

Additional criteria:

- Use real objects when they are simple, deterministic, and produce no hard-to-control side effects.
- Use test doubles when you need to trigger a rare result or prevent an external effect.
- Avoid mocking value objects, collections, and pure objects solely to increase isolation.
- If a test requires many mocks to instantiate one class, consider whether the class has too many responsibilities.
- If a sociable test requires many services and complex data setup, split the scope into smaller tests.
- Keep assertions focused on observable outcomes; only verify interactions when those interactions have business meaning.

## 8. TDD with solitary and sociable testing

Both styles can participate in the Red–Green–Refactor cycle. The difference lies in the test boundary chosen for each behavior.

### Red — write a test at the appropriate boundary

Describe the behavior with a failing test. If you want to test specifically how the calculator coordinates policies, replace the policies with stubs and verify arguments. If you want to test that discount rules, tax rules, and the calculator together produce the total, use real policies.

Do not pick mocks just because a tool is available. Determine whether the test needs to control responses or verify real collaboration.

### Green — implement the minimum to satisfy the test

Write the code necessary to turn the test green. For solitary tests, provide dependencies via constructors so they can be substituted in tests. For sociable tests, keep objects small, with clear responsibilities, and easy to instantiate.

If a test requires mocking too many methods or internal branches, review the API and collaboration boundaries before adding complex configuration.

### Refactor — adjust design and boundaries

Once tests are green, improve naming, responsibility separation, or how dependencies are passed. After refactoring, re-run tests to confirm behavior remains intact.

If a solitary test fails only because internal call details changed, examine whether assertions are too tight. If a sociable test fails and is hard to localize, add narrower tests for each policy's individual rules.

## 9. Signs that the current style is not a good fit

### Solitary tests may be overdone

- Almost every collaborator is mocked even when they are pure objects.
- Tests verify many internal calls that the caller does not care about.
- A simple refactoring breaks numerous tests.
- Most of the test body consists of mock setup rather than describing behavior.
- Tests stay green even though a collaborator's real implementation could be wrong because it is always replaced.

### Sociable tests may be too broad

- Tests require many layers of data and unrelated state.
- When failing, it is unclear which object caused the discrepancy.
- Tests depend on a real database, network, or clock without reason.
- Tests run slowly or results vary by environment.
- One test verifies many independent behaviors in a single execution.

When encountering these signs, adjust boundaries instead of merely adding more assertions or mocks. A smaller test with a clear goal usually gives more useful feedback.

## 10. Practical workflow for choosing boundaries

1. Write the behavior to protect in one sentence: "When condition X occurs, component Y must produce result Z."
2. List the component's direct collaborators.
3. Classify each collaborator: pure object, in-memory state, clock, external system, or infrastructure.
4. Keep real objects if they are simple, deterministic, and part of the rule group you want to test.
5. Replace dependencies that have side effects or are hard to control with an appropriate stub, fake, spy, or mock.
6. Write the test following Arrange–Act–Assert and perform only one main action.
7. Verify meaningful outcomes or interactions; avoid checking internal details.
8. Run the test, implement minimally, and refactor.
9. Add integration tests at boundaries that need verification against real infrastructure.

Decision diagram:

~~~text
Identify the behavior to test
            |
            v
List the collaborators
            |
            v
Pure, fast, and deterministic objects?
        /           \
      Yes            No
      |                |
      v                v
Use real objects   Side effects or
in the test        hard to control?
                      /       \
                    Yes        No
                    |            |
                    v            v
                 Use test     Re-evaluate
                 doubles      boundaries
                      \        /
                       v      v
                  Run tests and refactor
~~~

## 11. Common mistakes

**Equating unit tests with a single class.** A small group of pure objects can together form the unit under test. Choose scope based on behavior and boundaries, not purely on class count.

**Thinking solitary tests are always better.** Isolation helps localize faults, but over-mocking can make tests brittle and leave real collaborator implementations untested.

**Thinking sociable tests replace integration tests.** In-memory objects do not prove that SQL queries, transactions, serialization, or network connections work properly.

**Mocking every dependency out of habit.** Pure objects and value objects can usually be constructed easily for real. Mocking them can lengthen tests without increasing confidence.

**Using real objects for external side effects.** Calling a real payment gateway or sending real emails in unit tests can incur costs and produce flaky results. Control that boundary with test doubles.

**Checking interactions instead of behavior.** Verification is only useful when the call is part of the contract. For calculation rules, prefer verifying outcomes.

**Creating overly large collaborator groups.** A test using many services and states can become a hard-to-diagnose integration test. Split groups along meaningful boundaries.

## 12. Self-check list

- [ ] The test describes an observable behavior.
- [ ] I have clearly identified the component or group of collaborators under test.
- [ ] Pure, simple, and deterministic objects are used for real when appropriate.
- [ ] External or hard-to-control dependencies are replaced with appropriate test doubles.
- [ ] Solitary tests only verify interactions belonging to the contract.
- [ ] Sociable tests do not pull in external infrastructure beyond the required scope.
- [ ] Assertions check meaningful outcomes without locking down implementation details.
- [ ] Dedicated integration tests exist where real databases, networks, or brokers must be verified.
- [ ] Tests run reliably, independently, and reproducibly.
- [ ] The chosen test boundary lets readers quickly understand the cause on failure.

Solitary testing and sociable testing are two ways of choosing boundaries for unit tests. Solitary testing helps control dependencies and isolate a component's responsibility. Sociable testing helps verify that real objects collaborate to produce business behavior. Combining them with integration tests at infrastructure boundaries yields fast feedback, understandable tests, and appropriate confidence for the Red–Green–Refactor cycle.
