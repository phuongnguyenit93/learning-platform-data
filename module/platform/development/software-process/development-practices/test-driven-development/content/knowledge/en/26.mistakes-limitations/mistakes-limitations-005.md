# Testing Private Functions Individually Instead of Behavior Through Appropriate Boundaries

A common mistake when writing unit tests is trying to call every `private` method directly. Test authors might use reflection, change visibility to `public` just for testing, or write a test that depends on the call sequence of internal helpers. This approach often tightly couples tests to the class's current structure. When refactoring a method, renaming a helper, or merging two processing steps, many tests can fail even though user-observable behavior remains correct.

In Test-Driven Development (TDD), the goal is to protect **meaningful behavior across an appropriate boundary**. For a class, the boundary is usually its public API; for a use case, it may be an input port or handler method; for an adapter, it may be the communication contract with a database or external service. Private methods are tested indirectly when tests exercise the public behaviors that rely on them. If private logic is too complex to test clearly, that may be a sign to extract a concept with its own responsibility rather than opening access just for testing.

## 1. Why Shouldn't Each Private Method Be Tested Directly?

A `private` method is an internal implementation detail of a class. It is not part of the contract that callers are allowed to rely on. A class can change its private methods without altering how the outside world uses the class.

Testing private methods directly often causes the following problems:

- **Tests depend on internal structure:** Renaming, splitting, or merging helpers can break tests even when results remain right.
- **Duplicates the implementation:** A test may confirm a helper was called without proving that the public behavior produces the right outcome.
- **Encourages unnecessary API expansion:** Changing `private` to `public` or `protected` just for testing exposes internal details to other classes.
- **Increases refactoring cost:** An internal change requires updating multiple tests unrelated to the actual contract.
- **Masks design problems:** An oversized private method may be holding an independent responsibility that should be extracted into a policy or collaborator.

For example, if `OrderService.placeOrder()` calls `validateAddress()`, `calculateTotal()`, and `reserveInventory()`, callers of the service care that the order is created properly, the total is accurate, and inventory is reserved according to the contract. They usually do not care what an internal helper is named or how many times it is invoked.

## 2. Testing Through Public Behavior

Start from behavior observable by the caller. Prepare inputs, invoke the public method, and verify the result, state, or meaningful interaction.

For example, a shipping fee policy has the rules:

- Order totals below 500,000 VND incur a 30,000 VND fee.
- Order totals from 500,000 VND and above are free.
- Negative order totals are invalid.

The implementation can use private helpers:

```java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long orderTotal) {
        validateOrderTotal(orderTotal);

        if (qualifiesForFreeShipping(orderTotal)) {
            return 0L;
        }
        return STANDARD_FEE;
    }

    private void validateOrderTotal(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
    }

    private boolean qualifiesForFreeShipping(long orderTotal) {
        return orderTotal >= FREE_SHIPPING_THRESHOLD;
    }
}
```

Tests only call `feeFor`, which is the API callers need:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        assertEquals(30_000L, policy.feeFor(499_999L));
    }

    @Test
    void waivesFeeAtFreeShippingThreshold() {
        assertEquals(0L, policy.feeFor(500_000L));
    }

    @Test
    void waivesFeeAboveFreeShippingThreshold() {
        assertEquals(0L, policy.feeFor(500_001L));
    }

    @Test
    void rejectsNegativeOrderTotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeFor(-1L)
        );
    }
}
```

These tests indirectly exercise both private helpers. They protect business rules through a stable API while allowing the implementation to replace `qualifiesForFreeShipping` with another expression, rename `validateOrderTotal`, or merge logic without modifying tests if behavior does not change.

## 3. Appropriate Boundaries Do Not Mean End-to-End Testing Only

"Testing through public behavior" does not mean every test must go through the user interface or the entire system. Choose the nearest boundary that fully expresses the contract under test.

| Behavior Scope | Appropriate Boundary | Test Example |
|---|---|---|
| Rules of a value object or policy | Public API of the domain object/policy | `feeFor(total)` returns the right fee. |
| A use case coordinating multiple dependencies | Application input port or handler | `placeOrder(command)` saves the order and requests inventory reservation. |
| A database adapter | Repository contract or adapter API | Persist then read back data using a test database. |
| An HTTP controller | Endpoint and request/response contract | Send request and check status/body. |
| A message broker integration component | Port or adapter contract | Publish the right message and handle ack/error. |

A private method can be exercised when testing a closer boundary. For instance, testing `ShippingFeePolicy` does not require spinning up a web application; testing `PlaceOrderHandler` does not require calling through a browser; testing a repository adapter requires verifying real persistence in an integration test. Pick the smallest level where the behavior needing protection is still observable.

## 4. Distinguishing Behavior Verification from Implementation-Detail Verification

A good assertion usually expresses a meaningful outcome:

- Shipping fee is 0 when the order reaches the threshold.
- Order is rejected when there are no line items.
- Repository contains the new state after the use case succeeds.
- Gateway receives the right payment request.
- No notification is sent when persistence fails.

Assertions more prone to coupling with implementation include:

- `validateOrderTotal()` was called exactly once.
- `qualifiesForFreeShipping()` was called before `calculateFee()`.
- A specifically named private helper was called.
- The class must have exactly three private methods.
- The test uses reflection to invoke a helper and check intermediate values outside the contract.

Not every interaction check is wrong. If a cross-boundary call is a requirement, such as not publishing an event before saving an order, verify that interaction. What to avoid is locking tests onto internal helper calls unobservable by consumers.

## 5. Example: Testing a Use Case Instead of Private Helpers

Suppose `PlaceOrderHandler` coordinates order validation, repository saving, and inventory reservation requests. A reasonable way to test is to call `handle()` and check the result and meaningful side effects.

```java
public final class PlaceOrderHandler {
    private final OrderRepository orders;
    private final InventoryPort inventory;

    public PlaceOrderHandler(OrderRepository orders, InventoryPort inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    public OrderResult handle(PlaceOrderCommand command) {
        validateCommand(command);

        Order order = Order.create(command.orderId(), command.lines());
        if (!inventory.reserve(order.lines())) {
            throw new InventoryUnavailableException();
        }

        orders.save(order);
        return new OrderResult(order.id(), order.total());
    }

    private void validateCommand(PlaceOrderCommand command) {
        if (command == null || command.lines() == null || command.lines().isEmpty()) {
            throw new IllegalArgumentException("At least one order line is required");
        }
    }
}
```

Tests can verify valid behavior and rejection cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderHandlerTest {
    @Mock
    OrderRepository orders;

    @Mock
    InventoryPort inventory;

    @InjectMocks
    PlaceOrderHandler handler;

    @Test
    void reservesInventoryAndSavesAValidOrder() {
        var line = new OrderLine("SKU-1", 20_000L, 2);
        var command = new PlaceOrderCommand("ORDER-1", List.of(line));
        when(inventory.reserve(List.of(line))).thenReturn(true);

        OrderResult result = handler.handle(command);

        assertEquals("ORDER-1", result.orderId());
        assertEquals(40_000L, result.total());
        verify(orders).save(org.mockito.ArgumentMatchers.any(Order.class));
    }

    @Test
    void rejectsAnEmptyOrderBeforeCallingExternalDependencies() {
        var command = new PlaceOrderCommand("ORDER-2", List.of());

        assertThrows(IllegalArgumentException.class, () -> handler.handle(command));

        verify(inventory, never()).reserve(org.mockito.ArgumentMatchers.anyList());
        verify(orders, never()).save(org.mockito.ArgumentMatchers.any(Order.class));
    }
}
```

The types `OrderRepository`, `InventoryPort`, `PlaceOrderCommand`, `OrderLine`, `Order`, `OrderResult`, and exceptions are illustrative domain/application contracts. The example uses Mockito to verify interactions at external ports; it does not need to call `validateCommand` directly. The second test proves empty input is rejected before executing side effects.

If `validateCommand` changes into multiple helpers, or is replaced by another validator, the tests remain intact as long as `handle`'s behavior does not change.

## 6. When a Private Method Is Too Complex, Consider Extracting a Concept

A long private method with many branches, inputs, or distinct rules may show that the class holds more than one responsibility. Instead of changing the method to `public` for testing, ask:

- Does this logic have its own business name or concept?
- Can it be expressed as a small, independently meaningful API?
- Does it have its own dependencies or reasons to change different from the current class?
- Can it be reused or tested independently without exposing unnecessary details?

If the answers indicate an independent concept, extract it into a policy, value object, domain service, or collaborator. Testing the public API of the new component directly is then justified, because that component has a real responsibility rather than existing solely to expose a helper.

### Before Extraction

```java
public final class InvoiceService {
    public Invoice issue(InvoiceInput input) {
        long subtotal = calculateSubtotal(input.lines());
        long discount = calculateDiscount(input.customerType(), subtotal);
        return new Invoice(subtotal, discount);
    }

    private long calculateSubtotal(List<InvoiceLine> lines) {
        // Many summation rules and value checks.
        return lines.stream()
            .mapToLong(line -> line.unitPrice() * line.quantity())
            .sum();
    }

    private long calculateDiscount(CustomerType type, long subtotal) {
        // Many policy branches by customer group.
        return type == CustomerType.GOLD ? subtotal / 10 : 0L;
    }
}
```

If subtotal calculation and discount policy have distinct rules, edge cases, and reasons to change, they can be separated:

```java
public final class InvoiceSubtotal {
    public long calculate(List<InvoiceLine> lines) {
        return lines.stream()
            .mapToLong(line -> Math.multiplyExact(line.unitPrice(), line.quantity()))
            .reduce(0L, Math::addExact);
    }
}
```

```java
public final class DiscountPolicy {
    public long discountFor(CustomerType type, long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("Subtotal cannot be negative");
        }
        return type == CustomerType.GOLD ? subtotal / 10 : 0L;
    }
}
```

`InvoiceService` can depend on these two collaborators. Now `InvoiceSubtotal` and `DiscountPolicy` have public APIs expressing two meaningful concepts; testing them directly makes sense. `InvoiceService` tests continue focusing on issuing invoices with appropriate outcomes.

Extraction must be grounded in real responsibilities and rules. Do not create a class for every short helper or every `if` branch. If logic is simple, stable, and only meaningful inside one class, keeping it private is a good choice.

## 7. Do Not Use Reflection to Call Private Methods as a Default Solution

Java reflection can access private methods via `getDeclaredMethod()` and `setAccessible(true)` in some environments. However, this is usually a sign that tests are crossing a design boundary.

Example to avoid routinely:

```java
Method method = SomeService.class.getDeclaredMethod("calculateInternal", Input.class);
method.setAccessible(true);
Object result = method.invoke(service, input);
```

Problems:

- Renaming or changing parameters of a private method breaks tests even though the public API did not change.
- Tests must know implementation details and may depend on module access/security restrictions.
- Reflection makes method-call errors harder to read, often wrapping exceptions in `InvocationTargetException`.
- It encourages keeping a hard-to-test design instead of finding meaningful boundaries.

Reflection may still play a role in certain framework tools, metadata checks, or special scenarios with no alternative boundary. However, for ordinary unit tests, prefer public APIs, use cases, or extracted collaborators.

## 8. When Should an Extracted Component Be Tested Separately?

After extraction, test the new component separately if it has an independent contract and behavior. Some signs:

- It has its own business rules needing multiple examples or edge cases.
- It can be called from multiple use cases or multiple adapters.
- It has its own reason to change, independent of how the original class orchestrates.
- Its name and API help readers understand a domain concept.
- It can be tested with clear inputs/outputs without setting up the entire parent class.

Do not extract merely to increase accessibility of a helper. A class like `PrivateMethodTestHelper` or `InternalCalculatorPublicForTest` is usually not a good domain model.

## 9. Choosing State Verification and Interaction Verification

When testing across a boundary, choose the appropriate verification method:

- **State verification:** check return values, entity state, persisted data, or post-operation values.
- **Interaction verification:** check calls across ports, arguments, call counts, or non-invocation when required by the contract.

For example, `DiscountPolicy` tests should check the discount amount. `PlaceOrderHandler` tests can check the saved order and the inventory reservation request. There is no need to verify that private helper `calculateDiscount` was called.

Do not mock every object. Use real objects for value objects and pure policies; use fake repositories if persisted state needs observation; use mocks for side effects or external ports when interaction is part of the contract.

## 10. Protecting Edge Cases Without Testing Private Methods

A reason often given for testing private methods is "this method has many branches." Branch count does not determine the testing boundary. Construct inputs through the public API to traverse the branches affecting behavior.

For example with `ShippingFeePolicy`, tests below the threshold, at the threshold, above the threshold, and with a negative total already cover the key outcomes. If there is a separate helper checking the threshold, there is no need to call it directly; public examples already confirm its behavior in real context.

If a private branch cannot be triggered through any public behavior, examine:

- Does that branch actually need to exist?
- Is there any valid state or data that makes it occur?
- Is the class missing a necessary API or use case?
- Does that logic belong to another collaborator that should be separated?
- Is this dead code or an unreachable branch?

Do not create a dedicated test-only call path to execute code the application cannot legitimately use.

## 11. TDD When Working with Private Logic

Red–Green–Refactor can be applied in these steps:

1. **Red:** Write a test through the public API for a required behavior. If the API does not exist yet, determine the right boundary before creating it.
2. **Green:** Implement simply, possibly using private helpers for internal organization.
3. **Refactor:** If a helper becomes complex, evaluate whether an independent concept should be extracted.
4. **Test the new component:** If a policy/collaborator with its own contract was extracted, write tests directly against its API.
5. **Re-run outer tests:** Ensure the behavior of the original class or use case is unchanged.
6. **Remove implementation-coupled tests:** Do not keep reflection tests or helper-call checks if they do not protect a contract.

TDD does not require every private method to have its own test. It requires important behaviors to have strong test examples at appropriate boundaries.

## 12. Testing Legacy Code That Has Complex Private Methods

If a legacy class has a large private method and no tests yet, do not start with reflection. Instead:

1. Find the public method or actual use case calling that private method.
2. Prepare a fixture capable of reproducing the behavior via the real call path.
3. Write characterization tests for current outputs and side effects.
4. Create seams for hidden dependencies such as database, clock, random, or gateway.
5. Extract pure logic or collaborators in small steps.
6. Write direct unit tests for new components if they have independent contracts.
7. Re-run characterization tests to confirm legacy class behavior is preserved.

If the current public method requires too heavy an environment, you can start with an integration test using a test database or fake service. Once seams are in place, keep narrowing test scope. There is no need to force all behavior into a pure unit test from the start.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using reflection to call private methods in every test | Tests depend on internal names and signatures | Test through public APIs or use cases. |
| Changing private to public just for testing | Exposes non-contract details | Preserve encapsulation; extract a concept if a separate API is needed. |
| Verifying helpers are called in exact order | Internal refactoring breaks tests | Check meaningful outcomes and side effects. |
| Keeping an oversized private method inside the class | Class has multiple responsibilities and is hard to understand | Extract a policy/collaborator with an independent responsibility. |
| Creating a new class for every helper | Excessive abstraction and complex navigation | Only extract when there is a distinct concept or reason to change. |
| Testing only the happy path through the public API | Misses error branches and boundary values | Create examples for thresholds, invalid data, and forbidden side effects. |
| Testing only private methods without testing the use case | Fails to prove parts collaborate properly | Keep tests at the use case boundary and integration level when needed. |

## 14. Boundary Selection Checklist

- [ ] The test expresses behavior observable by callers or other systems.
- [ ] The selected boundary is an appropriate class API, domain policy, use case, or adapter contract.
- [ ] Expected values and assertions are contract-based, not based on internal helpers.
- [ ] Edge cases can be triggered through valid call paths.
- [ ] Important side effects are checked at ports/gateways, not on private helpers.
- [ ] Reflection or visibility widening just for testing is avoided when a better boundary exists.
- [ ] If private logic is too complex, extracting an independent concept has been evaluated.
- [ ] Extracted components have names and APIs expressing real responsibilities.
- [ ] Tests still pass when renaming, splitting, or merging private helpers without changing behavior.
- [ ] Integration tests exist for properties only real infrastructure can prove.

## 15. Hands-On Exercise

A `SubscriptionService` class has a public method `renew(subscriptionId)` and private methods `isEligible`, `calculateRenewalDate`, `calculateFee`, and `sendConfirmation`. The helpers have many branches and the service directly calls a static DAO, system time, and a mail client.

Carry out the following:

1. Identify the behaviors observable by callers when renewal succeeds and when a subscription is ineligible.
2. Write characterization tests through `renew`, checking renewal date, fee, and requested notification sending.
3. Create seams for the DAO, `Clock`, and mail gateway so fixtures can control them.
4. Identify which helpers are mere code organization details and which can represent independent policies.
5. If `calculateRenewalDate` has complex calendar rules, extract `RenewalDatePolicy` with a meaningful API and test that policy directly.
6. Keep `isEligible` private if it is just a small condition belonging to `SubscriptionService`; do not create an interface solely for testing.
7. Rename or merge a private helper, then re-run tests to confirm they do not depend on internal structure.
8. Explain which tests are policy unit tests, which test the use case, and which require adapter/integration tests.

The objective is to protect behavior across appropriate boundaries while preserving encapsulation and extracting logic only for clear design reasons.

## Conclusion

Private methods are implementation details and should normally be tested indirectly through public APIs, domain policies, use cases, or adapter contracts. This keeps tests protecting meaningful behavior and allows refactoring helper names and structure without false failures. If a private method grows too complex, evaluate extracting a concept with an independent responsibility and API; testing the new component directly then makes sense. In TDD, choose boundaries by the contract needing protection, not by a method's access modifier.
