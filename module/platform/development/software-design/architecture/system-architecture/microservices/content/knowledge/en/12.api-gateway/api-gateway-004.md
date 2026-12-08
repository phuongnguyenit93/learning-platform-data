# Data Aggregation and Business Logic Limits at the Gateway

## 1. Problem: One Screen Needs Data from Multiple Microservices

In a Microservices system, each service owns a slice of the business domain. The Order Service manages orders, Payment Service manages payment transactions, Inventory Service manages stock, and Shipping Service manages deliveries. Yet an order detail screen typically needs data from several services at once.

If a mobile app calls each service directly, it must know internal addresses, authentication schemes, multiple contract versions, call ordering, timeouts, and how to handle unavailable sources. Network round trips multiply, and integration logic is duplicated across mobile, web, and partners, coupling clients too tightly to backend structure.

An **API Gateway** serves as a common entry point. It can route, enforce edge policies, and in some cases **aggregate data (API aggregation / response composition)** so clients call a single endpoint instead of many.

However, the gateway has a crucial boundary:

> A gateway may aggregate data for clients and enforce communication policies; **business decisions, invariants, and data ownership must remain in the responsible business services**.

A gateway receiving `Payment=CAPTURED` and `Inventory=RESERVED` must not flip an Order to `CONFIRMED` on its own just because the fields look complete. The Order Service or Checkout Application Service must decide when an order is confirmed, because it understands business rules and state.

### 1.1. Learning Objectives

After this lesson, the reader can:

1. Distinguish **API Gateway**, **BFF**, **API Composition Service**, and **business orchestrator**.
2. Design an aggregated endpoint with a clear contract for required data, optional data, partial failures, and freshness.
3. Reduce fan-out, N+1 calls, and latency via parallelization, batching, caching, or read models.
4. Identify which logic can live at the gateway and which must return to the bounded context owner.
5. Design timeouts, retries, circuit breakers, authorization, and operational observability for aggregated endpoints.
6. Recognize when to move composition to a dedicated BFF/service or a CQRS projection.

## 2. Related Responsibility Layers

| Component | Primary Responsibility | What It Should Not Do |
| --- | --- | --- |
| API Gateway | Routing, TLS, boundary authentication, rate limits, quotas, tracing, technical policies | Decide payment capture, stock deduction, cancellation eligibility |
| Backend for Frontend (BFF) | Client-tailored APIs and representations for mobile/web/partner | Become the source of truth for Payment/Order |
| API Composition Service | Read multiple sources, assemble DTOs, handle presentation fallbacks and freshness | Execute write commands with strict invariants |
| Application Service | Execute use cases, guard workflows, invoke domain services | Act as a meaningless proxy if the domain needs no layer |
| Domain Service / Aggregate | Business rules, states, invariants, and decision authority | Depend directly on one client's display schema |
| Workflow/Saga Orchestrator | Coordinate cross-domain write steps, process state, and compensation | Embed transactional state machines inside a thin gateway |
| Read Model / Projection | Read-optimized derived representation updated from authoritative sources | Claim to be the source of truth for other domains |

These names describe **architectural roles**, not mandatory deployable counts. A BFF and a composition service can reside in the same application. A modular monolith can still separate these responsibility layers.

### 2.1. Standard API Gateway

A typical gateway handles cross-cutting concerns: routing by path/header, boundary token validation, CORS, quotas, rate limiting, normalizing trace headers, recording metrics, and occasional simple payload tweaks.

Routing config might look like:

~~~text
GET /api/orders/{id}        -> Order Service
GET /api/catalog/products   -> Catalog Service
GET /api/order-details/{id} -> Order Details BFF
~~~

A thin gateway is easy to deploy and operate. If teams push hundreds of custom rules into a single gateway, the edge component can become a **distributed monolith bottleneck** even though every downstream domain service deploys independently.

### 2.2. BFF: Tailored by Client

An admin web portal may need refund details, audits, and management actions; mobile only needs order and shipment status; partners need a standardized B2B contract representation. A BFF gives each client group a fitting API without forcing domain services to know every presentation requirement.

~~~text
                 Client requests
                        |
                        v
                  API Gateway
                        |
            +-----------+-----------+
            |                       |
            v                       v
        Mobile BFF               Admin BFF
            |                       |
            +-------+-------+-------+
                    |       |
                    v       v
                   Order  Payment ...
~~~

BFF does not mean one service per screen. Decide based on composition volume, change cadence, and team ownership.

### 2.3. Aggregator: Composing a Read Use Case

The **API Composition Pattern** queries required sources and produces a composite response. It fits **queries** especially well—such as viewing order details, a customer profile page, or a cross-capability dashboard.

**Business orchestration** differs: it commands stock reservations, payments, confirmations, refunds, cancellations, and handles step-by-step outcomes. That process needs durable state, retries, idempotency, compensation, and a business owner. Do not place it in a gateway merely because it makes multiple HTTP calls.

## 3. Setting the Boundary Between Data Aggregation and Business Processing

### 3.1. What Usually Fits at the Gateway/BFF

- Routing to published APIs and resolving contract versions.
- Propagating valid identity/trace contexts.
- Calling multiple read APIs and assembling a representation.
- Selecting fields for clients and renaming presentation fields.
- Formatting dates/times by locale **if the data carries an explicit timezone**.
- Batch lookups, capping page sizes, reducing round trips.
- Attaching metadata for missing components, freshness, and response generation time.
- Caching consistent with access permissions and freshness requirements.
- Timeouts, safe retries for reads, circuit breakers, and bulkheads.
- Normalizing communication errors and protecting quotas/rate limits.
- Adapting legacy contracts to new ones without distorting business meaning.

### 3.2. What Must Belong to the Domain Owner

- Calculating final prices, discount policies, fees, and taxes.
- Deciding whether an order can be cancelled, confirmed, or completed.
- Creating reservations and guaranteeing stock is never over-allocated.
- Verifying whether a payment truly captured funds or is merely authorized.
- Checking refund limits and duplicate prevention.
- Transitioning states with audits and business events.
- Approving or rejecting commands under specific business permissions.
- Coordinating a distributed workflow with compensation.
- Writing authoritative truth to the bounded context's database.

A simple litmus test: **if the mobile UI were replaced by a batch job, would this rule still need to be enforced?** If yes, it is generally not BFF presentation logic.

### 3.3. Examples of Right and Wrong Boundaries

Anti-pattern:

~~~text
Gateway GET /orders/{id}
Gateway GET /payments?orderId={id}
Gateway decides on its own:
  if payment.status == CAPTURED:
      PATCH /orders/{id} {"status":"CONFIRMED"}
~~~

Problem: `Payment=CAPTURED` may be insufficient to confirm an order if stock reservation, fraud checks, payment policies, or deadlines still apply. The gateway is redefining Order's state machine.

Better design:

~~~text
Gateway forwards request to Order Application
Order Application executes use case
Order/Checkout owner evaluates invariants
Order publishes final status via published contract
Gateway only returns a representation of the published status
~~~

Similarly, to decide whether to show a cancel button, the gateway should consume a capability such as **`canCancel`** published by the Order owner, rather than comparing several enums across services to make the call itself.

### 3.4. Policies at the Boundary That Look "Business-Like"

A gateway may apply different rate limits by service tier if quotas are published by a subscription system. Here the gateway **enforces an assigned policy**; it does not become the place defining plan prices, contract durations, or payment terms. Document the policy owner and authoritative configuration source.

## 4. Designing Composite Resources Around Client Needs

Suppose mobile needs:

- Order ID, line items, total, and Order status.
- Payment summary.
- Shipment tracking.
- Current product name and image.

An endpoint might be:

~~~http
GET /api/order-details/ORD-1001 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
~~~

Illustrative response:

~~~json
{
  "orderId": "ORD-1001",
  "orderStatus": "CONFIRMED",
  "total": {
    "amount": "350000",
    "currency": "VND"
  },
  "items": [
    {
      "sku": "SKU-01",
      "name": "Notebook",
      "quantity": 2
    }
  ],
  "payment": {
    "status": "CAPTURED",
    "updatedAt": "2026-11-11T08:30:00Z"
  },
  "shipment": {
    "status": "IN_TRANSIT",
    "trackingCode": "TRK-001"
  },
  "completeness": "COMPLETE"
}
~~~

This is an **aggregated read view**. There is no natural single ACID transaction spanning JSON merged from Order, Payment, Shipping, and Catalog. The gateway must track which field comes from which authoritative source.

### 4.1. Ownership Table

| Composite Field | Authoritative Source | Note |
| --- | --- | --- |
| `orderId`, `orderStatus` | Order | Never derive status from Payment |
| Order items, quantities at purchase | Order | Order snapshot may differ from current Catalog |
| Total at purchase | Order/Pricing per finalized contract | Never sum current Catalog prices |
| `payment.status` | Payment | Do not map `AUTHORIZED` to `CAPTURED` |
| `shipment.trackingCode` | Shipping | May not exist yet before dispatch |
| Current `product.name` | Catalog | May differ from purchase-time snapshot name |
| `canCancel` | Order application/domain | Business decision provided by owner |

An aggregated API need not return raw downstream DTOs. It should publish the **screen's contract** while allowing internal schemas to evolve independently.

### 4.2. Separate Display Fields from Business Truth

A Catalog product name might be edited after a customer buys it. If the screen shows a "purchase-time invoice," it needs the product name recorded on the Order or Billing record, not the current Catalog name. For a "buy again" flow, the current name is useful.

The same **`name`** field serves different business purposes. The gateway/BFF should map fields only after understanding the **meaning and point in time** of the data.

## 5. Fan-Out Workflows and Latency Optimization

**Fan-out** occurs when one external request generates multiple internal requests. It lightens client load at the cost of extra work at the gateway and downstreams.

### 5.1. Sequential vs. Parallel Calls

Example with three calls taking 80 ms, 100 ms, and 120 ms individually:

~~~text
Sequential:
  Order (80) -> Payment (100) -> Shipping (120)
  Total downstream roughly 300 ms

Parallel if independent:
  +-- Order (80) ---+
  +-- Payment (100)-+--> compose
  +-- Shipping (120)+
  Ideal downstream total roughly 120 ms
~~~

This is illustrative only, omitting network overhead, queuing, JSON parsing, and real load. Some calls **must stay sequential**: e.g., verifying user permission on Order and obtaining `paymentId` before querying Payment.

### 5.2. More Required Dependencies Mean Higher Total Failure Risk

If a response requires every downstream to succeed, failure in any single source fails the whole response. With three independent dependencies each achieving 99.9% success over an observation period, ideal combined success probability is roughly:

~~~text
0.999 × 0.999 × 0.999 ≈ 99.7%
~~~

Independence is assumed for illustration; real failures often correlate across shared networks, infrastructure, or databases. Never treat this math as a system SLO target. The core lesson: **reducing required dependencies and designing valid partial failures** improves view availability.

### 5.3. N+1 Calls

An Order contains 50 items. If the composer calls Catalog 50 times to fetch product details, load scales linearly with item count. Improvements:

- Call a batch API **`GET /products?ids=...`** or a published batch lookup.
- Read the snapshot stored inside Order if appropriate for display.
- Cache non-sensitive product summaries when freshness permits.
- Build a projection if the read use case frequently serves many items.

Batch APIs still need **max sizes, validation, permissions, and missing-item handling**—never accept unbounded ID lists.

### 5.4. Fan-Out Quotas and Concurrency

One external request generates 6 downstream requests; 1,000 external req/s can produce up to 6,000 internal calls/s when caches miss. Measure **calls per external request**, bound concurrency by route/tenant, manage connection pools, queues, and timeouts, and protect downstreams.

Reactive/async code avoids blocking threads in certain models, yet **does not eliminate CPU, network, memory, socket, or DB connection costs**.

## 6. Deadlines, Timeouts, Retries, and Fault Isolation

### 6.1. Setting an Overall Time Budget

Suppose an endpoint has a client deadline of 800 ms. The composer might allocate:

~~~text
Auth/routing:              50 ms
Querying + composition:   650 ms
Serialization/response:   100 ms
~~~

Numbers are illustrative only. Every downstream call must respect **remaining time**. If 600 ms were already spent on one dependency, do not kick off two 500 ms retries expecting to meet the deadline.

### 6.2. Conditional Retries

**GET** is generally safe to retry under HTTP semantics, though attempts, duration, backoff, and jitter must still be bounded. For **POSTs/commands with side effects**, idempotency keys and status lookup on timeout are needed to avoid duplicate orders or charges.

Do not blindly retry when:

- Caller lacks permission (403).
- Resource genuinely does not exist (404 per contract).
- Business data was rejected (409/422 per definition).
- Client cancelled and no reason remains to finish the read.
- The overall deadline has expired.

### 6.3. Avoiding Retry Amplification

If the gateway retries twice, the BFF retries three times, and the downstream client retries twice, one request can trigger far more calls than intended. Designate which layer owns retries and enforce a retry budget. Track retry counts, timeouts, 429s, 503s, and pending request counts.

### 6.4. Circuit Breakers and Bulkheads

**Circuit breakers** curb calls to persistently failing dependencies; **bulkheads** prevent one slow dependency from consuming all resources. **Backpressure** throttles intake when downstreams lag.

These are operational safeguards, **not excuses to return fake business states**. If Payment fails, falling back to `"PAID"` is wrong; falling back to `"UNAVAILABLE"` or a structured error may be appropriate.

## 7. Partial Failures: Contracts Must Be Explicit

A composite response may lack part of its data when a downstream is unavailable. This is valid only when users and clients accurately understand its completeness.

### 7.1. Required vs. Optional Components

| Data Source | Use Case | On Failure |
| --- | --- | --- |
| Order | Order details | Usually required; if missing, fail the response |
| Payment | Confirming funds captured | Required when making financial decisions |
| Shipping | Order overview page | May be optional; show temporarily unavailable |
| Catalog image | Order screen | Can use placeholder |
| Recommendation | Product suggestions | Can be omitted without blocking Order |

Criticality depends on the use case. On a reconciliation screen, Shipping proof may be required; on an order summary page, it can be optional.

### 7.2. Structured Partial Responses

When Shipping times out while Order and Payment succeed:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ORD-1001",
  "orderStatus": "CONFIRMED",
  "payment": {
    "status": "CAPTURED"
  },
  "shipment": null,
  "completeness": "PARTIAL",
  "unavailableComponents": [
    {
      "component": "shipment",
      "reason": "TEMPORARILY_UNAVAILABLE"
    }
  ]
}
~~~

**200** here merely indicates the endpoint successfully returned a **partial representation per contract**. Do not return 200 if clients strictly expect full data; return an appropriate error instead.

### 7.3. Null Does Not Always Mean "Absent"

Distinguish:

- **`NOT_CREATED`:** no shipment exists yet because the order hasn't shipped.
- **`NOT_FOUND`:** resource confirmed absent per contract.
- **`UNAVAILABLE`:** query failed; current state unknown.
- **`FORBIDDEN`:** caller lacks permission to view.
- **`STALE`:** a cached copy exists but is too old for requirements.

If all of these return `shipment: null`, clients might show "Not yet shipped" when the service is actually down. Contracts should provide reason/metadata fields or explicit status structures.

### 7.4. Status Codes for Required Failures

- **404 Not Found:** Order genuinely absent per authoritative source and disclosure policy.
- **403 Forbidden:** insufficient permissions; in some security scenarios, 404 may hide existence.
- **502 Bad Gateway:** upstream returned an invalid response.
- **503 Service Unavailable:** capability temporarily unavailable.
- **504 Gateway Timeout:** gateway did not receive an upstream response in time.

Never return **404** merely because the Order Service timed out. "Not found" differs from "could not be verified."

### 7.5. Do Not Abuse Status 207

**207 Multi-Status** belongs to WebDAV; it is not a universal rule requiring REST aggregators to use it for partial responses. Usually it is better to publish an explicit contract with `completeness`/parts and an HTTP status matching the defined composite outcome.

## 8. Consistency, Freshness, and Cross-Domain Skew

A composite response reading multiple services does not inherently yield an atomic point-in-time snapshot.

~~~text
10:00:00 Order: PENDING_PAYMENT
10:00:01 Payment: CAPTURED
10:00:02 Order receives event and transitions to CONFIRMED

Gateway reading at 10:00:01.5 may observe:
  Order.status = PENDING_PAYMENT
  Payment.status = CAPTURED
~~~

This is not necessarily a bug: two services may rely on eventual consistency. The gateway **must not rewrite `Order=CONFIRMED`** to hide update lag.

### 8.1. Freshness by Use Case

- **Catalog display:** can tolerate published lag windows.
- **Shipment tracking:** depends on carrier update cycles; needs timestamps.
- **Order detail page:** can present explicit intermediate states.
- **Fulfillment release decisions:** require conditions guarded by the domain owner, not potentially stale merged JSON.
- **Financial reconciliation:** requires authoritative sources, strict correctness, and reconciliation cutoffs.

### 8.2. "asOf" Metadata

You can include:

~~~json
{
  "order": {
    "status": "CONFIRMED",
    "asOf": "2026-11-11T10:00:02Z"
  },
  "payment": {
    "status": "CAPTURED",
    "asOf": "2026-11-11T10:00:01Z"
  },
  "generatedAt": "2026-11-11T10:00:03Z"
}
~~~

However, **`asOf`** must have an explicit meaning: event emission time, DB write time, projection update time, or response time. Never stamp the current clock onto an old record and pass it off as fresh data.

### 8.3. Calculations Across Multi-Source Data

If monetary amounts must be combined for display, identify the **authoritative source of truth for the calculation**. Do not sum payments and discounts at the gateway to produce an "amount due" when the domain already maintains a finalized figure. Domain interpretations belong to owners, even if a mapper is capable of arithmetic.

## 9. Caching and Materialized Views

### 9.1. Caching Aligned with Permissions and Freshness

A gateway can cache public catalog data with TTLs. Order/Payment data, however, is sensitive, identity/tenant-dependent, and changes continuously.

Common directives:

- **`Cache-Control: public`:** only when the representation is safe for shared caches.
- **`private`:** suitable only for per-client caching.
- **`no-store`:** forbids storing sensitive data.
- **`no-cache`:** may store, but must revalidate before reuse.
- **`ETag` / `If-None-Match`:** checks whether a representation changed.
- **`Vary`:** separates cached responses by relevant request headers.

Never key a cache solely on **`orderId`** if different users are permitted to see different fields. Keys must reflect tenant, identity, scope, locale, API version, and anything shaping the representation—or skip caching when safety cannot be guaranteed.

### 9.2. Invalidating Composite Caches

Order, Payment, and Shipping change independently. Invalidation strategies include TTLs, event-driven invalidation, refresh-on-read, or separating sections with differing freshness needs. Event-driven invalidations can also arrive late; define maximum tolerable staleness.

### 9.3. Materialized Read Model / CQRS

If millions of requests hit Order Details, runtime fan-out across four services per call may not scale well. You can build an event-driven projection:

~~~text
OrderUpdated ------+
                   |
PaymentCaptured ---+--> OrderDetails Projector --> Read DB
                   |                              |
ShipmentUpdated ---+                              v
                                        GET /order-details/{id}
~~~

A projection is a **derived read model**, not the source of truth for Order/Payment/Shipping. It needs idempotency, handling for duplicate/out-of-order events, replay, schema migrations, lag metrics, security, and reconciliation.

| Criterion | Runtime Aggregation | Materialized View |
| --- | --- | --- |
| Freshness | Close to source at call time, still skewed across services | Dependent on projection lag |
| Runtime coupling | Depends on many downstreams | Lower per-request coupling |
| Per-request cost | Multiple network calls | Fewer calls, reads from local model |
| Initial complexity | Usually simpler | Requires event pipeline/storage |
| High load | Can incur heavy fan-out costs | Typically better suited to read-heavy load |
| Data recovery | Relies on downstreams | Requires replay/snapshots/reconciliation |

Do not adopt CQRS merely because a system is called microservices; base it on traffic volume, latency, freshness, and operational readiness.

## 10. Cross-Service Security

### 10.1. Edge Authentication Is Not Enough

The gateway can validate tokens and broad scopes, yet **Order Service must verify the caller can view that specific order**, Payment Service guards transaction views, and Shipping Service protects sensitive delivery details.

A dangerous flaw: the gateway holds a god-mode credential to read all orders and returns data by `orderId` without verifying resource ownership. That creates **IDOR/BOLA and confused deputy** vulnerabilities.

### 10.2. Identity and Delegated Permissions

When calling downstreams, the gateway can pass principal/delegation context or use tightly scoped service credentials. Services must verify the trusted source of that context and never trust user-injected headers.

Never assume "inside a private network" grants unrestricted read rights. Use service identity, mTLS, or tokens per your chosen architecture.

### 10.3. Data Minimization

A composite response must never accidentally include:

- Payment tokens or card details.
- Sensitive contact info unnecessary for the use case.
- Internal audit fields or risk-scoring data.
- Other tenants' customer details.
- Stack traces, connection strings, or credentials in error payloads.

Mask unneeded fields and log only approved operational identifiers/metadata. Never dump full sensitive payloads into logs for debugging convenience.

### 10.4. Rate Limits and Request Amplification

One external request can trigger many internal calls. Bound not only client request counts, but also route cost, fetched item counts, query depth, concurrency, and downstream protection. Target services must still enforce their own resource caps.

## 11. Responsible Data Mapping

Aggregators may transform representations, but should never alter business facts.

**Generally safe mappings:**

- Renaming `tracking_number` to `trackingCode`.
- Formatting timestamps with valid timezones into client-requested formats.
- Joining product summaries onto Order items by SKU/ID.
- Returning public URLs instead of internal storage paths.
- Adding `completeness`, source timestamps, or published fallback indicators.
- Selecting a subset of fields and restructuring JSON for clients.

**Dangerous mappings:**

- `Payment.AUTHORIZED` → `paid=true` when only `CAPTURED` represents collected funds.
- `Inventory.RESERVED` → `shipped=true`.
- `Shipment.DELIVERED` → `Order.CLOSED` when acceptance checks remain.
- Payment timeout → `UNPAID`.
- Current Catalog price → purchase-time Order price.

When conclusions like **`canRefund`**, **`canCancel`**, or **`paymentSettled`** are needed, service owners should expose explicit queries/capabilities. The gateway should not re-implement multi-team domain policies.

## 12. Layered Java/Spring Implementation Example

You can use Spring MVC with async HTTP clients, Spring WebFlux, or other frameworks. Code below illustrates principles; imports, timeouts, and security depend on library versions.

### 12.1. Dedicated Composite DTOs

~~~java
record Money(String amount, String currency) {}
record PaymentSummary(String status, Instant updatedAt) {}
record ShipmentSummary(String status, String trackingCode) {}

record OrderDetailsResponse(
    String orderId,
    String orderStatus,
    Money total,
    PaymentSummary payment,
    ShipmentSummary shipment,
    String completeness,
    List<String> unavailableComponents
) {}
~~~

DTOs serve the **client contract**; do not force downstreams to share these Java classes.

### 12.2. Composition Pseudocode

~~~java
public final class OrderDetailsComposer {
    private final OrderClient orders;
    private final PaymentClient payments;
    private final ShippingClient shipping;

    public Mono<OrderDetailsResponse> getDetails(
        String orderId,
        CallerContext caller
    ) {
        return orders.getAuthorizedOrder(orderId, caller)
            .flatMap(order -> {
                Mono<PaymentSummary> payment =
                    payments.getSummary(order.id(), caller);

                Mono<Optional<ShipmentSummary>> shipment =
                    shipping.getSummary(order.id(), caller)
                        .map(Optional::of)
                        .defaultIfEmpty(Optional.empty())
                        .onErrorResume(
                            TemporaryUnavailable.class,
                            ex -> Mono.just(Optional.empty())
                        );

                return Mono.zip(payment, shipment)
                    .map(parts -> mapForClient(
                        order, parts.getT1(), parts.getT2()
                    ));
            });
    }
}
~~~

Key ideas:

1. Order is required and enforces authorization.
2. Payment is required in this illustrative use case.
3. Shipping may be absent on **permitted temporary errors**, not on 403 or broken schemas.
4. Once Order succeeds, Payment and Shipping run in parallel.
5. Mapping creates a representation without mutating sources of truth.
6. Every call enforces timeouts, deadlines, metrics, tracing, and concurrency bounds.

This is pseudocode, omitting full imports, cancellation, Reactor context, and error mappings. With reactive operators, handle empty `Mono`s carefully so responses do not vanish unexpectedly.

### 12.3. Source Code Organization

~~~text
api/
  OrderDetailsController.java
application/
  OrderDetailsComposer.java
clients/
  OrderClient.java
  PaymentClient.java
  ShippingClient.java
mapping/
  OrderDetailsMapper.java
observability/
  CompositionMetrics.java
~~~

Never add repositories directly querying Payment/Shipping tables inside a BFF. Never write an **`OrderPricingService`** in the gateway that decides collectible amounts.

### 12.4. Controlling Side Effects

An aggregated GET route must preserve read semantics. Never trigger commands such as:

~~~java
// Anti-pattern:
if (payment.status().equals("CAPTURED")
    && order.status().equals("PENDING_PAYMENT")) {
    orderClient.markConfirmed(order.id());
}
~~~

To update Order state, issue commands through the application owner with proper preconditions, idempotency, and transactions. The gateway only presents published state.

## 13. GraphQL Gateway: Convenient, Not Free

A GraphQL API lets clients query fields across sources in one request:

~~~graphql
query OrderDetails($id: ID!) {
  order(id: $id) {
    id
    status
    total { amount currency }
    payment { status }
    shipment { status trackingCode }
  }
}
~~~

Resolvers can call domain APIs or read models. However:

- GraphQL does not automatically eliminate N+1 queries; batching/DataLoader is needed where appropriate.
- Deep queries can trigger thousands of calls; depth/complexity limits are required.
- Authorization must be enforced at appropriate field/resource levels.
- Partial field errors need explicit GraphQL error and nullability policies.
- Caching/ETags grow harder when field selections vary per query.
- Resolvers must not invent new business logic.

For a small set of endpoints and stable contracts, REST BFFs are often simpler. Choose GraphQL when query flexibility provides enough value to justify added governance and operational overhead.

## 14. When to Extract Composition Out of the Shared Gateway?

### 14.1. Keep the Gateway Thin When Possible

When the gateway only routes and handles cross-cutting concerns, configs are easy to release. Very simple mappings can stay in the gateway if tested and if they do not inflate domain coupling.

### 14.2. Move to a BFF or Composition Service When

- Multiple clients need distinct representations.
- Fan-out involves complex fallback and caching rules.
- Every UI screen change forces edits to the core gateway.
- Frontend teams need independent presentation-API release velocity.
- The composer needs dedicated tracing/metrics and clear ownership.
- Gateway code starts encoding domain states, slowing down gateway releases.

### 14.3. Move to a Read Model When

- An aggregation is hit frequently under very high read traffic.
- Runtime dependencies hurt p99 latency and availability targets.
- Data can tolerate defined staleness.
- The organization is ready to operate event consumers, replays, schema migrations, and reconciliation.

### 14.4. Return Logic to Application/Workflow Owners When

- Logic decides states, money, or command permissions.
- Transactions need compensation or long-running workflow state.
- Auditing, idempotency, and crash recovery are required.
- Invariants must hold regardless of which channel clients use.

Not every decision requires a separate service immediately. Start with clean modules inside one deployable and extract when deployment/scaling independence warrants it.

## 15. Observability, SLOs, and Operational Governance

### 15.1. Essential Metrics

| Metric | Purpose |
| --- | --- |
| Requests/s by route/client | Measure external load |
| Downstream calls per request | Measure fan-out amplification |
| Composite p50/p95/p99 latency | Track client experience |
| Downstream latency/failure rate | Identify slow/failing dependencies |
| Full response rate | Rate of complete responses |
| Partial response rate | Rate of presentation fallbacks |
| Timeout/retry counts | Detect cascading failures |
| Circuit breaker open / in-flight | System pressure |
| Cache hit rate and stale age | Cache efficiency and freshness |
| Authorization denials | Data protection effectiveness |
| Projection lag / reconciliation backlog | Freshness risk when using CQRS |

If HTTP 200 rises while 80% of responses lack Shipping details, the gateway looks "green" at the transport layer while user experience degrades. Measure both **completeness** and business outcomes at domain owners.

### 15.2. Distributed Tracing

An illustrative trace:

~~~text
GET /order-details/ORD-1001          400 ms
  +-- GET Order                        80 ms
  +-- GET Payment                     110 ms
  +-- GET Shipping                    300 ms
  +-- Compose + Serialize              20 ms
~~~

Span durations overlap during parallel execution; do not sum them to get end-to-end latency. Traces must propagate correlation context without storing secrets or sensitive payment payloads.

### 15.3. Ownership and Contract Governance

Define:

- Which team owns the composite contract and OpenAPI spec.
- Which teams own each published downstream contract.
- Who finalizes mappings when two contexts use different terminology.
- Who operates the gateway, BFF, read model, and on-call duties.
- Versioning/deprecation policies for composite APIs.
- Review processes for breaking changes, timeout budgets, caching, and security.

The gateway should not block minor presentation changes across every team, yet domain rules must always be signed off by their respective owners.

## 16. Testing Composite APIs

### 16.1. Contract Tests

- Responses include required fields, types, currencies, and timestamps per contract.
- Mappings do not alter domain state semantics.
- Unknown enums behave safely rather than defaulting to success.
- Older consumers do not break when downstream schemas add fields.
- API versions and deprecations are managed as composites evolve.

### 16.2. Integration Tests

- Order exists, caller is authorized, all downstreams succeed.
- Missing Order returns 404 accurately.
- Unauthorized Order leaks no data.
- Shipping timeout returns partial response if contract allows.
- Payment timeout never returns `paid=true`.
- Missing product in Catalog falls back validly.
- Same `orderId` across two tenants never mixes caches.
- Gateway never directly accesses downstream databases.
- Cancelled requests do not leak resources.
- Retries/timeouts do not trigger request storms.

### 16.3. Performance and Failure Tests

- Load tests with Orders having 1, 20, and 100 items.
- Verify batched Catalog calls avoid N+1.
- Check fan-out under high concurrent client requests.
- Simulate slow Payment, downed Shipping, exhausted connection pools.
- Verify fallbacks handle error classes accurately (never masking 403).
- Measure latency and partial rates on cache misses.
- Simulate deep, wide GraphQL queries.
- Test lagging read models and skewed cross-service data.

Good tests verify **accurate business display meaning**, not merely HTTP 200 and valid JSON parsing.

## 17. Anti-Patterns to Avoid

### 17.1. Gateway as a Business Monolith

The gateway contains `PricingPolicy`, `RefundEligibility`, `InventoryAllocator`, and Order's state machine. Every feature requires editing the shared gateway, breaking domain autonomy. **Fix:** return decisions to context owners; have the gateway invoke contracts.

### 17.2. Cross-Service Database Joins

The gateway JOINs Order, Payment, and Shipping tables. Schema coupling and broad DB credentials expose internals. **Fix:** use public APIs or owned read projections; never directly access other contexts' databases.

### 17.3. Returning 200 with Null for Every Error

Clients cannot tell whether a resource does not exist or a downstream failed. **Fix:** use clear status codes and `completeness`/metadata distinguishing unavailable, forbidden, and not created.

### 17.4. N+1 Fan-Out

Each item triggers a separate Catalog call. **Fix:** batch lookups, projections, caching, and pagination.

### 17.5. Unbounded Retries

An outage causes gateway, BFF, and domains to retry simultaneously. **Fix:** deadlines, jitter/backoff, retry budgets, and in-flight limits.

### 17.6. Caching Private Data by Mistake

An Order response cached by `orderId` gets served to another user. **Fix:** identity/tenant-aware caching or `no-store`, with cross-tenant tests.

### 17.7. Hiding Eventual Consistency

Order returns `PENDING`, Payment returns `CAPTURED`; the gateway turns it into `CONFIRMED`. **Fix:** display real states, timestamps, and handle pending per contract.

### 17.8. Conflating Gateway and Service Permissions

The gateway validates the token and downstreams trust every call. **Fix:** enforce resource-level authorization and service identity at owners.

### 17.9. One Service per Screen From Day One

Creating dozens of BFFs without independent deployment needs drives up operational overhead. **Fix:** start with clean modules; split deployments when change cadence, scale, and ownership justify it.

### 17.10. Using Read Models to Enforce Commands

Projections can be stale; using a projection to decide stock reservation or refunds can break invariants. **Fix:** verify commands at the domain owner.

## 18. Hands-On Exercise: Mobile Order Details

Suppose a system has four services:

- Order: Order ID, line items, status, finalized total.
- Payment: Payment status, payment attempts.
- Shipping: Shipment status, tracking code.
- Catalog: current product name, image, and description.

Mobile needs `GET /api/order-details/{id}`; customers can view order info and a cancel button if policy permits.

**Part A — Identify Data.** Map fields → service owners, distinguishing purchase-time snapshots from current Catalog data.

**Part B — Business Boundaries.** Explain why **`canCancelOrder`** must be published by the Order owner. Give three cases where calculating the rule in the gateway would fail.

**Part C — Fan-Out.** Design call ordering, parallel branches, Catalog batch API, and an 800 ms total deadline. Cap an Order at 100 items.

**Part D — Partial Failures.** Define responses when Shipping times out, Payment times out, Order returns 404, Order returns 403, and Catalog misses one SKU. Distinguish no data from unavailable data.

**Part E — Security.** Define how to verify caller tenant, Order permissions, internal credentials, cache keys, and safe logs.

**Part F — High Load.** At 10,000 requests/s, compare runtime composition with an `OrderDetails` projection, noting trade-offs in freshness and replay costs.

**Part G — Testing.** List tests for N+1, retry storms, stale data, partial responses, unknown Payment status, and cross-tenant caches.

The exercise succeeds when clients receive a useful view, every service retains ownership of its data and decisions, and the gateway fails or degrades transparently instead of fabricating business states.

## 19. Implementation Checklist

- [ ] Owners and sources of truth are identified for every field.
- [ ] Presentation mapping is separated from domain decisions.
- [ ] Gateway/BFF never writes directly to another service's database.
- [ ] Required vs. optional components are classified per use case.
- [ ] Composite contract distinguishes null/missing/unavailable/stale.
- [ ] Total timeouts/deadlines, retry budgets, and concurrency limits are enforced.
- [ ] Batch lookups prevent N+1 calls.
- [ ] Resource/tenant authorization lives in service owners.
- [ ] Caching prevents data leaks and enforces freshness policies.
- [ ] When domain state changes, the gateway never forces states.
- [ ] Contract/integration/performance tests cover partial failures.
- [ ] Tracing and metrics cover fan-out, completeness, and latency.
- [ ] BFF or projections are evaluated if read composition grows complex.
- [ ] Owners, versioning, and runbooks exist for composite endpoints.

## 20. Takeaways

**An API Gateway reduces client access complexity, yet must never centralize microservices' business decision authority.** Aggregating data into a read view is a distinct responsibility with requirements around contracts, authorization, freshness, timeouts, and observability.

Decision flow:

~~~text
Client needs a multi-source view
               |
               v
Identify fields and domain owners
               |
               v
Assess fan-out, consistency, security
               |
       +-------+-------+
       |               |
       v               v
Runtime composition  Read projection
(BFF/composer)       (CQRS when justified)
       |               |
       +-------+-------+
               |
               v
Contract + partial failure + monitoring
               |
               v
Business decisions remain with domain owners
~~~

**Five core principles:**

1. **The gateway is a boundary layer, not a business super-service.**
2. **Composition is a dedicated read contract**, returning accurate data and reporting partial failures honestly.
3. **Fan-out is not free**; weigh batching, parallelism, deadlines, caching, and projections.
4. **Sources of truth and invariants live with domain owners**, even when the gateway reads across contexts.
5. **Evolve composition placement by real need**—start simple, and extract a BFF, composer, or read model when traffic, complexity, and ownership justify it.

Sound design gives clients a consistent API while preserving each microservice's **autonomy, security, independent deployability, and clear business responsibility**.
