# Avoiding the Assumption That Every Interaction Needs a Broker or REST

> **Topic:** Software Design Architecture → System Architecture → Microservices  
> **Knowledge group:** Communication Models

## 1. The Problem: Turning Communication Technology Into an Architectural Rule

When learning microservices, engineers commonly encounter two prominent patterns:

- **REST/HTTP:** Service A calls an endpoint on Service B to request data or an operation.
- **Message broker:** Service A sends a message to intermediate infrastructure; Service B receives and processes it later.

Both are important options, yet neither represents every communication need. The right question is not “should we use REST or Kafka/RabbitMQ for all interactions?”, but:

> **What outcome does this task need, when is it needed, who owns responsibility, how much consistency and reliability are required, and does it truly need to cross a network boundary?**

One system can simultaneously use in-module function calls, HTTP/REST for queries or business commands, gRPC for selected service-to-service links, events to broadcast state changes, queues for background jobs, WebSockets or Server-Sent Events for continuous updates, file/object storage for large payloads, and batch jobs for periodic synchronization.

Choosing technology before clarifying requirements easily produces two extremes:

1. **REST for everything:** every behavior gets split into multiple synchronous HTTP calls; business flows grow long, time out easily, and wait on too many services.
2. **Broker for everything:** even queries needing immediate answers are forced into message exchanges with correlation IDs, waiting states, and timeouts, complicating design with no real benefit.

**Key takeaway:** Communication mechanisms are tools to uphold business contracts, ownership boundaries, and operational requirements. Neither REST nor a broker is an end in itself.

## 2. Separating Four Frequently Conflated Questions

Before picking a model, separate these concepts.

### 2.1. Does it need network communication at all?

Two components living inside the **same process** can call each other via interfaces or internal functions. If they share the same deployment unit, share the same change lifecycle, and have no current reason to split, adding HTTP or a message broker just to “look like microservices” introduces unnecessary complexity.

Conversely, when two capabilities genuinely live in independent services, a contract across process boundaries is required. Only then choose an appropriate protocol and exchange style.

### 2.2. Does the caller need an immediate result?

- **Request–response:** caller needs an answer before continuing its current journey, e.g., confirming a quote before the user accepts.
- **Controlled fire-and-forget:** caller only needs the request recorded for later processing; clarify when acceptance is considered safe.
- **Asynchronous request–reply:** caller dispatches a request, proceeds with other work, and gets the outcome later via callback, polling, or message.
- **Event notification:** a component announces an event that occurred; the publisher does not issue specific orders to each consumer.

These are **interaction styles**, not yet a choice between REST and a broker.

### 2.3. Is the exchanged payload a command, query, or event?

| Type | Meaning | Example |
| --- | --- | --- |
| Query | Requests current information; in principle creates no business side effects | “What is the current order status?” |
| Command | Asks a party to perform an action within its responsibility | “Reserve 3 items for order X” |
| Event | Announces a fact that occurred inside a domain | “Order X has been confirmed” |

A command can travel over HTTP or a queue. An event can travel via a broker, webhook, or other streaming mechanism. **Never equate “REST is a command” and “broker is an event”.** Many REST APIs are queries; many queues carry commands, not events.

### 2.4. Are synchronicity and durability the same thing?

**Synchronous** typically means the caller waits for the result in the same processing flow. **Asynchronous** means the caller does not hold that flow open waiting for completion. **Durability** describes whether the request/message is persisted to survive failures and be processed later.

HTTP can submit a job-creation request, return 202 Accepted with a job ID, and let the client poll status: that is an HTTP interface front-ending an asynchronous workflow. Conversely, a client can send a message through a broker and block waiting for a reply message before continuing: request–reply over a broker still creates temporal coupling.

Never conclude “using a broker = zero coupling”, “HTTP = always synchronous”, or “async = guaranteed successful processing”.

## 3. Map of Communication Options

| Communication style | When usually suitable | Considerations |
| --- | --- | --- |
| In-process function/interface call | Modules in the same application sharing a deployment lifecycle | Source coupling; maintain clear module boundaries |
| HTTP/REST | Resource queries, public APIs, actions needing replies or HTTP ecosystem convenience | Timeouts, versioning, retries, authorization, payloads |
| HTTP for async tasks | Submit job then track status; no need to hold request open | Job ID, persistence, states, and polling/callback mechanism |
| gRPC | Clear RPC contracts, internal performance and typed interfaces | Protobuf schemas, compatibility, tooling, observability, and timeouts |
| Message queue / broker | Background work, reducing temporal coupling, load distribution, reprocessing | Delivery semantics, retries, duplicates, ordering, dead-lettering, broker ops |
| Pub/sub event | One domain change needing multiple independent consumer reactions | Event schemas, event ownership, eventual consistency, replay |
| Webhook | Notifying external systems via HTTP callbacks | Sender authentication, idempotency, retries, offline endpoints |
| SSE / WebSocket | Pushing near-real-time updates to clients | Long-lived connections, reconnect, auth, fan-out, backpressure |
| Streaming protocol | Continuous or high-volume streamed data | Rate control, ordering, checkpoints, duplicate handling |
| Shared file / object storage + reference | Large payloads, images, reports, batch imports/exports | Access permissions, checksums, TTL, cleanup |
| Batch / scheduled sync | Tolerates periodic delay, large volumes | Staleness windows, reconciliation, schedules, rerun safety |

This table is a starting point for reasoning, not a rigid rulebook. One system can combine multiple options across different flows. For example, a single Payment capability might expose an HTTP endpoint to accept payment commands, emit events once transactions confirm, and run an end-of-day reconciliation batch.

## 4. REST Is Reasonable When the Caller Needs an Answer

REST centers on resources, state, and HTTP semantics. APIs commonly use GET to read, POST to create or trigger actions, PUT/PATCH to update, and DELETE to remove, paired with HTTP status codes to convey outcomes.

Example:

    Client
      |
      | GET /products/123
      v
    Catalog
      |
      | 200 OK + product representation
      v
    Client

When a client renders a page and needs product details immediately, request–response is natural. Putting a message broker in the middle and building request-reply just to return the same data is usually unnecessary.

REST/HTTP benefits from a wide ecosystem—proxies, gateways, caching, observability, authentication, and testing tools. Yet REST alone does not solve data ownership, reliability, or transaction boundaries.

### 4.1. Questions to ask when using REST

- Does the caller need the result before responding to the user?
- Are timeouts and an overall deadline defined for the journey?
- Does the request have side effects? If retried after a timeout, could it execute twice?
- Must a target service failure fail the entire operation?
- Can contracts evolve compatibly while two services run skewed versions?
- Does this request cause N+1 calls or an A→B→A dependency cycle?

**Example requiring special care:** Ordering sends a POST to create a payment. Payment succeeds, but the response is lost; Ordering times out. Retrying without an idempotency key or status lookup can create duplicate transactions. Choosing REST or a broker never replaces idempotency and reconciliation design.

### 4.2. HTTP can still initiate background work

Suppose a client requests a report export taking several minutes:

    POST /reports/exports
    → 202 Accepted
    → { "jobId": "job-42", "statusUrl": "/reports/exports/job-42" }

The client moves on and checks status by job ID or receives a completion notification later. Internally, the service may push the job onto a worker queue, yet **the client-facing API remains HTTP**. Do not keep HTTP connections open throughout long processing unless business rules demand it.

## 5. Brokers Fit When Decoupling Timing or Distributing Messages

A message broker is middleware that receives, stores/routes, and delivers messages using specific mechanics. Depending on technology, brokers support queues, pub/sub, retention, consumer groups, acknowledgments, replays, and more.

For example, after Ordering confirms an order, Notification, Analytics, and Loyalty can react at their own pace:

    Ordering
       |
       | OrderConfirmed event
       v
    Event broker
       |------> Notification consumer
       |------> Analytics consumer
       '------> Loyalty consumer

Here Ordering simply states “the order is confirmed” after persisting the matching business state. It does not need to wait for every consumer to send email, update statistics, or award points before responding to checkout—**if business rules allow**.

### 5.1. Brokers do not guarantee business correctness on their own

Mandatory questions:

- **Delivery guarantee:** what level do the broker and application guarantee—e.g., at-most-once or at-least-once—and under what conditions?
- **Duplicates:** can consumers receive redeliveries due to retries, rebalances, or crashes after processing but before ack?
- **Ordering:** which key/partition/queue preserves order; is global ordering needed?
- **Failures:** how are failed messages retried; are dead-letter queues and incident procedures in place?
- **Schema evolution:** can old consumers read new events?
- **Retention/replay:** how long are messages kept; do replays cause duplicate side effects?
- **Observability:** are backlog, lag, retries, poison messages, and business convergence times monitored?

The phrase “exactly once” in some technologies carries a **bounded guarantee scope**, such as within one stream pipeline or write to a specific system. Never assume “every email, charge, or external action executes once” purely from broker configuration. Consumers still need idempotency and matching business contracts.

### 5.2. Events differ from commands sent over queues

**Event:** `OrderConfirmed` is a past fact; the publisher does not need to know all recipients. It helps extend reactions with minimal direct coupling.

**Command over queue:** `GenerateInvoiceForOrder` asks a specific capability to create an invoice; processing ownership, replies/status, retries, and completion rules must be explicit.

Both use a broker, yet serve different intents. Appending “Event” to every message name does not make them domain events.

## 6. Not Everything Needs HTTP or a Broker

### 6.1. In-process calls when responsibilities share a process

A modular monolith can use interfaces for inter-module communication:

    CheckoutApplicationService
       |
       | PricingPort.quote(cart)
       v
    PricingModule

If two modules live in the same process, turning `quote` into an HTTP call over localhost or through a broker just because “we might split later” introduces overhead, retries, and distributed failure modes prematurely.

Keep module boundaries clean, protect data encapsulation, and design stable interfaces. When real independent deployment needs arise, move technical boundaries onto the network with a compatibility plan.

### 6.2. Query directly where data is owned

Inside a service, business layers access that service’s own repositories without internal REST calls. If a screen needs data owned by another service, decide first whether it needs an API query, a synchronized read projection, or a transaction-time snapshot.

**Do not open cross-service database write access** arbitrarily to avoid APIs: that erodes data ownership and creates schema coupling. A shared database can make sense inside one application/module with shared ownership, which is very different from multiple microservices freely mutating each other’s tables.

### 6.3. Files or object storage for large payloads

Large PDF exports, heavy analytics datasets, or media do not belong stuffed inside broker messages. A cleaner pattern is:

    Report service generates file
      → stores in object storage
      → emits ReportReady(reportId, objectKey, checksum)
      → authorized consumer downloads file

Messages carry only metadata and references, while bulk data travels over an appropriate channel. Manage read permissions, file lifecycles, and checksums, and prevent public URLs from exposing sensitive data.

### 6.4. Polling or pushing to browsers

If the UI needs job progress every few seconds, polling a status API may be simple and reliable enough. For continuous server-to-client updates, SSE fits mostly one-way streams; WebSockets fit continuous bidirectional communication.

Do not expose message brokers directly to browsers as a default. The backend remains responsible for authorization, load control, and protecting user data.

### 6.5. Batch integration

An accounting system needing end-of-day reconciliation data can use batch exports/imports with integrity checks and reconciliation. Without a real-time requirement, running a full-time event stream may offer no commensurate benefit.

## 7. Choosing Mechanisms From Business Requirements

A useful sequence of decision questions:

1. **Do both components truly live in two independent deployment units?** If not, consider interfaces or module calls first.
2. **Is the result needed immediately to complete the current action?** If so, request–response via HTTP/gRPC or equivalent expresses it directly.
3. **If the target service slows down or stops, must the current operation wait?** If not, consider durable jobs/queues/events.
4. **Are you requesting an action or announcing a fact?** Commands need a responsible executor; events let others react to what happened.
5. **How many recipients exist, and do they need independent progress?** Multiple independent consumers fit pub/sub; a single work pool fits a simple queue.
6. **How fresh and consistent must data be?** When decisions require the latest state immediately, events or cached projections alone may not suffice.
7. **What does the system do on failure or disconnect?** Pick mechanisms compatible with retries, idempotency, timeouts, unknown states, and reconciliation.
8. **Can the team operate and monitor the chosen mechanism?** Brokers, schema registries, streaming platforms, and callback engines incur real operational overhead.

### Quick decision matrix

| Need | Initial option worth considering | Conditions to verify |
| --- | --- | --- |
| Read resource details from another service immediately | HTTP/REST or gRPC | Timeouts, caching, access control |
| Business request needing immediate outcome | Request–response | Idempotency, timeout state, contract |
| Send email after order completion | Event/queue or background job | Is email mandatory before confirming the order? |
| Generate report taking several minutes | HTTP 202 + job status; worker queue when needed | Job states, cancel, retries, result storage |
| Multiple systems need to know a change occurred | Domain event over suitable pub/sub | Delivery, consumer independence, schema evolution |
| Periodic data sync tolerating lag | Batch/file integration | Cadence, reconciliation, bad-data handling |
| Update an open dashboard | Polling, SSE, or WebSocket | Frequency, directionality, connection count |
| Frequent calls within the same application | Interface/internal call | Module boundaries and dependency direction |
| Transfer large files | HTTP streaming or object storage + reference | Authentication, checksums, lifetime |

These are **initial candidates**, not mandatory conclusions. For instance, a command may enter a queue for durability and deferred execution; a read query may hit a projection built from an event stream. Business contracts decide.

## 8. Case Study: An Ordering Journey With Multiple Interaction Styles

Consider an online store workflow:

- Customer views prices and stock availability.
- Customer places an order and selects a payment method.
- System records the order.
- Customer receives notifications.
- Analytics records revenue.
- Operations generates periodic reconciliation reports.

There is no reason to force every step through the same technology.

### 8.1. Reading info for display

    Browser ── HTTP GET ──> Catalog

A query needed immediately for display can use HTTP; if public data changes rarely, HTTP caches/CDNs help. For large item lists, design bulk APIs or read models to avoid N+1 calls. A broker is not mandatory.

### 8.2. Confirming order and payment

    Browser ── POST /orders ──> Ordering
                                  |
                                  | command: authorize payment
                                  v
                                Payment

Depending on the domain, Ordering may need synchronous confirmation to report success/failure, or return PENDING when payment partners take longer. Contracts must specify:

- Who owns order status and payment status?
- Which idempotency key prevents duplicate transactions?
- When Payment succeeds but the response is lost, how is the outcome resolved?
- If stock is reserved before payment, how are failures compensated?

Swapping REST for a broker does not eliminate these questions. If the workflow runs long, use saga/orchestration and intermediate states instead of holding a very long synchronous request open.

### 8.3. Notifications after order confirmation

    Ordering: OrderConfirmed
        |
        v
    Event publication
        |
        +----> Notification
        +----> Analytics
        '----> Loyalty

Because sending emails or updating statistics can usually happen after order confirmation, events let consumers run independently without stalling checkout. Still, define precisely **when** `OrderConfirmed` becomes valid; emit it only after the state change is durably persisted.

With separate transactional databases and brokers, there is risk of committing the DB while failing to publish the event. **Transactional outbox** addresses this by writing business state and the event record inside the same DB transaction, then having a publisher relay outbox records to the broker; consumers must tolerate duplicate events.

### 8.4. Reconciliation and reporting

Reconciling with payment partners can ingest end-of-day files or batch API queries. If a partner does not support event streaming, there is no reason to build an elaborate broker bridge just to serve a scheduled batch.

**Outcome:** the same user journey can use HTTP for accepting commands, in-process calls for co-located logic, events for post-processing, queues for retryable jobs, and batches for reconciliation. Each choice follows responsibility and result timing.

## 9. Common Mistakes When Choosing REST or a Broker

### “Microservices means every service must expose a REST API”

False. A microservice is a business and operational boundary, not defined by using a single protocol. Some services mainly process messages, some serve APIs, and some workers run purely background tasks.

### “Using a broker is always faster than REST”

False. Sending via a broker can involve durable writes, routing, serialization, queuing, and deferred handling. For tiny queries needing immediate answers, direct request–response can be simpler and faster. Brokers help primarily by altering **temporal coupling and work distribution**, not guaranteeing lower absolute latency.

### “Being asynchronous eliminates coupling”

False. Event schemas, state semantics, identifier keys, ordering, and processing preconditions still form a contract between producer and consumer. A consumer relying on unstable internal fields stays tightly coupled even without HTTP calls.

### “REST cannot handle asynchronous processing”

False. HTTP 202 Accepted, job resources, and polling/callbacks are valid asynchronous patterns; the backend can run queues or workers without exposing implementation details to clients.

### “With a broker, messages are processed exactly once”

False when understood at the level of business side effects. Each system has specific delivery semantics and guarantee scopes. Actions like charging money, creating vouchers, or sending notifications still need IDs, idempotency, acks, and safe retries.

### “Needed data must always be queried from the owning service”

Not always. Data used for transactional decisions may require checking the owner at action time; display-only data can come from caches, snapshots, or projections with published freshness bounds. Balance consistency against latency and availability.

### “Too many HTTP calls? Convert everything to events”

That can simply trade latency pain for consistency and observability pain. Inspect N+1 patterns, batching, business-oriented APIs, or boundary adjustments before turning immediate-answer operations into event-driven flows.

## 10. Operational Trade-Offs of Adding a Communication Mechanism

Every communication style creates a distinct operational contract.

| Concern | Direct request–response | Broker/queue/event |
| --- | --- | --- |
| Receiver temporarily unavailable | Caller gets error/timeout; can fall back | Messages wait if durably accepted; backlog grows |
| Retry behavior | Caller or infrastructure must govern | Consumer/broker often aids retries, still requires design |
| Uncertain outcomes | Timeouts can be ambiguous | Acks and side effects can also be ambiguous |
| Contract evolution | API/version compatibility | Message schema/consumer compatibility |
| Observability | Request tracing is relatively direct | Needs correlation IDs, lag, backlog, async tracing |
| Duplicate handling | Needs idempotency when side effects exist | Consumers need idempotency due to redelivery |
| Ordering | Clear within one call; no ordering across concurrent calls | Depends on partition/key/queue and retries; no default global order |
| Load control | Rate limits, connection/concurrency limits | Queue depth, consumer lag, backpressure, worker count |
| Infrastructure complexity | HTTP gateway, discovery, TLS, client policies | Broker, cluster, retention, schemas, DLQs, monitoring, ops |

A broker decouples the producer from **when the consumer runs**, but does not automatically make the whole system available. If consumers stay down too long, backlog and storage costs climb; if business rules require immediate outcomes, users still wait or see pending statuses.

## 11. Invariants That Must Hold Regardless of Technology

Communication choices must protect core business properties:

**Correctness:** Never double-charge, never over-reserve stock, and never confirm an order when preconditions fail.

**Data ownership:** One capability owns state mutations and invariants; other services must never arbitrarily edit its internal data.

**Compatibility:** Producers and consumers, clients and servers can upgrade independently within contracted compatibility windows.

**Meaningful failure states:** Hitting a deadline or losing a connection never turns into an unwarranted assumption that an operation did not run. Support PENDING/UNKNOWN/FAILED/COMPLETED states where business rules require them, along with lookup or reconciliation paths.

**Security:** Authentication, authorization, transport encryption, schema/input validation, and data access controls must fit the communication path. Brokers do not exempt publishers or consumers from access enforcement.

**Observability:** Correlation/trace IDs spanning requests and events, processing durations, errors, retries, backlogs, and tracing business outcomes back to participating steps.

**Resilience:** Timeouts, bounded retries, backoff with jitter, idempotency, circuit breakers or bulkheads where appropriate; for async, DLQs, replay/repair, and failed-message inspection.

These principles are independent of product names and usually matter far more than REST-versus-broker debates.

## 12. Design-Time Selection Checklist

Before creating a connection between two components, jot down briefly:

1. **Business operation:** what concrete outcome does the user or system want?
2. **Owner:** who holds authority to decide and persist state?
3. **Interaction type:** query, command, or event?
4. **Time constraint:** must it reply immediately, or how long can it wait?
5. **Consistency:** how much stale data is acceptable?
6. **Failure behavior:** when the target times out, how do retries/reconciliation work?
7. **Multiplicity:** one recipient or many; push or pull; continuous or batch?
8. **Volume:** throughput, payload size, p95/p99 latency, peak traffic?
9. **Evolution:** can services deploy skewed versions compatibly?
10. **Operations:** does the team have capacity to run, monitor, secure, and troubleshoot that channel?

Then try writing a one-sentence decision statement:

> “For task [X], the caller needs [outcome/status] within [time]; data is owned by [Y]; given [consistency and failure rules], use [mechanism] with [contract/timeout/idempotency/observability].”

If you cannot fill in those blanks, choosing REST, a broker, or gRPC still lacks justification.

## 13. Practice Exercise

An e-commerce platform has capabilities **Catalog, Ordering, Payment, Notification, Search, Analytics**. One engineering group proposes: “Let all services communicate via Kafka for an event-driven architecture”, while another proposes: “Put everything over REST so it is easy to debug”.

Choose an initial mechanism and justify it for each interaction:

1. Product detail page needs product name, images, and latest price per display policy.
2. Ordering must ask Payment to process a transaction while the user is waiting.
3. After an order is confirmed, send an email and update statistics.
4. Search must update its index after product descriptions change; short lag is allowed.
5. A user requests a large-volume revenue report export.
6. Two small modules in the same application need shared fee-calculation logic wrapped behind an interface.
7. An order tracking dashboard needs live shipping progress updates in the browser.

For each case, specify: **query/command/event**, **immediate result needed or not**, **state owner**, **timeout/duplicate handling**, and **whether immediate consistency is required**.

**Guidance hints:** Product pages can use HTTP or suitable projections/caches; payment requests need tight command contracts and idempotency; email/analytics can react to events; Search can update from events; reports can use jobs and object storage; internal modules use interfaces; browsers can use polling/SSE/WebSockets depending on requirements. These are options for discussion, not single fixed answers.

## 14. Conclusion

**Never assume every interaction in microservices must flow through REST or a broker.** Each technology solves a different piece of the puzzle: request–response fetches direct replies; message queues and events support time-decoupled processing; in-process calls avoid overhead where no network boundary exists; streaming, polling, files, and batches address specialized needs.

Good architecture starts from **business boundaries, timing needs, consistency, data ownership, and failure behavior**. Pick the simplest mechanism that satisfies those requirements, measure actual impact, and combine patterns only when genuinely warranted.