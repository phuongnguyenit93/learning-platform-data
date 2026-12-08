# Testing Aggregates to Protect Invariants Across All Mutation Paths

In Domain-Driven Design (DDD), an aggregate is the consistency boundary for a group of domain objects. The aggregate root serves as the external entry point and is responsible for protecting the group's invariants. An invariant is a rule that must always hold true whenever the model commits to a valid state—for example, an order cannot be confirmed with no lines, each line's quantity must be positive, or the total amount must match the lines and applied pricing policies.

Writing a unit test for a single method is not enough to prove an aggregate protects its invariants. The same state can be changed through multiple behaviors: adding lines, removing lines, changing quantities, applying promotions, confirming, reconstituting from persistence, or handling another command. If a single mutation path bypasses checks, the aggregate can still end up in an invalid state.

Therefore, aggregate testing must start from invariants and every mutation path capable of affecting them. The team needs to test valid behaviors, rejected behaviors, post-operation state, domain events, application entry points, persistence, and concurrency where relevant. This lesson explains how to build an invariant matrix, write behavior-focused unit tests, check every command, combine property-based testing and integration testing, and avoid tests that merely verify implementation or getters/setters.

## 1. What Does an Aggregate Protect?

An aggregate is a boundary within which invariants must be protected together. The aggregate root exposes behaviors to change state and controls access to internal entities/value objects.

For example, an Order may contain multiple OrderLines and enforce these rules:

- The order must have at least one line before being confirmed.
- Each line's quantity must be greater than 0.
- Lines cannot be added or removed after the order is confirmed.
- The total amount is computed from lines and applied pricing policies.
- A promotion code cannot be applied multiple times if policy disallows it.
- A cancelled order cannot be confirmed or shipped.

These rules are not just UI display conditions. They are commitments of the domain model. Whether an action is invoked from a REST controller, message consumer, batch job, or test, the aggregate must protect its invariants.

### 1.1. Invariants Differ from Arbitrary Assertions

An assertion in a test is a way to verify outcomes. An invariant is a business rule the model must maintain. Tests can use assertions to verify invariants, but invariants must be identified before writing tests.

Examples:

| Rule | Type | Usually Protected By |
|---|---|---|
| Quantity must be positive | Value constraint | Quantity value object |
| Empty order cannot be confirmed | Aggregate invariant | Order root |
| Only draft orders allow line edits | Lifecycle rule | Order root |
| A SKU cannot appear twice in an order | Structural invariant if business requires | Order root |
| Stock is non-negative | Warehouse invariant | Inventory aggregate/context |
| User has permission to confirm order | Authorization | Application/security boundary and related policy |

Do not cram every check into Order. An aggregate only protects invariants within its own boundary; other contexts own their own data rules.

## 2. Start with a Matrix of Invariants and Mutation Paths

Before writing tests, list invariants and the behaviors that can modify related data. This step is vital to ensure no mutation path is missed.

Example for Order:

| Invariant | Behaviors That Could Affect It | State to Verify |
|---|---|---|
| Confirmed order must have lines | create, addLine, removeLine, confirm | Cannot confirm when empty |
| Quantity always positive | addLine, changeQuantity, import/re-hydrate | Cannot create or store lines with invalid quantity |
| Lines editable only in draft | addLine, removeLine, changeQuantity, applyPromotion | Editing behaviors rejected after confirm |
| Total matches order contents | addLine, removeLine, changeQuantity, applyPromotion | Total recalculated or updated consistently |
| Promotions not applied redundantly | applyPromotion, reapply/retry command | Not discounted twice outside policy |
| Cancelled order cannot proceed to fulfillment | cancel, confirm, markReadyForShipment | No lifecycle-violating transitions |

The matrix helps the team see that a single invariant can be impacted by multiple behaviors. For instance, the total amount rule is not just tied to `addLine`; `removeLine`, `changeQuantity`, and `applyPromotion` can also change it.

### 2.1. List Both Creation and Reconstitution Paths

Aggregate state is not only created via factories or constructors. It can be loaded from a database, rebuilt from an event stream, migrated from legacy data, or imported. These paths must guarantee reconstituted data complies with invariants.

Not every load needs to rerun the entire business workflow. However, persistence adapters must not silently instantiate structurally invalid objects that the domain model cannot detect or handle.

### 2.2. List Entry Points, Without Duplicating Rules

A business behavior can be invoked from multiple entry points:

- REST endpoints.
- Message consumers.
- Scheduled jobs.
- Batch imports.
- CLI or administrative tasks.

Entry points should route through the same application use case or the same domain behavior. Tests need to prove entry points do not create logic variants that bypass invariants. Do not copy the same rule into every controller and test each copy separately.

## 3. Designing Aggregates for Behavioral Testability

An easily testable aggregate typically exhibits these traits:

- Internal state is encapsulated.
- Changes happen via methods with business names.
- Arbitrary setters are not exposed.
- Internal collections cannot be mutated directly from outside.
- Value objects are immutable or have clear semantics.
- Business rules and errors are explicitly modeled.
- Domain events are intentionally recorded when business facts occur.

Simplified structural example:

~~~java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
        this.status = OrderStatus.DRAFT;
    }

    public void addLine(ProductId productId, Quantity quantity) {
        ensureDraft();
        lines.add(new OrderLine(productId, quantity));
    }

    public void removeLine(ProductId productId) {
        ensureDraft();
        if (lines.size() == 1) {
            throw new OrderMustContainAtLeastOneLineException();
        }
        boolean removed = lines.removeIf(line ->
                line.productId().equals(productId));
        if (!removed) {
            throw new OrderLineNotFoundException(productId);
        }
    }

    public void confirm() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmedException();
        }
        status = OrderStatus.CONFIRMED;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderStatus status() {
        return status;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderIsNotEditableException(status);
        }
    }
}
~~~

This example focuses strictly on invariants and encapsulation. Real models may use OrderLineId, Money, pricing policies, and domain events. Returning `List.copyOf` ensures callers cannot mutate internal collections through the returned reference.

### 3.1. Do Not Test by Calling Internal Setters

If tests use reflection or setters to place an aggregate into a desired state, they may skip real behavior. Create state through factories, meaningful constructors, or valid behaviors. For persistence tests, use repository fixtures or dedicated builders to set up valid data.

### 3.2. Do Not Let Tests Become a Special Mutation Path

A package-private method that exists solely for tests to modify state weakens encapsulation. Prefer testing through the aggregate's public behavior. If complex state setup is needed, use a test data builder that creates a valid aggregate through the domain API.

## 4. Unit Testing Basic Invariants

Aggregate unit tests should verify behavior without requiring a Spring context, database, or message broker. This is the fastest place to confirm model rules.

Example using JUnit 5:

~~~java
class OrderTest {

    @Test
    void cannotConfirmAnEmptyOrder() {
        Order order = new Order(new OrderId("ORD-1"));

        assertThrows(
                EmptyOrderCannotBeConfirmedException.class,
                order::confirm
        );

        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void cannotAddLineWithNonPositiveQuantity() {
        Order order = new Order(new OrderId("ORD-1"));

        assertThrows(
                IllegalArgumentException.class,
                () -> new Quantity(0)
        );

        assertTrue(order.lines().isEmpty());
    }
}
~~~

Crucially, the test does not only verify the exception. It also verifies that post-rejection state remains valid.

### 4.1. Verify State Is Unchanged When a Command Fails

A common bug is when an aggregate partially mutates state before detecting an invalid condition. For example, `removeLine` removes the line first and only then checks that the order must have at least one line. When the exception is thrown, the in-memory object has already been altered even if the transaction has not committed.

Tests should verify that failed behaviors leave no unintended mutations:

~~~java
@Test
void removingTheOnlyLineIsRejectedWithoutChangingTheOrder() {
    Order order = OrderTestData.draftOrderWithOneLine();
    List<OrderLine> before = order.lines();

    assertThrows(
            OrderMustContainAtLeastOneLineException.class,
            () -> order.removeLine(new ProductId("SKU-1"))
    );

    assertEquals(before, order.lines());
    assertEquals(OrderStatus.DRAFT, order.status());
}
~~~

This checks atomicity at the aggregate behavior level: if an action is rejected, state is not partially changed.

## 5. Testing Every Behavior Capable of Changing an Invariant

Do not stop at testing `addLine` and `confirm`. Revisit the invariant matrix to test every method capable of impacting it.

Example for the invariant "only draft orders allow editing order lines":

~~~java
@Test
void confirmedOrderCannotBeModifiedThroughAnyLineOperation() {
    Order order = OrderTestData.confirmedOrderWithTwoLines();
    List<OrderLine> before = order.lines();

    assertThrows(OrderIsNotEditableException.class,
            () -> order.addLine(
                    new ProductId("SKU-3"),
                    new Quantity(1)));

    assertThrows(OrderIsNotEditableException.class,
            () -> order.removeLine(new ProductId("SKU-1")));

    assertThrows(OrderIsNotEditableException.class,
            () -> order.changeQuantity(
                    new ProductId("SKU-2"),
                    new Quantity(5)));

    assertEquals(before, order.lines());
    assertEquals(OrderStatus.CONFIRMED, order.status());
}
~~~

This snippet assumes the aggregate has a `changeQuantity` method and a test fixture creating a valid confirmed order. Every public behavior that modifies data must be included in the check list; if `replaceLines` or `applyBulkUpdate` is added later, the invariant matrix must be updated.

### 5.1. Testing Methods That Jointly Protect an Invariant

Parameterized tests can be used when multiple behaviors verify the same condition. However, avoid making tests too abstract such that scenario names and failures become hard to understand. Dedicated tests for key behaviors are often more readable.

### 5.2. Verify Collections Cannot Be Mutated Externally

~~~java
@Test
void returnedLinesCannotMutateAggregateState() {
    Order order = OrderTestData.draftOrderWithOneLine();
    List<OrderLine> exposed = order.lines();

    assertThrows(
            UnsupportedOperationException.class,
            () -> exposed.clear()
    );

    assertEquals(1, order.lines().size());
}
~~~

If a collection contains mutable objects, copying the list is not enough. Elements must also be encapsulated or immutable so callers cannot indirectly modify aggregate state.

## 6. Testing State Transitions

Aggregates often have lifecycles. Tests must confirm valid transitions and reject invalid ones.

Example:

| Current Status | Behavior | Expected Outcome |
|---|---|---|
| DRAFT | submit | SUBMITTED |
| DRAFT | confirm | Rejected if prerequisites not met |
| SUBMITTED | confirm | CONFIRMED if policy allows |
| CONFIRMED | addLine | Rejected |
| CONFIRMED | cancel | Permitted only per cancellation policy |
| CANCELLED | confirm | Rejected |
| SHIPPED | cancel | May require return process instead of cancellation |

Do not test only the happy path. Each status needs to be evaluated against behaviors callable from outside. For complex state machines, build a transition table or state diagram as the test design source.

### 6.1. Testing Valid Transitions

~~~java
@Test
void submittedOrderCanBeConfirmedWhenAllConditionsHold() {
    Order order = OrderTestData.submittedOrderWithValidLines();

    order.confirm();

    assertEquals(OrderStatus.CONFIRMED, order.status());
}
~~~

### 6.2. Testing Invalid Transitions

~~~java
@Test
void cancelledOrderCannotBeConfirmed() {
    Order order = OrderTestData.cancelledOrder();

    assertThrows(
            OrderCannotBeConfirmedException.class,
            order::confirm
    );

    assertEquals(OrderStatus.CANCELLED, order.status());
}
~~~

### 6.3. Verify Transitions Do Not Lose Data

If a transition fails, verify that related data and domain events are not improperly modified. An exception does not automatically prove the aggregate was not mutated beforehand.

## 7. Testing Internal Value Objects and Entities

Aggregate invariants often rely on value objects and child entities. They need dedicated tests for rules within their own responsibility, alongside integration testing through the aggregate to ensure components collaborate properly.

Example Quantity:

~~~java
class QuantityTest {
    @Test
    void acceptsPositiveValue() {
        assertEquals(3, new Quantity(3).value());
    }

    @Test
    void rejectsZero() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Quantity(0)
        );
    }

    @Test
    void rejectsNegativeValue() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Quantity(-1)
        );
    }
}
~~~

Once Quantity guarantees positivity, OrderLine can rely on that condition. Yet Order still needs tests confirming that every path adding/changing quantities uses valid Quantity values.

### 7.1. Child Entities Should Not Be Tested as Independent Aggregates Without Their Own Lifecycle

If OrderLine only makes sense within Order, test main behaviors through the Order root. Calculations or value objects on the line can be unit tested separately, but do not create independent repositories and APIs for child entities merely to make testing easier.

### 7.2. Equality and Identity

For entities, tests must distinguish identity from value-based equality. Two OrderLines with the same product and quantity are not necessarily the same entity. If the domain uses line IDs, tests need to confirm that modifying one line does not accidentally replace or remove another line with identical values.

## 8. Testing Domain Events Recorded by Aggregates

A business behavior can change state and record a domain event. Tests should confirm events are created only when facts actually occur and carry accurate data.

Example:

~~~java
@Test
void confirmingOrderRecordsOrderConfirmedEvent() {
    Order order = OrderTestData.submittedOrderWithValidLines();

    order.confirm();

    List<DomainEvent> events = order.domainEvents();
    assertEquals(1, events.size());
    assertInstanceOf(OrderConfirmed.class, events.get(0));
}
~~~

### 8.1. Rejected Behaviors Must Not Emit Success Events

~~~java
@Test
void rejectedConfirmationDoesNotRecordOrderConfirmed() {
    Order order = new Order(new OrderId("ORD-1"));

    assertThrows(
            EmptyOrderCannotBeConfirmedException.class,
            order::confirm
    );

    assertTrue(order.domainEvents().isEmpty());
}
~~~

### 8.2. Verify Event Contents

Beyond event type, check meaningful data such as aggregate ID, business timestamp, confirmed total, or policy version if part of the fact. Do not verify technical details outside the domain event contract.

### 8.3. Distinguish Event Recording from Event Publishing

Aggregate unit tests verify that events are recorded. Writing events to an outbox and publishing to a broker belong to the application/infrastructure layer and need separate integration tests. Do not mock a message broker inside aggregate unit tests.

## 9. Testing Through All Application Entry Points

Invariants must hold regardless of where a behavior is triggered. However, do not duplicate domain tests for every controller or consumer. Instead, all entry points should invoke the same application use case.

Example:

~~~text
REST Controller -----------+
                           |
Message Consumer ----------+----> ConfirmOrderHandler
                           |              |
Scheduled Job -------------+              v
                                      Order.confirm()
                                           |
                                           v
                                      Invariant
~~~

Tests can verify:

- The REST adapter converts requests into the right command.
- The message consumer converts events/requests into the same use case or an equivalent one.
- Batch jobs do not directly update entities/tables bypassing the aggregate.
- Application handlers always load the aggregate and invoke its behavior.

### 9.1. Adapter Tests Do Not Replace Aggregate Unit Tests

Controller tests typically verify status codes, request mapping, and responses. They should not be the sole place checking invariants. Relying only on HTTP integration tests makes domain bugs harder to pinpoint and tests slower than necessary.

### 9.2. Check Secondary Write Paths

Imports, migrations, admin endpoints, or scheduled jobs are often overlooked write paths. If they can create or edit aggregates, they must follow the same domain rules or have controlled and separately verified migration processes.

## 10. Testing Application Handlers and Transactions

Aggregate unit tests prove behavior in memory. Application handlers need tests verifying the use case loads the right aggregate, invokes the right behavior, persists changes, and handles transactions/errors as expected.

Fake repositories can be used in an example:

~~~java
class ConfirmOrderHandlerTest {
    @Test
    void loadsOrderConfirmsAndSavesIt() {
        InMemoryOrderRepository repository =
                new InMemoryOrderRepository(
                        OrderTestData.submittedOrderWithValidLines());
        ConfirmOrderHandler handler =
                new ConfirmOrderHandler(repository);

        handler.handle(new ConfirmOrderCommand(
                new OrderId("ORD-1")));

        Order saved = repository.findById(new OrderId("ORD-1"))
                .orElseThrow();
        assertEquals(OrderStatus.CONFIRMED, saved.status());
    }
}
~~~

Fake repositories fit unit-level orchestration checks. They do not prove JPA mapping, transactions, or SQL work properly.

### 10.1. Test Errors and Non-Persistence When Behavior Is Rejected

Tests should confirm the handler does not save changes if the aggregate throws an error, or that transactions roll back when persistence occurred before the error. Execution order and transaction boundaries need review in integration tests.

### 10.2. Transaction Tests Must Inspect Database State

With JPA, flushing and clearing the persistence context before reloading may be needed to avoid reading only the managed in-memory object. Use test transaction rollbacks intentionally; if every test automatically rolls back, add tests verifying actual commits when it matters.

## 11. Testing Repositories and Aggregate Reconstitution

Repositories are the gateway for saving and loading aggregates. Repository integration tests should verify:

- Aggregates are saved along with internal entities/value objects.
- Reloading preserves identity and accurate state.
- Ownership relationships and collections are reconstituted accurately.
- Domain behaviors after reloading still protect invariants.
- Optimistic version is saved and checked if present.
- Mapping of enums, currencies, datetimes, and value objects does not alter semantics.

Example test flow:

1. Create a valid Order with two lines.
2. Save via repository.
3. Flush and clear persistence context.
4. Reload by Order ID.
5. Invoke `changeQuantity` or `confirm`.
6. Verify invariants remain protected.

### 11.1. Testing Legacy or Invalid Data

The database may contain data created by older application versions or external write paths bypassing the ORM. If the domain model cannot reconstitute that state, a clear strategy is needed: reject loading, migrate data, construct a controlled legacy state, or repair data.

Do not silently drop child elements or replace invalid values with defaults if that alters business meaning.

### 11.2. Rehydration Must Not Emit New Business Events

When a repository loads an aggregate from the database, reconstructing the object must not re-emit events like `OrderPlaced` or `OrderConfirmed` as if they just happened. If an event collection stores domain events, ensure rehydration does not unintentionally generate new events.

## 12. Testing Concurrency and Optimistic Locking

Some invariants cannot be protected merely by sequential checks on a single instance. For example, two concurrent requests both read available stock as 1 and both reserve one unit. Individually each sees a valid condition, yet the combined result violates the invariant.

For versioned aggregates, optimistic locking detects two transactions modifying the same version:

~~~java
@Entity
public class InventoryItemEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    private int availableQuantity;
}
~~~

This example illustrates JPA versioning. When two transactions update the same version, one may fail with an optimistic locking exception. The application needs to handle the conflict appropriately, possibly reloading and re-evaluating the command.

### 12.1. Testing Race Conditions at the Database Level

A concurrency integration test can:

1. Create stock equal to 1.
2. Launch two concurrent transactions, each attempting to reserve 1 unit.
3. Synchronize both threads so both read initial state before writing.
4. Commit both.
5. Verify only one reservation succeeds and the non-negative stock invariant holds.

Do not test merely with two in-memory Order objects since they do not share transactions or storage.

### 12.2. Not Every Invariant Is Solved by @Version

Optimistic locking protects update conflicts on the version of a mapped entity/aggregate. Invariants spanning multiple rows or multiple aggregates may need unique constraints, appropriate transaction isolation, atomic updates, reservation models, or other coordination mechanisms. Choose the mechanism based on the specific invariant.

### 12.3. Verify Retries After Conflicts

If the application automatically retries on optimistic lock conflicts, tests must confirm the command is re-evaluated against fresh state. Events or external side effects must not occur twice when the first transaction failed.

## 13. Property-Based Testing for Invariants

**Property-based testing** generates many inputs and verifies a property that must always hold.

For example, if quantity is always positive:

~~~text
For every integer q:
  if q > 0 then Quantity(q) is valid
  if q <= 0 then Quantity(q) is rejected
~~~

Another property for Order:

~~~text
For every valid behavior sequence:
  if Order.status != DRAFT
  then no line-editing behavior may change lines
~~~

### 13.1. Quantity Check Example

With a property testing library like jqwik, one can write:

~~~java
@Property
void quantityAcceptsOnlyPositiveNumbers(
        @ForAll int value
) {
    if (value > 0) {
        assertEquals(value, new Quantity(value).value());
    } else {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Quantity(value)
        );
    }
}
~~~

This illustrates jqwik's API; appropriate dependencies and imports for the library version are needed. For large ranges or bounded domains, custom generators can avoid generating meaningless data.

### 13.2. Properties Over Behavior Sequences

Command sequences like `addLine`, `changeQuantity`, `removeLine`, `submit`, `confirm`, and `cancel` can be generated. After each command, verify general invariants:

- Every quantity in lines is positive.
- Status stays within the valid status set.
- If status is not DRAFT, lines cannot be modified.
- If a command is rejected, state does not change outside defined side effects.

Stateful/property-based tests are more complex and need a reference model to know which commands are valid. Start with simple properties and expand where valuable.

### 13.3. Shrinking Finds Minimal Failure Examples

Some property-based testing libraries shrink inputs upon failure. A sequence of 50 behaviors can be reduced to 3 minimal behaviors reproducing the broken invariant. This helps diagnose root causes better than a large random test that is hard to reproduce.

## 14. Testing Invariants with Mutation Testing

Mutation testing makes small changes to code to verify whether tests catch bugs. For example, a tool might remove a status check, change greater-than to greater-than-or-equal, or drop a call that updates the total.

If tests still pass after an important condition is removed, the test suite may not yet protect that invariant.

Mutation testing helps evaluate test strength, though:

- It does not replace defining invariants with experts.
- A high mutation score does not prove the model matches business rules.
- Some mutations cannot affect behavior or are semantically equivalent.
- It does not need to run on every module if cost is high; prioritize high-risk domain cores.

## 15. Testing Business Errors vs. Technical Errors

Tests should distinguish business rule errors from infrastructure failures:

| Error Type | Example | Expectation |
|---|---|---|
| Invariant violation | Empty order cannot be confirmed | Reject command, do not change state |
| Invalid transition | Cancelled order cannot be confirmed | Reject via domain error |
| Authorization | Actor lacks approval permission | Reject at application/security boundary |
| Not found | Order ID does not exist | Use case returns not-found result |
| Concurrency conflict | Version has changed | Transaction fails or command is re-evaluated |
| Infrastructure failure | Database unavailable | Rollback, retry, or report technical error per policy |

Do not catch every exception and convert it into a generic "Invalid request" error. That loses diagnostic distinction and may cause the system to infinitely retry business errors.

### 15.1. Test Error Codes and Semantics, Not Arbitrary Messages

For APIs, check stable error codes or error types. Message text may be translated or adjusted; tests should not depend on exact wording unless that is a contract.

## 16. Test Data Builders and Fixtures

Complex aggregates may need substantial data to reach a specific state. Test data builders create valid data and keep tests readable.

~~~java
public final class OrderTestData {
    public static Order draftOrderWithOneLine() {
        Order order = new Order(new OrderId("ORD-1"));
        order.addLine(new ProductId("SKU-1"), new Quantity(1));
        return order;
    }

    public static Order submittedOrderWithValidLines() {
        Order order = draftOrderWithOneLine();
        order.submit();
        return order;
    }

    public static Order confirmedOrderWithTwoLines() {
        Order order = draftOrderWithOneLine();
        order.addLine(new ProductId("SKU-2"), new Quantity(2));
        order.submit();
        order.confirm();
        return order;
    }
}
~~~

Builders should use public behaviors to construct valid state. Avoid builders using reflection or writing private fields directly, as they can construct states production code cannot reach.

### 16.1. Fixtures Should Highlight Critical Data

A fixture named `confirmedOrderWithTwoLines` is easier to understand than long setup with many setters. Yet do not hide data determining test outcomes. If a test depends on the total amount, make prices and quantities explicit in the fixture or use parameterized builders.

### 16.2. Avoid Shared Mutable Fixtures

Each test should have fresh aggregates or independent fixtures. Sharing a mutable static object across tests lets test execution order affect outcomes.

## 17. Testing with Business Examples and Decision Tables

To ensure tests reflect experts' understanding, translate agreed examples into test cases.

Example promotion application policy:

| Customer | Order Meets Threshold | Valid Region | Code Still Active | Outcome |
|---|---|---|---|---|
| Member | Yes | Yes | Yes | Apply |
| Member | No | Yes | Yes | Reject: threshold not met |
| Guest | Yes | Yes | Yes | Reject if members-only |
| Member | Yes | No | Yes | Reject: unsupported region |
| Member | Yes | Yes | No | Reject: expired code |

Tests should verify both outcome and reason code if the domain needs to explain decisions. When multiple conditions interact, decision tables reveal combinations not yet asked of experts.

### 17.1. Boundary Values

For a 1,000,000 VND threshold, test:

- 999,999: below threshold.
- 1,000,000: at threshold.
- 1,000,001: above threshold.

Boundary values often uncover `>` vs. `>=`, rounding, or currency scale bugs.

### 17.2. Checking Money and Units

Do not test bare numbers only; check currency, scale, and rounding. 100 USD cannot be directly added to 100 VND. If an aggregate uses a Money value object, tests must confirm operations reject incompatible currencies.

## 18. Testing Transactions, Events, and Outbox

If the aggregate records domain events and the application layer persists an outbox, related guarantees must be tested:

- When a command succeeds, state and outbox messages commit together.
- When a transaction rolls back, no outbox message is published as if the action succeeded.
- When the publisher sends a message before marking it sent, retries do not cause duplicate business side effects at the consumer.
- Consumers save inbox/deduplication records in the same transaction updating their read model or aggregate.

These are integration concerns, not aggregate unit test responsibilities. Tests need appropriate test databases/brokers or fake adapters at the corresponding test layer.

### 18.1. Do Not Check the Broker in Every Unit Test

Order unit tests only need to verify `OrderConfirmed` was recorded. Outbox/publisher integration tests verify messages are stored and delivered accurately. Splitting tests by boundary makes defects faster to isolate.

## 19. Tests Should Not Verify Implementation Details

A good test describes observable behavior and invariants. It should not break merely because the team changes internal structure without altering semantics.

Avoid:

- Asserting private helper call counts.
- Using reflection to inspect every internal field.
- Asserting method call orders not part of the contract.
- Mocking every aggregate collaborator when the aggregate has no dependencies.
- Checking persistence class names or SQL strings in domain unit tests.
- Writing tests that merely assert a getter returns the value just set.

Prefer:

- Invoking public behaviors.
- Checking observable state via meaningful domain APIs.
- Checking business outcomes or exceptions.
- Checking recorded events.
- Using integration tests when verifying persistence, transactions, or concurrency.

### 19.1. Tests Must Fail When an Invariant Is Broken

Ask yourself: if the guard protecting an invariant is removed from production code, which test fails? If none does, the test matrix has a gap.

## 20. Layering Tests for an Aggregate

A practical strategy can be layered as follows:

| Test Layer | Scope | Common Tools | Goal |
|---|---|---|---|
| Value object unit tests | Values and operations | JUnit | Protect value rules |
| Aggregate unit tests | Behavior, invariants, transitions, events | JUnit | Protect domain model |
| Application unit tests | Command/query orchestration and repository ports | JUnit, fakes | Verify use cases |
| Repository integration | Mapping, load/save, rehydration | Testcontainers or test DB | Verify real persistence |
| Transaction/concurrency | Commit, rollback, locking | Target database | Verify invariants under contention |
| API/message contracts | Request, response, command/event mapping | MockMvc, contract tests | Verify entry points and contracts |
| Property/mutation testing | Broad inputs and test strength | jqwik, PIT, or equivalent | Find gaps in tests |

Not every small change requires running all layers. Select tests based on impacted boundaries and invariant risk.

## 21. Process for Designing an Aggregate Test Suite

The team can follow these steps:

### Step 1: List Invariants in Business Language

Write each invariant as a testable sentence. Avoid starting from existing methods or classes.

### Step 2: Identify Invariant Owners

Determine whether the invariant belongs to a value object, entity, aggregate root, domain service, or another bounded context. Do not dump every rule into one aggregate.

### Step 3: List All State Creation and Mutation Paths

Include constructors/factories, public behaviors, command handlers, APIs, messages, batch jobs, imports, repository rehydration, and concurrent operations if applicable.

### Step 4: Build an Invariant × Behavior Matrix

For each invariant, mark the behaviors that can affect it. Uncovered cells are gaps to examine.

### Step 5: Write Unit Tests for Valid and Rejected Behaviors

Check pre/post states, meaningful exceptions, and absence of partial mutations.

### Step 6: Verify State Transitions and Domain Events

Ensure valid transitions are accepted, invalid transitions are rejected, and events are recorded only when facts actually occur.

### Step 7: Check Application Entry Points

Ensure REST, messaging, and batch jobs go through the same use cases/domain behaviors; no write path should bypass the aggregate.

### Step 8: Add Persistence and Concurrency Tests

Verify repository load/save, transactions, optimistic locking, unique constraints, or cross-aggregate invariant protection mechanisms when needed.

### Step 9: Add Property-Based or Mutation Tests Where Valuable

Prioritize rules with many input combinations, calculations, or high risk. Do not add tools merely to inflate test counts.

### Step 10: Maintain the Matrix as the Model Evolves

When adding new methods or statuses, review which invariants are affected and update tests accordingly. Testing is part of modeling, not just a final step after coding.

## 22. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only one main method | Other mutation paths can break invariants | Build an invariant × behavior matrix |
| Testing only the happy path | Misses wrong transitions and boundary data | Test rejected behaviors and post-error state |
| Testing via setters or reflection | Bypasses real behavior paths | Construct state via factories/builders and public behaviors |
| Aggregate returns mutable collections | Callers mutate state bypassing root | Return immutable copies and protect elements |
| Checking exceptions only | Aggregate may have been partially mutated before throwing | Assert state and events after failure |
| Putting invariants in controllers | Messages/batches or other use cases can bypass them | Protect within the domain model |
| Using mock repositories to conclude mapping works | Misses ORM or transaction errors | Add repository integration tests |
| Single-threaded testing only | Misses race conditions and lost updates | Test concurrency against target database |
| Ignoring domain events | Events may fire wrongly or when commands reject | Assert event type and payload in unit tests |
| Checking broker inside aggregate unit tests | Slow tests coupling domain to infrastructure | Separate unit tests and outbox integration tests |
| Depending on private methods or call counts | Behavior-preserving refactors break tests | Assert public outcomes and contracts |
| Shared mutable fixtures | Tests depend on execution order | Create independent fixtures per test |
| Not testing rehydrated data | Aggregates loaded from DB may violate invariants | Test save/load then execute behaviors |
| Ignoring import/admin write paths | Alternate write paths create invalid data | Inventory all entry points and control migrations |

## 23. Practical Principles

When testing Aggregates to protect invariants across all mutation paths, remember:

- **Start from invariants.** Write rules in business language before choosing assertions.
- **Identify the right owner.** An Aggregate only protects invariants within its own boundary.
- **Build an invariant and behavior matrix.** One rule can be affected by multiple behaviors.
- **Test through public behaviors.** Do not use setters/reflection to bypass the model.
- **Verify post-failure state.** An exception does not guarantee zero partial mutation.
- **Test all transitions.** Include valid transitions, invalid transitions, and terminal states.
- **Verify domain events.** Facts are recorded only when behaviors succeed.
- **Cover all entry points.** REST, messaging, batches, and admin tasks must route through controlled use cases/domain behaviors.
- **Separate unit and integration tests.** Unit tests protect the domain; integration tests protect ORM, transactions, and the database.
- **Test concurrency when invariants face contention.** Use versions, constraints, or appropriate mechanisms and test on real storage.
- **Use property-based testing purposefully.** Find input combinations and behavior sequences hard to enumerate manually.
- **Avoid implementation details.** Test public semantics; do not lock tests to private structures.
- **Update tests alongside the model.** Every new behavior must be evaluated against invariants it might affect.

Testing aggregates does not merely prove a method returns the right value. It proves business rules remain protected across every behavior and every path capable of changing state. The invariant × behavior matrix helps prevent missed mutation paths; unit tests check logic and transitions; application tests confirm use cases; integration/concurrency tests verify persistence and real contention. When tests focus on public behavior and business semantics, the team can refactor internal structures while preserving the domain model's core commitments.

## 24. Self-Check Questions

1. What is an invariant, and why should it be identified before writing unit tests?
2. Why might a single invariant need testing across multiple different behaviors?
3. How does an invariant × behavior matrix uncover testing gaps?
4. Distinguish aggregate invariants from input validation, authorization, and rules of other bounded contexts.
5. Why should tests go through public behaviors instead of setters or reflection?
6. When a behavior throws an exception, why must tests check that state was not partially mutated?
7. Which transitions need testing in the Order lifecycle?
8. How do you verify that domain events are recorded only when business facts occur?
9. Why are aggregate unit tests insufficient to prove JPA mapping and repository rehydration are correct?
10. When is it necessary to test concurrency and optimistic locking on a real database?
11. What gaps in a test suite do property-based testing and mutation testing help reveal?
12. How do you ensure REST endpoints, message consumers, and batch jobs do not bypass invariants?
13. Why should tests not depend on private methods or helper call counts?
14. Choose an aggregate in your system, build an invariant × behavior matrix, and propose corresponding unit, integration, and concurrency tests.
