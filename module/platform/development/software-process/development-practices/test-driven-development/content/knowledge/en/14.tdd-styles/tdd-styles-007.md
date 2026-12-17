# Choosing a Style Based on Complexity, Dependencies, and Feedback Needs

In the **TDD Styles** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, Test-Driven Development (TDD) can be practiced in multiple ways. Some teams start from the domain model and small unit tests, while others start from behavior at the system boundary and work inward through components. Some prefer real objects and verifying final state, while others use mocks to check interactions between components.

No single style fits every situation. The choice depends on business rule complexity, the number and nature of dependencies, integration risk, and the feedback speed the team needs. What matters is keeping the Red–Green–Refactor rhythm: each test must describe a clear behavior, provide meaningful feedback, and guide the next small change.

## Two common starting directions: inside-out and outside-in

These two directions describe the starting point of development. They are not two rigid workflows; within a single feature, a team can switch direction as it learns more about the domain or integration boundaries.

### Inside-out: starting from the business core

Inside-out starts with a small rule, domain model, or an object with clear responsibility. Developers write tests for core logic, implement to reach Green, and gradually expand to orchestrating services and external communication.

This direction fits well when:

- Business rules are the most complex part and need careful exploration.
- Logic can be verified with in-memory data without external infrastructure.
- The domain model or invariants are unclear and need clarification through examples.
- The team wants very fast feedback at the function, object, or value-object level.

For example, for order pricing, you can start with Money, DiscountPolicy, and ShippingFeeCalculator. These classes run for real in tests because they are the exact logic needing verification. Once calculation rules stabilize, the team builds CheckoutService to coordinate them, then tests the payment gateway or order repository at the boundaries.

The strength of inside-out is that core rules are verified early and independently. The risk is that the team may design many internal classes before fully understanding the behavior users need. Regularly check the model against a complete business flow to avoid building structures that do not serve requirements.

### Outside-in: starting from boundary behavior

Outside-in starts from a behavior observable by the caller or user. The first test may invoke an API, controller, or use case at the application boundary. When tests show that a component needs a collaborator that does not exist yet, the team moves inward, creating smaller tests for each responsibility.

This direction fits well when:

- Requirements are best expressed as user flows or API contracts.
- The feature depends on multiple coordinating components.
- The main risk lies in orchestration, call ordering, or side effects.
- The team needs early confirmation that a meaningful flow runs through the layers.

For example, for order checkout, you can start with the behavior "when the customer confirms payment, the system calculates the total, requests the payment gateway to charge the exact amount, and marks the order paid only when the transaction is approved." Tests at the use case level can use a fake or mock gateway to control responses. Once orchestration is clear, the team writes separate tests for pricing and state-transition rules.

Outside-in keeps design oriented toward required behavior and surfaces missing wiring between components early. The risk is that if the first test is too large, bugs become harder to localize and feedback slows down. Split the flow into small behaviors and add unit tests for internal rules.

## Two ways to verify collaboration: state-based and interaction-based

Another axis of choice is how tests confirm the object under test did the right thing.

### State-based testing and the classicist style

State-based testing checks observable state or outcomes after an action completes. The classicist style typically prefers real objects, real in-memory collaborators, and assertions on results. This approach is often called the Chicago school in TDD literature.

For example, after adding a product to a shopping cart, the test verifies line count and total:

~~~java
@Test
void addingProductUpdatesCartState() {
    ShoppingCart cart = new ShoppingCart();

    cart.add(new Product("P-1", "Notebook", 50_000), 2);

    assertEquals(1, cart.items().size());
    assertEquals(100_000, cart.total());
}
~~~

This test uses a real ShoppingCart and checks state after the action. It verifies the outcome callers care about without forcing internal structure to stay unchanged.

State-based testing fits when final state fully expresses the contract. It is also convenient when collaborators are lightweight, deterministic, and fast to instantiate. If a real object accesses the network, database, or a hard-to-control system, do not bring that side effect into a unit test merely to preserve a classicist style; isolate the appropriate boundary.

### Interaction-based testing and the mockist style

Interaction-based testing verifies that a meaningful interaction occurred, such as sending the exact amount to a payment gateway or publishing a message after an order is created. The mockist style typically uses mocks to inspect calls between objects; this approach is often called the London school.

For example, CheckoutService must send the post-discount amount to PaymentGateway:

~~~java
@Test
void sendsDiscountedAmountToPaymentGateway() {
    DiscountPolicy policy = new DiscountPolicy();
    RecordingPaymentGateway gateway = new RecordingPaymentGateway();
    CheckoutService service = new CheckoutService(policy, gateway);

    service.checkout(200_000);

    assertEquals(180_000, gateway.chargedAmount());
    assertTrue(gateway.wasCalled());
}
~~~

Here RecordingPaymentGateway is a fake that records interactions. With a mocking library, you can verify that the charge method was invoked with 180,000 VND. That interaction is meaningful because sending the payment request is part of the use case contract.

Interaction-based testing fits when the essential behavior is a side effect or coordination order that final state cannot prove. The risk is that tests can couple tightly to implementation details. If every internal call is verified, a refactor can fail tests even when users see no change.

Not every interaction is worth verifying. Ask whether the caller or an external system depends on that interaction. If not, assertions on outcomes are usually more resilient.

## Independent axes of choice, not an opposing pair

Inside-out often pairs with state-based testing and outside-in often pairs with interaction-based testing, but these are merely common combinations. The two decisions answer different questions:

- **Starting point:** start from the business core or from boundary behavior?
- **Verification mode:** verify state/outcomes or verify meaningful interactions?

You can start outside-in while still using real objects for simple components and verifying final state. You can also develop inside-out while using a spy or fake to verify an important event that a domain rule must emit.

| Scenario | Potentially suitable starting point | Commonly useful verification mode |
|---|---|---|
| Pure tax calculation function | Inside-out | State-based on inputs and results |
| In-memory shopping cart model | Inside-out | State-based on the cart |
| Multi-gateway checkout use case | Outside-in | Interaction-based at payment boundary and state-based for order status |
| Account creation API | Outside-in | Verify response, persisted state, and emitted messages |
| Complex order state transition rules | Inside-out to explore invariants, then test outer flow | State-based and selected business interactions |
| Third-party service integration | Outside-in at integration contract | Fakes/mocks in unit tests, integration tests in test environment |

Do not pick a style just because the team is already familiar with a mocking library or test layout. Choose according to the type of risk and evidence needed.

## Choosing a style based on business complexity

Business complexity and technical complexity are not the same. A calculation may depend on no external system yet involve many rules, limits, and exceptions. Conversely, a simple rule may be deployed across several external services.

### When domain rules are complex

Prefer inside-out to explore the model and invariants. Write small examples for each rule, edge case, and state transition. Use real domain objects and keep tests fast.

For example, an insurance policy may have many conditions around plan type, term, age, and exclusions. Identify input partitions, write tests for one rule at a time, and use examples to clarify the model. Once individual rules are clear, add use case tests to confirm they coordinate properly.

### When orchestration is the complex part

Prefer outside-in to clarify sequencing and contracts between components. Determine which conditions must be checked first, which components are called, and what happens if a step fails.

For example, an ordering process may reserve inventory, charge payment, record the order, and send a confirmation. A use case-level test clarifies the happy path and error branches. Use test doubles at boundaries with side effects to control responses and avoid real transactions.

### When both business rules and integration are complex

Combine both directions in small slices. Start from a valuable user behavior, identify the needed domain rule piece, and test that rule independently. Return to the use case to connect the components. Avoid building the entire domain model or the entire integration infrastructure before a complete behavior is verified.

## Choosing by dependency type and feedback needs

Dependencies affect test speed, stability, and scope.

| Dependency | Usually suitable handling | Reason |
|---|---|---|
| Value objects, pure calculators | Use real objects | Fast, deterministic, and they are the logic to test |
| In-memory collections | Use real objects, fresh per case | No need to simulate standard structures |
| Clock | Inject Clock and use Clock.fixed | Control timestamps without mocking every call |
| Repository with database adapter | Fake for unit tests; test database for integration tests | Decouple service logic from I/O |
| Payment gateway or external API | Fake/mock/stub in unit tests | Avoid real transactions, simulate failures |
| Queue or event broker | Fake for orchestration logic; test broker for integration tests | Verify both contracts and connectivity at the right level |
| File system | Temp directory for real I/O or fake if testing only rules | Isolate data and paths |

Fast feedback typically comes from small tests with few dependencies running in memory. However, do not replace every dependency if doing so hides the very behavior needing verification. A fake repository does not prove SQL configuration, transactions, or real adapter mappings work properly. Add clearly scoped integration tests for those risks.

## Example combining outside-in and inside-out for checkout

Suppose the checkout use case needs to:

- Calculate discount per the agreed policy.
- Send the post-discount amount to the payment gateway.
- If payment is approved, mark the order PAID.
- If declined, leave the order in PENDING status.

You can begin outside-in by testing `CheckoutService` behavior:

~~~java
@Test
void approvedPaymentMarksOrderAsPaid() {
    Order order = Order.pending(200_000);
    RecordingPaymentGateway gateway =
        RecordingPaymentGateway.approving();
    CheckoutService service =
        new CheckoutService(new DiscountPolicy(), gateway);

    service.checkout(order);

    assertEquals(OrderStatus.PAID, order.status());
    assertEquals(180_000, gateway.chargedAmount());
}
~~~

This test verifies the use case outcome and meaningful payment interaction. The gateway is a fake so no real system is called. DiscountPolicy is real because discount calculation is pure logic.

Next, if the discount policy has more branches, switch inside-out to test it separately:

~~~java
@ParameterizedTest
@CsvSource({
    "99999, 0",
    "100000, 10000",
    "200000, 20000"
})
void calculatesDiscountAtAndAroundThreshold(
    long subtotal,
    long expectedDiscount
) {
    assertEquals(
        expectedDiscount,
        new DiscountPolicy().discountFor(subtotal)
    );
}
~~~

Continue adding a test for the declined branch at the use case level:

~~~java
@Test
void declinedPaymentLeavesOrderPending() {
    Order order = Order.pending(200_000);
    RecordingPaymentGateway gateway =
        RecordingPaymentGateway.declining();
    CheckoutService service =
        new CheckoutService(new DiscountPolicy(), gateway);

    service.checkout(order);

    assertEquals(OrderStatus.PENDING, order.status());
}
~~~

The classes and factories in this example illustrate the contracts to test. In a real TDD cycle, each test is written first, run to see meaningful Red, and implemented just enough to reach Green. There is no need to build the whole structure before having evidence from test cases.

This example shows a feature using multiple styles without conflict: outside-in verifies the checkout flow, inside-out verifies discount calculation, state-based checks order status, and interaction-based checks the amount sent to the gateway.

## Combining unit, integration, and acceptance tests

TDD styles also fit within an overall testing strategy.

- **Unit tests:** verify small rules and the behavior of an object or closely related group of objects. Should be fast, deterministic, and easy to run frequently.
- **Integration tests:** verify real components connect properly, such as a repository with a test database or an adapter with a test service.
- **Acceptance tests:** verify a business flow satisfies user or product criteria. Can be automated via APIs, UI, or system contracts.

Acceptance Test-Driven Development (ATDD) and Behavior-Driven Development (BDD) relate to TDD yet are not synonymous with a unit-TDD style. ATDD usually clarifies acceptance criteria with stakeholders before implementation; BDD uses behavior-by-example language for collaboration and automation. They can complement TDD at different levels.

Do not place every check at a single layer. With only unit tests, integration configuration errors can slip through. With only end-to-end tests, feedback is slow and bugs are hard to pinpoint. Choose test counts and scopes according to system risk.

## Adjusting style when feedback stops being useful

One sign that the current style needs adjustment is that the time from writing a test to understanding why it failed becomes too long.

- If an outside-in test fails with many participating components, add unit tests for internal rules to localize faults faster.
- If an inside-out test is green yet the use case still fails, add boundary tests to verify orchestration and integration.
- If mock expectations repeatedly break after behavior-preserving refactors, reduce internal interaction checks and shift to outcome assertions.
- If tests using real objects are slow or flaky due to I/O, isolate adapters or use test doubles at boundaries.
- If fakes hide real system configuration bugs, add integration tests instead of turning fakes into complex production clones.

Style should serve feedback and design quality. There is no need to stick to an approach merely because the team started with it.

## Common mistakes when choosing a style

- **Treating inside-out and outside-in as mutually exclusive workflows:** a feature can switch direction depending on the question needing clarification.
- **Equating outside-in with mockist:** outside-in can still use real objects and verify state.
- **Equating inside-out with testing only isolated classes:** real in-memory collaborating objects can still be tested together.
- **Mocking every dependency:** tests may only verify scenarios fabricated by mocks.
- **Checking only final state:** missing critical external interactions like payment requests or outbound messages.
- **Checking only interactions:** failing to verify business outcomes received by the caller.
- **Using only a single test layer:** missing integration risks or slowing feedback excessively.
- **Choosing a style out of tool habit:** ignoring feature complexity, risk, and feedback needs.

## Workflow for choosing a style for a new feature

Before writing the first test, the team can walk through this sequence:

1. **Identify the most important behavior:** what must the user or caller observe?
2. **Find the least clear part:** domain rules, state, orchestration order, or external connectivity?
3. **Assess complexity:** which part has many conditions, edge cases, or state transitions?
4. **Identify dependencies:** which components are fast and deterministic; which involve I/O, high cost, or side effects?
5. **Choose a starting point:** inside-out if core rules need exploring; outside-in if flows and boundary contracts need clarifying.
6. **Choose a verification mode:** state-based for outcomes and state; interaction-based for side effects or contract interactions.
7. **Choose test levels:** unit tests for fast feedback, integration tests for real connections, acceptance tests for business criteria.
8. **Iterate and reassess:** after each Red–Green–Refactor cycle, check whether feedback is fast enough and helps locate faults.

A good decision should be able to explain why that starting point and verification mode fit the risk being addressed. If unsure, start with a small fast-running case and adjust as new evidence emerges.

## Review checklist

- Does the tested behavior clearly link to a requirement or contract?
- Do the most complex business rules have independent examples?
- Are critical integration boundaries tested at the right level?
- Can real objects be used while keeping tests fast and deterministic?
- Do test doubles replace only dependencies that are hard to control or have side effects needing isolation?
- Do assertions verify both outcomes and interactions genuinely belonging to the contract?
- Are tests small enough to understand the cause upon failure?
- Can tests run frequently without order dependence?
- Is there a strategy to add integration and acceptance tests for remaining risks?
- Is the team willing to switch styles when current feedback is slow or lacks evidence?

Choosing a TDD style means choosing how to obtain the right evidence for the problem at hand. Inside-out helps clarify domain rules and models; outside-in helps clarify flows and boundary contracts. State-based and interaction-based are two verification approaches that can combine depending on behavior. When weighing complexity, dependencies, and feedback needs, teams can blend approaches to keep the Red–Green–Refactor loop short, clear, and valuable.
