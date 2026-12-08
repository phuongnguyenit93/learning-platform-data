# Combining Database Constraints with Model Rules

## Why Protect Invariants in Both the Model and the Database?

In Domain-Driven Design (DDD), an **invariant** is a business condition that must always hold at the boundaries defined by the model. For example, a confirmed order must have at least one order line; order quantity must be greater than 0; inventory must not be negative; order numbers must be unique within the scope defined by the business.

Invariants must be protected wherever there is sufficient information and ownership to decide validity. The domain model expresses business meaning and rules. The database protects the integrity of persisted data, even when multiple processes write concurrently, when another write path bypasses the domain model, or when the application fails partway through.

If you validate only in Java, two concurrent requests can both read valid state and write results that break the rule. If you rely solely on database constraints, users may encounter cryptic technical errors, and complex context-dependent rules risk being pushed into triggers or hard-to-maintain SQL.

Therefore, two layers of defense must work together:

- **Domain model:** expresses rules in ubiquitous business language, validates before mutating state, and returns meaningful outcomes.
- **Database constraints and transactions:** ensure persisted data satisfies conditions expressible at the storage layer while controlling concurrent modifications.

After this lesson, learners will be able to:

- Distinguish business invariants from data integrity constraints.
- Decide which rules belong in entities/aggregates and which should be reinforced with database constraints.
- Use `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and transactions for their intended purposes.
- Understand why pre-write checks are insufficient to prevent all race conditions.
- Choose optimistic locking, pessimistic locking, or atomic updates based on business characteristics.
- Translate constraint violations into appropriate responses without masking data errors.

## Business Invariants and Database Constraints

### What is a business invariant?

A business invariant describes a condition the business requires to hold true. It typically relates to state, behavior, and relationships among domain concepts.

Examples:

- An order may be placed only when it has at least one order line.
- A placed order must not arbitrarily change its locked-in unit prices.
- An account must not spend beyond its approved overdraft limit.
- A room must not have overlapping reservations according to policy.
- A customer may have only one primary profile within a given identity scope.

An invariant may depend on a single object, one aggregate, multiple aggregates, or a multi-step process. Its scope determines how to protect it.

### What is a data integrity constraint?

A database constraint is a condition checked by the database management system during write operations. Common types include:

| Constraint | Condition protected | Example |
|---|---|---|
| `NOT NULL` | Column must have a value | `order_id` must not be null |
| `CHECK` | Value satisfies a predicate | `quantity > 0` |
| `UNIQUE` | No duplicate key or column combination | Order number unique within tenant |
| `PRIMARY KEY` | Unique and non-null record identifier | `order.id` |
| `FOREIGN KEY` | Reference points to an existing record | Order line must belong to a saved order |
| Transaction | A group of changes commits or rolls back together | Saving order and order lines atomically |

Constraints protect integrity at the data layer. They do not fully express business rationale or user-facing guidance. For example, `CHECK (available_quantity >= 0)` prevents negative inventory, yet does not explain order prioritization policies, reserved stock, or out-of-stock handling.

### Two complementary layers of defense

| Question | Domain model | Database |
|---|---|---|
| What does the rule mean? | Expressed directly in domain language | Expresses checkable storage conditions |
| When is it checked? | Before or during state-mutating behavior | On write/commit depending on constraint and DBMS |
| Protects against concurrent writers? | Requires an appropriate concurrency mechanism | Constraints, locks, and transactions act as the final guard |
| Feedback to business? | Can produce clear domain errors or results | Typically returns technical errors requiring translation |
| Best-suited scope | Rules tied to state, meaning, and domain behavior | Uniqueness, referential integrity, value domains, and data predicates |

Not every invariant can be expressed as a simple constraint. A rule such as "a customer may buy at most three items from category A per month while in tier B" may depend on multiple datasets, time windows, and policies. The domain model or domain service defines the rule's meaning; transactions, locks, or data design enforce it appropriately.

## Placing Invariants in the Right Boundary

### Intrinsic invariants of Value Objects

Value Objects enforce the validity of their constituent values. Examples:

- `Money` requires a valid amount and currency.
- `Quantity` requires compatible numeric quantity and unit of measure.
- `DateRange` requires start date not after end date per domain rules.

These conditions should be checked when creating the value object. Invalid values should never enter an aggregate only to be caught at a distant persistence step.

### Invariants of Entities and Aggregates

An Entity protects rules tied to its own lifecycle. An Aggregate Root protects invariants that must remain consistent across the entire aggregate.

For example, `Order` can protect conditions such as:

- Only draft orders may add or remove order lines.
- A placed order must contain at least one order line.
- Order lines must have valid quantities and locked prices.
- A placed order must not change prices according to current catalog updates.

Behaviors such as `addLine()`, `removeLine()`, and `place()` should reside on `Order` or responsible domain objects. The Application Service invokes those behaviors rather than mutating individual internal fields directly to construct new state.

### Cross-aggregate coordination rules

A rule may involve multiple aggregates. For example, placing an order requires checking the customer and reserving inventory. Avoid automatically merging `Customer`, `Order`, and `Inventory` into one aggregate just to get a single large transaction.

Determine:

- Which conditions must hold immediately when one aggregate changes?
- Which conditions can be handled via a multi-step process?
- Are temporary states or eventual consistency acceptable?
- When a step fails, which compensating action is needed?

If an invariant truly must hold atomically across multiple pieces of data, design an appropriate enforcement mechanism: a transaction over an aligned storage boundary, constraints, locks, reservations, or a different data model. Never claim a rule is protected merely because multiple repositories were called in the same method.

## Choosing the Right Constraints

### NOT NULL: mandatory data

Use `NOT NULL` when a column must hold a value for every valid record. For instance, an order line must always belong to an order and have a quantity.

Note: `CHECK (quantity > 0)` does not replace `NOT NULL`. In SQL, a `CHECK` expression typically does not reject `NULL` because `UNKNOWN` is not treated as `FALSE`. If a column is mandatory, declare both:

```sql
quantity NUMERIC(18, 3) NOT NULL CHECK (quantity > 0)
```

### CHECK: restricting value domains

Use `CHECK` for conditions evaluable on a single row or an expression supported by the database:

```sql
CREATE TABLE inventory (
    product_id UUID PRIMARY KEY,
    available_quantity NUMERIC(18, 3) NOT NULL
        CHECK (available_quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_line (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    line_number INTEGER NOT NULL CHECK (line_number > 0),
    quantity NUMERIC(18, 3) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    currency CHAR(3) NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT uq_order_line_number
        UNIQUE (order_id, line_number)
);
```

This example uses `UUID` types and syntax common in PostgreSQL. Data types, syntax, and constraint capabilities vary across database systems. `CHECK` on `order_line` protects simple per-line conditions. It cannot enforce rules like "a placed order must have at least one line," because that rule relates the `orders` row's status to the set of child rows.

### UNIQUE: protecting uniqueness under contention

Suppose the system requires normalized emails to be unique within a tenant. In the domain layer, the application can pre-check to return a friendly message. However, two concurrent requests can both pre-check and both observe that the email does not exist yet.

```sql
CREATE TABLE customer_account (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    normalized_email VARCHAR(320) NOT NULL,
    CONSTRAINT uq_customer_email_per_tenant
        UNIQUE (tenant_id, normalized_email)
);
```

A unique constraint is the final mechanism preventing two transactions from creating duplicate records. Pre-insert checks improve user experience, yet do not replace constraints. When a constraint is violated, the application must recognize the specific constraint and translate it into a domain result or use-case error, such as `EmailAlreadyRegistered`.

### FOREIGN KEY: protecting references

A foreign key guarantees that the referenced record exists within that database's scope. For example, an order line cannot reference a non-existent order.

However, not every aggregate reference needs a physical foreign key. If two bounded contexts have independent data stores, ID references can be verified through integration contracts or synchronization workflows rather than cross-database FKs. Avoid creating tight storage coupling between contexts solely for a convenient foreign key.

## Transactions: Protecting an Atomic Group of Changes

Transactions group write operations into a single commit or rollback unit. For instance, when saving an order, the `orders` record and its `order_line` records must be persisted together. If a line is invalid or a write fails, the transaction must roll back so no half-written order remains.

```java
@Transactional
public OrderId placeOrder(PlaceOrderCommand command) {
    Order order = orderFactory.createDraft(command);
    order.place();
    orderRepository.save(order);
    return order.id();
}
```

This example assumes the repository persists the `Order` aggregate along with its lines in the same transaction. `@Transactional` is Spring's annotation; actual transaction boundaries also depend on configuration, propagation, exception types, and repository implementation. If you need to publish a message after saving, do not assume a broker call and a DB transaction are automatically atomic together; consider the Transactional Outbox.

### Transactions do not automatically protect all invariants

A transaction guarantees atomicity of operations within it, yet the outcome depends on isolation levels, query types, and locking mechanisms. Two transactions can still read the same stale value and both write based on it. Nor does a large transaction automatically make cross-aggregate business rules safe.

Distinguish:

- **Atomicity:** all changes in the transaction commit or roll back together.
- **Consistency:** the transaction moves data from one valid state to another according to enforced constraints and rules.
- **Isolation:** concurrent transactions observe and affect each other according to the chosen isolation level.
- **Durability:** committed changes persist durably as guaranteed by the DBMS.

ACID describes transaction properties. It does not replace designing invariants, isolation, locking, and error handling.

## Concurrency: Why Pre-Write Checks Can Fail

### Race conditions when reserving or decrementing stock

Suppose a product has 5 items in stock. Two concurrent requests each order 4 items:

1. Transaction A reads stock as 5 and sees enough inventory.
2. Transaction B also reads stock as 5 and sees enough inventory.
3. A subtracts 4, leaving 1.
4. B also subtracts 4 based on its previously read value.

Without write protection, stock can turn negative or one update can be overwritten. Checking `available >= requested` in Java before writing is insufficient, because both requests can pass the check before either writes.

This is a **check-then-act** race condition. The check must be bound to an atomic update operation or protected by an appropriate concurrency mechanism.

### Conditional updates in a single statement

For a simple reservation, you can use a conditional update statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :requested,
    version = version + 1
WHERE product_id = :product_id
  AND :requested > 0
  AND available_quantity >= :requested;
```

The application checks the number of updated rows:

- One row updated: reservation succeeded.
- Zero rows updated: product does not exist, quantity is invalid, or stock is insufficient; an extra query may be needed to distinguish cases.

The condition and decrement reside in the same statement. The DBMS executes the update with row-level concurrency control, preventing two requests from both consuming the initial stock as if the other did not exist. Run within a transaction and handle the update count explicitly.

`CHECK (available_quantity >= 0)` remains valuable as a final guard. The conditional atomic update enforces the reservation's concurrency rule; `CHECK` prevents any write path from storing negative stock.

### Optimistic locking

**Optimistic locking** fits when conflicts are relatively infrequent and the system prefers detecting concurrent edits rather than locking records throughout read-modify cycles.

A persistence entity can include a version field:

```java
@Entity
public class InventoryRecord {
    @Id
    private UUID productId;

    @Column(nullable = false)
    private BigDecimal availableQuantity;

    @Version
    private long version;
}
```

With JPA, `@Version` makes the update statement verify the version that was read. If another transaction updated the record, the current transaction's update matches zero versions and the ORM reports an optimistic locking failure. The application must roll back the transaction, reload the fresh state, and decide whether to retry or return a business conflict error.

Do not retry indefinitely. Retries are safe only when the action can be re-executed without creating duplicate side effects and when attempts are bounded. For operations involving payments or messaging, use idempotency and corresponding coordination mechanisms.

### Pessimistic locking

**Pessimistic locking** locks records or data ranges so competing transactions wait or fail on conflicting access. In SQL, a query like `SELECT ... FOR UPDATE` can lock selected rows until the transaction ends, depending on the DBMS.

This approach can fit high-contention data or when multiple dependent steps must be executed against the same state after reading. However, holding locks long reduces throughput, increases wait times, and risks deadlocks. Keep transactions short, acquire resources in a consistent order, and handle timeouts/deadlocks.

### Choosing a concurrency strategy

| Strategy | Best suited when | Costs and considerations |
|---|---|---|
| Optimistic locking | Low-to-moderate contention; conflicts can be detected and retried | Must handle version conflicts and bounded retries |
| Pessimistic locking | High contention or a data region needs serialization | Holding locks long reduces concurrency |
| Conditional atomic update | A rule can be expressed in a single update statement | Must check affected row counts and map outcomes |
| Unique/Check constraint | Uniqueness or value domains must hold across all write paths | DB errors must be translated into appropriate errors |
| Serializable transaction | A rule spanning multiple rows needs strong isolation | Can raise serialization failures requiring retries |

No single strategy fits every case. Choose based on contention frequency, data criticality, retry cost, latency requirements, and DBMS capabilities.

## Combining Domain Model and Database Constraints in One Flow

Consider an example of placing an order with lines and reserving inventory.

### In the Domain Model

`OrderLine` validates positive quantity and valid price upon creation. `Order` enforces that only draft orders can add lines and only orders with lines can be placed. These checks ensure callers receive clear domain errors before persistence.

```java
public record OrderLine(Quantity quantity, Money unitPrice) {
    public OrderLine {
        Objects.requireNonNull(quantity, "quantity");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (quantity.isZeroOrNegative()) {
            throw new InvalidOrderQuantity();
        }
        if (unitPrice.isNegative()) {
            throw new InvalidUnitPrice();
        }
    }
}

public final class Order {
    private OrderStatus status = OrderStatus.DRAFT;
    private final List<OrderLine> lines = new ArrayList<>();

    public void addLine(OrderLine line) {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeChanged();
        }
        lines.add(Objects.requireNonNull(line));
    }

    public void place() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBePlaced();
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBePlaced();
        }
        status = OrderStatus.PLACED;
    }
}
```

The error types and `Quantity`/`Money` in this snippet are illustrative. The goal is showing that rules live in the domain model and callers cannot assign arbitrary states directly.

### In the Database

The database can reinforce simple conditions:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('DRAFT', 'PLACED', 'CANCELLED'))
);

CREATE TABLE order_line (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    quantity NUMERIC(18, 3) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    currency CHAR(3) NOT NULL
);
```

The schema enforces allowed status values, requires each line to belong to an existing order, requires positive quantities, and forbids negative unit prices. The rule "a placed order must have at least one line" remains protected in `Order.place()` and the transaction persisting the aggregate. If direct DB write paths exist, evaluate triggers, stored procedures, or write-path redesign; never assume the two constraints above verify the presence of at least one order line.

### When a constraint is violated

Even when the domain model validates, constraints can still be violated due to contention, legacy data, migrations, admin tasks, or another writer. When that happens:

1. The transaction must roll back if the error leaves it invalid.
2. The persistence adapter identifies the error type and specific constraint if the DBMS provides that metadata.
3. The application layer maps it to a use-case error or appropriate outcome, such as `EmailAlreadyRegistered`, `InsufficientStock`, or `ConcurrentModification`.
4. Log enough context for investigation without leaking sensitive data details.
5. Do not catch all integrity errors and return a single generic message; foreign key, unique, and check violations have distinct causes.

Stable constraint names and structured error mapping help the application distinguish root causes. Avoid parsing raw database error message strings when the driver provides SQL state codes or structured constraint names.

## When to Use Constraints vs. Domain Rules

| Rule type | Primary protection | Additional protection |
|---|---|---|
| Mandatory value | Value Object/Entity validates semantics | `NOT NULL` |
| Quantity must be positive | `Quantity`/`OrderLine` | `CHECK (quantity > 0)` |
| Unique identifier | Domain rule and use case | `PRIMARY KEY` or `UNIQUE` |
| Related record must exist | Aggregate/use case defines relationship meaning | `FOREIGN KEY` within same storage boundary |
| Order must have lines before placement | `Order` Aggregate Root | Transaction; consider DB enforcement if external writers exist |
| Non-negative stock | Reservation rule | `CHECK`, conditional update, or locking |
| No double-booked schedules | Booking policy | Unique/exclusion constraint or DB-appropriate locks/transactions |
| Discounts by customer tier and time | Domain policy/service | Persist decision audit trail and use appropriate transaction |
| Rules across bounded contexts | Coordination workflow/Saga and contracts | Idempotency, outbox, reconciliation |

"Primary" boundary does not mean checking in only one place. For critical rules, the domain model and database can both enforce parts of a rule at different layers. What to avoid is having two conflicting definitions or an unhandled constraint whose errors are misclassified.

## Common Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Checking only in Java and trusting data cannot go wrong | Concurrent writers or other write paths can break invariants | Combine with constraints and proper concurrency control |
| Putting all rules in triggers or stored procedures | Domain semantics become obscured and hard to test alongside the model | Keep business rules in the domain model; use DB for appropriate integrity guards |
| Assuming default transactions solve every race condition | Lost updates or write skew can still occur depending on isolation | Choose isolation, versioning, or locking per rule |
| Using `CHECK` instead of `NOT NULL` | `NULL` can still slip past check predicates | Declare `NOT NULL` as well when required |
| Checking stock and subtracting in two separate statements | Two requests can both pass the check | Use conditional updates or locking/versioning |
| Catching all DB errors and returning "invalid data" | Masks technical bugs and distinct causes | Classify by SQL state/constraint and map intentionally |
| Using FKs across independent bounded contexts | Creates tight storage coupling between contexts | Reference by ID via integration contracts and synchronize properly |
| Stretching transactions across multiple services | Hard to operate, long locks, or requires distributed transactions | Use asynchronous workflows/Sagas when business allows |
| Retrying concurrency errors infinitely | Amplifies load and can duplicate side effects | Bound retries, ensure idempotency, and use backoff policies |

## Invariant and Constraint Review Checklist

Before releasing a critical write flow, verify:

- [ ] Invariants are written in business language with valid and invalid examples.
- [ ] Each invariant's scope is classified as Value Object, Entity, Aggregate, or multi-step workflow.
- [ ] Aggregate Roots protect internal invariants via behavior, disallowing arbitrary caller mutation.
- [ ] Mandatory columns have `NOT NULL` and simple value domains have appropriate `CHECK` constraints.
- [ ] Unique identifiers have `PRIMARY KEY`/`UNIQUE` constraints as a final guard.
- [ ] Relationships within the same storage boundary have appropriate foreign keys.
- [ ] `NULL` handling and constraint semantics in the target DBMS have been verified.
- [ ] Transactions cover the exact set of changes requiring atomicity.
- [ ] Race conditions have been analyzed for read-modify-write flows.
- [ ] Optimistic/pessimistic locking or conditional updates are chosen based on contention.
- [ ] Constraint and concurrency errors are mapped to appropriate business outcomes.
- [ ] Retries are bounded and do not duplicate side effects.
- [ ] Logging, metrics, and reconciliation exist for critical write flows.
- [ ] Bounded context boundaries are not tightly coupled by unnecessary FKs or transactions.

## Conclusion

The domain model and the database protect invariants from two complementary perspectives. The domain model expresses meaning, state, and behavior; constraints safeguard stored data against alternative write paths and contention; transactions and concurrency control ensure changes occur with the consistency level the business demands. By placing each rule in the right boundary, selecting appropriate constraints, and handling errors deliberately, a system stays both expressive to domain experts and resilient under real-world write loads.
