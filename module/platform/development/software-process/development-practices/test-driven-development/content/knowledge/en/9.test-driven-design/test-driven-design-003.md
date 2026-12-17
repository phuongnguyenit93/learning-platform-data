# Separating Responsibilities and Increasing Component Cohesion

In Test-Driven Development (TDD), tests both describe behavior to preserve and provide feedback on design. When a component is hard to test, requires many dependencies to instantiate, or a small change breaks many unrelated tests, that can be a sign the component carries too many responsibilities or its internals are not cohesive.

For the module **Practicing Test-Driven Development with the Red–Green–Refactor Cycle**, the goal is to use failing tests, minimal implementation, and design improvement cycles to build software that is easy to change. Separating responsibilities and increasing cohesion keep tests focused on behavior, reduce unnecessary dependencies, and make refactoring safer.

## What Are Responsibility and Cohesion?

A component has a **responsibility** when it owns a meaningful piece of work in the system. A responsibility should be described by the purpose or policy the component owns, such as calculating an order total, saving an order, or sending a receipt. According to the Single Responsibility Principle (SRP), a component should have one group of reasons to change tied to the same purpose. "One responsibility" does not mean a class may only have one method; what matters is whether its methods serve the same policy together.

**Cohesion** expresses the degree to which internal data and behavior together contribute to a clear purpose. A highly cohesive class can usually be described concisely by one role, and most of its methods use or protect the same set of data and rules. Conversely, a class that prices items, writes data, sends emails, formats reports, and manages login sessions typically has low cohesion.

Cohesion should be considered alongside **coupling**. A cohesive component that depends directly on many concrete services is still hard to change. Design goals are typically:

- Group data and behavior that serve the same purpose into one component.
- Have the component communicate through a small, meaningful, and stable interface.
- Place independently changing details, such as databases, networks, or mail systems, behind dependency boundaries.
- Keep business flows readable and testable without initializing all infrastructure.

Do not split classes just to reduce line count or create one class per method. A new class is useful when it represents an explainable concept, policy, or boundary of change.

## Using Tests to Spot Poor Design

While writing tests, watch for obstacles that emerge. Common signals include:

| Signal | Possible design issue | What to examine |
| --- | --- | --- |
| Wanting to test a calculation requires initializing a database and an HTTP client | Business rules depend directly on infrastructure | Extract pure calculation or inject services via constructor |
| A class has multiple unrelated groups of methods | The class has multiple responsibilities and reasons to change | Group behaviors by policy or business capability |
| An email formatting change causes pricing tests to fail | Parts depend on each other or share state unnecessarily | Separate boundaries and test each part's contract |
| Tests must call many setters to construct a valid state | Object state is hard to control or lacks invariants | Put initialization rules in a constructor or appropriate factory |
| A test needs to mock many internal classes | The flow has too many collaborators or internal structure is exposed | Review boundaries; test behavior at a higher level if appropriate |
| Modifying one method forces updating many tests checking private details | Tests are coupled to implementation instead of behavior | Verify observable outcomes and reduce internal call verification |

These signals are prompts to investigate, not automatic rules to split classes. For instance, an orchestrating service can call a repository and a notification service while still having the clear responsibility of executing the "place order" use case. The problem arises when the orchestrator also owns pricing rules, persistence details, email formatting, and notification delivery mechanisms.

## Example: Separating Responsibilities in an Order Placement Flow

Suppose an e-commerce application has a `CheckoutManager` class. This class validates the cart, calculates the total, saves the order, and sends a receipt. When all logic lives in one class, changing pricing rules can affect persistence code; changing the email provider can force the team to edit the order processing class. Testing this class also requires multiple dependencies at once.

A sketch of the initial design might look like this:

```java
class CheckoutManager {
    Order placeOrder(Cart cart) {
        validate(cart);
        int total = calculateTotal(cart);
        Order order = new Order(cart.customerEmail(), cart.items(), total);
        database.insert(order);
        emailClient.send(order.customerEmail(), formatReceipt(order));
        return order;
    }

    // validate, calculateTotal, formatReceipt and other details...
}
```

This is a condensed example illustrating multiple reasons to change concentrated in one class. Responsibilities can be split by purpose:

- `OrderTotalCalculator` owns the policy for calculating the total from cart lines.
- `OrderRepository` defines how orders are saved and retrieved at the contract level.
- `ReceiptSender` defines the requirement to send a receipt.
- `PlaceOrderService` orchestrates the use case: checking required data, calculating the total, creating the order, saving the order, and requesting receipt delivery.

Responsibility diagram after splitting:

```mermaid
flowchart TD
    A[PlaceOrderService] --> B[OrderTotalCalculator]
    A --> C[OrderRepository]
    A --> D[ReceiptSender]
    C --> E[Database adapter]
    D --> F[Email adapter]
```

`PlaceOrderService` still has multiple steps, but those steps serve a single purpose: completing the place-order use case. It does not need to know calculation details, SQL statements, or email delivery protocols. Concrete adapters are wired in at application configuration.

## Splitting Design Step by Step with Red–Green–Refactor

TDD helps separation happen based on confirmed behavior. The following sequence keeps changes small and allows verification after each step.

### 1. Capture existing behavior

Before moving code inside a working component, write tests for external behaviors the system must preserve. For the order placement flow, examples might include:

- A valid order is created with the correct total.
- The order is saved before the receipt is sent.
- An empty cart or invalid data is rejected according to agreed rules.
- If saving the order fails, the system does not send a receipt for an unsaved order.

These tests are characterization tests when they record the behavior of the current system. They create a safety net before changing structure. If current behavior is wrong, define the desired behavior and write tests expressing that change instead of accidentally locking in old bugs.

### 2. Create a test for a rule that can stand alone

The total amount is a calculation that can be tested without a database or email. Placing it in a small component keeps tests focused on input data and results.

```java
import java.util.List;

record CartLine(int unitPrice, int quantity) {}

final class OrderTotalCalculator {
    int calculate(List<CartLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("cart must not be empty");
        }

        int total = 0;
        for (CartLine line : lines) {
            if (line.unitPrice() < 0 || line.quantity() <= 0) {
                throw new IllegalArgumentException("invalid cart line");
            }
            total = Math.addExact(total,
                    Math.multiplyExact(line.unitPrice(), line.quantity()));
        }
        return total;
    }
}
```

JUnit 5 tests describe valid, empty, and data-boundary cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {
    private final OrderTotalCalculator calculator = new OrderTotalCalculator();

    @Test
    void calculatesTotalAcrossCartLines() {
        var lines = List.of(new CartLine(120, 2), new CartLine(50, 1));

        assertEquals(290, calculator.calculate(lines));
    }

    @Test
    void rejectsEmptyCart() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(List.of()));
    }

    @Test
    void rejectsNonPositiveQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(List.of(new CartLine(100, 0))));
    }
}
```

In a real TDD cycle, write each test first, confirm it fails due to missing behavior, and then implement the minimal code to turn the test green. Afterward, you can refactor variable names, iteration style, or data representation without changing the contract. `Math.multiplyExact` and `Math.addExact` turn integer overflow into explicit errors rather than silently returning wrong results.

The example uses integers to focus on responsibility boundaries. In a real application, define currency units and accurate monetary representation; do not use floating-point numbers for monetary calculations. You can use integers in the currency's smallest unit or `BigDecimal` with clearly specified rounding rules.

### 3. Put external dependencies behind interfaces

Define contracts for operations involving I/O. Contracts should express what the use case needs without exposing details of a specific library or database.

```java
import java.util.List;

interface OrderRepository {
    void save(Order order);
}

interface ReceiptSender {
    void send(Order order);
}

record Order(String customerEmail, List<CartLine> lines, int total) {
    Order {
        lines = List.copyOf(lines);
    }
}
```

`OrderRepository` does not require the business class to know SQL statements, tables, or database types. `ReceiptSender` does not require the business class to know the email provider, MIME format, or authentication details. Those details belong to the adapters implementing the two interfaces.

### 4. Keep the orchestrating class focused on the use case

```java
import java.util.List;

final class PlaceOrderService {
    private final OrderTotalCalculator calculator;
    private final OrderRepository orders;
    private final ReceiptSender receipts;

    PlaceOrderService(OrderTotalCalculator calculator,
                      OrderRepository orders,
                      ReceiptSender receipts) {
        this.calculator = calculator;
        this.orders = orders;
        this.receipts = receipts;
    }

    Order place(String customerEmail, List<CartLine> lines) {
        if (customerEmail == null || customerEmail.isBlank()) {
            throw new IllegalArgumentException("customer email is required");
        }

        int total = calculator.calculate(lines);
        Order order = new Order(customerEmail, lines, total);
        orders.save(order);
        receipts.send(order);
        return order;
    }
}
```

Constructor injection clarifies the required collaborators and lets tests substitute dependencies. The sequence in the method also expresses policy: only request sending a receipt after saving succeeds. If `save` throws an exception, `receipts.send` is not executed.

### 5. Test the contract of the orchestrating class

You can use a fake repository that stores orders in memory and a test double that records receipts. These substitutes are simple enough to control in unit tests:

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}

final class RecordingReceiptSender implements ReceiptSender {
    private final List<Order> sent = new ArrayList<>();

    @Override
    public void send(Order order) {
        sent.add(order);
    }

    List<Order> sentOrders() {
        return List.copyOf(sent);
    }
}
```

The following test verifies the business outcome and boundary effects:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    @Test
    void savesOrderAndRequestsReceiptForValidCart() {
        var repository = new InMemoryOrderRepository();
        var sender = new RecordingReceiptSender();
        var service = new PlaceOrderService(
                new OrderTotalCalculator(), repository, sender);
        var lines = List.of(new CartLine(120, 2), new CartLine(50, 1));

        Order placed = service.place("buyer@example.test", lines);

        assertEquals(290, placed.total());
        assertEquals(List.of(placed), repository.savedOrders());
        assertEquals(List.of(placed), sender.sentOrders());
    }
}
```

The fake repository inspects persisted data according to the contract. The recording sender indicates that the request to send a receipt was dispatched. The test does not need to know which private helper `PlaceOrderService` calls to compute totals or format emails; it verifies outcomes and effects meaningful to the use case.

In a real project, you can add a test for persistence failure to confirm a receipt is not sent if saving fails. A fake repository can be configured to throw an exception on save. Failure policies must be clearly defined: if sending the email fails after saving, the order already exists and the system may need a retry or outbox mechanism. That is a business and architectural decision that should be described with tests rather than silently swallowing exceptions.

## Choosing Boundaries to Increase Cohesion

When considering splitting a component, ask the following questions:

1. **What is the component's purpose?** Can its role be described in one specific sentence? If you have to list several unrelated tasks, look for responsibility groups.
2. **What causes the component to change?** If pricing rules, data persistence, and the email provider change independently, they likely belong behind different boundaries.
3. **Which data and behaviors usually change together?** Keep them close to protect invariants and avoid passing data through unnecessary layers.
4. **Which dependencies are external details?** Databases, HTTP clients, system clocks, file systems, and notification services usually need to sit behind a replaceable boundary.
5. **Can tests be expressed via the public contract?** If you have to inspect private fields or internal method call order, reconsider test granularity and design boundaries.
6. **Does the split make the system easier to understand?** If you need many pass-through classes just forwarding calls back and forth, boundaries may be too small or misplaced.

A well-cohesive component does not have to be tiny. For example, `OrderTotalCalculator` can hold several helper methods as long as they work together to implement the total-calculation policy. Similarly, an orchestrating class can call multiple collaborators if all steps belong to one use case. Class length or method count is only a secondary signal; purpose and reasons to change are the primary criteria.

## Ways of Splitting Responsibilities That Backfire

### Splitting classes too early

If rules are not yet understood, creating many interfaces and abstract layers can make the execution flow hard to follow. Start with a test expressing behavior, observe actual change points, and split when there is a reason. A pure function may suffice; there is no need to build services, factories, and interfaces around every small calculation.

### Creating classes just to forward calls

A class with no policy, data, or independent reason to change that merely delegates to a matching method on another class adds unnecessary indirection. Before keeping such a class, explain its role in the model or architectural boundary.

### Sharing mutable state across multiple components

If multiple classes mutate the same object or set of global variables, responsibilities become unclear and execution order can affect results. Limit state ownership, pass required data via parameters, and prefer immutable objects where appropriate.

### Mocking too deeply into internal structure

Mocking every method of every collaborator can make tests fail when merely reorganizing code. Use real objects for lightweight, deterministic components; use fakes for in-memory storage; use mocks when you need to verify a boundary interaction; use integration tests to verify adapters against real infrastructure. Each test level answers a different question.

### Confusing SRP with putting everything in its own class

SRP is not a rule about counting methods or files. A class with multiple operations can still be highly cohesive if they protect a single policy together. Conversely, two small classes can still be tightly coupled and change together for a single reason. Evaluate boundaries by grouping responsibilities and reasons to change, not by size alone.

## Practice Roadmap

Learners can practice separating responsibilities following these steps:

| Step | Activity | Sign of completion |
| --- | --- | --- |
| 1. Read and describe | Pick a class with multiple behaviors; list its purposes and reasons to change | Can explain which groups of tasks the class serves |
| 2. Write behavioral tests | Create tests for observable outcomes before changing structure | Tests run and fail because the right behavior is missing or wrong |
| 3. Extract pure rules | Move a calculation or policy without I/O into a separate component | Can test the rule without initializing infrastructure |
| 4. Separate dependencies | Put storage, network, or notifications behind small interfaces | Can replace dependencies with fakes or stubs in unit tests |
| 5. Refactor the orchestrator | Keep the orchestrating class focused on one use case | Business flow is easy to read; tests focus on contracts |
| 6. Re-evaluate | Run all tests and review coupling, cohesion, and complexity | New boundaries reduce overlapping reasons to change without extra pass-through classes |

When practicing on legacy code, change only one group of responsibilities at a time. If the existing test suite does not yet protect behavior, add characterization tests before moving code. If you cannot test yet because dependencies are instantiated directly inside the class, create a small seam using constructor injection or parameters. After each split, re-run tests and inspect the diff to confirm only structure changed, unless tests are intentionally driving a behavioral change.

## Criteria for Evaluating Refactoring Results

A responsibility split is high quality when:

- Each component has a clear role and explainable reason to change.
- Data and behavior that usually change together are kept together.
- Business rules do not need to know database, network, or external library details.
- Dependencies are passed across clear boundaries and are easy to substitute in tests.
- Tests verify meaningful outcomes and contracts, without locking onto private method names or unnecessary internal ordering.
- The test suite remains stable after refactoring and catches changes that break behavior.
- The new structure is easier to read and does not introduce excessive pass-through classes or purposeless abstractions.

TDD supports this process with continuous feedback: tests help define behavior, writing tests exposes dependencies, and the refactor step allows adjusting boundaries while behavior stays protected. When a component has clear responsibilities, its internals serve that purpose together, and dependencies are controlled, the team can evolve and modify the system with fewer unexpected side effects.
