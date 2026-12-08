# Distinguishing UI Read Models from State-Changing Write Models

In Domain-Driven Design (DDD), the domain model describes business concepts, behavior, and rules. However, a user interface often needs data organized very differently from how the domain model protects state. An order details screen might need customer name, total amount, status label, delivery history, and payment information in a single response. When staff confirm an order, the system instead needs to load the `Order` aggregate, check invariants, and execute the `confirm()` behavior.

These two needs have different purposes. A **Read Model** organizes data for efficient querying and presentation. A **Write Model** organizes state and behavior to execute business changes safely. In DDD, the write model is usually the domain model consisting of aggregates, entities, and value objects; the read model can be a projection or DTO designed around query needs.

An API DTO (Data Transfer Object) is a data structure exchanged across the API boundary. It can be used to return read data or receive write requests, but it is not synonymous with a domain entity or a read model. Separating these concepts lets the UI evolve without stripping meaning from the domain model, while ensuring write operations always go through the place that protects invariants.

## After This Lesson

You will be able to:

- Distinguish read models, write models, domain models, and API DTOs.
- Explain why UIs need dedicated projections instead of receiving aggregates directly.
- Design query DTOs around screen needs and command DTOs around change intent.
- Use aggregate roots to perform write operations and protect invariants.
- Choose between creating read models from database queries or event-updated projections.
- Understand CQRS at the level of separating read/write models and avoid over-engineering.
- Handle eventual consistency, stale reads, pagination, and concurrent updates.
- Protect sensitive data, access control, and API contracts.
- Test read flows, write flows, and projection updates independently.

## 1. Why Read Models and Write Models Have Different Goals

Consider an order details screen. The user needs to see:

- Order number and placement timestamp.
- Customer name and delivery address.
- Line items, quantities, and prices at the time of purchase.
- Total amount, payment status, and delivery status.
- Recent update history.

A single screen response may combine data from `Order`, `Customer`, `Payment`, and `Shipment`. It needs display names, formatted labels, and a structure convenient for the UI. For display purposes, the UI does not need to load the entire aggregate graph or invoke individual repositories the way the domain model does.

Conversely, when a staff member clicks "Confirm Order", the system needs to verify whether the order is in a confirmable state, has valid line items, and meets other business conditions. This must pass through the aggregate root to protect state. A display DTO containing `status = "ACCEPTED"` does not have authority to decide whether the order can transition to `CONFIRMED`.

### Two Different Questions

- **Read:** "What information do I need to display or look up, and in what shape?"
- **Write:** "What business action do I want to perform, and does the current state allow it?"

The read model optimizes for the first question. The write model protects the second.

## 2. Concepts to Distinguish

These terms often appear together but are not interchangeable:

| Concept | Purpose | Example |
| --- | --- | --- |
| Domain Model / Write Model | Represent state, behavior, and invariants for business changes | `Order`, `OrderLine`, `Money`, `Order.confirm()` |
| Read Model | Represent data shaped for queries or screens | `OrderDetailsView`, `OrderSummary`, dashboard projection |
| API DTO | Data contract across HTTP/message boundaries | `OrderDetailsResponse`, `ConfirmOrderRequest` |
| Command | Express intent requesting a change | `ConfirmOrder`, `CancelOrder` |
| Query | Express a read request | `GetOrderDetails`, `SearchOrders` |
| Persistence Model | Represent data in storage/ORM structures | `OrderRow`, JPA entity, or document record |

A read model can be serialized into an API response DTO. However, the API response DTO still belongs to the communication contract; it is not necessarily a pre-stored projection inside the system. Similarly, a command DTO received over HTTP can be converted into an application command before the use case processes it.

### Do Not Equate DTOs with Domain Objects

DTOs mainly transport data. Domain objects hold behavior and protect rules. If a controller returns a JPA entity or aggregate directly, internal structures, associations, and lazy proxies can leak into the API. If a controller accepts a domain entity directly for updates, clients can submit fields they are not allowed to modify.

A translation layer at the API boundary keeps the external contract independent of the domain model.

## 3. Write Model: The Model Used to Change State

The Write Model describes the concepts and rules needed to carry out business behavior. In DDD, it typically consists of:

- **Entity:** an object with identity and a lifecycle.
- **Value Object:** a value defined by its attributes and usually immutable.
- **Aggregate:** a consistency boundary for a group of objects.
- **Aggregate Root:** the entry point for requesting changes to the aggregate.
- **Domain Service:** rules that do not naturally belong to a specific entity/value object.
- **Domain Event:** a business fact that occurred within the bounded context.

For example, `Order` can protect these invariants:

- Only orders in an eligible status can be confirmed.
- Confirmed orders cannot have lines added under the current policy.
- Each line's quantity must be valid.
- The total amount must be calculated using effective prices and rounding rules.

Write behavior should go through the aggregate root:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public void confirm(Instant now) {
        if (status != OrderStatus.ACCEPTED) {
            throw new OrderCannotBeConfirmedException(id, status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmedException(id);
        }

        status = OrderStatus.CONFIRMED;
        // Record OrderConfirmed after the behavior succeeds.
    }
}
```

The example omits constructors and the event collection for brevity. The key point is that `Order` validates domain conditions itself. Callers should not send an object with `status = CONFIRMED` and ask persistence to overwrite the state.

### The Write Model Is Not a Copy of a Form

A form may have temporary UI fields like `confirmCheckbox`, `displayTotal`, `customerName`, or `formattedAddress`. Those fields serve the UI. The aggregate should contain only data belonging to domain responsibility and required to protect behavior.

Even when a form field looks similar to a domain field, you must still determine who has authority to decide its value. For example, a client may send `unitPrice`, yet the selling price must come from server-side pricing policies. Never trust a UI-supplied value merely because the DTO shares the same field name.

## 4. Read Model: Data Organized for Querying

A Read Model is a data structure optimized to answer one or more read questions. It can:

- Combine data from multiple aggregates or tables.
- Retain only the fields a screen needs.
- Use names and structures convenient for presentation.
- Be denormalized to avoid multiple queries on read.
- Be stored as a separate projection or constructed dynamically from queries.
- Omit the full behavior and invariants of a domain aggregate.

Example:

```java
public record OrderDetailsView(
    String orderNumber,
    Instant placedAt,
    String customerDisplayName,
    List<OrderLineView> lines,
    BigDecimal totalAmount,
    String currencyCode,
    String paymentStatusLabel,
    String deliveryStatusLabel
) {}

public record OrderLineView(
    String productName,
    BigDecimal quantity,
    BigDecimal lineTotal
) {}
```

`OrderDetailsView` is not an aggregate. It is data organized for displaying order details. It can combine information from multiple sources without forcing `Order` to own customer display names, payment labels, or shipping statuses.

### Read Models Can Be Ephemeral Projections

Not every read model needs its own table. A SQL query can join tables and project directly into a DTO. This fits when queries are not overly complex, data needs to be consistent with the current database, and query costs are acceptable.

### Read Models Can Be Stored Separately

For high-traffic screens, heavy aggregations, or views combining data from multiple bounded contexts, a separate projection can be maintained. The projection is updated when events occur or when a sync process runs.

In this case, the read model may lag slightly behind the write model. The UI and use cases must understand whether that lag is acceptable.

## 5. API DTO: The Contract at the Communication Boundary

API DTOs define the data sent over HTTP or another protocol. They shield the API from internal changes and allow validating inputs according to communication requirements.

Example request:

```java
public record ConfirmOrderRequest(
    String confirmationNote
) {}
```

The application adapter converts the request into a command:

```java
public record ConfirmOrder(
    OrderId orderId,
    UserId actorId,
    String confirmationNote
) {}
```

The Response DTO can take data from a read model:

```java
public record OrderDetailsResponse(
    String orderNumber,
    String customerName,
    String status,
    String total,
    List<OrderLineResponse> lines
) {}
```

An API response may format money as a locale-appropriate string or represent status as a display label. Such details should not alter the `Money` or `OrderStatus` types in the domain.

### Why Not Return Domain Entities Directly?

- May leak internal fields the API should not publish.
- Lazy associations can trigger unexpected queries or fail once the session closes.
- Changing aggregate structure will inadvertently change the API.
- Serialization can hit cycles on bidirectional relationships.
- Clients may depend on details the domain needs freedom to change.

### Why Not Accept Domain Entities Directly from Requests?

If an API deserializes directly into `Order`, clients can attempt to send `status`, `version`, `total`, `approvedBy`, or internal fields. Relying solely on ignoring untrusted fields can depend on serializer configuration. Using a request DTO with an explicit field allowlist helps control intent and update permissions.

## 6. Organizing Read Flows and Write Flows

A simple architecture can separate query handlers and command handlers while still sharing the same database:

```mermaid
flowchart TD
    U[UI / API Client]
    API[API Adapter]
    Q[Query Handler]
    RM[Read Model / Projection]
    C[Command Handler]
    W[Write Model: Aggregate]
    R[Repository]
    DB[(Database)]
    U --> API
    API -->|GET / query| Q
    Q --> RM
    RM --> DB
    API -->|POST / command| C
    C --> R
    R --> DB
    R --> W
    W --> R
```

The read path queries the needed data and returns projections/DTOs. The write path loads the aggregate, invokes domain behavior, and persists state. Both paths can share the same database and process; separating responsibilities does not force separating infrastructure.

### Query Handler Example

```java
public record GetOrderDetails(OrderId orderId, UserId actorId) {}

public final class GetOrderDetailsHandler {
    private final OrderQueries queries;
    private final OrderReadAccessPolicy accessPolicy;

    public Optional<OrderDetailsView> handle(GetOrderDetails query) {
        accessPolicy.ensureCanView(query.actorId(), query.orderId());
        return queries.findDetails(query.orderId());
    }
}
```

The query handler calls a query port returning `OrderDetailsView`; it does not need to load the aggregate just to read. Access control must still be checked because projections can contain sensitive data.

### Command Handler Example

```java
public record ConfirmOrder(OrderId orderId, UserId actorId) {}

public final class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final OrderWriteAccessPolicy accessPolicy;
    private final TransactionRunner transactions;

    public void handle(ConfirmOrder command) {
        transactions.required(() -> {
            Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

            accessPolicy.ensureCanConfirm(command.actorId(), order);
            order.confirm(Instant.now());
            orders.save(order);
        });
    }
}
```

The example simplifies transaction abstractions, clocks, and event/outbox handling. The command handler orchestrates; `Order` protects invariants. If the operation needs to record integration events, Application converts Domain Events into Integration Events and writes them to the outbox in the same transaction.

## 7. CQRS: Separating Read Models and Write Models

**Command Query Responsibility Segregation (CQRS)** is an architectural approach where the model used to handle changes (command/write model) is separated from the model used for queries (query/read model).

CQRS can be applied at several levels:

1. **Logical separation:** separate command handlers and query handlers, sharing the same database and application.
2. **Projection separation:** write model persists aggregates; read model is built from queries or dedicated projections.
3. **Store separation:** separate write database and read database, with the read store updated via events or synchronization mechanisms.
4. **Service separation:** command side and query side deployed independently when real operational/scaling needs arise.

You do not need to start at the highest level. Many systems gain most of the benefits simply by separating command/query handlers and using SQL projections.

### CQRS Does Not Mean Event Sourcing

CQRS is about separating read and write responsibilities. Event Sourcing is about storing state as an append-only sequence of events as the authoritative data source. You can use CQRS with a relational database storing current state; you can also use Event Sourcing without deploying two separate read/write services.

### When Should You Consider CQRS?

- Read screens require aggregated data from multiple aggregates.
- Queries have shapes very different from the write model.
- Read volume far exceeds write volume and needs independent scaling.
- Multiple distinct read views are needed for different user groups.
- Projection lag can be tolerated and managed.
- Separation reduces practical complexity rather than just adding extra layers.

### When Is It Not Yet Needed?

- Small applications with simple CRUD.
- Queries and writes share nearly identical structures.
- A single database and repository already meet performance needs.
- The team has no need to operate projections, event consumers, or eventual consistency.

CQRS increases the number of models, mappings, and synchronization processes. Apply it only when the divergence between reads and writes is clear enough to justify the cost.

## 8. Building Read Models with Query Projections

For queries that do not need separately stored projections, the query adapter can read from tables and project straight into a DTO:

```sql
SELECT
    o.order_number,
    o.placed_at,
    c.display_name AS customer_name,
    o.total_amount,
    o.currency_code,
    o.status
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = :order_id;
```

The query service converts the result into `OrderDetailsView` or a response DTO. The SQL query is an infrastructure detail; Application depends only on the read contract.

### Projections Select Only Needed Fields

Do not use `SELECT *` and serialize entire entities. Projections should fetch only the columns required for the use case. This reduces data transfer, prevents leaking unnecessary fields, and makes queries easier to optimize.

### Queries Can Join Multiple Aggregates

A read model can join information from multiple tables or projections if data ownership and architecture allow. That does not mean those objects belong to the same aggregate. Read models optimize for reading; aggregate boundaries are still determined by invariants.

### Separate Read Queries from Write Repositories

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

public interface OrderQueries {
    Optional<OrderDetailsView> findDetails(OrderId id);
    Page<OrderSummary> search(OrderSearch criteria);
}
```

`OrderRepository` loads aggregates for modification. `OrderQueries` returns projections for reading. There is no need to force complex queries through a repository that must return full aggregates.

## 9. Building Read Models with Event-Driven Projections

For read models that must be updated asynchronously or combine data from multiple bounded contexts, event consumers can maintain projections.

For example, when Sales publishes `SalesOrderConfirmed`, an order projection can update the display status. When Shipping publishes `ShipmentDelivered`, the projection can update the delivery label.

```mermaid
flowchart TD
    O[Order Aggregate]
    E1((OrderConfirmed))
    T[Integration Event Translator]
    B[(Message Broker)]
    C1[Order Read Projection Consumer]
    C2[Customer Dashboard Consumer]
    R1[(Order Read Store)]
    R2[(Dashboard Read Store)]
    O --> E1 --> T --> B
    B --> C1 --> R1
    B --> C2 --> R2
```

Each projection consumer builds a model tailored to its read questions. One event can update multiple read models without forcing the write model to know about individual screens.

### Projections Must Handle Duplicate Messages

Brokers may deliver events multiple times. Consumers need idempotency—such as tracking processed event IDs or checking aggregate versions—to avoid applying the same change twice.

### Projections Must Handle Out-of-Order Delivery

If events arrive out of order, a projection can regress in state. You can use `aggregateVersion` or a sequence number to detect stale events, skip already-applied events, or wait for missing events per policy.

### Projections May Need Rebuilding

When display logic changes or a projection becomes corrupted, teams may need to rebuild the read store from an event log or authoritative data source. Without Event Sourcing, the rebuild source can be the write-model database or a sufficiently retained event archive. Determine beforehand which data is retained and whether the rebuild process is safe.

## 10. Eventual Consistency and Stale Read Data

When read models are updated asynchronously, there is a window during which the write model has committed while the projection has not yet reflected the change. This is eventual consistency.

For example, staff successfully confirm an order, yet the list screen still displays `ACCEPTED` for a few hundred milliseconds or a few seconds before the consumer updates the projection to `CONFIRMED`.

### Define Acceptable Staleness

Not every screen requires instantaneous updates. An aggregate dashboard may tolerate a few minutes of lag. A payment confirmation or stock check screen may need authoritative data before making decisions.

Stale read models are fine for display, but should not be used as the sole basis for high-impact write decisions without verification against the write model.

### How to Respond After a Command

Several options:

- Return the command outcome from the write model, such as `CONFIRMED`, and let the UI update optimistically.
- Return a `commandId` or `operationId` and let the UI poll processing status.
- Return a projection version or event position so the query side waits until it catches up.
- Query the write store directly for specific screens requiring immediate read-after-write consistency.

Do not assume that once a command succeeds, every read model is already updated. The API should make the source of the response and its consistency guarantees clear.

### Read-Your-Writes

If users just performed a change and immediately read again, they usually expect to see the effect of their own operation. This can be supported by returning state in the command response, waiting for the projection to reach the corresponding version, or reading from the authoritative source for a brief window.

This is a user-experience and architectural decision; not every query needs to bypass the read model.

## 11. Security and Access Control in Read Models

Read models often combine multiple sources of data, so they can accidentally expose sensitive information to unauthorized users.

Principles:

- Enforce query authorization before or during querying in an appropriate way.
- Restrict fields according to role and intended use.
- Do not return personal data or payment details simply because the projection already contains them.
- Distinguish internal data from data permitted to be exposed via API.
- Never assume the UI hiding a column means the server has protected that data.
- Enforce tenant/organization permissions when querying by ID or criteria.

For example, `OrderDetailsView` for a customer may include only their own delivery address and order status. A view for support staff may include contact details; a view for finance staff may include payment details. Do not use one overly broad response DTO across all roles when permissions differ.

### Prevent IDOR

A `GET /orders/{id}` endpoint must not return data just because the caller knows the ID. The query handler must verify ownership or tenant access permissions. Likewise, command handlers must verify the caller has permission to modify that aggregate.

## 12. Pagination, Filtering, and Sorting for Read Models

Read models often serve large lists. APIs should enforce clear boundaries on pagination, filtering, and sorting.

```java
public record OrderSearchRequest(
    String status,
    Instant fromInclusive,
    Instant toExclusive,
    int page,
    int size
) {}

public record OrderSummaryResponse(
    String orderNumber,
    String customerName,
    String status,
    String total
) {}
```

The adapter validates request parameters, converts them into internal query criteria, and invokes the query handler. Never let clients submit arbitrary SQL column names or sort expressions.

### Limit Page Size

The server should enforce a maximum page size to prevent clients from requesting hundreds of thousands of records in one response. For large datasets, cursor/keyset pagination can be more stable and efficient than offset pagination.

### Ordering Must Be Stable

If sorting by `createdAt`, multiple records can share the same timestamp. Add the ID as a deterministic tie-breaker to prevent items from duplicating or disappearing across pages as data changes.

### Filter in Business Language

A filter like `awaitingPayment` should be mapped to meaningful criteria instead of letting clients send `status != PAID AND status != CANCELLED`. The query adapter can translate that criterion into appropriate SQL.

## 13. Mapping Between Read Models, API DTOs, and Domain Models

A read flow may consist of:

1. API adapter receives the query request.
2. Converts the request into query criteria.
3. Query service reads the projection or read store.
4. Mapper converts the result into a response DTO.
5. Serializer returns JSON to the client.

A write flow may consist of:

1. API adapter receives the request DTO.
2. Validates structure and caller identity.
3. Converts to a command.
4. Application handler loads the aggregate via repository.
5. Aggregate executes behavior and protects invariants.
6. Repository saves changes; outbox records events if needed.
7. Application returns command result; adapter converts to response DTO.

```mermaid
flowchart LR
    subgraph Read[Read path]
        A[Query Request DTO] --> B[Query Handler]
        B --> C[Read Projection]
        C --> D[Response DTO]
    end
    subgraph Write[Write path]
        E[Command Request DTO] --> F[Command Handler]
        F --> G[Aggregate Root]
        G --> H[Repository / Transaction]
        F --> I[Command Result DTO]
    end
```

### Mapping Should Not Become Business Logic

Mappers can rename fields, format dates/money, combine data, and turn enums into labels. However, deciding whether an order can be confirmed must belong to the domain model. If a mapper begins calculating discounts, deciding statuses, or mutating aggregates, responsibilities have been misplaced.

### One Domain Model Can Feed Multiple Read Models

An `Order` aggregate can be the source for many views:

- `OrderSummary` for lists.
- `OrderDetailsView` for detail screens.
- `DailySalesReportRow` for reporting.
- `CustomerOrderHistoryItem` for customer history.

There is no need to force a single structure to serve every screen. Each read model should serve one specific read question and contain only the required data.

## 14. End-to-End Example: Order Screens and Confirmation Action

Suppose the application has an order list screen, a detail screen, and a confirm order button.

### List Screen

The query service returns a projection:

```java
public record OrderSummary(
    OrderId id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    Money total,
    Instant placedAt
) {}

public interface OrderQueries {
    Page<OrderSummary> search(OrderSearch criteria);
}
```

The query adapter can join `orders` with `customers` and project directly into `OrderSummary`. There is no need to load every `Order` aggregate and then call `customerRepository` for each row.

### Detail Screen

Another projection may combine payment and shipment:

```java
public record OrderDetailsView(
    String orderNumber,
    String customerName,
    List<OrderLineView> lines,
    Money total,
    String paymentStatus,
    String shipmentStatus
) {}
```

This read model can be built with a multi-table query or an event-updated projection. If shipment data updates asynchronously, the response should reflect the update timestamp or appropriate status if the user experience requires it.

### Confirm Button

When staff click confirm, the UI sends an intent:

```json
{
  "confirmationNote": "Order details verified"
}
```

The API adapter takes `orderId` from the route and actor from the security context, building the `ConfirmOrder` command. The application handler loads the aggregate, checks permissions, calls `order.confirm()`, and persists within a transaction. If the domain rejects it, the API returns an appropriate error. The UI does not send `status = CONFIRMED` to overwrite state.

### Updating the Screen After Confirmation

The command response can return the new status from the write model. The read projection will update once the event is processed. The UI can temporarily update using the command outcome, then reload the read model once the projection catches up.

This flow allows the read model to stay optimized for the UI while the write model continues to protect business correctness.

## 15. Common Mistakes

- **Returning aggregates directly to the UI:** exposes domain structure, lazy proxies, and internal fields.
- **Using one DTO for all purposes:** requests, responses, read projections, and domain models have different lifecycles.
- **Using a read model for writes:** clients edit projections or send display statuses to alter aggregates.
- **Using aggregates for every query:** loads too many objects and causes N+1 queries.
- **Stuffing business logic into mappers:** mapping becomes the place deciding states and policies.
- **Treating DTOs as domain objects:** lacks behavior and invariants, coupled to API structure.
- **Splitting into full CQRS too early:** adding read databases, brokers, and consumers when simple queries do not need them.
- **Ignoring eventual consistency:** UI assumes a command succeeded while the query projection still displays stale data.
- **Using stale projections for critical write decisions:** decisions based on unauthoritative or outdated data.
- **Skipping authorization on the read path:** data leaks through ID lookup or filter endpoints.
- **Non-idempotent projections:** duplicate events add totals or quantities multiple times.
- **No projection rebuild strategy:** read store corrupts or schemas change without a way to regenerate it.
- **Coupling API DTOs to ORM entities:** database or mapping changes break the API contract.
- **Unbounded queries:** huge page sizes, arbitrary sorting, or heavy aggregate queries overload the system.

## 16. Workflow for Designing Read Models and Write Models

When building a new feature, follow these steps:

1. **Identify read questions:** what data does the UI or caller need to display, and from which sources?
2. **Identify write actions:** what business behavior does the user want to perform?
3. **Identify invariants:** which aggregate owns the rules to protect?
4. **Design the write model:** commands, aggregate roots, value objects, and domain behaviors.
5. **Design the read model:** dedicated projections per screen or query containing only needed fields.
6. **Design API DTOs:** requests/responses independent of domain and persistence models.
7. **Choose how projections are built:** dynamic queries, database views, materialized views, or event consumers.
8. **Define consistency:** does read data need to be immediate; what maximum lag is acceptable?
9. **Design security:** which fields are permitted per actor, tenant, and purpose?
10. **Design performance:** indexes, pagination, stable sorting, and page-size limits.
11. **Design updates:** event IDs, versions, idempotency, and rebuilds if projections are asynchronous.
12. **Test:** domain behavior, query projections, API contracts, and post-command consistency.

## Review Checklist

- [ ] Read models are designed around specific read questions.
- [ ] Write models protect invariants via aggregate roots and domain behaviors.
- [ ] API DTOs are separated from domain entities and persistence entities.
- [ ] Commands express intent to change; queries express needs to read.
- [ ] Queries do not load aggregates when only a simple projection is needed.
- [ ] Commands do not rely on read projections as the sole source for write decisions.
- [ ] Mappers only convert data and do not own business rules.
- [ ] Access control is checked on both the read path and write path.
- [ ] Projections contain only required fields and do not leak sensitive data.
- [ ] CQRS is applied at a level matching actual needs.
- [ ] If projections are asynchronous, lag and read-your-writes behavior are clearly defined.
- [ ] Consumers handle duplicate events, out-of-order events, and projection rebuilds.
- [ ] APIs enforce pagination, stable sorting, and query limits.
- [ ] Tests cover domain invariants, query mapping, and API contracts.

## Conclusion

Read Models and Write Models serve two different goals. A Read Model organizes data around UI questions and can combine multiple sources; a Write Model holds domain behavior and invariants to mutate state safely. API DTOs protect the communication contract at the system boundary, while persistence models serve storage. You can separate command/query handlers while sharing one database before needing full CQRS. When asynchronous projections are needed, design for lag, idempotency, security, and rebuildability. Keeping these boundaries distinct makes the UI flexible without weakening the business model.
