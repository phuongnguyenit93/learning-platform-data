# Distinguishing Creation from Reconstitution of Persisted Objects

In Domain-Driven Design (DDD), an Entity or Aggregate can come into existence in memory through two different paths: being newly created because a business event just occurred, or being reconstituted from existing stored data to continue processing. These two paths may produce the same object type in code, but their business meanings and responsibilities are not the same.

During creation, the system starts a new lifecycle. It assigns an identity, applies initialization conditions, sets the initial state, and may record an event like OrderPlaced. During reconstitution, the system is rebuilding an already existing object. Identity, state, timestamps, and saved data must be preserved. Reconstitution must not pretend that a new business event has just occurred.

Clearly distinguishing **creation** and **reconstitution** helps prevent bugs such as duplicate event publishing, unintended notifications, overwriting historical state with default values, or wrongly applying current rules to historical data. This is a crucial part of designing Entities, Aggregates, Factories, Repositories, and the lifecycle of domain objects.

## 1. Two situations, two meanings

Consider an online order.

A customer submits an order request for the first time. The system must validate the information, generate an OrderId, initialize the order in its initial state, and record that the order was placed. This is **creation**.

An hour later, a staff member opens the order details screen. The application reads the saved record and rebuilds the Order object to display or perform the next action. This is **reconstitution**.

| Aspect | Creation | Reconstitution |
|---|---|---|
| Meaning | Start a new entity or aggregate | Rebuild an already existing entity |
| Identity | Generate a new identity according to rules | Preserve the saved identity |
| State | Initialize a valid initial state | Restore the existing state |
| Timestamp | Record the creation timestamp | Preserve the historical timestamp |
| Default values | Can apply business defaults | Do not replace saved data with new defaults |
| Validation | Check conditions to start the business operation | Check integrity of the reconstituted data |
| Domain Event | Can create events reflecting new business activity | Do not re-emit events just because the object was loaded |
| Side effects | Can initiate post-commit workflows | Do not send emails, collect payments, or call external services |
| Where orchestrated | Factory or domain creation behavior, called from application use case | Repository or persistence mapper |

Both can return an object of the same Order class, yet they should not share a single initialization path that mixes their meanings.

## 2. Creation is a business behavior

Creation is not simply calling a constructor and assigning a few fields. In many domains, starting an object must satisfy business conditions.

For instance, to place an order, the business may require:

- A valid customer.
- At least one order line.
- Each line's quantity greater than 0.
- Price determined according to the policy in effect at placement time.
- Delivery address meeting shipping method requirements.
- Order created within an allowed sales channel.

These conditions do not all have to reside inside the constructor. Some require data from other systems or need the application service to coordinate before calling the factory. However, the domain model must protect the invariants within its scope.

### Creating a new identity

Identity must be unique and stable within the bounded context. Depending on the design, the factory can receive an identity assigned by the application or generate one itself.

    public record OrderId(UUID value) {
        public OrderId {
            Objects.requireNonNull(value, "value");
        }

        public static OrderId newId() {
            return new OrderId(UUID.randomUUID());
        }
    }

Do not use email, customer name, or creation timestamp as an identity if those values can change or do not guarantee uniqueness.

### Initializing a valid state

A new order typically starts in DRAFT or PLACED, depending on the business language and workflow. The factory should create the object in a meaningful state rather than letting callers assign fields to assemble an arbitrary state.

    public static Order draft(
            OrderId id,
            CustomerId customerId,
            Instant createdAt
    ) {
        return new Order(
                id,
                customerId,
                List.of(),
                OrderStatus.DRAFT,
                createdAt,
                null,
                0
        );
    }

If creating an order already means the customer is officially submitting it, the factory can be named place(...) and create the corresponding state. Factory names should express the exact business behavior instead of generic technical names like createObject().

## 3. Factory helps protect creation conditions

A Factory is the right place to centralize initialization rules when object creation requires significant data, multiple checks, or a specific business meaning.

A Factory can be:

- A Constructor when initialization rules are simple.
- A Static factory method on an Entity or Aggregate.
- A separate Domain Factory when creation needs to coordinate multiple objects or involves complex algorithms.
- An application service orchestrating required data before calling a domain factory.

You do not always need to create an OrderFactory class. If a static factory method on Order expresses it clearly enough, a separate class may only increase the number of abstractions.

### Example of an order placement factory

    public static Order place(
            OrderId id,
            CustomerId customerId,
            List<OrderLine> lines,
            Instant placedAt
    ) {
        Objects.requireNonNull(id);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(lines);
        Objects.requireNonNull(placedAt);

        if (lines.isEmpty()) {
            throw new EmptyOrderException();
        }

        List<OrderLine> validLines = List.copyOf(lines);

        return new Order(
                id,
                customerId,
                validLines,
                OrderStatus.PLACED,
                placedAt,
                null,
                0
        );
    }

The factory above checks conditions to start an order. Conditions such as whether the customer is permitted to buy or whether prices are still valid may require the application service or a domain policy to coordinate before calling the factory.

Do not cram all database queries or HTTP calls into the factory. A domain factory should focus on creating a valid model from supplied data and policies.

## 4. Reconstitution is rebuilding an existing state

Reconstitution is the process of turning saved data into a domain object that can continue to be used. The goal is to accurately reproduce the identity and state prior to saving.

A reconstituted order needs to retain:

- Existing OrderId.
- Recorded customer and order lines.
- Current state.
- Timestamps for creation, confirmation, cancellation, or completion.
- Locked-in business values, such as unit price at placement time.
- Version or metadata required for optimistic concurrency.
- Other necessary data to continue protecting invariants.

You must not generate a new identity, reset the state to DRAFT, replace the creation timestamp with the current time, or recalculate prices using today's price list if the business requires preserving historical prices.

### Snapshot example

A persistence mapper can convert saved data into a snapshot:

    public record OrderSnapshot(
            UUID id,
            UUID customerId,
            List<OrderLineSnapshot> lines,
            String status,
            Instant createdAt,
            Instant confirmedAt,
            long version
    ) {
    }

A snapshot is a data representation needed to rebuild the aggregate. It does not have to match the database table structure; it can be assembled from multiple tables or records.

### Reconstituting is not creating anew

    static Order reconstitute(OrderSnapshot snapshot) {
        validatePersistedSnapshot(snapshot);

        return new Order(
                new OrderId(snapshot.id()),
                new CustomerId(snapshot.customerId()),
                snapshot.lines().stream()
                        .map(OrderLine::reconstitute)
                        .toList(),
                OrderStatus.valueOf(snapshot.status()),
                snapshot.createdAt(),
                snapshot.confirmedAt(),
                snapshot.version()
        );
    }

The reconstitute method restores the saved values. It does not call place(), does not generate a new OrderId, and does not emit OrderPlaced.

In some codebases, this method can be package-private or only callable by repository mappers. That helps prevent application code from arbitrarily reconstructing aggregates from untrusted data.

## 5. Do not apply new defaults to saved data

Defaults make sense during creation. During reconstitution, saved data is the source to reconstruct state.

For example, suppose the first version of the system created orders with currency VND. Later, the business supports multiple currencies and the system's new default is USD.

If the mapper reconstitutes an old order missing the currency field and automatically assigns the current default USD, the historical order could be misinterpreted. A new default value cannot replace the meaning of the data at the time it was created.

Distinguish between:

- **Business default at creation:** value chosen when a new entity starts.
- **Persisted value:** data already recorded for an existing entity.
- **Migration/backfill:** modifying old data based on an intentional decision.
- **Read fallback:** controlled handling when old data lacks a field or predates a new version.

If historical data lacks a field due to an older schema, use a migration or a clearly defined compatibility rule. Do not let an implicit default in a constructor silently alter the meaning of data.

## 6. Validating data during reconstitution

Reconstitution does not mean trusting every byte in the database to be valid. Data can be corrupted, missing fields, wrong type, written by an older version, or affected by a past bug.

However, distinguish integrity checks from conditions for new creation.

### Structural integrity

Basic structural conditions usually must be verified:

- Identity must not be null.
- State must be mappable or have old-version handling.
- Schema-required fields must be present.
- Collections and value objects must be constructed with the correct types.
- Version must not have an unreasonable value.
- Required data relationships must be fully loaded according to aggregate mapping.

If a snapshot cannot represent a meaningful aggregate, the repository should raise a clear data or reconstitution error. Do not automatically substitute a new object.

### Invariants and historical data

There are invariants that must hold at all times, such as identity existing or quantity being non-negative. However, some business rules change over time.

For example, last year the business allowed an order type with special handling. Current policy has discontinued that type. When reconstituting an old order, do not refuse to load it merely because it does not satisfy rules intended for today's new orders.

Determine:

- Which invariants must hold for all data across all versions?
- Which rules apply only to new transactions starting from an effective date?
- Does old data need migration or just to be kept readable?
- Are any behaviors forbidden for historical data that still must remain queryable?
- When an old entity is modified, which current rules apply?

There is no single answer for every domain. Data compatibility policies need to be clarified with domain experts.

## 7. Do not re-emit Domain Events on reconstitution

This is a critical difference between creation and reconstitution.

When a new order is placed, OrderPlaced may be a business event that needs to be recorded. Consumers may use the event to initiate fulfillment, send notifications, or update read models.

When the repository reloads an order for display, emitting OrderPlaced again will mislead consumers into thinking the customer just placed a new order.

| Activity | Should creation event be emitted? | Reason |
|---|---|---|
| Creating a new order via place() | Possibly yes | A new business event actually occurred |
| Loading an order from database | No | Only restoring existing state |
| Refreshing Aggregate | No | No new business activity just from re-reading |
| Reconstituting from snapshot | No | Snapshot is already recorded state |
| Replaying events to rebuild state | Do not re-publish to broker | Events are being used as input to rebuild state |
| Performing a new behavior like cancel() | Possibly yes | A new event occurs if the behavior succeeds |

Domain Events can be stored in memory on the aggregate or application unit of work. The repository/publisher only sends events externally when the transaction containing the corresponding changes commits successfully.

Do not place event-emitting logic inside a shared constructor called by both creation and reconstitution.

## 8. Avoid side effects during reconstitution

A constructor or mapper should not perform external actions such as:

- Sending emails or SMS.
- Calling a payment provider.
- Sending requests to a shipping system.
- Publishing messages to a broker.
- Writing an audit event meaning "object was just created".
- Creating reservations or allocating resources.
- Automatically re-saving the entity just because it was loaded.

The operations above can happen when a business behavior succeeds, not as a side effect of constructing an object.

A practical rule is: **reading data and reconstituting objects must not mutate the outside world**. If loading an order causes the system to send another email or charge money again, the boundary between persistence and business logic has been broken.

## 9. Repository is responsible for reconstituting the Aggregate

A Repository provides an interface for accessing Aggregates in domain language. When calling findById, the caller expects a fully reconstituted Aggregate ready for further work.

    public interface OrderRepository {
        Optional<Order> findById(OrderId id);

        void save(Order order);
    }

The Infrastructure implementation can:

1. Read the order record.
2. Read the order lines belonging to the aggregate.
3. Convert persistence data into a snapshot or map directly.
4. Call the reconstitution mechanism.
5. Return the Aggregate to the application layer.

The repository hides database details and how data is distributed across tables. The domain model does not need to know whether JPA, JDBC, a document database, or another storage mechanism is used.

### Distinguishing repository and factory

| Component | Responsibility |
|---|---|
| Domain Factory | Create new objects from data and business conditions |
| Repository | Find, save, and reconstitute existing Aggregates |
| Persistence Mapper | Convert between records/snapshots and domain objects |
| Application Service | Orchestrate use cases, calling factory or repository depending on the situation |

A repository should not pretend that found data is a new object. A factory should not load an existing entity just to call a constructor as if it were newly created.

## 10. ORM and Entity constructors

Some ORMs require a no-argument constructor or use reflection to reconstitute objects. That mechanism is a persistence detail, yet it can affect how the domain model is organized.

Note that:

- An ORM may instantiate an object and then set fields via mapping.
- A no-argument constructor is not equivalent to a business creation factory.
- Public setters exposed for ORM usage can accidentally allow the application to mutate state arbitrarily.
- Persistence annotations placed directly on an entity can make the domain depend on a framework.
- Lazy loading can leave a reconstituted object without enough data to execute certain behaviors.
- Callbacks such as PostLoad must not emit Domain Events or call external services.

You can use a separate persistence model and map to the domain model to keep boundaries clearer. For small projects or simple models, using an ORM directly on domain objects can also be a pragmatic choice, provided you control impacts on constructors, field access, and lifecycle callbacks.

Do not force a complex architecture just to avoid every annotation. What must be protected is that business rules are not dictated by the ORM and reconstitution produces no side effects.

## 11. Complete example: Creation and Reconstitution in one Aggregate

The code below illustrates two separate entry points. An internal constructor receives the complete state; the business factory and reconstitution method decide how that constructor is used.

    public final class Order {
        private final OrderId id;
        private final CustomerId customerId;
        private final List<OrderLine> lines;
        private OrderStatus status;
        private final Instant createdAt;
        private final Instant confirmedAt;
        private final long version;
        private final List<DomainEvent> domainEvents = new ArrayList<>();

        private Order(
                OrderId id,
                CustomerId customerId,
                List<OrderLine> lines,
                OrderStatus status,
                Instant createdAt,
                Instant confirmedAt,
                long version
        ) {
            this.id = Objects.requireNonNull(id);
            this.customerId = Objects.requireNonNull(customerId);
            this.lines = List.copyOf(lines);
            this.status = Objects.requireNonNull(status);
            this.createdAt = Objects.requireNonNull(createdAt);
            this.confirmedAt = confirmedAt;
            this.version = version;
        }

        public static Order place(
                CustomerId customerId,
                List<OrderLine> lines,
                Instant now
        ) {
            if (lines == null || lines.isEmpty()) {
                throw new EmptyOrderException();
            }

            Order order = new Order(
                    OrderId.newId(),
                    customerId,
                    lines,
                    OrderStatus.PLACED,
                    now,
                    null,
                    0
            );

            order.domainEvents.add(
                    new OrderPlaced(order.id, now)
            );

            return order;
        }

        static Order reconstitute(OrderSnapshot snapshot) {
            validatePersistedSnapshot(snapshot);

            return new Order(
                    new OrderId(snapshot.id()),
                    new CustomerId(snapshot.customerId()),
                    snapshot.lines().stream()
                            .map(OrderLine::reconstitute)
                            .toList(),
                    OrderStatus.valueOf(snapshot.status()),
                    snapshot.createdAt(),
                    snapshot.confirmedAt(),
                    snapshot.version()
            );
        }

        private static void validatePersistedSnapshot(
                OrderSnapshot snapshot
        ) {
            Objects.requireNonNull(snapshot);
            Objects.requireNonNull(snapshot.id());
            Objects.requireNonNull(snapshot.customerId());
            Objects.requireNonNull(snapshot.lines());
            Objects.requireNonNull(snapshot.status());
            Objects.requireNonNull(snapshot.createdAt());

            if (snapshot.version() < 0) {
                throw new CorruptOrderDataException(
                        "Negative aggregate version"
                );
            }
        }

        public List<DomainEvent> domainEvents() {
            return List.copyOf(domainEvents);
        }

        public void clearDomainEvents() {
            domainEvents.clear();
        }

        public OrderId id() {
            return id;
        }

        public OrderStatus status() {
            return status;
        }

        public long version() {
            return version;
        }
    }

Several points to note in the example:

- place() generates a new identity and initializes business state.
- place() records OrderPlaced because a new behavior just occurred.
- reconstitute() uses the saved identity, status, timestamp, and version.
- reconstitute() creates no events and calls no external services.
- validatePersistedSnapshot() checks that reconstituted data has minimally valid structure.
- The constructor is non-public so callers cannot arbitrarily construct an Aggregate from an arbitrary combination of fields.

In a real system, domainEvents should use a concrete DomainEvent type; events must be stored/published according to transactions and may need metadata such as event ID, occurredAt, and correlation ID.

## 12. Reconstitution from multi-table data

An Aggregate is not necessarily stored in a single table. For example, Order might be stored across:

    orders
      id
      customer_id
      status
      created_at
      confirmed_at
      version

    order_lines
      id
      order_id
      product_id
      quantity
      unit_price

When reconstituting, the repository needs to load all data within the Aggregate boundary and rebuild a complete Order.

    public Optional<Order> findById(OrderId id) {
        return orderJpaRepository.findById(id.value())
                .map(orderRow -> {
                    List<OrderLineRow> lineRows =
                            lineJpaRepository.findByOrderId(id.value());

                    OrderSnapshot snapshot =
                            mapper.toSnapshot(orderRow, lineRows);

                    return Order.reconstitute(snapshot);
                });
    }

If OrderLine is an internal component of the Aggregate, the repository should not return individual lines to the application for the application to stitch together while bypassing Order's invariants.

Lazy loading should also be considered. If an Order behavior needs all lines to check total quantity, the repository must ensure the required data is already loaded within an appropriate unit of work. Do not let an Aggregate execute behaviors when required components have not been fully reconstituted.

## 13. Reconstitution and Event Sourcing

Reconstituting from a snapshot/database and rebuilding from events are two different ways to recreate the state of an existing Aggregate.

### Reconstituting from a snapshot or relational database

The repository reads the saved current state and maps it into an Aggregate. This is the common approach in systems using state-based persistence.

### Rebuilding from an event stream

With Event Sourcing, the current state is computed by sequentially applying saved events onto a fresh Aggregate or an initial state.

    OrderPlaced
        ↓
    OrderLineAdded
        ↓
    OrderConfirmed
        ↓
    ShipmentStarted
        ↓
    ShipmentCompleted

When replaying events, handlers use events to rebuild state. Replaying must not re-publish those same events to a broker or invoke side effects such as sending emails. Events are inputs to the reconstruction process, not newly occurring business actions.

If snapshots exist to reduce replay time, the system restores the snapshot first and then applies subsequent events. Snapshots and event streams need clear version/schema compatibility.

Not every DDD system needs Event Sourcing. Domain Events can be used for integration and auditing while current state remains stored in regular tables.

## 14. Legacy data and model changes

A domain model can evolve over time. A snapshot saved by an older software version might not contain new fields or might use a renamed status.

For instance, an old version used SUBMITTED, while the new version uses PLACED. When reconstituting, the mapper needs to know how to map the old value to the current model if both values share the same business meaning.

You can use:

- Database migrations to update data before the new application reads it.
- Backward-compatible mappers to read old schemas.
- Snapshot versions to select conversion logic.
- Adapters for historical data when full migration is not yet possible.
- Controlled and audited data repair procedures.

Do not use direct enum mapping for historical data if there is a chance an old value no longer exists; handle errors or version mapping explicitly. Similarly, do not fill in new values without defining their business meaning.

Migration is an intentional data modification. Reconstitution is reading and rebuilding previously accepted data. Do not silently turn reconstitution into migration.

## 15. Which rules are checked on each path?

Checks can be divided into layers of responsibility:

| Check | On Creation | On Reconstitution |
|---|---|---|
| Identity | Generate new identity or verify valid assigned identity | Preserve saved identity |
| Required fields | Check input data and creation conditions | Check that snapshot has all necessary data |
| Business preconditions | Check conditions to begin business operation | Do not re-run as if the operation is just starting |
| Initial state | Establish initial state | Restore existing state |
| Current invariants | Protect invariants on creation and mutation | Check structural invariants that must always hold; handle historical data by policy |
| Defaults | Apply current business defaults | Keep saved data; do not implicitly apply new defaults |
| Domain events | Can create events for newly occurred business action | Do not emit creation events merely on load |
| External side effects | Perform only per use case and after appropriate commit | Do not perform due to loading |
| Version | Initialize starting version | Restore version for concurrency control |

This table does not mean skipping all invariants on reconstitution. An Aggregate must never exist in a structurally unrepresentable state. However, rules applying only to new transactions should not automatically reject all historical data.

## 16. Common pitfalls

### Calling the creation factory when loading data

The repository reads an old record but calls Order.place(...). As a result, it may generate a new ID, reset the state, or emit OrderPlaced again.

### Using a shared constructor with defaults

The constructor sets status to DRAFT, createdAt to current time, or currency to the latest configuration. During reconstitution, those defaults overwrite the meaning of historical data.

### Emitting events inside the constructor

A constructor is called during both creation and reconstitution. If it emits events, every load can trigger consumers as if a new business action occurred.

### Calling APIs or sending notifications during loading

Reading an Aggregate should not charge money, send emails, or create shipments. Side effects need to be tied to business behaviors and managed through transactions/workflows.

### Partially reconstituting an object

The repository loads only the root while omitting child entities required for invariants. The Aggregate looks valid, but when behavior executes, data is missing or lazy loading causes unexpected errors.

### Applying new rules to all historical data

A new policy may make old data no longer satisfy transaction creation conditions. Distinguish timeless invariants from period-specific policies.

### Silently fixing bad data in the constructor

If a snapshot has anomalous data, having the constructor silently alter values so the object looks "valid" can hide bugs and destroy evidence. Report errors clearly or use a controlled migration/repair process.

### Allowing the application to construct Aggregates arbitrarily

If constructors or setters are public, various use cases can create invalid state combinations. Restrict creation and reconstitution paths to appropriate factories/repositories.

## 17. Testing creation and reconstitution separately

The two initialization paths have different testing goals. Do not rely on a single constructor test to conclude both are correct.

### Testing creation

- Identity is generated properly and without duplicates per the chosen mechanism.
- Initial state is correct.
- Required fields are validated.
- Business preconditions to start are enforced.
- Business defaults are applied at the right time.
- Events are created when the corresponding business behavior occurs.
- Cannot create the object in an invalid starting state.

### Testing reconstitution

- Identity is preserved.
- State and timestamps are accurately restored.
- Version is preserved.
- Child entities and value objects are completely reconstructed.
- Creation events are not re-emitted.
- No emails are sent, APIs called, or side effects performed.
- Missing or corrupted data is handled explicitly.
- Old snapshots are mapped according to compatibility policy.
- Reconstitution does not automatically apply new defaults.

Test example:

    class OrderReconstitutionTest {

        @Test
        void restoresIdentityStatusAndVersionWithoutCreationEvent() {
            OrderSnapshot snapshot = samplePlacedOrderSnapshot();

            Order order = Order.reconstitute(snapshot);

            assertEquals(snapshot.id(), order.id().value());
            assertEquals(OrderStatus.PLACED, order.status());
            assertEquals(snapshot.version(), order.version());
            assertTrue(order.domainEvents().isEmpty());
        }

        @Test
        void rejectsSnapshotWithoutIdentity() {
            OrderSnapshot snapshot = snapshotWithoutId();

            assertThrows(
                    CorruptOrderDataException.class,
                    () -> Order.reconstitute(snapshot)
            );
        }
    }

Test examples must be adapted to actual constructors and data types. Besides unit tests, repository integration tests may be needed to verify the mapper loads complete data from the database and emits no side effects on read.

## 18. Design checklist

Before finalizing creation and reconstitution paths, verify:

- Are use cases creating new Aggregates clearly separated from use cases reading Aggregates?
- Does the factory express the exact business initialization behavior?
- Is a new identity generated according to bounded context rules?
- Are initial state and preconditions defined?
- Does the repository preserve identity, status, timestamps, and version on reconstitution?
- Is reconstitution separated from the creation factory?
- Does the constructor accidentally apply new defaults to saved data?
- Are Domain Events created only when a new business action truly happens?
- Do load/refresh operations avoid external side effects?
- Is the Aggregate fully reconstituted within the required boundary?
- Do historical data and old schema versions have a compatibility policy?
- Are invariants that hold at all times distinguished from rules applying only to new transactions?
- Is corrupted data detected and clearly reported?
- Are creation tests and reconstitution tests written separately?

## 19. Conclusion

Creation and reconstitution both produce a domain object in memory, yet only creation starts a new business lifecycle. Creation must establish identity, initial state, and conditions for the business operation to begin. Reconstitution must preserve existing identity, state, timestamps, and version so the object can continue operating.

When separating these two paths, the Factory is responsible for creating new objects according to domain rules; the Repository and mapper are responsible for reconstituting saved objects. Reading data does not re-emit creation events, does not apply new defaults, and does not trigger side effects.

This distinction keeps Entity lifecycles consistent, enables Aggregates to protect invariants, and makes persistence an interchangeable detail without distorting business meaning.
