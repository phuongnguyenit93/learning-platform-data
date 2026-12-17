# The Inside-Out Approach for Business Logic

In Test-Driven Development (TDD), a team can start a feature from several different points. With the **inside-out** approach, developers begin at the business core: the rules, calculations, invariants, and domain models that can be expressed independently of databases, networks, or user interfaces. After those core behaviors are tested and implemented, the team expands outward to the application layer, communication ports, and infrastructure adapters.

This approach works well when the main value of a feature lies in clearly definable business rules, such as pricing, discounts, authorization, fee calculation, or state transitions. It helps the team clarify domain decisions before wiring them to external systems. However, "inside-out" does not mean designing the entire domain model upfront, nor does it mean writing tests for every tiny helper function. Each Red–Green–Refactor cycle should still focus on a meaningful behavior.

In the module **Practicing Test-Driven Development with the Red–Green–Refactor Cycle**, this approach helps learners use JUnit to describe business rules, evolve the domain model through examples, and then connect that model to use cases and adapters. Tests are written first at a meaningful boundary, minimal code is added to turn tests green, and the design is improved as understanding grows.

## The idea behind the inside-out approach

An application can often be viewed in layers of responsibility:

- **Domain core:** business-meaningful data models, rules, policies, and invariants.
- **Application / use case layer:** orchestrates a user or system action, invokes domain rules, and coordinates dependencies.
- **Ports and adapters:** communicates with databases, APIs, queues, file systems, or user interfaces.

Inside-out starts from behavior in the domain core. Once a rule is clear and protected by tests, the application layer can use that rule. The team then adds adapters and integration tests to verify real boundaries.

```mermaid
flowchart TD
    A[Test domain rules] --> B[Domain models and policies]
    B --> C[Orchestrating use cases]
    C --> D[Ports and adapters]
    D --> E[Integration tests and end-to-end flows]
```

The arrows show the direction in which scope expands. In practice, each layer can still return to its own Red–Green–Refactor cycle; you do not need to finish every inner layer before writing tests in outer layers.

## Starting from an observable business rule

The starting point should be a decision that users, the business, or other components care about. For example:

- Members receive a discount when the order total reaches a threshold.
- Product quantities must be positive integers.
- An order may transition from `PENDING` to `PAID` only when payment conditions are valid.
- Shipping fees vary by region and total order value.
- A user can access a resource only if they hold the corresponding permission.

Describe the rule with input data and expected outcomes. If the rule has a threshold, identify values just below, equal to, and just above the threshold. If there are multiple conditions, test each condition independently before testing combinations. This framing produces clear examples for writing the first test.

Avoid starting with an overly tiny utility method just because it is easy to test if that method does not represent domain behavior. For instance, testing a string-concatenation function can be useful, yet it does not necessarily help clarify pricing rules. Choose a behavior at the business level small enough to finish in a short iteration.

## Example: an order discount policy

Suppose a store has the following rules:

- Each order line has a product ID, unit price, and quantity.
- An order must have at least one line.
- Unit price must not be negative and quantity must be greater than zero.
- Members receive a 10% discount when the subtotal reaches at least 500,000 VND.
- Non-members or orders below the threshold receive no discount.

The discount rule does not require network or database access. This is a suitable starting point for inside-out.

### Writing the first test for the domain rule

Before implementing `DiscountPolicy`, write a test describing eligibility for the discount:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void givesMemberDiscountWhenSubtotalReachesThreshold() {
        var order = new Order(
                List.of(new OrderLine("SKU-1", 500_000, 1)), true);
        var policy = new DiscountPolicy();

        int discount = policy.discountFor(order);

        assertEquals(50_000, discount);
    }
}
```

At the time of writing the first test, `Order`, `OrderLine`, and `DiscountPolicy` may not exist yet. The test will not compile or pass yet. Create the minimal declarations needed and run the test to observe the Red state caused by the unimplemented discount behavior. Do not treat JUnit configuration errors or wrong-import compile errors as Red evidence for the requirement.

### Implementing the minimal domain model

The domain model enforces basic invariants and computes the subtotal from the order lines:

```java
import java.util.List;

record OrderLine(String productId, int unitPrice, int quantity) {
    OrderLine {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("productId is required");
        }
        if (unitPrice < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        productId = productId.strip();
    }

    int lineTotal() {
        return Math.multiplyExact(unitPrice, quantity);
    }
}

record Order(List<OrderLine> lines, boolean member) {
    Order {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("order must contain at least one line");
        }
        lines = List.copyOf(lines);
    }

    int subtotal() {
        int total = 0;
        for (OrderLine line : lines) {
            total = Math.addExact(total, line.lineTotal());
        }
        return total;
    }
}
```

`OrderLine` protects the rules of an individual line. `Order` protects the non-empty order condition and calculates the subtotal across lines. `Math.multiplyExact` and `Math.addExact` ensure integer overflow raises an error rather than silently producing an incorrect total. The example uses integers in the smallest currency unit so calculations are deterministic; real systems must clearly specify currency units, rounding rules, and value limits.

The discount policy is implemented separately:

```java
final class DiscountPolicy {
    int discountFor(Order order) {
        int subtotal = order.subtotal();
        if (order.member() && subtotal >= 500_000) {
            return subtotal / 10;
        }
        return 0;
    }
}
```

After the first test turns green, add tests for other key cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void givesNoDiscountBelowThreshold() {
        var order = new Order(
                List.of(new OrderLine("SKU-1", 499_999, 1)), true);

        assertEquals(0, policy.discountFor(order));
    }

    @Test
    void givesNoDiscountToNonMemberAtThreshold() {
        var order = new Order(
                List.of(new OrderLine("SKU-1", 500_000, 1)), false);

        assertEquals(0, policy.discountFor(order));
    }

    @Test
    void rejectsAnOrderWithoutLines() {
        assertThrows(IllegalArgumentException.class,
                () -> new Order(List.of(), true));
    }

    @Test
    void rejectsAZeroQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new OrderLine("SKU-1", 100_000, 0));
    }
}
```

The tests focus on the domain contract: discount threshold, membership status, and data invariants. They do not need to mock a repository or HTTP client because the rules do not yet depend on those systems.

### Refactoring as domain understanding grows

Once tests are green, you can consider changes such as giving the threshold a clearer name, turning the discount percentage into domain configuration, or moving the calculation to a policy object with its own responsibility. Every change must keep existing tests green.

Do not create abstractions just to make an example look generic. If the store only has one threshold and one discount rate, named constants may suffice. When the business adds multiple membership tiers, promotion types, or validity windows, new tests will guide splitting the policy into suitable components.

## Expanding to the application layer

Once the domain rule is usable, the application layer orchestrates a use case. For example, `CreateQuoteService` receives an order, asks the policy to calculate the discount, creates a quote, and saves the quote via a repository.

```java
record Quote(String orderId, int subtotal, int discount, int amountDue) {}

interface QuoteRepository {
    void save(Quote quote);
}

final class CreateQuoteService {
    private final DiscountPolicy discountPolicy;
    private final QuoteRepository quotes;

    CreateQuoteService(DiscountPolicy discountPolicy, QuoteRepository quotes) {
        this.discountPolicy = discountPolicy;
        this.quotes = quotes;
    }

    Quote create(String orderId, Order order) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        int subtotal = order.subtotal();
        int discount = discountPolicy.discountFor(order);
        Quote quote = new Quote(orderId.strip(), subtotal, discount,
                Math.subtractExact(subtotal, discount));
        quotes.save(quote);
        return quote;
    }
}
```

The use case does not rewrite the discount rule itself. It coordinates data and saves the result. The `QuoteRepository` boundary allows tests to replace the storage with a fake.

A small fake repository:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryQuoteRepository implements QuoteRepository {
    private final Map<String, Quote> quotes = new HashMap<>();

    @Override
    public void save(Quote quote) {
        quotes.put(quote.orderId(), quote);
    }

    Optional<Quote> findByOrderId(String orderId) {
        return Optional.ofNullable(quotes.get(orderId));
    }
}
```

The application-layer test verifies that the result is computed by the domain policy and saved through the repository:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CreateQuoteServiceTest {
    @Test
    void createsAndStoresQuoteUsingDomainDiscountPolicy() {
        var repository = new InMemoryQuoteRepository();
        var service = new CreateQuoteService(new DiscountPolicy(), repository);
        var order = new Order(
                List.of(new OrderLine("SKU-1", 500_000, 1)), true);

        Quote quote = service.create("ORD-42", order);

        assertEquals(new Quote("ORD-42", 500_000, 50_000, 450_000), quote);
        assertEquals(quote, repository.findByOrderId("ORD-42").orElseThrow());
    }
}
```

At this layer, the fake repository lets you verify orchestration and state persistence without starting a database. There is no need to mock `DiscountPolicy` if the policy is a lightweight, deterministic domain object that already has its own tests. Using real objects usually helps tests express the business flow more clearly.

## Expanding to adapters and integration testing

Once the use case works with the repository contract, the application can provide a real database adapter. At this step, the testing question shifts: it is no longer only "is the discount rule right?" but also "does the adapter save and read quotes properly?".

Appropriate tests at the boundary include:

- Integration tests confirming that quotes map cleanly to tables and read back with exact values.
- Transaction tests if saving a quote involves multiple operations that must be atomic.
- Uniqueness constraint tests if `orderId` must be unique.
- API or end-to-end tests for a critical quote-creation flow through the real interface.

Do not use fakes to conclude that SQL, ORM mapping, or transactions work. Fakes only simulate the contract in memory. At least one set of integration-level tests is needed to protect adapters and infrastructure configuration.

## How does inside-out differ from outside-in?

Both approaches can be used with TDD and both are valuable. The main differences lie in the starting point and how design is discovered:

| Aspect | Inside-out | Outside-in |
| --- | --- | --- |
| Starting point | Core domain rules, models, or policies | Use case behavior or user requirement |
| First question | Which business rules must hold true? | What must the user or external system observe? |
| Development flow | Test and build the domain core, then wire outer layers | Test the outer flow, create substitute collaborators, then implement inward |
| Common test doubles | May use few in the pure core; uses fakes/stubs at the application layer | Often uses mocks/stubs to drive unimplemented collaborators |
| Strengths | Clarifies domain policies and invariants | Clarifies user flows and coordination among components |
| Risks | May evolve a domain model disconnected from real needs | May create many mocks and couple tests to current interactions or structure |

Neither approach is universally better. For systems heavy on calculation rules, policies, or domain state, inside-out is often a natural starting point. For features whose value lies mainly in orchestration flows, integrations, or user experience, outside-in can help define overall behavior earlier. Teams can also combine them: start from a use case to understand scope, then develop a complex domain rule inside-out.

## How to run an inside-out cycle

A practical workflow can be broken into small steps:

1. **Pick a domain rule:** draw it from requirements or a concrete business example, not an arbitrary utility function.
2. **Write the first behavior test:** prepare representative data and assertions describing the expected outcome.
3. **Confirm Red for the right reason:** the test must fail because the behavior does not exist or is incorrect, not because of a broken test environment.
4. **Write minimal domain code:** create the value object, aggregate, or policy needed to make the test green.
5. **Add boundary tests:** check thresholds, missing data, invalid states, and conditions affecting the decision.
6. **Refactor the domain core:** improve names, responsibilities, and invariants while keeping tests green.
7. **Use the rule in a use case:** add orchestration and test the application layer with dependencies injected via constructor.
8. **Wire adapters:** implement repositories or communication ports, then write integration tests where real infrastructure exists.

Each step can repeat as needed. If building the use case reveals an incomplete domain rule, go back to add domain tests and refine the implementation. Do not treat the initial class diagram as a fixed design.

## When should you choose inside-out?

Inside-out is usually a good fit when:

- The feature contains clear business rules expressible in terms of inputs and outputs.
- The domain model has invariants or calculations that must be protected during changes.
- Most risk lies in business decisions rather than interfaces or integration protocols.
- The core can be tested with deterministic data without starting infrastructure.
- The team needs to understand the rules deeply before deciding how data is stored or presented.

Suitable examples include discount calculation, fee calculation, loan eligibility checks, entitlement rules, state transition rules, and booking schedule handling.

## When is inside-out not the best starting point?

There are situations where the business core is still unclear or the primary value lies in integration:

- Requirements are exploratory and the team does not yet know which behaviors truly matter.
- The feature mainly connects existing services or orchestrates existing workflows.
- An external interface or protocol dictates data structures and processing flow.
- The biggest risks lie in integration, authorization, configuration, or adapter error handling.
- Building a detailed domain model before having real examples easily leads to speculative design.

In these cases, start with a use case test or a short exploratory experiment to understand the flow. Afterward, once a domain rule emerges clearly enough, you can switch to inside-out for that rule.

## Mistakes to avoid

### Building the entire model before having tests

Inside-out is not a license to design every entity, service, and interface upfront. Let tests drive each small piece. Only add a domain concept when a behavior requires it.

### Starting too deep in technical details

A string-parsing or date-conversion function may be easy to test, yet may not represent a business rule. Pick a behavior meaningful to users or system policy.

### Testing private methods instead of domain behavior

Do not widen the visibility of private methods just to test them directly. Test behavior through the public API of a value object, aggregate, or policy. If a rule cannot be observed through the contract, review the boundaries and design.

### Pulling infrastructure into the domain core

If a policy creates an HTTP client or queries a database directly, domain tests become slow and hard to isolate. Move dependencies out to the application layer via interfaces or ports, keeping domain rules focused on data and business decisions.

### Testing only units and skipping integration

A green domain core does not prove that adapters save data properly or that APIs exchange the right protocol. Add integration tests at critical boundaries and a few end-to-end tests for essential flows.

### Locking down the design too early

When new cases are added, you may discover an initial policy needs splitting or merging. Refactoring is a normal part of TDD. Keep tests focused on behavior so structure can change without rewriting the entire test suite.

## Evaluating quality during inside-out development

After a few iterations, check:

- Are domain rules expressed by tests with concrete data and meaningful assertions?
- Do tests cover key boundary conditions and invariants?
- Does the domain model maintain clear responsibilities without infrastructure dependencies?
- Does the use case orchestrate behavior instead of duplicating domain rules?
- Are dependencies passed across clear boundaries and replaceable in tests?
- Do fakes or stubs simulate the necessary contracts accurately?
- Do adapters have integration tests verifying properties that fakes cannot prove?
- Does refactoring keep all related tests green and make the design easier to understand?

Do not use test count or code coverage percentage as your sole yardstick. A small test suite verifying the right rules, edge cases, and key contracts can be more valuable than many repetitive tests or tests checking internal details.

## Practice roadmap

| Stage | Exercise | Signs of completion |
| --- | --- | --- |
| 1. Pick a domain rule | Write examples for discounts, fees, or state-transition conditions | Inputs, conditions, and observable outcomes are identified |
| 2. Domain core TDD | Write the first test, confirm Red, implement minimally, and refactor | Rules run independently without mocking infrastructure |
| 3. Boundary testing | Add below/at/above threshold values and invalid data | Tests clarify invariants and business branches |
| 4. Build use case | Call the policy from an application service and save via a port | Use case orchestrates without duplicating domain rules |
| 5. Use test doubles | Add a fake repository or stubs for external dependencies | Application tests are deterministic and do not call real services |
| 6. Test adapters | Connect real adapters in integration tests | Mapping, transactions, and protocols are tested at the right boundary |
| 7. Design review | Refactor the model and re-evaluate test scope | Design is clearer; tests protect behavior rather than internal details |

## Checklist before expanding to outer layers

- At least one concrete domain rule is described by a test.
- The first test failed for the right reason before implementing the behavior.
- Minimal domain code turns the test green, and subsequent important cases are also tested.
- Data invariants are protected in the right places.
- The core does not need to initialize a database, network, or framework to run unit tests.
- The team clearly understands which part is domain logic and which part is orchestration or I/O.

The inside-out approach helps teams build software grounded in observable, verifiable business rules. By starting from the domain core and expanding step by step to use cases and adapters, TDD keeps every decision backed by examples while allowing the design to evolve as the team understands the system more deeply.
