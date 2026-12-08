# Update Lag, Stale Data, and Communicating Truthfully to Users

In a microservices system, a change may already be committed by its data-owning service, yet a screen reading from a cache, read replica, search index, or CQRS read model still displays the previous state. This phenomenon is a routine consequence of **asynchronous synchronization and eventual consistency**, not proof that the action just taken failed.

For example, Payments confirms payment capture, yet the orders page backed by Ordering's projection still displays "Unpaid" for several seconds. If the UI does not distinguish a confirmed payment from an unsynchronized list, the user may pay again and create a duplicate transaction risk.

This lesson focuses on **update lag**, **stale data**, and **communicating truthfully to users** in cross-service queries. The goal is to design backends, API contracts, observability metrics, and UI states so users know what succeeded, what is pending, and whether displayed data is fresh enough to drive decisions.

## 1. Three Questions That Must Be Separated

1. **Has the write/command completed?** Did the authoritative service commit the change, or was it merely accepted for later processing?
2. **Has the replica received the change?** Have the read model, replica, cache, or search index caught up?
3. **As of what point is the user viewing data?** Is the snapshot suitable only for informational display, or is it permitted to drive a critical action?

~~~text
User                       Payments                Read model
  |                           |                         |
  |-- CapturePayment -------->|                         |
  |                           | commit CAPTURED         |
  |<-- CAPTURED --------------|                         |
  |                           |-- PaymentCaptured ----->|
  |                                                     | waiting for event
  |-- GET /orders/1001 -------------------------------->|
  |<-- payment=PENDING (stale snapshot) ----------------|
  |                                                     | apply event
  |-- GET /orders/1001 -------------------------------->|
  |<-- payment=CAPTURED --------------------------------|
~~~

A successful HTTP GET from a read model only proves the read request was served; it does not prove the snapshot reflects all latest events. Conversely, stale state in a read model does not invalidate a commit confirmed by the owner.

**Principle:** decisions modifying money, inventory, permissions, or business state must use the owner's data and rules. Projections can serve fast queries, but must carry contracts on freshness and handling unsynchronized states.

## 2. Concepts to Distinguish

| Term | Exact Meaning | Often Confused With |
| --- | --- | --- |
| Update propagation delay | Time from source commit until the copy applies the change | Query latency |
| Staleness | How far a snapshot lags behind the needed source state | Time elapsed since the API responded |
| Query latency | Time the API takes to answer a read request | Freshness |
| Consumer lag | Progress gap in consuming records from a broker | End-to-end staleness |
| Replica lag | Delay replicating data from primary to replica | Cache TTL |
| Cache age | Time since a cache entry was created or refreshed | Source freshness |
| Read-your-writes | A user sees their own successful writes in subsequent reads | Pure eventual consistency |
| Monotonic reads | A session never sees data regress to an older observed version | Fast queries |
| Eventual consistency | Copies converge if no new writes occur and the system operates normally | Guaranteed convergence in fixed seconds |
| Bounded staleness | Explicit upper bound on staleness under defined conditions | Vague "near real-time" estimates |

Eventual consistency is a consistency model; its name implies no fixed time bound. If a system targets 99% of records appearing within 5 seconds, call that an **SLO**—never claim every record always updates under 5 seconds.

### Four Timestamps with Distinct Meanings

| Timestamp | Who Records It | What You Can Tell the User |
| --- | --- | --- |
| `committedAt`/`sourceOccurredAt` | Owning service when business fact is confirmed | "Recorded by source at..." if verified |
| `projectedAt` | Read model after applying the event | "Aggregated view processed event at..." |
| `fetchedAt` | Query API or client when retrieving the response | "Page loaded data at..." |
| `displayedAt` | UI when rendering | Does not represent source freshness |

If a GET runs at 10:10 and returns a source snapshot from 10:02, stating "Data updated at 10:10" is misleading. If you only know `fetchedAt`, write "Data loaded at 10:10"; if you actually know a source watermark, you may write "Data synchronized through..." within its proven scope.

## 3. Where Stale Data Originates in Cross-Service Queries

### 3.1. Read Replicas

~~~text
Orders primary database
  -> asynchronous replication
  -> read replica
  -> Order Query API
~~~

Writes commit on the primary before reaching the replica. If the UI writes and immediately sends a GET to a replica, the new order may be missing. For read-your-writes, read directly from primary for a bounded window or use database-supported session tokens.

### 3.2. CQRS/Read Models

~~~text
Ordering transaction
  -> transactional outbox
  -> broker
  -> projection consumer
  -> query database
  -> API
  -> UI
~~~

Delay can accumulate at the publisher, broker, hot partitions, consumer downtime, retries, database locks, backfills, or index updates. An API can respond in 40 ms while serving a record lagging by 8 seconds.

### 3.3. Multi-Layer Caching

~~~text
Source -> read model -> service cache -> CDN -> browser cache -> UI
~~~

A 30-second TTL does not mean source data is at most 30 seconds old. The cache may have just refreshed from a read model already 60 seconds behind. Measure freshness end-to-end rather than only cache-entry age.

### 3.4. Search Indexes

Catalog marks a product inactive, yet the search index updates late. Search still lists the hidden item. When the user opens details or places an order, the owner must confirm the actual state.

### 3.5. API Composition

An overview page calls Ordering, Payments, and Shipping at different instants. Each response may be current within its service, yet combined they do not form a system-wide atomic transactional snapshot. This can be either a valid intermediate state or skew from event delay. The UI must distinguish both cases using domain state.

## 4. Timeline of a Succeeded Action Whose Read Still Appears Stale

Suppose a customer cancels an order:

~~~text
10:00:00.000  Client sends CancelOrder
10:00:00.080  Ordering commits CANCELLED, version=8
10:00:00.090  Ordering returns canceled result, version=8
10:00:00.110  Outbox publisher begins sending
10:00:00.200  Broker receives OrderCancelled(version=8)
10:00:01.600  Projection consumer reads event
10:00:02.320  Read model commits version=8
10:00:02.350  Query API returns version=8
~~~

At 10:00:00.300, a GET on the read model may return `PROCESSING` version=7. A fast response does not make it more accurate. Here, **propagation lag to the read model** is about 2.24 seconds. Meanwhile, the UI holds receipt version 8 from the owner and must not regress the displayed state back to `PROCESSING`.

| Moment | Owner | Read Model | UI Wording |
| --- | --- | --- | --- |
| Before cancel | `PROCESSING` v7 | `PROCESSING` v7 | "Processing" |
| After owner commit | `CANCELLED` v8 | `PROCESSING` v7 | "Order canceled; list updating" |
| Event still in flight | `CANCELLED` v8 | `PROCESSING` v7 | Keep confirmation receipt; continue waiting |
| Projection catches up | `CANCELLED` v8 | `CANCELLED` v8 | "Canceled" |
| Projection stuck long | `CANCELLED` v8 | `PROCESSING` v7 | "Canceled, but unable to refresh list yet" |

This example describes a command **completing immediately at the owner**. If `CancelOrder` only returned `ACCEPTED` to process asynchronously, do not display "Canceled"; say "Cancellation request received, processing."

## 5. Choosing Consistency Levels by Business Decision

Never apply the same freshness requirement to every screen.

| Scenario | Consistency / Freshness to Consider | UX Approach |
| --- | --- | --- |
| Recent orders list | Can be eventual, but should support read-your-writes | Show receipt after action, refresh in background |
| Revenue dashboard | Batch updates acceptable if timestamped | "Metrics as of..." |
| Product recommendations | Stale snapshot acceptable | Do not block UI |
| Informational stock display | Can be estimated | "Availability will be confirmed at checkout" |
| Stock during reservation | Authoritative decision at Inventory | Reject clearly if out of stock |
| Price at order lock | Valid quote re-verified by owner | Show price change if quote expired |
| Payment status | Query operation/payment owner when unclear | Never auto-initiate a new charge |
| Balances, limits, permissions | Usually requires strict checks at owner | Never decide from unverified cache |
| Shipment tracking | Slow partner updates acceptable | "Carrier last updated at..." |

Staleness tolerance must be defined **per decision**. Catalog may display estimated stock, whereas `ReserveStock` must check authoritative inventory. A service serving stale data for reference must forbid callers from treating that data as a transaction precondition.

## 6. Read-Your-Writes: Never Let Old Responses Overwrite New Data

After a command commits, the owner can return the resource and version:

~~~http
POST /orders/ord-1001/cancel
Idempotency-Key: cancel-ord-1001-attempt-1

HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-1001",
  "status": "CANCELLED",
  "aggregateVersion": 8
}
~~~

The client saves the minimum known version: **8**. Subsequent GETs can send `minVersion`:

~~~http
GET /orders/ord-1001?minVersion=8

HTTP/1.1 202 Accepted
Retry-After: 1
Content-Type: application/json

{
  "state": "PROJECTION_PENDING",
  "currentProjectionVersion": 7,
  "requiredVersion": 8
}
~~~

HTTP 202 here is an **illustrative contract choice**. Alternatives include HTTP 200 with pending metadata, 409 with a clear error code, or routing to the owner. What matters is not returning v7 labeled `FRESH` against a v8 requirement, and not holding HTTP connections open indefinitely.

### Implementation Steps

1. Command responses return confirmed state and `aggregateVersion` if committed.
2. UI updates displayed state directly from the owner's response.
3. UI tracks `minimumVisibleVersion` per aggregate within the session.
4. Query API returns a snapshot meeting the version or an explicit pending status.
5. Client refuses to overwrite newer state with lower-version snapshots.
6. Once the read model reaches the required version, UI clears the syncing badge.

Never compare Order versions with Payment versions as a global counter. Scope tokens explicitly: `aggregateId`, stream, tenant, or source. Multi-section pages need per-section metadata rather than one fake page-wide version.

### Monotonic Reads

Beyond read-your-writes, switching between replica A and B can yield v10 then v8. If the experience must not regress, maintain a session version watermark and apply only eligible response versions. A later request is not guaranteed fresher data if routed to a lagging replica.

## 7. Approaches to Achieving Read-Your-Writes

**Approach A — Use write receipts:** Once a command finishes, UI displays the owner's result while awaiting read-model convergence. Low overhead and simple. Do not apply when a command is merely `accepted`.

**Approach B — Wait for projection to reach `minVersion`:** Query service performs a bounded wait, e.g., up to a small cap, then returns pending if unmet. Enforce timeouts and limit concurrent waiting requests.

**Approach C — Fallback to reading the owner:** When the projection lags and stakes are high, query the authoritative source. Improves reliability but can overload the owner and increase runtime coupling; guard with rate limiting, timeouts, and circuit breakers.

**Approach D — Session affinity/causal tokens:** Use database/storage features to read from replicas caught up to a write token. Verify actual storage support rather than assuming a load balancer provides it.

**Approach E — Optimistic UI with rollback:** UI updates optimistically before server confirmation. Suitable for low-risk edits such as drafts. Roll back and notify if rejected. For payments, refunds, or irreversible cancellations, generally avoid calling optimistic state completed.

Approaches can be combined. Choose based on correctness, latency, load, UX, and operational cost.

## 8. APIs Should Return Honest Freshness Metadata

A response can separate data and metadata:

~~~json
{
  "data": {
    "orderId": "ord-1001",
    "status": "PROCESSING"
  },
  "consistency": {
    "source": "order-read-model",
    "aggregateVersion": 7,
    "sourceOccurredAt": "2026-11-11T09:59:57Z",
    "projectedAt": "2026-11-11T10:00:01Z",
    "fetchedAt": "2026-11-11T10:00:02Z",
    "freshnessStatus": "UNKNOWN"
  }
}
~~~

Why is `freshnessStatus` `UNKNOWN`? The Query API knows which version the read model applied, **not whether the owner already has unpublished version 8 or 9**. It cannot guarantee the snapshot is the absolute latest simply because `projectedAt` is recent.

Fields to consider:

- **`aggregateVersion`:** owner entity/aggregate version reflected.
- **`sourceOccurredAt`:** when the business fact was recorded at the source.
- **`projectedAt`:** when the consumer committed the corresponding projection.
- **`fetchedAt`:** when the API retrieved the snapshot to respond.
- **`sourceWatermark`:** proven source progress within an explicit scope.
- **`minimumRequiredVersion`:** version requested by caller after a write.
- **`freshnessStatus`:** `FRESH`/`STALE`/`UNKNOWN` per defined criteria.
- **`warningCode`:** `PROJECTION_PENDING`, `SOURCE_UNAVAILABLE`, `PARTIAL_DATA`, etc.
- **`pendingOperationId`:** identifies an in-flight workflow, not proof of completion.

Not all fields belong in public APIs. Design a minimal interpretable contract without leaking internal topology or sensitive data. If you only know load time, label it `fetchedAt`, never `latestSourceUpdatedAt`.

## 9. Timestamps Do Not Replace Watermarks

Receiving an event with `occurredAt = 10:02` does not prove all events up to 10:02 have been processed. A 10:01 event may sit on another partition or in an unpublished producer outbox. Service clocks can also skew.

For event-driven projections, store a per-aggregate version/sequence:

~~~text
OrderPlaced(orderId=1001, version=1)
OrderConfirmed(orderId=1001, version=2)
OrderCancelled(orderId=1001, version=3)
~~~

Read model:

~~~text
order_id = 1001
status = CANCELLED
last_applied_aggregate_version = 3
projected_at = 10:00:02
~~~

If a client holds write receipt v3, snapshot v3 satisfies read-your-writes for that aggregate. Yet v3 **does not prove** v4 does not exist at the owner. In Kafka, offsets order messages within one partition, not globally across partitions. Multi-partition watermarks require explicit scopes and rules for in-flight messages, DLTs, and replays.

### Watermark Pitfalls

- Advancing consumer offset commits ahead of projection DB commits.
- Taking the highest offset while smaller records are still processing asynchronously.
- Treating broker `lag=0` as proof no changes sit in the outbox.
- Using the latest event's timestamp as proof all earlier events arrived.
- Summing offsets across partitions and interpreting them as a global version.
- Comparing versions across unrelated domains like Order and Payment.
- Sending failed events to a DLQ while marking the read model "complete."

A trustworthy watermark is an **explicitly bounded guarantee**, not merely a number in a payload.

## 10. Designing Six UI States

| UI State | What Backend Knows | Suggested Copy |
| --- | --- | --- |
| `LOADING` | No data to display yet | "Loading information..." |
| `FRESH` | Snapshot meets verified freshness criteria | Standard display or "Updated" |
| `STALE_USABLE` | Stale snapshot usable for reference tasks | "Info may be out of date. Refreshing..." |
| `PENDING_WRITE` | Command accepted, not yet completed | "Request received. Processing..." |
| `CONFIRMED_BUT_PROJECTING` | Owner confirmed; projection not yet converged | "Action succeeded. List is updating..." |
| `UNKNOWN_OR_ERROR` | Cannot load or verify status | "Unable to check latest info. Try again." |

Multi-section pages also need `PARTIAL`: "Order details loaded, but shipping is temporarily unavailable." Never replace failed sections with defaults like `payment=UNPAID`, `revenue=0`, or `inventory=0`, because **missing data** differs from **confirmed zero**.

### Clear Copy Examples

- "Order cancellation request received. We are processing it."
- "Order canceled. The order list may take a moment to update."
- "Payment is being verified. Please do not pay again."
- "Revenue figures through 09:55; page loaded at 10:01."
- "Shipping details last updated by carrier at 09:40."
- "Unable to verify current stock; we will recheck before confirming your order."

Misleading phrasing to avoid:

- "Payment succeeded" when the provider only returned `ACCEPTED`.
- "Payment failed" because the read model still says `PENDING`.
- "Updated in real time" when analytics pipelines lag by minutes.
- "Order not found" right after `201 Created` from the owner before projection creation.
- "Price guaranteed valid" solely because a catalog cache TTL has not expired.

UX must tell **users what they should do**, especially when the next action carries financial consequences.

## 11. Distinguishing Loading, Refreshing, and Stale

A page with cached data can render the snapshot immediately and refresh in the background (stale-while-revalidate):

~~~text
1. Client has cached OrderList.
2. Page opens: render list with "Refreshing" badge.
3. Request sent to Order Query API.
4. When fresh enough response arrives, update list and clear badge.
5. On network error, keep stale snapshot if safe and show warning.
6. If a newer write-receipt version exists, forbid stale snapshots from overwriting it.
~~~

This fits product lists, histories, and non-transactional dashboards. It must never authorize capturing payments or granting permissions from cache.

**TTL** bounds entry lifetime, not freshness. If a cache just populated from a lagging projection, cache age is near zero while contents remain stale. Measure end-to-end freshness and perform version-aware updates.

### When Not to Display Stale Data

- Deciding capture or refund amounts.
- Granting, revoking, or checking critical access permissions.
- Reserving stock or approving contended transactions.
- Executing irreversible operations based on unclear states.
- Displaying another tenant's/user's data due to flawed cache keys.

In those cases, if the owner is unavailable, block the action or enter an unverifiable state rather than silently using old data.

## 12. Preventing UI "Regressions" from Out-of-Order Responses

Scenario:

~~~text
t0: GET A starts, reads version 7
t1: user sends CancelOrder
t2: owner commits and returns CANCELLED version 8
t3: UI shows "Canceled" version 8
t4: GET A returns PROCESSING version 7
t5: if frontend applies the older response, UI regresses to PROCESSING
~~~

Prevention:

- Maintain `minimumVisibleVersion` per aggregate in session state.
- Accept snapshots only if their version is not lower than what is already displayed.
- For older responses, ignore them or warn that the projection is lagging.
- For optimistic actions, track pending/confirmed states separately instead of a single status flag.
- For search/filter requests, use request sequence IDs or `AbortController` to discard obsolete responses.

Pseudocode:

~~~javascript
const versions = new Map();

function renderSnapshotIfCurrent(snapshot) {
  const key = snapshot.orderId;
  const floor = versions.get(key) ?? -1;

  if (snapshot.aggregateVersion < floor) {
    return { applied: false, reason: "STALE_RESPONSE" };
  }

  versions.set(key, snapshot.aggregateVersion);
  renderOrder(snapshot);
  return { applied: true };
}

function onCancelConfirmed(receipt) {
  const current = versions.get(receipt.orderId) ?? -1;
  versions.set(receipt.orderId, Math.max(current, receipt.aggregateVersion));
  renderOrderStatus(receipt.orderId, "CANCELLED");
}
~~~

Illustrative code only. An API aggregating multiple aggregates lacks a single global version, so track versions/provenance per field or section. A later request is not guaranteed fresher data if routed to a slow replica; request sequence IDs prevent out-of-order UI application without replacing source versions.

## 13. Java Example: Query Response with Metadata

An API can separate data from freshness:

~~~java
import java.time.Instant;

public record FreshnessMetadata(
    String source,
    Long aggregateVersion,
    Instant sourceOccurredAt,
    Instant projectedAt,
    Instant fetchedAt,
    String status
) {}

public record OrderView(
    String orderId,
    String status,
    long totalMinor,
    String currency
) {}

public record OrderQueryResponse(
    OrderView order,
    FreshnessMetadata consistency
) {}
~~~

Query service accepting `minVersion`:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderQueryController {
    private final OrderProjectionRepository repository;

    public OrderQueryController(OrderProjectionRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public ResponseEntity<?> getOrder(
            @PathVariable String id,
            @RequestParam(required = false) Long minVersion) {

        OrderProjection p = repository.findByOrderId(id);

        if (p == null) {
            // Handle 404 right after a write receipt explicitly:
            // it may be a pending projection rather than truly nonexistent.
            return ResponseEntity.notFound().build();
        }

        if (minVersion != null && p.version() < minVersion) {
            return ResponseEntity.status(202)
                .body(Map.of(
                    "state", "PROJECTION_PENDING",
                    "currentVersion", p.version(),
                    "requiredVersion", minVersion
                ));
        }

        var view = new OrderView(
            p.orderId(), p.status(), p.totalMinor(), p.currency());

        var freshness = new FreshnessMetadata(
            "order-read-model",
            p.version(),
            p.sourceOccurredAt(),
            p.projectedAt(),
            Instant.now(),
            "UNKNOWN"
        );

        return ResponseEntity.ok(new OrderQueryResponse(view, freshness));
    }
}
~~~

Add imports for Spring types and `Map`; `Repository`/`Projection` are application-defined types. This snippet omits auth/tenancy, caching, bounded waits, negative caching, and owner fallbacks. It is a conceptual sketch, not a production-complete service.

Crucially, the controller returns `UNKNOWN` because it sees only the local snapshot. Given `minVersion=8` and `p.version()=8`, it can confirm the **minimum version requirement is met** without claiming this is the absolute latest version.

## 14. Asynchronous Commands: Accepted Differs from Completed

A long-running `CancelOrder` may return:

~~~http
POST /orders/ord-1001/cancel

HTTP/1.1 202 Accepted
Location: /operations/op-cancel-1001

{
  "operationId": "op-cancel-1001",
  "status": "ACCEPTED"
}
~~~

In the UI, "Cancellation request received" is accurate; "Order canceled" is premature. The client checks operation status (via polling, SSE, WebSocket, or webhook) until the owner reports `COMPLETED`/`REJECTED`/`FAILED`.

When the owner confirms `COMPLETED` while the read model still lags, the UI enters `CONFIRMED_BUT_PROJECTING`. Once the read model converges, clear the syncing notice. If the outcome is unknown due to a network timeout, query by `operationId`/idempotency key before retrying.

### Avoiding Duplicate Payment Actions

A payment request can time out after the gateway already captured funds. If the read model still displays `PENDING`, the UI must state "Verifying" and check the authoritative Payment operation—never start a new payment operation just because an HTTP response dropped. Keep idempotency keys stable per business operation; reconciliation must resolve ambiguous states.

## 15. Aggregated Pages with Different Freshness per Section

An order page may combine:

- Order status from Ordering's projection.
- Payment status from Payments' authoritative API.
- Shipment tracking from Shipping's cache.
- Product recommendations from a recommendation model.

Never slap a single "Updated at 10:00" label across the whole page when each section comes from a different timestamp.

Example response:

~~~json
{
  "orderId": "ord-1001",
  "sections": {
    "order": {
      "data": {"status": "CONFIRMED"},
      "source": "ordering-projection",
      "aggregateVersion": 8
    },
    "payment": {
      "data": {"status": "CAPTURED"},
      "source": "payments",
      "fetchedAt": "2026-11-11T10:01:00Z"
    },
    "shipment": {
      "data": null,
      "warningCode": "UPSTREAM_UNAVAILABLE"
    }
  }
}
~~~

In the UI: "Order confirmed," "Payment succeeded," "Shipping details temporarily unavailable." Never convert `shipment=null` into "Not shipped," as those carry opposite meanings.

If a non-critical section fails, the rest can render. If missing data is a mandatory precondition for payment/shipping confirmation, never fabricate optimistic defaults just to make the page look whole.

## 16. A 404 from a Projection Does Not Guarantee Nonexistence

Consider:

~~~text
POST /orders -> owner returns 201 Created, orderId=1001
GET /orders/1001 -> read model returns 404
~~~

This occurs when the creation event has not yet reached the projection. A 404 from a read model when the client holds a write receipt differs from a 404 from the authoritative owner.

Design:

1. If the client holds an order-creation receipt and `minVersion`, treat 404 within a reasonable window as `PROJECTION_PENDING`.
2. Display "Order created; updating details page."
3. Poll with backoff/timeout or fall back to the owner after the deadline.
4. If the owner later confirms no record exists, handle as a consistency incident per policy.
5. Avoid long-lived negative caching of 404s without invalidation, especially for newly created resources.
6. If the client has no receipt, 404 remains a valid outcome; never assume every 404 is pending.

Besides eventual consistency, 404 may reflect missing permissions, wrong tenant/region, or genuine deletion. Fallbacks must never leak another user's data.

## 17. Cache Invalidation, ETags, and Stale-While-Revalidate

Common tools:

**TTL:** caps cache-entry age, not source staleness.

**Event invalidation:** on `OrderUpdated`, evict or refresh affected caches. Events can lag, requiring retries, outbox, and monitoring.

**ETag/`If-None-Match`:** supports revalidation and saves bandwidth. `304 Not Modified` means the representation still matches the queried validator, not that all upstreams have converged.

**Stale-while-revalidate:** serves stale snapshots immediately while refreshing asynchronously. Requires clear badges/states and must never drive high-stakes decisions without authoritative rechecks.

**Version-aware cache:** prevent a v7 snapshot update from overwriting v8 in cache. Use conditional writes/compare-and-set by version.

**Negative caching:** 404/empty entries need short TTLs or explicit invalidation, especially for newly created resources.

**Security-aware cache keys:** include tenant, user, role, locale, currency, and policy. Never share one key across distinct privacy or permission scopes.

**Backpressure and stampede control:** concurrent refreshes upon TTL expiry can overwhelm the owner. Apply jitter, single-flight coalescing, or rate limiting.

## 18. Stale Data and Conflicts When Editing Forms

If a user opens a form at version 7, someone else saves version 8, and the first user submits v7, they overwrite the newer edit. This is a **lost update**, more severe than delayed display.

Use optimistic concurrency with `ETag`/`If-Match`:

~~~http
GET /profiles/customer-71

HTTP/1.1 200 OK
ETag: "profile-v7"

{
  "customerId": "customer-71",
  "displayName": "An"
}
~~~

When submitting edits:

~~~http
PATCH /profiles/customer-71
If-Match: "profile-v7"

{
  "displayName": "An Nguyen"
}
~~~

If the owner is already at v8:

~~~http
HTTP/1.1 412 Precondition Failed

{
  "code": "VERSION_CONFLICT",
  "message": "Information has changed. Please reload the latest data."
}
~~~

The UI should prompt reloading and comparing changes before saving. Never auto-retry the old form by stripping `If-Match`, as that overwrites valid updates. ETags must be validated by the write-owning service, not estimated by a stale read model.

## 19. Search Queries, Sorting, and Pagination

Search index results may lag the owner. A hidden product might still appear in listings; opening details yields 404/410 or unavailable from the owner. The UI should state "This item recently changed or is no longer available" with a path back to results, rather than crashing.

Pagination is also affected by concurrent writes:

- Page 1 is read before a new insert.
- Page 2 is read after the insert, shifting offsets.
- Items may be duplicated or skipped.

Cursor pagination tied to snapshots/versions improves stability when snapshot semantics are explicitly defined. When sorting by `updatedAt` across services, clock skew and event lag can disturb expected ordering. Never treat raw timestamps as strictly ordered versions.

## 20. Measuring End-to-End Update Propagation Delay

To measure, record milestones with correlation IDs:

~~~text
t_commit   : owner commits business state
t_outbox   : publisher reads event from outbox
t_broker   : broker accepts message
t_consume  : consumer receives message
t_apply    : projection DB commits new state
t_visible  : query API can serve new version
t_render   : UI displays converged state
~~~

Break down lag:

- Publish delay = `t_broker - t_commit`.
- Queueing delay = `t_consume - t_broker`.
- Processing delay = `t_apply - t_consume`.
- Projection propagation = `t_apply - t_commit`.
- Query visibility lag = `t_visible - t_commit`.
- User-perceived lag = `t_render - time user received confirmation`.

Timestamps across hosts suffer clock skew. Use distributed tracing, synchronized clocks, and version/offset markers where needed. Never treat raw cross-host timestamp deltas as absolute ground truth.

### Suggested Metrics

| Metric | What It Answers |
| --- | --- |
| `projection_delay_seconds` p50/p95/p99 | How long do events take to reach the projection? |
| `outbox_oldest_pending_age` | Are events stuck before the broker? |
| `consumer_lag` / `queue_depth` | Is the consumer keeping up with the broker? |
| `projection_apply_errors` | Are there deserialization, transaction, or schema errors? |
| `dlq_count` / `dlq_oldest_age` | Are messages sitting unprocessable for too long? |
| `stale_response_ratio` | How many requests exceed the freshness policy? |
| `min_version_pending_ratio` | How many read-your-writes requests had to wait? |
| `read_your_writes_violations` | Were any responses older than a confirmed write version? |
| `reconciliation_backlog` | How many entities have drifted and await repair? |
| `api_query_latency` p95/p99 | Are queries fast or slow? |
| `business_completion_delay` | How long do users wait for workflows to finish? |

Never use high-cardinality business IDs like `orderId` as metric labels. Keep IDs in traces/logs and aggregate metrics by service, event type, environment, and region within bounded cardinality.

## 21. Freshness SLIs/SLOs

An SLI:

~~~text
freshness_success_ratio =
  changes reflected in Order Query API within 5 seconds
  / total valid changes committed in Ordering
~~~

An **illustrative** SLO, not a universal standard: "99.5% of Order changes appear in the read model within 5 seconds under defined operating conditions." Specify measurement windows, maintenance exclusions, observed sources, failed-event handling, and measurement methodology.

Track p95/p99, not averages alone. A pipeline averaging 300 ms can still leave 1% of users waiting over a minute. Weigh severity per business operation and fallback capability.

When an SLO is breached:

- Inspect outbox, broker, consumer, database, and caches to isolate the slow tier.
- Trigger alerts or degraded UI if stale display is permitted.
- For payments/authorization, switch to "Unable to verify" and query the owner instead of guessing.
- Rate-limit fallback calls to prevent cascading outages.
- Maintain runbooks, incident owners, and recovery verification based on real metrics.

An SLO is valid only when measured end-to-end; zero consumer lag does not prove the publisher drained the outbox.

## 22. Consumer Lag and Watermarks Do Not Equal Fresh Data

In Kafka, offset lag measures how far a group trails the broker's latest records per partition. Yet:

1. The outbox producer may hold unpublished records, leaving broker lag zero.
2. The consumer may commit offsets before the projection transaction commits.
3. Events for one aggregate may span partitions or change keys.
4. The consumer may skip failing records into a DLT while advancing offsets.
5. Replaying old events can leave latest timestamps inaccurate.
6. A late business event arrives with an earlier `occurredAt` than already-applied events.

Therefore, projections should persist `lastAppliedAggregateVersion`/sequence or a well-scoped watermark **in the same transaction as the projection update**. Never infer "fully caught up" solely from `lag = 0`.

### Reconciliation

When events may be missed or progress is suspect, run reconciliation jobs comparing authoritative sources against read models by entity/version/partition and repair drift. To rebuild projections, ensure sufficient replay sources exist: long enough event retention, snapshots + change feeds, or owner backfills. Never assume brokers store events forever.

## 23. Polling, SSE, and WebSockets

UI update mechanisms:

| Mechanism | Fit | What Must Be Handled |
| --- | --- | --- |
| Polling | Tracking operations over seconds/minutes | Backoff, `Retry-After`, deadlines |
| Server-Sent Events | One-way server-to-client status pushes | Reconnects, `Last-Event-ID`, auth, proxy timeouts |
| WebSocket | Bidirectional or continuous updates | Reconnects, ordering, backpressure, sessions |
| Manual refresh | Infrequently changing reports | Clear freshness labels and error states |
| Push/mobile notifications | Long workflows after user leaves page | Notifications are not guaranteed exactly once |

An `"OrderUpdated"` push event **can arrive before the query projection catches up**. If an immediate GET still returns stale data, carry `minVersion` with the event, wait for the projection watermark, or query the owner for critical actions.

### Safe Polling

1. Poll against a stable `operationId`; **never re-submit commands** on each poll.
2. Apply backoff with jitter to avoid thundering herds.
3. Stop once the operation reaches a terminal state per contract.
4. Enforce deadlines with fallback UX: "Unable to verify result yet. Try again or contact support."
5. Throttle/pause background tab polling where appropriate without losing completion tracking.
6. Upon return, re-read owner state before proceeding with risky actions.

Switching from polling to SSE does not make the read model more strongly consistent; it only changes how updates reach the client.

## 24. Scenario-Based UI Patterns

### 24.1. Order History

~~~text
My Orders

[Information may update with a slight delay.]
Last loaded: 10:01.    [Refresh]

#1001    Processing
         Cancellation confirmed; list is syncing.
#1002    Delivered
#1003    Refunding
~~~

Order #1001 still sits in an older projection version while the owner receipt confirms the newer version. The UI prioritizes the newly received confirmation and explains the list lag rather than flipping statuses back and forth.

### 24.2. Payment

~~~text
Payment for Order #1001

Verifying payment status.
Please do not pay again while checking.

[Check status again]  [Contact support]
~~~

Once Payments returns `CAPTURED`, the UI displays success from the owner without waiting for Analytics/Order projections to catch up. When it is unknown whether the owner committed, neither declare success nor declare failure.

### 24.3. Dashboard

~~~text
Today's Revenue
159,900,000 ₫

Figures aggregated through 09:55.
Page loaded at 10:01.
[Refresh]
~~~

Without a reliable source watermark, never fabricate "aggregated through 09:55" from the latest record's timestamp. Display only timestamps the pipeline can prove, or use weaker wording.

### 24.4. Inventory

~~~text
Product A100
Status: In stock (informational)
Availability will be verified at order confirmation.

[Add to cart]
~~~

Actual `ReserveStock` must be handled by Inventory with invariants and concurrency control. Listing-page stock counts are informational, never reservation guarantees.

## 25. Handling Partial Failures in API Composition

An aggregated page depends on three services. If Shipping times out while Ordering and Payments succeed, return available sections alongside a warning:

~~~json
{
  "orderId": "ord-1001",
  "data": {
    "orderStatus": "CONFIRMED",
    "paymentStatus": "CAPTURED",
    "shipmentStatus": null
  },
  "warnings": [
    {
      "section": "shipment",
      "code": "UPSTREAM_UNAVAILABLE",
      "message": "Unable to load shipping status."
    }
  ]
}
~~~

The UI must not turn `shipmentStatus=null` into `NOT_SHIPPED` and claim the order has not shipped. Null from failure differs from confirmed business non-shipment. Likewise, failed payment fetches must never become `UNPAID` or `0`.

When sections hold differing versions, attach `source`, `fetchedAt`, and `sourceVersion` per critical section. One shared `lastUpdated` across the page misleads users.

## 26. Common Design Mistakes

**Mistake 1 — HTTP 200 means "latest data."** Queries may read replicas/caches. Define freshness contracts and `sourceVersion` where needed.

**Mistake 2 — Using `fetchedAt` as source time.** Displaying "Updated 10:10" for a 10:02 snapshot. Separate fetch time from source time.

**Mistake 3 — Watching consumer lag alone.** Consumer lag=0 while the outbox has not published. Measure end-to-end propagation and source watermarks.

**Mistake 4 — Old GET overwrites new receipt.** UI shows Canceled v8 then reverts to Processing v7. Track `minimumVisibleVersion` and discard stale responses.

**Mistake 5 — Timeout means command failed.** The gateway may have committed while the response dropped. Use idempotency keys/operation statuses and reconciliation.

**Mistake 6 — Returning 404 from projection right after 201.** The resource exists at the owner while the copy is not created yet. Use write receipts, pending states, and fallbacks.

**Mistake 7 — Default values turning unknown into false/zero.** Payment source unavailable yet UI displays `UNPAID`. Use `UNKNOWN` and warnings.

**Mistake 8 — Treating ultra-short TTLs as a silver bullet.** Overloads owners without fixing consumer lag. Use versioning, invalidation, and pipeline metrics.

**Mistake 9 — Skipping intermediate states.** Calling an `accepted` command `completed`. Build proper pending/confirmed/rejected state machines.

**Mistake 10 — Infinite spinners.** Users have no clue what happened. Enforce deadlines, `Retry-After`/backoff, lookup paths, and support options.

**Mistake 11 — One freshness label for every section.** Order and shipment come from different sources. Provide per-section provenance.

**Mistake 12 — Flawed cache security.** Stale data from another user/tenant leaks after session switches. Key and invalidate caches by permissions.

**Mistake 13 — Retrying financial actions with new operations.** Staleness causes double charges. Check the owner and enforce idempotency.

**Mistake 14 — Applying out-of-order events without version checks.** Projections regress state. Enforce `aggregateVersion` and idempotent handlers.

**Mistake 15 — Using source timestamps as total ordering.** Clocks skew and events arrive late. Use sequences/watermarks with explicit semantics.

## 27. Testing Stale-Data Scenarios

### Unit/Contract Tests

- Query responses emit consistent version/timestamp metadata.
- `minVersion` higher than projection returns pending rather than `FRESH`.
- Unknown source freshness never turns into `FRESH`.
- Duplicate `eventId` in consumers does not apply side effects twice.
- Lower event versions do not overwrite higher projection versions.
- Command APIs distinguish `ACCEPTED` from `COMPLETED`.
- Unreachable upstream fields serialize as missing/warning rather than fabricated values.

### Integration Tests

- Owner commits while outbox delays: UI does not misread command as failed.
- Broker redelivery after consumer DB commit: projection counters/states stay accurate.
- Query hitting a replica lagging 10 seconds: `minVersion` or fallback behaves correctly.
- Client receives v7 response after v8 receipt: UI does not regress state.
- Push event arrives before projection apply: client waits cleanly for `minVersion`.
- Payment times out after capture: retries do not create new charges.
- Projection returns 404 immediately after Order creation: UI displays pending.
- Cache holds 404 before record appears: invalidation/TTL handles it cleanly.
- Shipping API times out: page displays Order and Payment with a warning.

### UX/Chaos Tests

- Users see a "Refreshing" indicator while cached data is displayed.
- With an authoritative receipt, the screen never regresses to older state.
- When SLOs breach, warnings appear; upon recovery, warnings clear based on metrics.
- Spinners terminate or transition to actionable states.
- "Retry" buttons query status rather than submitting new commands.
- Screen readers announce critical state changes without spamming on every poll.
- Consumer stops 30 seconds and recovers: projection converges, backlog drains, UI clears stale notice.
- Broker outage and outbox backlog: dashboards distinguish where the stall occurred.

## 28. Exercise: Order Detail Page with Asynchronous Payment

A system has:

- Ordering owning Order status.
- Payments owning payment operations.
- Shipping owning shipments.
- Order Query Service building projections from events.
- `PaymentCaptured` occasionally taking 6–10 seconds to appear in the projection.
- Schema bugs causing consumer lag to climb to several minutes.

Requirements:

1. UI displays accurately once Payments confirms `CAPTURED`.
2. Prevent a second charge while the projection still shows `PENDING`.
3. Order lists may lag, provided they show labels and a refresh action.
4. When projection lag exceeds SLO, offer degraded states and owner lookups.
5. Missing sections are clearly distinguished from negative business states.
6. Operations can pinpoint whether failures lie in outbox, broker, consumer, DB, or cache.

Solution approach:

**Step 1 — Identify owners.** Payments determines `CAPTURED`, Ordering determines Order status, Shipping determines shipment status.

**Step 2 — Write receipts.** Payments returns `paymentId`, `operationId`, status, and scoped version upon completion; UI saves the receipt.

**Step 3 — Query contract.** Read model returns order snapshot and metadata; payment section carries separate provenance. If the projection trails `expectedVersion`, the API returns pending.

**Step 4 — UI.** Show "Payment succeeded. Order details are updating," hiding the pay-again button.

**Step 5 — SLO.** Set propagation targets from product requirements and verify via end-to-end tracing—e.g., 99% within 10 seconds, backed by real metrics.

**Step 6 — Degraded mode.** Beyond deadline, query authoritative Payments with rate limits and warnings. If the source is also down, state unable to verify and show support paths.

**Step 7 — Fault testing.** Inject outbox delays, consumer crashes, duplicate events, out-of-order responses, and payment timeouts. Verify UI never regresses and never double-charges.

~~~text
Payments authoritative CAPTURED
     |--------------------> UI knows operation result
     |
     +-- outbox -> broker -> projection
                                |
                                v
                          Query API versioned
                                |
                                v
                     UI converges at target version
~~~

Success is not every screen updating instantaneously—it is users receiving truthful feedback on outcomes and never being nudged into harmful actions by stale reads.

## 29. Pre-Release Checklist

1. **Owners:** Which service owns each critical field and decision?
2. **Query path:** Are caches, replicas, brokers, projections, or search indexes involved?
3. **Freshness requirements:** What staleness is acceptable per action?
4. **Write status:** Does the command return `ACCEPTED` or `COMPLETED`?
5. **Read-your-writes:** Are receipt/version tokens or owner reads in place?
6. **Watermarks:** Does projection progress have clear evidence and scope?
7. **Timestamps:** Are `occurredAt`, `projectedAt`, and `fetchedAt` shown accurately?
8. **Caching:** Are TTLs, negative caching, invalidation, and permission-scoped keys addressed?
9. **UI:** Does it distinguish loading, stale, pending, confirmed, error, and partial?
10. **Copy:** Does messaging state only what the system truly knows?
11. **CTAs:** Are risky actions disabled when status is unclear?
12. **Polling/push:** Are backoff, deadlines, reconnects, and non-duplicating polls handled?
13. **SLOs:** Is end-to-end lag measured by percentiles?
14. **Runbooks:** Can operators inspect outbox, broker, consumer, DB, cache, and replays?
15. **Recovery:** When events are lost or retention expires, do reconciliation/backfills exist?
16. **Versioning:** Are delayed/duplicate/out-of-order events prevented from regressing state?
17. **Concurrency:** Is optimistic locking/`If-Match` enforced when saving forms from older snapshots?
18. **Security:** Do caches and partial responses respect tenant/permission boundaries?
19. **Tests:** Are stale responses, timeouts, read-after-write, and rollbacks covered?
20. **UX ownership:** Who decides degraded notices and escalations on freshness SLO breaches?

---

**Principle to remember:** In cross-service queries, **fast reads do not mean fresh data**, and **stale data does not prove the action you just took failed**. Identify owners, model intermediate states, return grounded version/freshness metadata, protect read-your-writes, measure end-to-end lag, and communicate honestly between *processing*, *confirmed but not yet synced*, and *unable to verify*. With that discipline, eventually consistent systems stay trustworthy without trading away business correctness.
