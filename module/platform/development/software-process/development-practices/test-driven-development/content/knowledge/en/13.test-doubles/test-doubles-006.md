# Choosing real objects when using them is simple and stable

In the **Test Doubles** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, test doubles help control dependencies during testing. However, not every collaborating object needs to be replaced with a mock, stub, or fake. If a real object is simple, fast, deterministic, and causes no unintended side effects, using the object itself usually makes tests easier to understand and more trustworthy.

This principle is especially useful in Test-Driven Development (TDD). Tests should focus on the behavior to verify, keep real business rules on the execution path, and replace only dependencies that make tests slow, unstable, or hard to control. Using too many test doubles can cause tests to verify only how mocks were configured rather than verifying that the software actually works.

## Distinguishing real objects and test doubles

A real object is the actual implementation used by production code. Examples: a discount calculation class, a Money value object, an address formatter, or a pure data validator. These objects usually do not need network, database, or shared resource access.

A test double is an object substituted for a dependency in a test. It can supply predefined data, simulate part of a behavior, or record interactions. Common forms:

- **Stub:** returns predefined responses to check the behavior of the object under test.
- **Fake:** a simplified but working implementation, such as an in-memory data store instead of a real database.
- **Mock:** allows verifying a specific interaction, such as the payment gateway being called with the exact amount.
- **Spy:** records calls or arguments for inspection after execution; depending on the library, a spy may wrap a real object.

A fake is not a real production object. It is a substitute implementation for testing purposes. Distinguishing these two clearly helps describe the exact level of verification the test suite provides.

## When should you use a real object?

Use a real object when it has suitable characteristics:

| Criterion | Signs suited for using real |
|---|---|
| Speed | Construction and method calls are fast, adding no noticeable test slowdown |
| Determinism | Same inputs and configuration always yield the same result |
| Side effects | Does not make network calls, write shared data, or mutate global state |
| Isolation | Can create a fresh instance per case or is an immutable object |
| Complexity | Easy to construct and understand without starting heavy infrastructure |
| Representativeness | Is the very rule or logic that needs testing in the test case |

Examples usually suited for using real objects:

- Value objects like Money, EmailAddress, DateRange, or PositiveQuantity.
- Pure calculators like DiscountPolicy, TaxCalculator, or ShippingFeeCalculator.
- Data converters and formatters with no external resource dependencies.
- Validation rules and value comparisons.
- Standard language collections or data structures.
- Immutable configuration objects.
- Small domain components constructible in memory without needing mocks for control.

If the object's own logic is what needs testing, using the real object ensures tests cover real logic. Mocking the very object needing verification removes the important behavior from the execution path.

## When should you replace a dependency?

Consider a test double or isolation mechanism when a dependency:

- Calls network services, third-party APIs, or payment systems.
- Accesses databases, queues, or shared file systems.
- Depends on current time, randomness, or mutable environment state.
- Is expensive to start up or execute.
- Has side effects unsuitable for repeating in unit tests.
- Struggles to reliably produce error scenarios or rare responses.

For example, testing shipping fee calculation does not need to call a real routing service to fetch distance. A stub returning a fixed distance can test the fee calculation rule. Payment gateway tests should not execute real transactions; a fake or mock can simulate approvals, declines, and timeouts.

Substitution must have a concrete purpose. Do not mock every class just because a mocking library supports it. If a real object is simple and stable, using it usually produces a test with less setup and tests more real logic.

## Example: using a real DiscountPolicy in tests

Suppose a business requirement states that orders with a subtotal of 100,000 VND or more receive a 10% discount; orders below that receive no discount. Negative subtotals are invalid input.

This is a pure rule: the input is an amount, the output is the discount amount. It needs no network, database, or system clock. We can test the real implementation directly.

~~~java
final class DiscountPolicy {
    long discountFor(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException(
                "subtotal must be non-negative"
            );
        }

        if (subtotal < 100_000) {
            return 0;
        }

        return subtotal / 10;
    }
}
~~~

JUnit 5 tests:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void givesNoDiscountBelowThreshold() {
        assertEquals(0, policy.discountFor(99_999));
    }

    @Test
    void givesTenPercentAtThreshold() {
        assertEquals(10_000, policy.discountFor(100_000));
    }

    @Test
    void calculatesDiscountForLargerSubtotal() {
        assertEquals(20_000, policy.discountFor(200_000));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.discountFor(-1)
        );
    }
}
~~~

Each case calls the real DiscountPolicy. There is no need to mock discountFor because the calculation and threshold condition are the behavior to verify. If you mock this class and configure it to return 10,000, the test only proves code calling the mock receives the configured value; it does not test the discount formula.

Parameterized tests can be used when multiple inputs verify the same rule:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountPolicyBoundaryTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "99999, 0",
        "100000, 10000",
        "150000, 15000",
        "200000, 20000"
    })
    void appliesTheDiscountRule(
        long subtotal,
        long expectedDiscount
    ) {
        assertEquals(expectedDiscount, policy.discountFor(subtotal));
    }
}
~~~

Expected values are determined independently from the requirements. Do not call discountFor again to compute expected values, because then the same bug could appear on both sides of the assertion.

## Combining real objects with test doubles at boundaries

A checkout service may use DiscountPolicy to compute the amount to charge and PaymentGateway to communicate with the payment provider. DiscountPolicy is simple and deterministic, so it should be used real; PaymentGateway is an external boundary, so it needs replacing in unit tests.

~~~text
CheckoutService
    ├── DiscountPolicy (real object)
    └── PaymentGateway (test double)
~~~

Example interface and service:

~~~java
interface PaymentGateway {
    PaymentResult charge(long amount);
}

record PaymentResult(boolean approved, String reference) {}

final class CheckoutService {
    private final DiscountPolicy discountPolicy;
    private final PaymentGateway paymentGateway;

    CheckoutService(
        DiscountPolicy discountPolicy,
        PaymentGateway paymentGateway
    ) {
        this.discountPolicy = discountPolicy;
        this.paymentGateway = paymentGateway;
    }

    PaymentResult checkout(long subtotal) {
        long discount = discountPolicy.discountFor(subtotal);
        long amountToCharge = subtotal - discount;

        return paymentGateway.charge(amountToCharge);
    }
}
~~~

A small fake can record the amount sent and return a controlled result:

~~~java
final class RecordingPaymentGateway implements PaymentGateway {
    private long chargedAmount;
    private boolean called;

    @Override
    public PaymentResult charge(long amount) {
        called = true;
        chargedAmount = amount;
        return new PaymentResult(true, "PAY-TEST-1");
    }

    long chargedAmount() {
        return chargedAmount;
    }

    boolean wasCalled() {
        return called;
    }
}
~~~

Test using real DiscountPolicy and a fake for the payment gateway:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CheckoutServiceTest {
    @Test
    void chargesAmountAfterApplyingRealDiscountPolicy() {
        DiscountPolicy realPolicy = new DiscountPolicy();
        RecordingPaymentGateway paymentGateway =
            new RecordingPaymentGateway();
        CheckoutService service =
            new CheckoutService(realPolicy, paymentGateway);

        PaymentResult result = service.checkout(200_000);

        assertTrue(result.approved());
        assertTrue(paymentGateway.wasCalled());
        assertEquals(180_000, paymentGateway.chargedAmount());
    }
}
~~~

This test case verifies that the service uses the real discount rule properly and sends the discounted amount to the payment gateway. The fake prevents the test from creating a real transaction while providing evidence of the sent argument.

If another test's goal is to verify that DiscountPolicy calculates properly, test the policy directly as in the previous section. If the goal is to verify CheckoutService coordinates properly between policy and payment gateway, keep the policy real and replace the payment gateway. Choose the replacement boundary according to the behavior under test.

## Avoiding over-mocking

Mocking too many objects can tightly couple tests to internal structure. A small refactor like extracting a method or changing an intermediate calculation can cause many mock expectations to fail even when external behavior does not change.

Signs of over-mocking:

- Mocking value objects, collections, or pure calculation classes without reason.
- Mocking a domain class and then configuring the exact result the test needs to assert.
- Verifying every internal call instead of checking meaningful results or side effects.
- Needing many when/thenReturn lines just to initialize a simple object.
- One test having so many mocks and expectations that the main behavior is hard to understand.
- Refactoring class structure breaks tests even while the public contract stays intact.

Example of why not to mock DiscountPolicy when the goal is testing the discount rule:

~~~java
// Does not test the real formula: the result is pre-mocked.
when(discountPolicy.discountFor(200_000)).thenReturn(20_000);

assertEquals(20_000, discountPolicy.discountFor(200_000));
~~~

This test only confirms the mock's configuration. It does not execute DiscountPolicy code. Instantiate the real class and assert the result as in the earlier JUnit example.

However, mocking is not always wrong. If you need to verify that CheckoutService sends a single payment request with the exact amount, a mock or fake at PaymentGateway can fit. What to avoid is mocking non-contractual details or replacing the very logic the test needs to verify.

## Using real objects while keeping tests independent

A real object is only suitable when its usage creates no dependency between test cases. Mutable objects need to be created fresh for each test or reset to a deterministic state.

For example, a ShoppingCart class can be a real object in unit tests if it only stores line items in memory. Each test case should create its own cart:

~~~java
@Test
void addsProductToCart() {
    ShoppingCart cart = new ShoppingCart();

    cart.add(new Product("P-1", "Notebook", 50_000));

    assertEquals(1, cart.items().size());
}
~~~

Do not share a mutable ShoppingCart in a static field across multiple tests. If one case adds a product, another case may receive modified state. Using real objects does not remove the requirement for data isolation.

Also inspect objects holding resources. A class that looks simple but internally opens connections, reads files, or uses global state may not be suitable for direct use in unit tests.

## Common decision scenarios

| Dependency | Usually suitable choice | Reason |
|---|---|---|
| Money or immutable value objects | Use real | Lightweight, deterministic, and is the logic under test |
| Pure DiscountPolicy | Use real | No I/O; output depends only on input |
| String formatters | Use real | Easy to construct, fast feedback |
| In-memory collections | Use real | No need to simulate standard structures |
| System clock | Inject Clock and use Clock.fixed in tests | Time results are controlled, independent of run time |
| Random number generation | Inject seeded random source or stub | Data can be reproduced |
| Production database | Use test database/container for integration tests or appropriate fake for unit tests | Avoids side effects and shared state |
| External payment API | Fake/mock/stub | Does not create real transactions and can simulate errors |
| Email sending service | Fake or mock | Does not send real emails in unit tests |
| File system | Use temporary directory if testing real I/O; fake if only testing rules | Isolates paths and data |
| Message broker queue | Fake for unit tests; test broker for integration tests | Controls messages and resource lifecycle |

A choice can change by test level. For example, a real repository with a test database can fit in integration tests, whereas a fake repository fits testing service logic in unit tests. Do not call a fake a real repository; clearly describe what was verified.

## Controlling time and configuration instead of mocking everything

Some dependencies do not need mocking if the library provides a configurable real implementation for stable results.

For time, Java provides Clock. Production code accepts Clock via constructor:

~~~java
import java.time.Clock;
import java.time.Instant;

final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

In tests, use Clock.fixed to supply a deterministic instant:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ExpirationServiceTest {
    @Test
    void expiresAtCurrentInstantIsExpired() {
        Instant now = Instant.parse("2026-01-15T10:00:00Z");
        Clock fixedClock = Clock.fixed(now, ZoneOffset.UTC);
        ExpirationService service = new ExpirationService(fixedClock);

        assertTrue(service.isExpired(now));
    }
}
~~~

Clock.fixed is a real JDK Clock implementation with a fixed instant. It produces deterministic results without mocking every time call. The same approach applies to configuration, locale, or injectable random sources.

## Placing test doubles at appropriate boundaries

A testable design typically separates domain logic and ports communicating with the outside world. Domain logic takes data and returns results, while adapters or gateways perform I/O.

~~~text
         Input
           |
           v
    +----------------+
    | Business logic |
    +----------------+
       |          |
       v          v
  Real policy   Gateway interface
                    |
                    v
              External adapter
~~~

In unit tests, keep business logic and real policies on the execution path. Replace external gateways with fakes, stubs, or mocks. In integration tests, verify real adapters against an isolated test environment. Thus, each test type has a clear purpose.

Do not replace every class across every layer at once. If all objects are mocks, tests may merely prove that mocks were called according to a script defined by the test itself.

## Decision process in TDD

When writing a new test, decide for each dependency:

1. **Identify behavior under test:** is the test verifying a domain rule, orchestration, or integration with an external system?
2. **Evaluate the dependency:** is it fast, deterministic, isolated, and free of side effects?
3. **Use real if appropriate:** keep value objects, calculators, and pure logic real so tests exercise real behavior.
4. **Replace at boundaries:** use stubs, fakes, or mocks for networks, databases, payments, emails, and unstable sources.
5. **Configure instead of mocking when possible:** use Clock.fixed, immutable configuration, or random seeds to keep behavior deterministic.
6. **Run tests and observe:** confirm the test fails because behavior is not yet right, then implement minimally to reach Green.
7. **Re-evaluate after refactoring:** if tests fail solely because internal structure changed, check whether mocks are coupled too tightly to implementation.

Choosing a real object or a test double is not a one-time decision for an entire class. Each dependency should be evaluated according to the specific behavior the test aims to verify.

## Common mistakes

- **Mocking every dependency out of habit:** tests lose the real logic of simple objects and become verbose.
- **Mocking the class under test itself:** assertions only check configured data instead of real behavior.
- **Using real objects that have side effects:** tests can send emails, create transactions, or mutate shared data.
- **Using a fake and assuming real integration was tested:** fakes do not verify production configuration, protocols, or behavior.
- **Sharing mutable real objects across cases:** one test's state affects another test.
- **Using mocks to check internal details:** refactoring can break tests even when the contract is unchanged.
- **Replacing too many layers:** no real execution path remains across the components needing testing.
- **Not simulating error branches:** configuring only success leaves timeouts, declines, or connection errors untested.

## Review checklist before choosing a test double

- Does the real object run fast and yield deterministic results?
- Does it avoid I/O, global state, and unwanted side effects?
- Is the object's logic the very behavior needing verification?
- If using real, does each case have its own instance or data?
- If replacing, does the test double sit at the right dependency boundary?
- Does the fake, stub, or mock simulate the required contract accurately?
- Do assertions verify business outcomes or meaningful interactions rather than just checking mocks?
- Is a separate integration test needed to verify the real adapter or service?
- Can the test run standalone, repeatably, and independently of order?

When a real object is simple, fast, and stable, using it usually keeps tests concise and tests real production logic. Reserve test doubles for hard-to-control dependencies like networks, databases, real-time clocks, or external services. In TDD, this choice keeps the behavior needing verification on the execution path while establishing clear boundaries so tests receive fast, trustworthy feedback.
