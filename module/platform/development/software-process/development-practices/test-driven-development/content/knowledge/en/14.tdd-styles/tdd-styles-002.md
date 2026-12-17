# Classical Style and Mockist Style

Test-Driven Development (TDD) has multiple ways to organize tests. Two styles often compared are **Classical TDD** (often associated with the Detroit or Chicago school) and **Mockist TDD** (often associated with the London school). Both write tests first, observe failure, implement small changes, and then refactor through the Red–Green–Refactor cycle. The main difference lies in how the unit under test is defined, how collaborators are handled, and what kind of evidence tests use to verify behavior.

Classical TDD usually tests the behavior of a broader unit, which may consist of an object along with its real in-memory collaborators. Tests mainly verify observable state or outcomes. Mockist TDD usually isolates a single class or component, replaces collaborators with mocks, and verifies the messages sent between them. One style prioritizes the final outcome, while the other cares more about interactions between components.

## 1. Classical TDD: verifying state and outcomes

In Classical TDD, "unit" is understood flexibly. A unit under test can be a single class, a group of collaborating classes, or a small slice of domain behavior. Real objects are typically used when they run fast, are deterministic, and do not require external infrastructure. Test doubles can still appear at boundaries such as databases, networks, or third-party services.

Tests usually execute an action through the public interface and verify the outcome: the order status changed, the total was calculated accurately, a record was saved in an in-memory repository, or inventory counts were updated.

For example, when placing an order succeeds, what matters is that the order is marked as paid and saved. An in-memory repository with simple collaborators may be enough to verify that outcome. The test does not need to know how many times the service called the repository if the call count is not a business requirement.

Common characteristics:

- Prefers real objects and real in-memory logic when possible.
- Uses fakes or stubs for out-of-process, slow, or hard-to-control dependencies.
- Checks state, return values, and observable effects after an action.
- Usually depends little on the exact call sequence between collaborators.
- A single test may traverse multiple classes if they together form a meaningful behavior.

The advantage of this approach is that tests stay close to how the system actually operates, are easy to read from a business perspective, and are minimally affected by internal structural changes. The drawback is that when a behavioral slice spans many components, bugs can be harder to pinpoint; if real dependencies are not replaced in the right places, tests can become slow or require heavy setup.

## 2. Mockist TDD: verifying interactions between collaborators

In the mockist style, the unit under test is usually a single isolated class or component. The collaborators that the class calls are replaced with mocks. Tests verify which messages the component sends, with what arguments, and in some cases, in what order.

For example, an order placement service needs to ask inventory to reserve stock, ask the payment gateway to charge payment, and save the order once payment is approved. Tests mock the collaborators and verify these interactions. When inventory rejects reservation, the test can verify that the service does not call the payment gateway.

Common characteristics:

- Isolates the class under test from its collaborators.
- Uses mocks to verify calls and interaction expectations.
- Usually checks the collaboration protocol: who calls whom, with which parameters, and under which conditions.
- Can evolve in an outside-in direction, starting from boundary behavior and discovering the needed collaborators.
- Provides fast feedback because tests do not need to instantiate most real components.

The advantage is that tests make clear how a class must communicate with its collaborators; defining interfaces and responsibilities across classes can happen early. The drawback is that tests easily become coupled to implementation. A refactor that changes how calls are split while keeping behavior intact can break many mock tests. Tests can also become long and hard to maintain if too many mocks must be configured.

## 3. Direct comparison

| Aspect | Classical TDD | Mockist TDD |
|---|---|---|
| Unit under test | Can be one class or a group of collaborating classes forming a behavior | Usually a single isolated class or component |
| Collaborators | Prefers real in-memory objects; replaces external dependencies when needed | Usually replaced with mocks to isolate the class |
| Primary evidence | Observable state and outcomes | Interactions, messages, and call expectations |
| Assertion style | Object state, return values, persisted data | Methods called, parameters, call counts, or absence of calls |
| Sensitivity to refactoring | Less sensitive to internal changes if outcomes do not change | Can be sensitive to changes in collaboration even when external behavior is unchanged |
| Common pitfalls | Overly broad tests, real dependencies slowing tests down | Over-mocking, tests locking down implementation details |
| Well suited for | Domain logic, calculation rules, groups of in-memory collaborating objects | Inter-component communication, task orchestration, and boundaries with clear interaction contracts |

Neither style is always right for every problem. Classical TDD does not mean never using mocks; Mockist TDD does not mean every object must be mocked. These are two tendencies regarding test boundaries and verification approaches, not two mutually exclusive rulebooks.

## 4. The same business rule in both styles

Suppose a service processes orders. When inventory has enough stock and payment is approved, the service reserves stock, charges payment, and saves the order in `PAID` status. If inventory lacks stock, the service returns `OUT_OF_STOCK` and does not proceed with payment.

The collaborator contracts can be described as follows:

```java
interface Inventory {
    boolean reserve(String sku, int quantity);
}

interface PaymentGateway {
    PaymentStatus charge(long amountInCents);
}

interface OrderRepository {
    void save(Order order);
}
```

### Classical approach: using in-memory collaborators and verifying outcomes

In a classical test, you can use a simple inventory holding stock quantities, a fake payment gateway returning a fixed result, and a repository storing orders in memory. These classes have enough behavior for the test scenario without connecting to real infrastructure.

```java
class InMemoryInventory implements Inventory {
    private int available;

    InMemoryInventory(int available) {
        this.available = available;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity > available) {
            return false;
        }
        available -= quantity;
        return true;
    }
}

class ApprovedPaymentGateway implements PaymentGateway {
    @Override
    public PaymentStatus charge(long amountInCents) {
        return PaymentStatus.APPROVED;
    }
}

class InMemoryOrderRepository implements OrderRepository {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}
```

After invoking the service, the test can check that the order was saved and verify its status:

```java
@Test
void savesPaidOrderWhenStockAndPaymentAreAvailable() {
    InMemoryInventory inventory = new InMemoryInventory(5);
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    PlaceOrderService service = new PlaceOrderService(
            inventory, new ApprovedPaymentGateway(), repository);
    Order order = new Order("order-1", "BOOK-1", 2, 4_000);

    service.place(order);

    assertEquals(OrderStatus.PAID, order.status());
    assertEquals(List.of(order), repository.savedOrders());
}
```

Types `Order`, `PlaceOrderService`, `OrderStatus`, and the constructor in this example represent the application's domain model. The key point is that the test observes the final state and saved data rather than verifying the exact number of calls to each collaborator. `InMemoryInventory` also lets you inspect inventory state using in-memory data if that is part of the behavior to verify.

### Mockist approach: verifying the collaboration protocol

In the mockist style, collaborators are mocked. The test configures responses from inventory and payment, then verifies the expected interactions:

```java
@Test
void reservesStockChargesPaymentAndSavesOrder() {
    Inventory inventory = mock(Inventory.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    OrderRepository repository = mock(OrderRepository.class);
    when(inventory.reserve("BOOK-1", 2)).thenReturn(true);
    when(gateway.charge(4_000)).thenReturn(PaymentStatus.APPROVED);

    PlaceOrderService service =
            new PlaceOrderService(inventory, gateway, repository);
    Order order = new Order("order-1", "BOOK-1", 2, 4_000);

    service.place(order);

    verify(inventory).reserve("BOOK-1", 2);
    verify(gateway).charge(4_000);
    verify(repository).save(order);
}
```

Another test can verify when inventory rejects stock reservation:

```java
@Test
void doesNotChargeWhenStockCannotBeReserved() {
    Inventory inventory = mock(Inventory.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    OrderRepository repository = mock(OrderRepository.class);
    when(inventory.reserve("BOOK-1", 2)).thenReturn(false);

    PlaceOrderService service =
            new PlaceOrderService(inventory, gateway, repository);
    Order order = new Order("order-1", "BOOK-1", 2, 4_000);

    PlaceOrderResult result = service.place(order);

    assertEquals(PlaceOrderResult.OUT_OF_STOCK, result);
    verify(inventory).reserve("BOOK-1", 2);
    verifyNoInteractions(gateway, repository);
}
```

These tests illustrate the interaction verification style; running them requires importing Mockito methods such as `mock`, `when`, `verify`, and `verifyNoInteractions`, along with JUnit 5 and Mockito in test dependencies. In a real project, verify interactions that are meaningful to the contract. Do not verify call order if that order does not affect the committed behavior.

## 5. Choosing a style by type of behavior

Classical TDD generally fits well when:

- Business rules can be verified with inputs and output state/results.
- Collaborators run fast in memory and are easy to instantiate.
- You want tests resilient to internal structural changes.
- A behavior naturally flows through a related group of domain objects.

The mockist style generally fits well when:

- A component needs to coordinate with an external system or a boundary with side effects.
- The essential behavior is the outbound message, parameters, or invocation conditions.
- You need to verify that a collaborator is not called in a branch, such as not charging payment when stock cannot be reserved.
- You want to evolve the design from contracts between components before implementing collaborators completely.

You can combine both in the same project or test suite. Use classical tests for domain logic and order state; use mocks at boundaries where interaction is what needs verification. Use integration tests to check real adapters and coordination with databases, payment gateways, or notification systems.

## 6. Recognizing when a test is too broad or too brittle

A classical test can become too broad if it starts up multiple real services, relies on the network, or requires complex data setup just to check a small rule. When that happens, find the external boundary to replace with a fake or stub, or extract the logic with its own responsibility.

A mockist test can become brittle if it verifies many internal calls, arbitrary call order, or every detail of an algorithm. During refactoring, a change such as merging two calls into one can break tests even though the business outcome has not changed. Prefer verifying externally meaningful interactions and use state assertions when the outcome provides clearer evidence.

A few questions to evaluate a test:

1. Which behavior that the caller or business cares about is the test verifying?
2. If you change how classes are organized while keeping outcomes identical, will the test stay green?
3. If a collaborator call is omitted, would the behavior actually violate the contract?
4. Could real in-memory objects make the test easier to understand?
5. Does the test depend on external infrastructure that makes feedback slow or flaky?

## 7. Connecting to Red–Green–Refactor

Both styles use the same TDD cycle:

1. **Red:** write a test expressing a missing behavior. In the classical style, the test may state the expected final state; in the mockist style, the test may state the message that must be sent to a collaborator.
2. **Green:** implement the minimum amount of code to make the test pass. You may use real in-memory objects or mock collaborators depending on the boundary under test.
3. **Refactor:** improve structure while preserving behavior. If refactoring breaks a mock test, review whether the test is locking down internal details or whether that interaction truly belongs to the contract.

Classical TDD and Mockist TDD are two different perspectives on units and test evidence. Choose the approach that helps tests describe behavior clearly, provide fast feedback, and remain maintainable as software evolves. In practice, combining both alongside integration tests at critical boundaries is often needed.
