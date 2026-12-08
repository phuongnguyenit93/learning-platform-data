# Testing Domain Services with Controllable Data and Dependencies

In Domain-Driven Design (DDD), a Domain Service represents an important business behavior that does not naturally belong to a specific Entity or Value Object. A domain service typically takes input objects or values, applies rules, and returns a business-meaningful result. To test reliably, we need to control the input data and the dependencies that influence the service's decisions.

A Domain Service may depend on the current time, policies, lookup data, or another domain service. If those dependencies are called directly against external systems, tests quickly become slow, flaky, and hard to reproduce. Designing dependencies behind abstractions, then supplying intentional test doubles, makes it possible to verify business behavior repeatably.

This lesson explains how to identify what to test in a Domain Service, structure test data, use fakes or stubs to control dependencies, fix time using `Clock`, test boundary cases, and distinguish unit tests from integration tests. The running example uses a service that evaluates customer eligibility for a promotion.

## 1. Domain Services and Responsibilities to Test

### 1.1. When Does a Behavior Belong to a Domain Service?

A behavior should live in a Domain Service when it expresses a domain rule that does not naturally belong to a single Entity or Value Object.

For example, evaluating whether a promotion applies to an order may simultaneously require:

- The promotion campaign's policy.
- The customer's membership tier.
- The order's value.
- How many times the customer has already used the promotion.
- The evaluation timestamp.

None of those objects necessarily owns the entire decision. A `PromotionEligibilityService` can express the rule coordinating this information and return an eligibility decision or a rejection reason.

A Domain Service should not become a home for all logic. If a behavior only mutates one Entity's state, consider placing it in that Entity. If a behavior only validates an independent value, a Value Object may be a better fit.

### 1.2. Test Business Behavior, Not Internal Structure

A good test focuses on outcomes observable by callers of the model:

- For which inputs does the service approve?
- Which conditions cause the service to reject?
- When multiple conditions fail, which reason is returned?
- Are dependencies called with the required identifiers and parameters?
- How are technical errors from dependencies handled under the contract?

Do not test details such as private method call order, internal variable names, or loop structures when they are not business commitments. When implementation changes while behavior stays correct, tests should continue passing.

### 1.3. Distinguishing Domain Services from Application Services

The two service types serve different purposes:

| Component | Responsibility | Example |
|---|---|---|
| Domain Service | Decides or calculates according to business rules | Evaluates whether a customer is eligible for a promotion |
| Application Service | Orchestrates a use case | Loads customer and order, calls Domain Service, saves result |
| Infrastructure Adapter | Connects to external systems | Reads promotion usage history from database or API |

Unit tests for a Domain Service usually do not need to start Spring, a database, or a message broker. Those components are tested at the appropriate integration layer.

## 2. Define the Service Contract Before Writing Tests

Before creating test doubles, write down the inputs, outputs, conditions, and dependencies of the Domain Service clearly.

### 2.1. Describe Behavior with Business Examples

Suppose a promotion has the following conditions:

- The campaign is active only from the start instant until before the end instant.
- Only customers in specified membership tiers may participate.
- The order value must meet a minimum threshold.
- Each customer may use the promotion up to a maximum number of times.
- When all conditions are satisfied, the service returns an eligible decision.

This is a hypothetical policy for the lesson. Real systems must confirm how expiration intervals are defined, how uses are counted, and how canceled or refunded orders are handled.

### 2.2. Write a Decision Table

A decision table makes the branches needing tests visible:

| Condition | Expected Result |
|---|---|
| Promotion has not started yet | Reject: not yet effective |
| Promotion has expired | Reject: expired |
| Membership tier not supported | Reject: ineligible tier |
| Order value below minimum threshold | Reject: below minimum order |
| Usage count has reached limit | Reject: usage limit reached |
| All conditions met | Approved |

This table is the basis for creating test cases. Each row should have at least one test case. Boundary conditions such as exact start instant, exact end instant, and exact monetary threshold must be tested explicitly.

### 2.3. Define Evaluation Order

If the service returns the first rejection reason, the check order is part of observable behavior. For example, what reason will a customer receive if they both have an ineligible tier and an order below the minimum?

Two common designs exist:

- Return the first reason according to a policy-defined order.
- Collect all failing reasons into a single result.

Choose according to business needs and express it clearly in the contract. This lesson returns the first reason to keep the example simple and easy to verify.

## 3. Designing Dependencies to Be Controllable in Tests

### 3.1. Do Not Call Infrastructure Directly from a Domain Service

If a Domain Service opens database connections, makes HTTP calls, or reads the system clock directly, tests depend on the external environment. A network glitch or changing data can break tests even though domain rules have not changed.

Instead, a Domain Service should receive dependencies via constructor or parameters. Dependencies express business needs via appropriate interfaces or abstractions.

For example, the service needs to know how many times a customer has used a promotion. It can depend on a read-only interface:

~~~java
public interface PromotionUsageLookup {
    int completedUses(CustomerId customerId, PromotionId promotionId);
}
~~~

In production, an adapter can query the database. In unit tests, a small fake returns the usage count configured by the test.

### 3.2. Use `Clock` Instead of Calling System Time Directly

Avoid scattering `Instant.now()` inside logic that needs testing. When tests run at different times, outcomes can vary.

Inject `java.time.Clock` into the service:

~~~java
public PromotionEligibilityService(
    PromotionUsageLookup usageLookup,
    Clock clock
) {
    this.usageLookup = usageLookup;
    this.clock = clock;
}
~~~

Production can use `Clock.systemUTC()`. Tests use `Clock.fixed(...)` so time always stays deterministic.

This approach allows exact testing of start times, end times, and date/time-dependent conditions.

### 3.3. Distinguish Dependencies from Input Data

Not every value needs to be mocked:

- `Customer`, `Promotion`, and `Money` are domain input data; construct real objects with meaningful values.
- `Clock` is a dependency providing time; use a fixed clock.
- `PromotionUsageLookup` is a data source requiring lookup; use a fake or stub.
- The database adapter is infrastructure; test separately with integration tests.

Prefer real domain objects in unit tests. Mocking too many Entities or Value Objects can make tests verify only how mocks were configured rather than verifying actual rules.

### 3.4. Create Abstractions Only at Reasonable Boundaries

Do not create an interface for every class just to make mocking easier. A pure calculation can take parameters directly and need no other dependencies.

An abstraction is useful when it represents a data source, policy, or external capability that the Domain Service needs to use. Interfaces should speak domain language, such as `PromotionUsageLookup`, rather than generic technical names like `GenericService`.

## 4. Building the Domain Service Example

The Java snippets below use Java 17. Standard imports are omitted to focus on the model; public types can be placed in separate files during implementation.

### 4.1. Domain Data Types

~~~java
public record CustomerId(String value) {
    public CustomerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Customer id is required"
            );
        }
    }
}
~~~

~~~java
public record PromotionId(String value) {
    public PromotionId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Promotion id is required"
            );
        }
    }
}
~~~

~~~java
public enum MembershipTier {
    BASIC,
    SILVER,
    GOLD
}
~~~

~~~java
public record Customer(
    CustomerId id,
    MembershipTier tier
) {
    public Customer {
        Objects.requireNonNull(id);
        Objects.requireNonNull(tier);
    }
}
~~~

`Money` represents a monetary amount and currency. This example allows non-negative values and compares two amounts of the same currency:

~~~java
public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Money cannot be negative"
            );
        }
    }

    public boolean isAtLeast(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount) >= 0;
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currencies must match"
            );
        }
    }
}
~~~

### 4.2. `Promotion` Holding Campaign Policy

~~~java
public record Promotion(
    PromotionId id,
    Instant startsAt,
    Instant endsAt,
    Money minimumOrder,
    Set<MembershipTier> eligibleTiers,
    int maxUsesPerCustomer
) {
    public Promotion {
        Objects.requireNonNull(id);
        Objects.requireNonNull(startsAt);
        Objects.requireNonNull(endsAt);
        Objects.requireNonNull(minimumOrder);
        Objects.requireNonNull(eligibleTiers);

        if (!endsAt.isAfter(startsAt)) {
            throw new IllegalArgumentException(
                "Promotion end must be after start"
            );
        }

        if (maxUsesPerCustomer <= 0) {
            throw new IllegalArgumentException(
                "Usage limit must be positive"
            );
        }

        eligibleTiers = Set.copyOf(eligibleTiers);

        if (eligibleTiers.isEmpty()) {
            throw new IllegalArgumentException(
                "At least one eligible tier is required"
            );
        }
    }

    public boolean isActiveAt(Instant instant) {
        return !instant.isBefore(startsAt)
            && instant.isBefore(endsAt);
    }

    public boolean accepts(MembershipTier tier) {
        return eligibleTiers.contains(tier);
    }
}
~~~

The policy in the example uses a start-inclusive, end-exclusive interval: the start instant is accepted, while the end instant is no longer active. If the business chooses a different convention, update `isActiveAt` and the corresponding boundary tests.

### 4.3. Evaluation Result

~~~java
public enum RejectionReason {
    NOT_STARTED,
    EXPIRED,
    INELIGIBLE_TIER,
    ORDER_BELOW_MINIMUM,
    USAGE_LIMIT_REACHED
}
~~~

~~~java
public record PromotionDecision(
    boolean eligible,
    RejectionReason rejectionReason
) {
    public PromotionDecision {
        if (eligible && rejectionReason != null) {
            throw new IllegalArgumentException(
                "An eligible decision cannot have a rejection reason"
            );
        }

        if (!eligible && rejectionReason == null) {
            throw new IllegalArgumentException(
                "A rejected decision requires a reason"
            );
        }
    }

    public static PromotionDecision approved() {
        return new PromotionDecision(true, null);
    }

    public static PromotionDecision rejected(
        RejectionReason reason
    ) {
        return new PromotionDecision(false, reason);
    }
}
~~~

The result is a simple Value Object that helps callers distinguish an approved decision from each rejection reason. A sealed interface or dedicated result types can be used if the domain has more complex result variants.

### 4.4. Usage History Lookup Interface

~~~java
public interface PromotionUsageLookup {
    int completedUses(
        CustomerId customerId,
        PromotionId promotionId
    );
}
~~~

This interface returns only the number of completed uses as defined by the business. It does not decide whether the promotion is valid; that decision belongs to the Domain Service.

### 4.5. Implementing the Domain Service

~~~java
public final class PromotionEligibilityService {

    private final PromotionUsageLookup usageLookup;
    private final Clock clock;

    public PromotionEligibilityService(
        PromotionUsageLookup usageLookup,
        Clock clock
    ) {
        this.usageLookup = Objects.requireNonNull(usageLookup);
        this.clock = Objects.requireNonNull(clock);
    }

    public PromotionDecision evaluate(
        Promotion promotion,
        Customer customer,
        Money orderSubtotal
    ) {
        Objects.requireNonNull(promotion);
        Objects.requireNonNull(customer);
        Objects.requireNonNull(orderSubtotal);

        Instant now = clock.instant();

        if (now.isBefore(promotion.startsAt())) {
            return PromotionDecision.rejected(
                RejectionReason.NOT_STARTED
            );
        }

        if (!promotion.isActiveAt(now)) {
            return PromotionDecision.rejected(
                RejectionReason.EXPIRED
            );
        }

        if (!promotion.accepts(customer.tier())) {
            return PromotionDecision.rejected(
                RejectionReason.INELIGIBLE_TIER
            );
        }

        if (!orderSubtotal.isAtLeast(promotion.minimumOrder())) {
            return PromotionDecision.rejected(
                RejectionReason.ORDER_BELOW_MINIMUM
            );
        }

        int completedUses = usageLookup.completedUses(
            customer.id(),
            promotion.id()
        );

        if (completedUses < 0) {
            throw new IllegalStateException(
                "Usage lookup returned a negative count"
            );
        }

        if (completedUses >= promotion.maxUsesPerCustomer()) {
            return PromotionDecision.rejected(
                RejectionReason.USAGE_LIMIT_REACHED
            );
        }

        return PromotionDecision.approved();
    }
}
~~~

The service checks conditions in the defined order. Only when the campaign is active, the customer has an eligible tier, and the order meets the threshold does it need to query usage history.

A technical error from `PromotionUsageLookup` propagates out for the application layer to decide how to handle. Do not turn a database error or timeout into a “customer is ineligible” conclusion, because the two outcomes have different meanings.

## 5. Creating Intentional Test Data

### 5.1. Use Fixtures to Describe Context

A fixture is a set of data prepared for a group of tests. Good fixtures help readers understand business conditions without wading through excessive setup lines.

Example:

~~~java
class PromotionEligibilityServiceTest {

    private static final Instant NOW =
        Instant.parse("2026-05-10T10:00:00Z");

    private static final Currency VND =
        Currency.getInstance("VND");

    private Promotion activePromotion() {
        return new Promotion(
            new PromotionId("PROMO-1"),
            NOW.minus(Duration.ofDays(1)),
            NOW.plus(Duration.ofDays(1)),
            new Money(new BigDecimal("500000"), VND),
            Set.of(MembershipTier.SILVER, MembershipTier.GOLD),
            1
        );
    }

    private Customer goldCustomer() {
        return new Customer(
            new CustomerId("CUS-1"),
            MembershipTier.GOLD
        );
    }

    private Money eligibleSubtotal() {
        return new Money(new BigDecimal("800000"), VND);
    }
}
~~~

The fixtures clearly express: the promotion is currently active, the customer belongs to an accepted tier, and the order exceeds the minimum amount.

Avoid using arbitrary data such as `BigDecimal("1")` across every test. Choose values that help readers recognize which condition is being tested.

### 5.2. Each Test Should Vary One Primary Condition

When testing an ineligible customer tier, keep all other conditions valid. When testing an order value below threshold, keep the promotion active and the customer in an eligible tier.

This makes root causes easy to pinpoint if a test fails. Changing multiple factors at once may only prove that some condition rejected the input, without proving the target condition works properly.

### 5.3. Test Both Sides of Thresholds

For a rule with a threshold, test:

- Immediately below the threshold.
- Exactly at the threshold.
- Immediately above the threshold.

For example, if `minimumOrder` is 500,000 VND, test 499,999, 500,000, and 500,001 VND. This catches mistakes between `<` and `<=`.

Similarly, for time, test immediately before the start instant, exactly at the start instant, immediately before the end instant, and exactly at the end instant according to the chosen policy.

## 6. Using Fakes and Stubs to Control Dependencies

### 6.1. Stubs Return Predefined Data

A stub is a test double that supplies a fixed result to exercise a branch.

~~~java
PromotionUsageLookup noPriorUses = (customerId, promotionId) -> 0;
~~~

This stub lets us test the case where the customer has not yet used the promotion. It needs no database or network data.

A lambda can be used when the interface has a single method and the substitute behavior is simple.

### 6.2. Fakes Simulate Lightweight Stateful Behavior

A fake is a simple implementation that stores data in memory. It is useful when multiple tests need to configure different usage counts.

~~~java
final class InMemoryPromotionUsageLookup
    implements PromotionUsageLookup {

    private record UsageKey(
        CustomerId customerId,
        PromotionId promotionId
    ) {
    }

    private final Map<UsageKey, Integer> counts =
        new HashMap<>();

    public void setCompletedUses(
        CustomerId customerId,
        PromotionId promotionId,
        int count
    ) {
        counts.put(new UsageKey(customerId, promotionId), count);
    }

    @Override
    public int completedUses(
        CustomerId customerId,
        PromotionId promotionId
    ) {
        return counts.getOrDefault(
            new UsageKey(customerId, promotionId),
            0
        );
    }
}
~~~

This fake suffices for unit tests because the goal is controlling lookup outcomes. It does not simulate transactions, indexes, SQL, or concurrency of a real database.

### 6.3. When to Use Mocks?

Mocks are useful when verifying that an interaction is required, such as:

- A dependency is called with the exact customer ID and promotion ID.
- A notification request must be issued after a decision.
- An external port is not called when input conditions are already invalid.

Do not mock every object in a test. If a test verifies only method invocations without checking business outcomes, it can pass even when the decision is wrong.

### 6.4. Avoid Overly Clever Fakes

Fakes should be simple and trustworthy. If a fake reimplements full database rules or production policies, tests may end up verifying two different versions of the same logic.

For important algorithms or policies, prefer using the real implementation in unit tests. Fakes should only replace data sources or external capabilities that tests need to control.

## 7. Fixing Time for Exact Testing

### 7.1. Creating a Fixed `Clock`

JUnit tests can use:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-05-10T10:00:00Z"),
    ZoneOffset.UTC
);
~~~

When `fixedClock.instant()` is called, the result is always the exact same timestamp. Tests do not depend on the date and time of the machine running them.

### 7.2. Testing Start and End Instants

With a start-inclusive, end-exclusive interval policy:

- `now < startsAt`: not yet active.
- `now == startsAt`: active.
- `startsAt < now < endsAt`: active.
- `now == endsAt`: expired.
- `now > endsAt`: expired.

Boundary timestamps should be tested because timezone, precision, or comparison operator bugs often surface there.

### 7.3. Do Not Use `sleep` in Unit Tests

`Thread.sleep()` makes tests slow and dependent on OS scheduling. For time-based logic, shift timestamps by creating another `Clock` or using an adjustable `Clock` in tests.

If business logic involves local timezones, specify timezones and daylight saving time explicitly. Avoid relying on the default timezone of a developer's machine or CI runner.

## 8. Writing Unit Tests for the Domain Service

### 8.1. Testing the Eligible Case

~~~java
@Test
void shouldApprovePromotionForEligibleCustomer() {
    Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
    PromotionUsageLookup usageLookup = (customerId, promotionId) -> 0;

    PromotionEligibilityService service =
        new PromotionEligibilityService(usageLookup, clock);

    PromotionDecision decision = service.evaluate(
        activePromotion(),
        goldCustomer(),
        eligibleSubtotal()
    );

    assertTrue(decision.eligible());
    assertNull(decision.rejectionReason());
}
~~~

This test uses real domain objects, a fixed `Clock`, and a simple stub for usage history.

### 8.2. Testing an Ineligible Customer Tier

~~~java
@Test
void shouldRejectCustomerWithIneligibleTier() {
    PromotionEligibilityService service =
        new PromotionEligibilityService(
            (customerId, promotionId) -> 0,
            Clock.fixed(NOW, ZoneOffset.UTC)
        );

    Customer basicCustomer = new Customer(
        new CustomerId("CUS-2"),
        MembershipTier.BASIC
    );

    PromotionDecision decision = service.evaluate(
        activePromotion(),
        basicCustomer,
        eligibleSubtotal()
    );

    assertFalse(decision.eligible());
    assertEquals(
        RejectionReason.INELIGIBLE_TIER,
        decision.rejectionReason()
    );
}
~~~

Only the membership tier changes compared to the valid fixture. Thus, the test focuses directly on the tier condition.

### 8.3. Testing Order Value Just Below Threshold

~~~java
@Test
void shouldRejectOrderBelowMinimum() {
    PromotionEligibilityService service =
        new PromotionEligibilityService(
            (customerId, promotionId) -> 0,
            Clock.fixed(NOW, ZoneOffset.UTC)
        );

    Money subtotal = new Money(
        new BigDecimal("499999"),
        VND
    );

    PromotionDecision decision = service.evaluate(
        activePromotion(),
        goldCustomer(),
        subtotal
    );

    assertEquals(
        RejectionReason.ORDER_BELOW_MINIMUM,
        decision.rejectionReason()
    );
}
~~~

Add a test at exactly 500,000 VND to confirm the threshold is inclusive of the minimum value.

### 8.4. Testing Usage Limit Reached

~~~java
@Test
void shouldRejectWhenUsageLimitReached() {
    PromotionUsageLookup usageLookup =
        (customerId, promotionId) -> 1;

    PromotionEligibilityService service =
        new PromotionEligibilityService(
            usageLookup,
            Clock.fixed(NOW, ZoneOffset.UTC)
        );

    PromotionDecision decision = service.evaluate(
        activePromotion(),
        goldCustomer(),
        eligibleSubtotal()
    );

    assertEquals(
        RejectionReason.USAGE_LIMIT_REACHED,
        decision.rejectionReason()
    );
}
~~~

With a limit of 1, 1 completed use means the customer has no remaining uses. Also test count 0 and counts exceeding the limit in case historical data can be entered inconsistently.

### 8.5. Testing Before Start and at End Instant

~~~java
@Test
void shouldRejectBeforePromotionStarts() {
    Clock beforeStart = Clock.fixed(
        NOW.minus(Duration.ofDays(2)),
        ZoneOffset.UTC
    );

    PromotionEligibilityService service =
        new PromotionEligibilityService(
            (customerId, promotionId) -> 0,
            beforeStart
        );

    PromotionDecision decision = service.evaluate(
        activePromotion(),
        goldCustomer(),
        eligibleSubtotal()
    );

    assertEquals(
        RejectionReason.NOT_STARTED,
        decision.rejectionReason()
    );
}
~~~

~~~java
@Test
void shouldRejectAtPromotionEndInstant() {
    Promotion promotion = activePromotion();

    Clock atEnd = Clock.fixed(
        promotion.endsAt(),
        ZoneOffset.UTC
    );

    PromotionEligibilityService service =
        new PromotionEligibilityService(
            (customerId, promotionId) -> 0,
            atEnd
        );

    PromotionDecision decision = service.evaluate(
        promotion,
        goldCustomer(),
        eligibleSubtotal()
    );

    assertEquals(
        RejectionReason.EXPIRED,
        decision.rejectionReason()
    );
}
~~~

The end-instant test verifies the end-exclusive policy. Another test should verify that the exact start instant is accepted.

### 8.6. Testing That Dependencies Receive Correct Parameters

If lookup is executed only after earlier conditions pass, you can use a recording fake:

~~~java
final class RecordingPromotionUsageLookup
    implements PromotionUsageLookup {

    private CustomerId lastCustomerId;
    private PromotionId lastPromotionId;
    private int completedUses;

    RecordingPromotionUsageLookup(int completedUses) {
        this.completedUses = completedUses;
    }

    @Override
    public int completedUses(
        CustomerId customerId,
        PromotionId promotionId
    ) {
        this.lastCustomerId = customerId;
        this.lastPromotionId = promotionId;
        return completedUses;
    }

    CustomerId lastCustomerId() {
        return lastCustomerId;
    }

    PromotionId lastPromotionId() {
        return lastPromotionId;
    }
}
~~~

After calling the service, the test can assert that the exact identifiers were passed. Likewise, a test for an ineligible-tier customer can assert that the lookup was not invoked if the contract requires short-circuiting.

Verify interactions only when they are a meaningful part of behavior or ensure unnecessary data access is avoided. Do not make tests overly coupled to internal call order.

## 9. Testing Boundary Data and Invalid Data

### 9.1. Testing Model Constructors

`Promotion` should reject invalid time ranges, non-positive usage limits, and empty tier sets. These conditions belong to `Promotion`'s own policy and can be tested separately with unit tests for the Value Object or Entity.

### 9.2. Testing Incompatible Currencies

If `subtotal` and `minimumOrder` have different currencies, the example should reject with a clear exception or apply a modeled conversion rule. Do not silently compare two monetary amounts based only on `amount`.

### 9.3. Testing Abnormal Dependency Data

If `PromotionUsageLookup` returns a negative number, the example throws `IllegalStateException`. This is data violating the dependency's contract, not a conclusion that the customer is eligible or ineligible.

Also decide how to handle a connection error thrown by the lookup:

- Let the error propagate up to the application layer.
- Translate it into a technical domain error with clear semantics.
- Retry at the application layer if the error is recoverable.

Do not turn a timeout into a usage count of 0, as that could grant promotions against policy.

### 9.4. Distinguishing Business Outcomes from Technical Errors

| Scenario | Outcome Type |
|---|---|
| Customer lacks eligible tier | Business rejection |
| Order below minimum amount | Business rejection |
| Promotion expired | Business rejection |
| Database unreachable | Technical error |
| Negative lookup count | Dependency contract violation |
| Malformed request format | Input validation error |

Tests must confirm these cases are not collapsed into a single generic outcome that misleads callers.

## 10. Distinguishing Unit Tests, Integration Tests, and Contract Tests

### 10.1. Unit Tests Verify Domain Service Rules

Unit tests should run fast without needing a database or network. They use real domain data and fakes/stubs for dependencies that must be controlled.

Appropriate test coverage:

- Eligible and ineligible conditions.
- Thresholds and boundary timestamps.
- Rejection reason precedence order.
- Return values.
- Exceptions when inputs or dependencies violate contracts.
- Required interactions with abstractions.

### 10.2. Integration Tests Verify Adapters and Infrastructure

Integration tests confirm that the real implementation of `PromotionUsageLookup` reads data accurately from the database or external system.

Examples:

- The query counting uses filters accurately by customer and promotion.
- Canceled or refunded records are counted per policy.
- Transaction and isolation levels are appropriate.
- Database mapping does not distort data semantics.

There is no need to repeat the Domain Service's entire decision table in integration tests. Focus on verifying the contract between real components.

### 10.3. Contract Tests Verify Agreements Between Systems

If the lookup calls an API provided by another system, contract tests can verify that requests and responses conform to the agreed specification.

They help catch schema changes or field-meaning changes that unit tests with fakes cannot detect.

### 10.4. Do Not Use Unit Tests to Simulate the Entire System

If a test has to boot multiple services, databases, brokers, and containers just to verify a domain decision, the boundary between domain and infrastructure may not be clear.

Conversely, if there are no integration tests for adapters, fakes can hide query or mapping bugs. Choose test types based on the risk being verified.

## 11. Separating Decision Logic from Side-Effect Execution

A Domain Service should usually return a business result. The Application Service is responsible for executing side effects such as saving data, publishing messages, or calling payment gateways.

Example:

~~~java
public class ApplyPromotionUseCase {

    private final CustomerRepository customers;
    private final OrderRepository orders;
    private final PromotionRepository promotions;
    private final PromotionEligibilityService eligibilityService;
    private final OrderDiscountPolicy discountPolicy;
    private final UnitOfWork unitOfWork;

    public ApplyPromotionUseCase(
        CustomerRepository customers,
        OrderRepository orders,
        PromotionRepository promotions,
        PromotionEligibilityService eligibilityService,
        OrderDiscountPolicy discountPolicy,
        UnitOfWork unitOfWork
    ) {
        this.customers = customers;
        this.orders = orders;
        this.promotions = promotions;
        this.eligibilityService = eligibilityService;
        this.discountPolicy = discountPolicy;
        this.unitOfWork = unitOfWork;
    }

    public void execute(
        CustomerId customerId,
        OrderId orderId,
        PromotionId promotionId
    ) {
        Customer customer = customers.get(customerId);
        Order order = orders.get(orderId);
        Promotion promotion = promotions.get(promotionId);

        PromotionDecision decision =
            eligibilityService.evaluate(
                promotion,
                customer,
                order.subtotal()
            );

        if (!decision.eligible()) {
            throw new PromotionNotEligibleException(
                decision.rejectionReason()
            );
        }

        order.applyDiscount(
            discountPolicy.discountFor(promotion, order.subtotal())
        );

        orders.save(order);
        unitOfWork.commit();
    }
}
~~~

This example only illustrates responsibility boundaries; discount calculation and recording usage redemption must follow real business policies.

Unit tests for `PromotionEligibilityService` do not need to verify saving `Order`. The use case has its own tests confirming it loads the right data, invokes the domain service, applies the outcome, and saves the Aggregate.

Separating decision from side effects keeps tests focused and prevents forcing the Domain Service to depend on transactions, ORMs, or frameworks.

## 12. Beware of Limit Checks Under Concurrency

An important point: `PromotionEligibilityService` in the example above only reads completed uses. Two concurrent requests may both read a count of 0 and both be evaluated as eligible even when the limit is 1.

Therefore, an eligibility decision is not yet a reservation guaranteeing the promotion slot. If the business requires a strict cap, a reservation or redemption-consumption behavior protected atomically at the Aggregate or database is needed.

An example flow might be:

1. Domain Service evaluates initial eligibility.
2. Application Service requests creating a `PromotionRedemption` or reserving a slot.
3. Aggregate or database enforces the concurrent usage limit.
4. Only one request secures the final slot.
5. The remaining request receives a rejection or retryable conflict.

Unit tests of the Domain Service do not prove that such concurrency control is safe. Integration tests with a real database or suitable concurrency tests are needed to verify usage-limit invariants.

This also reinforces proper responsibility placement: the Domain Service evaluates rules based on data; reserving a limited resource requires its own consistency boundary.

## 13. Common Mistakes When Testing Domain Services

### Using System Time Directly

Tests may pass today and fail tomorrow. Inject `Clock` and fix time in tests.

### Calling a Real Database in Unit Tests

Unit tests become slow and dependent on environment data. Replace read ports with fakes; test real adapters in integration tests.

### Mocking Entities and Value Objects Too

Tests reflect only mock behavior and do not check real model invariants. Use real domain objects with clear fixtures.

### Testing Only the Happy Path

Bugs often hide at boundary timestamps, monetary thresholds, missing data, and usage limits. Turn the decision table into a test suite.

### Testing Too Many Internal Details

Tests coupled to private helper call counts or implementation ordering can break during refactoring even when business behavior is unchanged. Verify interactions only when part of the contract.

### Swallowing Dependency Errors

Returning “ineligible” when a database times out can show users misleading messages and mask outages. Distinguish business rejections from technical errors.

### Having a Fake Reimplement the Rule Under Test

If a fake decides customer eligibility itself, the test no longer tests the Domain Service. Fakes should only supply data or simulate external capabilities.

### Letting the Domain Service Execute All Side Effects

If a domain service decides, saves data, sends emails, and makes HTTP calls, tests become hard to isolate. Separate domain decisions from use case orchestration and adapters.

### Confusing Unit Tests with Concurrency Testing

A fake returning a fixed count cannot prove usage limits hold under concurrent requests. Integration tests are required for transactions and constraints.

## 14. Test Organization Pattern and Checklist

A readable test structure can group by behavior:

~~~text
PromotionEligibilityServiceTest
    shouldApproveWhenAllConditionsAreMet
    shouldRejectBeforeStart
    shouldRejectAtEndInstant
    shouldRejectIneligibleTier
    shouldRejectBelowMinimum
    shouldRejectWhenUsageLimitReached
    shouldQueryUsageWithCorrectIdentifiers
    shouldNotQueryUsageWhenEarlierRuleRejects
    shouldPropagateUsageLookupFailure
~~~

Checklist before finishing:

- The input and output contract of the Domain Service is clear.
- Rules are written as a decision table or Given-When-Then examples.
- Test data is constructed explicitly and carries business meaning.
- Real Value Objects and Entities are used where appropriate.
- `Clock` is controlled if rules depend on time.
- Repositories or data sources are replaced by fakes/stubs in unit tests.
- Tests cover thresholds, boundary timestamps, and rejection branches.
- Technical errors are distinguished from business outcomes.
- Tests do not depend unnecessarily on internal implementation ordering.
- Integration tests verify real adapters and queries.
- Concurrency is tested separately if invariants involve shared limits.
- Tests run repeatably with identical outcomes.

## 15. Practice Exercise: Testing a Shipping Fee Policy

An e-commerce platform has a Domain Service evaluating shipping fees based on:

- Delivery zone.
- Order weight.
- Delivery service type.
- Free-shipping threshold by order value.
- Order cutoff time.

Hypothetical policy:

- Orders above the specified value qualify for free standard shipping.
- Out-of-service zones are rejected.
- Weight exceeding the standard service limit requires selecting another service.
- Fee rates vary by zone and service type.
- Order cutoff time affects the estimated delivery date.

Carry out the following:

1. Identify which behaviors belong to the Domain Service.
2. Identify which data are Value Objects and which require lookup.
3. Design an interface for rate tables or delivery zone policies.
4. Fix `Clock` to test order cutoff timestamps.
5. Create a fake for the rate table with predefined zones and rates.
6. Write tests for free-shipping orders, out-of-service zones, overweight orders, and exact thresholds.
7. Separate an integration test to verify the adapter reads rate tables from a real source.
8. Identify which cases require concurrency testing if delivery capacity limits exist per time slot.

### 15.1. Suggested Data Organization

| Data | How to Control in Unit Tests |
|---|---|
| Delivery zone | Create a Value Object with a fixed zone code |
| Weight | Create `Weight` with explicit unit of measure |
| Order value | Create `Money` with specified currency |
| Service type | Use an enum or Value Object |
| Rate table | Fake returning predefined fees |
| Order received time | `Clock.fixed` |
| Result | Compare fee, delivery date, or rejection reason |

The goal is for each test to clarify one rule. There is no need to spin up a database or call a real carrier to verify domain decision logic.

## Conclusion

Effective Domain Service testing begins with clearly defining business behavior and contracts. Input data should be real domain objects; external dependencies are replaced by controllable fakes or stubs; time is fixed with `Clock`; and boundary cases are derived directly from the decision table.

Unit tests verify domain rules quickly and reliably. Integration tests verify adapters, queries, and real transactions. Invariants vulnerable to concurrent requests must be tested at the persistence or integration level. Separating these responsibilities keeps Domain Services independent, understandable, and verifiable without tight coupling to infrastructure.
