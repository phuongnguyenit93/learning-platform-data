# Trade-offs Between Data Autonomy, Consistency, and Transactions

When splitting a system into multiple modules or services, each component needs clear enough data ownership to evolve and deploy at its own pace. Yet business data is often interconnected. An order needs to check inventory, payment, and shipping; an account must ensure a non-negative balance; a booking must prevent two people from claiming the same seat. If each service manages its own data, coordinating changes can introduce latency, intermediate states, and partial failures.

**Data autonomy and data consistency are two goals that must be balanced against business invariants.** Increasing autonomy typically reduces direct access to another component's data and reduces deployment dependencies. In return, a workflow spanning multiple components may no longer fit within a single ACID transaction. The system must choose among local transactions, synchronous calls, asynchronous events, Sagas, read models, or other coordination mechanisms.

This lesson explains data ownership, consistency levels, transaction boundaries, and architectural options when data spans multiple components. Learners will understand how to identify invariants that need protection, choose appropriate mechanisms, handle intermediate states, design idempotency, and assess operational impact. The goal of loosely coupled design is for each component to control its own data while keeping collaboration contracts between components clear.

## 1. What Is Data Autonomy?

Data autonomy is the ability of a module or service to control its own data model, write rules, lifecycle, schema, and how data under its responsibility evolves. The data-owning component decides how to store data and protect internal invariants, while publishing how other components are permitted to read or request changes.

### 1.1. Ownership Is Not Just Owning a Database

One service can share a physical database cluster while still owning its own schema or set of tables. Conversely, two services with separate databases that both rely on a shared data file, a mutable cache, or an out-of-band write process can still be coupled.

Ownership must clarify:

- who has permission to write data;
- who defines schemas and migrations;
- who enforces invariants;
- who decides retention and archival;
- who publishes events or APIs;
- who is responsible when data is incorrect or out of sync.

### 1.2. The Data-Owning Service Must Control the Write Path

For example, the Payment Service owns payment transactions. The Order Service should not directly update the `payment_status` column in the transactions table. It sends a request or processes events according to the contract published by Payment.

If multiple services write to the same table, there is no single owner enforcing invariants. Schema or logic changes can force multiple teams to coordinate releases.

### 1.3. Data Autonomy Does Not Mean Not Sharing Data

Components can still share information through:

- query APIs;
- commands or requests;
- domain events;
- read models or projections;
- published data snapshots;
- reports or data warehouses.

The key point is that consumers receive data through a contract and know its freshness, provenance, usage rights, and consistency guarantees.

### 1.4. Data Ownership Helps Reduce Coupling

When internal schemas are encapsulated, the owner can change tables, indexes, ORMs, partitions, or storage mechanisms without forcing consumers to change along. Consumers depend on published meaning and contracts rather than implementation details.

## 2. What Is Data Consistency?

Consistency has several meanings in software systems. You need to specify whether you are referring to business invariant consistency, transactional consistency, or replicas observing the same value.

### 2.1. Business Invariants

An invariant is a condition that must always hold according to business rules. For example:

- an account balance must not be negative;
- a seat may only be sold to one order;
- total allocated quantity must not exceed sellable inventory;
- a payment must not be captured twice;
- an issued invoice's total must not be arbitrarily modified.

An invariant may involve a single aggregate or span multiple services. The scope of the invariant dictates where synchronous control is needed.

### 2.2. Consistency in ACID

In a database transaction, ACID means:

- **Atomicity:** changes within the transaction all commit or all roll back together;
- **Consistency:** the transaction preserves constraints and invariants enforced by the database/application;
- **Isolation:** concurrent transactions do not observe intermediate states per the chosen isolation level;
- **Durability:** committed data is durably persisted per the system's guarantees.

ACID does not automatically guarantee distributed invariants that lie outside the transaction boundary.

### 2.3. Consistency Across Replicas

A service may update its primary data store and emit an event so other read models update. In the interval between those two steps, replicas may differ.

This is eventual consistency: provided the system keeps operating and events are processed successfully, replicas will converge after some time. It does not mean data may stay wrong indefinitely; latency bounds, retries, and corrective mechanisms are required.

### 2.4. Consistency Must Be Defined from the Consumer's Perspective

A display screen may tolerate inventory counts lagging by a few seconds. A debit command cannot rely on a stale balance if doing so allows spending beyond the available balance.

Do not choose strong consistency or eventual consistency out of technology preference alone. Determine which actions require the latest data and the consequences of stale data.

## 3. Transaction Boundaries and ACID Scope

A transaction boundary is the scope of changes protected as a single commit/rollback unit. The wider the boundary across components, the higher the coordination and operational coupling.

### 3.1. Local Transactions

A service can typically execute a transaction against the database it owns:

~~~java
@Transactional
public OrderId placeOrder(PlaceOrder command) {
    Order order = Order.create(command);
    orderRepository.save(order);
    outboxRepository.add(OrderPlaced.from(order));
    return order.id();
}
~~~

The order and the outbox record are written in the same transaction. If the commit fails, both changes roll back. If the commit succeeds, the event can be relayed afterward.

### 3.2. Transactions Do Not Automatically Extend Across Message Brokers

A transaction annotation on a method does not make database commit and message publishing one atomic action. If the database commits and publishing fails, the system can lose the event. If publishing succeeds yet the database rolls back, consumers can receive an event that does not match committed state.

The Transactional Outbox pattern closes this common gap by saving the event in the same transaction as the data, after which a separate relay dispatches the event.

### 3.3. Transactions Across Multiple Databases

A transaction needing to update both Order and Inventory databases may require a distributed transaction or a coordination workflow. This increases dependence on a transaction coordinator, network, drivers, databases, and XA/2PC support.

Not every database or external service can participate in the same transaction. An HTTP API or payment provider typically cannot be rolled back by an application database transaction.

### 3.4. Wide Transactions Increase Coupling

When multiple services must participate in a single commit:

- components must be available and responsive within the transaction window;
- network failures can leave the transaction hanging or cause rollbacks;
- lock hold times increase;
- upgrading or deploying independently becomes harder;
- recovery and investigation become more complex.

Therefore, transaction boundaries should be as small as possible while still protecting the necessary invariants.

## 4. Synchronous Coordination When Immediate Results Are Needed

One coordination style is for the caller to invoke the data-owning service and wait for the result before proceeding. Distinguish synchronous calls from strong consistency: synchronous only describes the caller waiting for a response in the same flow; it does not automatically guarantee reading from the newest source, nor does it create an ACID transaction across services. Consistency semantics depend on how the owning service executes writes, reads, replication, and returns results.

### 4.1. Synchronous Inventory Check Example

The Order Service sends `ReserveInventory` to the Inventory Service and only confirms the order after receiving the reservation outcome.

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant I as Inventory Service
    O->>I: Reserve(orderId, items)
    I->>I: Check and reserve in local transaction
    I-->>O: Reserved(reservationId)
    O->>O: Confirm order in local transaction
~~~

Synchronous calls give the caller the reservation result within the request if Inventory responds. Inventory can enforce inventory invariants in its own transaction. The caller still needs to handle timeouts and cases where the response is lost after the reservation already committed.

### 4.2. There Is No Single ACID Transaction Across Two Services

After Inventory commits the reservation, Order might fail before recording the order. The reservation exists, yet the caller does not know the outcome. This is a partial-failure scenario that must be handled via idempotency, status queries, timeout policies, or compensation.

### 4.3. Availability Coupling

If Order must call Inventory synchronously to complete a request, Inventory becomes an availability and latency dependency on that path. When Inventory is slow or unavailable, Order may fail to complete the use case.

This can be an acceptable trade-off if confirming inventory requires an immediate outcome. Timeouts, bulkheads, circuit breakers, and appropriate error handling are required.

### 4.4. When Is a Synchronous Check Appropriate?

Usually suitable when:

- the caller needs an immediate decision;
- the invariant cannot wait for convergence;
- the API has suitable latency and availability;
- timeout behavior is well defined;
- outcomes can be queried or safely retried.

Do not use synchronous calls simply because they are easier to write when the business genuinely accepts asynchronous processing.

## 5. Eventual Consistency and Asynchronous Processing

With eventual consistency, a service updates data it owns and emits an event so other components update related state.

### 5.1. Order and Payment Example

The Order Service creates an order in `PendingPayment` state and emits `OrderPlaced`. The Payment Service consumes the event, creates a payment request, and emits `PaymentAuthorized` or `PaymentDeclined`. The Order Service updates its status based on the event.

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant B as Broker
    participant P as Payment Service
    O->>O: Save PendingPayment + Outbox
    O-->>B: OrderPlaced
    B-->>P: OrderPlaced
    P->>P: Create payment in local transaction
    P-->>B: PaymentAuthorized or PaymentDeclined
    B-->>O: Payment result event
    O->>O: Update order status
~~~

Each service maintains local transactions and owns its own data. While waiting for events, the order status is `PendingPayment`.

### 5.2. Intermediate States Must Be Modeled

Do not assume an asynchronous command returns final success immediately upon receipt. The API can return `Accepted` with an operation ID, after which the caller queries status or receives a notification.

States such as `Pending`, `Processing`, `Authorized`, `Declined`, `Cancelled`, and `Unknown` need clear meanings. UIs and consumers must know which states are transient and which are terminal.

### 5.3. Convergence Lag Is a Property to Measure

The system should define:

- normal and target maximum event latency;
- how long an operation may remain in a pending state;
- retries and backoff;
- how to detect consumer lag;
- alerts when events stall;
- reconciliation and replay procedures.

Without measurement, eventual consistency can silently turn into stale data nobody notices.

### 5.4. UX Must Reflect Consistency

A screen can show "Processing payment" instead of claiming the order is completed. A report can display its last updated timestamp. Consumers must know whether data is a snapshot or the latest state.

Do not mask pending states by showing an unconfirmed final result.

## 6. Database per Service vs. Shared Database

Database per service is a way of organizing data ownership: each service controls its own data store and other services access it through contracts. It does not strictly require each service to have a separate physical database server.

### 6.1. Shared Database with Multiple Writers

~~~mermaid
flowchart TD
    A["Order Service"]
    B["Payment Service"]
    C["Inventory Service"]
    DB[("Shared Database")]
    A --> DB
    B --> DB
    C --> DB
~~~

When multiple services write to each other's schemas or tables, ownership blurs. One migration can break multiple consumers; business logic gets duplicated in multiple places; access permissions become hard to restrict.

### 6.2. Shared Database with Clear Schema Ownership

One database cluster can hold separate schemas for each service. Database permissions allow only the owning service to write to its schema; other services use APIs or read models.

This can be a practical stepping stone before splitting physical databases. Ensure permissions, migrations, and contracts do not turn into an implicit shared schema.

### 6.3. Separate Databases Increase Autonomy Yet Raise Operational Costs

Each service may require:

- migration pipelines;
- backup and restore;
- monitoring;
- connection pools;
- credentials and permissions;
- retention and archival;
- capacity planning;
- disaster recovery.

If a system has many small modules and a lean operations team, splitting physical databases for every module can increase costs more than benefits. Clear logical ownership can be a sensible first step.

### 6.4. Read Models Are Not Shared Write Access

A service can publish data via projections or read replicas for consumers to query. Consumers only read the published copy and must not update the owner's source data.

Read models can lag and must document staleness bounds, data source, update timestamps, and rebuild rules.

## 7. Keeping Transactions Local with Transactional Outbox

Transactional Outbox is a design pattern for updating data and recording events to publish within the same service transaction.

### 7.1. The Dual-Write Problem

A common snippet:

~~~java
@Transactional
public void confirmOrder(Order order) {
    orderRepository.save(order);
    eventPublisher.publish(OrderConfirmed.from(order));
}
~~~

If the database commits yet publishing fails, consumers miss the event. If publishing succeeds yet the database rolls back, the event describes state that never existed. Because the two systems do not share a transaction, dual writes can create inconsistent state.

### 7.2. Writing the Outbox in the Same Transaction

~~~java
@Transactional
public void confirmOrder(Order order) {
    order.confirm();
    orderRepository.save(order);

    OutboxMessage message = OutboxMessage.create(
        EventId.random(),
        "OrderConfirmed",
        OrderConfirmed.from(order)
    );
    outboxRepository.save(message);
}
~~~

`Order` and `OutboxMessage` commit or roll back together. A relay reads unsent records and publishes them to the broker.

### 7.3. Relays Can Deliver Duplicates

A relay may publish a message and crash before marking it sent. Upon restart, it may resend the message. Therefore, Outbox typically provides at-least-once delivery; consumers need idempotency or deduplication.

Do not assume a message is published exactly once simply because an outbox is used.

### 7.4. Monitoring the Outbox

Useful metrics:

- count of pending messages;
- age of the oldest message;
- publish failures;
- retry counts;
- time from commit to publish;
- count of poison or dead-lettered messages.

The outbox also needs cleanup, retention, and handling policies for undeliverable messages.

## 8. Inbox, Idempotency, and Duplicate Message Handling

Message brokers and relays can deliver an event multiple times. Consumers must handle duplicates safely.

### 8.1. Inbox Pattern

The consumer persists the processed event ID alongside its data changes in one local transaction:

~~~java
@Transactional
public void handle(OrderPlaced event) {
    // insertIfAbsent is atomic and event_id has a unique constraint.
    if (!inboxRepository.insertIfAbsent(event.eventId())) {
        return;
    }

    paymentRepository.createPendingPayment(event.orderId());
}
~~~

`insertIfAbsent` performs an insert guarded against conflicts by a unique constraint on event ID. If the transaction commits, both the payment update and inbox record are saved. If it rolls back, both roll back. When the event is redelivered, the insert returns `false` and the consumer skips the duplicate. Concrete implementations can use `INSERT ... ON CONFLICT DO NOTHING` or an equivalent database mechanism.

### 8.2. Idempotency Keys

For command APIs, callers can send a stable request ID. The owning service stores outcomes keyed by that ID so repeated requests do not cause a second side effect.

Idempotency must define:

- key scope;
- retention window;
- how to handle the same key with a different payload;
- what result an in-flight request returns;
- what data is returned on retry.

### 8.3. Idempotent Does Not Mean Every Repeated Operation Is Harmless

A handler may be idempotent with respect to database state yet still send two emails or call a provider twice if side effects occur outside the transaction. Side effects must be deduplicated or managed separately.

### 8.4. Event Ordering

If two events for the same aggregate arrive out of order, a consumer could overwrite newer state with older state. Aggregate versions, sequence numbers, or optimistic concurrency can detect stale events.

Do not rely on global ordering if the broker only guarantees ordering within a specific partition or key.

## 9. Sagas for Multi-Service Workflows

When a use case spans multiple local transactions, a Saga models the sequence of steps and how to handle step failures.

### 9.1. Order Placement Example

A workflow might consist of:

1. create Pending order;
2. reserve inventory;
3. authorize payment;
4. confirm order;
5. request shipment.

Each step commits inside the service owning that data. If a step fails, the Saga coordinates the next action or compensation.

~~~mermaid
flowchart TD
    A["Create Pending Order"]
    B["Reserve Inventory"]
    C["Authorize Payment"]
    D["Confirm Order"]
    E["Request Shipment"]
    F["Release Inventory"]
    G["Void / Refund Payment"]
    H["Mark Order Failed"]
    A --> B --> C --> D --> E
    B -->|Failure| H
    C -->|Failure| F
    F --> H
    D -->|Failure| G
    G --> F
    F --> H
~~~

The diagram is a simplified illustration; compensation ordering must follow actual state and each service's capabilities.

### 9.2. Compensation Is Not a Physical Rollback

If a payment has been captured, a refund is a new transaction rather than deleting the capture transaction. If goods have shipped, you cannot assume merely changing order status makes the parcel return automatically.

Compensation must be defined in business terms, can fail itself, and requires retries or manual intervention.

### 9.3. Orchestration

An orchestrator holds Saga state and sends commands to services. This makes sequencing, timeouts, and compensation explicit, while introducing a coordinating component with its own responsibilities and dependencies.

An orchestrator should not own participants' internal data. It only manages coordination progress and Saga state.

### 9.4. Choreography

In choreography, services react to each other's events and emit subsequent events. This reduces centralized coordination, though business flows can become hard to trace when many events and consumers interact.

Clear event naming, correlation IDs, tracing, ownership, and flow documentation are essential.

### 9.5. Choosing Based on Complexity

A simple two-step flow may work well with choreography. A multi-branch workflow with timeouts and compensations can be easier to control with orchestration. Do not choose based on trends alone.

## 10. Trade-offs Between Strong Consistency and Eventual Consistency

No single consistency level fits all data. Multiple levels can coexist within the same system depending on invariants.

| Criterion | Synchronous coordination with contract-consistent outcome | Asynchronous coordination and eventual consistency |
|---|---|---|
| Result to caller | Response within the request; read/write semantics defined by contract | Usually receives accepted/pending status and outcome later |
| Latency | Depends on services in the call path | Can reply quickly and process later |
| Availability | Affected by synchronous dependencies on the critical path | Can keep accepting commands if designed to do so |
| Intermediate states | Less exposed to callers, yet partial failures still exist | Must be modeled explicitly |
| Recovery | Timeouts, retries, status queries | Event retries, replay, reconciliation |
| Coupling | Increases latency and availability coupling | Increases schema/event and operational coupling |
| Fit | Caller needs an immediate outcome and owner can enforce invariants synchronously | Workflows tolerating convergence delay |

Synchronous calls and strong consistency are not two names for the same mechanism. A synchronous API can read from a lagging replica; conversely, an event-driven system can still protect local invariants via strong transactions at the owner.

### 10.1. Strong Consistency Has Costs

Synchronous calls create dependencies on the critical path. Callers must handle timeouts, network errors, and indeterminate outcomes. As chains span more services, the probability of one slow or failing dependency grows.

### 10.2. Eventual Consistency Has Costs

The system requires state machines, event versioning, idempotency, retries, dead-letter queues, reconciliation, and UX for pending states. Operators must monitor lag and message failures.

### 10.3. Do Not Choose Eventual Consistency for Non-Compensable Invariants

If two concurrent requests can claim the same single seat, plain eventual consistency can allow overselling. Atomic reservation or concurrency control at the inventory owner is needed.

### 10.4. Do Not Use Strong Consistency for Every Read

An aggregated dashboard can tolerate data lagging a few seconds. Calling multiple services synchronously on every refresh adds latency and availability coupling without commensurate business value.

## 11. CQRS and Read Models to Reduce Query Coupling

Command Query Responsibility Segregation (CQRS) separates write-handling models from read models when their requirements diverge.

### 11.1. Write Models Are Controlled by the Owner

The service owns aggregates and invariants. Commands enter the owning service, are validated, and update state inside local transactions.

### 11.2. Read Models Are Built from Events or Projections

A consumer can build projections serving screens or reports. Projections contain only fields needed for queries and can be rebuilt from event sources if the design supports it.

### 11.3. Read Models Have Lag

Consumers must know projections update asynchronously. If a user just created an order and opens the detail view, the screen may not immediately show the new data.

Read-your-writes tokens, temporary queries to the owner, or displaying a pending/updating state can help. Never silently assume projections are always up to date.

### 11.4. Read Models Must Not Become a Second Source of Writes

If a consumer starts updating a projection and treating it as the source of truth for business logic, the system can end up with two owners for the same data. Distinguish query projections from authoritative data sources.

## 12. Defining Invariants and Placing Them at the Right Owner

Consistency decisions should start from invariants, then determine where sufficient data and authority exist to enforce them.

### 12.1. Local Invariants

For example: an order must not have a negative total. If Order owns order lines and pricing rules, the invariant should be checked inside the Order domain and Order's transaction.

### 12.2. Single-Service Invariants

For example: balances must not go negative. Account Service owns the balance and must perform the check and update within one transaction with proper concurrency control.

### 12.3. Cross-Service Invariants

For example: an order is confirmed only after inventory is reserved and payment is authorized. A local Order transaction cannot by itself protect Inventory and Payment data.

A Saga can coordinate steps, yet must define:

- intermediate states;
- success conditions;
- timeouts;
- compensations;
- terminal states;
- reconciliation when automatic recovery fails.

### 12.4. Do Not Push Invariants to Consumers

If Order reads Inventory tables directly and decides to deduct stock itself, Inventory no longer owns the invariant. Send a command to Inventory so the owner enforces the reservation.

## 13. Handling Timeouts and Indeterminate Outcomes

A network error does not prove an operation failed. The request may have reached the service and committed before the response was lost.

### 13.1. Do Not Treat Timeouts as Rollbacks

For example, Payment Service authorized a transaction yet the response never reached Order. If Order retries with a brand-new request, a second transaction may be created.

### 13.2. Use Stable Request IDs

Every business command needs an idempotency key stable across retries. The owning service stores results or processing state so repeated requests do not duplicate side effects.

### 13.3. Query Status

When outcomes are indeterminate, callers can query by request ID or operation ID. Do not issue a new command solely because no response arrived.

### 13.4. Bounded Retries

Retries require:

- distinguishing retryable from non-retryable errors;
- backoff and jitter;
- attempt caps;
- overall timeouts;
- idempotency;
- circuit breakers when dependencies fail persistently.

Unbounded retries can amplify incidents and overload an already struggling service.

## 14. Reconciliation and Remediation

In eventually consistent systems, retries are not always sufficient. Events can land in dead-letter queues, consumers can mishandle records, or two data sources can drift apart.

### 14.1. What Is Reconciliation?

Reconciliation is the process of cross-checking state across related sources, detecting discrepancies, and bringing the system to a business-acceptable state.

For example:

- Order has remained in `PendingPayment` too long;
- Payment provider reports `Authorized`;
- Order has not received the `PaymentAuthorized` event.

A reconciliation job can query Payment status by payment ID and update Order via the appropriate contract.

### 14.2. Do Not Use Jobs to Edit Data Directly Across Owners

Reconciliation jobs should call APIs or emit commands to the service owning the data needing repair. Writing directly into another service's tables creates an out-of-ownership write path and can bypass invariants.

### 14.3. Provide Audit Trails and Re-Runnability

Reconciliation should record:

- inspected entity;
- before/after states;
- source of evidence;
- action taken;
- correlation ID;
- errors and retries;
- approver if manual intervention was required.

Jobs must be idempotent or guard against applying compensations twice.

## 15. Choosing Among Coordination Strategies

No single pattern solves every need. Choose based on invariants, latency, autonomy level, and operational cost.

| Strategy | When appropriate | Primary trade-off |
|---|---|---|
| Single local ACID transaction | Data and invariants belong to one owner | Local transaction scope |
| Synchronous API | Caller needs an immediate decision | Latency and availability coupling |
| Transactional Outbox | Reliable data writes paired with event emission | Relay, duplicates, and outbox operations |
| Eventual consistency | Intermediate states and convergence are acceptable | Retries, lag, reconciliation, and UX |
| Saga orchestration | Multi-step, multi-branch workflows | Orchestrator and progress state |
| Saga choreography | Relatively simple event-driven flows | Distributed flows harder to trace |
| CQRS/read model | Read needs differ from write models | Projection lag and rebuilds |
| Distributed transaction | Cross-resource atomicity required and infra supports it | Coordinator, locks, availability, and operational complexity |

### 15.1. Distributed Transactions Are Not the Default Choice

Two-phase commit can provide atomic commits across resource managers supporting the protocol. However, coordinator and participants must coordinate; network or coordinator failures can leave transactions blocked in doubt. Many HTTP services and external providers do not participate in XA.

Consider only when atomicity is strictly necessary, systems support it, participant scope is small, and the team can operate and recover it.

### 15.2. A System Can Combine Multiple Strategies

For example:

- Account Service uses local transactions to enforce balance invariants;
- a synchronous API checks limits before a transaction;
- Outbox emits `AccountDebited`;
- Reporting updates read models asynchronously;
- a Saga coordinates payment and shipping.

Each boundary uses the mechanism suited to its invariants.

## 16. Example: Ordering, Inventory Reservation, and Payment

An order-creation use case involves three owners:

- Order Service owns orders;
- Inventory Service owns stock counts and reservations;
- Payment Service owns authorization/capture.

### 16.1. Data Partitioning

| Data | Owner | Permitted consumers |
|---|---|---|
| Order status and order lines | Order | Payment, Inventory via needed commands/events |
| Available stock and reservations | Inventory | Order via reserve/release APIs or events |
| Payment status and provider references | Payment | Order via payment commands/events |
| Order summary for dashboards | Read model/reporting | Read consumers per contract |

### 16.2. Defining Invariants

- Inventory does not allow reservations exceeding reservable stock.
- Payment does not create two authorizations for the same request ID.
- Order confirms only once required business conditions are met.
- A reservation is not held indefinitely if payment does not complete.

### 16.3. Illustrative Saga Flow

1. Order creates `Pending` and emits `OrderPlaced` via outbox.
2. Inventory receives the event, reserves stock, and emits `InventoryReserved` or `InventoryRejected`.
3. If reservation fails, Order transitions to `Rejected` or `OutOfStock`.
4. If reservation succeeds, Payment receives an authorize command.
5. Payment emits `PaymentAuthorized` or `PaymentDeclined`.
6. If authorization succeeds, Order transitions to `Confirmed` and emits `OrderConfirmed`.
7. If authorization fails, Inventory receives `ReleaseReservation`; Order transitions to `PaymentFailed` after state is handled.

### 16.4. Mid-Flight Failure States

If Payment authorized yet Order missed the event, the Saga may remain pending. Reconciliation queries Payment by ID to determine the outcome, then proceeds or compensates.

If Inventory already released stock yet the event is redelivered, consumers need idempotency so stock is not adjusted twice.

### 16.5. User Experience

The order-creation API can return an operation ID and `Pending` status. The client can poll or receive a notification when status transitions. Do not return "confirmed" before confirmation conditions are truly fulfilled.

## 17. Evaluating Operational Costs and Risks

Data autonomy can reduce development coupling while increasing operational work. Factor those costs into decisions.

### 17.1. Costs of Distributed Data

- multiple databases and schemas;
- multiple migrations;
- separate backups/restores;
- monitoring and alerts;
- message brokers and consumers;
- retries, dead-letter queues, and replays;
- reconciliation;
- distributed tracing;
- cross-team incident handling.

### 17.2. Costs of a Shared Database

- schema changes require coordination;
- write permissions are hard to separate;
- migrations can impact multiple services;
- business logic may be duplicated;
- hard to deploy or swap databases independently;
- one database outage affects many components.

### 17.3. Costs of Synchronous Coupling

- dependencies must be available on the critical path;
- cumulative latency;
- timeouts and retries;
- circuit breakers and bulkheads;
- handling indeterminate outcomes;
- multi-service integration testing.

### 17.4. Costs of Eventual Consistency

- state machines and intermediate states;
- event schemas/versioning;
- idempotency and deduplication;
- outbox/inbox;
- lag monitoring;
- reconciliation;
- UX for pending and eventual updates.

### 17.5. Comparing Total Cost

Do not compare only database counts or API counts. Also weigh:

- development time;
- number of teams requiring coordination;
- deployment complexity;
- recoverability;
- investigation cost;
- data risk;
- compliance and security costs.

## 18. Common Mistakes

### 18.1. Splitting Databases Without Splitting Ownership

Two services have separate databases yet still modify each other's data via batches or shared credentials. Ownership exists only on diagrams.

### 18.2. Using a Shared Database as an API

Consumers read and write internal tables out of convenience. Schemas become implicit contracts and every migration requires coordination.

### 18.3. Choosing Eventual Consistency for Everything

Some invariants like preventing overselling stock must be protected immediately at the owner. Eventual consistency does not automatically prevent race conditions.

### 18.4. Choosing Synchronous Calls for Every Query

Dashboards or reports can tolerate slightly stale read models. Calling multiple services on every read creates unnecessary latency and availability coupling.

### 18.5. Treating Event Publication as Business Completion

A published event may only mean one step completed. Consumers must know whether the event is `OrderPlaced`, `PaymentAuthorized`, or `OrderConfirmed`. Event names must reflect the business event that occurred.

### 18.6. Failing to Model Pending States

If a system only has `Success` and `Failure`, timeouts or async processing can be misclassified. Unknown or in-progress states are needed where appropriate.

### 18.7. Retrying Without Idempotency

Retries after timeouts can create duplicate transactions or side effects. Idempotency must be enforced at the service executing the action.

### 18.8. Treating Compensation as Rollback

Refunding, releasing reservations, or cancelling shipments are new business actions and can fail. They require retries, auditing, and exception handling.

### 18.9. Lacking Reconciliation

Dead-lettered messages or dropped consumers can leave states diverged indefinitely. Detection and reconciliation mechanisms are needed.

### 18.10. Choosing Distributed Transactions Just to Avoid Designing State

Distributed transactions carry infrastructure and availability costs. They do not replace defining owners, contracts, timeouts, and recovery.

### 18.11. Read Models Becoming a Second Source of Truth

Consumers mutate projections and use them to decide invariants instead of the owner. This blurs ownership and can create conflicting data.

## 19. Process for Choosing Consistency and Transaction Boundaries

When designing a workflow spanning data owned by multiple components, proceed in order:

1. **List the data:** identify each aggregate, table, and source of truth.
2. **Assign owners:** who has write permission and upholds invariants?
3. **Write down invariants:** which conditions must never be violated?
4. **Determine invariant scope:** local to one owner or spanning multiple owners?
5. **Classify actions:** is an immediate outcome needed or is asynchronous processing acceptable?
6. **Set transaction boundaries:** keep local changes in the smallest transaction sufficient to protect invariants.
7. **Choose coordination contracts:** commands, queries, events, or read models.
8. **Handle dual writes:** consider outbox/inbox when databases and brokers must coordinate.
9. **Design states:** pending, success, failure, unknown, and compensation.
10. **Design idempotency:** protect against retries and duplicates.
11. **Define recovery:** retries, dead-letter queues, replays, reconciliation, and manual intervention.
12. **Measure lag:** set SLOs for event lag and workflow completion time.
13. **Test failure paths:** timeouts, crashes, duplicates, out-of-order events, and partial failures.
14. **Assess operations:** monitoring, tracing, ownership, and runbooks.
15. **Review trade-offs:** weigh autonomy gains against consistency and operational costs.

## 20. Design Review Checklist

Before choosing a shared database, database per service, synchronous API, or event-driven workflow, ask:

- [ ] Does every dataset have a clear owner?
- [ ] Who has write permission and who only has read access?
- [ ] Which invariants must be protected immediately?
- [ ] Do invariants sit within one service or span multiple owners?
- [ ] Are transaction boundaries extending across a network?
- [ ] Can consumers tolerate stale data?
- [ ] How are pending and unknown states represented?
- [ ] Do synchronous APIs have suitable timeouts and availability budgets?
- [ ] Do events have schemas, versions, semantics, and owners?
- [ ] Are dual writes handled via outbox or an equivalent mechanism?
- [ ] Do consumers have idempotency and deduplication?
- [ ] Are read-model ordering and consistency defined?
- [ ] Does the Saga have clear compensation and recovery?
- [ ] Is there reconciliation for non-converging states?
- [ ] Can schemas change without forcing simultaneous releases across multiple services?
- [ ] Do operational costs fit the team's capacity?

## 21. Key Takeaways

- Data autonomy is control over schemas, writes, invariants, and lifecycles—not merely having a separate database.
- Business invariants must reside with the owner that has sufficient data and authority to enforce them.
- Local ACID transactions protect changes within one transaction boundary; they do not automatically cover message brokers or external services.
- Synchronous APIs provide direct outcomes while introducing latency and availability coupling.
- Eventual consistency increases autonomy yet requires intermediate states, retries, idempotency, monitoring, and reconciliation.
- Transactional Outbox helps coordinate database commits with event emission; consumers still need to handle duplicates.
- Sagas coordinate local transactions; compensation is a new business action rather than a physical rollback.
- CQRS/read models aid querying and reduce read coupling yet introduce lag and do not replace authoritative data sources.
- Choose consistency levels based on invariants and business consequences rather than applying one strategy system-wide.

Good design places data and invariants at the appropriate owner, keeps transactions local when possible, and publishes coordination contracts with explicit consistency levels. As a result, components can change autonomously while the system maintains control over intermediate states, partial failures, and business correctness.
