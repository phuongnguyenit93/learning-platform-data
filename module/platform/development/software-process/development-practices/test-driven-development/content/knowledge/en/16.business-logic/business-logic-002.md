# Using TDD with Domain Values and Invariants

Business logic is often expressed in concepts such as money, quantity, orders, deadlines, statuses, and eligibility. If code relies only on primitive types like `long`, `int`, or `String`, the meaning of each value is easily confused and rules can scatter across many places. Test-Driven Development (TDD) helps teams discover and protect these rules through small examples, while domain values and invariants put behavior in the right place in the model.

A domain value represents a meaningful business concept, typically compared by value rather than identity. For example, two monetary values of the same currency and amount are considered equal. An invariant is a condition that must always hold true for a valid object or business boundary. For instance, the quantity on an order line must be greater than zero; a total amount must not be negative; a paid order cannot return to a pending-payment status unless the business permits it.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, practicing TDD with domain values and invariants helps teams turn requirements into verifiable behavior. Start with a failing example, write the minimum code to uphold the rule, and refactor so the model speaks the domain language.

## Domain Values Express Business Meaning

A domain value is an object representing a concept the business cares about. It usually has the following traits:

- Carries specific meaning in the domain, such as `MoneyVnd`, `EmailAddress`, `Quantity`, or `DateRange`.
- Defined by its attribute values, without needing a separate identity like an entity.
- Can validate correctness upon creation or when performing operations.
- Typically immutable: once created, its value is not modified in place; operations produce a new value.
- Can encapsulate operations and validity rules belonging to that concept itself.

Compare these two representations:

```java
long amount = 500_000L;
String currency = "VND";
```

and:

```java
MoneyVnd eligibleSubtotal = new MoneyVnd(500_000L);
```

In the second approach, the `MoneyVnd` type makes the unit explicit and can enforce the non-negative amount rule. Calling code does not have to remember everywhere that `500_000L` is VND currency rather than item count or seconds.

A domain value does not have to be a large class. For a simple concept, a Java `record` can suffice. The goal is to clarify meaning and keep rules close to the data they govern.

## What Is an Invariant?

An invariant is a condition that must hold across every valid state of an object or aggregate. It differs from a condition that only needs to be true at one point in time or a rule specific to a single use case.

Examples in a sales system:

| Concept | Applicable invariant | Suitable place to enforce |
|---|---|---|
| VND Money | Amount is non-negative | Domain value `MoneyVnd` |
| Order line | Product code has content, valid unit price, quantity greater than 0 | `OrderLine` |
| Order | A created order must have at least one line | `Order` aggregate if that is a domain rule |
| Total amount | Total equals the sum of line totals | `Order` or corresponding domain calculation |
| Payment | Collected amount does not exceed amount due | Payment workflow or aggregate owning payment state |
| State transition | Only permitted transitions can occur | Object or aggregate managing the lifecycle |

An invariant should be enforced at the boundary where state is created or mutated. If checked only in the user interface, another API or a background job could bypass the rule. If the same condition is duplicated across multiple services, those places may gradually diverge in how they handle it.

Do not turn every condition into an invariant. A rule like "new customers get a 10% discount during this month's campaign" may be a policy for a use case or domain service, not a condition that is always true for every customer. Determine scope and effective period before deciding whether to place a rule in a value object, entity, aggregate, or service.

## Starting TDD from a Concrete Invariant

Suppose the business specifies that the quantity on an order line must be a positive integer. Write a concrete example before implementing:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderLineTest {
    @Test
    void rejectsZeroQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine("COFFEE-250G", new MoneyVnd(180_000L), 0)
        );
    }
}
```

The test describes an observable behavior: an order line with zero quantity cannot be created. If the class does not exist yet, create minimal signatures so the test compiles and runs. Verify the Red state is an assertion failure because the behavior is not yet implemented, not because of configuration or environment issues.

In the Green step, implement just enough to enforce the rule. Then add examples for negative and valid quantities if they are within scope. Each example should answer a clear question; there is no need to write all scenarios for the entire order upfront.

## Domain Value Example: MoneyVnd

Suppose a system handles an application using only VND currency and stores money in whole dong units. We can start with an immutable domain value:

```java
public record MoneyVnd(long amount) {
    public MoneyVnd {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
    }

    public MoneyVnd plus(MoneyVnd other) {
        return new MoneyVnd(Math.addExact(amount, other.amount));
    }

    public MoneyVnd times(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must be non-negative");
        }
        return new MoneyVnd(Math.multiplyExact(amount, quantity));
    }
}
```

The constructor checks the non-negative amount invariant. Operations return new values, keeping the object immutable. `Math.addExact` and `Math.multiplyExact` ensure arithmetic overflow is detected instead of silently producing wrong results. This example uses `long` in whole dong; multi-currency systems or those needing fractional units should use a money model that explicitly represents currency and scale/rounding rules, such as `BigDecimal` combined with a currency code.

JUnit 5 tests can be written first:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MoneyVndTest {
    @Test
    void acceptsZeroAmount() {
        assertEquals(0L, new MoneyVnd(0L).amount());
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new MoneyVnd(-1L)
        );
    }

    @Test
    void addsTwoAmounts() {
        MoneyVnd total = new MoneyVnd(120_000L).plus(new MoneyVnd(80_000L));

        assertEquals(new MoneyVnd(200_000L), total);
    }

    @Test
    void rejectsOverflowWhenAddingAmounts() {
        assertThrows(
            ArithmeticException.class,
            () -> new MoneyVnd(Long.MAX_VALUE).plus(new MoneyVnd(1L))
        );
    }
}
```

Because `MoneyVnd` is a record, equality checks compare by value. The tests verify the public contract of the domain value without needing to access private fields or know how the class stores data internally.

## Combining Domain Values in OrderLine

An order line combines a product ID, unit price, and quantity. The attributes are related: line total equals unit price multiplied by quantity. It can be represented with a record:

```java
import java.util.Objects;

public record OrderLine(String productId, MoneyVnd unitPrice, int quantity) {
    public OrderLine {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("productId must not be blank");
        }
        Objects.requireNonNull(unitPrice, "unitPrice is required");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }

    public MoneyVnd lineTotal() {
        return unitPrice.times(quantity);
    }
}
```

Tests should focus on rules and behavior:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderLineTest {
    @Test
    void calculatesLineTotalFromUnitPriceAndQuantity() {
        OrderLine line = new OrderLine(
            "COFFEE-250G", new MoneyVnd(180_000L), 2
        );

        assertEquals(new MoneyVnd(360_000L), line.lineTotal());
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine("COFFEE-250G", new MoneyVnd(180_000L), 0)
        );
    }

    @Test
    void rejectsBlankProductId() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine(" ", new MoneyVnd(180_000L), 1)
        );
    }
}
```

If a rule for product IDs is more complex than simply being non-blank, you can create `ProductId` as a dedicated value object. Only introduce a new type when it carries meaning or rules to protect, not just to mechanically wrap every string.

## Aggregates Protect Invariants Across Multiple Objects

An invariant sometimes involves multiple components. For example, an order must have at least one line item, and its subtotal is the sum of line totals. When multiple objects must change together to maintain a valid state, an aggregate root can control those changes.

```java
import java.util.List;
import java.util.Objects;

public final class Order {
    private final List<OrderLine> lines;

    public Order(List<OrderLine> lines) {
        Objects.requireNonNull(lines, "lines are required");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("order must contain at least one line");
        }
        this.lines = List.copyOf(lines);
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public MoneyVnd subtotal() {
        return lines.stream()
            .map(OrderLine::lineTotal)
            .reduce(new MoneyVnd(0L), MoneyVnd::plus);
    }
}
```

`List.copyOf` creates a list that cannot be modified externally and rejects `null` elements. The constructor enforces the invariant that an order must have at least one line. The subtotal is derived from the order lines, so there is no separate `subtotal` field that could drift out of sync with the detail data.

The tests:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderTest {
    @Test
    void rejectsAnOrderWithoutLines() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Order(List.of())
        );
    }

    @Test
    void calculatesSubtotalFromAllLines() {
        Order order = new Order(List.of(
            new OrderLine("COFFEE-250G", new MoneyVnd(180_000L), 2),
            new OrderLine("FILTER-01", new MoneyVnd(140_000L), 1)
        ));

        assertEquals(new MoneyVnd(500_000L), order.subtotal());
    }
}
```

Not every list needs to be managed by an aggregate. Determine consistency boundaries according to the business domain. If two objects can be updated independently and do not require invariant enforcement within the same transaction, grouping them into one large aggregate can increase coupling and reduce scalability.

## TDD for Business Rules on Domain Values

Once `MoneyVnd` and `Order` exist, tests can be written for a shipping policy. Example rule: an eligible order subtotal of 500,000 VND or more gets free shipping; below the threshold incurs a 30,000 VND fee.

Parameterized tests express values around the boundary:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void appliesFreeShippingThreshold(long subtotal, long expectedFee) {
        MoneyVnd fee = policy.feeFor(new MoneyVnd(subtotal));

        assertEquals(new MoneyVnd(expectedFee), fee);
    }
}
```

Illustrative implementation:

```java
public final class ShippingPolicy {
    public MoneyVnd feeFor(MoneyVnd eligibleSubtotal) {
        if (eligibleSubtotal.amount() >= 500_000L) {
            return new MoneyVnd(0L);
        }
        return new MoneyVnd(30_000L);
    }
}
```

This example shows how value objects clarify data types and units, while parameterized tests guard threshold rules. In a real project, determine exactly which total qualifies, and how discount codes, taxes, and excluded products are handled before fixing the examples.

## Distinguishing Invariants, Validation, and Use Case Rules

These three concepts are related but should not be conflated:

| Concept | Meaning | Example |
|---|---|---|
| Invariant | Condition that must always hold for a valid state of an object or aggregate | Order line quantity greater than 0 |
| Input validation | Checking whether submitted data has valid format or required fields | Postal code has valid structure |
| Use case rule | Decision within a specific business workflow | Only allow order cancellation before shipping |

Some validations can become invariants if an object is never allowed to exist with invalid data. Some conditions belong only at the communication boundary, such as checking JSON format before converting into domain objects. Use case rules are typically tested through the behavior of application services or domain services.

Place checks where sufficient context exists and the rule can be enforced consistently. Avoid putting all validation in controllers, while also avoiding turning time-dependent or permission-dependent rules into permanent invariants of a value object.

## Testing Edge Cases and Invalid States

Invariants are often challenged at boundaries. For each rule, identify values immediately below, exactly at, and immediately above the limit; also consider missing or malformed data.

| Rule | Valid examples | Boundary or invalid examples |
|---|---|---|
| Non-negative amount | 0 VND, 1 VND | -1 VND |
| Positive line quantity | 1, 2 | 0, -1 |
| Order has at least one line | One valid line | Empty list |
| Free shipping threshold 500,000 VND | 500,000, 500,001 | 499,999 |
| Non-overflowing money addition | Sum within `long` range | `Long.MAX_VALUE + 1` |
| State transition | PENDING to PAID when payment is approved | PENDING to disallowed state |

For invalid values, determine whether the contract specifies rejection via exception, error result, or a failure-representing return type. Do not let tests check only that "an error occurred"; verify an error type or domain result specific enough to distinguish expected rejections from unintended crashes.

For arithmetic operations, consider overflow, rounding, and precision. For time, use a controllable time source instead of calling the system clock directly inside logic. For state, test both allowed and forbidden transitions.

## Organizing Tests to Protect the Model Without Locking Design

Domain value tests should focus on public behavior and invariants. Some guidelines:

- Check operation results and validity constraints, not private fields.
- Use test names that express rules, such as `rejectsNegativeAmount` or `calculatesSubtotalFromAllLines`.
- Use meaningful business data and state units clearly.
- Create fresh objects for each test to avoid sharing mutable state.
- Use `assertThrows` for rejection behavior and check exception details if they belong to the contract.
- Use parameterized tests when multiple examples protect the same rule.
- Avoid mocking value objects or pure calculators; they can usually be used directly.
- Use test doubles only at external dependency boundaries such as repositories, clocks, or gateways.

If tests fail every time you rename a private field or change class structure while behavior stays correct, the tests may be coupled to implementation details. Adjust them to check the domain contract through public methods.

## The Red–Green–Refactor Rhythm When Modeling the Domain

A workflow you can apply:

1. **Choose one small domain rule:** for example, order line quantity must be greater than 0.
2. **Write a concrete example:** create a test with clear inputs and expected output.
3. **Red:** run the test and confirm it fails because the invariant is not yet protected.
4. **Green:** add minimal validation or behavior to uphold the invariant.
5. **Expand with the next example:** test valid values, boundary values, or a related rule.
6. **Refactor:** place the rule in the appropriate value object or aggregate, remove duplicated logic, and keep the API expressive.
7. **Rerun the test suite:** ensure structural changes did not alter verified behavior.

There is no need to build the entire domain model before having tests. Let examples guide the structure and only create value objects or aggregates when they represent a genuine concept or consistency boundary in the business.

## Common Mistakes

- **Primitive obsession:** using untyped numbers and strings so values are easily passed in the wrong place. Create a value object when a concept has rules or needs clear distinction.
- **Putting invariants in the wrong place:** a controller checks a condition while another call path skips it. Protect the rule in the object or aggregate that owns the state.
- **Turning every validation into an invariant:** a condition valid only in one use case gets applied to every scenario. Clarify the rule's scope and lifecycle.
- **Overly large aggregates:** bundling objects that do not need mutual consistency increases coupling. Group only the parts that must enforce invariants within the same boundary.
- **Testing getters instead of behavior:** checking simple fields does not prove business rules. Verify operations, state transitions, and meaningful outcomes.
- **Mocking simple domain objects:** mocks can hide the very logic that needs testing. Prefer real objects for value objects and pure calculators.
- **Ignoring boundary values:** testing only typical inputs leaves threshold conditions error-prone. Add examples immediately below, at, and above the boundary.
- **Using floating-point numbers for money without precision rules:** can cause inaccuracies and unpredictable rounding. Choose a money type and scale policy appropriate for the domain.
- **Ignoring arithmetic overflow:** large calculations silently produce wrong results. Define bounds or use overflow-detecting operations.
- **Spreading rules across too many places:** multiple classes compute totals or validate the same invariant independently. Centralize responsibility in the model owning the rule.

## Domain Values and Invariants Review Checklist

- [ ] Values are named to clearly express business concepts and units.
- [ ] Validity conditions are checked where values are created or modified.
- [ ] Domain values are immutable when the domain does not require in-place mutation.
- [ ] Operations protect validity constraints and handle overflow/rounding appropriately.
- [ ] Invariants reside in the object or aggregate owning the state.
- [ ] Use case rules are distinguished from always-true invariants.
- [ ] Tests include typical examples, boundary values, and appropriate invalid data.
- [ ] Assertions verify public behavior without locking into implementation details.
- [ ] Test doubles are used only for dependencies needing isolation; pure domain objects are used directly.
- [ ] The model is neither over-fragmented nor grouped more broadly than the business requires.

## Conclusion

Domain values help code express concepts like money, quantity, and identifiers with meaningful types; invariants enforce conditions that must always remain true for an object or aggregate. Use TDD to start from a concrete example, confirm the failing behavior, write a minimal implementation, and refactor so rules live in the right place. When tests focus on boundaries, valid and invalid states, and observable outcomes, the domain model becomes clearer and future changes become safer.
