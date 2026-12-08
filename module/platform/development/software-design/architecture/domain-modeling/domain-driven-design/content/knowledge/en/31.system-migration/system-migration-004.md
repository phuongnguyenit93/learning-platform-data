# Extracting Value Objects and Domain Behavior Step by Step

When introducing Domain-Driven Design (DDD) into an existing system, it is not necessary to rewrite the entire application. A legacy system may be storing data with primitive types and holding business rules inside large services, controllers, or stored procedures. Those rules are still serving users and may have accumulated many edge cases over the years.

The challenge is improving the model without disrupting running behavior. A practical approach is incremental migration: choose a small business concept, protect current behavior with tests, extract Value Objects, and then migrate each rule and caller to the new domain model. Each step needs clear boundaries, verifiability, and independent deployability.

In DDD, the scope of migration should align with the overall strategy: identify the subdomain and bounded context owning the concept, understand relationships with other contexts via a context map, and only then choose tactical models such as Entity, Value Object, Aggregate, Repository, and Domain Event. Extracting a class from legacy code only makes sense when its name and rules belong to the right business model.

This lesson focuses on **extracting Value Objects and domain behavior step by step**. The running example uses an order workflow: initially the system uses `String`, `BigDecimal`, and procedural functions; then `Money`, `Quantity`, `OrderLine`, and `Order` behavior gradually emerge. The goal is to keep the system operational throughout migration while clarifying business language and invariants.

## After This Lesson

You will be able to:

- Identify primitive obsession and business rules scattered in legacy code.
- Choose a small scope to migrate without rewriting an entire module.
- Use characterization tests to capture current behavior before refactoring.
- Extract immutable Value Objects with validation and value-based equality.
- Migrate APIs/callers incrementally using adapters and compatibility seams.
- Move behavior together with invariants into the appropriate Entity or Aggregate.
- Distinguish behaviors of Entities, Value Objects, Domain Services, and Application Services.
- Migrate data using expand-and-contract and avoid unsafe dual writes.
- Roll out in waves, observe outcomes, and have a rollback plan.
- Know when to stop, keep part of legacy code, or defer abstraction.

## 1. Why Migrate Incrementally?

Legacy code is not just old code. It also contains behaviors users rely on, undocumented integrations, and rules that only surface in real production data. A big rewrite can take months while the legacy system must continue receiving changes and processing transactions.

Incremental migration helps:

- Keep the system running while changing internal structure.
- Detect discrepancies in a small scope before they spread.
- Introduce business language into code one concept at a time.
- Reduce risk when data and APIs are already used by many callers.
- Allow stopping or adjusting after each step.
- Deliver value early without waiting for a massive rewrite to finish.

### The Goal Is Changing the Model While Preserving Behavior

Legacy example:

~~~java
public BigDecimal calculateLineTotal(
    BigDecimal unitPrice,
    int quantity,
    String currency
) {
    if (unitPrice.signum() < 0) {
        throw new IllegalArgumentException("Invalid price");
    }
    if (quantity <= 0) {
        throw new IllegalArgumentException("Invalid quantity");
    }
    return unitPrice.multiply(BigDecimal.valueOf(quantity));
}
~~~

The snippet may run correctly for known cases, yet its semantics are weak:

- `BigDecimal` could be a price, quantity, tax, or another magnitude.
- `String currency` might contain an invalid currency code.
- Precision, scale, and rounding rules are not expressed.
- Each caller might validate price and quantity differently.
- The function only computes; nothing clearly owns the order line's invariants.

The goal is not replacing every primitive with a class. The goal is turning concepts that have distinct rules and meanings into named models with behavior that can protect validity.

## 2. Start by Understanding the Legacy Scope

Before changing code, pick a business flow that can be traced end-to-end. For example: creating an order line, calculating the total, and saving the order.

Gather sufficient information within that scope:

- Entry points: controllers, message consumers, schedulers, or batch jobs.
- Services, helpers, and repositories invoked.
- Related tables, columns, stored procedures, and data.
- Other callers using the same function or fields.
- Known business rules and exception cases.
- External side effects such as events, emails, payments, or updates to other systems.
- Errors and responses that existing callers depend on.

You do not need to map the entire system right away. You need to know enough to avoid changing a shared function without understanding its other callers.

### Pick a Small Seam

A seam is a point in the current structure where the implementation can be swapped while keeping the external contract. Examples:

- A service method with clear inputs/outputs.
- An internal module with only a few callers.
- A repository adapter.
- An API boundary with stable DTOs.
- A command flow that can be routed to a new handler.

Prioritize a scope with:

- Relatively clear business meaning.
- A manageable number of callers.
- Verifiable data.
- Tests that can be written or added.
- Concrete improvement value.

Avoid starting with the largest aggregate, the most heavily integrated module, or code no one understands yet if there is no way to verify behavior.

## 3. Capture Current Behavior with Characterization Tests

When the system lacks complete specifications, characterization tests capture what the code actually does. Such tests may not yet assert that the behavior is business-correct; they record current results so the team has a baseline for comparison while refactoring.

Example:

~~~java
class LegacyOrderCalculatorTest {
    private final LegacyOrderCalculator calculator =
        new LegacyOrderCalculator();

    @Test
    void calculatesLineTotalForPositiveQuantity() {
        BigDecimal total = calculator.calculateLineTotal(
            new BigDecimal("12.50"), 3, "USD"
        );

        assertEquals(new BigDecimal("37.50"), total);
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.calculateLineTotal(
                new BigDecimal("-1.00"), 1, "USD"
            )
        );
    }
}
~~~

Real tests should cover observed cases:

- Zero price, negative price, and prices with many decimal places.
- Zero quantity, negative quantity, and very large quantities.
- Invalid or differing currencies.
- Rounding at boundaries.
- Discounts, taxes, and shipping fees.
- Nulls, empty strings, and non-standard historical data.
- Exceptions currently handled by callers.

### Characterization Tests Differ from Specification Tests

Characterization tests answer: "What does the current code do with this input?". Specification tests answer: "What does the business want the system to do?". If a current test produces a result that domain experts say is wrong, do not accidentally freeze a bug into a new rule.

Record known discrepancies and decide separately: keep compatibility during this refactor, or fix the bug via an approved business change.

### Test Side Effects, Not Just Return Values

For write use cases, capture:

- Which records are created or updated.
- Which events are emitted.
- Call ordering to external services.
- Transaction commit/rollback.
- Responses and error codes.
- Idempotency or retry rules.

A calculation function might return the same total, yet the use case still changes if it emits an event twice or skips an audit record.

## 4. Identify Primitive Obsession

Primitive obsession happens when primitive types such as `String`, `int`, `long`, `BigDecimal`, or `UUID` represent many distinct business concepts while their meanings and rules remain unencapsulated.

Example:

~~~java
void transfer(
    String sourceAccount,
    String targetAccount,
    BigDecimal amount,
    String currency
);
~~~

This signature fails to express:

- Whether `sourceAccount` and `targetAccount` could be swapped by mistake.
- Whether `amount` can be negative or zero.
- Whether `currency` is in the supported set of codes.
- Whether both accounts have the same currency.
- Whether transfers between two accounts of the same owner are allowed.

### When Should a Value Object Be Extracted?

A primitive deserves consideration when:

- It has a clear business name like `Money`, `EmailAddress`, `AccountNumber`, or `Quantity`.
- It has validation or normalization that must be applied consistently.
- It has specific operations or comparison rules.
- Multiple fields must travel together, such as `amount` and `currency`.
- Type confusion could cause significant errors.
- The concept is used in many places with the same semantics.

### Do Not Create a Value Object for Every Primitive

An internal loop counter with no dedicated rules can remain `int`. A `String` used only as a display label does not necessarily need its own class. Extract a Value Object when it clarifies language, validity, or rules.

## 5. Step 1: Extract the First Value Object

Choose a concept with small scope and few dependencies. `Money` is a common example because monetary amounts always carry a currency and arithmetic rules.

### Modeling Money

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        amount = amount.stripTrailingZeros();
    }

    public static Money of(String amount, String currencyCode) {
        return new Money(
            new BigDecimal(amount),
            Currency.getInstance(currencyCode)
        );
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }
        return new Money(
            amount.multiply(BigDecimal.valueOf(quantity)),
            currency
        );
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new CurrencyMismatchException(currency, other.currency);
        }
    }
}
~~~

This is a skeletal example. Precision, scale, rounding modes, value bounds, and whether negative amounts are allowed must be confirmed with the business. Do not assume `stripTrailingZeros` fits every monetary system.

`Money` encapsulates `amount` and `currency` into one concept. Callers cannot accidentally add USD to VND without passing the check.

### Value Objects Should Be Immutable

Value Objects are typically immutable:

- Provide no setters mutating partial state.
- Constructors/factories guarantee a valid instance.
- Transformations return a new instance.
- Equality is based on value rather than identity.
- They can be shared across objects without risking one caller mutating another's data.

In Java, `record` can suit small Value Objects, though records do not automatically enforce all invariants. Compact constructors or factories still need validation and defensive copies for collections if present.

### Value Objects Can Have Behavior

Value Objects are not mere data bags. `Money` can add, subtract, and multiply; `DateRange` can check overlap; `EmailAddress` can normalize and validate format by policy; `Quantity` can add and compare by unit.

Behavior belongs on the concept when rules do not require another Entity's identity or state.

## 6. Step 2: Keep the Old API While Migrating Callers

Once `Money` exists, you do not have to change all callers in a single commit. You can create a compatibility adapter at the existing seam:

~~~java
public class OrderPricing {
    private final NewOrderPricing pricing;

    public BigDecimal calculateLineTotal(
        BigDecimal unitPrice,
        int quantity,
        String currencyCode
    ) {
        Money price = Money.of(unitPrice.toPlainString(), currencyCode);
        return pricing.calculateLineTotal(price, OrderQuantity.of(quantity))
            .amount();
    }
}
~~~

The old contract still accepts primitives; inside, the adapter converts to the new Value Objects. Callers can then be migrated gradually to the new API.

### Rules When Using a Compatibility Adapter

- The adapter only converts data and delegates to the new implementation.
- Do not let both the adapter and implementation hold duplicate copies of business logic.
- Do not maintain two sources of truth for the same state.
- Track which callers still use the old API.
- Set a deadline or condition to remove the adapter.
- Test equivalence between the old and new APIs within the scope of preserved behavior.

### Avoid Ambiguous Overloads

Do not create too many overloads such as:

~~~java
calculate(BigDecimal amount, String currency)
calculate(Money money)
calculate(String amount, String currency)
~~~

if callers find it hard to tell which to use or if old overloads keep getting used indefinitely. Mark old APIs deprecated where appropriate, document the migration path, and monitor usage.

## 7. Step 3: Extract Quantity and Unit-Based Concepts

Quantity is not always an `int`. Some products are sold by kg, liters, meters, or hours. `Quantity` may require units of measure, precision, and valid addition/subtraction.

~~~java
public record Quantity(BigDecimal value, UnitOfMeasure unit) {
    public Quantity {
        Objects.requireNonNull(value);
        Objects.requireNonNull(unit);
        if (value.signum() <= 0) {
            throw new InvalidQuantityException(value);
        }
    }

    public Quantity add(Quantity other) {
        if (!unit.equals(other.unit)) {
            throw new UnitMismatchException(unit, other.unit);
        }
        return new Quantity(value.add(other.value), unit);
    }
}
~~~

This example assumes `Quantity` in an order-line context must be greater than zero. For inventory, an adjustment might allow negative values; in that case, distinguish `RequestedQuantity`, `StockDelta`, or types with appropriate semantics rather than relaxing every `Quantity`.

### Units Are Part of Semantics

Do not add 2 kg and 3 liters just because both are `BigDecimal`. If the domain allows conversion, the conversion needs rules and an explicit factor source. Otherwise, reject the operation.

### Avoid Overly Generic Value Objects

A `NumberValue` class used for every magnitude cannot express the difference between money, quantity, and ratio. Specific names help the compiler and readers catch mistakes earlier.

## 8. Step 4: Convert Primitive Fields in Entities to Value Objects

Suppose the legacy entity is:

~~~java
public class OrderLine {
    private String productId;
    private BigDecimal unitPrice;
    private int quantity;
    private BigDecimal lineTotal;
}
~~~

New model:

~~~java
public final class OrderLine {
    private final ProductId productId;
    private final Money unitPrice;
    private final OrderQuantity quantity;

    public OrderLine(
        ProductId productId,
        Money unitPrice,
        OrderQuantity quantity
    ) {
        this.productId = Objects.requireNonNull(productId);
        this.unitPrice = Objects.requireNonNull(unitPrice);
        this.quantity = Objects.requireNonNull(quantity);
    }

    public Money lineTotal() {
        return unitPrice.multiply(quantity.value());
    }
}
~~~

The example illustrates migration direction; in a real design, `Quantity` needs a clear API for unit types and `Money × Quantity` multiplication must require compatible units. Do not introduce generic multiplication if `Quantity` could be kg, hours, or a unit incompatible with per-product pricing.

### Converting Field by Field

A possible path is:

1. Create `ProductId` and `Money`.
2. Switch new constructors/factories to accept those types.
3. Switch internal methods to use Value Objects.
4. Keep old mappers at boundaries to convert primitives.
5. Migrate callers in batches.
6. Once no old callers remain, remove primitive APIs.

### Do Not Keep Two Fields as Sources of Truth

Avoid storing simultaneously:

~~~java
private BigDecimal totalAmount;
private Money total;
~~~

and updating both manually. They can drift out of sync. If you must keep the old representation for persistence or APIs, derive it from the Value Object in the mapper/adapter instead of storing two independent states.

## 9. Step 5: Determine Where Invariants Belong

Value Objects protect the validity of the value itself. Entities/Aggregates protect rules depending on identity, lifecycle, or relationships among multiple objects.

Examples:

| Rule | Appropriate home |
| --- | --- |
| Currency code must be supported | `Money`/`Currency` value type or policy factory. |
| Quantity must be greater than zero on order line | `Quantity` by semantics or `OrderLine`. |
| Cancelled order cannot be confirmed | `Order` aggregate. |
| Total reserved quantity cannot exceed stock | `Inventory` aggregate/authoritative context. |
| Actor is authorized to confirm order | Application authorization policy/security boundary. |
| Emit event after transaction commit | Application/infrastructure via outbox. |

### Do Not Stuff Every Validation into Value Objects

`Money` cannot know on its own whether a customer has sufficient credit limit. `EmailAddress` cannot decide whether someone has permission to access an account. Value Objects protect intrinsic rules of the value; rules involving multiple objects or external policies belong elsewhere.

### Invariants Must Be Protected on Every Write Path

If an aggregate can only be validly constructed via a factory yet an ORM or mapper can load invalid data, appropriate reconstitution/validation mechanisms are needed. If other batch jobs or services write to the database, database constraints or integration boundaries are needed to protect data. Converting a class to Value Objects alone does not fix all write paths.

## 10. Step 6: Extract Domain Behavior from Procedural Services

Legacy services often contain code that reads fields, checks status, and updates directly:

~~~java
public void confirmOrder(String orderId) {
    OrderRow row = repository.find(orderId);
    if (!"ACCEPTED".equals(row.getStatus())) {
        throw new IllegalStateException("Cannot confirm");
    }
    if (row.getLineCount() == 0) {
        throw new IllegalStateException("Empty order");
    }
    row.setStatus("CONFIRMED");
    row.setConfirmedAt(Instant.now());
    repository.update(row);
}
~~~

Confirmation rules live in the service and operate directly on the persistence row. This can be migrated step by step:

1. Confirm order confirmation invariants with domain experts.
2. Create an `Order` domain model with explicit state.
3. Move status and line checks into the `confirm` method.
4. Pass timestamp as a parameter for easier testing.
5. Record a Domain Event when behavior succeeds.
6. Application handler orchestrates load, authorization, and save.

### New Behavior in the Aggregate

~~~java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;
    private Instant confirmedAt;
    private final List<DomainEvent> domainEvents = new ArrayList<>();

    public void confirm(Instant now) {
        if (status != OrderStatus.ACCEPTED) {
            throw new OrderCannotBeConfirmedException(id, status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmedException(id);
        }

        status = OrderStatus.CONFIRMED;
        confirmedAt = Objects.requireNonNull(now);
        domainEvents.add(new OrderConfirmed(id, now));
    }

    public List<DomainEvent> pullDomainEvents() {
        List<DomainEvent> pending = List.copyOf(domainEvents);
        domainEvents.clear();
        return pending;
    }
}
~~~

The example omits constructor and collection policies for brevity. The Aggregate holds state and decides whether transitioning from `ACCEPTED` to `CONFIRMED` is allowed. Callers may not assign `status` directly to bypass rules.

### Application Service Still Has a Role

After moving behavior into the domain:

~~~java
@Service
public class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;
    private final Clock clock;

    @Transactional
    public void handle(ConfirmOrder command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        accessPolicy.ensureCanConfirm(command.actorId(), order);
        order.confirm(clock.instant());
        orders.save(order);
    }
}
~~~

The Application Service does not disappear. It continues to orchestrate the use case, transaction, authorization, and persistence. The domain model owns business decisions inside the aggregate.

## 11. Step 7: Distinguish Entity, Value Object, and Domain Service

During refactoring, you may encounter rules where placement is unclear.

### Entity

An Entity has identity and a lifecycle. Behavior depending on the object's identity or state generally belongs to the entity/aggregate.

Examples: `Order.confirm()`, `Subscription.cancel()`, `Account.debit()`.

### Value Object

A Value Object is defined by its value and is usually immutable. Operations and intrinsic validation belong on the value type.

Examples: `Money.add()`, `DateRange.overlaps()`, `Quantity.convertTo()` when conversion rules belong to that concept.

### Domain Service

A Domain Service fits when a business rule does not naturally belong to a single Entity or Value Object, yet is still domain logic. For example, calculating shipping fees from multiple independent factors or a complex allocation policy.

~~~java
public final class ShippingFeePolicy {
    public Money calculate(
        DeliveryAddress destination,
        Weight totalWeight,
        ShippingMethod method
    ) {
        // Business rules for calculating shipping fee.
    }
}
~~~

Do not turn every function from an old service into a Domain Service. If the logic coordinates repositories, transactions, HTTP, or message brokers, that is an application/infrastructure responsibility.

### Use Questions to Decide

- Does the rule belong to the essence of a value? → Value Object.
- Does the rule depend on the identity/lifecycle/state of an entity? → Entity/Aggregate.
- Is it a domain rule combining multiple objects without naturally belonging to one? → Domain Service.
- Does the rule only orchestrate a use case? → Application Service.
- Does the rule talk to a database or external system? → Infrastructure adapter.

## 12. Step 8: Create an Anti-Corruption Layer at Legacy Boundaries

During migration, the new model may need to communicate with legacy APIs or databases. Do not allow legacy data types and names to leak into the new domain model.

An Anti-Corruption Layer (ACL) translates between the two models:

~~~java
public final class LegacyOrderAdapter {
    private final LegacyOrderGateway legacyGateway;

    public OrderSnapshot load(OrderId id) {
        LegacyOrderRecord record = legacyGateway.find(id.value());

        return new OrderSnapshot(
            new OrderId(record.orderCode()),
            mapStatus(record.statusCode()),
            mapLines(record.lines()),
            Instant.parse(record.createdAt())
        );
    }

    private OrderStatus mapStatus(String code) {
        return switch (code) {
            case "A" -> OrderStatus.ACCEPTED;
            case "C" -> OrderStatus.CONFIRMED;
            case "X" -> OrderStatus.CANCELLED;
            default -> throw new UnknownLegacyOrderStatus(code);
        };
    }
}
~~~

Illustrative mapping example. Unrecognized status codes should be detected explicitly, not silently defaulted to a status that could cause business errors.

ACL helps:

- The new domain model use the language of the new bounded context.
- Legacy schema changes stay isolated in the adapter.
- The old data source can be replaced later with minimal domain impact.
- Historical data mapping and errors have a clear place to be handled.

### Do Not Turn the ACL into a Second Domain Model

The adapter should translate representations and handle contract differences. Rules like whether an order can be confirmed should not live inside mapping status `"A"` to `ACCEPTED`. That rule belongs to the aggregate.

## 13. Step 9: Migrate Data Using Expand-and-Contract

When Value Objects or a new domain model change how data is stored, do not change schema and code simultaneously if multiple application versions are running.

Expand-and-contract splits migration into compatible steps.

### Expand

- Add new columns/tables or structures so old code continues working.
- Deploy readers capable of reading new and old representations under a clear policy.
- Prepare historical data backfill.
- Identify the authoritative source during transition.

### Migrate

- Backfill legacy data into the new representation.
- Run in checkpointed batches.
- Compare old and new data.
- Track failing or unconvertible records.
- Migrate callers incrementally to the new API/model.

### Contract

- Confirm no callers use the old representation.
- Stop writing/reading old columns.
- Drop old columns/tables/adapters in a separate deployment.
- Clean up compatibility code after the rollback window expires.

~~~mermaid
flowchart LR
    A[Expand schema]
    B[Deploy compatible code]
    C[Backfill and verify]
    D[Move callers]
    E[Stop legacy usage]
    F[Contract old schema]
    A --> B --> C --> D --> E --> F
~~~

### Avoid Uncontrolled Dual Writes

If a request writes both the old column and the new column via two independent operations, one can succeed while the other fails. Diverged data will be hard to fix.

If writing two representations is unavoidable during transition, use a single transaction protecting both when in the same database, or a synchronization mechanism with idempotency/reconciliation across different resources. Better yet, establish a single authoritative source and treat the other representation as a rebuildable projection.

### Backfill Must Be Safe to Re-Run

Backfill should:

- Have keys/checkpoints tracking processed positions.
- Have batch sizes and load limits.
- Be re-runnable without duplicating data.
- Record unconvertible records.
- Have before/after counts for reconciliation.
- Never overwrite newer changes from the running application.

## 14. Step 10: Migrate Callers in Waves

Once Value Objects and domain behavior exist, migrate callers by risk level.

Example:

1. Migrate an internal command handler.
2. Migrate an API adapter.
3. Migrate a batch job.
4. Migrate message consumers.
5. Migrate reports or query projections.
6. Remove compatibility adapters once usage reaches zero.

### Branch by Abstraction

Branch by Abstraction introduces a stable interface first, then swaps the implementation behind it:

~~~java
public interface OrderConfirmation {
    void confirm(OrderId orderId, UserId actorId);
}
~~~

The old implementation can invoke the procedural service; the new implementation loads the aggregate and invokes domain behavior. Callers depend only on the interface. Once the new implementation is verified, switch the binding to it and remove old code.

### Feature Flags

Feature flags can enable the new path for a group of tenants or a small percentage of traffic. Ensure both paths do not execute the same command for the same request. Flags should select one implementation, not run both implementations in parallel and let both write.

### Do Not Keep Two Implementations Forever

Compatibility code has costs: a larger test matrix, two implementations that can drift, and the team needing to understand both. Each adapter/flag needs an owner, exit criteria, and a removal plan.

## 15. Comparing Old and New Results

In some scopes, old and new logic can run on the same inputs to compare results while allowing only one implementation to produce side effects.

Example:

- Legacy calculator computes total.
- New domain model computes total.
- Tests or shadow computation compare results.
- Only the selected implementation writes to the database or emits events.

### Shadow Mode Does Not Mean Full Dual Execution

Do not let both paths submit payments, reserve stock, or send emails. If shadowing is needed, the secondary implementation must be pure or blocked from writing/causing external effects.

### Discrepancies Must Be Classified

- Discrepancies from known legacy bugs.
- Discrepancies from new business-approved rules.
- Discrepancies from rounding/precision.
- Discrepancies from non-standard historical data.
- Discrepancies from ordering or concurrency.
- Discrepancies from timezone, locale, or currency.

Do not automatically alter new outputs to match legacy if legacy is wrong. Distinguish the goal of "preserving behavior" from "fixing business rules".

## 16. End-to-End Example: Moving Order Lines to Value Objects and Behavior

### Initial State

~~~java
public class LegacyOrderService {
    public BigDecimal lineTotal(
        BigDecimal price,
        int quantity
    ) {
        if (price.signum() < 0 || quantity <= 0) {
            throw new IllegalArgumentException();
        }
        return price.multiply(BigDecimal.valueOf(quantity));
    }

    public void confirm(LegacyOrderRow row) {
        if (!"ACCEPTED".equals(row.getStatus())) {
            throw new IllegalStateException();
        }
        row.setStatus("CONFIRMED");
        repository.update(row);
    }
}
~~~

### Phase A: Protect Behavior

- Write characterization tests for `lineTotal` and `confirm`.
- Record current rounding, status codes, and exceptions.
- Check callers of `LegacyOrderService`.
- Pick one use case to migrate first.

### Phase B: Extract Value Objects

~~~java
public record UnitPrice(Money value) {
    public UnitPrice {
        Objects.requireNonNull(value);
        if (value.amount().signum() < 0) {
            throw new InvalidUnitPriceException(value);
        }
    }
}

public record OrderQuantity(int value) {
    public OrderQuantity {
        if (value <= 0) {
            throw new InvalidOrderQuantityException(value);
        }
    }

    public static OrderQuantity of(int value) {
        return new OrderQuantity(value);
    }
}
~~~

Specific types express semantics: `UnitPrice` is not just any `Money`; `OrderQuantity` differs from an arbitrary counter. If `Quantity` has a unit of measure, use an appropriate model instead of `int`.

### Phase C: Move Calculations

~~~java
public final class OrderLine {
    private final ProductId productId;
    private final UnitPrice unitPrice;
    private final OrderQuantity quantity;

    public Money subtotal() {
        return unitPrice.value().multiply(quantity.value());
    }
}
~~~

The `subtotal` calculation now lives with the order line concept. If tax, discounts, or rounding have distinct rules, put them into appropriate policies/value objects rather than cramming everything into one formula.

### Phase D: Move Confirmation Behavior

~~~java
public void confirm(Instant now) {
    if (status != OrderStatus.ACCEPTED) {
        throw new OrderCannotBeConfirmedException(id, status);
    }
    if (lines.isEmpty()) {
        throw new EmptyOrderCannotBeConfirmedException(id);
    }
    status = OrderStatus.CONFIRMED;
    confirmedAt = now;
    recordEvent(new OrderConfirmed(id, now));
}
~~~

The application handler loads `Order`, checks authorization, calls `confirm`, saves the aggregate, and writes outbox. The persistence mapper converts the status enum to the old code if the schema cannot change immediately.

### Phase E: Migrate Callers and Schema

- New callers use `OrderQuantity`, `UnitPrice`, and `Money`.
- Old APIs continue accepting primitives via adapters.
- Backfill currency and pricing data per confirmed policy.
- Monitor usage of old APIs.
- Once all callers have migrated, remove old adapters and schema in the contract phase.

## 17. Rollout, Observability, and Rollback

A migration wave needs a deployment plan:

### Before Rollout

- Domain and characterization tests all pass.
- Integration tests exist for persistence mapping.
- Backfill data and reconciliation reports exist.
- Feature flags/traffic cohorts are defined.
- Dashboards exist for errors, latency, and business metrics.
- There is a way to disable the new implementation or switch back to the old adapter.

### During Rollout

- Shift a small group of callers/tenants.
- Monitor exceptions, validation rejections, and transaction conflicts.
- Compare old/new outputs if shadow computation is active.
- Monitor unmappable record counts.
- Monitor events, outbox, and external effects.
- Halt expansion if discrepancies exceed defined thresholds.

### After Rollout

- Confirm business metrics and data correctness.
- Migrate remaining callers according to plan.
- Keep the rollback window long enough.
- Remove old flags/adapters once safe.
- Update documentation and ownership of the new model.

### Code Rollback Does Not Automatically Roll Back Data

If new code has written new representations or emitted new events, reverting to the old binary may fail to read that data. Therefore:

- Keep schemas compatible during transition.
- Do not write a new format that old code cannot understand before rollout completes.
- Have a forward-fix or data repair plan.
- Define clear conditions for application rollback and data rollback.
- Do not delete old data before the rollback window ends.

## 18. Common Pitfalls

- **Rewriting an entire module at once:** large scope, hard to tell which change caused a regression.
- **Creating Value Objects without semantics:** merely wrapping `BigDecimal`/`String` without adding validation, equality, or useful behavior.
- **Extracting too many tiny classes:** makes the model hard to follow without expressing business rules.
- **Skipping characterization tests:** refactoring may accidentally alter rounding, errors, or side effects.
- **Freezing legacy bugs as specifications:** keeping wrong outcomes without a business decision.
- **Putting every validation into Value Objects:** rules spanning multiple entities or authorization get misplaced.
- **Letting domain call repositories/HTTP:** the domain model becomes coupled to infrastructure.
- **Keeping logic in both old services and new aggregates:** two decision sources can drift apart.
- **Storing primitives and Value Objects simultaneously as two sources of truth:** data can get out of sync.
- **Migrating all callers in one batch:** hard to roll back and hard to isolate failure scope.
- **Dual writes without transactions or reconciliation:** old/new representations can diverge.
- **Non-idempotent backfill:** re-running creates duplicate records or overwrites new data.
- **Shadow mode still allowing side effects:** two implementations may both charge payment or reserve stock.
- **Feature flags without removal dates:** the system maintains two code paths indefinitely.
- **Rolling back binaries without considering schemas/events:** old versions may fail to read new data.
- **Not measuring callers still using old APIs:** adapters never get removed.

## 19. Process for Extracting Value Objects and Behavior

For a legacy concept, proceed in order:

1. **Choose scope:** identify the use case, callers, and related data.
2. **Understand language:** ask domain experts for names, meanings, units, and rules.
3. **Capture behavior:** write characterization tests and specification tests for confirmed rules.
4. **Find primitive obsession:** identify which primitives represent concepts with semantics.
5. **Create Value Objects:** constructors/factories protect intrinsic invariants, value equality, and immutability.
6. **Keep compatibility seams:** convert primitives in adapters without duplicating business implementations.
7. **Migrate fields and callers:** in batches, with tests and usage monitoring.
8. **Find Entity/Aggregate-level invariants:** move state and relationship rules into domain behavior.
9. **Keep orchestration in Application Services:** transactions, authorization, and repositories stay at the right boundary.
10. **Isolate legacy:** use mappers/ACL to translate representations and data errors.
11. **Migrate data:** expand, backfill, verify, move callers, then contract.
12. **Controlled rollout:** feature flags/cohorts, metrics, pure shadowing, and rollback plan.
13. **Clean up compatibility:** remove adapters, fields, and old code paths when no callers remain.
14. **Re-evaluate:** confirm the new model makes language and invariants clearer.

## Review Checklist

- [ ] Selected a small seam, understanding callers and impact within scope.
- [ ] Characterization tests exist for key legacy behaviors.
- [ ] New business rules are confirmed with domain experts.
- [ ] Value Objects represent concepts with clear semantics.
- [ ] Value Objects are immutable, validated, and use value-based equality.
- [ ] Units of measure, currency, precision, and rounding are defined.
- [ ] No wrapper classes created without modeling value.
- [ ] Intrinsic invariants live in Value Objects; state invariants live in Entities/Aggregates.
- [ ] Application Services continue orchestrating use cases and transactions.
- [ ] Compatibility adapters only translate, without duplicating business logic.
- [ ] No two fields/implementations serve simultaneously as sources of truth.
- [ ] Legacy models are isolated behind mappers or an Anti-Corruption Layer.
- [ ] Data backfill has checkpoints, idempotency, and reconciliation.
- [ ] No dual writes across resources without safety guarantees.
- [ ] Callers migrate in waves and old usage is tracked.
- [ ] Shadow mode does not trigger side effects twice.
- [ ] Rollout has metrics, feature flags, and a rollback plan.
- [ ] New schemas/events remain compatible with running versions during transition.
- [ ] Compatibility code has removal criteria and timelines.

## Conclusion

Extracting Value Objects and domain behavior is a process of improving the model step by step. Start by understanding a small business flow and capturing current behavior with tests. Then build Value Objects with clear semantics, validation, and equality; migrate callers through adapters; move invariants and state behavior into Entities/Aggregates; and keep transactions and orchestration in Application Services. When data or APIs must change, use expand-and-contract, re-runnable backfills, phased rollouts, and outcome observability. This lets the DDD model emerge from a running system, reduces rewrite risk, and allows the team to verify each change before retiring legacy paths.
