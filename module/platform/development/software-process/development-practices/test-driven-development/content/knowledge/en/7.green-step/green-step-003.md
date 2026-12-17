# Distinguishing the Fake It Technique in TDD from Fake Objects Used in Testing

In Test-Driven Development (TDD), the name **Fake It** usually refers to an implementation technique in the Green step: writing the simplest code to make the current test pass, sometimes by just returning a fixed value. When more independent tests are added, the developer uses the new examples to determine how the implementation should be generalized. This technique often goes hand in hand with **Triangulation**—adding examples to force code to reflect the rule rather than just matching one case.

The word "fake" also appears in the term **fake test double**: an object that replaces a real dependency in tests, with a simple implementation that still performs part of the real behavior, such as an in-memory data store. These two uses are related to testing practice but refer to two different things. Fake It is an incremental way of writing production code; a fake test double is a type of supporting test object.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, accurately distinguishing these two concepts helps learners execute Red–Green–Refactor intentionally, choose appropriate implementation approaches, and manage dependencies with test doubles without confusing them with the Fake It technique.

## What Is Fake It in TDD?

Fake It is a way of getting through the Green step with a minimal implementation that satisfies the failing example. If the first test requires a method to return `5`, the initial implementation might simply be `return 5;`. The immediate goal is to verify that the test loop works and establish a basis for adding the next example.

For example, suppose a business rule is confirmed: orders with an eligible subtotal of 500,000 VND or more receive a 5% discount, while lower orders receive no discount. Start with a test for the exact threshold:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyTest {
    @Test
    void appliesFivePercentAtMinimumEligibleSubtotal() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(5, policy.rateFor(500_000L));
    }
}
```

If the class does not exist yet, create the minimal signature so the test compiles. When run, the test must be Red because the result does not equal `5`. To turn Green, a Fake It approach is:

```java
final class DiscountPolicy {
    int rateFor(long subtotal) {
        return 5;
    }
}
```

The current test turns green. However, the code above only matches the existing example; it does not yet express the full rule. That is revealed when adding an independent test for an order below the threshold:

```java
@Test
void returnsZeroBelowMinimumEligibleSubtotal() {
    DiscountPolicy policy = new DiscountPolicy();

    assertEquals(0, policy.rateFor(499_999L));
}
```

When running both tests, the `return 5;` implementation no longer satisfies the requirements. This feedback indicates that we need to generalize based on the input:

```java
final class DiscountPolicy {
    int rateFor(long subtotal) {
        return subtotal >= 500_000L ? 5 : 0;
    }
}
```

Two independent examples force the code to express the threshold condition. Next, tests can be added for negative values, other discount tiers, or other edge cases when they belong to the requirements. Each new example provides additional evidence to determine which part of the implementation needs to change.

Fake It does not mean keeping code that returns constants in production. It is a temporary step in the TDD loop. When new evidence arrives, the code must be adjusted to satisfy all confirmed behaviors.

## How Does Fake It Differ from Obvious Implementation and Triangulation?

In TDD, there are several approaches to turning a Red test into Green:

| Technique | How it works | When appropriate |
|---|---|---|
| Fake It | Write the simplest implementation matching the current test, possibly a fixed value | When you want to keep steps small and let the next example drive generalization |
| Obvious Implementation | Write the algorithm or rule right away when the developer already understands it clearly | When the implementation is simple, obvious, and low-risk |
| Triangulation | Add an independent example that makes a single-case solution no longer sufficient | When more evidence is needed to discover the general rule |

These three approaches can be combined in the same process. Fake It helps reach green quickly for one example; Triangulation provides additional examples to force generalization; Obvious Implementation fits when the rule is already clear and can be implemented directly without a temporary placeholder step.

There is no rule that every TDD cycle must start with `return 0` or a fixed value. If a test already describes the rule clearly and the algorithm is very simple, direct implementation can be the better choice. The value of TDD lies in frequent feedback and verified changes, not in deliberately writing naive code.

## What Is a Fake Test Double?

A fake test double is an object that replaces a real dependency in tests, featuring a simple yet working implementation. For example, instead of connecting to a database in every unit test, a team can use an in-memory data store to support save and lookup operations.

Suppose an ordering service depends on a repository:

```java
import java.util.Optional;

interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(String id);
}
```

In tests, a fake repository can be used:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(id));
    }
}
```

This fake genuinely stores and finds orders in memory. It is not a production database, but it provides the behavior needed to test the service without depending on external servers or data. Tests can instantiate an `InMemoryOrderRepository`, pass it into the service via the constructor, execute operations, and verify results.

A fake test double typically has these characteristics:

- Has an implementation that executes part of the dependency's contract.
- Is usually simpler than the real system and can run in the test process.
- Makes tests fast, repeatable, and less dependent on the environment.
- May store state in memory or simulate a simple mechanism.
- Needs to be tested enough to ensure its behavior fits its intended use.

A fake repository does not prove that SQL queries, transactions, or connection configurations of the real database work properly. Those require integration tests against the real storage system or an appropriate test environment.

## Distinguishing Fake It from a Fake Test Double

| Criterion | Fake It in TDD | Fake test double |
|---|---|---|
| Nature | A coding technique in the Green step | An object replacing a dependency in tests |
| Goal | Make the current test pass with a small implementation step, then generalize | Isolate the component under test from real dependencies |
| Typical location | Production code under development | Supporting code in the test source set |
| Example | Temporarily returning `5` to pass a discount rate test | A repository storing orders in a `HashMap` |
| Change over time | Replaced or expanded as new tests arrive | Reused across many tests until no longer suitable |
| Question to answer | "What minimal code makes the current example pass?" | "What simple implementation can replace the real dependency?" |

The only similarity lies in the idea of simplification during development and testing. You should not call `return 5;` a fake repository, nor think a fake test double is the Fake It technique. A fake test double can be used even when the production code is written with Obvious Implementation; conversely, Fake It can be applied in a class with no external dependencies at all.

## Related Types of Test Doubles

Fake is one of the test double types commonly mentioned alongside dummy, stub, spy, and mock. They serve different purposes:

| Type | Role | Example |
|---|---|---|
| Dummy | Passed in but not used in the test scenario | A placeholder object for a required parameter |
| Stub | Returns predefined data | A lookup service that always returns a sample customer |
| Fake | Has a simple but working implementation | An in-memory repository |
| Spy | Records how an object was called | A recorder counting how many notifications were sent |
| Mock | Sets up and verifies expected interactions | Verifying the payment gateway received the right amount |

Not every test double is a fake. A stub usually only provides canned answers, whereas a fake has simple executable logic. A mock focuses on verifying interactions. Choosing which type to use depends on what needs to be verified and the dependency boundaries of the component.

## Combining Fake It with Dependency Injection

Dependency injection is a way of passing dependencies into an object from the outside, usually via a constructor or method. It makes it possible to replace real dependencies with test doubles in tests.

For example, an order service receives a repository via its constructor:

```java
final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    void place(Order order) {
        repository.save(order);
    }
}
```

In tests, an `InMemoryOrderRepository` can be passed into `OrderService`. The test then focuses on the service's behavior, while the fake repository provides simple storage. That is using a fake test double.

While writing `OrderService` itself using TDD, a developer can still use Fake It if the first test only asks for a simple result. Both techniques can appear in the same project, solving two separate problems: one controls the progression of production code, and the other controls dependencies in tests.

## When Should You Use Fake It?

Fake It is useful when:

- The current test describes a small behavior with a clear expected value.
- The developer does not yet need or want to decide on the general algorithm immediately.
- Follow-up examples can be added to verify how the code generalizes.
- The temporary step is small, easy to understand, and easy to replace.
- Moving step by step helps discover the API or clarify the design.

Do not apply Fake It mechanically:

- If the algorithm is already obvious, returning a constant and adding extra tests brings no value.
- Without follow-up examples or checking related branches, the code may stay stuck matching only the first test.
- Do not leave placeholder code in production once new requirements prove it is no longer correct.
- Do not write extra tests just to force a known solution into unnecessary steps.
- Do not use Fake It to hide unclear requirements; expected outcomes must still be confirmed.

Fake It can help beginners understand working in small loops. However, it must be made clear that code returning constants is an intentional transitional step, not a finished design.

## Common Mistakes When Confusing the Two Concepts

- **Calling every mock or stub object Fake It:** Fake It is an implementation technique; a fake is a type of test double. Use the right terms to communicate accurately.
- **Thinking Fake It allows keeping placeholder code:** code must be generalized as more examples arrive and must satisfy all related tests.
- **Using a fake repository to prove the real database works:** a fake only verifies component behavior under simulated storage; integration tests are needed for the real database.
- **Confusing stubs with fakes:** stubs usually return predefined data, while fakes have a working implementation, albeit simple.
- **Building overly complex fakes:** if a fake simulates nearly the entire real system, it becomes a second system to maintain. Implement only the part of the contract that tests need.
- **Mocking every dependency:** excessive mocking couples tests to internal details. Choose fake, stub, or mock based on the behavior to be verified.
- **Not verifying fake compatibility:** a fake can diverge from real behavior. For critical contracts, consider running the same contract test suite against both the fake and the real adapter.

## Practical Workflow and Checklist

When executing the Green step, follow this sequence:

1. Read the Red test and identify the exact behavior that needs to pass.
2. Choose Obvious Implementation if the solution is clear; if you need to keep steps small, you can Fake It.
3. Re-run the test to confirm the green state.
4. If using Fake It, add the next independent example to test and generalize the rule.
5. When the component needs external dependencies, identify the boundaries and choose an appropriate test double; use a fake test double if a simple working implementation is needed.
6. Refactor when related tests are all green, and re-run them after changes.
7. Add integration tests for behaviors that a fake cannot verify, such as queries or communication with real systems.

Before ending the cycle, check:

- [ ] Code in the Green step satisfies the current test.
- [ ] If Fake It was used, there is a plan to verify with the next example and temporary code is not mistaken for a complete implementation.
- [ ] The fake test double (if any) has a clear contract and scope of use.
- [ ] Tests do not depend on external services or unstable environment data.
- [ ] Limitations of the fake compared to the real system have been identified.
- [ ] Refactoring does not change confirmed behavior.

## Conclusion

Fake It in TDD is a technique for making a current test pass with the simplest implementation, then using new examples to generalize the code. A fake test double is an object that replaces a real dependency with a simple working implementation, commonly used as an in-memory data store. Distinguishing these two concepts helps teams apply Fake It at the right time in Red–Green–Refactor, select test doubles for the right purpose, and know when integration tests against real systems are needed.
