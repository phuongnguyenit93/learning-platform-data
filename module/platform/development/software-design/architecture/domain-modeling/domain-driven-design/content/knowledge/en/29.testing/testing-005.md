# Testing Domain Policies and Domain Services with Boundary Cases

In Domain-Driven Design (DDD), Policies and Domain Services typically express business decisions that do not naturally belong to a single Entity or Value Object. They may calculate prices, determine eligibility, select an applicable option, or coordinate data across multiple domain concepts. Because these decisions directly determine business outcomes, tests must prove they work accurately in both normal cases and tricky edge cases.

A good test does not merely verify that a method returns a number. It clarifies which conditions are accepted, which are rejected, how values lying exactly at thresholds are handled, and what happens when multiple rules apply simultaneously. For a discount policy, noteworthy cases might include a subtotal one minor unit below the threshold, exactly at the threshold, above the threshold, an ineligible customer tier, two conflicting promotions, a discount exceeding the cap, or two monetary amounts in different currencies.

This lesson explains how to test Policies and Domain Services in the domain language; how to find edge cases via decision tables and boundary value analysis; how to test Value Objects, Aggregates, and Domain Events; and how to choose appropriate unit tests, integration tests, and contract tests.

## 1. Domain Tests Must Answer Business Questions

Domain testing verifies whether the model implements the rules and behaviors expected by domain experts. Tests should clearly describe:

- Who or what object is performing the action?
- What are the initial conditions?
- Which rule determines the outcome?
- How is the business outcome accepted or rejected?
- What state and events are produced?

For instance, the question "do Gold customers receive a 10% discount?" is not clear enough. Further clarification is needed:

- Is the total calculated before or after taxes and shipping fees?
- Is the minimum threshold inclusive for eligibility?
- Is there a maximum discount cap?
- Can it stack with other coupons?
- Is customer tier determined when creating the cart or when placing the order?
- If an order is cancelled, is the promotion restored?

The answers define the policy and the test cases. If a rule remains ambiguous, ask domain experts before asserting an expected outcome. Tests should not turn developer assumptions into official business rules.

### 1.1. Test Behavior, Not Internal Structure

Suppose a Policy returns a discount amount. Tests should verify the discount amount and eligibility reason. They do not need to verify how many times the Policy calls a private helper, which loop construct it uses, or how many temporary objects it allocates.

| Should Verify | Avoid Checking Unless Part of Contract |
|---|---|
| Order meeting threshold receives policy discount | Private percentage calculation method name |
| Mutually exclusive promotions cannot stack | Call count of an internal helper |
| Total amount is non-negative | Order of local variable assignments |
| Delivered order cannot be cancelled under current rules | Number of Entity getter invocations |
| Correct business event recorded after valid action | How events are stored in internal collections |

Testing by behavior allows the model to be refactored without rewriting the entire test suite every time internal structure changes.

### 1.2. Separate Domain Tests from Infrastructure Tests

Pure Policies or pure Domain Services can usually be verified with fast unit tests, without starting Spring, an ORM, a database, or a message broker. Repositories, mappings, and transactions require separate integration tests. External provider integrations require contract tests or adapter tests.

Do not put every test into the same category. Choose the smallest scope sufficient to verify the contract under consideration.

## 2. Distinguishing Policy, Domain Service, and Application Service

Before writing tests, identify the component's exact responsibility.

| Component | Responsibility | Testing Question |
|---|---|---|
| Policy | Represents a decision rule or strategy | Given these inputs, which outcome does the policy choose? |
| Domain Service | Performs domain calculations or behaviors not naturally belonging to a specific Entity/Value Object | Is the domain outcome accurate for the supplied data and rules? |
| Aggregate Root | Protects invariants and controls Aggregate state changes | Are valid actions accepted and invalid actions rejected properly? |
| Value Object | Protects meaning, equality, and rules of a value | How are boundary or invalid values handled? |
| Application Service | Orchestrates use cases, transactions, repositories, and integration ports | Are the use case steps coordinated properly? |

A Policy can be an interface with multiple implementations, or simply a concrete class if there is no need for substitution yet. A Domain Service is not a dumping ground for leftover logic. If behavior naturally belongs to `Order`, `Money`, or an Aggregate Root, place it there.

An Application Service should generally not contain full discount conditions, tax calculations, or order invariants. It may load required data, call a Policy or Domain Service, ask the Aggregate to execute behavior, and persist the result.

## 3. Start with a Decision Table

A decision table lists conditions affecting a decision alongside corresponding outcomes. It helps uncover missed cases when multiple conditions combine.

Suppose an illustrative policy states:

- Only Gold customers receive the loyalty discount.
- Subtotal must be greater than or equal to 1,000,000 VND.
- The discount rate is 10%.
- The maximum discount is 300,000 VND.
- Mutually exclusive coupons cannot stack with the Loyalty discount.

| Gold Customer? | Subtotal Meets Threshold? | Conflicting Coupon? | Outcome |
|---|---|---|---|
| No | No | No | No Loyalty discount |
| No | Yes | No | No Loyalty discount |
| Yes | No | No | No Loyalty discount |
| Yes | Yes | Yes | Apply confirmed precedence rule; do not stack |
| Yes | Yes | No | 10% discount, capped at 300,000 VND |

This table reveals one point needing confirmation: when a coupon conflicts, which promotion takes precedence? It could prioritize the coupon, the Loyalty discount, or whichever gives the customer the greater benefit. Do not pick one arbitrarily and treat it as business truth.

### 3.1. From Decision Table to Test Suite

Each row representing a condition group needs at least one test. Even if multiple rows yield the same outcome, verify that the conditions leading to that outcome are not bypassed.

A baseline test suite might include:

1. Non-Gold customer, subtotal above threshold.
2. Gold customer, subtotal below threshold.
3. Gold customer, subtotal equal to threshold.
4. Gold customer, subtotal above threshold.
5. Calculated discount below cap.
6. Calculated discount exactly at cap.
7. Calculated discount exceeding cap.
8. Mutually exclusive coupon present.
9. Two inputs with different currencies.
10. Invalid input data.

### 3.2. Do Not Mechanically Test Every Combination

With 10 boolean conditions, total combinations reach 1,024 cases. Not every combination is valid or meaningful. Use decision tables, risk analysis, and domain knowledge to choose representative cases, boundary cases, and important interactions.

When risk is high or many conditions interact complexly, pairwise testing, combinatorial testing, or property-based testing can expand coverage.

## 4. Boundary Value Analysis

Bugs frequently occur at boundaries: whether equal to the threshold qualifies, whether the end date is inclusive, whether maximum quantity includes the final value, or whether amounts are rounded before or after applying a rate.

For a threshold T, examine at least:

- T - ε: immediately below threshold.
- T: exactly at threshold.
- T + ε: immediately above threshold.

ε is the smallest meaningful unit in the domain. For monetary amounts with two decimal places, ε might be 0.01 currency units. For integer quantities, ε is usually 1. For time, ε depends on the precision used by the business and system.

| Rule | Below Boundary | At Boundary | Above Boundary |
|---|---|---|---|
| Minimum subtotal 1,000,000 VND | 999,999.99: not met | 1,000,000.00: met if using >= | 1,000,000.01: met |
| Maximum quantity 10 | 9: valid | 10: valid | 11: rejected |
| Minimum points 500 | 499: not met | 500: met if threshold inclusive | 501: met |
| Expiration instant | Before expiry: still valid | At exact expiry: per defined boundary rule | After expiry: expired |

### 4.1. Distinguishing >= from >

A common mistake is using greater-than in code when policy states "at least ...". Testing right at the threshold catches this discrepancy.

Example:

~~~java
@Test
void goldCustomerQualifiesAtExactMinimumSpend() {
    Money subtotal = money("1000000.00", "VND");

    DiscountDecision decision = policy.evaluate(CustomerTier.GOLD, subtotal);

    assertEquals(money("100000.00", "VND"), decision.discount());
}
~~~

This test explicitly expresses an inclusive threshold rule. If the business defines "strictly greater than 1,000,000", the expected result must differ.

### 4.2. Testing Double Boundaries

Some rules have both lower and upper bounds. For instance, a discount must be between 0 and 300,000 VND. Verify:

- Smallest receivable negative value.
- 0.
- Small positive value.
- Cap minus one minor unit.
- Exact cap.
- Cap plus one minor unit.

If external data or integration bugs could cause inputs to exceed bounds, tests must specify whether the system rejects, clamps, or raises a domain error. Do not invent a handling strategy if the business has not specified one.

## 5. Testing Value Objects Before Testing Policies

Policies and Domain Services typically rely on Value Objects. If `Money`, `Quantity`, `DateRange`, or `Percentage` behaves wrongly, Policy tests can fail due to bugs at the value layer.

Examples of things to test for `Money`:

- Rejects null amount or currency.
- Addition/subtraction requires matching currencies.
- Equality reflects domain arithmetic rules.
- Scale and rounding rules apply properly.
- Negative values are allowed or rejected depending on the concept.
- No comparison between two currencies without a conversion rule.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

record Money(BigDecimal amount, Currency currency) {
    Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        amount = amount.stripTrailingZeros();
    }

    static Money zero(Currency currency) {
        return new Money(BigDecimal.ZERO, currency);
    }

    Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    Money multiply(BigDecimal factor) {
        int scale = Math.max(currency.getDefaultFractionDigits(), 0);
        BigDecimal result = amount.multiply(factor)
            .setScale(scale, RoundingMode.HALF_UP);
        return new Money(result, currency);
    }

    int compareTo(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
~~~

Tests:

~~~java
@Test
void moneyCannotBeComparedAcrossCurrencies() {
    Money vnd = money("100000", "VND");
    Money usd = money("10", "USD");

    assertThrows(IllegalArgumentException.class, () -> vnd.compareTo(usd));
}

@Test
void moneyEqualityUsesNormalizedNumericValue() {
    Money first = money("10.0", "VND");
    Money second = money("10.00", "VND");

    assertEquals(first, second);
    assertEquals(first.hashCode(), second.hashCode());
}
~~~

This example assumes Money normalizes scale upon creation. A system might choose a different rule, yet equality and hash code must remain consistent with the domain definition. For currencies, do not assume every currency has the same number of decimal digits; precision and rounding rules must be confirmed with the business.

## 6. Testing Policies with Boundary Cases

A Policy should have clear enough inputs and outputs to be tested directly. For example, `LoyaltyDiscountPolicy` takes a customer tier and subtotal, returning a discount decision.

~~~java
import java.math.BigDecimal;

record DiscountDecision(Money discount, String reason) {}

enum CustomerTier {
    REGULAR,
    SILVER,
    GOLD
}

final class LoyaltyDiscountPolicy {
    private final Money minimumSpend;
    private final Money maximumDiscount;
    private final BigDecimal rate;

    LoyaltyDiscountPolicy(
            Money minimumSpend,
            Money maximumDiscount,
            BigDecimal rate) {
        this.minimumSpend = minimumSpend;
        this.maximumDiscount = maximumDiscount;
        this.rate = rate;
    }

    DiscountDecision evaluate(CustomerTier tier, Money subtotal) {
        if (tier != CustomerTier.GOLD) {
            return new DiscountDecision(
                Money.zero(subtotal.currency()), "CUSTOMER_NOT_ELIGIBLE"
            );
        }
        if (subtotal.compareTo(minimumSpend) < 0) {
            return new DiscountDecision(
                Money.zero(subtotal.currency()), "MINIMUM_SPEND_NOT_MET"
            );
        }

        Money calculated = subtotal.multiply(rate);
        Money discount = calculated.compareTo(maximumDiscount) > 0
            ? maximumDiscount
            : calculated;

        if (discount.compareTo(subtotal) > 0) {
            discount = subtotal;
        }
        return new DiscountDecision(discount, "LOYALTY_DISCOUNT_APPLIED");
    }
}
~~~

This is a simplified example; the `Money` implementation must clearly define multiplication, scale, and rounding. A production constructor should also validate that `minimumSpend`, `maximumDiscount`, and `rate` share compatible currencies/value ranges.

### 6.1. Testing Ineligible Customers

~~~java
@Test
void regularCustomerReceivesNoGoldDiscount() {
    DiscountDecision decision = policy.evaluate(
        CustomerTier.REGULAR,
        money("2000000.00", "VND")
    );

    assertEquals(money("0", "VND"), decision.discount());
    assertEquals("CUSTOMER_NOT_ELIGIBLE", decision.reason());
}
~~~

### 6.2. Testing Immediately Below and At Threshold

~~~java
@Test
void goldCustomerBelowMinimumSpendReceivesNoDiscount() {
    DiscountDecision decision = policy.evaluate(
        CustomerTier.GOLD,
        money("999999.99", "VND")
    );

    assertEquals(money("0", "VND"), decision.discount());
}

@Test
void goldCustomerAtMinimumSpendReceivesDiscount() {
    DiscountDecision decision = policy.evaluate(
        CustomerTier.GOLD,
        money("1000000.00", "VND")
    );

    assertEquals(money("100000.00", "VND"), decision.discount());
}
~~~

### 6.3. Testing Maximum Discount Cap

~~~java
@Test
void discountDoesNotExceedConfiguredCap() {
    DiscountDecision decision = policy.evaluate(
        CustomerTier.GOLD,
        money("5000000.00", "VND")
    );

    assertEquals(money("300000.00", "VND"), decision.discount());
}
~~~

This test verifies the business cap, not how the Policy implements `min`. If the maximum discount changes, the expected value and test configuration must reflect the confirmed rule.

### 6.4. Testing Precedence and Stacking

When multiple policies exist, test both single-policy eligibility and cases where multiple policies qualify together. Example:

| Loyalty | Coupon | Agreed Rule | Outcome to Verify |
|---|---|---|---|
| Ineligible | Valid | Coupon applies independently | Coupon is used |
| Eligible | None | Loyalty applies | Loyalty discount applied |
| Eligible | Valid, mutually exclusive | Coupon takes precedence | Only Coupon is used |
| Eligible | Valid, stackable | Apply in defined order | Total discount accurate, within cap |
| Eligible | Valid, unclear precedence | No policy yet | Clarify before locking tests |

Do not test each policy solely in isolation if the business has interaction rules among them. Test individual policies independently, then test the selector/coordinator policy in a dedicated scope.

## 7. Testing Domain Services with Boundary Data

A Domain Service fits when a domain behavior requires multiple data sources or does not naturally belong to a specific Entity/Value Object. It may involve pricing calculations, shipping route selection, fee allocation, or insurance eligibility evaluation.

For example, a service calculating shipping cost based on zone and weight:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

record WeightKg(BigDecimal value) {
    WeightKg {
        Objects.requireNonNull(value);
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Weight cannot be negative");
        }
    }
}

record ShippingZone(String code) {}

record ShippingRequest(ShippingZone zone, WeightKg weight) {}

interface ShippingRateTable {
    Money baseRateFor(ShippingZone zone);
    Money surchargePerKgFor(ShippingZone zone);
}

final class ShippingCostCalculator {
    Money calculate(ShippingRequest request, ShippingRateTable rates) {
        Money base = rates.baseRateFor(request.zone());
        BigDecimal billableKg = request.weight().value()
            .setScale(0, RoundingMode.CEILING);
        Money surcharge = rates.surchargePerKgFor(request.zone())
            .multiply(billableKg);
        return base.add(surcharge);
    }
}
~~~

Tests can use a fake rate table with deterministic data. The goal is to confirm the business formula and weight/zone boundaries without calling a real shipping provider in unit tests.

Cases to consider:

- Is a weight of 0 valid?
- What is the maximum weight for a package?
- Are tier thresholds evaluated with greater-than or greater-than-or-equal?
- Are unsupported zones rejected or routed via fallback?
- Are surcharges computed by whole kg or rounded up per started kg?
- Do base rate and surcharge share the same currency?
- Does total fee have a minimum or maximum?

A rounding test can distinguish 1.01 kg from 2 kg if policy charges each partial kilogram as a full kilogram:

~~~java
@Test
void partialKilogramRoundsUpWhenPolicyChargesPerStartedKilogram() {
    ShippingRequest request = request("ZONE_A", "1.01");

    Money fee = calculator.calculate(request, rateTableWithPerStartedKg());

    assertEquals(money("30000", "VND"), fee);
}
~~~

The expected value here depends on the illustrative policy: 10,000 VND base rate and 10,000 VND surcharge per started kg, so 1.01 kg incurs two kg of surcharge. If the business charges by exact weight, the result must differ. Tests must reflect the agreed rule, not an arbitrary rounding choice.

## 8. Testing Time, Effective Dates, and Timezones

Policies often depend on start dates, end dates, or expiration instants. Boundary bugs can appear when:

- Whether the start date is inclusive.
- Whether the end date covers the full day.
- Which timezone start/end timestamps use.
- Daylight saving time (DST) makes a local time ambiguous or non-existent.
- The system uses the real clock, making tests intermittently pass or fail.

### 8.1. Using Half-Open Intervals

A composable convention is the half-open interval `[start, end)`: inclusive of the start instant and exclusive of the end instant. Two consecutive intervals can join seamlessly without overlap:

- Promotion A: from June 1 00:00 to July 1 00:00.
- Promotion B: from July 1 00:00 to August 1 00:00.

At exactly July 1 00:00, A has expired and B takes effect.

~~~java
import java.time.Instant;

record TimeWindow(Instant startsAt, Instant endsAt) {
    TimeWindow {
        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("Invalid time window");
        }
    }

    boolean contains(Instant instant) {
        return !instant.isBefore(startsAt) && instant.isBefore(endsAt);
    }
}
~~~

Tests:

~~~java
@Test
void timeWindowIncludesStartAndExcludesEnd() {
    Instant start = Instant.parse("2026-06-01T00:00:00Z");
    Instant end = Instant.parse("2026-07-01T00:00:00Z");
    TimeWindow window = new TimeWindow(start, end);

    assertTrue(window.contains(start));
    assertTrue(window.contains(end.minusNanos(1)));
    assertFalse(window.contains(end));
    assertFalse(window.contains(start.minusNanos(1)));
}
~~~

If the business says "through the end of June 30 in Vietnam time", convert the local date into an `Instant` interval using the explicit `ZoneId` rather than hardcoding UTC without explanation.

### 8.2. Inject Clock Instead of Reading System Time Directly

If a Policy calls `Instant.now()` directly, tests struggle to control time. Pass in a `Clock` or the current instant:

~~~java
import java.time.Clock;
import java.time.Instant;

final class PromotionPolicy {
    private final TimeWindow validity;
    private final Clock clock;

    PromotionPolicy(TimeWindow validity, Clock clock) {
        this.validity = validity;
        this.clock = clock;
    }

    boolean isActive() {
        return validity.contains(clock.instant());
    }
}
~~~

Test using a fixed Clock:

~~~java
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void promotionIsInactiveAtExclusiveEndInstant() {
    Instant end = Instant.parse("2026-07-01T00:00:00Z");
    Clock fixedClock = Clock.fixed(end, ZoneOffset.UTC);
    PromotionPolicy policy = new PromotionPolicy(
        new TimeWindow(
            Instant.parse("2026-06-01T00:00:00Z"),
            end
        ),
        fixedClock
    );

    assertFalse(policy.isActive());
}
~~~

A fixed Clock makes tests deterministic and repeatable. Also test before the start instant, at the start instant, immediately before the end instant, and at the end instant.

## 9. Testing Aggregates and State Transitions

A Policy can be individually right yet the Aggregate might misuse its result or permit an invalid state transition. Therefore, behavior must be tested at the Aggregate Root.

Example rules:

- Only draft orders can add lines.
- Empty orders cannot be placed.
- Placed orders cannot edit lines.
- Only placed orders can be confirmed.
- Delivered orders cannot be cancelled under current policy.

Tests should cover both valid and rejected behaviors:

Names like `newDraftOrder()`, `customerTier()`, `discountPolicy()`, `EmptyOrderCannotBePlaced`, and `OrderIsNotEditable` are illustrative fixtures/error types. In a real application, they must match the API and language of the Aggregate under test.

~~~java
@Test
void cannotPlaceAnOrderWithoutLines() {
    Order order = newDraftOrder();

    assertThrows(
        EmptyOrderCannotBePlaced.class,
        () -> order.place(customerTier(), discountPolicy())
    );
    assertEquals(OrderStatus.DRAFT, order.status());
}

@Test
void cannotAddLineAfterOrderHasBeenPlaced() {
    Order order = orderWithOneLine();
    order.place(customerTier(), discountPolicy());

    assertThrows(
        OrderIsNotEditable.class,
        () -> order.addLine(anotherLine())
    );
}
~~~

The key check is that when a behavior fails, Aggregate state remains valid. Do not merely assert an exception; verify no partial mutation occurred if the rule requires an atomic operation.

### 9.1. Testing Invariants Across Multiple Call Paths

If an invariant is checked only in an Application Service, another call path might bypass it. Testing the Aggregate directly proves the Aggregate Root protects rules itself.

For example, do not validate line items only in the controller. Call `Order.place()` directly with an empty Aggregate and verify it rejects.

### 9.2. Do Not Test Setters Instead of Behavior

A test calling `setStatus("PLACED")` and asserting the new value only tests data structure. Tests should invoke `place()` and verify the preconditions for placing, the resulting status, and the corresponding event.

## 10. Testing Domain Events

Domain Events express business facts that have occurred. When a behavior succeeds, tests verify the right event is created; when a behavior is rejected, no success event is emitted.

Examples:

| Behavior | Expected Event |
|---|---|
| Place valid order | OrderPlaced |
| Place empty order | No OrderPlaced |
| Cancel eligible order | OrderCancelled |
| Cancel delivered order when prohibited | No OrderCancelled |
| Apply promotion successfully | DiscountApplied if domain needs to record that fact |

Event tests should verify meaningful content, such as `orderId`, locked-in price, `discount`, and business timestamp. Do not depend on serializer classes or message brokers in Aggregate unit tests.

### 10.1. Distinguish Domain Events from Integration Events

Internal Domain Events describe facts within a bounded context. Integration Events are contracts published across integration boundaries. Domain unit tests check internal events. Contract tests check payload, version, and compatibility of integration events.

Do not use a single unit test to try verifying the entire broker, serialization, and consumer. Those concerns belong in tests at the appropriate integration scope.

## 11. Testing Domain Services with External Dependencies

A Domain Service sometimes needs data from a port such as a rate table, business calendar, or established exchange rate. Unit tests should replace that dependency with a fake providing deterministic data.

Example:

~~~java
final class FixedShippingRateTable implements ShippingRateTable {
    @Override
    public Money baseRateFor(ShippingZone zone) {
        return money("10000", "VND");
    }

    @Override
    public Money surchargePerKgFor(ShippingZone zone) {
        return money("10000", "VND");
    }
}
~~~

A fake is a small, deterministic implementation dedicated to testing. It is often easier to understand than a complex mock requiring multiple call stubbings.

If a domain service needs currency exchange rates, decide whether the rate belongs in the input data or is fetched via a port. Tests must use a fixed rate and verify the outcome. Never call a live exchange rate service in unit tests because results vary over time and network conditions.

### 11.1. When to Use Mocks

Mocks are useful when needing to verify an interaction that is an important contract—for instance, an application handler asking a port to save an Aggregate or send a command post-commit. However, do not mock every internal collaborator of a Policy and assert call sequences; doing so tightly couples tests to implementation.

### 11.2. Never Mock the Rule Under Test

If the goal is testing `DiscountPolicy`, use the real implementation of `DiscountPolicy`. Mocking the Policy itself and asserting it returns a canned amount tests no rule at all.

## 12. Boundary Case Categories to Review

When testing policies and domain services, review these categories. Not every category applies to every domain; select based on actual rules.

| Category | Boundary Question | Example |
|---|---|---|
| Numeric thresholds | Just below, exactly at, just above? | Minimum subtotal |
| Limits | Is the maximum value inclusive? | Maximum quantity per order |
| Empty values | What if there are zero elements? | Order with no lines |
| Null values | Is absence permitted? | Shipping address not yet entered |
| Negative numbers | Meaningful or must be rejected? | Quantity, discount, weight |
| Precision | At which step is rounding applied? | Tax, fees, discounts |
| Units | Directly comparable? | kg and lb |
| Currency | Matching currencies? | VND and USD |
| Time | Start/end boundaries? | Promotion validity |
| Timezone | Which region governs local time? | Payment deadline |
| Status | Which transitions are forbidden? | Cancelled to Confirmed |
| Duplicates | Same ID or SKU appearing twice? | Order lines, coupons |
| Precedence | Multiple policies qualifying together? | Loyalty and coupon |
| External data | Unknown codes or missing data? | Supplier status |
| Concurrency | Two commands competing for one limit? | Stock reservation |

### 12.1. Empty Values vs. Null

Distinguish empty collections from null. An empty collection can be a valid value containing zero items; null may signify unknown or not provided. The domain model should define this clearly.

For example, a draft order may have zero lines yet, while `place()` must reject an empty order. A Policy calculating shipping fees may reject a null address or return a result asking for an address, depending on the use case.

### 12.2. Negative Values and Zero

Zero is not always the same as negative. A quantity of 0 may be invalid; a shipping fee of 0 may be valid in a free-shipping campaign; a discount of 0 may be a valid result when ineligible. Tests must distinguish these cases.

### 12.3. Precision and Rounding

For monetary amounts, determine:

- Data precision/scale.
- Rounding mode.
- Rounding per line or on the order total.
- Rounding before or after adding tax/discounts.
- Difference between display percentage and calculation rate.

A total amount test can check multi-line cases with fractional amounts to catch discrepancies between line-level rounding and order-level rounding.

## 13. Property-Based Testing for Domain Services

Example-based testing verifies specific concrete examples. Property-based testing checks properties that must always hold across many automatically generated datasets.

Example for a discount policy:

- Discount is non-negative.
- Discount never exceeds subtotal.
- Total equals subtotal minus discount.
- Ineligible customers receive no discount.
- Same inputs and same policy yield identical outcomes.

Pseudo-test:

~~~java
@Property
void discountNeverExceedsSubtotal(
        @ForAll("positiveSubtotals") BigDecimal subtotalValue) {
    Money subtotal = money(subtotalValue, "VND");

    DiscountDecision decision =
        policy.evaluate(CustomerTier.GOLD, subtotal);

    assertTrue(decision.discount().compareTo(Money.zero(VND)) >= 0);
    assertTrue(decision.discount().compareTo(subtotal) <= 0);
}
~~~

This snippet illustrates property-based testing style; annotations and providers depend on the chosen library, such as jqwik. Generators must produce domain-valid data, alongside separate generators for boundary and invalid data.

Property-based testing does not replace business examples. It complements them by uncovering combinations and values test authors might overlook.

### 13.1. Invariants Expressed as Properties

Examples:

- Total amount is non-negative if all lines and policies are non-negative.
- Total quantity equals the sum of line quantities after SKU normalization.
- A valid time interval always has start before end.
- After cancellation, an Aggregate cannot revert to placed status unless a business-permitted restoration behavior exists.

Properties must be written based on confirmed rules. Do not impose mathematical properties invalid for the business, such as assuming money addition is always commutative across different currencies.

## 14. Testing Decision Tables and Condition Combinations

For Policies with many conditions, test cases can be stored as data tables to prevent omissions and reduce duplicated code.

JUnit parameterized test example:

~~~java
@ParameterizedTest
@MethodSource("discountCases")
void evaluatesLoyaltyDiscount(
        CustomerTier tier,
        String subtotal,
        String expectedDiscount) {
    DiscountDecision decision = policy.evaluate(
        tier,
        money(subtotal, "VND")
    );

    assertEquals(
        money(expectedDiscount, "VND"),
        decision.discount()
    );
}

static Stream<Arguments> discountCases() {
    return Stream.of(
        arguments(CustomerTier.REGULAR, "2000000.00", "0"),
        arguments(CustomerTier.GOLD, "999999.99", "0"),
        arguments(CustomerTier.GOLD, "1000000.00", "100000.00"),
        arguments(CustomerTier.GOLD, "5000000.00", "300000.00")
    );
}
~~~

Name or annotate cases by rule so readers understand why each row exists. Avoid turning test tables into cryptic lists of numbers disconnected from business rules.

## 15. Testing Determinism and Time Dependencies

Policies and Domain Services should return deterministic results given identical inputs and policy versions. If they depend on time, timezones, exchange rates, or configuration, those dependencies must be passed in or controlled in tests.

Do:

- Pass `Clock` instead of calling system time throughout the code.
- Use fixed exchange rates or rate tables in unit tests.
- Make rounding modes and scales explicit rules.
- Fix locale if string normalization or formatting is involved.
- Avoid depending on iteration order of unordered collections.
- Avoid reading environment variables or remote services in domain tests.

If a policy changes by date, tests must verify exact effective timestamps and policy versions. Never use the test runner's current machine date as an implicit input.

## 16. Testing Related Integration Levels

Unit tests are insufficient to prove Repositories, transactions, or integration adapters work properly. Partition by boundary:

| Test Type | Scope | Example |
|---|---|---|
| Domain unit test | Value Object, Aggregate, Policy, Domain Service | Discount thresholds, order cancellation rules |
| Application test | Use case orchestration and transaction boundaries | Handler loads Aggregate, invokes policy, saves outcome |
| Repository integration test | ORM, mapping, queries, and database transactions | Save and load Money/Order, optimistic locking |
| Contract test | External API/event contracts | Status codes, payload, schema version |
| Component/integration test | Multiple components running together | Outbox, event handlers, projections |
| End-to-end test | User journey across the system | Place order, pay, and view status |

### 16.1. Repository Integration Tests

Repository tests should use a real database or production-like environment when mapping, locking, constraints, or SQL matter. A fake repository in a unit test cannot prove ORM mapping or transaction isolation is right.

Cases worth checking:

- Saved Aggregates reload preserving domain values.
- Unique constraints prevent duplicate data per rules.
- Optimistic locking detects two competing updates.
- Transactions roll back when invariants or persistence constraints fail.
- Queries return right data without losing precision.

### 16.2. Application Service Tests

Application tests verify orchestration, for example:

- When Aggregate is not found, use case returns the right error.
- Policy is called with defined snapshots/inputs.
- Aggregate is saved when behavior is valid.
- Events are recorded per transaction boundary.
- When domain behavior rejects, successful state is not persisted.

Do not re-test every discount rule in Application Service tests if dedicated unit tests already cover the Policy.

### 16.3. Contract Tests for ACL and External Services

If a Domain Service relies on an adapter-implemented port, contract tests can verify provider data translates into proper domain types. For example:

- Valid status codes map accurately.
- Unknown codes are handled per policy.
- Timeout errors are not turned into "not found".
- Currencies and units are preserved or converted per rules.

Domain unit tests should use fake ports. Contract tests verify adapters and external agreements.

## 17. Testing Domain Event Handlers and Safe Idempotency

Event handlers may be invoked multiple times due to message delivery semantics. If a handler performs a business action like awarding points or creating reservations, test idempotency.

Examples:

- The same event ID awards points only once.
- Outdated events do not overwrite newer state.
- Handler retries after transient failures do not create duplicate transactions.
- Schema-invalid or incomplete events are quarantined and observable.

These are tests at the handler/integration boundary, not pure Policy unit tests. Keep decision logic tests separate from delivery, persistence, and deduplication tests.

## 18. Testing Concurrency When Policies Depend on Shared Limits

A Policy might check "maximum 100 vouchers remaining" or "one use per customer". Policy unit tests can verify condition logic, but cannot prove two concurrent requests will not exceed the limit when data is updated in the database.

Distinguish:

- **Decision rule:** is the voucher valid and customer eligible? Test in Policy.
- **Write consistency:** can two concurrent requests claim the same voucher? Test in integration/concurrency with transactions and constraints.

If the limit belongs to an Aggregate or context, checking and consuming usage rights must be protected within the owning data store's transaction. Do not rely on a potentially stale read model query.

## 19. Test Fixtures, Builders, and Readable Data

Domain tests often need multiple valid objects. Good fixtures help readers focus on rules instead of boilerplate.

Example:

~~~java
Order order = anOrder()
    .forCustomer(CustomerTier.GOLD)
    .withLine("SKU-1", 2, money("500000", "VND"))
    .build();
~~~

Builders should provide valid defaults and allow overriding attributes relevant to the scenario. Avoid builders with dozens of unclear optional fields.

Guidelines:

- Fixture names reflect business roles.
- Default values do not obscure test preconditions.
- Test data should be concise and easy to calculate mentally.
- Avoid unseeded random factories when values affect assertions.
- Use object mothers for common domain templates; use builders when tests need customization.
- Avoid sharing mutable objects across multiple tests.

## 20. Naming Tests Using Given–When–Then

Good test names describe preconditions and outcomes:

- `goldCustomerAtMinimumSpendReceivesDiscount`
- `regularCustomerDoesNotReceiveLoyaltyDiscount`
- `discountIsCappedAtMaximumAllowedAmount`
- `promotionIsInactiveAtExclusiveEndInstant`
- `orderCannotBePlacedWithoutLines`
- `shippedOrderCannotBeCancelled`

Tests can be structured with Given–When–Then:

1. **Given:** a Gold customer with subtotal right at threshold.
2. **When:** the discount policy is evaluated.
3. **Then:** a 10% discount is returned.

A dedicated BDD framework is not required. Readable structure and ubiquitous language are what matter.

## 21. Mutation Testing to Evaluate Test Quality

Mutation testing introduces deliberate small changes into code, such as:

- Changing `subtotal >= threshold` to `subtotal > threshold`.
- Removing the maximum discount cap.
- Changing the rounding mode.
- Removing the currency mismatch check.
- Allowing order cancellation after delivery.

If tests still pass after a mutation, tests may fail to verify the right rule or miss boundary scenarios.

Mutation testing does not replace business reviews and does not always need to run on every module. It is valuable for critical, heavily branched Policies with major financial or operational impact.

## 22. Anti-Patterns When Testing Domain Policies and Services

- **Testing only the happy path:** ignores thresholds, caps, missing data, and policy conflicts.
- **Testing values far from boundaries:** fails to catch `>` vs. `>=` bugs.
- **Asserting implementation details:** minor refactors break tests even though behavior did not change.
- **Mocking the object under test:** tests merely verify the mock returns configured values.
- **Starting all of Spring for every unit test:** slow tests where infrastructure failures obscure domain bugs.
- **Using real time:** tests depend on run clock and machine timezone.
- **Comparing money with inconsistent BigDecimal:** tests fail due to scale or missing currency checks.
- **Omitting rounding definitions:** monetary tests yield conflicting results across implementations.
- **Testing the exact same rules identically across layers:** bloated suites without extra confidence.
- **Using overly clever fixtures:** readers cannot tell the scenario's actual data.
- **Ignoring Policy interactions:** individual policies pass while their combination fails.
- **Not testing failures:** technical errors map to wrong business outcomes.
- **Checking only exceptions:** fails to confirm Aggregate state was not partially mutated.
- **Using fakes to prove database behavior:** fakes do not simulate real transactions, constraints, or locking.
- **Writing tests to mirror code instead of rules:** tests duplicate implementation logic and miss business misunderstandings.

## 23. Process for Building a Policy or Domain Service Test Suite

Follow this sequence:

1. **Confirm rules with experts:** clarify conditions, exceptions, precedence, and effective timing.
2. **Define inputs/outputs:** use meaningful domain types, define nullability and units.
3. **Build a decision table:** list condition combinations and outcomes.
4. **Find boundary values:** below, at, and above each threshold; start/end dates; min/max.
5. **Test Value Objects:** ensure underlying data is valid and operations are accurate.
6. **Write Policy/Domain Service unit tests:** test decisions, outcomes, and reasons.
7. **Test Aggregates:** verify invariants, state transitions, and events.
8. **Test integration at boundaries:** repositories, transactions, adapters, and event handlers.
9. **Add property or mutation testing where suitable:** uncover cases concrete examples missed.
10. **Review tests in domain language:** can experts understand scenarios and expected results?

~~~mermaid
flowchart TD
    A[Business rule] --> B[Discuss and clarify]
    B --> C[Decision table]
    C --> D[Boundary cases]
    D --> E[Unit tests for VO / Policy / Domain Service]
    E --> F[Aggregate behavior tests]
    F --> G[Integration / Contract tests]
    G --> H{Rules and boundaries verified?}
    H -->|No| B
    H -->|Yes| I[Review and maintain test suite]
~~~

## 24. Checklist for Testing Domain Policies and Services

Before completing the test suite, verify:

- [ ] Rules have been confirmed in business language.
- [ ] Inputs, outputs, units, and nullability are clearly defined.
- [ ] Tests cover both normal and ineligible cases.
- [ ] Every key threshold has below, at, and above boundary tests.
- [ ] Maximum/minimum limits are verified.
- [ ] Zero, negative, null, empty, and duplicates are considered where meaningful.
- [ ] Currency, precision, scale, and rounding are tested.
- [ ] Effective dates, timezones, and end instants are tested with a fixed Clock.
- [ ] Interactions between multiple Policies have dedicated tests.
- [ ] Domain Services use fakes or deterministic data for dependencies.
- [ ] Aggregates protect invariants and do not mutate state when behaviors reject.
- [ ] Accurate Domain Events appear only after valid behaviors.
- [ ] Repositories and concurrency are verified with appropriate integration tests.
- [ ] Contracts and adapters handle external data/errors meaningfully.
- [ ] Tests do not depend on non-contract implementation details.
- [ ] Fixtures are clear, readable, and do not share mutable state.
- [ ] Property-based or mutation testing is included when risk and complexity warrant it.

## 25. Self-Check Questions

1. How do Policy and Domain Service differ in responsibility?
2. Why should policy tests rely on business decisions rather than implementation details?
3. How do decision tables help discover missing cases?
4. For a minimum threshold T, why test T - ε, T, and T + ε?
5. How do you distinguish zero, null, and an empty collection within a rule?
6. Why does Money require testing currency, precision, and rounding?
7. What boundary bugs does a half-open time interval `[start, end)` prevent?
8. Why pass a `Clock` into time-dependent Policies?
9. What must Aggregate tests check when a behavior is rejected?
10. When to use a fake, when to use a mock, and when are integration tests needed?
11. What does property-based testing add to example-based testing?
12. How does mutation testing expose weak test suites?
13. Why can a unit test not prove database optimistic locking or transactions?
14. How do you test interactions among multiple Policies that may qualify simultaneously?

## Conclusion

Testing domain policies and domain services must start from business language, conditions, and decisions. Decision tables expose condition combinations; boundary value analysis catches threshold bugs; testing Value Objects, Policies, Domain Services, and Aggregates confirms rules are protected in the right places. Integration and contract tests verify guarantees dependent on databases or external systems.

Select test cases based on risk and domain significance, verify below/at/above boundaries, control time and currency, and confirm state remains unchanged upon rejection. A strong test suite enables experts and developers alike to see policies in action, supporting model evolution while preserving business commitments.
