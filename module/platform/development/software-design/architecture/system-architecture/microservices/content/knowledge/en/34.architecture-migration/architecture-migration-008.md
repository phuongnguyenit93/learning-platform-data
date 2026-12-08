# Replacing Internal Communication with Contracts and Resilience Mechanisms in Microservices

When a system transitions from a monolith to microservices, or when internal components are extracted into independently deployed services, how components call each other must change. An in-process function call executes immediately and shares memory; a network call can be slow, drop connections, execute multiple times, return ambiguous outcomes, or hit incompatible service versions.

**Replacing internal communication with contracts and resilience mechanisms** is the process of converting implicit dependencies between modules/services into explicitly defined communication contracts with versioning, validation, access control, timeouts, retry policies, idempotency, observability, and defined behavior when dependencies fail.

The goal is not merely swapping an internal call for HTTP or messaging. The goal is enabling each component to evolve and deploy independently while preserving business correctness, limiting failure blast radius, and providing predictable behavior for consumers.

This lesson focuses on:

- Defining communication boundaries and provider/consumer responsibilities.
- Choosing synchronous APIs vs. asynchronous events/messages.
- Designing contracts, schemas, versioning, and compatibility.
- Handling timeouts, retries, circuit breakers, bulkheads, and fallbacks.
- Ensuring idempotency, ordering, and consistency.
- Incrementally migrating from legacy communication to new contracts.
- Testing network failures, dependency failures, and skewed deployment versions.
- Monitoring latency, errors, saturation, and recovery quality.

## 1. Why Must Internal Communication Change?

In a monolithic application, modules can invoke one another directly:

    OrderController
        -> OrderService
            -> CustomerRepository
            -> InventoryService
            -> PaymentService

Calls typically execute in the same process or database. One module can access classes, objects, transactions, and internal data structures of another. This is simple initially, yet creates coupling when components must separate into independent services.

After extraction:

    Order Service
        -> Customer Profile API
        -> Inventory API
        -> Payment API
        -> Event Broker

Dependencies become network boundaries. A call may:

- Fail to connect due to DNS, routing, TLS, or service restarts.
- Stall indefinitely when the provider is congested.
- Time out after the provider executed a side effect yet the response was lost.
- Return 429/503 due to quotas or overload.
- Return a new schema an older consumer cannot parse.
- Be retried and execute multiple times.
- Arrive out of order across multiple queues/partitions.
- Succeed in one service yet fail in the next service.

Replacing direct method calls with HTTP calls without changing failure handling makes systems more fragile. Every network dependency adds a failure mode and a latency budget item.

## 2. Distinguishing Implementation Details from Contracts

A service should not require consumers to know how the provider stores data or organizes internal code.

**Implementation details** can change without notice: table names, ORM entities, Java packages, internal classes, cache keys, thread pool layouts, indexes, or data partitioning schemes.

**Contracts** are what the provider commits to consumers: endpoints or event types, schemas, semantics, validation, authorization, possible errors, timeout expectations, consistency, ordering, and compatibility rules.

For example, do not let Order Service query directly:

    SELECT id, name, phone
      FROM customer_profiles
     WHERE customer_id = ?

A clearer contract:

    GET /customers/{customerId}/checkout-profile

The response contains fields consumers are permitted to use:

    {
      "customerId": "customer-123",
      "displayName": "Nguyen Van A",
      "phone": "+84...",
      "profileVersion": 42
    }

The JSON above is solely an illustrative payload; it is not a requirement to store real data or identifiers. Consumers depend on contract semantics, not the `customer_profiles` table.

**Contracts must express business meaning, not just data types.** For instance, what does `status: ACTIVE` mean? Can `phone` be null? Which changes increment `profileVersion`? Is the response the latest canonical data or a potentially lagging projection?

## 3. Defining Providers, Consumers, and Responsibilities

In service-to-service communication:

- **Provider** owns the data/rules and exposes operations or events.
- **Consumer** uses the contract and is responsible for handling outcomes, errors, and version compatibility.
- **Gateways/adapters** can authenticate, route, or translate protocols, yet should not silently absorb business logic from both sides.
- **Brokers** transport messages; they do not replace producer/consumer accountability for schemas, retries, idempotency, and business semantics.

An ownership matrix:

| Concern | Provider responsibility | Consumer responsibility |
| --- | --- | --- |
| Schema/semantics | Publish and preserve compatibility | Deserialize and interpret properly |
| Authentication | Verify callers | Supply valid credentials |
| Authorization | Enforce resource permissions | Never assume access from an ID |
| Validation | Enforce domain invariants | Send contract-compliant data |
| Timeouts | Publish characteristics/limits | Set appropriate deadlines |
| Retries | Return errors with clear semantics | Perform bounded, safe retries |
| Idempotency | Support keys where operations need them | Send and preserve stable keys |
| Observability | Provider-side traces/metrics | Consumer-side trace context and outcomes |
| Versioning | Manage contract changes | Upgrade consumers per compatibility rules |
| Data consistency | Publish consistency guarantees | Accept/reconcile appropriately |

Never allow consumers to bypass the provider by reading the database directly when APIs seem slow. That creates an unmanaged second contract.

## 4. Choosing Synchronous vs. Asynchronous Communication

Not every interaction belongs on REST or a message broker.

### 4.1. Synchronous APIs

Use when callers need an immediate answer to decide next steps:

- Checking address eligibility at checkout.
- Fetching current price quotes.
- Verifying required permissions or states.
- Asking a provider to execute a command and receiving a contracted outcome.

Pros: clear control flow, direct responses, easy to reason about for short operations.

Trade-offs: caller couples to provider availability and latency; failures propagate; chains of calls inflate tail latency.

### 4.2. Asynchronous Events/Messages

Use when producers announce facts that occurred or request work that can finish later:

- `OrderPlaced`.
- `PaymentAuthorized`.
- `InventoryReserved`.
- `ReportRequested`.
- `CustomerProfileChanged`.
- `EmailDeliveryRequested`.

Pros: decouples temporal availability, absorbs bursts via queues, lets consumers scale independently.

Trade-offs: eventual consistency, duplicate delivery, ordering, backlogs, schema evolution, DLQs, and harder workflow observability.

### 4.3. Commands and Events Are Not the Same

A **Command** requests an action: `ReserveInventory`, `AuthorizePayment`.

An **Event** announces what already happened: `InventoryReserved`, `PaymentAuthorized`.

Commands can be rejected; events describe confirmed occurrences under producer semantics. Mixing naming and payload design can trick consumers into treating an uncompleted request as a successful outcome.

| Need | Typically suitable mechanism |
| --- | --- |
| Immediate outcome required | Request/response API |
| Announcing a fact that occurred | Event |
| Long-running work that can wait | Durable queue/job |
| Broadcasting changes to many consumers | Event topic |
| Ensuring an owner executes a business action | Command API or stateful command message |
| Heavy read queries tolerating lag | Read model/projection |

## 5. Designing API Contracts

An API contract must minimally specify:

1. Method, path, and operation semantics.
2. Request/response schemas and content types.
3. Required/optional fields, constraints, and default behaviors.
4. Authentication, authorization, and tenant context.
5. HTTP status/error model.
6. Idempotency and concurrency behavior.
7. Pagination/filtering/sorting if applicable.
8. Timeout/deadline expectations.
9. Rate/concurrency limits.
10. Consistency and freshness.
11. Deprecation/versioning policies.
12. Observability and correlation/trace context.

Example contract for creating a reservation:

    POST /inventory/reservations

    Request:
      {
        "orderId": "order-123",
        "tenantId": "tenant-7",
        "items": [
          { "sku": "sku-1", "quantity": 2 }
        ],
        "idempotencyKey": "stable-operation-key"
      }

    Success:
      201 Created
      {
        "reservationId": "reservation-456",
        "status": "RESERVED",
        "expiresAt": "..."
      }

    Business rejection:
      409 Conflict
      {
        "code": "INSUFFICIENT_STOCK",
        "message": "Requested quantity is unavailable"
      }

The payload is an example only. Clients should not self-assert `tenantId` when authenticated identity supplies a trusted tenant context. Providers must verify callers are authorized for the given order/tenant.

### 5.1. Stable Error Models

Never return stack traces or internal Java class names to consumers. Use semantic error codes:

| Status | Common meaning | Consumer behavior |
| --- | --- | --- |
| 400 | Invalid request | Fix request, do not retry verbatim |
| 401 | Unauthenticated | Refresh credentials per policy |
| 403 | Forbidden | Do not auto-retry |
| 404 | Resource missing or undisclosed | Handle per business logic |
| 409 | State/version conflict | Re-read or handle conflict |
| 422 | Business rule violation | Do not retry with identical input |
| 429 | Quota/rate limit exceeded | Back off, respect `Retry-After` |
| 500 | Unknown provider error | Bounded retry if operation is safe |
| 502/503/504 | Gateway/dependency/availability issue | Conditional, deadline-bound retry |

Do not treat status codes mechanically. Contracts must specify exact error codes and semantics, since 409 could indicate a version conflict, duplicate idempotency key, or distinct domain state.

### 5.2. Never Leak Implementation Details

A safe error response might look like:

    {
      "code": "INVENTORY_UNAVAILABLE",
      "message": "Inventory could not be reserved",
      "correlationId": "trace-reference"
    }

Never return SQL, internal hostnames, credentials, stack traces, or other tenants' data. Correlation IDs aid log/trace lookup and must never serve as authentication secrets.

## 6. Versioning and Compatibility

Consumers and providers do not deploy simultaneously across every system. Provider v2 often runs while some consumers remain on v1.

### 6.1. Expand-Contract

A safe evolution workflow:

1. Add new fields as optional or with compatible defaults.
2. Provider releases schema/API supporting both old and new consumers.
3. Consumers upgrade to read new fields.
4. Gradually shift producers to the new semantics.
5. Monitor usage of old fields.
6. Remove old fields only after deprecation windows and confirming zero remaining consumers.

Avoid renaming or retyping mandatory fields in a single deployment while old consumers exist.

### 6.2. Backward, Forward, and Full Compatibility

- **Backward compatibility:** new consumers can read old data/contracts.
- **Forward compatibility:** old consumers can still process new data within design limits.
- **Full compatibility:** both directions satisfied under schema registry/technology policies.

Adding optional fields is usually more compatible than removing fields or changing types. Still, new enums, altered field semantics, or changed defaults can break consumers even when schemas parse cleanly.

### 6.3. URL Versioning vs. Schema Versioning

APIs can use path versions like `/v1` and `/v2`, or manage compatible evolution within one major version. Events typically need schema versions/registries and compatibility policies. You do not need a new version for every field; yet breaking changes require an explicit migration path.

**Version numbers do not solve compatibility on their own.** Contract tests and rollout ordering prove versions interoperate.

## 7. Contract-First and Schema Governance

Contract-first means defining interfaces before implementing providers/consumers:

- OpenAPI for HTTP APIs.
- AsyncAPI or schema registries for messages/events.
- Protobuf/gRPC IDL for RPCs.
- JSON Schema/Avro/Protobuf schemas for payloads.
- Error catalogs and semantics in API documentation.

A strong contract is reviewed alongside domain owners, security, and representative consumers. Verify naming, nullability, units, timezones, identifiers, tenant scopes, error cases, pagination, ordering, and data retention.

Do not turn contracts into mirrors of database entities. Public APIs should not expose all columns merely because an entity has them. Payloads should be minimal per use case with stable semantics.

### 7.1. Consumer-Driven Contract Tests

Consumers can declare concrete expectations, such as:

- Field `orderId` is always present.
- Reservation `status` stays within supported values.
- Provider returns 409 on version mismatches.
- Successful responses carry a valid `reservationId`.

Providers run contract tests prior to release. This reduces provider changes silently breaking consumers. However, it does not replace integration, security, and load tests; contract tests typically do not verify latency or resilience.

## 8. Timeouts and Deadlines: Never Wait Forever

Every network call needs timeouts. Without them, threads, connections, and request contexts hang indefinitely, exhausting resources.

Distinguish:

- **Connection timeout:** time to establish the connection.
- **TLS/handshake timeout:** time for security negotiation.
- **Response/read timeout:** time waiting for response data.
- **Request deadline:** total time the caller permits for the operation, including sub-steps and retries.

Example request with an 800 ms total deadline:

    Gateway budget:       800 ms
    Order local work:     100 ms
    Inventory API:        250 ms
    Payment API:          300 ms
    Response reserve:     100 ms
    Safety margin:         50 ms

These allocations are illustrative. Budgets must derive from real p95/p99 and SLOs. If each service independently configures a 2-second timeout, total chain latency can far exceed the gateway deadline.

**Propagate deadlines** downstream when protocols support it; otherwise pass deadline/correlation context and compute remaining time. Never reset a full timeout for every downstream hop.

### 8.1. A Timeout Does Not Prove the Operation Failed

An important scenario:

    Client sends AuthorizePayment.
    Provider calls payment gateway and charges successfully.
    Response is lost on the network.
    Caller times out.

The caller does not know whether payment succeeded. Retrying with a new key risks charging twice.

For side-effecting commands, post-timeout state can be **UNKNOWN/PENDING**. Use stable idempotency keys, status lookups, or reconciliation before issuing a new command.

## 9. Bounded, Business-Aware Retries

Retries overcome transient errors, yet bad retries amplify overloads or duplicate side effects.

### 9.1. Retry Only When Appropriate

Often conditionally retryable:

- Connection failures before sending the request.
- Transient 503/504 if the operation is safe.
- 429 honoring `Retry-After`.
- Transient errors explicitly classified by contract.

Never blindly retry:

- 400/401/403/422.
- Business violations that will not change on resend.
- Timeouts on non-idempotent commands.
- 409 requiring state/version refresh.
- System-wide quota errors when capacity is absent.

### 9.2. Exponential Backoff and Jitter

Illustrative formula:

    delay = random(0, min(cap, base * 2^attempt))

For example, base 100 ms, cap 2 seconds, max attempts 3. Jitter spreads retry timing, preventing thousands of clients from storming back simultaneously.

Never retry infinitely. Every request needs a deadline, retry budget, and max attempts. Retries at gateway, client, service, and broker layers multiply: three layers with three retries each produce far more requests than expected.

### 9.3. Retry Budgets

Cap retries as a ratio of baseline traffic or over time. During widespread dependency outages, stop adding retries and switch to fallbacks/503s or business pending states.

Instrument retries specifically: attempts, exhausted, duplicates, retry delay, and final outcomes.

## 10. Circuit Breakers: Stop Calling Failing Dependencies

A circuit breaker monitors call outcomes and transitions states:

- **Closed:** lets requests pass, tracking failures/latency.
- **Open:** fails fast or invokes fallback when failure thresholds trip.
- **Half-open:** permits limited probe calls; closes if healthy, re-opens if still failing.

    Closed
      | failure threshold reached
      v
    Open
      | wait duration elapsed
      v
    Half-open
      | probe success -> Closed
      | probe failure -> Open

Circuit breakers avoid tying up threads waiting on failing providers and relieve pressure during recovery. Yet misconfiguration can:

- Trip the circuit on business errors that are not dependency failures.
- Rapidly flap open/closed.
- Send burst probes when a provider barely recovers.
- Hide ongoing failures behind bad fallback outputs.

Count only relevant failures: network, timeouts, 5xx/transient; never treat 400/validation errors as provider availability failures. Size thresholds, sliding windows, minimum calls, and open durations to match traffic and SLOs.

**A circuit breaker is neither a retry nor a rate limiter.** Each pattern solves a different problem.

## 11. Bulkheads: Limiting Blast Radius

Bulkheads isolate resources by dependency or business group so slow calls to one dependency do not starve all workers.

Example:

    Order Service
      |
      +--> Inventory executor (max 30 in-flight)
      |
      +--> Payment executor (max 15 in-flight)
      |
      +--> Profile executor (max 20 in-flight)

If Inventory slows down, Payment workers still retain capacity to run. Use semaphores or isolated thread pools, bounded queues, and rejection policies.

Watch out for:

- Semaphores must release only when the operation actually finishes.
- Async tasks must not release permits immediately upon creating a `Future`.
- Queues must be bounded; unbounded queues merely turn failures into memory pressure.
- Aggregate concurrency must still fit DB/API provider capacity.
- An in-JVM bulkhead is not a cluster-wide quota.
- Overly small pools throttle throughput; overly large pools overload dependencies.

Place bulkheads close to the protected resource, not solely at controllers.

## 12. Fallbacks and Graceful Degradation

A fallback is an alternative behavior when a dependency is unavailable or cannot respond in time.

Appropriate examples:

- Recommendation fails → omit suggestions while still rendering the product.
- Catalog search fails → serve recent cache if policy permits.
- Report service fails → return pending status or let users download later.
- Profile display → use a read projection marked with freshness if the use case tolerates it.

Dangerous examples:

- Payment times out → mark payment failed or succeeded while outcome is unknown.
- Inventory fails to respond → default to in-stock.
- Authorization fails → grant access.
- Stale pricing used on transactions requiring live prices.

Fallbacks require a **staleness policy**: how old data may be, how it is displayed, and which use cases forbid fallback. Never use a fallback to mask failures that break invariants.

## 13. Idempotency for Side-Effecting Commands

Requests may arrive multiple times due to client retries, gateway retries, message redelivery, or lost responses.

An **idempotent operation** ensures executing the same logical command multiple times produces no more than one business effect.

API example:

    POST /payments/authorizations
    Idempotency-Key: order-123-payment-attempt-1

Providers can store:

- Idempotency key.
- Caller/tenant scope.
- Request hash to catch identical keys with differing payloads.
- Status: processing/succeeded/failed/unknown.
- Final result and external reference.
- Appropriate retention duration.

Upon receiving an identical key and payload, return the known result or in-progress status. On identical key with a different payload, return a conflict error per contract.

Never generate a new random key on every retry. Keys must remain stable for one logical operation, yet differ for a distinct newly authorized business attempt.

### 13.1. Exactly-Once and Practical Limits

In distributed systems, guaranteeing exactly-once side effects across databases, brokers, and external APIs is difficult. Practical targets:

- Delivery may be at-least-once.
- Consumers are idempotent.
- Event IDs are stable.
- Inbox/outbox or deduplication sits inside clear transaction boundaries.
- External APIs use idempotency where supported.
- Reconciliation handles uncertain states.

Never claim exactly-once merely because a broker has a producer transaction flag; business side effects live outside the broker.

## 14. Ordering, Concurrency, and Consistency

When events for the same aggregate require ordering, define ordering keys and guarantee boundaries.

Kafka guarantees order within one partition; keying by aggregate routes related events to one partition if partitioners are configured properly. This does not guarantee global ordering across a topic or across topics.

RabbitMQ ordering semantics depend on queues, consumer concurrency, redeliveries, and topology; never assume multiple consumers finish in send order.

Safeguards:

- Events carry `aggregateId` and `sequence`/`version`.
- Consumers check versions, detecting gaps and stale events.
- Partition/queue keys align with the unit needing ordering.
- Restrict to serial processing only when invariants demand it; it caps concurrency.
- Use idempotency for redeliveries.
- Provide replay and reconciliation when gaps appear.

Eventual consistency must surface in UIs and APIs: return `PENDING` or `version`/`lastUpdated` rather than displaying a stale projection as canonical live data.

## 15. Asynchronous Communication: Durable Messaging

A message broker frees producers from needing consumers online at publish time, yet requires clarifying:

- Are messages durably persisted before producers receive acknowledgments?
- Can producer retries create duplicates?
- When do consumers ack?
- How are poison messages handled?
- Do retry queues/DLQs have retention and alerts?
- What level of ordering is required?
- Can consumer scaling overload downstream dependencies?
- How are schema versions and replay compatibility managed?

### 15.1. Transactional Outbox

When business records write to a DB and events must publish, write both in the same transaction:

    BEGIN
      UPDATE orders SET status = 'CONFIRMED' WHERE id = ...;
      INSERT INTO outbox(event_id, aggregate_id, event_type, payload);
    COMMIT

A publisher reads the outbox and sends to the broker. If the publisher crashes after sending yet before marking sent, events redeliver. Consumers must be idempotent.

Outbox closes the gap between database commit and event publishing; it does not ensure consumers completed all side effects.

### 15.2. Inbox/Deduplication

Consumers can record processed event IDs in the same transaction as business updates. On redelivery, unique constraints prevent repeating business mutations.

If a consumer calls an external provider, the inbox transaction does not cover external side effects; idempotency keys and reconciliation states are still needed.

### 15.3. Dead-Letter Queues

Poison messages must not retry endlessly. DLQs need:

- Alerts when messages arrive.
- Recorded reasons/codes and essential metadata.
- PII protection.
- Controlled procedures to inspect, fix data/schemas, and replay.
- Restricted replay permissions to prevent duplicate side effects.
- Metrics for oldest message age and backlog size.

A DLQ is not a trash bin to forget; important messages landing in a DLQ represent unfinished work.

## 16. Propagating Trace Context and Correlation IDs

A request may traverse Gateway, Order, Inventory, Payment, and a Broker. If each service writes disconnected logs without trace context, diagnosing latency or duplicates becomes hard.

Provide:

- Distributed tracing using an org-chosen standard (e.g., W3C Trace Context).
- Propagate `traceparent`/`tracestate` across HTTP and message headers.
- Correlation IDs for business workflows where needed.
- Business IDs like `orderId`/`paymentId` logged per policy.
- Never place PII or credentials in trace baggage.
- Measure spans for network calls, queue waits, and consumer processing.
- Preserve trace context across event publish and consumer execution.

Correlation IDs do not replace authentication and are not idempotency keys. Each serves a separate purpose.

## 17. Java/Spring Boot: HTTP Client with Timeouts

Example using Spring `WebClient`; exact configuration depends on Spring Boot/Reactor Netty versions:

    @Configuration
    public class InventoryClientConfig {

        @Bean
        WebClient inventoryWebClient(
                WebClient.Builder builder) {
            HttpClient httpClient = HttpClient.create()
                .option(
                    ChannelOption.CONNECT_TIMEOUT_MILLIS,
                    300
                )
                .responseTimeout(Duration.ofMillis(500));

            return builder
                .baseUrl("http://inventory-service")
                .clientConnector(
                    new ReactorClientHttpConnector(httpClient)
                )
                .build();
        }
    }

Add appropriate imports and dependencies in real projects. Connect and response timeouts do not necessarily cover total business operation duration; callers still need overall deadlines.

Never assign one arbitrary timeout across every service. Allocate budgets from latency distributions, SLOs, and remaining step allowances.

## 18. Java/Spring Boot: Calling APIs with Deadlines and Error Mapping

A service can use `WebClient`:

    public Mono<InventoryResult> reserve(
            ReservationRequest request) {
        return inventoryWebClient.post()
            .uri("/inventory/reservations")
            .bodyValue(request)
            .retrieve()
            .onStatus(
                status -> status.value() == 409,
                response -> response.bodyToMono(String.class)
                    .map(body -> new InsufficientStockException(body))
            )
            .onStatus(
                status -> status.is5xxServerError(),
                response -> response.createException()
            )
            .bodyToMono(InventoryResult.class)
            .timeout(Duration.ofMillis(700));
    }

This snippet is illustrative; add imports, exception mapping, tracing, authentication, and suitable retry policies. A timeout here does not prove the provider did not reserve stock. Side-effecting commands require idempotency keys and status lookups.

Never catch all exceptions and return empty results: that turns dependency failures into corrupted business data.

## 19. Java: Bounded Retries

You can use Resilience4j Retry or an equivalent mechanism. Policies must isolate transient failures and exclude business rejections.

Illustrative pseudo-configuration:

    maxAttempts: 3
    waitDuration: 100ms
    exponentialBackoffMultiplier: 2
    randomJitter: enabled
    retryOn:
      - connect failure before request delivery
      - selected 502/503/504
    doNotRetry:
      - 400
      - 401
      - 403
      - 422
      - business validation rejection

For HTTP commands, retry only when operations are idempotent or carry keys. If a timeout occurs after the request may have been sent, treat the outcome as uncertain and reuse the same key.

Pair with an overall retry deadline so requests do not exceed SLOs. Never configure retries at multiple layers without computing total attempts.

## 20. Java: Circuit Breakers and Bulkheads

Resilience4j can supply these patterns:

    CircuitBreaker:
      slidingWindowSize: 20
      failureRateThreshold: 50
      waitDurationInOpenState: 5s
      permittedCallsInHalfOpenState: 3

    Bulkhead:
      maxConcurrentCalls: 20
      maxWaitDuration: 50ms

Numbers are illustrative only. Size against traffic volume, minimum call counts, latencies, failure types, and provider capacity. For low-traffic dependencies, an overly small window can trip circuits from a few random errors.

Circuit breakers combine well with bulkheads and timeouts, yet avoid retries inside circuits creating feedback loops. Designate one primary retry layer and measure total downstream attempts.

## 21. Fallbacks by Business Category

Examples:

| Dependency | Potentially suitable fallback | Dangerous fallback |
| --- | --- | --- |
| Recommendation | Hide suggestions section | Show stale/wrong data as live |
| Catalog search | Cache with freshness bounds | Use stale prices to confirm orders |
| Profile display | Stale-labeled projection if allowed | Use stale address for flows requiring confirmation |
| Reporting | Return pending job | Return incomplete reports as complete |
| Payment | Hold `UNKNOWN`/`PENDING` and reconcile | Mark paid/failed automatically after timeout |
| Inventory | Temporarily reject or await check | Default to in-stock |
| Authorization | Fail closed | Permit access when auth service fails |

Fallbacks must align with business invariants, freshness, and risk levels. Never apply one blanket fallback across all endpoints.

## 22. Preventing Cascading Failures in Call Chains

A request may traverse multiple dependencies:

    Client
      -> Gateway
      -> Order
      -> Inventory
      -> Pricing
      -> Payment
      -> Notification

If each layer holds workers and retries when downstream slows, queued work piles up rapidly.

Safeguards:

- End-to-end total deadlines.
- Tight per-hop timeouts.
- Concurrency caps/bulkheads per dependency.
- Retry budgets and jitter.
- Circuit breakers for availability errors.
- Bounded queues and load shedding.
- Keep non-essential services off critical paths.
- Idempotency for commands.
- Policy-driven graceful degradation.
- Holistic downstream capacity budgets.

A service can look healthy on CPU while exhausting threads waiting on networks. Monitor thread-pool queues, connection-pool waits, and in-flight requests.

## 23. Security of Service-to-Service Contracts

Internal communication is not implicitly trusted. Enforce:

- Service identity authentication (OAuth2 client credentials, mTLS, or equivalent).
- Authorization by action/resource/tenant.
- Least privilege for service accounts.
- Credential rotation and secret management.
- TLS for internal traffic where policy requires.
- Payload validation, size limits, and schemas.
- Replay protection where operations or protocols require.
- Audits for sensitive commands.
- Never trust unverified `X-Tenant-ID` or user identity headers.
- Classify PII/secrets in events, logs, and traces.

Being authorized to call the Inventory API does not mean a service may reserve stock for any tenant or order. Providers must still verify caller permissions and ownership.

## 24. Rate Limiting and Admission Control

Rate limits cap request velocity; concurrency limits cap simultaneous in-flight operations. Combine both when requests hold resources for long durations.

Layers:

- Per-client/per-tenant quotas.
- Global emergency caps.
- Per-route weighted costs.
- Concurrency caps in front of DBs/providers.
- Bounded queue capacities for async work.
- Separate retry budgets.

If each pod enforces local rate limits, quotas scale by replica count. Cluster-wide quotas require shared state or deliberate budget partitioning.

429 usually suits consumers exceeding quotas; 503 suits platforms lacking capacity. Contracts must distinguish them so callers do not retry inappropriately.

## 25. Migrating from Direct Calls to Contracts

Do not switch every consumer simultaneously. A phased path:

1. **Inventory:** locate all direct dependencies, shared tables, and class imports.
2. **Define contracts:** API/event schemas, error models, auth, consistency, and SLOs.
3. **Implement provider:** target service owns logic, data, and contract tests.
4. **Adapter/facade:** introduce a clean interface to migrate consumers step by step.
5. **Shadow/read comparison:** where appropriate, call the new path read-only and compare results.
6. **Canary consumers:** shift a small slice of traffic or tenants.
7. **Observe:** latencies, errors, mismatches, retries, downstream saturation.
8. **Expand:** migrate additional consumers after criteria pass.
9. **Fence old paths:** stop direct DB access or legacy calls.
10. **Contract:** remove adapters/old schemas once zero consumers remain and deprecation expires.

Never leave compatibility adapters permanently without owners, metrics, and end dates. If adapters accumulate business logic, they turn into hard-to-maintain middleware services.

### 25.1. Strangler Pattern

Route incrementally:

    Client
      |
      v
    API Facade / Router
      |             |
      v             v
    Old module     New service
       \             /
        \-- controlled migration

Routers need versioned routing rules, audits, and safe fallbacks. For side-effecting commands, never send simultaneously to both old and new just to compare. Restrict shadowing to side-effect-free reads or test environments.

## 26. Testing Contracts and Resilience

A thorough test suite covers:

**Schema/contract tests**
- Required/optional fields.
- Enums and unknown fields.
- Old/new versions.
- Error codes and statuses.
- Tenant/auth context.

**Consumer-driven contracts**
- Consumers express real expectations.
- Providers verify contracts prior to release.
- Test rollouts with skewed consumer/provider versions.

**Integration tests**
- HTTP clients, TLS/auth, serialization.
- Broker publish/consume, ack/retry/DLQ.
- Transactional outbox/inbox.
- Idempotency and duplicate messages.

**Resilience tests**
- Provider timeouts.
- Connection refused.
- DNS/TLS failures.
- 429/503 responses.
- Lost responses after side effects.
- Circuit open/half-open states.
- Full bulkheads.
- Full queues.
- Dependency recovery after outages.

**Performance tests**
- p95/p99 latency under load.
- Retry amplification.
- Thread/connection pool saturation.
- Throughput when one dependency degrades.
- Backlog drain rate post-recovery.

**Business tests**
- Payment timeouts never double-charge.
- Unavailable inventory never falsely confirms orders.
- Fallbacks never violate invariants.
- Event replays never fire duplicate side effects.

Do not mock every network call. Mocks aid unit tests, while contract/integration/resilience tests need real provider or broker environments.

## 27. Chaos Engineering and Failure Injection

Simulate:

- Added latency on Inventory API.
- Dropping a percentage of responses.
- Restarting a consumer.
- Pausing a broker or inflating consumer lag.
- Failing DNS lookups in test environments.
- Bursts of 429/503 errors.
- Exhausting database connection pools.
- Injecting duplicate/out-of-order events.
- Recovering a provider after circuits remain open.

The goal is not causing failures to claim the system "never breaks." The goal is verifying predicted failure modes, blast radii, alerts, fallbacks, and recovery match designs.

Execute only in controlled environments and scopes; start in test/staging or planned game days with explicit stop conditions and rollbacks.

## 28. Observability for Contracts and Resilience

Key metrics:

| Metric | Meaning |
| --- | --- |
| `client_request_duration_seconds` | Downstream call latency |
| `client_requests_total` | Call counts by dependency/status |
| `client_timeouts_total` | Timeout counts |
| `client_retries_total` | Retry counts |
| `circuit_breaker_state` | Breaker state |
| `circuit_breaker_rejections_total` | Fast-rejected call counts |
| `bulkhead_in_flight` | Calls currently holding permits |
| `bulkhead_rejections_total` | Calls failing to acquire slots |
| `connection_pool_pending` | Requests waiting for connections |
| `queue_oldest_message_age` | Age of oldest queued message |
| `consumer_lag` | Consumer lag |
| `idempotency_replays_total` | Recognized duplicate requests/messages |
| `fallback_total` | Fallback invocation counts |
| `contract_version_usage` | Active consumer/provider versions |

Metric names are illustrative. Use bounded-cardinality labels such as service, operation, status class, region, and major version; avoid user ID/order ID/trace ID labels.

Traces should reveal which spans consume time, retry counts, queue wait times, and failing dependencies. Logs carry correlation IDs without exposing credentials or out-of-policy PII.

### 28.1. SLO-Based Alerting

- Downstream p95/p99 latency exceeds budgets.
- Timeout/error rates climb.
- Circuit breakers stay open persistently.
- Bulkhead rejections rise.
- Retry rates exceed baselines.
- Oldest queued message age or consumer lag breaches deadlines.
- DLQ depth grows.
- Idempotency conflicts or unknown payment states rise.
- Old consumer versions approach deprecation sunset.

A service can keep returning HTTP 200 via fallbacks while business success rates drop. Measure business outcomes, not just HTTP success.

## 29. SLOs and Cross-Service Latency Budgets

Example checkout p95 SLO of 800 ms:

| Component | Illustrative budget |
| --- | ---: |
| Gateway/auth | 80 ms |
| Order local validation | 70 ms |
| Inventory API | 180 ms |
| Pricing API | 120 ms |
| Payment authorization | 250 ms |
| Serialization/network reserve | 100 ms |
| **Total** | **800 ms** |

This is a hypothetical breakdown. The sum of individual span p95s does not necessarily equal end-to-end p95 due to correlations and latency distributions. Measure actual transactions.

If one dependency consumes most of the budget, consider caches/projections, safe parallelism, reducing network hops, or moving non-essential steps async. Never parallelize operations with ordering dependencies or side effects without proper protocols.

## 30. When to Use Events Instead of API Chains?

A synchronous chain:

    Order -> Inventory -> Payment -> Notification

creates latency and failure propagation. An event-driven workflow:

    Order Service
       -> OrderPlaced event
            -> Inventory consumer
            -> Payment workflow
            -> Notification consumer

reduces temporal coupling yet requires state machines and saga/workflow orchestration when multiple steps must coordinate.

Not every API call should become an event. If callers need immediate confirmation of stock reservation before closing an order, synchronous command/response fits. If notifications only need to fire after order confirmation, async events fit better.

Choose by business semantics, deadlines, consistency, and capacity to handle pending/compensation states.

## 31. Sagas and Compensation in Distributed Communication

A workflow with multiple side effects:

    Create Order
       -> Reserve Inventory
       -> Authorize Payment
       -> Confirm Order

If payment declines after inventory reserved stock, compensating action `ReleaseInventory` is needed. This is a saga.

Sagas can use orchestration (a coordinator managing state) or choreography (services reacting to events). Either way, provide:

- Workflow IDs and correlation.
- Durable per-step state.
- Step timeouts/deadlines.
- Retries and idempotency.
- Compensation semantics.
- Reconciliation on uncertain outcomes.
- Visibility into pending/stuck workflows.

Compensation is not a database transaction rollback. An authorized payment may require void/refund provider APIs; never assume actions undo cleanly as if they never happened.

## 32. Java/Spring Boot: Handling the UNKNOWN State

Example domain states:

    enum PaymentStatus {
        REQUESTED,
        PROCESSING,
        AUTHORIZED,
        DECLINED,
        UNKNOWN,
        RECONCILIATION_REQUIRED
    }

On post-send timeouts, store `UNKNOWN` or `PROCESSING` per contract, then query status by idempotency key/external reference. Never flip to `DECLINED` merely because the client missed a response.

A status lookup endpoint:

    GET /payments/operations/{idempotencyKey}

can return `PROCESSING`, `AUTHORIZED`, `DECLINED`, or `UNKNOWN` per semantics. Clients must understand `UNKNOWN` means inconclusive, not terminal failure.

## 33. Contract Deprecation and Consumer Inventories

Before removing old fields/endpoints:

- Identify all consumers via access logs, registries, and team ownership.
- Announce deprecation with sunset dates and migration guides.
- Release providers supporting both old/new contracts during transition.
- Monitor usage by version/consumer.
- Run consumer contract tests and warn lagging consumers.
- Remove only when usage hits zero or owners approve exceptions.
- Document escalation/handling for clients unable to upgrade on time.

Do not assume "zero consumers" from one week of zero requests when batch jobs run monthly/quarterly. Know schedules and offline consumers.

## 34. Practical Exercise: Replacing Direct Calls with Contracts

Order Service currently calls `InventoryService` directly in the same codebase and reads the inventory table via a shared repository. Inventory is being split into a separate deployment. Assumptions:

- Checkout must confirm reservation before confirming the order.
- Inventory API averages 120 ms p95 normally yet spikes to 2 seconds at peak.
- Clients may retry when gateways time out.
- The message broker delivers events at-least-once.
- Some legacy consumers still read the inventory table during rollout.
- Order/Payment have side effects that must not repeat.

**Requirements:**

1. Designate Inventory as provider and Order as consumer; define stock ownership.
2. Specify the `ReserveInventory` API command, responses, and error codes.
3. Choose timeouts/deadlines aligned with the checkout SLO.
4. Design an idempotency key for an order's reservation attempt.
5. Distinguish timeouts from business rejections and `UNKNOWN` states.
6. Design retries/backoff and circuit breakers that avoid retrying all errors.
7. Choose bulkhead/concurrency limits to protect Inventory.
8. Identify what moves to async events vs. synchronous responses.
9. Plan migrating direct DB reads to APIs/projections.
10. Design version compatibility when providers and consumers deploy out of sync.
11. Test duplicate commands, lost responses post-side-effect, broker redeliveries, and Inventory outages.
12. Define metrics/alerts showing contract SLO violations.
13. Describe saga/compensation if Payment declines post-reservation.
14. State safe conditions to revoke shared table access.

**Solution hints:** Inventory stays single writer for stock/reservations; Order sends commands with stable keys; provider returns contracted reservation results; timeouts yield uncertain state requiring lookup/reconciliation; retries stay bounded with identical keys; circuit breakers/bulkheads protect dependencies; migrate consumers by cohort using adapters/projections; revoke shared DB access only once legacy readers/writers have migrated.

## 35. Common Mistakes

**"Changing method calls to HTTP means services are split."** Shared databases and implementation coupling leave real coupling intact.

**"Timeouts mean the provider never processed the request."** Responses can drop after side effects occurred.

**"Retry all 5xx errors and timeouts."** Amplifies load or duplicates side effects.

**"Circuit breakers replace retries."** Breakers stop calling failing dependencies; retries handle bounded transient failures.

**"Queues guarantee zero lost messages."** Durability, acknowledgments, retention, DLQs, and consumer idempotency still matter.

**"HTTP 200 means business success."** Responses may be stale fallbacks or pending workflows.

**"API versioning solves all breaking changes."** Old consumers, semantics, and rollout order still need compatibility tests.

**"Internal networks are trusted so auth isn't needed."** Service-to-service traffic still needs identities, authorization, and tenant boundaries.

**"Every service picks a 5-second timeout."** Combined call chains exceed user deadlines.

**"One JVM semaphore is a global limit."** Adding replicas scales total concurrency proportionally.

**"Fallbacks are always better than errors."** Bad fallbacks break money, stock, or access control.

**"Broker exactly-once guarantees business exactly-once."** Side effects live outside brokers and require idempotency/reconciliation.

**"DLQs are places to ignore failed messages."** Critical messages in DLQs remain unfinished business needing alerts and replay policies.

## 36. Implementation Checklist

### Contracts

- Provider and consumer ownership clear?
- API/event schemas include semantics, error models, and versions?
- Authn/authz and tenant contexts verified?
- Nullability, enums, timezones, IDs, and consistency defined?
- Deprecation and compatibility policies in place?

### Resilience

- End-to-end and per-hop timeouts/deadlines set?
- Bounded retries with backoff, jitter, and budgets?
- Side-effecting commands enforce idempotency?
- Circuit breakers classify errors accurately?
- Bulkheads and bounded queues protect resources?
- Fallbacks obey staleness and business policies?
- DLQs/replays and reconciliation governed?

### Operations

- Trace context and correlation propagated?
- Metrics cover latency, errors, retries, circuits, queues, and business outcomes?
- Alerts tied to SLOs and backlogs?
- Contract tests/provider-consumer integration tests running?
- Controlled failure injection/chaos tests run?
- Legacy callers and direct database access inventoried?
- Rollout/canary/rollback plans ready?
- Owners assigned for contracts and sunsetting?

---

**Core takeaway:** Replacing internal communication with contracts and resilience means turning implicit dependencies into **explicit, versioned contracts with deterministic failure behavior**. APIs/events require semantics, security, and compatibility; network calls require deadlines, timeouts, bounded retries, circuit breakers, bulkheads, and idempotency; distributed workflows require ordering, pending states, reconciliation, and observability. An architecture becomes truly independent only when providers and consumers can deploy out of sync, withstand dependency failures, and still uphold business invariants.
