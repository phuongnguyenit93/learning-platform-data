# Testing Value Objects for Validity, Equality, and Immutability

In Domain-Driven Design (DDD), a Value Object represents a domain concept by the values of its attributes rather than by a distinct identity. Examples include Money, Quantity, EmailAddress, ProductCode, DateRange, and Address. Two Value Objects are considered equal when they represent the same value according to the domain rules.

Because Value Objects frequently sit at the inputs and outputs of many Entities, Aggregates, and use cases, bugs in them can propagate throughout the system. A Quantity that accepts negative numbers, a Money type that compares incorrectly due to BigDecimal scale, or an Address modified through an external collection can all invalidate business rules.

Testing Value Objects should focus on three groups of guarantees:

1. **Validity:** only values satisfying domain rules can be created.
2. **Value-based equality:** equals, hashCode, and comparison operations accurately reflect business semantics.
3. **Immutability:** after creation, the value does not change unexpectedly, even if input data or returned objects are mutated.

This lesson explains how to design tests for these guarantees using Java and JUnit, while also showing how to test normalization, boundary cases, collections, property-based testing, and the boundary between Value Objects and Aggregates.

## 1. Value Objects and Why They Need Dedicated Testing

A Value Object typically has the following characteristics:

- Has no independent identity like an Entity.
- Is compared based on all meaningful attributes.
- Is usually immutable after creation.
- Can enforce validity rules for its own value.
- Can combine with other Value Objects to represent a larger concept.

For example, Quantity is not just an integer. It is a quantity within a business context and may require being greater than 0. Money is not just a BigDecimal; it consists of an amount and a currency. DateRange is not just two dates; it also has rules regarding ordering and how interval endpoints are treated.

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than zero"
            );
        }
    }
}
~~~

If Quantity is created successfully, other parts of the domain can rely on the guarantee that its value is always positive. This reduces repetitive checks in OrderLine, Inventory, or Reservation.

Testing Value Objects verifies that guarantees are enforced where values are created, rather than merely documented or left to callers.

### How Do Value Objects Differ from Entities When Testing?

| Aspect | Value Object | Entity |
|---|---|---|
| Identity | No separate identity | Has a stable identity |
| Equality | Based on value | Usually based on identity |
| Mutability | Usually immutable | State can change via behavior |
| Primary tests | Validation, equality, hashCode, immutability | Lifecycle, state transitions, invariants |
| Examples | Money, Quantity, Address | Order, Customer, Payment |

Do not write Value Object tests like Aggregate lifecycle tests. A Value Object is usually tested independently, quickly, and without a database or framework.

## 2. Three Contract Groups to Test

Each Value Object should have a test suite matching its semantics.

| Group | Testing Question | Example |
|---|---|---|
| Validation | Which values are accepted or rejected? | Quantity rejects 0 or negative numbers |
| Equality and comparison | When are two values considered equal? | Money with same amount and currency are equal |
| Immutability | Can the value change after creation? | Mutating source list does not change Address |

Beyond the three main groups, a Value Object may need tests for:

- Normalization and canonical representation.
- Boundary values.
- Ordering or comparison.
- Serialization/deserialization if that is a boundary contract.
- Compatibility with Set, Map, or sorting.
- Rules for combining with other Value Objects.

Not every Value Object needs every kind of test. Start with the domain rules that actually matter.

## 3. Testing Validation in Constructors or Factories

A Value Object should prevent invalid values from existing. Validation is typically performed in the constructor, a static factory, or a meaningfully named creation method.

Example with Quantity:

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new InvalidQuantity(value);
        }
    }
}
~~~

Tests need to verify both sides:

- Valid values are created and preserved.
- Invalid values are rejected with the appropriate error.

~~~java
class QuantityTest {
    @Test
    void acceptsPositiveQuantity() {
        Quantity quantity = new Quantity(3);

        assertEquals(3, quantity.value());
    }

    @Test
    void rejectsZero() {
        assertThrows(
                InvalidQuantity.class,
                () -> new Quantity(0)
        );
    }

    @Test
    void rejectsNegativeValue() {
        assertThrows(
                InvalidQuantity.class,
                () -> new Quantity(-1)
        );
    }
}
~~~

If the code uses IllegalArgumentException instead of InvalidQuantity, the test must reflect the chosen contract. In large domains, dedicated exceptions can help the application layer distinguish business errors and map them clearly.

### Checking Exceptions Specifically Enough

A test that only verifies "an exception is thrown" is sometimes insufficient. A bug might throw a NullPointerException instead of a validation error and the test would still pass if it only uses `assertThrows(RuntimeException.class, ...)`.

Check the exact error type:

~~~java
assertThrows(
        InvalidQuantity.class,
        () -> new Quantity(0)
);
~~~

If the exception carries useful data such as the rejected value or a reason code, that can also be checked:

~~~java
InvalidQuantity error = assertThrows(
        InvalidQuantity.class,
        () -> new Quantity(-2)
);

assertEquals(-2, error.rejectedValue());
~~~

Avoid asserting the entire message string if the message is only for display and might be localized. Prefer stable types or error codes.

## 4. Testing Boundary Values

Many validation bugs appear at boundaries: 0, 1, maximum values, and values immediately above or below a threshold.

For Quantity with a rule of greater than 0:

| Value | Outcome |
|---:|---|
| -1 | Rejected |
| 0 | Rejected |
| 1 | Accepted |
| 2 | Accepted |

For a Value Object with a maximum limit, test both max and max + 1. For date ranges, test start date equal to end date, end date before start date, and inclusive/exclusive boundary endpoints according to policy.

JUnit supports parameterized tests:

~~~java
@ParameterizedTest
@ValueSource(ints = {-10, -1, 0})
void rejectsNonPositiveQuantity(int value) {
    assertThrows(
            InvalidQuantity.class,
            () -> new Quantity(value)
    );
}

@ParameterizedTest
@ValueSource(ints = {1, 2, 100})
void acceptsPositiveQuantity(int value) {
    assertEquals(value, new Quantity(value).value());
}
~~~

Data-driven tests express rules concisely and make adding new cases easy.

### Test Domain Limits, Not Guessed Ones

Do not invent a max quantity or max length just so tests have extra boundaries. Limits must come from business policy, accepted technical constraints, or an agreed contract.

For example, a ProductCode length limit may come from product code standards. A Money decimal digit limit may come from the currency or calculation policy.

## 5. Distinguishing Structural Validation from Semantic Validation

A string can be structurally valid yet invalid in the domain.

Examples:

- A ProductCode matches the pattern but the code is not allowed in the current catalog.
- A DateRange has two valid dates, but the end date precedes the start date.
- Money has a valid amount, but its currency is incompatible with the transaction.
- An EmailAddress is syntactically valid, but is disallowed as a contact address under company policy.

Validation can be divided into:

| Type | Example | Appropriate Location |
|---|---|---|
| Structural | Non-null, non-blank, valid format | Value Object or boundary |
| Semantic | End date not before start date | Value Object |
| Contextual | Product is currently active in catalog | Application/domain service |
| Stateful | Order is in a state allowing address change | Aggregate |
| Persistence | Code is unique within tenant scope | Database and use case |

Do not load a repository or call external APIs from a Value Object constructor just to check contextual rules. Value Objects should protect intrinsic rules of the value. Rules depending on state or external data belong to use cases or domain services with sufficient context.

## 6. Testing Normalization and Canonicalization

Some values have multiple representations that the domain treats as the same value. In such cases, the Value Object can normalize inputs into a canonical representation.

Example of a case-insensitive ProductCode that trims surrounding whitespace:

~~~java
public record ProductCode(String value) {
    public ProductCode {
        Objects.requireNonNull(value, "value");

        value = value.trim().toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z0-9-]{3,20}")) {
            throw new InvalidProductCode(value);
        }
    }
}
~~~

Testing normalization:

~~~java
@Test
void trimsAndNormalizesProductCode() {
    ProductCode code = new ProductCode("  ab-120 ");

    assertEquals("AB-120", code.value());
}

@Test
void equivalentRepresentationsAreEqual() {
    ProductCode first = new ProductCode("ab-120");
    ProductCode second = new ProductCode(" AB-120 ");

    assertEquals(first, second);
}
~~~

Normalization must be decided by the domain. Not every string should be trimmed, lowercased, or stripped of accents. For emails, identifiers, or personal names, normalization rules must be carefully determined; do not apply a generic operation out of convenience.

### Testing Idempotence of Normalization

A good normalization operation is typically idempotent:

\[
normalize(normalize(x)) = normalize(x)
\]

This means normalizing an already normalized value does not change it again.

Tests can create a ProductCode from an already canonicalized value and verify that the representation remains unchanged.

## 7. Equality of Value Objects

Equality is core to Value Objects. Two distinct instances can be equal if all domain-meaningful attributes are equal.

Example:

~~~java
ProductCode first = new ProductCode("AB-120");
ProductCode second = new ProductCode("AB-120");

assertEquals(first, second);
assertNotSame(first, second);
~~~

`assertEquals` checks equality via `equals`; `assertNotSame` verifies the two objects are not the same reference in memory.

A Value Object typically needs to satisfy the properties of `equals`:

1. **Reflexive:** `x.equals(x)` is true.
2. **Symmetric:** if `x.equals(y)` is true then `y.equals(x)` is also true.
3. **Transitive:** if `x` equals `y` and `y` equals `z`, then `x` equals `z`.
4. **Consistent:** the result does not change as long as relevant attributes do not change.
5. **Non-null:** `x.equals(null)` is false.

With Java records, the compiler generates `equals` and `hashCode` based on components. However, developers must still decide which components actually belong to the domain value and whether canonicalization is needed before comparison.

### Checking Attributes That Affect Equality

For example, Money has amount and currency. Two Money instances are only equal if both the amount and currency match according to domain rules.

~~~java
@Test
void moneyEqualityIncludesCurrency() {
    Money usd = new Money(new BigDecimal("10.00"), Currency.getInstance("USD"));
    Money eur = new Money(new BigDecimal("10.00"), Currency.getInstance("EUR"));

    assertNotEquals(usd, eur);
}
~~~

Never compare only amount and ignore currency. 10 USD and 10 EUR are not the same value.

### Equality Does Not Mean Same Object Reference

A Value Object test that only uses `assertSame` misses the point. Value Objects are frequently instantiated repeatedly and must still be compared by value.

## 8. Testing equals and hashCode

Java requires that two objects equal under `equals` must have the same `hashCode`:

\[
x.equals(y) \Rightarrow x.hashCode() = y.hashCode()
\]

The converse is not required: two unequal objects may still share the same hashCode.

Basic test:

~~~java
@Test
void equalProductCodesHaveSameHashCode() {
    ProductCode first = new ProductCode("ab-120");
    ProductCode second = new ProductCode(" AB-120 ");

    assertEquals(first, second);
    assertEquals(first.hashCode(), second.hashCode());
}
~~~

Hash-based collections rely on this contract. If `equals` is correct but `hashCode` is inconsistent, `HashSet` or `HashMap` may fail to find an equal key.

~~~java
@Test
void equivalentValuesBehaveAsOneSetElement() {
    Set<ProductCode> codes = new HashSet<>();

    codes.add(new ProductCode("ab-120"));
    codes.add(new ProductCode(" AB-120 "));

    assertEquals(1, codes.size());
}
~~~

Collection tests verify equality and hashCode in realistic usage scenarios.

### Checking Multiple Attributes

For Value Objects with multiple components, write tests verifying that changing each meaningful component changes equality.

Examples:

- Money with different amounts are not equal.
- Money with different currencies are not equal.
- DateRange with different start or end are not equal.
- Address with a different postal code is not equal if postal code is part of the domain value.

Do not include technical fields like a database row ID or object creation timestamp in equality if they do not belong to Value Object semantics.

## 9. Testing Comparison and Ordering

Equality and ordering are two distinct contracts.

- `equals` answers whether two values are considered the same value.
- `compareTo` or a comparator determines sort order.
- `isGreaterThan`/`isLessThan` can express business comparisons.

For example, Quantity can implement Comparable:

~~~java
public record Quantity(int value)
        implements Comparable<Quantity> {

    public Quantity {
        if (value <= 0) {
            throw new InvalidQuantity(value);
        }
    }

    @Override
    public int compareTo(Quantity other) {
        return Integer.compare(value, other.value);
    }
}
~~~

Test:

~~~java
@Test
void comparesQuantitiesByNumericValue() {
    Quantity small = new Quantity(2);
    Quantity large = new Quantity(5);

    assertTrue(small.compareTo(large) < 0);
    assertTrue(large.compareTo(small) > 0);
    assertEquals(0, small.compareTo(new Quantity(2)));
}
~~~

If a Value Object implements `Comparable`, consider consistency between `compareTo` and `equals`. In the Quantity example, `compareTo` returns 0 precisely when `equals` is true.

### Do Not Compare Values with Different Units

Money is an important example. One cannot directly compare 10 USD with 9 EUR without an exchange rate and conversion timestamp. Do not implement `Comparable<Money>` by comparing raw amounts alone.

A clear API can require the same currency:

~~~java
public boolean isGreaterThan(Money other) {
    requireSameCurrency(other);
    return amount.compareTo(other.amount) > 0;
}
~~~

Tests should verify:

- Same currency compares by amount.
- Different currencies are rejected or require a contextual conversion operation.
- Numerically equal amounts are not automatically treated as equivalent.

## 10. BigDecimal and Monetary Semantic Equality

`BigDecimal.equals()` distinguishes scale:

~~~java
new BigDecimal("10.0").equals(new BigDecimal("10.00")) // false
new BigDecimal("10.0").compareTo(new BigDecimal("10.00")) == 0 // true
~~~

Therefore, Money must clearly define whether the domain considers 10.0 and 10.00 to be the same amount.

If the domain considers them equivalent, the representation can be normalized upon creation:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new InvalidMoneyAmount(amount);
        }

        amount = amount.signum() == 0
                ? BigDecimal.ZERO
                : amount.stripTrailingZeros();
    }

    public boolean isGreaterThan(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IncompatibleCurrency(
                    currency,
                    other.currency
            );
        }

        return amount.compareTo(other.amount) > 0;
    }
}
~~~

Test:

~~~java
@Test
void moneyUsesNumericEqualityForSameCurrency() {
    Money first = new Money(
            new BigDecimal("10.0"),
            Currency.getInstance("USD")
    );
    Money second = new Money(
            new BigDecimal("10.00"),
            Currency.getInstance("USD")
    );

    assertEquals(first, second);
    assertEquals(first.hashCode(), second.hashCode());
}

@Test
void zeroHasOneCanonicalRepresentation() {
    Money first = new Money(
            new BigDecimal("0.00"),
            Currency.getInstance("USD")
    );
    Money second = new Money(
            BigDecimal.ZERO,
            Currency.getInstance("USD")
    );

    assertEquals(first, second);
}
~~~

This is only an illustrative policy. A domain might require a fixed scale per currency, or need high precision for intermediate calculations. In that case, normalize according to the agreed rounding and precision rules. Do not arbitrarily round in a constructor if doing so could lose business data.

## 11. Testing Immutability

An immutable Value Object does not change state after creation. Immutability allows objects to be safely shared across parts of an application and keeps equality/hashCode stable.

For Java records containing primitives, Strings, and immutable Value Objects, immutability is usually straightforward. However, a record only makes fields `final`; it does not automatically make nested objects immutable.

Unsafe example:

~~~java
public record OrderLines(List<OrderLine> values) {
}
~~~

The caller can modify the list after creation:

~~~java
List<OrderLine> source = new ArrayList<>();
OrderLines lines = new OrderLines(source);

source.add(new OrderLine(...));
~~~

If the record retains the source list reference, the OrderLines value has changed even though no method was called on it.

### Defensive Copy

A common approach is copying input data:

~~~java
public record OrderLines(List<OrderLine> values) {
    public OrderLines {
        values = List.copyOf(values);
    }
}
~~~

Test:

~~~java
@Test
void sourceListMutationDoesNotChangeValueObject() {
    List<OrderLine> source = new ArrayList<>();
    source.add(new OrderLine(new ProductId("P-1"), new Quantity(2)));

    OrderLines lines = new OrderLines(source);

    source.add(new OrderLine(new ProductId("P-2"), new Quantity(1)));

    assertEquals(1, lines.values().size());
}
~~~

This test verifies the constructor does not retain an alias to the caller's mutable list.

### Disallowing Modification via Accessors

~~~java
@Test
void exposedCollectionCannotBeModified() {
    OrderLines lines = new OrderLines(
            List.of(new OrderLine(new ProductId("P-1"), new Quantity(2)))
    );

    assertThrows(
            UnsupportedOperationException.class,
            () -> lines.values().add(
                    new OrderLine(new ProductId("P-2"), new Quantity(1))
            )
    );
}
~~~

`List.copyOf` returns an unmodifiable collection. However, it only protects the collection structure; elements inside must also be immutable or appropriately copied.

## 12. Shallow Immutability vs. Deep Immutability

An object with `final` fields is not necessarily deeply immutable.

Example:

~~~java
public final class DeliveryAddress {
    private final List<String> lines;

    public DeliveryAddress(List<String> lines) {
        this.lines = lines;
    }

    public List<String> lines() {
        return lines;
    }
}
~~~

The `lines` field is `final`, yet the list can still be mutated via the input reference or the accessor.

To protect deep immutability:

- Copy collections upon receiving data.
- Return immutable collections or defensive copies.
- Use immutable elements.
- Do not retain references to external mutable objects.
- For arrays or mutable `Date` objects, clone them or convert to immutable types.

Example with an array:

~~~java
public final class Digest {
    private final byte[] bytes;

    public Digest(byte[] bytes) {
        this.bytes = bytes.clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

Test both directions:

~~~java
@Test
void digestDefensivelyCopiesInputAndOutput() {
    byte[] source = {1, 2, 3};
    Digest digest = new Digest(source);

    source[0] = 9;
    assertArrayEquals(new byte[]{1, 2, 3}, digest.bytes());

    byte[] returned = digest.bytes();
    returned[1] = 9;

    assertArrayEquals(new byte[]{1, 2, 3}, digest.bytes());
}
~~~

For `Date` or `Calendar`, it is generally better to switch to `LocalDate`, `Instant`, or immutable `java.time` types rather than holding mutable objects.

## 13. Testing Nested Value Objects

A Value Object can be composed of smaller Value Objects.

Example Address:

~~~java
public record Address(
        AddressLine line1,
        WardCode wardCode,
        CityCode cityCode,
        PostalCode postalCode
) {
    public Address {
        Objects.requireNonNull(line1);
        Objects.requireNonNull(wardCode);
        Objects.requireNonNull(cityCode);
        Objects.requireNonNull(postalCode);
    }
}
~~~

Address tests do not need to repeat every test of AddressLine or PostalCode. Instead, verify:

- Required components cannot be null.
- Equality includes the exact meaningful components.
- Two Addresses with the same components are equal.
- Changing a meaningful component produces a different Address.
- Child components are already immutable.

Test each smaller Value Object in its own suite, then test how they combine in Address. This helps pinpoint bugs at the right layer and avoids testing too many behaviors at once.

## 14. Testing Null, Empty, and Absent According to Semantics

Not all cases of missing data are the same.

- `null`: no object or value.
- `empty`: an object exists but has no content, such as an empty string or empty list.
- `absent`: a field is omitted from a request or data structure.
- `unknown`: the system does not yet know the value.
- `not applicable`: the concept does not apply in this case.

For a required Value Object like ProductCode, `null`, `empty`, and whitespace may all be rejected. For an optional Note, `empty` might be normalized to absence or retained as an empty value depending on semantics.

Do not automatically treat `null` and `empty` as equivalent. Tests need to reflect the domain's actual rules.

Example:

~~~java
@ParameterizedTest
@EmptySource
@ValueSource(strings = {" ", "   "})
void rejectsBlankProductCode(String value) {
    assertThrows(
            InvalidProductCode.class,
            () -> new ProductCode(value)
    );
}

@Test
void rejectsNullProductCode() {
    assertThrows(
            NullPointerException.class,
            () -> new ProductCode(null)
    );
}
~~~

In the ProductCode example above, `null` is rejected by `Objects.requireNonNull`, so the test expects `NullPointerException`; `empty` and whitespace are rejected by format validation, so the test expects `InvalidProductCode`. If the domain prefers a unified error type, a factory can map both cases to the same domain error and tests should reflect that contract.

## 15. Testing Equality in Collections and Maps

Value Objects are frequently used as keys or elements in collections.

Tests should verify:

- Two equal values do not create two entries in a `HashSet`.
- A `Map` lookup using an equivalent instance finds the value.
- Comparator sorting order matches semantics.
- Equality/hashCode remains stable throughout the object's lifecycle.

Example:

~~~java
@Test
void equivalentValueObjectCanFindMapEntry() {
    Map<ProductCode, String> names = new HashMap<>();
    names.put(new ProductCode("AB-120"), "Keyboard");

    String name = names.get(new ProductCode(" ab-120 "));

    assertEquals("Keyboard", name);
}
~~~

If a Value Object is mutable and modified after being placed in a `HashMap`, its `hashCode` can change and the key becomes hard to find. This is a practical reason why immutability is so important.

## 16. Property-Based Testing for Value Objects

Unit tests with specific inputs are essential, yet they can miss many value combinations. Property-based testing generates numerous inputs and verifies a general property.

Some useful properties:

### Quantity

For every positive integer:

- Constructor succeeds.
- Stored value equals input value.
- Two Quantities with the same value are equal.
- Equal Quantities have equal hashCodes.

For every non-positive integer:

- Constructor is rejected.

### ProductCode

For every valid representation according to policy:

- Normalization produces a canonical code.
- Normalizing a second time does not alter the result.
- Two canonically equivalent representations have identical equality and hashCode.

### DateRange

For every pair of dates where start is not after end per policy:

- Range is created successfully.
- `contains()` is accurate for interior points.
- `contains()` handles boundaries properly per inclusive/exclusive contract.
- Two ranges are equal if their endpoints are equal.

### Money

For every non-negative amount and valid currency:

- Money is created successfully.
- Normalization preserves numeric value per policy.
- Same amount/currency gives accurate equality.
- Different currency gives false equality.

Tools like jqwik or QuickTheories can be used in Java. Write properties from business rules, not merely from how the code currently happens to behave.

## 17. Testing Immutability Through Sequences of Operations

An immutable Value Object should not change when the caller manipulates source data or returned values.

Situations to check:

- Mutating the source list after the constructor.
- Mutating the source map after the constructor.
- Mutating the input array.
- Mutating the returned array or collection.
- Invoking accessors multiple times.
- Using the Value Object as a `HashMap` key and continuing to manipulate source data.
- Combining a Value Object with a child object that has mutable state.

Comprehensive test example for OrderLines:

~~~java
@Test
void orderLinesRemainStableAfterExternalMutations() {
    OrderLine line = new OrderLine(
            new ProductId("P-1"),
            new Quantity(2)
    );
    List<OrderLine> source = new ArrayList<>(List.of(line));

    OrderLines value = new OrderLines(source);
    int originalHash = value.hashCode();

    source.clear();

    assertEquals(1, value.values().size());
    assertEquals(originalHash, value.hashCode());
}
~~~

This test confirms that mutating the source list changes neither the contents nor the hash of the Value Object.

## 18. Testing Serialization and Persistence Mapping

Value Objects may be serialized via JSON, messages, or persisted to a database. This is a contract at the boundary and persistence adapter, not a reason to make the domain model depend on frameworks.

If the system uses Jackson, JPA converters, or other serializers, separate tests can verify:

- Deserialization creates a valid Value Object.
- Invalid values are rejected.
- Serialize/deserialize round-trips preserve equality.
- Normalization is applied consistently.
- Database mapping does not lose precision or currency.
- Null/empty values map according to contract.

Desired round-trip property example:

\[
decode(encode(value)) = value
\]

Round-trip tests do not replace constructor unit tests. They verify that adapters preserve semantics when converting between representations.

### Do Not Add Framework Annotations to Every Value Object Just for Easy Deserialization

Factories, converters, or adapters can construct Value Objects from external data. The domain model should keep its rules and avoid depending on a specific serializer unless necessary.

## 19. Value Object Tests Should Not Need a Database or Network

A pure Value Object should be created and tested independently. If testing a constructor requires connecting to a database, making HTTP calls, or starting a Spring context, the Value Object may be taking on responsibilities that do not belong to it.

For instance, checking whether ProductCode has a valid format is an intrinsic responsibility. Checking whether ProductCode already exists in the catalog is a rule requiring a repository or catalog context.

Separate:

- Value Object tests: intrinsic rules and semantics.
- Domain service tests: rules coordinating multiple concepts.
- Application tests: orchestration and external data.
- Integration tests: persistence, serialization, or system communication.

This separation keeps tests fast, stable, and pinpoints bugs at the right layer.

## 20. Common Mistakes When Testing Value Objects

### Only Checking That the Constructor Throws No Exception

That does not verify the value is stored properly, normalized properly, or implements equality properly.

### Only Checking equals and Forgetting hashCode

`HashSet` and `HashMap` can malfunction even when `assertEquals` passes.

### Using assertSame Instead of assertEquals

Two different instances with the same value must be treated as equal.

### Testing Implementation Instead of Domain Semantics

For example, checking a private field via reflection couples the test to code structure. Prefer public behavior and contracts.

### Assuming Records Are Deeply Immutable

Records only make component references `final`. Lists, Maps, arrays, or mutable objects inside can still be modified.

### Failing to Test Input and Output Aliasing

Defensive copying needs testing for both mutating source objects and mutating returned objects.

### Over-Normalizing

Lowercasing, trimming, or rounding can destroy meaning. Normalization must follow domain policy.

### Comparing Money by Amount Only

Ignoring currency can treat values in different currencies as equal.

### Using Simple Regex as Complete Business Validation

Regex can check basic format, but does not prove a code or address is valid from a business standpoint.

### Putting Contextual Rules into Value Objects

Calling a repository inside a constructor makes values hard to construct, hard to test, and coupled to infrastructure.

### Testing Too Many Things in One Test

A single test that creates a Value Object, hits a database, updates an Aggregate, and emits an event obscures which contract broke. Split tests by responsibility.

## 21. Process for Designing a Value Object Test Suite

When adding a new Value Object, you can follow this sequence:

1. **Write the domain definition:** what concept does the value represent and to which language does it belong?
2. **Determine equality:** which attributes determine whether two values are equal?
3. **Determine normalization:** which representations are considered equivalent?
4. **List validation rules:** null, empty, range, format, and semantic constraints.
5. **Determine immutability:** are there collections, arrays, or mutable objects?
6. **Choose comparison behaviors:** `equals`, `hashCode`, `compareTo`, or contextual comparisons.
7. **Write valid-case tests:** valid boundary values are created and preserved accurately.
8. **Write invalid-case tests:** each invalid input type is rejected with a stable error.
9. **Write equality/hashCode tests:** equivalent instances work properly inside collections.
10. **Write immutability tests:** mutating source or output data does not alter the Value Object.
11. **Write property-based tests:** if there are general rules or many input combinations.
12. **Test adapters separately:** serialization and persistence mapping if the Value Object crosses boundaries.
13. **Review scope:** rules depending on Aggregates or other contexts must be tested in their corresponding layers.

## 22. Value Object Testing Checklist

Before finalizing a Value Object, check:

- Is the business meaning of the Value Object clear?
- Have the attributes participating in equality been identified?
- Does the constructor or factory enforce validation?
- Do null, empty, whitespace, and absent have clear semantics?
- Have boundary values been tested?
- Do validation errors have appropriate types or reason codes?
- Does normalization match policy and exhibit idempotence?
- Are two equivalent instances equal via `equals`?
- Does `equals` satisfy reflexive, symmetric, transitive, and consistent properties?
- Do two equal objects produce the same `hashCode`?
- Do `HashSet`/`HashMap` handle equivalent instances properly?
- Does `compareTo`/comparator reflect business ordering?
- Does Money properly account for currency and precision/scale?
- Are input collections defensively copied?
- Can returned collections or arrays be mutated by callers?
- Are nested objects deeply immutable?
- Does the Value Object avoid unnecessary database or network dependencies?
- Do serialization/persistence adapters preserve equality and values?
- Would property-based tests benefit general rules?
- Do tests focus on behavior and contracts rather than private implementation?

## 23. Conclusion

Testing Value Objects must confirm that created values are always valid, compared according to domain semantics, and protected against unintended mutation. Validation safeguards structure and intrinsic rules; equality/hashCode ensures values work properly in comparisons and collections; immutability keeps values stable when shared across components.

In DDD, Value Objects are an essential part of the ubiquitous language. Therefore, tests should originate from business meaning: which two values are considered equivalent, which bounds are accepted, which representations need normalization, and which data must remain immutable. For collections or nested objects, verify defensive copying and deep immutability. For Money or unit-bearing values, clearly define precision, currency, and comparison rules.

A good Value Object test suite runs quickly, independently, and focuses on contracts. It enables Aggregates and use cases to rely on trustworthy values, while allowing the team to evolve implementations without altering the agreed domain semantics.
