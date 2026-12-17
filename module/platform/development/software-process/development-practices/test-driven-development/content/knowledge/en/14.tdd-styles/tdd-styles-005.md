# The Outside-In Approach Starting from a User Behavior

In Test-Driven Development (TDD), you can begin designing from a small business rule or from a complete behavior that a user wants to perform. The **Outside-in TDD** approach starts at the boundary closest to the user, describes the outcome they expect, and then progressively moves inward to the components needed to produce that outcome.

Instead of deciding every class, interface, and method upfront, the team writes a test at the user-behavior or application level. While implementing that behavior, internal collaborators and boundaries are gradually discovered. Smaller tests are written for each discovered rule or component, test doubles are used to control external dependencies when needed, and each part is implemented step by step. The outer-layer test continues to confirm that the entire slice still meets the original need.

Outside-in is a style of organizing TDD, often associated with the mockist or London School approach when using mocks to drive collaboration design between objects. However, the core idea is not mocking everything. The core idea is starting from a behavior valuable to the user, discovering the design from the boundary inward, and keeping tests at appropriate levels.

## Learning objectives

After this lesson, you will be able to:

- Explain how Outside-in TDD starts from a user behavior and works inward through application layers.
- Choose a small functional slice with an observable outcome at the outer boundary.
- Write acceptance or application tests before deciding internal structure.
- Use mocks, stubs, or fakes to discover and control collaborators uncovered during implementation.
- Break an outer test down into smaller tests for internal business rules and components.
- Maintain alignment between user-level tests, unit tests, and integration tests.
- Recognize when Outside-in is helpful and when it creates excessive mocks or brittle tests.

## 1. Where does Outside-in TDD begin?

Outside-in begins with the question: **What does the user want to accomplish and how do they recognize success?** The answer can be a user story, a business workflow, an API requirement, or an acceptance criterion.

For example:

> As a customer, I want to place an order from a valid shopping cart and receive an order confirmation once payment is approved.

This is a user-level behavior. It does not yet specify that the application must have `CheckoutController`, `CheckoutService`, `PaymentGateway`, or `OrderRepository`. Those components will be discovered as the team works out how to fulfill the behavior.

A sufficiently clear outer behavior usually identifies:

- The actor and initiating action.
- Preconditions, such as a cart containing valid items.
- What the user sees as the outcome, such as order confirmation details.
- Significant business effects, such as payment being approved and the order saved in the right state.
- Other cases needing distinct feedback, such as declined payment.

### Starting at the right boundary

"Outside" does not necessarily mean driving a real browser or running the entire system through a graphical UI. The outer boundary can be:

- A UI action.
- An HTTP endpoint exposed by the application.
- A CLI command or inbound message.
- An application API used by a caller.
- A business flow spanning multiple components.

Choose a boundary that lets you express the behavior users care about while keeping runtime and setup reasonable. An acceptance test can invoke an in-memory HTTP adapter with fake infrastructure dependencies; it does not always need to launch a browser or connect to a real payment system.

## 2. The outside-in flow

An Outside-in cycle typically moves through these layers:

1. **User behavior:** describe the goal and observable outcome.
2. **Outer test:** create an example crossing the application boundary and verify the overall outcome.
3. **Outer adapter:** implement input handling and translate it into an application request.
4. **Use case or application service:** orchestrate rules and needed collaborators.
5. **Domain rules:** validate, calculate, and transition state according to business policy.
6. **Infrastructure adapters:** connect to databases, payment gateways, email, or other systems.

Not every application has exactly six layers or the same names. This is a mental model for the direction of design discovery. A small application might have only one handler and one domain object; a large system might have many boundaries and adapters.

```mermaid
flowchart TB
    User[User behavior]
    Acceptance[Outer / acceptance test]
    Adapter[Controller or API adapter]
    UseCase[Use case / application service]
    Domain[Domain objects and rules]
    Ports[Collaboration contracts]
    Infra[Infrastructure adapters]
    User --> Acceptance --> Adapter --> UseCase --> Domain
    UseCase --> Ports --> Infra
```

The arrows show how tests and implementation discover responsibilities from the outer boundary inward. When reaching external dependencies, you typically introduce a small contract so application logic can call it without knowing infrastructure details.

### Why is it called "outside-in"?

The team does not need to design the entire internal model upfront. The outer test specifies the required outcome; when implementation starts, you discover that a component is needed and write tests for that component's behavior. This continues inward until the necessary rules are implemented. Afterward, the outer test confirms that all parts work together properly.

## 3. Choosing a small vertical slice

A vertical slice cuts through the parts needed to complete a concrete behavior. It may touch interface, use case, domain, and storage, while implementing only a small portion of functionality.

For checkout, do not start with a huge goal like "build the entire ordering system." Pick one small behavior:

> When a customer submits a valid cart and the payment gateway approves the charge, the application creates a paid order and returns an order ID.

A small slice might include:

- One product type and valid quantity.
- One accepted payment method.
- One order confirmation result.
- One repository capable of saving and reading back orders.

Other rules such as promo codes, regional taxes, multiple shipping methods, refunds, and retry handling can be added in subsequent slices. Choosing a narrow scope keeps the outer test easy to read and reduces the number of collaborators needed.

## 4. Writing the outer test first

Suppose the team has agreed on the scenario:

```gherkin
Scenario: Customer places an order and pays successfully
  Given the customer has a valid shopping cart
  When the customer confirms the order
    And the payment gateway approves the charge
  Then the application returns an order ID
    And the order is saved in PAID status
    And the payment is sent with the exact amount
```

This scenario focuses on the user's outcome and meaningful business effects. It does not require specific internal class or method names.

### Application-level test example with JUnit 5

An outer test can call the application entry point, using controllable fake implementations for external systems:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutAcceptanceTest {
    @Test
    void customerReceivesOrderConfirmationAfterApprovedPayment() {
        CheckoutTestHarness app = CheckoutTestHarness.withApprovedPayment();

        CheckoutResponse response = app.submitCheckout(
                new CheckoutRequest(
                        "CUS-7",
                        List.of(new CartLine("BOOK-1", 2, 5000))));

        assertEquals(201, response.statusCode());
        assertNotNull(response.orderId());
        assertEquals(OrderStatus.PAID, app.findOrder(response.orderId()).status());
        assertEquals(10000, app.lastPaymentRequest().amountInCents());
    }
}
```

`CheckoutTestHarness` is the example's test fixture: it wires the real controller or API adapter, real use case, real domain objects, and fakes for the payment gateway and order repository. Fixture setup details are kept separate so the test expresses behavior. When the first test is written, some types or components may not exist yet; that is the Red state to confirm after creating the minimal skeleton so the test compiles and runs.

This test verifies outcomes observable by the user and external systems: success response, presence of an order ID, order saved as `PAID`, and charge sent with the right total. It does not check whether the controller called a specific helper or whether the service created objects in an internal order that is not part of the contract.

### Ensuring Red is meaningful

When running the first test, you may encounter one of these situations:

- The test does not compile yet because entry points or types do not exist.
- The test compiles but fails because the response is not yet right.
- The test does not run due to JUnit or fixture misconfiguration.
- The test runs but fails because an external dependency has not been substituted or prepared.

Only the case where the test executes and proves the behavior is unmet is the desired Red signal. Compilation or setup errors must be resolved so behavior can be observed before proceeding with TDD.

## 5. Implementing the outer layer and discovering collaborators

Once you have the outer test, implement the layer closest to the user just enough to accept input and forward the request into the application. Along the way, the team will discover the collaborators needed.

For instance, the checkout endpoint needs a use case to process the request. The use case needs to validate the cart, calculate the total, request payment, and save the order. You may discover contracts such as:

- `CheckoutUseCase`: performs the checkout behavior.
- `PaymentGateway`: sends a charge request and receives the result.
- `OrderRepository`: saves and finds orders.
- `Clock`: provides the order creation timestamp if time is part of the behavior.

Do not create every interface upfront. Add a contract when a collaborator genuinely needs to be substituted, controlled, or decoupled from infrastructure details.

### Outer adapter example

```java
class CheckoutController {
    private final CheckoutUseCase checkout;

    CheckoutController(CheckoutUseCase checkout) {
        this.checkout = checkout;
    }

    CheckoutResponse submit(CheckoutRequest request) {
        CheckoutResult result = checkout.execute(request.toCommand());
        return new CheckoutResponse(201, result.orderId());
    }
}
```

The controller translates communication requests into commands and application results into responses. Payment or pricing rules should not live in the controller. When the outer test runs, if the use case does not exist yet, create its contract and continue moving inward.

## 6. Writing tests for the next collaborator

When the outer layer needs a use case, you can write tests for the use case before implementing it. Here, mocks help describe how the service coordinates with its collaborators. Smaller tests do not replace the outer test; they help develop internal logic with fast feedback.

For example, checkout needs to request payment and save the order when the charge is approved. A service test can use mocks:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Test
    void storesPaidOrderWhenPaymentIsApproved() {
        when(paymentGateway.charge("CUS-7", 10000))
                .thenReturn(PaymentResult.APPROVED);

        CheckoutService service = new CheckoutService(paymentGateway, orderRepository);

        CheckoutResult result = service.checkout("CUS-7", 10000);

        assertEquals(CheckoutStatus.COMPLETED, result.status());
        verify(paymentGateway).charge("CUS-7", 10000);
        verify(orderRepository).savePaidOrder("CUS-7", 10000);
    }
}
```

This is a condensed example of using mocks to drive collaboration contracts; exact type signatures are refined during development. In real tests, verify the saved order object or result according to the domain contract rather than keeping an overly generic repository API if the system needs order IDs, line items, or payment details.

Once the service test is red, implement the minimal code for it to call the gateway, handle the result, and save the right state. If you discover a cart-total calculation or quantity rule, continue inward with tests for the domain object or calculation service.

### Do not mock every class

Mocks are useful for defining how a service collaborates across external boundaries. Pure domain objects, value objects, and deterministic calculations should generally be instantiated for real. Mocking every small object causes tests to check implementation rather than business rules.

## 7. Continuing inward to domain rules

Suppose the `CheckoutService` test reveals that the service needs to calculate the cart total. Create a separate test for that rule:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CartTotalTest {
    @Test
    void totalsAllLinesUsingQuantityAndUnitPrice() {
        Cart cart = new Cart(List.of(
                new CartLine("BOOK-1", 2, 5000),
                new CartLine("PEN-2", 3, 1000)));

        assertEquals(13000, cart.totalInCents());
    }
}
```

This domain test needs no knowledge of HTTP, repositories, or payment gateways. It verifies a pure rule: the total is the sum of each line's price times quantity. When the test is red, implement the smallest calculation to turn it green. Next, you can add cases for an empty cart, invalid quantities, or monetary limits per confirmed policy.

Once the domain rule is protected, return to the service test and finally re-run the outer test. Thus, the design is discovered from the outside in while each component still has tests matching its responsibility.

## 8. The role of test doubles in Outside-in

Outside-in frequently uses test doubles at boundaries so outer-layer tests do not have to spin up every real system. Depending on the goal, you can choose:

| Test double | Role in the outside-in approach |
|---|---|
| Mock | Confirm a collaborator is called with contract data or under contract conditions |
| Stub | Supply outcomes such as payment approved or declined |
| Fake | Store data in memory to test application flow state |
| Spy | Observe a real object when needed, though it should be used sparingly |

For example, an outer test might use a fake `OrderRepository` to read the order back after checkout, and a fake `PaymentGateway` to record charges. A service test might use mocks to verify invocation conditions. A separate payment adapter test checks real HTTP requests against a mock server or sandbox environment.

### Keeping test doubles at the right boundaries

A fake repository in an outer test verifies that the application flow creates and saves an order. It does not prove that SQL statements or transactions in the real database adapter are correct. That requires integration tests for the real adapter.

Similarly, a mock payment gateway proves the service requests payment with the specified data. It does not prove the real provider accepts the request. Have appropriate adapter or sandbox tests to verify protocols and error mapping.

## 9. Red–Green–Refactor across layers

Outside-in does not replace the Red–Green–Refactor cycle. It guides the order of discovery: start with an outer test, then repeat the cycle for discovered components.

### Red

Write a test for the user behavior and run it. Then, when a collaborator needs implementation, write a test for that collaborator's behavior and confirm it is red. Every test must fail because the behavior is unmet, not because of a broken environment or test setup.

### Green

Implement the minimal code in the layer under test. When a service test needs a gateway result, use a stub to supply that result. When a domain test needs a calculation, implement the calculation. Run the new test and related earlier tests.

### Refactor

Once both inner and outer tests are green, improve structure: clarify names, separate responsibilities, reduce dependencies, or clean up adapters. Re-run related tests to confirm behavior from the user boundary remains intact.

### Nested cycles

```mermaid
flowchart TD
    A[Write user behavior test] --> B[Run outer test: Red]
    B --> C[Implement minimal outer adapter]
    C --> D{Need internal collaborator or rule?}
    D -- Yes --> E[Write test for next collaborator]
    E --> F[Red: confirm missing behavior]
    F --> G[Green: minimal implementation]
    G --> H[Small refactor and run related tests]
    H --> D
    D -- No --> I[Re-run outer test]
    I --> J[Full slice Green]
    J --> K[Refactor at boundaries if needed]
    K --> L[Re-run outer test and related suite]
```

The diagram shows the outer test maintaining end-to-end focus while inner tests support discovering and implementing each responsibility.

## 10. How do Outside-in and Inside-out differ?

Inside-out TDD typically starts from a small domain rule or object, then combines them into services and user flows. Outside-in starts from user behavior, then moves into the components needed to complete that behavior.

| Aspect | Outside-in | Inside-out |
|---|---|---|
| Starting point | User behavior or acceptance criterion | Small domain rule or object |
| Discovery direction | From application boundary inward | From core component outward |
| First question | What does the user need to accomplish? | What must this rule or object do? |
| Test doubles | Often uses mocks for discovered collaborators | Often uses fewer mocks, preferring real objects in the core |
| Strengths | Keeps alignment with user value and discovers contracts between components | Clarifies the domain model and core rules early |
| Risks | Many mocks, tests coupled to collaboration design, or starting from an overly large scenario | Design may optimize for internal models that do not match user flows yet |

Both approaches can complement each other. A team can start outside to define a valuable slice, then use state verification and real objects when developing internal domain rules. There is no need to force one rigid style onto every kind of feature.

## 11. Benefits of the outside-in approach

### Keeping focus on user needs

The first test describes a valuable outcome, so the team is less likely to build classes and APIs that serve no real behavior. If a change does not help complete the slice, it may not be needed yet.

### Discovering design from real needs

Collaborators and interfaces are introduced when there is a concrete reason. This avoids designing the entire system before having examples proving the need.

### Clarifying contracts between components

When a service needs a payment gateway, the test reveals input data, results, and decline handling. Contracts are designed from the caller's perspective.

### Protecting a complete slice

Outer tests confirm that parts work together to produce the final outcome. Inner unit tests help diagnose failures quickly; outer tests confirm they still work together.

## 12. Limitations and how to avoid misuse

### Outer tests that are too large or too slow

An end-to-end test might need to start a browser, database, broker, and payment service. If every TDD cycle relies on that test, feedback becomes slow. Keep a modest number of high-value acceptance tests at the boundary while running most examples quickly in inner layers.

### Over-mocking

If every object is mocked, tests can become a mirror of current class structure. A refactoring that reorganizes helper methods will fail many tests even when behavior is unchanged. Only mock collaborators at boundaries or interactions belonging to the contract; use real objects for value objects and pure domain rules.

### Specifying design too early with mocks

A mock test can inadvertently require a specific call order or interface before the team understands the behavior. Derive contracts from requirements and observable effects. If two calls can swap order with identical results, do not lock order in tests.

### Testing only the happy path

User behavior can also fail due to bad data, insufficient permissions, or dependency rejections. After the happy-path slice, add high-risk scenarios such as declined payment, empty cart, or out-of-stock products.

### Mistaking outer tests for real integration tests

A test passing through controller and service while using a fake repository still does not verify SQL or real network configuration. Name and scope each test accurately so readers understand what evidence it provides.

## 13. When should you choose Outside-in?

Outside-in is especially helpful when:

- Requirements are well expressed via user stories or acceptance criteria.
- The feature coordinates multiple components and communication boundaries need discovery.
- The team wants to ensure every change produces observable value at the application level.
- Internal design is unclear and real needs should drive collaborators.
- A new flow needs to be delivered as a small vertical slice across layers.

Inside-out may fit better when the work is primarily an algorithm or clear domain rule without many collaborating layers. For features with an established architecture, a hybrid works well: outer tests to confirm flows, inner tests to develop rules.

## 14. Outside-in TDD practice checklist

Before and during a slice, check:

- [ ] Behavior starts from a clear user need or acceptance criterion.
- [ ] Observable outcomes at the outer boundary are defined.
- [ ] Scope is a small slice, not an entire large feature.
- [ ] The outer test is written first and fails red because the behavior is unmet.
- [ ] Outer adapters only translate input/output and do not hold domain rules.
- [ ] New collaborators are discovered from real need, without arbitrary abstractions.
- [ ] Each important collaborator has tests suited to its responsibility.
- [ ] Mocks, stubs, or fakes are used only at boundaries requiring control.
- [ ] Domain rules are tested with real objects whenever possible.
- [ ] New tests and prior tests stay green through each Red–Green–Refactor cycle.
- [ ] The outer test is re-run to confirm the entire slice works.
- [ ] Adapters and infrastructure systems have dedicated integration tests when needed.
- [ ] Tests do not constrain call order or internal calls unless they belong to the contract.

Outside-in TDD helps teams start from what users need, then discover internal components and contracts in small steps. When outer tests keep focus on the slice goal and inner tests protect individual rules, teams can evolve design from real demand, get fast feedback, and preserve the ability to change code safely across Red–Green–Refactor cycles.
