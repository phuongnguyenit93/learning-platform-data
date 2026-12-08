# Choosing Protocols by Latency, Consistency, and Coupling

> In microservices systems, there is no single “best” option across all flows among REST, gRPC, message queues, publish/subscribe, or event streaming. You must select the **specific interaction pattern and protocol based on business requirements**: how soon the caller needs the result, how consistent the data must be, whether components must be available simultaneously, and who owns the final decision.

This lesson focuses on decision-making when designing **inter-service communication models**. Engineers need to distinguish what a protocol supports from the real guarantees of the overall business flow: using a message broker does not automatically produce proper eventual consistency, and using synchronous HTTP does not automatically create consistent transactions across databases.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **synchronous communication (synchronous request/response)**, **asynchronous communication (asynchronous command/event/message)**, and **streaming**.
2. Analyze three decision dimensions: **latency**, **consistency**, and **coupling**.
3. Choose REST/HTTP, gRPC, message queues, publish/subscribe, or event streams per use case rather than uniformly across the entire system.
4. Distinguish consistency across **business invariants**, **local transactions**, **projection read data**, and **cross-service workflows**.
5. Design appropriate timeouts, retries, idempotency, event schemas, outboxes, dead-letter handling, and flow observability.
6. Explain trade-offs through scenarios involving ordering, inventory reservation, payment, notifications, and reporting updates.

## 2. Three Foundational Questions Before Choosing Technology

A microservices diagram typically shows service boxes and arrows exchanging data. To turn a diagram into engineering decisions, ask:

**Question 1 — When does the caller need to know the result?**  
For example, when a customer clicks “Place Order”, the UI may need immediate confirmation that the request was accepted, while delivery completion cannot happen immediately. Some steps have tight latency thresholds; others can run seconds or minutes later.

**Question 2 — Which state must be immediately right, and which state may update with a delay?**  
Preventing stock over-reservation may require a consistent transaction within Inventory. Meanwhile, revenue reports can lag by a few seconds. Not every screen needs to read the freshest data from every service.

**Question 3 — Must both systems be running and deployed together?**  
A synchronous call usually requires the receiver to be ready to respond within a time limit. A message queue can decouple when a producer sends from when a consumer processes; yet coupling can still exist through schemas, event semantics, ordering, and business processes.

These are three **relatively independent analytical axes**. Avoid mechanical rules like “low latency always means REST”, “strong consistency always means gRPC”, or “loosely coupled just means use Kafka”. Consistency belongs to **business behavior and state management mechanisms**, while the protocol is only one part of the design.

## 3. Separating Concepts: Interaction Pattern vs. Transport Protocol

An **interaction pattern** describes how parties coordinate:

- **Request/response:** caller sends a request and expects a reply to decide the next step.
- **Tracked fire-and-forget:** caller sends a command and receives an ACK confirming receipt; completion arrives later or is queried separately.
- **Publish/subscribe:** publisher announces an event; multiple subscribers process it for their own purposes.
- **Point-to-point queue:** producer places a work item on a queue; one consumer in a competing group processes it.
- **Streaming:** exchanges a continuous sequence of data over time—server streaming, client streaming, bidirectional, or an event log.
- **Batch/file transfer:** exchanges data in batches over windows not requiring immediate replies.

**Protocol/transport** is how the pattern is implemented: HTTP/1.1 or HTTP/2, REST/JSON, gRPC/Protocol Buffers, AMQP, Kafka protocol, WebSocket, Server-Sent Events (SSE), and others.

A typical REST API uses request/response, yet HTTP also supports streaming or merely acknowledging receipt with 202 Accepted. gRPC provides unary request/response and streaming modes. Kafka is a distributed log platform for durable record streams, not an RPC protocol itself. RabbitMQ offers queue/routing models suited to many job-dispatch problems; each broker has specific limits and behaviors.

**Decide based on interaction needs first; choose fitting technology second.**

## 4. Comparing Common Options

| Option | Primary pattern | Perceived latency | Consistency characteristics | Coupling & trade-offs |
| --- | --- | --- | --- | --- |
| **REST/HTTP + JSON** | Request/response | Can be fast; subject to network latency and server work | Caller learns outcome from response, but cross-service transactions are not automatic | Easy to integrate and test; temporal coupling when caller needs a reply |
| **gRPC unary** | Request/response over HTTP/2 + Protobuf | Often fits high-efficiency calls; depends on real workload | Like RPC: no automatic atomic commits across databases | Typed contracts, good streaming/deadlines; requires schema & tooling compatibility |
| **gRPC streaming** | Long-lived data streams | Good for continuous messages; needs flow & backpressure control | Each message still needs ordering, idempotency, and durability if required | Long-lived connections; more complex observability & operations |
| **Message queue** | Asynchronous work/command | Acceptance ACK can be fast; true completion happens later | Often needs intermediate states, retries/idempotency; ordering depends on broker/config | Reduces timing dependency; adds delayed processing & broker operations |
| **Pub/sub event** | One-to-many notification | Producer does not wait for each consumer to finish | Downstream converges over time; requires defined event contracts | Flexible subscriber addition, yet prone to semantic and data coupling |
| **Event streaming/log** | Event stream with offsets, replay, group processing | Fits high throughput & reprocessing; latency depends on config & load | Ordering within broker guarantees; cross-system consistency still needs handling | Useful for projections, analytics; complex operations & schema design |
| **WebSocket / SSE** | Real-time push to clients | Fits continuous updates | Authoritative state still needs backend storage & control | Long-lived connection management; does not replace domain messaging |
| **Batch transfer** | Periodic sync, batch processing | Unsuitable for immediate interactive responses | Accepts published delay window | Simple and economical for non-real-time integrations |

The table describes tendencies, **not benchmarks**. No protocol is always fastest under every condition; results depend on byte size, request count, hops, serialization, network, connection count, broker topology, CPU, DB, and runtime configuration.

## 5. Axis One: Latency and Deadlines

### 5.1. Latency is the budget of the entire execution path

Suppose a checkout request traverses API Gateway, Ordering, Pricing, and Inventory:

~~~text
Browser
  |
  v
API Gateway
  |
  v
Ordering ----> Pricing
  |
  +----------> Inventory
  |
  v
Response to browser
~~~

User-facing latency includes network, processing, queuing, serialization, connection acquisition, and downstream calls. If Ordering calls Pricing and waits for it before calling Inventory, both costs lie on the **sequential critical path**. If the two calls are truly independent and run in parallel, completion time approaches the slower branch plus overhead, at the cost of higher concurrency and downstream load.

Simple estimation formula for sequential calls:

~~~text
T_total ~= T_gateway + T_ordering_local
         + T_pricing_rpc + T_inventory_rpc
         + T_db + T_other_overheads
~~~

This is a conceptual sketch, not an exact measurement identity. Every component has a latency distribution, not a constant value.

Illustrative example:

~~~text
Gateway overhead             10 ms
Ordering local computation   15 ms
Pricing call                 45 ms
Inventory call               65 ms
DB operation                 35 ms
Other overhead               15 ms
---------------------------------
Rough sequential estimate   185 ms
~~~

These numbers only illustrate budgeting. You cannot derive total p95/p99 by summing individual call p95/p99 values. Measure end-to-end traces under representative load and account for tail distributions.

### 5.2. Latency SLO, timeout, and deadline

An **SLO (service level objective)** is a target measuring experience or behavior, such as “99% of quote requests return within 300 ms under defined load”. A **deadline** is the absolute expiration point of valid work for a task; a **timeout** is the wait limit for a specific operation.

If the frontend needs a result in 800 ms, do not configure every downstream RPC timeout to 3 seconds with four retries. Total retries would exceed the deadline, tie up thread/connection pools, and trigger retry storms.

Hypothetical budget allocation example:

~~~text
Client request deadline: 800 ms
  Gateway + auth:          80 ms
  Ordering local + DB:    160 ms
  Downstream calls:       400 ms
  Serialization/margin:   160 ms
~~~

Downstream timeouts must fit within the request’s remaining budget; deadlines should be propagated or derived consistently across layers. Account for connect timeout, read timeout, pool acquisition timeout, and cancellation. Retries only make sense for transient errors when the operation is safely repeatable and time remains.

### 5.3. What belongs on the response critical path?

When a customer places an order:

- **Needed on the critical path:** validate the request, enforce order-placement policy preconditions, return the appropriate acceptance/order state.
- **Can be deferred:** send confirmation email, update internal dashboards, sync recommendations, write to data warehouse.
- **Depends on business rules:** reserve stock, confirm payment, validate coupons, or evaluate fraud. Some businesses only allow confirming an order after these steps; others accept an order in PENDING state and process further asynchronously.

Do not move a step to async merely for fast API replies if the product promises “order paid and stock guaranteed”. A 202 Accepted / “processing” response must differ semantically from 201 Created / “confirmed” when guarantees are not yet secured.

### 5.4. Low latency does not equal synchronous

A well-tuned message worker can finish quickly; a synchronous RPC can stall on a connection pool or DB. The question is whether the caller **needs to wait for the result immediately** and which failure model the system tolerates. Use real latency distributions to decide.

## 6. Axis Two: Consistency and Invariant Ownership

### 6.1. Three categories of state

**Category A — Invariants that must always hold where data is owned.**  
For instance, Inventory must never accept two reservations that push committed stock above the allowed threshold. Synchronous coordination inside Inventory—such as database transactions, locks, or atomic conditional updates—is needed per design. Putting a message broker in front of Inventory **does not replace** local invariant protection.

**Category B — Business workflows spanning multiple services.**  
For example, Order, Inventory, and Payment must coordinate to confirm a transaction. One local transaction cannot perform an atomic commit across independent databases. Intermediate states and a **Saga / process manager / orchestration** mechanism are typically required, along with compensations and reconciliation on failure.

**Category C — Derived read data.**  
For instance, a revenue dashboard or order history on a support screen may lag by a few seconds if the business allows it. These are good candidates for event-driven projections or asynchronous synchronization.

Instead of asking broadly “does the system need strong consistency?”, ask: **which specific invariant must never break; who owns that decision; how long may other parts see stale data?**

### 6.2. Distinguishing strong consistency and eventual consistency

**Strong consistency** within a defined scope allows readers to observe state under a defined recency/ordering guarantee. At the database level, specify the exact isolation level, linearizability, or mechanism; avoid saying “strong” without defining it.

**Eventual consistency** means replicas/projections may temporarily diverge and will converge to an appropriate state as updates and processing continue successfully under necessary assumptions. It **does not mean inconsistencies fix themselves without design**. Replay, retries, dead-letter handling, drift monitoring, and reconciliation are mandatory.

Suppose an Order was just CONFIRMED:

- Ordering has committed the official order state.
- Search or Customer Support projections may not show the new order for 1–2 seconds.
- UI can fetch directly from Ordering or display “syncing”.
- Reports must not assume “no order exists” simply because a consumer has not processed the event yet.

Stale-read tolerance must be **agreed upon as a business requirement**, not applied implicitly to every screen.

### 6.3. Protocol does not determine consistency level

REST/gRPC returning an immediate response can still serve stale cached state. Conversely, an event-driven pipeline can enforce invariants strictly if all mutation commands flow through a single owner with serialized handling and proper transactions.

Conversely, sending synchronous requests from Ordering to Inventory does not create an ACID transaction spanning both databases. If Order saves and Inventory fails, clear states and business behaviors are required.

**Rule:** enforce invariants in the right context; choose protocols to coordinate contexts under acceptable latency and failure semantics.

## 7. Axis Three: Coupling

Coupling between services has multiple dimensions:

| Coupling dimension | Evaluation question | Design to reduce coupling |
| --- | --- | --- |
| **Temporal coupling** | Does the consumer need the provider online simultaneously? | Queues, durable request storage, process results after dependency recovers |
| **Availability coupling** | Does a provider error immediately fail the consumer’s request? | Timeouts, circuit breakers/bulkheads, valid fallbacks, critical-path tiering |
| **Schema coupling** | Does adding/editing a field force simultaneous consumer updates? | Versioned contracts, compatible evolution, contract tests |
| **Semantic coupling** | Must the consumer understand the provider’s internal rules and states? | Clear domain events, avoid leaking entities, anti-corruption layer |
| **Deployment coupling** | Must two services deploy in lockstep on every change? | Backward/forward compatibility, phased rollout |
| **Data coupling** | Does the consumer read/write the provider’s schema directly? | Data ownership, contract-based APIs/events/projections |
| **Operational coupling** | Does resource exhaustion in one service starve another? | Resource isolation, concurrency limits, queues, backpressure |

### 7.1. Synchronous RPC has temporal coupling

In a typical request:

~~~text
Ordering --(HTTP/gRPC request)--> Pricing
Ordering <--(response)----------- Pricing
~~~

Ordering requires Pricing to respond on time if pricing is mandatory. This is **temporal coupling**. It can be entirely appropriate when business rules demand an immediate decision, such as showing a customer a fresh quote before confirmation.

Do not try to eliminate every synchronous call; instead minimize sequential RPC chains, enforce deadlines, avoid circular calls, and keep only truly required dependencies on the critical path.

### 7.2. Async messaging reduces temporal coupling but adds other responsibilities

~~~text
Ordering -> [Durable queue] -> Email Worker
                       |
                 retry / dead letter
~~~

Ordering can commit its transaction and proceed without Email Worker being online. The queue holds messages for the worker to process later. However:

- The broker must accept and durably store messages per proper configuration.
- Messages need clear identifiers, schemas, and semantics.
- Workers must handle duplicate deliveries and retries.
- Producers need to guarantee events are published when transactions commit.
- Queue lag, dead letters, prolonged failures, and recovery must be monitored.

Async **decouples execution timing**, but does not erase schema or semantic coupling. An OrderUpdated event carrying an entire internal entity still forces consumers to understand Ordering internals.

### 7.3. Events and commands differ

A **command** asks a responsible party to perform something, e.g., ReserveStock(orderId, sku, quantity). The receiver can reject it due to business rules or current state.

An **event** announces what happened, e.g., OrderConfirmed(orderId, confirmedAt) or StockReserved(reservationId, orderId). An event does not inherently mean “the consumer must do this task” unless contracts and business workflows define that reaction.

Note:

~~~text
Command:    ReserveStock
Meaning:    "Please try to reserve this quantity of stock."

Event:      StockReserved
Meaning:    "Stock reservation succeeded."

Event:      OrderConfirmed
Meaning:    "The order has been confirmed under Ordering policy."
~~~

If events are vaguely named like DatabaseRowChanged, consumers often have to infer business meaning from storage structure; coupling increases.

## 8. When to Use REST/HTTP?

REST/HTTP + JSON typically fits **public APIs, web/mobile clients, BFFs, data queries, commands needing direct responses**, and integrations requiring broad interoperability.

Examples:

- Frontend requests Product Catalog for product details on a detail page.
- Ordering needs Pricing to return a live quote before showing the confirmation screen.
- An admin system sends a state-change command expecting an immediate result.
- A gateway calls a backend with a stable HTTP contract.

Advantages: broad ecosystem, easy debugging with HTTP tools, clear status codes, controlled caching for GET, and seamless browser and cross-system interoperability.

Limitations:

- Easy to build long synchronous call chains that increase latency and failure blast radius.
- 200 OK only means the request was processed per contract—**not** that an entire distributed workflow finished.
- Retrying non-idempotent POSTs can duplicate operations.
- Does not automatically manage cross-database consistency.

### 8.1. Use semantically accurate status codes

For a task that **completed with a result**, 200/201 responses fit the API contract. For a task **accepted for later processing**, 202 Accepted is standard, accompanied by an operationId or status endpoint. For validation failures, conflicts, expirations, or unmet preconditions, design clear responses instead of turning everything into 500.

Example:

~~~http
POST /api/orders
Content-Type: application/json
Idempotency-Key: req-1001

{"customerId":"C-01","items":[{"sku":"SKU-7","quantity":2}]}
~~~

If order creation completes immediately:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"orderId":"O-1001","status":"CONFIRMED"}
~~~

If only accepted:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"orderId":"O-1001","status":"PENDING"}
~~~

The two responses express different business promises. Do not return CONFIRMED simply because a message entered a queue before Inventory guaranteed the reservation.

## 9. When to Consider gRPC?

gRPC typically fits **internal service-to-service RPC**, where typed contracts and serialization/streaming efficiency add value. Protocol Buffers define messages and methods cleanly; HTTP/2 supports multiplexing and streaming. For high-call workloads or small payloads it can be efficient, though it is **not faster than HTTP/JSON by default in every scenario**.

Illustrative unary gRPC contract:

~~~proto
syntax = "proto3";

package inventory.v1;

service InventoryReservations {
  rpc ReserveStock (ReserveStockRequest) returns (ReserveStockReply);
}

message ReserveStockRequest {
  string command_id = 1;
  string order_id = 2;
  string sku = 3;
  int32 quantity = 4;
}

message ReserveStockReply {
  string reservation_id = 1;
  bool accepted = 2;
  string rejection_reason = 3;
}
~~~

When evaluating gRPC, check:

- Do clients/servers support versioning, Protobuf tooling, and deadline propagation?
- Is streaming actually needed, or only unary RPC?
- Do long-lived connections, load balancers, proxies, and observability work properly?
- Do browsers need direct access (potentially requiring a gateway/gRPC-Web depending on environment)?
- Do benchmarks show tangible gains in p50/p95/p99, CPU, payload size, and throughput?
- Do operations guarantee idempotency and clear business error semantics?

**gRPC does not remove RPC temporal coupling.** If Pricing is offline, Order still must decide whether to wait, apply a valid fallback, or return an error—even with Protobuf serialization.

## 10. When to Use a Queue for Asynchronous Work?

Message queues suit work that can be accepted first and processed later, requiring **spike buffering**, retries, or decoupling producer/worker lifecycles.

Examples:

- Sending emails, SMS, or push notifications after order confirmation.
- Generating PDFs/invoices in the background when customers do not need the PDF before receiving order confirmation.
- Generating thumbnails, indexing, and data enrichment.
- Synchronizing data across systems running at different processing speeds.
- Executing workflow steps with a PENDING state and asynchronously published outcomes.

Flow:

~~~text
Order transaction
      |
      v
Outbox record in Ordering DB
      |
      v
Outbox publisher ---> [Durable broker] ---> Notification worker
                                           | success: ACK
                                           | transient failure: retry
                                           | poison/invalid: DLQ + alert
~~~

### 10.1. Queues do not mean once-only processing

Many broker setups use **at-least-once delivery**: a message can be redelivered if a consumer processed it but the ACK was lost. Consumers therefore need idempotency, such as unique constraints on eventId or commandId.

Some platforms offer delivery/transaction features labeled “exactly once”, but the guarantee scope is usually bounded to a specific broker or topology. Do not assume “payments happen exactly once” system-wide merely from a broker setting. **Business exactly-once effects** require idempotency, uniqueness, and reconciliation at the business owner.

### 10.2. Message order is not global order by default

Messages for the same order may need ordering; different orders can run concurrently. Partition/key configs, consumer groups, and batching must match the desired ordering scope. During retries, older messages may arrive late; consumers should check version/sequence or current state rather than assuming strict global arrival order.

### 10.3. Retries and DLQs

Retries fit **transient** errors: dependency unavailable, network timeout, overload. However, malformed schemas or permanent invariant violations may never succeed if retried indefinitely. Enforce retry limits, backoff, dead-letter queues (DLQs), alerting, replay tooling, and auditability preservation.

**Routing to a DLQ is not business completion.** An order stuck in PENDING due to a failed message must be tracked and resolved, including compensation or controlled intervention.

## 11. When to Use Publish/Subscribe and Event Streaming?

Pub/sub fits when one event has multiple consumers with independent **processing purposes**:

~~~text
OrderConfirmed
    |
    v
[Event broker / event log]
    |------------> Notification: send confirmation
    |------------> Analytics: update sales projection
    |------------> Loyalty: grant points
    +------------> Fulfillment: prepare packing request
~~~

The producer simply publishes the fact “Order is CONFIRMED by Ordering’s definition”. Notification, Analytics, Loyalty, and Fulfillment consume according to their own logic.

**Benefits:** adding new subscribers may require no changes to Ordering’s synchronous control flow; background processing load is isolated from checkout response times.

**Trade-offs:** consumers advance with lag; events can duplicate, redeliver, or arrive out of order; schema changes must remain compatible; cross-consumer workflows become hard to observe without tracing and correlation.

### 11.1. Where are event logs/streaming useful?

Platforms like Kafka fit cases with multiple event streams, high throughput, consumer groups, replay, and projection processing. Topics can be partitioned by key and track consumption via offsets.

Still, before adopting Kafka, ask: are long retention, replay, multiple independent consumer groups, or high throughput genuinely required? For simple email jobs, a lightweight queue or managed worker mechanism may be simpler.

**Brokers and protocols cannot fix a bad event model.** If every consumer must parse a CustomerRowUpdated payload containing 60 JPA columns, the architecture remains coupled to storage schemas.

### 11.2. Publishing events after commit: the dual-write problem

The following code fails if an error occurs between the two steps:

~~~text
1. INSERT/UPDATE order in database.
2. Publish OrderConfirmed to broker.
~~~

If the database commits but publishing fails, consumers miss the event. If publishing succeeds before commit and the transaction rolls back, consumers process an order that was never confirmed.

**Transactional outbox** is a common solution:

~~~text
Local DB transaction:
  UPDATE orders SET status = 'CONFIRMED' WHERE id = ...
  INSERT INTO outbox(event_id, type, payload, created_at) VALUES (...)
COMMIT

Independent publisher:
  Read unpublished outbox
  Publish to broker
  Mark published / checkpoint safely
~~~

The outbox links authoritative state changes with **recording the intent to publish** inside the same local transaction. The publisher can still emit duplicates on retry, so downstream consumers still need idempotency. An outbox does not make consumer databases commit atomically together.

## 12. Consistency in an Order Transaction

Suppose placing an order requires price checks, stock reservation, and payment processing. No single ordering is optimal for every business. Here is **one illustrative design**:

~~~text
Browser
  |
  | PlaceOrder
  v
Ordering
  |-- synchronous PriceQuote ---> Pricing
  |<-- quote with validity ------
  |
  | Local transaction: create Order(PENDING), store process state
  |
  | Publish ReserveStock command via outbox
  v
Message broker ------------------> Inventory
                                    |
                                  Reserve stock
                                    |
                        StockReserved / StockRejected
                                    |
                                    v
                          Ordering process manager
                                    |
                          if reserved -> initiate Payment
                                    |
                                Payment result
                                    |
                     OrderConfirmed / OrderFailed
                                    |
                          downstream notifications
~~~

### 12.1. Why can price quoting be synchronous?

In this example, the UI wants to show the final total before the customer agrees, so the quote is needed within an interactive latency budget. Request/response makes sense, whether REST or gRPC is chosen based on client, contract, and workload.

### 12.2. Why can stock reservation be asynchronous?

If the business accepts a PENDING order while inventory confirms reservation, Ordering avoids holding an HTTP connection open for the whole workflow. ReserveStock is persisted via outbox; Inventory processes it and emits the outcome. However, the UI must show “processing”, provide status polling or push updates, and enforce clear expiration rules.

**If product policy requires instant stock confirmation before displaying success**, Order can use synchronous RPC on the critical path instead of async. Decide by business requirements, not event-driven slogans.

### 12.3. Where does oversell prevention live?

Inventory must guarantee that reservation is atomic within the data it owns: checking and updating stock with proper concurrency control. Sending a command from Ordering via queue or HTTP **cannot be treated as guaranteed stock** until Inventory confirms it.

### 12.4. Preventing double payment

Payment needs a stable idempotency key for the same payment intent. If Payment’s response times out after succeeding, Ordering must not create a new payment attempt and charge again. It must query status, consume durable events, or reconcile per contract. Prolonged failures require reservation-release or refund compensation policies where applicable.

## 13. A Mixed Flow Can Be a Good Design

You do not have to choose “all REST” or “all Kafka”. Real systems commonly combine:

- **HTTP/REST** for public APIs, display queries, and commands needing quick feedback.
- **gRPC** for selected internal typed RPCs or continuous streaming when measured needs justify it.
- **Queues** for background jobs and commands allowed to run later.
- **Domain events over pub/sub/streams** for projections and multi-consumer coordination.
- **SSE/WebSocket** for browser-facing status updates.
- **Batch** for reconciliation, reporting, or non-real-time integrations.

Example:

~~~text
[Browser]
   | REST PlaceOrder
   v
[Ordering API] ---- REST/gRPC PriceQuote ---> [Pricing]
   |
   +---- Outbox -> queue ReserveStock ------> [Inventory]
   |                                            |
   |<--- event StockReserved/Rejected ----------+
   |
   +---- command CapturePayment --------------> [Payment]
   |                                            |
   |<--- event PaymentCaptured/Failed ----------+
   |
   +---- event OrderConfirmed -------------> [Notification]
   |                                       -> [Analytics]
   +---- SSE OrderStatus ------------------> [Browser]
~~~

Having multiple protocols does not automatically make a system better. Every choice requires specific justification around latency, consistency, coupling, operability, and team capability.

## 14. Choosing a Protocol Through a Question Framework

When designing a communication arrow between two contexts, answer in order:

### Step 1 — Is this a query, command, or event?

- **Query:** who owns canonical data, and does the caller need the result right away?
- **Command:** who has authority to accept/reject the change? Is the result needed immediately or allowed later?
- **Event:** what happened; which consumers care; does it need durable publication?

Do not substitute technology names for business semantics.

### Step 2 — How long can the user or system wait?

Write measurable bounds: “p95 under 300 ms for price quotes” or “PDF invoice ready in 30 seconds” are testable requirements. “As fast as possible” is insufficient for design.

If work must finish within a very short request window, favor local logic or RPC with a tight deadline. If deferred processing is acceptable, consider a queue. Distinguish **acceptance ACK time** from **business completion time**.

### Step 3 — Where is strong consistency required, and how much staleness is allowed?

Identify invariants, data owners, transaction commit points, who needs the final outcome, and acceptable projection lag. If business rules demand two operations be atomic across a boundary, revisit the boundary or design a compensating workflow; do not expect a protocol to solve it implicitly.

### Step 4 — Must the receiver be online immediately?

If not, and requests can be durably stored, async reduces temporal coupling. If an immediate decision confirmation is needed, RPC is usually more direct. Where fitting, HTTP 202 with an operationId can front an async workflow.

### Step 5 — How many consumers exist and how independent are they?

A single worker job fits a queue. An event with multiple independent consumers usually fits pub/sub or a stream. A caller needing a typed reply fits request/response.

### Step 6 — What are the data volume and shape?

Measure request rate, message size, hop count, payload compression, throughput, p95/p99, backlog, and serialization overhead. Consider gRPC/streaming when data volume and contract needs demonstrate real gains—not just because someone heard it is “faster”.

### Step 7 — Can the team operate it?

Brokers require monitoring, recovery, retention, partitions, keys, DLQs, and schema governance. RPC requires timeouts, connection pooling, observability, and client compatibility. Choose a model the team can deploy and troubleshoot reliably.

### Step 8 — How are contracts evolved and tested?

For REST/gRPC, establish contract compatibility and consumer/provider tests. For events, establish schema evolution, semantics, and replay/backfill strategies when consumers change. Never force simultaneous deployments across services just because an unrelated field changed.

## 15. Java/Spring Boot Example: Synchronous Call with Clear Boundaries

In an Ordering Context, the domain/application may only know a pricing port:

~~~java
package example.ordering.application;

import java.util.List;

public interface PricingPort {
    PriceQuote getQuote(PriceQuoteRequest request);
}

public record PriceQuoteRequest(
        String customerId,
        List<Line> lines) {
    public record Line(String sku, int quantity) {}
}

public record PriceQuote(
        String quoteId,
        String currency,
        long totalMinorUnits,
        long expiresAtEpochMillis) {}
~~~

An adapter can call Pricing via Spring RestClient:

~~~java
package example.ordering.infrastructure.pricing;

import example.ordering.application.*;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class HttpPricingAdapter implements PricingPort {
    private final RestClient restClient;

    public HttpPricingAdapter(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("https://pricing.internal")
                .build();
    }

    @Override
    public PriceQuote getQuote(PriceQuoteRequest request) {
        return restClient.post()
                .uri("/v1/quotes")
                .body(request)
                .retrieve()
                .body(PriceQuote.class);
    }
}
~~~

This snippet only illustrates **the interaction path and adapter layering**. In production, configure appropriate HTTP client timeouts, service-to-service authentication, TLS, HTTP and business error handling, tracing, circuit breakers/bulkheads where needed, permitted caching, and bounded resilience. Never auto-retry a POST with side effects without contract-level idempotency.

**Design takeaway:** Ordering’s domain depends on PricingPort in business terms, not directly on HTTP frameworks or Pricing’s internal entities. This preserves bounded contexts and lets transport change without changing core domain logic.

### 15.1. Example: a timeout does not mean “price equals 0”

Suppose the Pricing HTTP call times out. Valid handling options include:

- Returning a “unable to fetch price quote, please try again” status.
- Using a quote previously validated by Pricing that is still within validity, if the contract allows.
- Accepting the request for deferred processing and showing PENDING if the product supports it.

Dangerous handling: returning total = 0 or arbitrarily picking an old price to complete checkout. Fallback behavior is a **business** decision, not merely a technical feature.

## 16. Java/Spring Boot Example: Asynchronous Event Processing

Suppose Ordering publishes OrderConfirmed so Notification sends an email later. In an event model, do not put a SendEmail command inside Ordering’s domain because notification mechanics belong to the consumer.

Illustrative event contract:

~~~java
package example.contracts.order;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        String customerId,
        int schemaVersion) {}
~~~

A consumer can process it:

~~~java
package example.notification.application;

import example.contracts.order.OrderConfirmed;
import org.springframework.stereotype.Service;

@Service
public class OrderConfirmationHandler {
    private final ProcessedEventStore processedEvents;
    private final EmailSender emails;

    public OrderConfirmationHandler(
            ProcessedEventStore processedEvents,
            EmailSender emails) {
        this.processedEvents = processedEvents;
        this.emails = emails;
    }

    public void handle(OrderConfirmed event) {
        if (processedEvents.alreadyProcessed(event.eventId())) {
            return;
        }

        emails.sendOrderConfirmation(event.orderId(), event.customerId());
        processedEvents.markProcessed(event.eventId());
    }
}
~~~

This is **conceptual code** illustrating deduplication, not a complete exactly-once implementation. If sending the email succeeds and the process crashes before markProcessed, the event can be redelivered and the email sent again. In production, design appropriate idempotency—such as persisting Notification’s own unique work item/outbox and supplying a deduplication key to the email provider if supported. Calling send and mark across two different systems cannot be treated as a single transaction.

**Important note:** deduplicating by eventId only works if eventId remains stable across retries; generating a new eventId on each redelivery breaks deduplication.

## 17. Cases Requiring Special Handling

### 17.1. Slow requests and cascading timeouts

A request traversing 5 synchronous RPCs can amplify failures when one dependency slows down. Simultaneous retries spike load right when the system is weakest. Bound fan-out, design end-to-end deadlines, use proper backoff/jitter, circuit breakers/bulkheads, concurrency limits, and stop retrying once the deadline expires.

If Pricing returns a response after Ordering timed out, know whether the call had side effects. For pure read queries, retries are relatively safe; for mutating commands, idempotency and outcome querying are mandatory.

### 17.2. Banking or payment transactions

Do not switch from sync to async just to lower latency if doing so makes the UI falsely claim “success” when only a request was accepted. You can return 202 + paymentId and provide authoritative status later, as long as UX and accounting rules match the business promise. Idempotency and reconciliation matter more than the transport name.

### 17.3. High-load inventory updates

Queues can buffer reservation commands, yet Inventory still must control write contention per SKU and warehouse. Partitioning by SKU can help when ordering is needed, but with multiple warehouses/partitions or rebalancing, be careful with ordering scopes and invariants. Never rely on “messages arrive in order” as an excuse to drop oversell protection.

### 17.4. Revenue reporting

If a dashboard allows a 10-second delay, it can consume OrderConfirmed/PaymentCaptured and update a read model. The screen should show the data freshness timestamp and distinguish confirmed-order revenue from captured revenue. Monitor consumer lag with alerts, and plan projection migrations/rebuilds when schemas change.

### 17.5. Product search

A search index is typically a projection from Catalog, fitting event-driven sync on product changes. However, when an admin just renamed a product, the admin console may need to read authoritative data directly from Catalog instead of waiting for the index. Two needs can use two read paths as long as semantics are clear.

### 17.6. Pushing status to the browser

After the server returns 202 Accepted for a PENDING order, the frontend can poll by operationId or listen via SSE/WebSocket. SSE/WebSocket only deliver updates to the browser; they do not guarantee durable event persistence or business ordering, so the client must be able to query authoritative state after reconnecting.

## 18. Common Misconceptions

| Misconception | Why it is wrong | Proper mindset |
| --- | --- | --- |
| “gRPC is always faster than REST.” | Depends on payload, load, network, codecs, and runtime | Benchmark under specific workloads and SLOs |
| “Kafka makes all services loosely coupled.” | Schema, semantic, ordering, and broker coupling remain | Design event contracts and governance |
| “Sending a message means the task finished.” | Broker ACK differs from business outcome | Track processing states and failures |
| “HTTP 200 means the whole workflow committed.” | May reflect only a partial local commit | Define explicit API states and promises |
| “REST means strong consistency; async means eventual.” | Consistency depends on data owners and business protocols | Define invariants and transaction boundaries |
| “Retry fixes every timeout.” | Causes duplicate work, retry storms, or worse outages | Deadlines, idempotency, backoff, and retryable errors |
| “Broker exactly-once charges money exactly once.” | Broker guarantees have bounded scope | Business idempotency, unique keys, reconciliation |
| “Every domain event must trigger another service.” | Events are past facts, not hidden commands | Separate commands from events |
| “Use only one protocol across the whole system.” | Use cases have different constraints | Choose per interaction path |
| “All data must update in real time.” | Adds unnecessary coupling and cost | Define acceptable staleness windows |
| “Queues always reduce latency.” | May shorten ACK time while increasing completion time | Separate response latency from completion latency |
| “Event streaming removes the need for an outbox.” | Dual writes can still lose or emit wrong events | Protect event writes alongside local transactions |

## 19. Decision Table by Use Case

| Use case | Primary concern | Reasonable starting choice | Questions to verify |
| --- | --- | --- | --- |
| Browser product detail query | Immediate reply, easy integration | REST/HTTP | Are caching and stale tolerance needed? |
| Checkout price quote | Interactive latency and accurate quote | REST/gRPC unary | How long is the quote valid; what on timeout? |
| Reserve stock before confirmation | Stock invariant, accepted/rejected result | RPC if immediate result needed; async command if PENDING allowed | Who owns the transaction; how are duplicates & timeouts handled? |
| Payment capture/refund | Avoid duplicate charges, authoritative status | API/command with idempotency and reconciliation | When response is lost, how is outcome verified? |
| Confirmation email | Do not block checkout, retries | Queue/event consumer | How are duplicate emails prevented; DLQ & audit? |
| Search index sync | Projection can lag | Pub/sub/event stream | Allowed lag, replay, and rebuild strategy? |
| Analytics updates | Throughput, multiple consumers, replay | Event stream or batch as needed | Source data, lag, reconciliation? |
| Browser status updates | UX updates after ACK | Polling/SSE/WebSocket | Reconnect, state query, connection limits? |
| Periodic ERP data exchange | Volume and scheduled reliability | Batch/file transfer or queue | Reconciliation, schedule, failure handling? |

This table is a starting point for discussion. When constraints shift, the same business operation may warrant a different protocol.

## 20. Exercises and Guided Solutions

### Exercise 1 — Order creation and sending email

A system requires the order endpoint to respond within 500 ms. Sending emails occasionally takes 4 seconds. Should Ordering call Email Service synchronously before returning the response?

**Guidance:** If sending email does not determine whether the order is accepted, it should not sit on the order-creation critical path. Ordering commits the appropriate state and emits an event via an outbox; Notification processes asynchronously with retries and monitoring. Do not publish OrderConfirmed before Ordering has actually committed the corresponding state.

### Exercise 2 — Ordering when Inventory is slow

Inventory occasionally responds in 3 seconds, while UX demands responsiveness. The product accepts an “order is processing” state. Which pattern fits?

**Guidance:** Return 202/PENDING after durably persisting the request and dispatch an async ReserveStock command, updating the outcome later. Define timeouts/deadlines, idempotency, clear pending states, and a result delivery channel. If business policy mandates instant stock confirmation, either UX expectations must adjust or the system needs a data/decision source that meets the deadline while preserving invariants.

### Exercise 3 — Price changes corrupting historical orders

Ordering calls GET /prices/latest when displaying order history. Pricing updates prices today, altering yesterday’s order totals. Will switching to gRPC solve this?

**Guidance:** No. This is a data modeling and ownership issue, not a transport problem. Ordering must store a snapshot of the price agreed upon by the customer at purchase time, along with relevant metadata. The protocol can remain unchanged.

### Exercise 4 — Event processed twice

Notification receives OrderConfirmed twice after a broker reconnect and sends two emails. Operations wants to enable “exactly-once” configuration and remove deduplication logic.

**Guidance:** Clarify the broker’s guarantee scope; the email provider is an external system. Create durable idempotency keys/work items, persist delivery state, leverage provider deduplication keys if supported, and reconcile lost responses. Never infer end-to-end exactly-once from a broker setting.

### Exercise 5 — Streaming vs. polling

An application needs delivery vehicle location updates every few seconds. Should it repeatedly call unary gRPC for every coordinate?

**Guidance:** SSE, WebSocket, or streaming can be used depending on client, network, connection count, one-way vs. two-way needs, and recovery requirements. However, distinguish real-time latest position from data that must be durably persisted, and include reconnect/state-reload mechanisms.

### Exercise 6 — Transaction ledger

Finance requires balances to never violate internal accounting rules. Can all transactions be pushed through Kafka and rely on eventual consistency?

**Guidance:** No. Balance invariants must be enforced within the proper ownership boundary using transactions/concurrency control and clear ledger rules. Kafka can transport commands/events between components, but cannot replace local correctness.

### Exercise 7 — Choosing between REST and gRPC

Two internal services handle 100 requests/second with 2 KB payloads. Someone proposes migrating to gRPC simply because “gRPC is lighter”.

**Guidance:** Insufficient evidence. Measure p95/p99, CPU, bytes transferred, connection behavior, errors, and contract/tooling needs; weigh migration cost. At modest load where latency already meets SLOs, keeping HTTP/JSON can be a good choice.

### Exercise 8 — Different protocols per service boundary

A system uses REST for public APIs, gRPC between two compute services, queues for emails, and event streams for analytics. Is this design “inconsistent” because of multiple protocols?

**Guidance:** Not necessarily. If each communication link has a clear rationale, governed contracts, working cross-flow tracing, and operational capability, a mixed architecture can be sound. The risk is added tooling and failure-handling complexity, so evaluate real operational cost.

## 21. Checklist for Designing a Communication Path

Before implementing, document clearly:

- [ ] Is this a query, command, or event; who is the business owner?
- [ ] Does the consumer need an immediate result or can it accept ACK/PENDING?
- [ ] What are the SLO, deadline, and timeout for the entire path?
- [ ] Which state/invariants must be maintained locally inside a transaction?
- [ ] Which parts allow eventual consistency, and what is the allowed staleness window?
- [ ] Must the receiver be online simultaneously; what does the caller do when a dependency fails?
- [ ] Does the contract specify schema, version, semantics, and error behavior clearly?
- [ ] For write operations, are idempotency keys and unknown-outcome handling defined?
- [ ] For async, are outbox/inbox or loss/duplication protections in place for the required scope?
- [ ] Does event order matter; are ordering keys and partitions suitable?
- [ ] Are bounded retries, backoff, DLQ, replay, and reconciliation designed?
- [ ] Are tracing/correlation IDs, logs, metrics, and alerts present across the flow?
- [ ] Have load, latency, fan-out, queue lag, and operational cost been measured?
- [ ] Have you verified whether a simpler approach meets the requirements?

The checklist clarifies assumptions; it does not imply every interaction requires every piece of infrastructure listed. Use only components serving real constraints.

## 22. Key Takeaways

1. **Choose by interaction and business requirements first, technology second.** REST, gRPC, queues, pub/sub, and streaming serve different coordination patterns.
2. **Latency is an end-to-end budget.** Watch critical paths, fan-out, timeouts, retries, and SLOs; a fast ACK does not mean fast task completion.
3. **Consistency ties to invariants and data ownership.** Synchronous protocols do not create atomic transactions across two services; async does not create correct eventual consistency automatically.
4. **Coupling takes many forms.** Messaging reduces temporal coupling yet still requires managing schemas, semantics, ordering, deployment, and operations.
5. **Favor REST/gRPC for calls needing direct answers; use queues/events when work can finish later or multiple consumers react independently.** These are starting tendencies, not rigid laws.
6. **Failure modes determine reliability:** timeouts do not mean failure, retries can cause duplicates, events can arrive late, and downstream projections can be stale.
7. **Outboxes, idempotency, deadlines, contract versioning, tracing, and reconciliation** usually matter more than changing the protocol name.
8. **Mixed architectures can work well.** A system can use HTTP, gRPC, and messaging at different boundaries if they solve real requirements and the team can operate them.