# Keeping APIs Business-Focused Instead of Exposing Internals Just for Testing

In Test-Driven Development (TDD), tests should verify the behavior that software commits to provide. Therefore, prefer calling a component's **business-meaningful API** instead of exposing internal methods, fields, or state merely so tests can access them.

A business-focused API expresses what the user or caller wants to accomplish, such as `quoteFor`, `placeOrder`, `authorizePayment`, or `registerAccount`. Testing through this API verifies inputs, outcomes, errors, and side effects that callers genuinely depend on. This style of testing lets you rename private methods, extract classes, or swap algorithms without rewriting hordes of tests just because internal structure changed.

Conversely, changing a private method to `public`, adding getters solely to read internal variables, or creating `calculateForTest()` so tests can call it directly widens the code's surface area for the test suite's convenience. This easily turns implementation details into unintended contracts, makes code harder to maintain, and couples tests tightly to the current structure.

## What Is a Business API?

"API" in this lesson does not only mean an HTTP endpoint or a Java method marked `public`. It is the boundary a component offers to its consumers. Depending on architecture, that boundary can be:

- A use case or application service, such as `placeOrder(command)`.
- A method on a domain object, such as `order.cancel(reason)`.
- A port that another component calls, such as `PaymentGateway.authorize(request)`.
- An HTTP endpoint, message, or event contract.
- A module's internal interface used by other packages within the module.

A good API uses the language of the business domain, conveying intent and responsibility boundaries. It does not require callers to know how the application caches data, which algorithm it uses, how many private steps exist, or what temporary variables are named.

| Business-focused API | Implementation detail |
|---|---|
| `quoteFor(request)` | `calculateBaseRate()`, `applyThresholdBranch()` |
| `placeOrder(command)` | `validateLineAtIndex(2)`, `setInternalFlag(true)` |
| `authorizePayment(request)` | `buildGatewayPayloadV3()` |
| `order.cancel(reason)` | `changeStatusField()` |
| Contract outcomes and errors | Cache variables, helper call ordering, internal map structure |

A method can carry the `public` keyword yet still be an internal API of a module whose package is not exported. Conversely, a package-private function can be a suitable entry point for tests in the same package. Define boundaries by actual consumers and contracts, not solely by Java modifiers.

## Why Should You Avoid Exposing Internals Just for Testing?

**Widens contract surface area.** Once an internal helper becomes public, other classes can start calling it. Later, renaming or changing the calculation can break new callers even though the method originally existed only to let a test call it.

**Makes tests brittle during refactoring.** If a test calls `calculateDiscountBeforeTax()` directly, inlining that method into `quoteFor()` can break the test even when business outcomes stay right. The test suite is then guarding structure instead of guarding behavior.

**Encourages test-driven backdoors.** Getters and setters added just to set or inspect internal state can expose data an object needs to protect. A test can start depending on intermediate state that callers never need to know.

**Creates unsupported call paths.** Having both `placeOrder()` and `placeOrderForTest()` lets the two paths handle validation, transactions, or dependencies differently. Production code ends up maintaining call paths with no business meaning.

**Masks real design problems.** When a class is hard to test through its API, the root cause may be that it does too much, creates dependencies itself, mixes business logic with I/O, or lacks a meaningful boundary. Making all private methods public solves none of those issues.

## Example: Testing a Shipping Quote Through the Business API

Suppose a store has the rule: orders with a subtotal of 500,000 VND or higher qualify for free shipping. For orders below the threshold, the fee comes from a regional rate provider. The quote includes the fee and estimated delivery days.

The API that checkout needs is `quoteFor(request)`. Callers do not need to know which helper the service uses to check the free-shipping threshold.

```java
record ShippingRequest(int subtotal, String zone) {}

record ShippingRate(int fee, int estimatedDays) {}

record ShippingQuote(int fee, int estimatedDays) {}

interface ShippingRateProvider {
    ShippingRate rateFor(String zone);
}

final class ShippingQuoteService {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;

    private final ShippingRateProvider rateProvider;

    ShippingQuoteService(ShippingRateProvider rateProvider) {
        this.rateProvider = rateProvider;
    }

    ShippingQuote quoteFor(ShippingRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("Request is required");
        }
        if (request.subtotal() < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        ShippingRate rate = rateProvider.rateFor(request.zone());
        int fee = qualifiesForFreeShipping(request.subtotal())
                ? 0
                : rate.fee();

        return new ShippingQuote(fee, rate.estimatedDays());
    }

    private boolean qualifiesForFreeShipping(int subtotal) {
        return subtotal >= FREE_SHIPPING_THRESHOLD;
    }
}
```

`qualifiesForFreeShipping` is an implementation detail. It stays private because service callers only need to request a quote. In the example, the service and the request/result/provider types live in the same package, so the business API can be package-private. If the component needs to be used from other packages or modules, make boundary types explicitly public/exported per the real contract. We can test the rule through the result of `quoteFor`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class ShippingQuoteServiceTest {
    @Test
    void waivesShippingFeeAtMinimumSubtotal() {
        ShippingQuoteService service = new ShippingQuoteService(
                zone -> new ShippingRate(30_000, 2)
        );

        ShippingQuote quote = service.quoteFor(
                new ShippingRequest(500_000, "CITY")
        );

        assertEquals(new ShippingQuote(0, 2), quote);
    }

    @Test
    void chargesProviderRateBelowMinimumSubtotal() {
        ShippingQuoteService service = new ShippingQuoteService(
                zone -> new ShippingRate(30_000, 2)
        );

        ShippingQuote quote = service.quoteFor(
                new ShippingRequest(499_999, "CITY")
        );

        assertEquals(new ShippingQuote(30_000, 2), quote);
    }

    @Test
    void rejectsNegativeSubtotalBeforeRequestingRate() {
        AtomicInteger calls = new AtomicInteger();
        ShippingQuoteService service = new ShippingQuoteService(zone -> {
            calls.incrementAndGet();
            return new ShippingRate(30_000, 2);
        });

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quoteFor(new ShippingRequest(-1, "CITY"))
        );
        assertEquals(0, calls.get());
    }
}
```

These tests describe what checkout needs to know: quotes at the threshold, quotes below the threshold, and behavior on invalid input. The `ShippingRateProvider` stub keeps dependency responses stable without calling a real shipping service. Tests do not need to know the name or implementation of `qualifiesForFreeShipping`.

The example assumes Java 17 and JUnit 5, using `record` so result values get proper equality comparisons. In a real project, classes and records can live in separate files; snippets are grouped here to focus on the API boundary.

## Creating Test Seams Through Meaningful Dependencies

A *test seam* is a point where tests can substitute or control a dependency to observe behavior reproducibly. A good way to create seams is to use boundaries that are already meaningful in design, such as data access ports, payment gateways, time sources, or notification senders.

The example above uses `ShippingRateProvider`. The quote service needs a rate by zone; it does not need to know whether the rate comes from HTTP, a database, or an in-memory configuration table. This interface both expresses the business need and lets tests provide a stub.

Common ways to create seams:

| Approach | When it fits | What to avoid |
|---|---|---|
| Constructor injection | Component needs a dependency throughout its lifecycle. | Creating interfaces for every class without a clear boundary or substitution need. |
| Method parameters | A value varies per call, such as a timestamp or policy. | Passing too many technical parameters that make the API awkward. |
| Port/interface | There is a boundary between business logic and infrastructure like a repository or gateway. | Introducing an interface just to mock a private helper. |
| Clock or time source | Behavior depends on date/time, expiration, or instants. | Calling the system clock directly inside logic needing deterministic tests. |
| Fake/stub in tests | Need to control dependency data and failures. | Simulating too many internal details outside the contract. |

There is no need to add an interface when a pure function can take data via parameters and return a result directly. Nor is there a need to inject dependencies into every value object. Only create seams where they clarify responsibilities, control side effects, or separate business logic from infrastructure.

## When an Internal Rule Is Substantial Enough to Become a Domain Object

Not all logic belongs inside one large service class. When a rule carries its own business meaning, has multiple boundary cases, or is reused across several use cases, you can extract it into a domain object with a small, clear API.

For instance, if the free-shipping policy involves multiple rules by customer tier, region, weight, and campaign period, it can become `FreeShippingPolicy`. That is a domain concept, not a class created solely so tests can access a private method.

```java
final class FreeShippingPolicy {
    private final int minimumSubtotal;

    FreeShippingPolicy(int minimumSubtotal) {
        if (minimumSubtotal < 0) {
            throw new IllegalArgumentException("Threshold must not be negative");
        }
        this.minimumSubtotal = minimumSubtotal;
    }

    boolean appliesTo(int subtotal) {
        return subtotal >= minimumSubtotal;
    }
}
```

This class has a clear responsibility and business language. You can test `appliesTo` directly because it is the policy object's own API:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class FreeShippingPolicyTest {
    private final FreeShippingPolicy policy = new FreeShippingPolicy(500_000);

    @Test
    void doesNotApplyBelowThreshold() {
        assertFalse(policy.appliesTo(499_999));
    }

    @Test
    void appliesAtThreshold() {
        assertTrue(policy.appliesTo(500_000));
    }
}
```

If the policy is only used within the business package, the class and method can remain package-private as shown. Tests placed in the same package can call package-private APIs without exporting them as public APIs for the whole application. If the policy is part of a module contract or shared across modules, design visibility according to real boundaries.

The criterion for extracting a class should be responsibility and domain concepts, not "this method is hard to test so it needs to be public." A new object should have a name expressing its meaning, own data or rules belonging to it, and have a reason to exist beyond satisfying the test runner.

## Testing Observable Behavior Instead of Internal State

A good test typically verifies one or more of the following:

- Return values or business outcomes.
- Object state that callers are permitted to observe through the API.
- Data persisted or modified at repository boundaries.
- Events or requests sent to external ports when that is part of the contract.
- Properly classified exceptions or errors.
- An operation not occurring when business rules forbid it.

For example, in order placement, you can check that the order is created in a confirmed state after payment succeeds. There is no need to read a private `internalStatus` variable directly when the API already returns `OrderStatus`, which is what the caller cares about.

However, not all interactions should be ignored. If the contract says "do not issue a charge request when the order is invalid," verifying that the payment gateway was not called is a valid check because that call has business significance and can cause side effects. Verify interactions at external boundaries, not the call order of private helpers merely because the current structure happens to be written that way.

## When Should You Verify Interactions?

Checking interactions is useful when the interaction itself is part of the contract. Examples:

- A transaction is captured only once.
- No confirmation email is sent when an order has not been accepted.
- When input is invalid, external services are not called.
- An `OrderPlaced` event must be emitted after the order is successfully saved.
- On retry, requests must reuse the same idempotency key.

By contrast, verifying that a class calls `validate()` before `calculate()` or invokes three private helpers in a fixed sequence usually tests implementation. If internal ordering can change while results and contracts stay right, tests should not lock down that ordering.

With Mockito, the following verifies a meaningful interaction:

```java
verify(paymentGateway, never()).capture(any());
```

This fits when the business contract states that invalid orders must not be charged. Do not use `verify` to check every internal call, because tests become fragile during refactoring.

## Ways of Exposing APIs Only for Testing to Avoid

### Changing private to public

```java
public boolean isEligibleForFreeShipping(int subtotal) {
    return subtotal >= 500_000;
}
```

If the method is merely a private calculation step inside `ShippingQuoteService`, making it public lets outside callers depend on a detail never designed as a contract. Test through `quoteFor`, or extract `FreeShippingPolicy` if it is an independent domain concept.

### Adding getters for non-contract state

```java
public Map<String, ShippingRate> getInternalRateCache() {
    return rateCache;
}
```

This getter exposes how the cache is organized. Tests can start depending on entry counts or map structure, even though callers only need a quote. If caching needs testing, define meaningful behavior such as time-to-live, refresh, or avoiding repeated lookups; test through the API and a spy at the provider boundary when that interaction is the target.

### Creating test-only methods

```java
public int calculateDiscountForTest(int subtotal) {
    return privateDiscountCalculation(subtotal);
}
```

This method does not express business intent and should not become part of the production API. If the calculation has its own meaning, create a policy with a domain name; otherwise, keep the helper private and verify results through the use case.

### Using reflection to invoke private methods

Reflection can access private methods, yet usually creates tests tightly bound to private names, signatures, and internal structure. Renaming a helper can break tests even when behavior is unchanged. Reserve reflection for specialized tooling or technical constraints truly unobservable through the API; it should not be the default for business unit tests.

## TDD Workflow When Testing Through the Current API Is Hard

When writing a test feels like it requires exposing an internal detail, pause and evaluate the design in these steps:

1. **Describe caller behavior.** Write the test in business terms: who requests what, with what data, and expecting what outcome?
2. **Identify the current API.** Find the use case, domain method, or contract that other components actually use.
3. **See what the test needs to know.** If the test needs helper names, private fields, or internal call order, it may be testing at the wrong boundary.
4. **Diagnose why testing is difficult.** Does the class have too many responsibilities? Create connections itself? Read the clock? Call services directly? Or does a business rule lack its own name?
5. **Create seams at meaningful boundaries.** Inject a repository, gateway, clock, or data source when it is a real dependency of the use case.
6. **Extract a domain concept if warranted.** If a rule is complex and independent, create a policy or value object with an API expressing that rule.
7. **Write tests through that API.** Confirm Red via a relevant assertion failure, not a setup or test discovery error.
8. **Implement minimally and refactor.** Keep non-contract details private or package-private; re-run tests after each change.
9. **Review the API surface.** Remove methods, getters, or setters created solely for testing if any slipped in during design and have no real business callers.

```mermaid
flowchart TD
    A[Write test for behavior] --> B{Does test need internal details?}
    B -->|No| C[Run test through business API]
    B -->|Yes| D[Analyze why testing is hard]
    D --> E{External dependency?}
    E -->|Yes| F[Create port and inject dependency]
    E -->|No| G{Rule has own domain meaning?}
    G -->|Yes| H[Extract policy or value object]
    G -->|No| I[Keep helper private, test via use case]
    F --> C
    H --> C
    I --> C
    C --> J[Red then Green]
    J --> K[Refactor and review API]
```

## Designing APIs That Are Easy to Test Yet Easy to Use

A good API typically has the following traits:

**Expresses intent.** Method names and types state what the caller wants to do. `quoteFor(request)` expresses intent better than `calculate(int, boolean, String)` when parameters fail to convey meaning.

**Accepts needed data explicitly.** Passing dependencies via constructors or parameters lets tests control behavior. Avoid querying a service locator or creating an HTTP client inside business methods.

**Returns meaningful results.** Use result types that express needed data and state. Avoid forcing tests to inspect private fields or parse logs to infer outcomes.

**Classifies errors by contract.** Do not turn a timeout into not-found or return `null` for multiple situations. Clear error types let tests verify business decisions.

**Keeps responsibilities focused.** If an API requires too many parameters or tests must prepare many unrelated objects, the component may be doing too much. Split use cases or domain objects along real responsibilities.

**Stable at boundaries, flexible inside.** Callers rely on the API contract; the team can change helpers, collections, algorithms, and internal structure as long as the contract holds.

Do not turn every API into a complex abstraction layer. For a small pure function, a clearly named method with simple parameters may be the best design. The goal is to fit the business task while offering sufficient observation points for tests.

## Common Mistakes

- **Changing private methods to public so tests can call them directly:** exposes internal details and creates unintended contracts. Test through the business API or extract a domain concept with its own responsibility.
- **Adding getters/setters for every field:** strips the object's ability to protect invariants. Expose only data callers genuinely need.
- **Creating interfaces just to mock helpers:** adds complexity without meaningful architectural boundaries. Only abstract dependencies or concepts with a clear reason.
- **Using reflection as the default testing technique:** couples tests to private names and structures. Prefer observable behavior.
- **Verifying helper call order:** locks down implementation. Only verify order when it is part of the side-effect contract.
- **Testing only through huge end-to-end APIs:** can slow feedback and make fault localization hard. Complement with smaller APIs at meaningful use-case or policy levels.
- **Splitting classes just so each class gets its own test:** fragments the design. Split by responsibilities and domain concepts, not by test count.
- **Skipping infrastructure boundary checks:** unit tests with stubs do not prove real adapters work. Add integration tests for repositories, gateways, or serialization where needed.
- **Assuming APIs must be public in Java:** modifiers do not define contracts by themselves. Choose public, protected, package-private, or module exports based on actual consumer scope.

## Checklist for Reviewing APIs and Tests

- [ ] API names express a business action or rule understandable to callers.
- [ ] Tests verify outcomes, errors, or side effects meaningful to callers.
- [ ] Tests do not need to read private fields, call private helpers, or depend on internal processing order.
- [ ] External dependencies are controlled across meaningful boundaries and can be substituted with stubs/fakes in unit tests.
- [ ] Complex rules are extracted into domain objects only when they carry independent responsibilities.
- [ ] Class and method visibility reflects real usage scope, not widened solely for test access.
- [ ] Interactions are verified only when part of the business contract.
- [ ] Integration tests exist for boundaries that test doubles cannot verify.
- [ ] Internal helpers can be renamed or reorganized without fixing behavioral tests.

Keeping APIs focused on business needs helps TDD produce designs callers can understand and trust. Testing through meaningful boundaries, controlling dependencies with suitable test seams, and extracting domain rules when warranted preserve code encapsulation. Consequently, the team can refactor internal details more freely while the test suite continues to guard committed software behavior.
