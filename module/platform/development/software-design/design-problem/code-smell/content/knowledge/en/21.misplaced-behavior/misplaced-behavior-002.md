# Comparing Data Read Against the Class Owning the Behavior

## Learning Objectives

After this lesson, you will be able to:

- Recognize signs of **Misplaced Behavior**, especially when a method frequently reads another object's data to make a decision that the other object could own.
- Build a **data-read map** for each behavior: internal data, data from other objects, data from policies, configuration, and external systems.
- Distinguish **Feature Envy** from legitimate data reading by an **application service, domain policy, DTO, presenter, or adapter**.
- Propose behavioral ownership based on **invariants, cohesion, dependency boundaries, reasons to change, and testability**, rather than merely counting getter calls.
- Practice **Move Method, Extract Method, Extract Class, and Introduce Policy/Value Object** in context; understand when to leave code as is.
- Verify equivalence using **tests, callers, change history, and metrics**, avoiding turning code relocation into uncontrolled business-logic changes.

## 1. What Is Misplaced Behavior?

In object-oriented design, a behavior is usually easier to maintain when placed close to **the data and rules it is responsible for protecting**. If one class repeatedly calls another class's getters to compute something or make a decision on that class's behalf, we can ask: **is the behavior with its rightful owner?**

This is a signal often associated with **Feature Envy**: a method appears more "interested" in another object's data than in the data of its own class.

Illustrative example:

```java
long subtotalVnd(Order order) {
    long result = 0L;
    for (OrderLine line : order.lines()) {
        result = Math.addExact(
            result,
            Math.multiplyExact(line.unitPriceVnd(), (long) line.quantity())
        );
    }
    return result;
}
```

If this method lives in `CheckoutService`, yet the entire calculation only reads **`Order` line items**, `Order.subtotalVnd()` may be a clearer home.

However, the claim "reading lots of data from another object is wrong" is **not an absolute rule**. A formatter needs to read data for display; a policy inspects multiple objects' data to reach a decision; an application service coordinates components. Moving all such behaviors into entities can couple entities to APIs, databases, networks, or policies outside their lifecycle.

> **Central question:** Whose data is this behavior using to enforce **which invariant or decision**, and which component has the authority and sufficient context to protect that decision?

**A code smell is a hypothesis to verify**, not a confirmed defect simply because a chain of getters appears.

## 2. Distinguishing "Whose Data Is Read" from "Who Owns the Decision"

These two questions are related, not identical:

- **Data read:** which objects does the method pull values from, how often, and through which paths?
- **Behavior owner:** where does the responsibility lie for maintaining the behavior's rules, invariants, and reason to change?

For example, `ShippingFeePolicy` may read `ShippingRegion`, `DeliveryOption`, and order subtotal to calculate shipping fees. That does not mean the fee policy should be moved into `ShippingRegion` or `Order` just because they supply data.

Conversely, summing line items into a subtotal can be an **intrinsic query of `Order`** because it depends solely on the order's contents and needs no data from an external service.

### Guidance Matrix

| Behavior Type | Data Read | Potentially Suitable Owner | What to Verify |
| --- | --- | --- | --- |
| Summing line-item totals | `Order.lines` and `OrderLine` price/quantity | `Order` combined with `OrderLine` | Is subtotal truly an intrinsic calculation independent of external policies? |
| Checking order state transitions | Current status and invariants of `Order` | `Order` or corresponding aggregate | Is external transaction/system data required before transitioning? |
| Calculating membership discount | Customer info, active policy, order amount | `LoyaltyDiscountPolicy` or domain service | Does the rule belong to the customer or a promotional campaign with its own lifecycle? |
| Calculating shipping fee | Delivery mode, region, weight, policy | `ShippingFeePolicy` | Does it depend on external carriers and effective dates? |
| Building JSON/API response | Fields of DTO/domain model | Presenter/mapper/adapter | Is this presentation-layer formatting or business behavior? |
| Sending post-payment confirmation | Order, payment, email gateway | Application service/orchestrator | Where are side-effect order, retries, idempotency, and transactions maintained? |
| Validating a value object | Components of the value object | Constructor/factory/method of the value object | Must invariants hold at creation time? |

**Counting getters** helps identify candidates, while **ownership is decided by responsibilities and contracts**, not by counts.

## 3. Code Signals Worth Investigating

### 3.1. Method Repeatedly "Digging Deep" into Another Object's Data

```java
String zone = order.customer()
    .address()
    .shippingZone()
    .code();
```

This access chain can cause a service to know too much about the internal structure of `Customer`, `Address`, and `ShippingZone`.

Ask:

- Does the service only need the **zone code** to call a shipping partner, or is it actually executing a rule belonging to `Customer`?
- Is the traversal path across objects stable and public by contract?
- Should `ShippingAddress` expose a meaningful `ShippingZone` value?
- Is this merely a mapper reading data for API output, where deep reading may be acceptable?

Do not add `order.customerAddressShippingZoneCode()` just to hide the access chain. Without identifying true ownership, you can create a **Middle Man** instead of improving the design.

### 3.2. Service Making Decisions Solely from Another Entity's Fields

```java
boolean canShip(Order order) {
    return order.paid()
        && !order.cancelled()
        && order.lines().stream().allMatch(line -> line.quantity() > 0);
}
```

If this is truly an **intrinsic invariant** of an order and all required data belongs to the order, consider moving a named behavior onto `Order`.

However, if `canShip` also requires checking warehouse inventory, staff permissions, or carrier contracts, **do not mechanically push those infrastructure dependencies into Order**.

### 3.3. Callers Protecting Another Object's Invariants Themselves

```java
// Caller reads order status and decides how to change it directly.
if (order.status() == OrderStatus.CREATED) {
    order.setStatus(OrderStatus.PAID);
}
```

If multiple callers must remember the same condition, `Order.markPaid()` with a transition guard may be the proper API:

```java
order.markPaid();
```

In this case, the issue is not just where data is **read**, but who has **write authority** to preserve valid state.

### 3.4. Same Rule Rewritten Across Multiple Consumers

If controllers, emails, and reports each sum line items with the same formula, they may each hold a **duplicate decision** for order subtotal. When the formula changes or an overflow bug occurs, one copy is easily missed.

However, **finalized values on historical invoices** must not always be recomputed from current line items and policies. Distinguish **intrinsic calculation on a draft/active order** from **finalized transaction data** before consolidating.

### 3.5. Tests for Class A Mostly Construct State for Class B

A test for `OrderCalculationService` may need to build many `OrderLine` and `Order` instances just to call a method reading only those fields. This is a prompt to ask: **does the summation policy belong to the service or to Order?**

Still, testing an application service can legitimately require domain data to verify orchestration; **a large test fixture alone is not enough to prove misplaced ownership**.

## 4. Method for Building a "Data-Read Map"

Before choosing `Move Method`, do not look only at class names. Examine **one specific behavior**, tracing the data flow from inputs to outputs.

### Step 1 — Identify the Decision or Output

For example: "Compute the pre-discount merchandise subtotal of an order."

Avoid overly broad descriptions like "process order," since an orchestrating service can encompass completely different steps.

### Step 2 — List Data and Sources

| Data Read | Source | Role in Calculation |
| --- | --- | --- |
| List of line items | `Order` | Set of elements to sum |
| Quantity per line | `OrderLine` | Multiplier |
| Unit price per line | `OrderLine` | Value multiplied |
| Discount rate | Promotion policy | **Not needed** for *pre-discount* subtotal |
| Shipping fee | Shipping policy | **Not needed** for merchandise subtotal |
| HTTP request and database | Interface/infrastructure layer | **Not needed** for pure calculation |

This table prevents **scope creep in responsibility**: moving the summation into `Order` does not mean discounts and shipping fees must move there too.

### Step 3 — Identify Who Holds Invariants

For example, invariants `OrderLine.quantity > 0` and `unitPriceVnd >= 0` can be enforced when creating a line item. The summation only needs to consume valid values and handle overflow per contract.

### Step 4 — Examine Reasons to Change

- If a single line's total calculation changes, is `OrderLine` a logical place?
- If summing order lines is needed, is `Order` the subject with sufficient data?
- If a promotional campaign changes, should `Order` or a policy change?
- If API response labels change, should `Order` or a presenter change?

This is how you compare **data read** against **business knowledge ownership**.

### Step 5 — Search for Counterevidence

A subtotal calculation might depend on **live prices** fetched from a pricing service, transaction exchange rates, or tax allocation rules. If so, the whole calculation is no longer a pure query over `OrderLine` alone. It may need to split:

- Values snapshotted on each line at confirmation time.
- Pricing lookup or valuation policy.
- Summation behavior over a complete, self-contained snapshot.

**Do not move code solely because Order has many getters.**

## 5. Before Refactoring Example: Service Deeply Reading Order Data

Suppose an order-quoting application has the following **illustrative** rules:

- Merchandise subtotal = sum of `unit price × quantity` across all lines.
- Active GOLD customers receive a 10% discount on merchandise subtotal, rounded down to VND.
- STANDARD shipping fee is 30,000 VND, waived when the **post-discount** subtotal is at least 500,000 VND.
- EXPRESS shipping fee is a flat 60,000 VND, never waived by threshold.
- Payable amount = merchandise subtotal − discount + shipping fee.
- Monetary inputs are non-negative and quantities are positive.

These values are for lesson purposes only. Real systems must clarify when prices are locked, what discounts apply to, taxes, fees, and rounding rules.

### 5.1. Data Model

Example using Java 17:

```java
import java.util.List;
import java.util.Objects;

enum ShippingMode {
    STANDARD, EXPRESS
}

enum Tier {
    BASIC, GOLD
}

record Customer(boolean active, Tier tier) {
    Customer {
        Objects.requireNonNull(tier, "tier");
    }
}

record OrderLine(String sku, long unitPriceVnd, int quantity) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("Blank SKU");
        }
        if (unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}

final class Order {
    private final List<OrderLine> lines;
    private final ShippingMode shippingMode;

    Order(List<OrderLine> lines, ShippingMode shippingMode) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty order");
        }
        this.lines = List.copyOf(lines);
        this.shippingMode =
            Objects.requireNonNull(shippingMode, "shippingMode");
    }

    List<OrderLine> lines() {
        return lines;
    }

    ShippingMode shippingMode() {
        return shippingMode;
    }
}
```

In this snippet, `Order` **owns the list of line items**, yet lacks a method to compute subtotal. `List.copyOf` creates a collection snapshot unmodifiable through the list API; `OrderLine` is a record holding only immutable types or primitives, so individual lines also cannot be mutated after creation. This is an illustrative choice to avoid mutable aliasing while discussing behavioral ownership.

### 5.2. Behavior Currently Living in the Service

```java
final class CheckoutQuoteService {
    long subtotalVnd(Order order) {
        long subtotal = 0L;
        for (OrderLine line : order.lines()) {
            long lineTotal = Math.multiplyExact(
                line.unitPriceVnd(), (long) line.quantity()
            );
            subtotal = Math.addExact(subtotal, lineTotal);
        }
        return subtotal;
    }
}
```

This method:

- Reads no internal state of `CheckoutQuoteService`.
- Reads only `Order.lines()` and `OrderLine` data.
- Needs no `Customer`, discount policy, shipping fee, or HTTP.
- Computes a value describing **`Order`'s own contents**.

This is a clear candidate for considering moving the behavior into **Order and OrderLine**. Still, the conclusion must be checked against call sites: in a real system, are line prices always finalized or fetched from a price catalog?

### 5.3. Data-Read Map Before Refactoring

```mermaid
flowchart LR
    A["CheckoutQuoteService.subtotalVnd"] -->|"gets list"| B["Order.lines"]
    A -->|"reads unit price"| C["OrderLine.unitPriceVnd"]
    A -->|"reads quantity"| D["OrderLine.quantity"]
    A -->|"computes sum"| E["subtotalVnd"]
```

There is no checkout-specific rule in the summation. The class hosting the behavior mismatches its actual data and responsibility.

## 6. After Refactoring: Moving the Calculation to the Right Data Owners

We can move single-line calculation to `OrderLine` and order-wide summation to `Order`.

### 6.1. Behavior of an Order Line

```java
record OrderLine(String sku, long unitPriceVnd, int quantity) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("Blank SKU");
        }
        if (unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }

    long totalVnd() {
        return Math.multiplyExact(unitPriceVnd, (long) quantity);
    }
}
```

`OrderLine.totalVnd()` uses only the line item's own data. If unit-price representation or quantity validation changes, the place to inspect is obvious.

### 6.2. Behavior of an Order

```java
final class Order {
    private final List<OrderLine> lines;
    private final ShippingMode shippingMode;

    Order(List<OrderLine> lines, ShippingMode shippingMode) {
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty order");
        }
        this.lines = List.copyOf(lines);
        this.shippingMode =
            Objects.requireNonNull(shippingMode, "shippingMode");
    }

    long subtotalVnd() {
        long subtotal = 0L;
        for (OrderLine line : lines) {
            subtotal = Math.addExact(subtotal, line.totalVnd());
        }
        return subtotal;
    }

    ShippingMode shippingMode() {
        return shippingMode;
    }
}
```

**These are replacement versions of `OrderLine` and `Order` from Section 5, not duplicate declarations in the same file.** When applying this in a codebase, update existing definitions incrementally and run tests; never declare two same-named classes in the same package.

After the change:

- `OrderLine` owns the calculation from **line unit price and quantity**.
- `Order` owns summing **the lines belonging to the order**.
- `CheckoutQuoteService` can call `order.subtotalVnd()` instead of digging into line-item structure.
- Overflow checks `Math.multiplyExact` and `Math.addExact` are preserved; arithmetic behavior is not silently changed.
- If a caller needs line details for display, a read-only projection can still make sense. **There is no need to delete every getter just for "absolute encapsulation."**

### 6.3. New Dependency Flow

```mermaid
flowchart LR
    A["CheckoutQuoteService"] -->|"calls subtotalVnd()"| B["Order"]
    B -->|"sums totalVnd()"| C["OrderLine"]
    C -->|"uses internal data"| D["unitPriceVnd + quantity"]
```

The improvement is not merely **fewer getters**. Readers seeking to understand **an order's merchandise subtotal** can now look directly at the concept's owner.

## 7. Do Not Move All Quoting Behavior into Order

After moving `subtotalVnd()`, decisions spanning **multiple objects or policies** remain.

A promotional program may change with marketing schedules. Shipping fees may vary by carrier, region, or effective date. Those decisions do not become **intrinsic invariants of Order** just because they read the subtotal.

### 7.1. Promotional Policy Has Its Own Owner

```java
import java.util.Objects;

final class LoyaltyDiscountPolicy {
    long discountVnd(Customer customer, long subtotalVnd) {
        Objects.requireNonNull(customer, "customer");
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return customer.active() && customer.tier() == Tier.GOLD
            ? subtotalVnd / 10L
            : 0L;
    }
}
```

This method reads `Customer` data and a subtotal. Yet if the discount is a **business program with its own lifecycle**, `LoyaltyDiscountPolicy` is likely a better owner than `Customer` or `Order`.

Do not conclude from reading `customer.active()` and `customer.tier()` that every promotional check must move into `Customer`. If tier rules change independently of the customer model, moving them can bloat `Customer` or introduce unrelated reasons to change.

### 7.2. Shipping Fee Policy Has Its Own Owner

```java
import java.util.Objects;

final class ShippingFeePolicy {
    long feeVnd(ShippingMode mode, long discountedSubtotalVnd) {
        Objects.requireNonNull(mode, "mode");
        if (discountedSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (mode == ShippingMode.EXPRESS) {
            return 60_000L;
        }
        return discountedSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

Here `ShippingFeePolicy` owns **how fees are computed**, while `Order` only knows the selected shipping mode. If the system grows to support multiple delivery zones, weights, carriers, or policy effective dates, the policy can hold its own data and contract.

### 7.3. Application Service Coordinates Only

```java
import java.util.Objects;

record PriceQuote(
    long subtotalVnd,
    long discountVnd,
    long shippingFeeVnd,
    long payableVnd
) {}

final class CheckoutQuoteService {
    private final LoyaltyDiscountPolicy discountPolicy;
    private final ShippingFeePolicy shippingFeePolicy;

    CheckoutQuoteService(
        LoyaltyDiscountPolicy discountPolicy,
        ShippingFeePolicy shippingFeePolicy
    ) {
        this.discountPolicy =
            Objects.requireNonNull(discountPolicy, "discountPolicy");
        this.shippingFeePolicy =
            Objects.requireNonNull(shippingFeePolicy, "shippingFeePolicy");
    }

    PriceQuote quote(Order order, Customer customer) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(customer, "customer");

        long subtotalVnd = order.subtotalVnd();
        long discountVnd =
            discountPolicy.discountVnd(customer, subtotalVnd);
        long discountedSubtotalVnd =
            Math.subtractExact(subtotalVnd, discountVnd);

        long shippingFeeVnd = shippingFeePolicy.feeVnd(
            order.shippingMode(),
            discountedSubtotalVnd
        );

        long payableVnd =
            Math.addExact(discountedSubtotalVnd, shippingFeeVnd);

        return new PriceQuote(
            subtotalVnd, discountVnd, shippingFeeVnd, payableVnd
        );
    }
}
```

This is the **post-refactoring** design for the example, with the types from Sections 5–7 placed in appropriate files within the same package. `CheckoutQuoteService` still reads `order.shippingMode()`, doing so to **coordinate policies and build a quote**, not to compute Order's internal invariants directly.

**This is an important boundary:**

- `OrderLine` knows a single line's calculation.
- `Order` knows how to sum its lines.
- `LoyaltyDiscountPolicy` knows discount eligibility.
- `ShippingFeePolicy` knows how fees are calculated.
- `CheckoutQuoteService` knows the **coordination sequence** and return structure.

No principle says a service may never call an entity getter. Look at **what the getter is read for**, rather than merely counting them.

## 8. Verifying with Tests: Results and Invariants Remain Correct

When relocating behavior, the goal of refactoring is to **preserve confirmed behavior**, not silently alter discount or fee policies.

### 8.1. Decision Table for the Example

| Scenario | Merchandise Subtotal | Discount | Shipping Fee | Payable |
| --- | ---: | ---: | ---: | ---: |
| BASIC customer, STANDARD: 2 × 120,000 + 50,000 VND | 290,000 VND | 0 VND | 30,000 VND | 320,000 VND |
| Active GOLD customer, same STANDARD order | 290,000 VND | 29,000 VND | 30,000 VND | 291,000 VND |
| Inactive GOLD customer, same STANDARD order | 290,000 VND | 0 VND | 30,000 VND | 320,000 VND |
| BASIC customer, EXPRESS: 900,000 VND | 900,000 VND | 0 VND | 60,000 VND | 960,000 VND |
| Active GOLD customer, STANDARD: 555,555 VND | 555,555 VND | 55,555 VND | 0 VND | 500,000 VND |

The last case illustrates the free-shipping threshold **after discount**, rounded down to whole VND via integer division.

### 8.2. Testing the Calculation Owner

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderSubtotalTest {
    @Test
    void sumsItsOwnLines() {
        Order order = new Order(
            List.of(
                new OrderLine("BOOK", 120_000L, 2),
                new OrderLine("PEN", 50_000L, 1)
            ),
            ShippingMode.STANDARD
        );

        assertEquals(290_000L, order.subtotalVnd());
    }

    @Test
    void rejectsInvalidOrderLine() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine("BOOK", -1L, 1)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new OrderLine("BOOK", 1_000L, 0)
        );
    }

    @Test
    void rejectsOverflowRatherThanWrapping() {
        Order order = new Order(
            List.of(
                new OrderLine("BIG", Long.MAX_VALUE, 1),
                new OrderLine("EXTRA", 1L, 1)
            ),
            ShippingMode.STANDARD
        );

        assertThrows(ArithmeticException.class, order::subtotalVnd);
    }
}
```

These tests protect the calculation **owned by Order and OrderLine**. They do not replace full quoting use-case tests.

### 8.3. Testing the Orchestration Flow After Moving Behavior

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutQuoteServiceTest {
    private final CheckoutQuoteService service =
        new CheckoutQuoteService(
            new LoyaltyDiscountPolicy(),
            new ShippingFeePolicy()
        );

    private Order order(
            ShippingMode mode,
            OrderLine... lines
    ) {
        return new Order(List.of(lines), mode);
    }

    @Test
    void goldCustomerReceivesDiscountButStillPaysShipping() {
        Order order = order(
            ShippingMode.STANDARD,
            new OrderLine("BOOK", 120_000L, 2),
            new OrderLine("PEN", 50_000L, 1)
        );

        PriceQuote quote = service.quote(
            order, new Customer(true, Tier.GOLD)
        );

        assertEquals(290_000L, quote.subtotalVnd());
        assertEquals(29_000L, quote.discountVnd());
        assertEquals(30_000L, quote.shippingFeeVnd());
        assertEquals(291_000L, quote.payableVnd());
    }

    @Test
    void standardShippingBecomesFreeAtDiscountedBoundary() {
        Order order = order(
            ShippingMode.STANDARD,
            new OrderLine("BOOK", 555_555L, 1)
        );

        PriceQuote quote = service.quote(
            order, new Customer(true, Tier.GOLD)
        );

        assertEquals(55_555L, quote.discountVnd());
        assertEquals(0L, quote.shippingFeeVnd());
        assertEquals(500_000L, quote.payableVnd());
    }

    @Test
    void expressShippingUsesItsOwnPolicy() {
        Order order = order(
            ShippingMode.EXPRESS,
            new OrderLine("BOOK", 900_000L, 1)
        );

        PriceQuote quote = service.quote(
            order, new Customer(true, Tier.BASIC)
        );

        assertEquals(60_000L, quote.shippingFeeVnd());
        assertEquals(960_000L, quote.payableVnd());
    }

    @Test
    void inactiveGoldCustomerDoesNotReceiveDiscount() {
        Order order = order(
            ShippingMode.STANDARD,
            new OrderLine("BOOK", 290_000L, 1)
        );

        PriceQuote quote = service.quote(
            order, new Customer(false, Tier.GOLD)
        );

        assertEquals(0L, quote.discountVnd());
        assertEquals(320_000L, quote.payableVnd());
    }
}
```

**What the tests prove:** the example scenarios compute correctly according to the spec and the new responsibility split. **What the tests do not yet prove:** that all callers of the old method were migrated, external APIs remain compatible, real transactions still work, or time-effective pricing flows behave properly.

Never report "tests ran and passed" if you only **wrote test code**. In real projects, execute the existing test suite and inspect the results.

### 8.4. At What Levels to Test After Move Method?

A meaningful test split:

- **OrderLineTest:** single-line rules and invalid-input handling.
- **OrderTest:** order-wide calculations, collections, overflow.
- **LoyaltyDiscountPolicyTest:** membership conditions and discount math.
- **ShippingFeePolicyTest:** free-shipping thresholds, delivery modes, and inputs.
- **CheckoutQuoteServiceTest:** orchestration order and combined quote results.
- **Integration/contract tests as needed:** APIs, persistence, locked historical data, interactions with external services.

You do not need to repeat every combination in every layer. Nor should you test only `Order.subtotalVnd()` and ignore discount and shipping integration in the use case.

## 9. Tell, Don't Ask — Helpful, Not a Ban on Getters

The **"Tell, Don't Ask"** principle suggests asking an object to perform **an action fitting its responsibility** instead of pulling out all its state and driving it externally.

Poor example if callers can mutate arbitrarily:

```java
if (order.status() == OrderStatus.CREATED) {
    order.setStatus(OrderStatus.PAID);
}
```

A named API guarding the transition clearly:

```java
order.markPaid();
```

In the second approach, if `Order` owns its lifecycle, it checks `status == CREATED` before transitioning to `PAID`.

**However, there are three important boundaries:**

1. **Reading for display** is not automatically Feature Envy. A mapper turning `Order` into JSON or an invoice label legitimately needs getters.
2. **Reading to make a cross-object decision** can belong to a policy. If a decision requires `Customer`, `Order`, exchange rates, limits, and external data sources, do not shove everything into one entity.
3. **Actions involving external systems** should not move into an entity merely because they read many entity fields. Sending HTTP requests, publishing events, writing to a database, and managing transactions generally belong to application services/adapters or appropriate owners.

The question is **right boundaries**, not "getters are always evil."

## 10. Deep Data Access May Be an Interface Issue, Not Method Placement

Observe:

```java
String zone = order.customer()
    .address()
    .shippingZone()
    .code();
```

There are at least three interpretations:

**Case A — Wrong ownership.** A method computing an address rule lives on Order while depending only on `Address`. The behavior may belong to `Address` or `ShippingZone`.

**Case B — Data crossing layers.** An application service needs the zone to request a quote from a shipping gateway. Moving the whole behavior into `Order` would expose the entity to infrastructure. Passing a `ShippingAddress` or `ShippingZone` value object to the policy/gateway may be cleaner.

**Case C — Legitimate mapper.** An adapter translating data into an external contract needs structural access for serialization; deep reading can be acceptable when mapper responsibility is clear.

### Do Not Merely Shorten Call Chains

A change like:

```java
order.getShippingZoneCode();
```

may make callers look cleaner, yet if `Order` simply forwards to `Customer.address.shippingZone.code`, you have just added a **Middle Man**. If it is an intentional public facade, it may make sense; otherwise, reconsider what data type should be passed as input to the behavior.

**The goal is reducing coupling to unnecessary internal structure**, not always reducing the number of dots on a Java line.

## 11. Which Class Owns a Cross-Object Policy?

Suppose there is a rule:

> Active GOLD customers get 10% off merchandise subtotal, subject to active campaign validity and campaign budget limits.

This rule may require:

- `Customer.active` and `Customer.tier`.
- Subtotal already calculated by Order.
- `Promotion` or campaign with active time windows.
- Budget/usage managed by a service or transaction.
- Rounding policies and discount stacking order.

If you blindly follow getter counts and move `discountVnd()` into `Customer`, the customer entity might have to know `Order`, `PromotionRepository`, `Clock`, or `BudgetService`. This increases coupling and reasons for Customer to change.

A **domain policy/service** can hold clearer responsibility:

```java
final class PromotionEligibilityPolicy {
    boolean qualifies(
            Customer customer,
            long orderSubtotalVnd,
            CampaignTerms terms
    ) {
        // Evaluate facts already supplied by caller.
        // Should not query databases or external systems directly
        // if intended as a pure rule.
        throw new UnsupportedOperationException("Structural example");
    }
}
```

This is a **signature example** illustrating ownership; `CampaignTerms` is treated as a value object with its own contract, not detailed here.

**Placing a policy in the right layer does not mean every policy needs an interface, factory, or registry.** A named concrete class with minimal dependencies and its own tests is often enough. Add Strategy only when real variants or boundaries exist.

## 12. Signs That You Should Not Move Method

| Situation | Why Reading External Data May Be Right | What to Check |
| --- | --- | --- |
| **Presenter/mapper** reads many getters | Its job is transforming data for API, UI, or reports | Is it sneaking in business rules beyond presentation? |
| **Application service** calls many entities/policies | Responsible for orchestrating the use case | Is it recomputing internal invariants instead of calling owners? |
| **Domain policy** requires wide data | Cross-object rule not owned by any single entity | Are business boundaries and policy ownership clear? |
| **Read-only analytics** aggregates sources | Intended for cross-entity reading and analysis | Is it mutating state or overwriting historical figures? |
| **Adapter/gateway** maps DTOs | Must read data to invoke external protocols | Is there reverse coupling from domain to external SDKs/schemas? |
| **Query service / CQRS read model** | Read model optimized for queries or projections | Is the read model mistaken for the write source of truth? |
| **Migration/serialization** | Must read legacy data per format contracts | Will moving methods break schema or compatibility? |
| **Algorithm comparing two objects** | Decision cannot naturally live solely on one side | Is there a clear pure policy/comparator? |

**A class with many getters is not automatically a Data Class needing refactoring.** DTOs and read models may consist mostly of data because that is their contract. Do not push business logic into transport-layer DTOs if doing so creates bad dependencies.

## 13. What Can Break When Relocating Behavior?

Even a seemingly simple Move Method carries risks.

### 13.1. Arithmetic Behavior and Exceptions

If pre-refactor code used `Math.multiplyExact`, post-refactor code must preserve overflow checking unless requirements explicitly change. Replacing it with `unitPrice * quantity` can cause silent overflow.

Similarly, if `null` checks or data errors were handled previously, keep the **validation order and exception types per contract**. Moving validation into constructors can turn calculation-time errors into construction-time errors—sometimes better, yet **not behaviorally equivalent**.

### 13.2. Timing of Data Retrieval

If the original calculation fetched **live prices from a price service**, while post-Move Method uses prices stored on `OrderLine`, results can diverge. Clarify whether the business needs **locked prices at order placement** or fresh prices at quote time.

An immutable snapshot keeps calculations consistent **within the snapshot's scope**, yet does not replace transactions or concurrent update handling.

### 13.3. Order of Side Effects

A method executing:

1. Check authorization.
2. Read Order status.
3. Reserve inventory.
4. Record payment.
5. Send email.

cannot automatically be moved wholesale into `Order` simply because it reads many Order fields. Moving it can alter **transaction boundaries**, failures, retries, or idempotency.

Pure behavior over internal data can move into the entity; external service orchestration must stay with the proper owner.

### 13.4. Inverted Layer Dependencies

A domain entity directly calling `HttpShippingGateway` or `JpaRepository` couples domain to infrastructure. If a method needs those dependencies, consider splitting into:

- A pure entity query, e.g., `order.subtotalVnd()`.
- A policy consuming validated inputs.
- An application service orchestrating I/O.

### 13.5. APIs and Serialization

If the old method is a public API used by external callers, moving it can be a **breaking change**. Keep an adapter/deprecated method during migration, then remove it per versioning policy.

Classes or methods invoked via reflection, DI, serializers, plugins, or frameworks may not appear in static usage searches. Verify actual activation paths before deleting old methods.

## 14. Reading Data and Mutating Data Are Two Different Levels of Responsibility

A service may **read** from Order to compute fees without being allowed to **write** Order status arbitrarily.

Example of what callers should not do:

```java
order.setStatus(OrderStatus.SHIPPED);
```

if shipping rules belong to Order's lifecycle. A method like `order.markShipped()` can guard the transition:

```java
enum OrderStatus {
    CREATED, PAID, SHIPPED
}

final class OrderLifecycle {
    private OrderStatus status = OrderStatus.CREATED;

    void markPaid() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException("Cannot mark paid");
        }
        status = OrderStatus.PAID;
    }

    void markShipped() {
        if (status != OrderStatus.PAID) {
            throw new IllegalStateException("Cannot ship before payment");
        }
        status = OrderStatus.SHIPPED;
    }

    OrderStatus status() {
        return status;
    }
}
```

This code is a **minimal state machine** and does not reflect refunds, cancellations, or partial shipments. Fixing write permissions should be separated from moving subtotal calculations to verify each change cleanly.

### Ownership Does Not Live in One Class Alone

In multi-process systems, state-change authority may belong across:

- **Aggregate** protecting internal invariants.
- **Application service** orchestrating permissions, transactions, and infrastructure calls.
- **Database** enforcing constraints and preventing lost updates.
- **Authoritative service** arbitrating data across services.
- **Events/projections** reflecting confirmed state only, without mutating primary truth.

**Move Method does not replace transactions, locks, optimistic versioning, or idempotency.**

## 15. From Data-Read Map to Move Method Proposal

A line of reasoning reviewers can inspect:

### Suspicion

> "`CheckoutQuoteService.subtotalVnd()` uses no service state; it only reads `Order` line items and sums them. I suspect this calculation belongs on `Order`/`OrderLine` rather than the checkout service."

### Evidence from Code

- Calculation can be performed entirely from data already inside `Order`.
- Requires no HTTP, database, payment gateway, or promotional campaign configuration.
- Component data has clear invariants.
- Other callers may need subtotal without instantiating the checkout service.
- Tests protect results and overflow.

### Counterevidence to Seek

- Does subtotal require querying live prices or exchange rates?
- Are there price versions or effective-date summation rules?
- Do external callers depend on the old API?
- Are there caching/performance requirements making repeated summation unsuitable?
- Could modifying `Order` increase coupling to other layers?

### Proposal

Move multiplication to `OrderLine.totalVnd()`, summation to `Order.subtotalVnd()`, and keep discount/fee coordination in the service and policies.

### Stopping Criteria

- Calculation has one clear owner.
- Callers become clearer using the new API.
- Relevant regression and contract tests pass.
- No misplaced policies or I/O appear inside entities.
- No meaningless forwarding helpers are added.

## 16. Evidence from Code, Tests, History, and Metrics

Data-read comparison is truly persuasive only when combining multiple forms of evidence.

### 16.1. Evidence from Source Code and Callers

Examine **all call sites of the suspect method**, not just its hosting class:

1. Does the method read **its own fields** or mostly fetch another object's getters?
2. Do those getters belong to **one object/aggregate** or multiple bounded contexts?
3. Is the behavior a **pure query**, **business decision**, or **I/O orchestration**?
4. Do caller data or other policies affect the output?
5. Are object invariants checked by callers before mutating state?
6. Is the rule duplicated across other consumers?
7. Does moving the behavior create inverted layer dependencies or circular dependencies?
8. Are there dynamic call paths via DI, serialization, reflection, or public APIs?

**Note:** reading getters is not always evidence of misplaced responsibility. A policy calculation **intentionally** accepts data from value objects and holds no fields of its own to avoid mutable state.

### 16.2. Evidence from Tests

Tests should protect:

- Before-and-after results for valid inputs.
- Arithmetic boundaries, nulls, invalid quantities, and overflow.
- Price source definitions and lock timestamps.
- Cases where multiple policies interact in sequence.
- Side effects and errors in the application service if refactoring touches workflow.
- Caller and API compatibility when signatures change.

If the refactor solely moves subtotal calculation into Order, avoid simultaneously changing shipping thresholds or GOLD conditions—those are **independent business changes**.

### 16.3. Change History

Reading commits/PRs or bugs can reveal:

- Did changing Order structure force edits to external calculators?
- Were there bugs caused by two places summing differently?
- Which team/feature owns discount rules, and which components change alongside them?
- Was there an architectural decision keeping a policy outside entities due to cross-domain dependencies?
- Was a calculation placed outside due to ORM, performance, or integration constraints?
- Which external consumers are guaranteed support on the old API?

History can lack detail due to squashing, file copies, or untested code. Do not infer **Shotgun Surgery** simply because one commit touched multiple files: updating API, UI, and tests together can be completely reasonable.

### 16.4. Metrics to Find Candidates, Not Auto-Pick Owners

| Signal / Metric | Hint | Limitation |
| --- | --- | --- |
| Foreign class field/getter access count | Method may "envy" external data | Policies, presenters, and mappers legitimately read external data |
| Foreign/internal reference ratio | Starting point to pick methods to inspect | Does not measure **business meaning** of accesses |
| Getter chain depth | Coupling to another object's structure | DTOs/adapters may need deep reads per contract |
| Duplicated formula count | May lack a shared owner | Similar formulas can belong to different policies |
| Cyclomatic/cognitive complexity | Hard-to-understand, branch-heavy logic | Does not prove the method is in the wrong class |
| Co-change history of method and data | Suggests shared reason to change | Co-change is skewed by commit habits and repo layout |
| Number of callers touched by changes | Possible Shotgun Surgery | Multi-layer contract updates can be valid |
| Number of fixtures/objects needed in tests | Suggests wide data inputs | Cross-object use-case tests naturally need complex fixtures |
| New dependencies after Move Method | Signals coupling shift | Fewer dependencies are insufficient if ownership remains wrong |

There is no fixed threshold like "5 getters read ⇒ must Move Method." **Quantify to locate; qualify to conclude.**

## 17. Choosing Refactoring Techniques by Root Cause

| Verified Root Cause | Appropriate Technique | What Not to Do |
| --- | --- | --- |
| Calculation belongs to one object's data | **Move Method** | Pull I/O and external policies into the object |
| Complex expression hidden inside a service | **Extract Method / Decompose Conditional** | Create helpers without clear domain names |
| Multiple fields form a concept with invariants | **Extract Class / Value Object** | Bundle accidentally co-occurring fields |
| Policy uses data from multiple entities | **Extract Policy / Domain Service** | Force policy into an entity just for reading its getters |
| Entity lets callers assign state directly | **Remove Setting Method / domain transition** | Rename setters without protecting invariants |
| Controller reads data and decides business rules | **Move Method/Policy**, keep controller orchestrating | Push entire request handling into domain |
| Same decision written in multiple places | Centralize **same rule** at true owner | Merge independent rules due to identical syntax |
| Getter chain serves presentation only | Keep mapper or use suitable projection | Force entity to know JSON, UI, or external schemas |
| Valid behavior despite reading multiple objects | **Keep as is**, clarify dependencies and tests | Refactor merely to reduce dots |
| Multiple algorithm variants with own lifecycles | Consider **Strategy/Polymorphism** | Build hierarchies for non-existent variants |

### Move Method Does Not Mean Deleting the Source Class at All Costs

A `CheckoutQuoteService` can remain very valuable after moving line summation into Order: it organizes policy calls and produces a use-case result. Relocating one behavior clarifies responsibility and **does not require deleting orchestrating classes**.

### When Does Move Field Make Sense?

If a field is consistently used alongside another object's behavior group, consider **Move Field**. However, check data lifecycle and identity. Do not move current exchange rates into `Order` just because `Order` needs them during quoting: exchange rates have their own owner and effective times.

## 18. Step-by-Step Verification Workflow

A safe sequence can include:

1. **Isolate one specific behavior.** State its output, contract, and affected callers.
2. **Draw a data-read map.** Note data sources, access frequency, calculation sites, and change sites.
3. **Identify proposed owner.** Use invariants, business boundaries, and reasons to change—not getter counts.
4. **Look for counterevidence.** Read callers, dependent policies, API compatibility, and implementation constraints.
5. **Add characterization tests.** Capture existing behavior, including boundaries, errors, and exceptions.
6. **Move the smallest piece of behavior.** E.g., single-line math to OrderLine, subtotal to Order; keep policies outside.
7. **Migrate callers carefully.** Check what uses the old API and whether temporary adapters are needed.
8. **Run tests and runtime verification.** Matching impact scope: unit, integration, transaction, serialization, compatibility.
9. **Re-read the architecture.** Does domain have fewer external dependencies? Did you create Middle Man, Large Class, or Long Parameter List?
10. **Stop at the right time.** When behavior is easy to locate, contracts are clear, and further moves yield insufficient benefit.

### Decision Flow

```mermaid
flowchart TD
    A["Method reads much data from another object"] --> B{"Is it an intrinsic decision/invariant of one object?"}
    B -->|"Yes"| C["Consider Move Method near data owner"]
    B -->|"No"| D{"Does the rule need multiple entities/policies?"}
    D -->|"Yes"| E["Keep/create policy or domain service"]
    D -->|"No"| F{"Is it mapping, query, or orchestration?"}
    F -->|"Yes"| G["Keep in adapter / presenter / application service"]
    F -->|"Unclear"| H["Read callers, history, tests, contracts"]
    H --> B
    C --> I["Verify API, behavior, invariants, dependencies"]
    E --> I
    G --> I
    I --> J{"Correct behavior and clearer responsibility?"}
    J -->|"Yes"| K["Stop; document risks and extension points"]
    J -->|"No"| L["Re-examine owner, adjust, or revert"]
```

This is a **diagnostic framework**, not a rule for automatically moving methods by AST or data-access ratios.

## 19. When Should Behavior Stay Where It Is?

There are cases where a method reads substantial external data yet sits with its rightful responsibility.

**Data formatting:** a presenter reads `Order` and `Customer` to build a page model or API payload. Moving it into `Order` forces domain to know localization, JSON, or UI.

**Summary reporting:** a query service reads multiple aggregates to build a dashboard; that is a cross-object task belonging to no single aggregate.

**Cross-object policies:** evaluating credit eligibility may require customer data, debt balances, current limits, and risk-management rules. Do not move everything into `Customer` and create database dependencies.

**Data compatibility:** an adapter preserving a legacy API may read many getters and reformat fields, yet it serves a valuable integration contract.

**Comparison algorithms:** diffing two data versions, comparing two objects, or determining transitions can belong to an independent comparator/policy.

**Measured performance:** a calculation reading a projection rather than hydrating a full domain graph can be an intentional choice for data-heavy queries. Do not sacrifice performance or layering boundaries solely to make code "more object-oriented."

The common thread is a **verified, explainable reason to exist**.

## 20. Common Mistakes

1. **"Reading many getters is definitely Feature Envy."** Policies, mappers, and adapters legitimately read wide external data.
2. **"A method must live in the class whose fields it reads most."** Ownership rests on invariants, boundaries, and reasons to change.
3. **"Tell, Don't Ask means getters are forbidden."** Queries and projections need to read data; what to avoid is callers enforcing another object's invariants.
4. **"Move Method always makes code shorter."** It can bloat entities or increase coupling if placed wrongly.
5. **"Fee calculation must go into Order because it needs subtotal."** Fees can be separate policies depending on many other inputs.
6. **"To reduce dots, add forwarding methods on every class."** This can create Middle Man, hiding coupling rather than removing it.
7. **"Every Data Class is wrong."** DTOs, serialization models, and read projections can legitimately hold mostly data per their contract.
8. **"Move the method and tweak the pricing formula at the same time."** Behavior-preserving refactoring must stay separate from business changes.
9. **"Tests for the new method pass, so all callers moved safely."** APIs, integration, and dynamic call paths must be checked.
10. **"Identical formulas guarantee shared policy."** Two independent rules can share thresholds by coincidence.
11. **"Reading lots of data means we should bundle all fields into a giant class."** A huge mutable context can spawn Data Clumps or Primitive Obsession.
12. **"Move Method solves concurrency automatically."** Write authority, transactions, and versioning are separate responsibilities.
13. **"Push all logic into entities for a rich domain model."** Entities should not depend on HTTP, databases, or external SDKs needlessly.
14. **"Few historical changes means the method is in the right place."** It could just be rarely touched code or a stable contract; history is only one form of evidence.
15. **"Lower LOC and fewer getters mean success."** Success is **discoverable behavior, clear ownership, reliable tests, and safer changes**.

## 21. Applied Exercises

### Scenario A — Service Summing an Order

```java
long subtotalVnd(Order order) {
    long total = 0L;
    for (OrderLine line : order.lines()) {
        total = Math.addExact(
            total,
            Math.multiplyExact(line.unitPriceVnd(), (long) line.quantity())
        );
    }
    return total;
}
```

Questions:

1. Whose data does this method read?
2. How do the invariants of `OrderLine` and `Order` relate?
3. Should multiplication move into `OrderLine` and addition into `Order`?
4. If unit prices come from a time-dependent pricing service, how should the proposal change?
5. What tests are needed to protect overflow, invalid inputs, and price effective times?

**Hint:** sufficient, pure internal data favors Move Method; external policy dependencies may call for extracting a policy.

### Scenario B — Controller Checking and Mutating Status Directly

```java
if (order.status() == OrderStatus.CREATED) {
    order.setStatus(OrderStatus.PAID);
}
```

Questions:

1. Who owns the state-transition condition?
2. If a batch job also updates order status, what could be missed?
3. Which invariants should `markPaid()` verify?
4. Who is responsible for verifying that payment actually succeeded?
5. Which tests check valid transitions, invalid transitions, and repeated calls?

### Scenario C — Presenter Reading Multiple Getters

```java
String label(Order order, Customer customer) {
    return customer.tier() + " / "
        + order.shippingMode() + " / "
        + order.subtotalVnd();
}
```

Questions:

1. Reading two objects' data—is it definitely misplaced?
2. If this is a UI label, should it live in domain or presenter?
3. If formatting depends on locale/currency, which owner fits?
4. Is any business condition mixed into the formatting operation?

**Hint:** this may be valid mapping/presentation; do not move the function into Order just because it calls `order.subtotalVnd()`.

### Scenario D — Pricing Policy Needing Multiple Sources

A `PromotionService` reads `Customer.tier`, `Order.subtotalVnd`, active campaign, and used quota from the database.

Questions:

1. Which part can be queries on individual entities/value objects?
2. Which part is a cross-object policy?
3. Which part requires an application service and transaction to control I/O?
4. If everything moved into Customer, what new dependencies would appear?
5. How can pricing and quota be tested against a clear snapshot/contract version?

### Scenario E — Long Getter Chain

```java
String region = order.customer()
    .address()
    .shippingRegion()
    .code();
```

Questions:

1. Should you add `order.getShippingRegionCode()` just to remove dots?
2. If this is a mapper for a shipping API, why might the data access be valid?
3. If region rules live inside Address, where should the query live?
4. Is a `ShippingRegion` value object or parameter object needed instead of `String`?
5. What evidence shows callers are coupled to volatile internal structure?

### Synthesis Exercise — Data-Read and Ownership Dossier

Pick a method with multiple calls to other objects and fill out the table:

| Item | Evidence to Record |
| --- | --- |
| Behavior to diagnose | Method name, output, and side effects |
| Hosting class | Primary class responsibility, callers |
| Data read | Fields/getters, owner, effective timing of values |
| Data written | Who has write permission and related invariants |
| Business rule | Single entity, multiple entities, or orchestration layer? |
| Counterevidence | Mapper, adapter, policy, external contract, performance? |
| History | Commits/PRs/bugs showing reasons to change |
| Tests | Boundaries, errors, policy, integration, compatibility |
| Action | Move Method, Extract Policy, keep as is, or need more evidence |
| Risks | Wrong-layer coupling, behavior drift, broken API, recomputing finalized data |
| Stopping criteria | Clear owner, equivalent behavior, passing tests, no overengineering |

Conclude with one choice—**MOVE METHOD / EXTRACT POLICY / KEEP AS IS / NEED MORE EVIDENCE**—backed by two or three concrete reasons. **Keep as is** is a valid conclusion if the behavior clearly fulfills a mapper, policy, or application service role.

## Key Takeaway

**Comparing data read against behavioral ownership is a technique for locating true responsibility, not a getter-counting exercise.** When a method only computes from and protects internal rules of another object, consider **Move Method** toward the rightful owner. When decisions span multiple entities, policies, or infrastructure, consider **policies, domain services, adapters, or application services** rather than forcing everything into one entity. Inspect callers, map data reads, and verify invariants, tests, history, and metrics before refactoring. The ultimate goal is **one meaningful decision owner, correct behavior, and safer changes**—not eliminating all external data access.
