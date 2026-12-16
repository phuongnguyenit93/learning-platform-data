# Trade-offs Between Coarse-Grained Communication, Fine-Grained Communication, and Performance

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Design Trade-offs** chapter. The module guides loosely coupled component design to reduce cascading impact when implementations change while keeping collaboration contracts clear. Learners identify tight dependencies, apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson analyzes how to choose communication granularity between components, especially when calls cross a network, to balance contract clarity, coupling level, latency, throughput, payload size, resilience, and operational costs.

## 1. What Is Communication Granularity?

Granularity describes the amount of work or data a communication operation represents. A fine-grained API typically exposes many small operations, each performing a narrow task. A coarse-grained API bundles several related operations into a single larger, meaningful request.

For example, when creating an order:

- Fine-grained API: create the order, add each line item, calculate tax, calculate shipping, confirm the order.
- Coarse-grained API: send a single `PlaceOrder` command containing line items and address; the server validates, calculates, and persists the order in one use case.

Granularity is not just endpoint count. It also reflects:

- How many business steps the caller must know and orchestrate.
- How many round trips are needed to complete a task.
- Whether the payload carries data for a single step or an entire unit of work.
- Where transaction and error boundaries lie.
- How much the caller depends on the provider's internal details.

Both coarse- and fine-grained communication have appropriate uses. The goal is to choose boundaries that reflect actual collaboration needs.

## 2. Example of Overly Fine-Grained Communication

Suppose a screen needs to display an order including customer, line items, taxes, and shipping fee. An API might expose:

~~~http
GET /orders/ORD-42
GET /orders/ORD-42/items
GET /customers/C-9
GET /tax-rates?region=VN-HCM
GET /shipping-quotes?orderId=ORD-42
~~~

The caller must invoke multiple endpoints, understand how to join the data, and orchestrate the order itself. If 5 sequential round trips are needed, user-perceived latency is the sum of all 5 calls, excluding retries and client-side processing.

When one endpoint's contract changes, the client may have to change with it. The caller also has to know that tax comes from the tax service, shipping from the shipping service, and customer from another endpoint. The provider's internal organizational details are pushed outward.

A fine-grained API is still useful if callers genuinely need individual resources independently, have separate caching, or perform partial updates. The problem arises when callers must stitch together many small operations just to complete a single use case.

## 3. Example of Coarser Use-Case-Oriented Communication

An aggregated endpoint can return prepared read data:

~~~http
GET /orders/ORD-42/summary
~~~

Or a command can describe the full order placement intent:

~~~http
POST /orders
Content-Type: application/json

{
  "customerId": "C-9",
  "items": [
    { "productId": "P-1", "quantity": 2 },
    { "productId": "P-2", "quantity": 1 }
  ],
  "shippingAddressId": "A-7",
  "paymentMethodId": "PM-3"
}
~~~

The server is responsible for validating, pricing, calculating tax, reserving stock, and creating the order according to business rules. The caller sends one meaningful request and receives the use case outcome.

Coarser granularity reduces round trips and keeps orchestration close to the business owner. However, this endpoint must clearly define atomicity, per-line errors, idempotency, payload limits, and how to handle failures in dependent steps.

## 4. Comparing the Two Options

| Aspect | Fine-grained communication | Coarse-grained communication |
| --- | --- | --- |
| Number of operations | Many small operations | Fewer, broader operations |
| Round trips | Potentially many | Usually fewer |
| Payload | Small and focused | Potentially larger |
| Orchestration | Caller may have to orchestrate | Provider/use case orchestrates multiple steps |
| Coupling | Caller easily learns internal structure and step order | Caller depends on the use case contract |
| Reuse | Small operations can be reused across contexts | Operation is tied to a specific purpose |
| Error handling | Errors per step are observed individually | Needs an aggregated outcome or partial-error contract |
| Transactions | May split across multiple transactions | Can be grouped into one local transaction |
| Caching | Easy to cache small independent resources | Caching aggregated results requires attention to freshness |
| Evolution | Many small contracts to manage | One larger contract requiring careful versioning |

Neither option wins in every scenario. Weigh call counts, data volume, independence of operations, and business ownership boundaries.

## 5. Latency Cost of Multiple Round Trips

Every network call typically incurs fixed costs including network round trips, connection handling, authentication, serialization, routing, and server dispatch. When operations run sequentially, latency accumulates.

A simple model:

\[
T_{total} \approx N \times (L + P) + \sum_{i=1}^{N} S_i
\]

Where:

- \(N\) is the number of sequential calls.
- \(L\) is the average network latency per round trip.
- \(P\) is the fixed overhead for protocol, gateway, and dispatch.
- \(S_i\) is the business processing time of the i-th call.

As an illustration, if each round trip has 35 ms network latency, protocol/dispatch overhead is 5 ms, and there are 4 sequential operations, fixed overhead alone is roughly 160 ms, before counting business logic and serialization. Combining operations into one request can cut round-trip overhead, though it may increase server processing duration and payload size.

This is an estimation model, not an exact predictor. Real latency depends on distributions, connection reuse, TLS, geographic region, queueing, retries, and concurrent load.

## 6. Sequential and Parallel Have Different Costs

If operations are independent, the caller can run them in parallel:

~~~mermaid
flowchart TD
    A[Load order page] --> B[Get order]
    B --> C[Get items]
    B --> D[Get customer]
    B --> E[Get shipping status]
    C --> F[Combine response]
    D --> F
    E --> F
~~~

Wait time when running in parallel is close to the slowest call plus overhead, rather than the sum of all calls. However, parallel fan-out adds concurrent load to services, increasing the risk that one slow dependency drags down the entire request.

If one call depends on the result of a previous call, they cannot simply be parallelized. For example, you need to know how many items were successfully reserved before calculating the payment total. When orchestration belongs to a use case, moving it into the application service can simplify the caller's contract.

Do not parallelize solely to reduce latency if doing so breaks invariants, introduces race conditions, or makes operations non-idempotent.

## 7. Chatty Interfaces and Their Impact on Coupling

A chatty interface forces callers to exchange too many messages with a provider to complete one task. Common signs:

- Callers repeat many calls to the same provider within one request.
- Callers must read data and then send parts of that same data right back.
- Callers know the calling order of internal endpoints.
- Provider workflow changes force multiple clients to update together.
- Clients need many retry branches or partial-failure handlers for each small step.

Chatty interfaces increase temporal coupling: callers must know when and in what order to invoke operations. They also increase contract coupling because callers depend on many individual operations.

A coarse-grained use-case operation can reduce temporal coupling by letting the provider orchestrate internal steps. However, if an operation becomes too broad and bundles unrelated responsibilities, it turns into an API that is hard to understand and version.

## 8. API Granularity Should Reflect Business Boundaries

An operation should represent a meaningful intent to the caller. For example:

- `PlaceOrder` instead of `AddOrderHeader`, `AddOrderLine`, `CalculateTax`, and `ConfirmOrder` if the caller simply wants to place an order.
- `ApproveExpense` instead of `SetStatus`, `AddApprovalRecord`, and `NotifyRequester` if those steps form a single business decision.
- `GenerateMonthlyStatement` instead of dozens of commands fetching groups of transactions and aggregating them on the client.

You do not always need to lump every step into one endpoint. If callers genuinely need to update a shipping address independently or modify a single line item, a separate small operation can be the right contract.

Ask: is the caller requesting a business capability or being forced to know how the provider implements that capability?

## 9. Internal Fine-Grained Abstractions Can Still Be a Good Choice

An important point: a coarse-grained network API does not mean internal code must be coarse-grained. Within the same process, small interfaces help separate responsibilities, test, and swap implementations.

For example, an application service can coordinate small ports:

~~~java
public interface Inventory {
    Reservation reserve(ProductId productId, int quantity);
}

public interface Pricing {
    Money quote(OrderDraft order);
}

public interface PaymentAuthorization {
    Authorization authorize(PaymentRequest request);
}

public final class PlaceOrder {
    private final Inventory inventory;
    private final Pricing pricing;
    private final PaymentAuthorization payments;
    private final OrderRepository orders;

    public PlaceOrder(
        Inventory inventory,
        Pricing pricing,
        PaymentAuthorization payments,
        OrderRepository orders
    ) {
        this.inventory = inventory;
        this.pricing = pricing;
        this.payments = payments;
        this.orders = orders;
    }

    // The use case body validates, coordinates policies, and saves the order.
    // Compensation and transaction rules belong to this use case's contract.
}
~~~

This is a skeleton focused on constructor injection; domain types and the use case body are omitted to highlight collaboration boundaries.

Small ports express internal capabilities. An adapter at the network boundary can expose a coarse-grained API to clients. This preserves modularity in code without forcing clients into many round trips.

Do not create a remote microservice for every small interface. In-process module boundaries and deployable service boundaries carry different costs.

## 10. Batching: Grouping Many Operations of the Same Kind

Batching groups multiple items into one request to cut round trips and fixed overhead. For example, instead of sending 100 price lookup requests:

~~~http
POST /prices:batchGet
Content-Type: application/json

{
  "productIds": ["P-1", "P-2", "P-3"]
}
~~~

The server returns results per ID:

~~~json
{
  "items": [
    { "productId": "P-1", "status": "FOUND", "price": 120000 },
    { "productId": "P-2", "status": "FOUND", "price": 85000 },
    { "productId": "P-3", "status": "NOT_FOUND" }
  ]
}
~~~

Batching is especially useful when callers have many independent items and each request has substantial network overhead. However, you must define:

- Maximum batch size.
- Payload and timeout limits.
- Whether outcomes can partially succeed or must be atomic.
- Whether item order in the response is preserved.
- Whether one failing item fails the entire batch.
- Whether the whole batch or only failed items can be retried.

Overly large batches can cause memory pressure, long processing times, timeouts, and expensive retries. Use chunking or pagination for large datasets.

## 11. Bulk Operations and Atomicity Semantics

Bulk operations are not necessarily the same as batching. Batching packs multiple independent operations into one transmission; bulk operations typically define a single business action over a set of data.

For example:

- Batch get prices: each product can return an individual result.
- Bulk cancel orders: may have an all-or-nothing policy or process each order independently.
- Import customers: may process file-based inputs, record per-row errors, and return an import summary.

Contracts must specify atomicity clearly:

| Semantics | Meaning | When appropriate |
| --- | --- | --- |
| All-or-nothing | All items commit or roll back together | Items form a shared invariant and a transaction is feasible |
| Per-item result | Each item has its own outcome | Items are independent and partial success is acceptable |
| Accepted asynchronously | Server accepts a job, processes later, and provides status | Long-running, high-volume work or requiring long retries |

Do not leave clients guessing that HTTP 200 means every item succeeded. Responses must carry explicit statuses per contract.

## 12. Large Payloads Also Have a Cost

Bundling operations can cut round trips while inflating payloads. Large payloads cause:

- CPU-intensive serialization/deserialization.
- Higher memory allocation and garbage collection.
- Longer transfer times and higher timeout probability.
- Higher risk of hitting gateway or broker limits.
- Larger data volumes to retry when a partial failure occurs.
- Reduced cache effectiveness because responses vary across many data parts.

Do not optimize request count while ignoring bytes transferred, CPU, memory, and connection hold time. A coarse-grained API should return only the data needed for the use case, avoiding returning the entire entity graph out of convenience.

If responses contain lots of optional data, use controlled projections or field selection. Avoid creating an endpoint with dozens of query parameters that make the contract hard to understand and test.

## 13. N+1 Network Calls and the DataLoader Pattern

A common mistake is fetching a list and then making an extra request per element:

1. Call `GET /orders` to retrieve 50 orders.
2. For each order, call `GET /customers/{id}`.
3. For each order, call `GET /shipping/{orderId}`.

This is N+1 network calls. Request count scales linearly with element count, rapidly driving up latency and load.

Mitigations:

- Projection endpoints returning all fields needed for display.
- Batch APIs fetching data by a list of IDs.
- GraphQL DataLoader batching resolver requests within an execution window.
- Read models or materialized views for aggregated read screens.
- Caching when data and freshness policies permit.

DataLoader mitigates N+1 by batching keys within an execution window. It does not automatically solve consistency, authorization, or batch sizing. Cache scope must be controlled, typically per request, to avoid leaking data between users.

## 14. Pagination and Streaming Instead of One Giant Payload

When data is large, returning the entire result set in one coarse response can trigger timeouts and memory pressure. Pagination splits results into pages:

~~~http
GET /orders?limit=100&cursor=eyJpZCI6...
~~~

Cursor pagination is generally more stable than offset pagination when data changes continuously, provided the cursor is built on a deterministic ordering.

For very large exports or imports, asynchronous jobs can be used:

1. Client sends a job creation request.
2. Server returns a job ID and accepted status.
3. Worker processes in chunks.
4. Client polls or receives a notification on completion.
5. Results are downloaded from an expiring artifact.

Streaming fits when consumers can process incrementally and the protocol supports backpressure. Do not use streaming merely to bypass response size limits without defining semantics for cancellation, resumption, and partial failure.

## 15. Granularity and Transaction Boundaries

A coarse-grained operation can group multiple steps into one local transaction, helping preserve invariants. However, overly long transactions hold locks, connections, and resources longer, reducing throughput.

For example, placing an order might require:

- Validating input.
- Calculating pricing.
- Reserving stock.
- Creating the order.
- Initiating external payment.

Do not blindly wrap an external payment provider call inside a long database transaction. Network calls can be slow or time out; holding a database connection while waiting increases contention. Usually you should separate local transactions from multi-step workflows and use state machines/sagas/outbox when coordinating multiple systems.

API-level coarse granularity can represent one use case, while the internal implementation splits across multiple transactions or durable steps. API granularity does not have to match transaction granularity.

## 16. Failure Semantics When Bundling Multiple Operations

A broad request can fail because of one step in the chain. The contract needs to state the outcome:

- The entire use case failed and no changes were committed.
- Some parts committed and the response describes succeeded/failed items.
- The request was accepted and the final outcome will arrive later.
- The system started a workflow and may need compensation if a later step fails.

Do not return a generic `"request failed"` error if callers need to know whether retrying is safe. Nor should you expose internal details of individual adapters that couple callers to provider structures.

A coarse-grained command should generally include an idempotency key if clients might retry after a timeout without knowing whether the server already processed it. The server must store outcomes or state by key and guard against duplicate requests.

## 17. Sync vs. Async Is a Separate Decision

Granularity and execution mode are related but distinct:

- A coarse-grained request can run synchronously and return immediately.
- A coarse-grained request can launch an asynchronous job.
- A fine-grained API can be called synchronously or asynchronously.
- A message batch can be processed sequentially or in parallel by consumers.

Choose sync when the caller needs an immediate outcome, work has predictable duration, and failure semantics are simple. Choose async when work is long-running, retryable, should not hold caller connections, or needs to absorb bursts.

Async requires contracts for job state, retries, cancellation, deadlines, deduplication, and notifications. It does not inherently make the system faster; it shifts waiting and state management to another mechanism.

## 18. Backpressure and Overload

Coarse/batched communication can create large bursts: a single request containing thousands of items forces the provider to process a huge amount of work at once. Without limits, the system can exhaust threads, memory, connections, or quotas.

Safeguards:

- Cap batch sizes and request body sizes.
- Use bounded queues and fail fast when overloaded.
- Limit concurrency per tenant or caller.
- Use pagination/chunking for large workloads.
- Set end-to-end deadlines and timeouts.
- Apply rate limiting and load shedding with explicit contracts.
- Monitor queue depth, rejections, saturation, and processing duration.

Backpressure allows consumers to signal maximum processing speed or ask producers to slow down. If the protocol does not directly support backpressure, use quotas, bounded queues, 429/Retry-After, or job admission control.

## 19. Caching and Granularity

Fine-grained APIs can cache each resource independently. Aggregated APIs reduce round trips, yet responses depend on multiple data sources, making cache invalidation harder.

Determine:

- Does the cache key represent a resource or a use case result?
- What freshness requirements does the data have?
- How stale can it be?
- Does changing one part invalidate the entire response?
- Is the cache partitioned by tenant, authorization, and locale?
- Could caching leak data across callers?

Sometimes an aggregated API maintains its own read model updated via events, enabling fast reads without calling multiple services at request time. In exchange, the read model has eventual consistency and requires handling lag/rebuilds.

## 20. Coupling Caused by Overly Large Contracts

Coarse-grained communication reduces operation count, yet payloads and contracts can grow too big. If one endpoint bundles unrelated capabilities, callers are forced to depend on a complex schema and versioning becomes difficult.

Signs of an overly broad contract:

- Many fields only apply to a subset of callers.
- A minor change in one use case forces versioning the entire endpoint.
- Callers must send numerous flags to select processing branches.
- Responses contain excessive sensitive or unnecessary data.
- An error in an unrelated capability fails the entire operation.

Solutions include splitting by use case or capability, creating per-caller projections, or using batch endpoints with per-item outcomes. Coarse-grained does not mean "one endpoint for everything".

## 21. Security and Authorization by Granularity

Coarse APIs cut round trips yet combine multiple actions in one request. The server must authorize every resource and every operation. Never assume access to an order automatically grants permission to read all customer data, internal pricing, or payment status.

Fine-grained APIs can enforce authorization independently per operation, yet require callers to make many calls and raise the chance of unguarded endpoints. Both approaches require:

- Server-side authorization, never trusting client-supplied claims blindly.
- Tenant- and resource-level permission checks.
- Omitting fields the caller is not permitted to see.
- Auditing sensitive operations.
- Payload and batch size limits to prevent abuse.
- Consistent authorization checks for every item in a batch.

Batch APIs must decide how to respond when some items are unauthorized: reject the entire batch or return per-item status without leaking resource existence.

## 22. Versioning and Evolution of Coarse-Grained Contracts

Coarse contracts are often used by many callers. Schema changes can have broad impact. Guidelines:

- Adding optional fields with safe defaults is generally more compatible than removing/renaming fields.
- Consumers should ignore unknown fields when format and contract allow.
- Never change a field's semantics while keeping the same name.
- Use versioning or capability negotiation for breaking changes.
- Maintain contract tests for key consumers.
- Document defaults, nullability, unknown enum values, and partial results.

A batch response must maintain correlation between each request item and its outcome. Do not rely on array index if the contract does not guarantee ordering; use explicit item IDs or keys.

## 23. Measuring Performance Properly

Do not choose granularity based on the assumption that "fewer requests must be faster". Measure under representative workloads:

- Round trips per use case.
- p50, p95, and p99 latencies.
- Throughput and concurrent requests.
- Request/response bytes.
- Serialization and deserialization CPU.
- Database query counts and connection pool wait time.
- Retry rates, timeouts, and partial failure rates.
- Memory allocation, garbage collection, and queue depth.
- Cost per request or per data volume.

Compare the same workload, same data, and same load conditions. Measure both client end-to-end and individual services to check whether latency was merely shifted from caller to provider.

Testing should cover small, medium, and large datasets; normal and burst traffic; slow dependencies; partial failures; retries; cold and warm caches. Microbenchmarks alone are not representative of distributed latency.

## 24. Example Choices for an Order Screen

A screen needs to display order, customer, items, shipment, and payment summary. There are three options:

| Option | Design | Pros | Risks |
| --- | --- | --- | --- |
| A. Multiple fine-grained APIs | Client calls each resource | Resource reuse; independent caching | Many round trips, N+1, client-side orchestration |
| B. One aggregated API | Order summary endpoint | Few round trips, simple caller | Large payload, complex caching/freshness and ownership |
| C. Read model/BFF | Backend-for-Frontend or aggregated projection | Optimized for screen needs | Additional read model, eventual consistency, and operations |

If the screen needs fast responses and data is mostly read-only, a BFF/read model may fit. If callers need to update individual resources independently, fine-grained APIs remain necessary. Both can be combined: fine-grained APIs for resource administration and aggregated APIs for read use cases.

The decision should consider usage frequency, caller count, data freshness, authorization, cacheability, and projection maintenance costs.

## 25. Example Choices for Bulk Updates

Suppose an administrator needs to update the status of 500 products:

- 500 individual requests easily hit rate limits, timeouts, and high overhead.
- One giant request may exceed gateway limits and is hard to retry on partial failure.
- Batching in chunks of 50 items can balance overhead and recoverability.
- If processing takes several minutes, creating an import job and returning a job ID may fit better.

The contract can specify each item has an ID, requested change, and status. The server returns per-item results, including stable validation errors and correlation IDs. The client only retries failed items with retryable semantics; idempotency keys prevent duplicate application.

Chunk sizes should be determined by benchmarks and quotas, not picked arbitrarily. Monitor processing duration, queues, memory, and retry counts.

## 26. Process for Choosing Communication Granularity

When designing APIs or module boundaries, follow these steps:

1. **Identify the caller's use case:** what task is the caller trying to complete?
2. **List operations and dependencies:** which components must the caller invoke, and in what order?
3. **Define ownership boundaries:** which steps belong to the same business process and the same owner?
4. **Count round trips:** which operations are sequential, and which are independent and parallelizable?
5. **Measure payloads:** total bytes, serialization CPU, and body limits.
6. **Define semantics:** atomicity, partial results, idempotency, ordering, and error contracts.
7. **Choose sync/async:** based on deadlines, processing duration, and need for immediate outcomes.
8. **Set load limits:** batch size, concurrency, quotas, timeouts, and backpressure.
9. **Check caching/security:** freshness, per-resource authorization, and data minimization.
10. **Measure representative workloads:** p95/p99, throughput, bytes, CPU, retries, and resource saturation.
11. **Test contracts:** swap implementations while ensuring callers still receive published semantics.
12. **Monitor post-deployment:** observe real latency, failures, and request sizes to tune further.

If a fine-grained API exposes too many internal steps to callers, consider grouping by use case. If a coarse-grained API grows too broad, split by capability or caller need. If payloads grow large, use projections, pagination, or chunking.

## 27. Common Anti-Patterns

**One endpoint per internal operation:** callers must orchestrate, creating chatty interfaces. Design APIs around use cases.

**Stuffing all capabilities into one endpoint:** contracts bloat, versioning and authorization become difficult. Split by meaningful capabilities.

**Unbounded batches:** payloads, memory, and processing times grow unchecked. Enforce batch sizes and chunking.

**Assuming HTTP 200 means every item succeeded:** batches can partially succeed. Return explicit per-item statuses or published atomic semantics.

**Retrying an entire batch when one item fails:** successful operations may repeat. Use idempotency keys and per-item retries when the contract permits.

**Parallelizing every call:** increases load and can break ordering/invariants. Only parallelize independent steps.

**Holding database transactions across network calls:** locks and connections are held too long. Separate local transactions from distributed workflows.

**Using async to hide latency:** callers lose direct results while job states and failures go unmanaged. Design job contracts, retries, and observability.

**Measuring request counts while ignoring payloads:** fewer requests can transfer more data and burn more CPU. Measure bytes, CPU, memory, and p95/p99.

**Coupling clients to internal orchestration:** provider workflow changes force every client to update. Move orchestration to the use case owner.

## 28. Self-Assessment Checklist

Before finalizing communication granularity, confirm:

- [ ] The operation represents a meaningful capability or use case.
- [ ] Callers do not need to know internal step ordering outside their responsibility.
- [ ] Round-trip counts and sequential latencies have been measured.
- [ ] Independent operations are considered for controlled parallelization.
- [ ] Payloads, serialization, and body limits are accounted for.
- [ ] Batches have max sizes, chunking, and clear per-item/all-or-nothing semantics.
- [ ] Transaction boundaries do not hold resources while waiting long periods on the network.
- [ ] Partial failures, retries, and idempotency have explicit contracts.
- [ ] Ordering is only required where genuinely needed.
- [ ] Sync/async modes, job states, and cancellation are documented.
- [ ] Backpressure, timeouts, quotas, and overload policies are configured.
- [ ] Cache freshness and per-resource authorization are guaranteed.
- [ ] Versioning and contract tests protect callers.
- [ ] Benchmarks cover p95/p99, throughput, bytes, CPU, and failure scenarios.
- [ ] Granularity is chosen based on caller needs and ownership, not raw endpoint count.

## 29. Conclusion

Fine-grained communication provides small, composable operations that can be cached or managed independently, but when callers must make many sequential network calls, chatty interfaces raise latency and force callers to know internal orchestration. Coarse-grained communication bundles a use case into a clearer contract, cuts round trips, and returns orchestration to the business owner, yet can introduce large payloads, broad contracts, long transactions, or complex failure semantics.

Decouple internal abstraction granularity from network API granularity: code can use small ports while clients invoke a coarse use-case operation. Apply batching, projections, pagination, or async jobs according to real volumes and requirements. Measure latency, throughput, payloads, CPU, resource contention, and partial failures. A good choice eliminates unnecessary coupling, preserves meaningful contracts, and meets performance targets backed by representative metrics.
