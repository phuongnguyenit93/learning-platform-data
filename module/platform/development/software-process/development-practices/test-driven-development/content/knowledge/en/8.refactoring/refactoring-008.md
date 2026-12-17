# Handling Broken Tests Coupled to Implementation Structure

In Test-Driven Development (TDD), the test suite protects behavior as code evolves through Red–Green–Refactor cycles. However, a test can fail after refactoring even when users still receive the right result. This often happens when tests depend too deeply on implementation details: internal function names, method call order, repository access counts, object layout, or a specific sequence of internal operations.

When facing a broken test, the first step is to determine whether behavior actually changed or whether the test was merely affected by the new structure. If observable outcomes are wrong, it may be a regression to fix. If the contract is still met and the test only failed because an internal call was split, merged, or replaced, the test is guarding implementation details and needs adjustment.

The goal is to keep tests sensitive to meaningful behavior changes while resilient to structural changes that do not alter the contract. This lets the team refactor more confidently and reduces test maintenance cost.

## 1. Why Can Tests Break After Refactoring?

A test can depend on two groups of information:

- **Observable behavior:** return values, published state, persisted data, sent notifications, or errors received by callers.
- **Internal implementation:** which private methods are called, how many helpers run, whether an algorithm uses a loop or a stream, internal step ordering, or how many classes an object is split into.

The first group is usually what must be protected. The second group can normally change during refactoring without altering behavior. If tests depend on the second group, even a harmless structural change can turn many tests red.

For example, an invoicing service initially computes subtotal via a `calculateSubtotal` method, then calls `applyDiscount`, and finally builds the invoice. During refactoring, the team may move discount calculation into a policy object or merge two calculations into a domain function. If a test verifies exactly which helpers were invoked, it will fail even though the total amount and invoice remain correct.

Signs that tests are coupled to implementation:

- Using spies to assert an internal helper was called.
- Verifying call order among collaborators when that order is not part of the contract.
- Asserting exact call counts for getters, mappers, or auxiliary query methods.
- Accessing private fields via reflection to check internal state.
- Comparing full object structures when only a few attributes matter to callers.
- Tests breaking when renaming, splitting, or merging methods even though outputs and external effects stay unchanged.

Not every interaction check is wrong. Sending a payment charge exactly once or emitting an event after an order is confirmed can be critical behavior. You must distinguish contract-level interactions from calls that are merely code organization details.

## 2. Classifying Failures Before Editing Tests

Do not assume every red test after refactoring is a brittle test. Identify the cause by examining error messages, data, and public behavior.

| Failure Symptom | Likely Cause | How to Handle |
|---|---|---|
| Return value differs from expected | Business behavior may have changed | Inspect algorithms, conditions, and requirements; fix code if it is a regression. |
| Incorrect persisted state or data | External side effects may have changed | Inspect storage boundaries and data contracts. |
| Test only fails on `verify(...)` of a helper | Test may depend on internal structure | Check whether the helper represents public behavior; if not, switch to outcome assertions. |
| Test only fails on mock call ordering | May be locking down implementation order | Keep order checks only if callers or external systems genuinely depend on that order. |
| Test cannot find a field or method after rename | Test accesses implementation details | Use public APIs and observable state. |
| Test fails intermittently or depends on run order | May be due to shared state or environment | Make tests independent, fix data, and isolate dependencies. |
| Multiple tests across layers fail together | Change may have broken a shared contract | Find the smallest reproducing test and pinpoint the layer causing the discrepancy. |

A short diagnostic workflow:

1. Run the failing test in isolation to read the full message.
2. Identify which assertion failed: output, state, exception, or mock invocation.
3. Perform the same action via the public API and observe the result.
4. Compare the result against agreed requirements.
5. If behavior is wrong, fix production code; if behavior is right and the test demands changed internals, update the test to reflect the contract.
6. Rerun related tests and the appropriate suite to detect broader impact.

Never edit a test just to make the pipeline green. First know what the test is protecting and whether that remains part of the contract.

## 3. Example of a Test Coupled to Internal Helpers

Suppose `InvoiceService` creates an invoice from a cart. A test uses a spy to verify internal steps:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class InvoiceServiceTest {

    @Test
    void usesSubtotalAndDiscountHelpers() {
        InvoiceService service = spy(new InvoiceService());
        Cart cart = Cart.withItem("BOOK", 2, new BigDecimal("100.00"));

        service.createInvoice(cart);

        verify(service).calculateSubtotal(cart);
        verify(service).applyDiscount(new BigDecimal("200.00"));
    }
}
```

This test can break if refactoring moves the calculation into `PricingPolicy`, changes intermediate representations, or computes directly in another method. Yet what users care about may simply be that the invoice has the right subtotal and discount.

Write the test through public behavior instead:

```java
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InvoiceServiceTest {

    @Test
    void createsInvoiceWithExpectedSubtotalDiscountAndTotal() {
        InvoiceService service = new InvoiceService();
        Cart cart = Cart.withItem("BOOK", 2, new BigDecimal("100.00"));

        Invoice invoice = service.createInvoice(cart);

        assertEquals(new BigDecimal("200.00"), invoice.subtotal());
        assertEquals(new BigDecimal("20.00"), invoice.discount());
        assertEquals(new BigDecimal("180.00"), invoice.total());
    }
}
```

The example assumes a 10% discount rule is defined and `Invoice` exposes the above values. If `BigDecimal` scale is not part of the contract, compare using `compareTo` or use an assertion suited for numeric value comparison. The new test does not care whether the system uses helpers, streams, or a policy object for calculation.

## 4. Verifying Observable Outcomes Instead of Intermediate Structures

When refactoring, examine what callers can observe. Depending on the feature, this may be:

- Return values from the API.
- Domain state after the operation.
- Data written to a repository.
- Emitted events or messages.
- Published error results and recovery behavior.
- An important external effect such as a payment transaction.

For example, if `placeOrder` returns an `OrderReceipt`, the test should check the committed order ID, total, and status. There is no need to verify how many intermediate objects the service created or in what sequence helpers were called.

```java
@Test
void returnsReceiptForAcceptedOrder() {
    OrderService service = orderServiceWithAvailableCartAndApprovedPayment();

    OrderReceipt receipt = service.placeOrder(
        new PlaceOrderRequest("cart-17", "customer-8", "request-42")
    );

    assertEquals("order-91", receipt.orderId());
    assertEquals(OrderStatus.CONFIRMED, receipt.status());
    assertEquals(125_000L, receipt.totalVnd());
}
```

Here `orderServiceWithAvailableCartAndApprovedPayment()` is a team-defined test fixture that prepares dependencies with deterministic results. It should establish an easy-to-understand scenario without hiding important conditions that make the test hard to read.

If an API returns no data but has side effects, observe the result at an appropriate boundary. For instance, after saving an order, use a fake repository to read the saved order and check its status, total, and line items. This verifies meaningful data rather than verifying that each mapper method was invoked.

## 5. When Is Interaction Verification Necessary?

Some behaviors are defined by interactions with other systems. In those cases, mocks or spies can help verify the contract.

For example, when an order is confirmed, the payment gateway must be invoked exactly once with the right amount. This is an external effect that can trigger a real transaction, so the call count is meaningful:

```java
import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.times;

class OrderServiceTest {

    @Test
    void chargesPaymentGatewayOnceForConfirmedOrder() {
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderService service = new OrderService(payments);

        service.charge("customer-8", 125_000L);

        verify(payments, times(1)).charge("customer-8", 125_000L);
    }
}
```

In this case, interaction verification protects the requirement not to charge multiple times. However, if `OrderService` invokes a `normalizeAmount` or `buildPaymentCommand` helper, there is no need to verify how many times that helper was called. Callers care about the transaction actually sent to the payment gateway.

Only verify order when order is part of the contract. For example, the system must confirm payment before publishing an `OrderConfirmed` event; publishing the event before payment is accepted could cause other systems to process an invalid order. In that case, an ordering test between the two external boundaries can be valuable.

```java
InOrder order = inOrder(payments, events);
order.verify(payments).charge("customer-8", 125_000L);
order.verify(events).publish(any(OrderConfirmed.class));
```

The snippet above requires the corresponding Mockito imports (`inOrder`, `InOrder`, `any`) and is only appropriate if the contract actually requires payment to complete before publishing the event. If internal helper order can change without affecting outcomes, do not lock it down in tests.

## 6. Reducing Deep Mocking and Replacing with Fakes or Simple Real Objects

Deep stubbing or nested mock chains often make tests describe object structure rather than behavior. For example, a multi-level configuration like `when(response.customer().address().city()).thenReturn(...)` can break when the domain model is reorganized.

Consider the following options:

| Setup Approach | When Suitable | Benefit |
|---|---|---|
| Real value objects | Small, immutable, easy-to-create data | Tests reflect the real domain model. |
| Builders or fixtures | Objects need many fields with repeated setup | Reduces noise while expressing important data. |
| Fakes | Simple behavior needed, such as an in-memory repository | Can verify results via stored data. |
| Stubs | Deterministic responses needed from a dependency | Isolates tests from network, time, or external services. |
| Mocks | Need to verify an interaction belonging to the contract | Checks external effects and call counts. |

Do not replace every mock with a fake mechanically. Choose test doubles by goal. Mocks are useful when interaction is the behavior; fakes are useful when stateful outcomes matter; stubs are useful when deterministic data needs to be supplied.

## 7. Avoiding Private State Checks and Reflection

Tests using reflection to read private fields usually couple to internal representation:

```java
// Example not recommended for typical contract tests.
Field field = service.getClass().getDeclaredField("cachedTotal");
field.setAccessible(true);
assertEquals(200_000L, field.get(service));
```

If the team renames the field, removes the cache, or moves state to another object, the test breaks even though callers see no difference. Moreover, private fields may not carry stable business meaning.

Instead, check the outcomes that state produces. If caching is an optimization detail, invoke the API and confirm the same correct result. If caching has an observable effect like reducing calls to an external service, check that effect at the dependency boundary with meaningful call counts.

There are cases where internal invariants need checking, such as algorithmic data structures or a component lacking a suitable observable API. In such cases, consider dedicated tests for the abstraction owning the invariant, or expose a package-private API with a clear design reason. Avoid using reflection just to bypass encapsulation boundaries.

## 8. Handling Broken Tests When Changing Object Structure

A refactoring can alter how objects are represented:

- Converting a class to a record.
- Grouping multiple fields into a value object.
- Replacing an entity with a DTO at an API boundary.
- Replacing a mutable collection with an immutable collection.
- Replacing object references with IDs or vice versa.

If a test compares entire objects or accesses internal fields individually, it can break when structure changes. Identify which attributes belong to the contract with callers and assert those attributes.

For example, instead of comparing an entire object containing many technical fields:

```java
assertEquals(expectedInternalOrder, actualOrder);
```

you can check the meaningful data:

```java
assertEquals("order-91", actualOrder.id());
assertEquals(OrderStatus.CONFIRMED, actualOrder.status());
assertEquals(125_000L, actualOrder.totalVnd());
```

If the full object structure is the public contract, deep equality can be appropriate. But if the object holds metadata, cache, audit fields, or unrelated technical state, limit assertions so tests do not depend on parts subject to change.

## 9. Placing Tests at the Right Layer to Reduce Refactor Sensitivity

Not every test needs to inspect the same level of detail. Clear layering gives each test a stable scope:

| Test Layer | What to Protect | What to Avoid |
|---|---|---|
| Unit test | Domain rules, calculations, state transitions of small components | Mocking every internal helper or testing private methods. |
| Integration test | Real interactions across repositories, transactions, message brokers, or adapters | Asserting details of every internal call inside each adapter. |
| Contract test | Format, protocol, and behavior agreed upon by two systems | Locking down provider or consumer code structure. |
| End-to-end test | Key flows from user or caller perspective | Checking every small variation already covered by unit tests. |

A unit test should run fast and isolate external dependencies. An integration test verifies adapters truly wire together properly. An end-to-end test protects key flows. Placing tests at the right layer ensures internal refactoring within one component minimally disturbs tests at other layers.

Do not push all tests to end-to-end just to avoid unit tests breaking. Higher-level tests are usually slower and harder to diagnose. Fix structural coupling at the unit layer while retaining some integration or end-to-end tests to verify real boundaries.

## 10. Process for Fixing Tests After a Refactoring

When tests break after a structural change, the following process can be applied:

1. **Identify refactoring scope:** write down which structure changed and which behavior was intended to remain unchanged.
2. **Run the failing test in isolation:** read the assertion, stack trace, and mock report to see what the test checks.
3. **Check behavior through the API:** use the same inputs and observe public outcomes.
4. **Compare against the contract:** determine whether behavior changed unexpectedly or the test only depended on old structure.
5. **Keep the test if it caught a regression:** fix production code and do not weaken the assertion.
6. **Rewrite the test if it depended on implementation:** replace helper, field, or internal order checks with meaningful outcomes or effects.
7. **Keep intentional interaction checks:** if transactions, notifications, or ordering between two external systems belong to the contract, still verify them.
8. **Rerun the appropriate test group:** ensure new tests are stable and old behaviors remain unaffected.

In a large refactoring, work in small steps. After each change, run the nearest test suite to detect the exact moment behavior changes. If editing both production code and tests at once, make sure the new tests still verify old requirements rather than merely mirroring the newly written implementation.

## 11. Example: From Internal Call Order to Contract

Suppose an old test uses Mockito `InOrder` to require `OrderService` to call `loadCart`, `calculateTotal`, and `saveOrder` in exact sequence. Refactoring might replace `calculateTotal` with a `PricingPolicy` object or use an aggregate query. The helper sequence no longer matches the old one, yet orders are still created properly.

Rewrite the test around what callers need to receive:

```java
@Test
void placesOrderWithExpectedTotal() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    CartReader carts = id -> new Cart(id, "customer-8", 125_000L);
    PaymentGateway payments = (customerId, amount, key) ->
        new PaymentReceipt("payment-91");
    OrderService service = new OrderService(carts, orders, payments);

    OrderReceipt receipt = service.placeOrder(
        new PlaceOrderRequest("cart-17", "customer-8", "request-42")
    );

    assertEquals("payment-91", receipt.paymentReference());
    assertEquals(125_000L, receipt.totalVnd());
    assertEquals(OrderStatus.CONFIRMED, orders.findById(receipt.orderId()).status());
}
```

The example uses a fake repository to check persisted results and a stub for the payment gateway. If the contract requires the payment gateway to be invoked only once, add a separate interaction check for `PaymentGateway`. There is no need to verify internal helper ordering inside `OrderService`.

## 12. Avoiding Going Too Far in the Opposite Direction

Reducing coupling to implementation does not mean tests should only check a vague result. If a test merely asserts `receipt != null`, it can miss wrong order IDs, wrong totals, or wrong statuses. Tests must be specific enough to catch every discrepancy meaningful to the contract.

Keep necessary assertions:

- Important output values.
- Published domain states.
- Invariants such as total equals sum of line items minus discount.
- Contract errors and how callers distinguish them.
- External side effects that must happen the exact required number of times.
- Interaction ordering if that ordering affects other systems.

At the same time, drop assertions that merely mirror how code is organized:

- Specific internal helpers invoked.
- How many times an internal calculation function ran.
- Exact concrete class of an intermediate object.
- Temporary value of a private field.
- Call order of getters or mappers that does not affect results.

A good test is not the test with the fewest assertions; it is the test containing the assertions necessary to protect the behavior callers rely on.

## 13. Checklist When Tests Break After Refactoring

Before editing a test, check:

- [ ] Which behavior was the refactoring intended to preserve?
- [ ] Does the failing assertion check a public outcome or an internal detail?
- [ ] Given the same inputs, does the public API still return the right result per requirements?
- [ ] Are external effects such as persistence, payment, or event emission still correct?
- [ ] Is the mock call order or call count part of the contract?
- [ ] Can deep mocks be replaced with simple value objects, stubs, or fakes?
- [ ] Can the test assert a few meaningful attributes instead of the entire internal structure?
- [ ] Is the new test still sensitive enough to catch real regressions?
- [ ] Are tests at unit, integration, and end-to-end layers assigned the right responsibilities?

In TDD, tests are the guardrail protecting behavior across many changes. When tests break due to coupling to implementation structure, first verify whether behavior is genuinely wrong. Keep checks protecting the contract, rewrite checks that depend only on helpers and private state, and preserve meaningful external interactions. This approach makes the test suite more stable and enables structural refactoring without losing the ability to detect real bugs.
