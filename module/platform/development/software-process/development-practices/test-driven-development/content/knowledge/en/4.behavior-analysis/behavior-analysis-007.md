# Designing API Usage from the Caller's Perspective

When designing an API in Test-Driven Development (TDD), start by writing out how another component will use it. What data does the caller need to pass, what action does it invoke, what outcome does it receive, and how does it handle errors? A test describing that usage flow lets the team see the public interface before deciding internal class structures, algorithms, or storage mechanisms.

A good API lets callers express intent in few steps, with clear names and predictable contracts. Callers do not need to know internal details such as database queries, strategy selection, or private method ordering. When tests interact only through the public API, they both verify behavior and serve as runnable usage examples.

In TDD practice, this approach connects behavior specification directly to design: write an example from the consumer's viewpoint, notice points that feel awkward or hard to set up, and refine the API until the usage flow is clear and tests can verify the contract.

## 1. Start from the Caller's Job

Before naming classes or choosing patterns, identify who will call the API and what job they are trying to complete. The caller might be a controller, another use case, an external library, or a component in the same module. Each consumer has different knowledge and needs.

For example, a use case needs to create an order from a shopping cart. From the caller's perspective, the story could be written as:

> When the cart is valid and payment is accepted, I want to submit a request to place an order and receive a receipt containing the order ID, transaction reference, and total amount to display to the customer.

From that description, answer these questions:

- What information does the caller already have? For example: cart ID, customer ID, and a request key identifying the submission attempt.
- What action does the caller need to perform? For example: placing the order, rather than manually loading the cart, calculating totals, charging payment, and saving the order.
- What result is needed to continue the workflow? For example: order ID, total amount, and payment reference.
- Which failure scenarios must the caller handle? For example: nonexistent cart, invalid data, or declined payment.
- Can the caller retry on network interruptions? If so, the contract must specify how repeated requests are recognized.

These answers define the API's scope. They also keep implementation-only details out of the interface callers have to learn.

## 2. Write Usage Examples Before Designing Method Signatures

Sketch the desired call directly inside a test. The example below illustrates an order placement service API:

```java
@Test
void placesAnOrderAndReturnsAReceipt() {
    CartReader carts = cartId ->
        new Cart(cartId, "customer-8", 125_000L);
    PaymentGateway payments = (customerId, amount, requestKey) ->
        new PaymentReceipt("payment-91");

    OrderService orders = new OrderService(carts, payments);

    OrderReceipt receipt = orders.placeOrder(
        new PlaceOrderRequest("cart-17", "customer-8", "request-2026-04")
    );

    assertEquals("payment-91", receipt.paymentReference());
    assertEquals(125_000L, receipt.totalVnd());
}
```

The test snippet is a sketch from the caller's side. It suggests a `placeOrder` method, a clearly named request type, and a result type carrying the needed data. The caller does not invoke `CartReader` or `PaymentGateway` directly; those dependencies belong to `OrderService`.

Collaborating types in the example can be declared with small contracts:

```java
interface CartReader {
    Cart findById(String cartId);
}

interface PaymentGateway {
    PaymentReceipt charge(String customerId, long amountVnd, String requestKey);
}

record Cart(String id, String customerId, long totalVnd) {}
record PaymentReceipt(String reference) {}
```

`OrderService` accepts these two contracts via its constructor and exposes `placeOrder(PlaceOrderRequest)`. The concrete implementation of the service is omitted to focus on how callers use the API; the test replaces dependencies with deterministic lambdas.

Initially, the types and methods above may not exist yet so the test will not compile. Create minimal declarations so the test can run, then continue the Red–Green–Refactor cycle. Initial compile errors reveal missing interface elements, but meaningful Red evidence is an assertion or behavioral expectation failing once the test runs.

The example uses lambdas for both dependencies to illustrate they can be substituted in tests. In a real application, adapters are typically wired via dependency injection. What matters to the caller of `OrderService` is needing to know only its public method and contract.

## 3. Choose Names and Signatures That Express Intent

API names are part of the documentation. Callers typically learn a component by reading class names, method names, parameters, and return types before opening the implementation.

### Naming by Business Action and Concept

Method names should describe what the caller wants to accomplish:

| Confusing or overly generic name | Intent-revealing name | Why it is clearer |
|---|---|---|
| `process(data)` | `placeOrder(request)` | States both action and business object. |
| `handle(id)` | `cancelOrder(orderId)` | Indicates operation and affected target. |
| `getValue()` | `totalVnd()` | Expresses the exact value returned. |
| `doPayment(...)` | `charge(customerId, amount, requestKey)` | Clarifies what information executes the transaction. |
| `check(...)` | `isEligibleForFreeShipping(...)` | States the exact condition being evaluated. |

Prefer vocabulary consistent with the domain and the rest of the system. If a concept is called `Order` throughout the module, do not arbitrarily switch to `Purchase`, `Transaction`, or `Record` when there is no semantic difference.

### Keep Parameter Counts Manageable

Methods with multiple parameters of the same type easily suffer from swapped argument order:

```java
orderService.placeOrder(cartId, customerId, requestKey, currency, addressId);
```

When a group of fields are related and jointly form one request, bundle them into a named type:

```java
PlaceOrderRequest request = new PlaceOrderRequest(
    cartId,
    customerId,
    requestKey
);

orderService.placeOrder(request);
```

A request object fits well when fields collectively describe one invocation of an action, need validation as a unit, or are likely to evolve. For a simple calculation with one or two self-explanatory parameters, a direct method is usually easier to use. Do not introduce a request class merely to avoid one parameter if it adds no value to callers.

### Use Types That Express Domain Concepts

Values like `customerId`, `orderId`, and `requestKey` can all be `String`, yet they carry different meanings. In large APIs or where mixing them up carries high risk, dedicated types let the compiler catch mistakes:

```java
record CustomerId(String value) {}
record OrderId(String value) {}
record RequestKey(String value) {}
```

You do not need wrapper types for every string and number. Consider them when a value has specific validation rules, units of measurement, or its own lifecycle. For example, `Money` can carry an amount alongside its currency, preventing mix-ups between Vietnamese dong and US dollars.

## 4. Design Input Types with Clear Contracts

Callers need to know which data is required, which is optional, and what happens when inputs are wrong. Do not force callers to infer rules from exceptions thrown deep inside.

For request objects, records can represent immutable data:

```java
public record PlaceOrderRequest(
    String cartId,
    String customerId,
    String requestKey
) {
    public PlaceOrderRequest {
        if (cartId == null || cartId.isBlank()) {
            throw new IllegalArgumentException("cartId is required");
        }
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (requestKey == null || requestKey.isBlank()) {
            throw new IllegalArgumentException("requestKey is required");
        }
    }
}
```

Callers know immediately that all three fields are mandatory. Validating at the boundary ensures invalid data fails fast and avoids letting a null error surface inside an unrelated component.

For every field, clearly specify:

- **Required vs. optional:** if optional, how is an absent value represented?
- **Units and formats:** are monetary amounts in whole currency units or minor units? Are timestamps in UTC or local time?
- **Value domain:** must quantities be positive, do IDs have length limits, or are statuses restricted to a fixed set?
- **Ownership:** does the API copy input data or retain a reference to a collection the caller might mutate?

Avoid overloading `null` to mean “unknown”, “not applicable”, and “reset value”. When distinguishing cases is necessary, use explicit representations such as `Optional` where appropriate, enums, or distinct request types. `Optional` is generally useful for potentially absent return values; avoid using it by default for every field or parameter.

## 5. Return Results That Help Callers Continue Their Work

Return types should provide the information callers need without leaking internal state. If a successful action creates data needed next, return a named result type:

```java
public record OrderReceipt(
    String orderId,
    String paymentReference,
    long totalVnd
) {}
```

Callers can use the receipt without issuing extra follow-up queries or piecing data together from dependencies. The return type also explicitly documents units, identifiers, and meanings for each value.

Avoid ambiguous return types:

- `void` when the caller actually needs the created identifier or result.
- `boolean` when multiple distinct success states need differentiation.
- `Object` or `Map<String, Object>` when a stable result type can be defined.
- `null` to represent multiple distinct failure causes.

`boolean` remains appropriate for simple yes/no queries like `isAvailable()`. For an action with multiple business outcomes, use an enum, sealed interface, or result type so callers handle each case explicitly.

For example, if a reservation request can succeed or run out of stock, outcomes can be represented with dedicated types:

```java
public sealed interface ReservationResult
    permits ReservationConfirmed, StockUnavailable {}

public record ReservationConfirmed(String reservationId)
    implements ReservationResult {}

public record StockUnavailable(String sku, int requestedQuantity)
    implements ReservationResult {}
```

Callers can handle both expected business outcomes without having to interpret an unexplained `false`. In projects on Java versions that do not support sealed interfaces, enums with payload or regular result classes can be used instead.

## 6. Specify Error Reporting and Failure Outcomes

An API must distinguish input errors, expected business outcomes, and technical faults. If every situation returns `null`, `false`, or a message string, callers struggle to decide how to respond.

| Situation | Typical suitable representation | What callers need to know |
|---|---|---|
| Input violates contract | Exceptions like `IllegalArgumentException` or structured validation errors | Which field failed and how to fix it. |
| Resource not found | `Optional`, `NotFound` result, or domain exception per contract | Whether absence is a normal outcome. |
| Business rule rejects operation | Result type or published domain exception | Whether to show a message or ask the user to choose another action. |
| External service timeout or unavailable | Infrastructure exception or typed error result | Whether to retry or report a temporary outage. |

No single representation fits every API. Choose based on the nature of the scenario and how callers must handle it. A user lookup query may return `Optional<User>` because not finding a user is normal. A declined payment command may need a `PaymentDeclined` domain result so the caller can display the reason. Database connection failures usually should not be disguised as “not found”.

If using exceptions, document which exception types may occur and what they mean. Avoid catching all exceptions and returning `null`, which destroys diagnostic and handling information. End-user messages should be separated from technical messages; never force UI layers to parse exception strings to decide behavior.

## 7. Clarify Side Effects and Retryability

Method names and return types do not tell the whole contract. Callers also need to know whether the API mutates state, writes data, sends notifications, or calls external services.

For APIs with side effects, specify:

- Which side effects occur when the call succeeds?
- If an intermediate step fails, what state has already been recorded?
- Does repeating the same request create another order or transaction?
- Are there timeout limits or cancellation mechanisms?
- Can callers distinguish “already processed” from “outcome unknown because connection dropped”?

In the ordering example, `requestKey` identifies the same intent when callers must retry after a timeout. The API must specify that the same key with the same request payload returns the prior result or an equivalent one rather than creating a new transaction. That is an idempotency contract; merely adding a `requestKey` parameter is not enough unless key storage and checking behavior are defined.

Not every method needs an idempotency key. It makes sense for operations with side effects that callers might resend on retries, such as creating orders or charging payments. A pure calculation like `calculateTotal(items)` can usually be called repeatedly without creating new state.

For asynchronous APIs, clarify how results and errors are delivered. For example, a method returning `CompletionStage<OrderReceipt>` signals deferred completion; documentation must explain error handling, timeouts, and cancellation. Do not return an asynchronous type just to appear “modern” if callers have no concurrency need.

## 8. Keep APIs Discoverable and Easy to Use Correctly

Well-designed APIs guide callers toward valid usage without requiring them to read the entire source code. Useful principles include:

- **Specific names:** pick `placeOrder` over `execute` or `process`.
- **Clear data types:** use `Duration` for durations, `Instant` for absolute timestamps, and monetary types with explicit units.
- **Intentional defaults:** if defaults exist, state clearly what they are and whether they vary by environment.
- **Minimal hidden state:** avoid requiring callers to invoke `initialize()`, `setMode()`, and `setContext()` in an obscure sequence when an object can be constructed in a valid state upfront.
- **Immutability where suitable:** requests and results should generally be immutable so callers do not accidentally mutate data mid-processing.
- **Structured error information:** provide stable error codes or types so callers can handle errors without matching free-form strings.
- **Runnable examples:** provide tests or snippets covering common flows and key scenarios.

APIs should also prevent invalid states. For instance, a payment request can require a positive amount and valid currency upon construction. If an object can exist with missing data and fail only when a deeper method is called, callers inherit extra hidden rules.

## 9. Testing the API from the Caller's Perspective

API design tests should use the exact public methods and types accessible to real callers. Do not call private methods, mutate internal fields, or rely on internal call ordering unless that is part of the contract.

With the ordering API above, key behaviors can be captured in separate tests:

```java
@Test
void rejectsARequestWithoutCartId() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new PlaceOrderRequest(" ", "customer-8", "request-2026-04")
    );
}

@Test
void returnsTheReceiptNeededByTheCaller() {
    CartReader carts = cartId ->
        new Cart(cartId, "customer-8", 125_000L);
    PaymentGateway payments = (customerId, amount, requestKey) ->
        new PaymentReceipt("payment-91");
    OrderService orders = new OrderService(carts, payments);

    OrderReceipt receipt = orders.placeOrder(
        new PlaceOrderRequest("cart-17", "customer-8", "request-2026-04")
    );

    assertEquals("payment-91", receipt.paymentReference());
    assertEquals(125_000L, receipt.totalVnd());
}
```

These two tests verify two aspects of the contract: invalid requests are rejected immediately, and the success flow returns all data the caller needs. In a complete test suite, also cover nonexistent carts, declined payments, and repeated requests per the published idempotency policy.

Test doubles isolate dependencies so API tests stay fast and repeatable. A fake `CartReader` can return a fixed cart; a fake `PaymentGateway` can return success or simulate a declined charge. Tests verify `OrderService` behavior via public outcomes. Separate integration tests confirm real adapters connect properly to databases and payment gateways.

## 10. Avoid Designing APIs Around Implementation Details

An API becomes hard to use when callers must know too much about how a component is implemented. Common warning signs include:

- Callers must query a repository first and pass an internal entity into a service even though they only have an ID and business intent.
- Callers must invoke multiple methods in an implicit order to finish one operation.
- The API returns persistence entities or mutable collections that expose internal state directly.
- Tests must mock private methods or assert excessive internal calls just to confirm behavior.
- An internal algorithm change breaks caller tests even though public outcomes and contracts did not change.

When you spot these signs, rewrite a usage example from the caller's perspective. The API may be leaking infrastructure details, carrying too many responsibilities, or lacking clear component boundaries. Still, avoid creating extra abstraction layers merely to make tests shorter. A small, clear, context-appropriate API usually beats an elaborate hierarchy of facades, factories, and builders.

## 11. Controlled API Refactoring

Once tests describing public behavior turn green, you can improve names, types, and structure. Each change should preserve the contract callers rely upon.

For example, if an older API took three strings, you can migrate to a request object:

```java
// Old call style
OrderReceipt receipt = orders.placeOrder(cartId, customerId, requestKey);

// New call style
OrderReceipt receipt = orders.placeOrder(
    new PlaceOrderRequest(cartId, customerId, requestKey)
);
```

If the API is used outside the module or by multiple teams, this is a compatibility change that must be managed. You can provide a forwarding overload, mark the old method deprecated, and document a removal timeline. For internal APIs without external consumers, updating callers and tests in the same change is usually simpler.

Do not tie tests to a single concrete implementation style. When an API is well designed, the team can swap algorithms, databases, or adapters while caller contract tests remain intact. If an internal change that preserves behavior breaks many tests, inspect whether the tests depend too deeply on implementation details.

## 12. Practical Workflow for Designing APIs with TDD

When starting a new feature, apply this workflow:

1. **Identify the caller and job:** describe what they want to achieve in business terms.
2. **Write a usage example:** sketch a test calling the API like a real caller, with inputs and needed follow-up outputs.
3. **Review the signature:** check names, parameter counts, types, units, and return type meaning.
4. **Define errors and side effects:** list invalid inputs, possible business outcomes, technical exceptions, side effects, and retry policy.
5. **Create minimal API:** add types and methods sufficient for the test to compile, then verify the test fails on behavior.
6. **Implement behavior:** write just enough code for the test to turn green; use test doubles to isolate dependencies when needed.
7. **Refactor from both sides:** refine production code and tests so the public contract stays clear, readable, and free of internal coupling.
8. **Add important examples:** verify errors, boundaries, retries, and alternative outcomes callers must handle.

An API designed from the caller's perspective makes requirements concrete before production code takes shape. Tests demonstrate intended usage, compel the team to clarify inputs, outputs, and errors, and offer living examples for future developers. When public contracts are stable and tests avoid internal coupling, the team can improve internal designs with faster feedback and safer changes.
