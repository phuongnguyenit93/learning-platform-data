# Distinguishing dummy, stub, fake, spy, and mock

When writing unit tests, a class often collaborates with many other components: a database, payment gateway, mail service, system clock, or an external API. If tests always call real dependencies, results can be slow, hard to repeat, and hard to diagnose when they fail. A test double is a substitute object introduced into a test to control or observe a dependency.

The five commonly cited types of test doubles are **dummy, stub, fake, spy, and mock**. They differ in their intended purpose:

- Dummy only fills the slot of a parameter that the test does not need to use.
- Stub provides predefined responses.
- Fake has a simplified but working implementation.
- Spy records interactions that occurred on an object.
- Mock allows setting expectations and verifying specific interactions.

These categories describe an object's role in a test. A library can create a mock and use it as a stub by configuring return values; a spy object can also be configured to return predefined values. What matters is understanding whether the test needs to control data, store state, or verify an interaction.

## 1. Why are test doubles needed?

Suppose CheckoutService processes an order and calls PaymentGateway to collect payment. If tests call the real payment gateway, each run might:

- Require network connectivity and credentials.
- Create real transactions or charges.
- Fail due to external service maintenance or rate limits.
- Return different results over time.
- Struggle to create rare scenarios like declined payments or timeouts.

Replacing the payment gateway with a test double lets the test control responses and focus on CheckoutService behavior. Similarly, an in-memory fake repository helps test logic without starting a database.

Test doubles are especially helpful when a dependency:

- Is slow, unstable, or outside the team's control.
- Has side effects such as transferring money, sending emails, writing data, or emitting events.
- Is difficult to put into a specific state using the real system.
- Is not the object under test in the current test.

Not every dependency needs to be replaced. If a test's goal is to verify that a repository works with PostgreSQL, keep the real database in the test environment. Test doubles should be chosen according to the boundary the test aims to protect.

## 2. Quick overview of the five test double types

| Type | Primary purpose | Question the test wants to answer |
|---|---|---|
| Dummy | Provide an object to satisfy a signature | Does the method work when this parameter is unused? |
| Stub | Return predefined data | How does the component behave when the dependency returns result X? |
| Fake | Provide a simplified working implementation | Do the rules work when saving and reading state through a substitute implementation? |
| Spy | Record interactions on an object | How was the real object called? |
| Mock | Set expectations and verify interactions | Did the system call the right dependency with the right data and count? |

Short examples:

- Dummy: passing a RequestContext that is not used in the branch under test.
- Stub: a payment gateway that always returns APPROVED.
- Fake: a repository storing products in a Map.
- Spy: a real list wrapped to track added events.
- Mock: verifying the payment gateway received exactly one charge request.

## 3. Dummy: an object just to fill a slot

A dummy is an object passed to satisfy a method or constructor parameter, but the test does not need to read or use it. A dummy is usually present only because an API signature requires a value.

For example, a validator receives both an order and a request context. The test checks the case where the order lacks a customer ID; per the contract, the validator rejects immediately without needing to read the context:

~~~java
record RequestContext(String correlationId) {}

@Test
void rejectsOrderWithoutCustomerId() {
    Order invalidOrder = new Order(null, 25_000L);
    RequestContext unusedContext = new RequestContext("test-context");

    assertThrows(
        InvalidOrderException.class,
        () -> validator.validate(invalidOrder, unusedContext)
    );
}
~~~

Here RequestContext is a dummy because the test does not care about its contents and this validation branch does not use it.

Do not use a dummy to hide a dependency that actually affects behavior. If the validator needs to read user permissions, timezone, or tenant from the context, the test must provide appropriate values. Passing null just to make the test run can make the test unrepresentative of how the system is used.

A sign worth reviewing is a constructor with so many parameters that most tests must pass unrelated dummies. The class may have too many responsibilities or the API may need redesigning.

## 4. Stub: returning predefined responses

A stub supplies fixed data so a test can control a scenario. The test typically does not care how many times the stub was called; what matters is the response the dependency provides.

Suppose PaymentGateway is an interface with a charge method:

~~~java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
~~~

A simple stub can use a lambda if the interface has only one abstract method:

~~~java
PaymentGateway approvedGateway = request ->
    PaymentResult.approved("payment-42");
~~~

The test can use this stub to verify CheckoutService handles success:

~~~java
@Test
void confirmsOrderWhenPaymentIsApproved() {
    PaymentGateway gateway = request ->
        PaymentResult.approved("payment-42");
    CheckoutService service = new CheckoutService(gateway);

    CheckoutResult result = service.checkout(validCart());

    assertEquals(OrderStatus.CONFIRMED, result.status());
    assertEquals("payment-42", result.paymentId());
}
~~~

To test the declined branch, change the stub's response:

~~~java
PaymentGateway declinedGateway = request ->
    PaymentResult.declined("INSUFFICIENT_FUNDS");
~~~

Thus, the test can produce deterministic results without calling the real payment service.

### Stubbing with Mockito

Mockito can also create a mock and configure responses to use it as a stub:

~~~java
when(gateway.charge(any(PaymentRequest.class)))
    .thenReturn(PaymentResult.approved("payment-42"));
~~~

In this snippet, the important part is the predefined response. If the test only asserts the order status after receiving the response, there is no need to add verify for every call. Only verify interactions when calling them is part of the behavior to protect.

## 5. Fake: a simple but working implementation

A fake is an alternative implementation with real behavior at a simplified level, typically used within test scope. A fake can hold state, handle queries, or execute a basic rule without real infrastructure.

For example, the application has a repository interface:

~~~java
interface InventoryRepository {
    Optional<Product> findBySku(String sku);
    void save(Product product);
}
~~~

A fake repository can store products in a Map:

~~~java
final class InMemoryInventoryRepository implements InventoryRepository {
    private final Map<String, Product> products = new HashMap<>();

    InMemoryInventoryRepository(Product... initialProducts) {
        for (Product product : initialProducts) {
            products.put(product.sku(), product);
        }
    }

    @Override
    public Optional<Product> findBySku(String sku) {
        return Optional.ofNullable(products.get(sku));
    }

    @Override
    public void save(Product product) {
        products.put(product.sku(), product);
    }
}
~~~

The test uses the fake to verify reservation rules:

~~~java
@Test
void reducesAvailableStockAfterReservation() {
    InMemoryInventoryRepository inventory =
        new InMemoryInventoryRepository(new Product("P-1", 5));
    StockReservationService service =
        new StockReservationService(inventory);

    service.reserve("P-1", 2);

    Product saved = inventory.findBySku("P-1").orElseThrow();
    assertEquals(3, saved.availableQuantity());
}
~~~

Fakes support testing both reading and writing state. They are more useful than stubs in this case because the test needs to observe data after mutation.

However, a fake is not automatically equivalent to the real system. InMemoryInventoryRepository may not simulate transactions, concurrency locks, unique constraints, data types, or PostgreSQL query behavior. Therefore:

- Use fakes for fast tests of logic depending on the repository contract.
- Use integration tests with a real database when verifying SQL, mapping, transactions, or constraints.
- Keep fakes simple and implement only the slice of the contract the tests need.
- Do not build a complex fake database that requires maintaining like a second product.

## 6. Spy: tracking interactions on an object

A spy wraps or tracks an object to record how it was used. A spy usually lets real behavior continue running while providing information about calls that occurred.

For example, the system records an event after an order is confirmed. In the test, a real list can be used as the event sink and wrapped with a Mockito spy:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

@Test
void publishesOrderConfirmedEvent() {
    List<String> events = spy(new ArrayList<>());
    OrderEventPublisher publisher = new OrderEventPublisher(events::add);

    publisher.orderConfirmed("order-42");

    assertEquals(List.of("order-confirmed:order-42"), events);
    verify(events).add("order-confirmed:order-42");
}
~~~

The real list still stores elements; the spy helps verify that the add call occurred. In this example, state assertion and interaction verification together test an event-publishing behavior.

A spy is useful when:

- Most of an object's real behavior needs to be preserved.
- Specific interactions need to be verified.
- Observing a component that is hard to replace completely with a fake.

### Be careful when stubbing a spy

With Mockito, writing when(spy.method()).thenReturn(value) may invoke the real method immediately during stub setup. If the method has side effects or throws exceptions, test preparation can cause problems. When you need to stub a spy, the doReturn(...).when(spy).method() form usually avoids calling the real method during setup:

~~~java
doReturn(cachedValue).when(spy).load();
~~~

Only use this approach when a spy is truly needed. If you have to disable many methods of a real object for a test to run, consider extracting a small interface for the dependency and using a stub or fake.

## 7. Mock: setting expectations and verifying interactions

A mock is a test double that lets the test configure behavior and verify how the system interacts with it. Mocks are typically used to check external behaviors such as sending payment requests, emitting events, or calling notification gateways.

For example, when a valid order is submitted, the service must ask the payment gateway to charge the exact amount:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.times;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    private PaymentGateway gateway;

    @InjectMocks
    private CheckoutService service;

    @Test
    void sendsPaymentRequestForCartTotal() {
        when(gateway.charge(any(PaymentRequest.class)))
            .thenReturn(PaymentResult.approved("payment-42"));

        service.checkout(cartWithTotal(25_000L));

        ArgumentCaptor<PaymentRequest> captor =
            ArgumentCaptor.forClass(PaymentRequest.class);
        verify(gateway, times(1)).charge(captor.capture());

        assertEquals(25_000L, captor.getValue().amountInCents());
    }
}
~~~

MockitoExtension initializes and manages Mockito annotations in JUnit 5. @Mock creates a mock for PaymentGateway, and @InjectMocks creates CheckoutService and injects the mock into its constructor or suitable injection points.

The test configures a response to control the payment outcome, then verifies the gateway received exactly one request. ArgumentCaptor retrieves the actual request to check the amount. This is an example of meaningful interaction testing: the amount sent to the payment gateway is part of the contract.

Do not verify every internal call. If a test verifies the order of getters, setters, or private methods, it may fail when the structure is refactored even though external behavior remains correct.

## 8. Distinguishing stub, mock, and spy

Stubs, mocks, and spies are sometimes created using the same library, but tests use them with different goals:

| Criterion | Stub | Mock | Spy |
|---|---|---|---|
| Focus | Returned data | Expected interactions | Interactions on a tracked object |
| Default behavior | Predefined response | Substitute behavior configured by test | Usually calls real behavior |
| Common check | Outcome of component under test | Call count, arguments, whether called | Actual calls and state |
| Example | Gateway returns APPROVED | Verify gateway received exact PaymentRequest | Track a real List |

A Mockito mock configured with thenReturn can act as a stub. If the test also calls verify to check interactions, it is being used in the mock role. Therefore, the library name does not dictate the test double type; the test's objective is the deciding factor.

## 9. Which test double to choose for a scenario?

Start by asking what the test needs to control:

| Need | Usually suitable choice | Reason |
|---|---|---|
| Only need an unused parameter | Dummy | No behavior or state needed |
| Need to control dependency response | Stub | Returned data is a test precondition |
| Need to store and read state in memory | Fake | Need a working implementation |
| Need to observe interactions of a real object | Spy | Keep real behavior and record calls |
| Need to verify calls to an external boundary | Mock | Interaction is part of the contract |

Examples in an ordering service:

- Testing rejection of an order missing a customer ID: can use a dummy for a context unread on that branch.
- Testing an order when payment is approved: use a stub for PaymentGateway.
- Testing stock after reservation: use a fake InventoryRepository.
- Testing that a real event list received the event: use a spy.
- Testing that the service sends exactly one charge request: use a mock.

There is no rule that a test may only use one type. However, each test double should have a clear reason. Using too many types in one test can complicate setup and obscure the behavior under test.

## 10. Avoiding tests overly coupled to implementation details

A test becomes brittle when it knows too much about how the class internally performs its work. Common signs:

- Mocking every dependency, even simple objects that can be created real.
- Verifying many calls with no business meaning.
- Verifying internal method call order even when that order is not part of the contract.
- Stubbing private methods or details unobservable to callers.
- Tests failing after renaming or extracting methods even though external results did not change.

Prefer checking meaningful results and state. Use mocks to protect important communication boundaries, such as not charging when a cart is invalid or sending the exact amount to the payment gateway.

If a test needs many mocks to instantiate a class, review that class's design. The class may have too many responsibilities or dependencies not yet grouped behind a clear boundary.

## 11. Combining test doubles with the Red–Green–Refactor cycle

Test doubles support TDD by making test conditions controllable:

1. **Red:** write a test for the new behavior. Identify which dependencies need replacing to create a deterministic scenario.
2. **Green:** use a stub to control responses, a fake to test state, or a mock to verify a required interaction. Write minimal code to pass the test.
3. **Refactor:** improve production and test code. Reduce unnecessary mocks, clarify dependency boundaries, and keep behavioral assertions intact.
4. **Integration checks:** for boundaries that fakes or mocks cannot represent, add tests using real systems in a test environment.

For example, a unit test can use a fake repository to verify stock update rules. A separate integration test uses PostgreSQL to verify queries, transactions, and data constraints. The two tests protect two different boundaries.

## 12. Common mistakes

**Calling every test double a mock.** Dummy, stub, fake, spy, and mock have different roles. Using accurate terminology makes test descriptions and tool selection clearer.

**Using a stub while expecting it to prove interaction.** A stub primarily provides responses. If you need to prove the gateway was called once with exact data, use an appropriate mock or spy.

**Using a fake instead of integration testing.** An in-memory fake does not prove SQL queries, transactions, or real database configuration work properly.

**Mocking the logic actually under test.** If a test only verifies that a mock of InventoryRepository returns an expected value, it has not proven stock update rules work.

**Spying too many methods.** When most real behavior must be overridden, a spy can make tests hard to understand. Extract dependencies and use stubs or fakes.

**Verifying every call.** Verifying too many details locks tests to internal structure. Only check interactions meaningful to the contract.

**Using mocks to avoid checking state.** If the outcome to protect is post-operation state, use real objects or stateful fakes to verify it.

## 13. Self-check list

- [ ] I know whether the test is controlling data, state, or an interaction.
- [ ] Dummies are only used for parameters that do not affect the behavior under test.
- [ ] Stubs provide clear and deterministic responses.
- [ ] Fakes implement the needed contract without pretending to replace the entire real system.
- [ ] Spies are used to observe necessary interactions on real objects.
- [ ] Mocks only verify interactions meaningful to the contract.
- [ ] Tests do not over-depend on internal methods or implementation order.
- [ ] Boundaries requiring verification against real databases or services have appropriate integration tests.
- [ ] Test data and responses are repeatable.
- [ ] Test doubles are kept simple so readers quickly grasp the intent.

Dummy, stub, fake, spy, and mock all help isolate dependencies, but each solves a different need. Choose a dummy when only a parameter is needed, a stub when predefined responses are needed, a fake when working state is needed, a spy when observing a real object is needed, and a mock when verifying interactions is needed. When selecting the right role and placing tests at appropriate boundaries, the TDD feedback loop becomes faster, clearer, and more reliable.
