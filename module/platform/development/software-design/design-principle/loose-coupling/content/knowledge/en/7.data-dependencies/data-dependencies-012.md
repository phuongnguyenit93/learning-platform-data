# Balancing Structural Coupling Reduction Against Mapping and Copying Costs

Separating internal data from data crossing boundaries makes a component less dependent on another component's structure. For example, instead of passing an `Order` entity with many relationships to a notification service, an application can build a DTO containing only order number, recipient name, and total amount. When the storage model changes, the notification service can keep its contract intact.

However, every separate data boundary can incur costs: writing and maintaining mappers, allocating extra objects, copying data, managing versions, synchronizing snapshots, and handling conversion errors. Creating DTOs for every single call or deep-copying entire object graphs can make a system more complex and resource-heavy than the benefits warrant.

Loose coupling design requires balancing **structural coupling cost** against **data creation, mapping, and copying cost**. After this lesson, you will be able to:

- Explain the benefits and costs of creating dedicated DTOs or data models at boundaries.
- Distinguish mapping, shared references, shallow copies, and deep copies.
- Evaluate impacts on performance, memory, consistency, and maintenance effort.
- Choose where to map and the degree of data separation suited to collaboration needs.
- Decide when to keep a shared data type and when to create dedicated contracts.

## 1. Two Types of Costs to Balance

Suppose `OrderService` stores and manages orders. An email service only needs part of the data to generate notifications. If it accepts the `Order` entity directly, it depends on the types, relationships, and accessors of the order model. This is structural coupling cost: changes in the source model can pull changes into the receiver.

If a separate `OrderEmailData` is created, the email service depends only on a small contract. Yet the application must convert data from `Order` to `OrderEmailData`. With many boundaries or notification variants, the number of mappers and DTOs to manage can grow.

```mermaid
flowchart LR
    subgraph A[Passing Entity Directly]
        OrderA[Order entity] --> EmailA[EmailService]
    end
    subgraph B[Separating Data Contracts]
        OrderB[Order entity] --> Mapper[Mapper]
        Mapper --> DTO[OrderEmailData]
        DTO --> EmailB[EmailService]
    end
```

| Approach | Benefits | Costs / Risks |
|---|---|---|
| Passing entity directly | Little mapping code; no data copies created | Receiver depends on entity types and relationships; may expose storage details |
| Creating DTOs at boundaries | Narrow contract; receiver is more independent from source model | Need to define DTOs, mappers, and conversion tests |
| Deep-copying object graphs | Receiver can have completely independent data | High CPU/memory cost; easy to over-copy and create inconsistent snapshots |
| Sharing a stable data type | Fewer types and mappers | If the type evolves for multiple purposes, parties may become coupled to each other |

No option is always right. Decisions must rely on how frequently structures change, how many consumers exist, performance needs, data ownership, and the practical value of the boundary.

## 2. Where Does Structural Coupling Cost Appear?

When a module accepts another module's entities or internal structures, it can become dependent on:

- Class names, fields, data types, and relationships between objects.
- Representations of statuses, enums, identity keys, or null values.
- ORM structures, lazy loading, proxies, and session lifecycles.
- Collection organization, element ordering, or map keys.
- Internal rules that the receiver infers from how data is stored.

For instance, if `EmailService` calls `order.customer().profile().email()` and `order.lines().stream()`, it already knows the order's object graph structure. When `CustomerProfile` is split into another component or `OrderLine` is loaded differently, the email service may be affected even though notification needs have not changed.

Structural coupling can cause internal changes to leak outward, force tests to construct many objects, and force a module to compile or deploy alongside other modules. For inter-service APIs, shared schemas can also propagate version changes across multiple consumers.

## 3. Data Mapping and Copying Costs

When creating dedicated contracts, applications must decide how to transfer data. Costs may include:

### 3.1. Mapper Design and Maintenance Cost

Mappers need to know which fields come from the source model, which are renamed or type-converted, how missing values are handled, and conversion rules. When source or target changes, mappers and tests may need updates.

If the same mapping is duplicated in multiple places, callers may produce divergent results. Conversely, an overly broad shared mapper may bundle multiple use cases with different semantics into one hard-to-change structure.

### 3.2. CPU and Memory Cost

Creating DTOs or copies may involve object allocation, collection iteration, type conversion, date/money formatting, and copying strings or binary data. For small payloads, the cost is usually negligible. For large object graphs, multi-row datasets, or high-frequency pipelines, costs can be significant.

### 3.3. Transport and Serialization Cost

At process or network boundaries, DTOs are typically serialized into JSON, Protobuf, or other formats. Large payloads increase bandwidth, latency, and parsing overhead. A minimal DTO can reduce those costs, yet creating many intermediate structures can also increase the number of conversions.

### 3.4. Synchronization and Versioning Cost

If a piece of data is copied into multiple models, caches, or systems, you must determine the source of truth, update timing, and stale-copy handling. If a DTO is published over an API, schema changes may require backward compatibility or versioning.

### 3.5. Cognitive and Maintenance Cost

Every new DTO, mapper, and abstraction is a concept developers must understand. When many similar-looking types exist without clear differences in purpose, finding the right type and tracing data flows becomes harder.

## 4. Mapping Is Not Synonymous with Deep Copying

These concepts are frequently confused:

| Approach | Meaning | Consequence |
|---|---|---|
| Mapping | Converts data from one model to another per contract | Can create new objects or reuse immutable values; does not necessarily copy all data |
| Shared reference | Two variables point to the same object | No copy allocated; mutating the object can be seen by both sides |
| Shallow copy | Creates a new object while reference fields still point to original child objects | Separates outer object, yet does not fully isolate nested state |
| Deep copy | Copies the entire object graph according to defined rules | Produces more independent state, yet consumes resources and must handle circular references/identities |

Example of a shallow copy:

```java
class OrderSnapshot {
    private final String orderNumber;
    private final List<OrderLine> lines;

    OrderSnapshot(Order order) {
        this.orderNumber = order.number();
        this.lines = new ArrayList<>(order.lines());
    }
}
```

A new `lines` list is created, yet `OrderLine` elements may still be objects shared with the source entity. If one side mutates a mutable `OrderLine`, the other side can see that change. This is not yet a deep copy.

If `OrderLine` and its inner values are immutable, sharing references can be safe and efficient. Therefore, do not deep-copy by default. Determine data ownership and mutability before choosing a copy strategy.

## 5. Example: Creating a DTO for Order Notifications

Suppose `Order` holds extensive information, while the confirmation email only needs order number, customer name, and total amount. A small DTO can be:

```java
record OrderConfirmationData(
    String orderNumber,
    String customerName,
    Money total
) {}
```

A mapper converts data from the source model:

```java
final class OrderConfirmationMapper {
    OrderConfirmationData toData(Order order) {
        return new OrderConfirmationData(
            order.number(),
            order.customer().displayName(),
            order.total()
        );
    }
}
```

The notification service depends only on the DTO:

```java
final class OrderEmailService {
    void sendConfirmation(OrderConfirmationData data) {
        // Build email from orderNumber, customerName, and total.
    }
}
```

When adding a `fraudReviewStatus` field or changing how customer addresses are stored, `OrderEmailService` does not need to know. The mapper only needs to change if the data the email actually needs is affected.

In return, the application gains the `OrderConfirmationData` and `OrderConfirmationMapper` types. For an important use case, this boundary can be worthwhile because it clarifies the contract and reduces coupling. For a tiny internal function with a stable structure and only one caller, creating a dedicated DTO may not yield enough benefit.

## 6. Placing Mapping at the Right Boundary

Where mapping sits affects ownership and coupling levels. Common choices:

| Location | When Suitable | What to Watch Out For |
|---|---|---|
| Inside use case / caller | Caller understands both source model and target needs | Avoid repeating the same logic across multiple callers |
| Mapper inside integration module | Converts between external API/SDK and application model | Do not let SDK-specific types leak through internal contracts |
| Query service / projection | Needs to aggregate data from multiple tables or sources for a read purpose | Ensure snapshot meaning and point in time |
| DTO / value object factory | Data creation has clear validation or conversion rules | Do not turn factories into holders of all business logic |

Do not place mappers inside the entity-owning module if doing so forces that module to know every consumer's presentation needs. Conversely, if callers repeatedly perform deep reads and convert the same structure, centralize mapping in a place with appropriate ownership.

## 7. When Is the Cost of Separating Data Worthwhile?

Creating dedicated data contracts is usually worthwhile when:

- The receiver belongs to another module or team and needs to change independently.
- The source model changes frequently for diverse reasons.
- Entities contain ORM relationships, internal state, or sensitive data that should not be passed.
- APIs or events are consumed by multiple consumers, requiring stable schemas and version management.
- Data crosses networks or processes, making small payloads valuable for latency and bandwidth.
- The receiver only needs a projection or snapshot with dedicated semantics.
- Implementations need to be swapped or tested independently via contracts.

In these cases, DTO and mapper costs are an investment to shrink change blast radius, limit data exposure, and clarify ownership.

## 8. When Should a Shared Data Type Be Kept?

Keeping a shared type can make sense when:

- Components sit inside the same module boundary and jointly own that concept.
- The data type is small, stable, and genuinely shares semantics.
- The data consists primarily of immutable value objects that expose no mutable state.
- Creating separate DTOs merely duplicates structure without isolating any reason to change.
- Measurements show mapping/allocation cost is significant with no clear maintainability or safety benefit.

For example, `Money`, `Currency`, `OrderId`, or `EmailAddress` can be shared if they are stable concepts with uniform rules across the business domain. There is no need to create `MoneyForEmail`, `MoneyForReport`, and `MoneyForBilling` just because use cases differ, if the value semantics are truly identical.

However, two types with the same fields do not necessarily share the same contract. `Money` used for business calculations may differ from `MoneyDisplay` formatted for a UI. Share when semantics and ownership are compatible, not merely because structures look alike.

## 9. Copying Data and Consistency

Creating a data copy can provide a stable snapshot for an operation, yet also creates the risk of stale copies. Suppose an order is confirmed and a DTO containing `orderNumber`, `total`, and `customerName` is sent to a queue. If the total amount changes afterward, the consumer still receives the snapshot from when the message was created.

This may be correct behavior if the event means "the order was confirmed with the total amount at that moment." Yet if the consumer needs the latest state, a snapshot may be unsuitable and it must query the data source or receive a subsequent update event.

Before copying, determine:

- Which point in time does the snapshot represent?
- Does it need to be immutable after creation?
- Which data source is the source of truth?
- How long is the copy retained and when does it expire?
- Is synchronous updating, event emission, or a refresh mechanism required?

Do not maintain multiple mutable copies of the same state without synchronization rules. Doing so creates multiple sources of truth and increases coupling in a different way: modules must know when each other's copies need updating.

## 10. Measure Performance Costs Instead of Guessing

Do not assume DTOs are always slower or always faster than entities. Outcomes depend on data size, mapping frequency, object allocations, serialization frameworks, database access, and call volume.

When performance is a concern, measure:

- Execution time of mappers with representative data.
- Number of allocated objects and garbage collector pressure.
- Payload sizes before and after narrowing.
- Query duration when projections allow fetching only required columns.
- End-to-end flow latency, including serialization and network transfer.

A small DTO can significantly cut costs by avoiding loading an entire ORM object graph or transmitting many fields over the network. Yet if every internal step creates numerous intermediate objects and deep-copies them again, total cost can rise. Measure in real contexts and optimize bottlenecks backed by evidence.

## 11. Avoiding Two Extremes in Data Design

| Extreme | Consequence | Balanced Direction |
|---|---|---|
| Sharing entities across every module | Coupling to schemas, relationships, and internal changes | Create DTOs at genuinely independent boundaries |
| Creating DTOs for every method | Too many types, mappers, and conversions | Share stable types with identical semantics |
| Deep-copying entire object graphs | High CPU/memory cost, complex circular reference and identity handling | Copy only needed fields; use immutable value objects where appropriate |
| Sharing an overly broad generic DTO | All consumers depend on one huge schema | Purpose-built DTOs per use case or contract |
| Sharing mutable objects | Changes in one place affect others | Clearly define ownership; prefer immutable data across boundaries |
| Prematurely optimizing by removing boundaries | Hard to change and test independently | Measure performance then optimize while preserving necessary contracts |

The goal is choosing just enough separation: enough to isolate distinct reasons to change, without creating conversion layers that merely duplicate structure.

## 12. Testing Mappers and Data Contracts

Tests should verify that data converts accurately and receivers rely only on published contracts.

| Test Type | What to Verify | Example |
|---|---|---|
| Mapper unit test | Needed fields map accurately and unneeded data is excluded from DTOs | `Order` produces accurate `OrderConfirmationData` |
| DTO immutability test | Snapshots cannot be mutated unexpectedly if contract requires immutability | Line item list is guarded or converted to an immutable collection |
| Contract test | DTO meets consumer schema and semantics | Event contains accurate order number, total, and currency |
| Integration test | Mapping, serialization, and transport work together | JSON payload serializes/deserializes compatibly |
| Performance test | Mapping and allocation costs fit real workloads | Measure duration and allocations on representative order counts |

Do not test mappers by locking down getter call order or loop implementation details. Verify output values, required fields, excluded fields, and data semantics. When multiple implementations exist, run shared contract tests to verify all satisfy the contract.

## 13. Decision Process for Creating a DTO or Copy

When a component is receiving large data structures, walk through these questions:

1. **What does the receiver actually need?** List the fields, behaviors, and side effects needed to complete its task.
2. **Which source decisions does it currently depend on?** Entity types, relationships, ORMs, collection structures, or state rules?
3. **Does the boundary have a reason to exist?** Do the parties have independent ownership, lifecycles, or reasons to change?
4. **What is the smallest data contract?** Use shared value objects if semantics match; use separate DTOs if purposes or lifecycles differ.
5. **What level of copying is needed?** Share immutable values, create shallow snapshots, or deep-copy only when ownership and independence require it.
6. **Who maps and owns consistency?** Pick the right use case, adapter, or query service; determine source of truth and snapshot timing.
7. **Are the costs acceptable?** Estimate DTOs, mappers, allocations, and payload counts; measure if performance matters.
8. **How do tests protect the contract?** Verify mappings, schemas, caller behavior, and swappable implementations.

If change-isolation benefits are noticeably smaller than abstraction maintenance costs, keeping a shared type can be reasonable. If one shared type forces multiple sides to change together, mapper costs are usually a worthwhile investment.

## 14. Decision Example: Reporting and Payment Services

Suppose both `ReportService` and `PaymentService` receive `Order`. Reporting needs `orderNumber`, `customerName`, and `total`; payment needs `orderId`, `total`, `currency`, and `paymentMethod`.

Do not create a single DTO holding every field for both use cases if consumers have different lifecycles and requirements. Two contracts can be defined:

```java
record OrderReportRow(
    String orderNumber,
    String customerName,
    Money total
) {}

record PaymentRequest(
    OrderId orderId,
    Money amount,
    Currency currency,
    PaymentMethod method
) {}
```

Creating two DTOs and two mappers incurs maintenance cost. However, reporting can change how customer names are displayed without affecting the payment contract; payment can add validation requirements without altering the reporting DTO. The contracts represent two different purposes, so the separation cost is justified.

Conversely, if `Money` is an immutable value object with identical semantics in both use cases, sharing `Money` avoids creating two equivalent monetary types and redundant conversion mappers.

## Remember

Creating dedicated DTOs or data models reduces coupling to internal structures, yet introduces mapping, allocation, copying, synchronization, and versioning costs. Mapping is not synonymous with deep copying; understand shared references, shallow copies, and deep copies before choosing how to pass data. Create dedicated boundaries when parties have different ownership or reasons to change, share value objects when semantics genuinely match, and copy only the data needed. Place mapping where ownership is clear, define sources of truth and snapshot timing, and test contracts alongside measuring performance when needed. Good design balances the ability to isolate change against the practical cost of data transformation.
