# Closure of Operations on Value Objects When Appropriate

In Domain-Driven Design (DDD), a Value Object represents a concept defined by its value and rules, such as `Money`, `Quantity`, `Percentage`, or `DateRange`. A good Value Object does not merely group related fields; it can also provide domain-meaningful operations and protect the invariants of that value.

A useful idea when designing Value Object APIs is **closure**: an operation takes values of a type and returns a value of the same type, provided the operation is valid in the domain. For example, adding two monetary amounts in the same currency returns a new `Money`; adding two quantities in the same unit returns a new `Quantity`.

Closure lets callers keep working within the domain model instead of extracting primitives, computing manually, and reconstructing objects. However, not every operation should return the same type. The intersection of two `DateRange` values may not exist; the union of two disjoint ranges may be two ranges; dividing `Money` by `Money` may produce a ratio. Forcing these results into the same Value Object distorts semantics.

This lesson focuses on choosing closed operations when they accurately reflect the concept, preserving invariants, designing evolvable APIs, and testing value rules.

After this lesson, you will be able to:

- Explain closure in designing operations on Value Objects.
- Design methods that return a new Value Object rather than mutating the current object.
- Protect invariants when adding, subtracting, multiplying, or comparing values.
- Recognize when an operation is valid only on a subset of inputs, such as the same currency or same unit.
- Distinguish closed operations from operations returning a different type or possibly returning no result.
- Decide when logic belongs in a Value Object versus a Domain Service or policy.
- Test immutability, closure, equality, and meaningful algebraic properties.
- Evolve Value Object APIs without leaking primitives or breaking consumers.

## 1. What is closure?

In algebra, a binary operation on a set S is said to be closed if for all a and b in S, the result a ⊙ b is also in S.

\[
a, b \in S \Rightarrow a \odot b \in S
\]

In software design, this can be stated more practically:

- A method accepts one or more domain values.
- When business conditions are valid, the method returns an instance of the same Value Object type.
- The resulting instance satisfies the type's invariants.
- Input objects are not mutated unexpectedly.

For example:

~~~java
Money total = unitPrice.plus(shippingFee);
~~~

If `plus` takes two `Money` values with the same currency and returns a new `Money`, addition is closed over `Money` values sharing that currency.

By contrast:

~~~java
BigDecimal total = unitPrice.amount().add(shippingFee.amount());
~~~

That calculation pulls the caller out of the domain language. The caller must remember to check currency, scale, rounding, and how to rebuild `Money`. If multiple call sites do this manually, rules can be duplicated or become inconsistent.

### Closure in code is not just a return signature

A method with signature `Money plus(Money other)` is not automatically well designed. If it silently adds differing currencies, skips invariants, or mutates the current object, it is only superficially closed at the type level.

Closure is meaningful when the same-type result is also semantically accurate and valid under the Value Object's rules.

## 2. Why are closed operations useful on Value Objects?

### Keep the domain language in the API

Instead of operating on primitives:

~~~java
BigDecimal newAmount = oldAmount.add(adjustment);
Money newBalance = new Money(newAmount, currency);
~~~

you can express it directly:

~~~java
Money newBalance = balance.plus(adjustment);
~~~

The method name reflects the intent. Callers do not need to know whether internal storage uses `BigDecimal`, integer minor units, or another representation.

### Keep invariants where the value is owned

`Money` can require a valid currency. `Quantity` can require a non-negative amount and an appropriate unit of measure. `DateRange` can require the start date to precede the end date.

If operations live inside the Value Object, the object can validate conditions and construct only valid results. Callers do not have to remember every rule before constructing an object.

### Support immutability

Value Objects are usually designed to be immutable. Operations return a new object:

~~~java
Money original = Money.of("100.00", usd);
Money increased = original.plus(Money.of("15.00", usd));
~~~

`original` stays 100.00; `increased` is 115.00. Both objects can be passed across multiple layers without worrying that another caller will silently mutate the value.

### Reduce coupling to representation

If `Money` switches from `BigDecimal` to integer minor units, callers can continue calling `plus`, `minus`, and `compareTo`. This is one benefit of encapsulating behavior alongside data: the implementation can change while the domain contract stays stable.

## 3. Conditions for a truly meaningful closed operation

A closed operation on a Value Object should satisfy these conditions:

1. **Domain coherence:** operands belong to the same concept and are compatible under the rules.
2. **Invariant preservation:** the result satisfies every construction condition of the Value Object.
3. **Input immutability:** none of the received objects are modified.
4. **Clear result:** returns the same type only if the outcome genuinely remains the same concept.
5. **Meaningful errors:** invalid cases are rejected or represented explicitly rather than silently fixed.
6. **Infrastructure independence:** pure value operations do not call databases, HTTP endpoints, or read a global clock.

Not every operation is defined for every pair of values of the same type. `Money` with different currencies cannot be added directly; `Quantity` in kg and m cannot be added. The operation is closed over valid input domains, not over arbitrary pairs regardless of state.

## 4. Money example: addition and subtraction in the same currency

`Money` is not just a decimal number. It combines an amount and a currency. Two values of 100 USD and 100 EUR cannot be treated as equal merely because their numeric parts match.

The following example uses a Java record. `BigDecimal` and `Currency` are both immutable, making them suitable for an immutable Value Object.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency)
        implements Comparable<Money> {

    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        amount = amount.stripTrailingZeros();
    }

    public static Money of(String amount, Currency currency) {
        return new Money(new BigDecimal(amount), currency);
    }

    public static Money zero(Currency currency) {
        return new Money(BigDecimal.ZERO, currency);
    }

    public Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money minus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    public Money negate() {
        return new Money(amount.negate(), currency);
    }

    public Money times(
            BigDecimal factor,
            int scale,
            RoundingMode roundingMode
    ) {
        Objects.requireNonNull(factor, "factor");
        Objects.requireNonNull(roundingMode, "roundingMode");

        BigDecimal result = amount.multiply(factor)
                .setScale(scale, roundingMode);

        return new Money(result, currency);
    }

    public boolean isZero() {
        return amount.signum() == 0;
    }

    public boolean isPositive() {
        return amount.signum() > 0;
    }

    @Override
    public int compareTo(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                    "Cannot operate on different currencies: "
                            + currency + " and " + other.currency
            );
        }
    }
}
~~~

`plus`, `minus`, `negate`, and `times` all return a new `Money`. The currency is preserved. The constructor checks for nulls and normalizes scale via `stripTrailingZeros`, so `10.0` and `10.00` have equivalent value representation in this record.

This example permits negative `Money` to represent adjustments, reversing entries, or deltas. If a domain concept such as `UnitPrice` or `ChargeAmount` must never be negative, create a separate Value Object with a non-negative invariant rather than imposing one rule on every `Money`.

### Adding two monetary amounts

~~~java
Currency usd = Currency.getInstance("USD");

Money itemTotal = Money.of("120.00", usd);
Money shipping = Money.of("8.50", usd);

Money payable = itemTotal.plus(shipping);
// Money(128.5, USD)

Money beforeDiscount = payable;
Money discount = Money.of("10.00", usd);
Money afterDiscount = payable.minus(discount);
// Money(118.5, USD)
~~~

Callers do not need to extract `amount` to add them. `Money.plus` checks currency and ensures the result remains a `Money`.

### Currency mismatches must be handled explicitly

~~~java
Money dollars = Money.of("100", Currency.getInstance("USD"));
Money euros = Money.of("100", Currency.getInstance("EUR"));

dollars.plus(euros); // Rejected: cannot add directly.
~~~

Never silently pick the left operand's currency or treat two numbers as addable just because both use `BigDecimal`. If conversion is required, an exchange rate and explicit rounding policy are needed.

A currency conversion might have the signature:

~~~java
Money convertTo(
        Currency target,
        ExchangeRate rate,
        MoneyRoundingPolicy roundingPolicy
);
~~~

Conversion can still return `Money`, but it depends on a contextual exchange rate: currency pair, rate direction, effective timestamp, source, and rounding policy. When those facts must be looked up or selected according to business rules, orchestration belongs in a domain service or application layer; the Value Object can still perform the pure calculation once supplied with all necessary facts.

### Rounding is part of the semantics

`BigDecimal` addition and subtraction can be performed exactly on stored decimal values. Multiplication or division typically requires scale and rounding rules.

Do not let `times` silently pick `HALF_UP` or a fixed decimal count without a contract. Rounding policies can depend on currency, transaction type, accounting rules, or contracts. The example above asks callers to pass `scale` and `RoundingMode` so the decision is explicit.

In larger systems, that parameter pair can be replaced by a Value Object such as `MoneyRoundingPolicy` to keep business naming and policies stable.

## 5. Quantity: operations valid only in the same unit

`Quantity` represents an amount paired with a unit of measure. 5 kg and 5 liters are not the same kind of measure. Even 1 kg and 1000 g can be added only after converting to a common unit.

Example of a simple model:

~~~java
import java.util.Objects;

public record UnitOfMeasure(String code, String dimension) {
    public UnitOfMeasure {
        Objects.requireNonNull(code, "code");
        Objects.requireNonNull(dimension, "dimension");
        code = code.trim();
        dimension = dimension.trim();

        if (code.isEmpty() || dimension.isEmpty()) {
            throw new IllegalArgumentException("Unit metadata is required");
        }
    }
}
~~~

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public record Quantity(BigDecimal value, UnitOfMeasure unit) {

    public Quantity {
        Objects.requireNonNull(value, "value");
        Objects.requireNonNull(unit, "unit");
        value = value.stripTrailingZeros();

        if (value.signum() < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
    }

    public Quantity plus(Quantity other) {
        requireSameUnit(other);
        return new Quantity(value.add(other.value), unit);
    }

    public Quantity minus(Quantity other) {
        requireSameUnit(other);
        BigDecimal result = value.subtract(other.value);

        if (result.signum() < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }

        return new Quantity(result, unit);
    }

    public Quantity times(BigDecimal factor) {
        Objects.requireNonNull(factor, "factor");

        if (factor.signum() < 0) {
            throw new IllegalArgumentException("Factor cannot be negative");
        }

        return new Quantity(value.multiply(factor), unit);
    }

    private void requireSameUnit(Quantity other) {
        Objects.requireNonNull(other, "other");
        if (!unit.equals(other.unit)) {
            throw new IllegalArgumentException(
                    "Quantities must use the same unit"
            );
        }
    }
}
~~~

Here `Quantity` allows zero but forbids negative values. Thus `minus` is valid only when the result is non-negative. Subtraction is not a total operation across all pairs of `Quantity`; it is defined only for pairs where the remaining quantity is valid.

If the business needs signed increases/decreases, a separate `QuantityDelta` can be created. Do not weaken `Quantity`'s invariant just so an operation always returns the same type.

### Unit conversion is not direct addition

You can convert 1000 g to 1 kg, but conversion requires knowing the dimension and conversion factor. For units whose conversions vary by product or policy, use a `UnitConversionPolicy` or a domain service owning conversion tables.

Only after converting to the same `UnitOfMeasure` should `plus` be invoked. Do not auto-convert inside `plus` if doing so hides unit selection or rounding decisions.

## 6. Not every operation on a Value Object is closed

Closure is a design tool, not a rule forcing every method to return the same type.

### DateRange intersection may have no result

Two date ranges may overlap or be disjoint. If they do not overlap, no valid `DateRange` exists to return.

~~~java
import java.time.LocalDate;
import java.util.Optional;

public record DateRange(
        LocalDate startInclusive,
        LocalDate endExclusive
) {
    public DateRange {
        if (startInclusive == null || endExclusive == null
                || !startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException("Invalid date range");
        }
    }

    public Optional<DateRange> intersection(DateRange other) {
        LocalDate start = startInclusive.isAfter(other.startInclusive)
                ? startInclusive : other.startInclusive;

        LocalDate end = endExclusive.isBefore(other.endExclusive)
                ? endExclusive : other.endExclusive;

        if (!start.isBefore(end)) {
            return Optional.empty();
        }

        return Optional.of(new DateRange(start, end));
    }
}
~~~

When two ranges do not overlap, `Optional.empty()` is the accurate result. Do not return an empty `DateRange` if `DateRange`'s invariant requires `start` before `end`.

### Union may return multiple ranges

The union of two disjoint ranges is not a single `DateRange`. An appropriate signature might be:

~~~java
List<DateRange> union(DateRange other);
~~~

If the two ranges overlap or are adjacent, the result can merge into a single range. If they are disjoint, the result contains two ranges. The return type accurately reflects the domain possibilities.

### Operations may return a different Value Object

Dividing two monetary amounts in the same currency may yield a dimensionless ratio. If a result represents cost per unit, it may be a `UnitPrice`; if it represents the proportion between two totals, it may be a `Ratio`. Choose the result type by semantics rather than returning `Money` simply because both inputs were `Money`.

## 7. Distinguishing closure from other algebraic properties

Closure often appears alongside other algebraic concepts, though they are not synonymous.

| Property | Meaning | Example where applicable |
|---|---|---|
| Closure | Result stays within the same type/valid value set | `Money + Money -> Money` (same currency) |
| Commutativity | Swapping operands does not change the result | `a + b = b + a` |
| Associativity | Grouping of operands does not change the result | `(a + b) + c = a + (b + c)` |
| Identity | There exists a neutral element | `Money.zero(USD)` |
| Inverse | There exists an inverse element | `Money.negate()` if `Money` permits negatives |

Do not assume an operation has all properties merely because it returns the same type.

For example, adding `Money` with exact `BigDecimal` values in the same currency may satisfy commutativity, associativity, and identity. But if each addition rounds to two decimal places, results can depend on grouping order. If `Money` forbids negatives, `negate` may not be valid. Properties must be determined by domain rules and precision policies.

## 8. Keep Value Objects immutable during operations

A closed operation should return a new object. Never mutate fields of the current object:

~~~java
// Avoid: object can be mutated from multiple places.
money.setAmount(money.amount().add(other.amount()));

// Prefer: create a new value.
Money updated = money.plus(other);
~~~

Benefits:

- Already-validated values cannot be silently corrupted.
- Equality and hash codes remain stable when used in a `Set` or `Map`.
- Safe to share objects across threads.
- Tests can verify inputs remain unchanged after an operation.
- Callers can retain previous values for comparison or history tracking.

Java records provide field-level immutability, though remember immutability is shallow. If a record holds a mutable `List`, make a defensive copy with `List.copyOf`. For `Money`, `BigDecimal` and `Currency` are immutable types, so that issue does not arise.

## 9. Placing operations in the right spot in the domain model

### Pure value operations belong on the Value Object

If an operation needs only the data inside the Value Object and the rule always holds for that concept, put it on the Value Object.

For example:

- `Money.plus`, `Money.minus`.
- `Quantity.plus` when using the same unit.
- `DateRange.contains(date)`.
- `Percentage.applyTo(amount)` when the rounding policy is specified.

### Operations needing external policy or data may need a Domain Service

For example, currency conversion requires an exchange rate selected by date, rate source, customer tier, and rounding policy. If the Value Object had to query repositories or APIs to look up rates, it would become coupled to infrastructure.

You can separate them:

~~~text
Application Service
       |
       v
ExchangeMoneyService
       |
       +----> ExchangeRateRepository
       |
       +----> Money.convert(rate, policy)
~~~

The Domain Service retrieves the right `ExchangeRate` and policy. The pure calculation on `Money` still resides in `Money` or a pure calculator if needed.

### Operations tied to Aggregate lifecycle belong to Aggregate behavior

A calculation may affect an `Order`'s invariants—for example, reducing a line's quantity must not leave a placed order empty. Even though `Quantity` has a closed subtraction operation, the decision of how to update the order line belongs to the `Order` Root.

~~~java
public void reduceLineQuantity(
        OrderLineId lineId,
        Quantity reduction
) {
    requireDraft();

    OrderLine line = findLine(lineId);
    Quantity remaining = line.quantity().minus(reduction);

    if (remaining.isZero()) {
        lines.remove(line);
    } else {
        line.changeQuantity(remaining);
    }
}
~~~

This snippet illustrates responsibilities: `Quantity` validates the subtraction; `Order` checks order status and decides whether to remove or update the line. Value Objects do not replace the Aggregate Root.

## 10. Evolvable Value Object APIs

A Value Object often becomes an API used across many parts of the domain. Therefore, method names, return types, and invariants must be designed intentionally.

### Use names from the domain language

Names like `plus`, `minus`, `increaseBy`, `reduceBy`, `contains`, `overlaps`, or `convertTo` are usually clearer than a generic `calculate` function.

If two operations obey different policies, names should make that clear:

- `applyDiscount` may differ from `subtract`.
- `roundForInvoice` may differ from `roundForDisplay`.
- `extendByBusinessDays` differs from `plusDays`.
- `convertAt` differs from `changeCurrency`.

### Do not return primitives when the result remains a domain concept

If an operation produces a `Money`, return `Money`. If it produces a `Percentage` or `Ratio`, return that type. Returning `BigDecimal` forces callers to reinterpret the meaning manually.

However, primitives can be appropriate at persistence, serialization, or math-library boundaries. Convert at the adapter and keep the domain API semantically rich.

### Changing an invariant is a contract change

Suppose `Quantity` previously allowed `0`, and later its constructor changes to require values greater than `0`. Callers relying on `minus` to bring a quantity down to `0` could break. This is a behavioral breaking change even though the Java method signature did not change.

When changing an invariant:

1. Find all use cases relying on the old value space.
2. Define a new type or operation if semantics differ.
3. Keep the old API during a transition period if safe.
4. Add tests for the new rule and edge cases.
5. Update mappers, persistence, and contracts at affected boundaries.

If two concepts have different invariants, splitting into two Value Objects is usually better than adding optional flags to a single class.

## 11. Testing closure and invariants

Tests should verify result types, values, input preconditions, and immutability.

### Unit tests for Money

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class MoneyTest {
    private final Currency usd = Currency.getInstance("USD");

    @Test
    void plusReturnsMoneyWithSameCurrency() {
        Money first = Money.of("10.00", usd);
        Money second = Money.of("2.50", usd);

        Money result = first.plus(second);

        assertEquals(Money.of("12.5", usd), result);
        assertEquals(Money.of("10", usd), first);
        assertEquals(Money.of("2.5", usd), second);
    }

    @Test
    void minusRejectsDifferentCurrency() {
        Money dollars = Money.of("10", usd);
        Money euros = Money.of(
                "5", Currency.getInstance("EUR"));

        assertThrows(
                IllegalArgumentException.class,
                () -> dollars.minus(euros)
        );
    }

    @Test
    void zeroIsIdentityForAddition() {
        Money amount = Money.of("19.99", usd);

        assertEquals(amount, amount.plus(Money.zero(usd)));
    }

    @Test
    void negationProducesAdditiveInverse() {
        Money amount = Money.of("19.99", usd);

        assertTrue(amount.plus(amount.negate()).isZero());
    }
}
~~~

These tests confirm:

- The result remains a `Money`.
- The currency does not change.
- Inputs are not mutated.
- Currency mismatches are rejected.
- Zero acts as the additive identity.
- Negation produces the additive inverse in a model permitting negatives.

### Property-based testing

Beyond fixed examples, you can generate many inputs to test general properties:

- `a.plus(b)` always has the same currency as `a` when both share the same currency.
- `a.plus(b)` equals `b.plus(a)` when addition performs no rounding.
- `a.plus(Money.zero(currency))` equals `a`.
- `a.minus(a)` equals zero in the same currency.
- Operations never modify `a` or `b`.
- Every result goes through the constructor and preserves invariants.

Property-based testing with libraries like jqwik can generate diverse `BigDecimal` values and currencies to uncover edge cases. Without a library, you can write test loops over controlled generated datasets.

### Testing non-closed cases

For `DateRange`, test all cases:

- Two overlapping ranges return an `Optional` containing a valid `DateRange`.
- Two disjoint ranges return `Optional.empty()`.
- Two ranges touching only at a boundary under half-open convention have no intersection.
- The constructor rejects `start` equal to or after `end`.

Do not test only happy paths. Cases where no result exists are an essential part of the semantics.

## 12. Common mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Moving all calculations outside Value Objects | Rules get duplicated across callers | Put pure value operations on the VO owning the data |
| Judging closure solely by return type | May overlook invariants or semantics | Verify both valid input domain and resulting value |
| Mutating the current Value Object | Other callers observe unexpected changes | Return a new instance |
| Adding `Money` of different currencies | Result is meaningless | Require same currency or explicit conversion |
| Hardcoding rounding inside multiply/divide | Result depends on hidden implementation details | Pass explicit policy or rounding context |
| Forcing every operation to return the same type | Loses information when results can be empty or multi-part | Use `Optional`, collections, or domain result types |
| Allowing negative `Quantity` just so subtraction always succeeds | Weakens the invariant of quantity | Split `Quantity` and `QuantityDelta` if semantics differ |
| Returning primitives for domain results | Callers must reattach meaning and revalidate | Return an appropriate Value Object |
| Putting repositories or HTTP calls into Value Objects | VO becomes coupled to infrastructure and hard to test | Use Domain Services / Application Services |
| Confusing VO operations with Aggregate behaviors | Bypasses root state and invariants | Let the root coordinate aggregate-level mutations |
| Assuming closure implies associativity/commutativity | Can fail with rounding or business rules | Verify and test each property individually |
| Creating too many meaningless wrappers | Model becomes verbose and awkward | Create VOs only when value-equality, invariants, or behavior exist |

## 13. Process for designing an operation on a Value Object

When adding an operation, follow these steps:

1. **Name the concept:** what does the Value Object represent and how do domain experts refer to it?
2. **Write the invariants:** which values are valid; which units, currencies, or dimensions must match?
3. **Describe operands:** does the operation take one or more values; does it need a policy or context?
4. **Determine the result type:** same VO, different VO, `Optional`, collection, or evaluation result?
5. **Define failure modes:** reject, return empty, return domain error, or return a result with reasons?
6. **Keep immutable:** create a new instance and never expose mutable internals.
7. **Check algebraic properties:** verify closure, identity, inverse, associativity, or commutativity only where the business expects them.
8. **Test boundaries:** currency mismatches, unit mismatches, zero, negatives, rounding, empty ranges, and overflow.
9. **Assess evolvability:** which callers are impacted if invariants or return types change?
10. **Place boundaries properly:** pure math in VO; external policies in domain services; aggregate state in the root.

## 14. Review checklist

- [ ] The Value Object represents a meaningful concept with value-based equality.
- [ ] Invariants are enforced at construction and after every operation.
- [ ] Operations return the same VO only when the result remains the same concept.
- [ ] Inputs are never mutated; results are new instances.
- [ ] Currency, unit, dimension, or precision is explicitly checked.
- [ ] Rounding policies are made explicit when required.
- [ ] Absent results use `Optional` or an appropriate result type.
- [ ] Multi-part results use collections or suitable domain types instead of forcing a single VO.
- [ ] Primitives are not leaked when outcomes still carry domain semantics.
- [ ] Pure operations make no calls to repositories, HTTP, or a global clock.
- [ ] Aggregate Roots continue protecting aggregate lifecycle invariants.
- [ ] Algebraic properties are determined from semantics rather than assumed.
- [ ] Tests cover closure, invariants, immutability, and error cases.
- [ ] Changes to invariants or return types are treated as API contract changes.

## Conclusion

Closure helps Value Objects keep data and behavior together: accepting domain values, validating preconditions, and returning a new value of the same type when semantics permit. `Money` added in the same currency can return `Money`; `Quantity` added in the same unit can return `Quantity`; yet `DateRange` intersection may yield no range and union may yield multiple ranges. Good design does not force every operation to be closed. It uses closure where invariants and semantics support it, picks different result types when needed, keeps objects immutable, and places policies with external dependencies in appropriate services. As a result, Value Objects become stable, testable, and evolvable domain APIs.
