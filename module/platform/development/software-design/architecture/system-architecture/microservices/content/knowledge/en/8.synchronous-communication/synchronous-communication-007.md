# Size Limits, Pagination, and Streaming Data Transfer

## Lesson Objectives

In synchronous communication between Microservices, returning accurate data is only the baseline requirement. An API must also control **network payload size, processing memory, wait times, database resources, and recovery when connections drop**. An endpoint exporting one million rows into a single JSON array may work on a developer laptop, yet trigger out-of-heap errors, gateway timeouts, prolonged connection pool holding, or system-wide slowdowns in production.

Three design tools must be distinguished:

1. **Size limits:** budgets for bytes, record counts, duration, query complexity, connection counts, and per-request quotas.
2. **Pagination:** requesting slices of a result set, typically suited for list UIs, search results, feeds, and checkpointed reads.
3. **Streaming:** sending or receiving data incrementally during processing instead of holding the entire payload in memory before transmission.

These three concepts complement rather than replace one another. A stream still needs byte and duration limits; a paginated endpoint can still stream individual responses; an overly massive export may belong in an asynchronous job rather than holding an HTTP request open.

After this lesson, you will be able to:
- Enforce appropriate limits across clients, API gateways, applications, databases, and storage.
- Distinguish offset, keyset, and cursor pagination; recognize duplicate/missing records when data mutates.
- Choose among NDJSON, SSE, HTTP streaming, gRPC streaming, chunked uploads, and export jobs based on requirements.
- Design backpressure, cancellation, timeouts, retries, and resume mechanisms for dropped links.
- Apply Spring Boot patterns and test performance, completeness, and safety.

## 1. Why Is a Large Response Dangerous?

Suppose a Reporting service fetches an entire month's orders from Ordering:

~~~http
GET /orders?from=2026-10-01&to=2026-10-31
~~~

A naive implementation might:

1. Query one million rows from the database.
2. Build a `List` of one million entities inside the JVM.
3. Map every entity into a DTO.
4. Serialize all DTOs into one giant JSON array.
5. Push the entire response through the gateway to the client.

Costs accumulate across multiple layers:

| Component | Cost |
| --- | --- |
| Database | Scans, sorts, joins, locks/transactions, I/O |
| Application | Heap, CPU, object allocation, GC |
| Serializer | Buffers, CPU, encoding |
| Network | Bandwidth, packets, latency |
| Gateway/proxy | Buffering, timeouts, body limits |
| Client | Memory, parse time, UI freezes |
| Operations | Repeated load on retries, poor concurrency control |

A 100 MB JSON payload can require well over 100 MB of heap because entities, object graphs, strings, and temporary buffers coexist. Exact ratios depend on models, serializers, and pipelines; measure rather than assume.

Common consequences:
- `OutOfMemoryError` or severe GC pauses.
- Spiking p95/p99 latency.
- Connection pools or thread pools pinned for long periods.
- Proxies/gateways closing requests mid-transfer.
- Users wanting only the first 20 results forced to wait for the entire dataset.
- Retries repeatedly re-running the heavy query.

**Good design bounds the resources consumed by any single operation, rather than simply throwing more RAM or longer timeouts at it.**

## 2. Essential Types of Limits

| Limit | Illustrative Example | Purpose |
| --- | --- | --- |
| Request body bytes | Reject payloads above threshold | Prevent oversized uploads/deserialization |
| Response rows/bytes | Cap rows per page or export | Prevent unbounded result sets |
| Page size | Default 25, max 200 | Protect queries and serialization |
| Query complexity | Limit filters, joins, sorts, scan cost | Prevent tiny-byte yet massive-cost queries |
| Database timeout | Statement/query deadline | Avoid holding DB resources indefinitely |
| Connection concurrency | Max concurrent streams/exports | Preserve fairness for other requests |
| Upload/download quota | Total bytes per user/tenant | Prevent excessive resource consumption |
| Buffer capacity | Bounded queues and write buffers | Prevent heap growth on slow clients |
| Total stream duration | Max lifetime of a stream | Prevent hanging connections |
| API rate limit | Requests/s or jobs/hour | Mitigate abuse and retry storms |

Table numbers are illustrative, not universal constants. Choose limits based on record size, workload, latency SLOs, bandwidth, and operational capacity.

### 2.1. Real Limits Span Multiple Layers

~~~text
Client
  ↓
WAF / CDN / Load Balancer
  ↓
API Gateway / Ingress
  ↓
Reverse Proxy
  ↓
Application server
  ↓
Framework / JSON parser
  ↓
Service / Database / Object storage
~~~

If the gateway caps requests at 10 MB while the app configures 50 MB, users still get rejected at the gateway. If the gateway allows 100 MB and the app reads everything into `byte[]`, the app still runs out of heap. Inspect every layer and publish consistent bounds.

### 2.2. Do Not Check Only `Content-Length`

Not every HTTP request includes `Content-Length`; clients can stream request bodies. Systems must bound **actual bytes read**, not merely trust declared headers. For compressed bodies, bound both compressed size and decompressed size to defend against zip bombs.

Even small JSON payloads with extreme nesting depth or hundreds of thousands of elements can overwhelm parsers. Enforce limits on nesting depth, element counts, field lengths, and processing time.

### 2.3. API Contracts Must Publish Limits

An endpoint should declare:
- Default and maximum page size.
- Permitted filter/sort fields.
- Valid cursor conditions and expiration windows.
- Whether responses include `totalCount` or only `hasMore`.
- Semantics when records change during pagination.
- Error codes when limits are exceeded or cursors are invalid.

Useful HTTP status codes:
- `400` when limit/cursor/filter is invalid.
- `413 Content Too Large` when request body exceeds limits.
- `414 URI Too Long` when the URL is too long.
- `429 Too Many Requests` when quotas are exceeded.
- `503` when temporarily unable to serve.
- `206 Partial Content` strictly for HTTP `Range` semantics if supported, never for regular list pages.

## 3. What Is Pagination and When Should It Be Used?

Pagination returns a slice of a result set per request, such as 25 orders per page. Pages are fetched as users navigate pages, scroll, or when batch jobs read incrementally.

**Benefits:**
- Smaller, faster responses.
- Bounds the rows mapped and serialized per request.
- Clients fetch only the data they need.
- Limits the blast radius of heavy queries on services.
- Easy to apply per-page quotas and retries.

**Limitations:** multiple requests do not automatically share one snapshot. If rows are inserted, deleted, or modified between pages, the result set can shift. Document this contract clearly.

The primary strategies are offset/page-number, keyset, and cursor pagination.

## 4. Offset / Page-Number Pagination

Clients may call:

~~~http
GET /orders?page=3&size=20
~~~

Or:

~~~http
GET /orders?offset=60&limit=20
~~~

Illustrative SQL:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

### Advantages

- Intuitive for UIs with page numbers and jump-to-page controls.
- Easy integration with Spring Data `Pageable`.
- Fits small, relatively static datasets.

### Disadvantages

**Deep `OFFSET` can be expensive.** The database may have to scan and discard many rows before returning a distant page, depending on the query plan and indexes. Page 10,000 can be dramatically slower than page 1.

**Duplicates or skipped rows when data mutates:**

~~~text
Page 1, limit=3:        A B C
X inserted before A:    X A B C D E
Page 2, OFFSET 3:       C D E
~~~

`C` appeared on page 1 and repeats on page 2. Deletions, reordering, or sort-key updates can similarly skip records.

### Deterministic `ORDER BY` and Count Queries

Always use a deterministic sort order when business logic needs stable traversal. If multiple records share `created_at`, add `id` as a tie-breaker. This resolves identical timestamps, though **it does not create an immutable snapshot while data keeps changing**.

A `Page` response often executes `COUNT(*)` to return total pages. On large datasets with complex filters, `COUNT` can be costly. When the UI only needs to know whether another page exists, `Slice` or a `limit + 1` query is often better.

## 5. Keyset Pagination

Keyset pagination uses the sort keys of the last returned record to locate the next page instead of skipping large `OFFSET` counts.

Assuming results are sorted by `created_at` descending and `id` descending:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

The first page omits the last-key predicate. Subsequent pages filter relative to the last seen record's keys.

### Advantages

- Typically efficient for deep traversal when properly indexed.
- Well-suited to infinite scroll, feeds, audit logs, and batch processing.
- Less sensitive to new records inserted ahead of the read position.
- Avoids skipping thousands of rows via `OFFSET`.

### Limitations

- Inconvenient for jumping directly to page 100.
- Requires stable, totally ordered sort keys.
- Updating a sort key can move a record across page boundaries, causing duplicates or omissions.
- Requires composite indexes matching filters and `ORDER BY` for good performance.

Illustrative index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

Real indexes must fit actual workloads and query plans; there is no universal formula. Evaluate selectivity, filter predicates, database engine behavior, and update rates.

### Tie-Breakers and Ordering

Sorting solely by timestamp makes ordering non-deterministic when two records share the exact same timestamp. Add an `id` column as a tie-breaker. Note that random UUIDs do not reflect chronological order; they merely break ties deterministically among identical timestamps.

Prefer immutable or rarely updated sort keys when consumers scan large datasets.

## 6. Cursor Pagination

A cursor is an opaque server-issued token allowing clients to continue fetching pages. It commonly encodes a keyset position, plus metadata like version, filter fingerprint, snapshot marker, and expiration.

Example:

~~~http
GET /orders?status=PAID&limit=50
~~~

~~~json
{
  "items": [
    {"id":"ord-101","createdAt":"2026-11-01T08:00:00Z"},
    {"id":"ord-100","createdAt":"2026-11-01T07:58:00Z"}
  ],
  "nextCursor":"opaque-token",
  "hasMore":true
}
~~~

Client sends the token back:

~~~http
GET /orders?cursor=opaque-token&limit=50
~~~

Logically, a cursor might contain:

~~~json
{
  "version":1,
  "lastCreatedAt":"2026-11-01T07:58:00Z",
  "lastId":"ord-100",
  "sort":"createdAt_desc,id_desc",
  "filterFingerprint":"hash-of-filters",
  "expiresAt":"2026-11-01T10:00:00Z"
}
~~~

### Cursor Security and Integrity

- Tokens should be opaque to clients.
- Never place PII or secrets in plain Base64 tokens; Base64 is not encryption.
- Sign tokens with HMAC or store reference tokens server-side to prevent tampering.
- Bind tenant, filters, sort order, version, and expiration window.
- Still enforce authentication/authorization on every cursor request.
- An expired cursor must return a clear error rather than silently reading from the wrong position.

**Cursor and keyset are not identical concepts:** a cursor is an API contract, whereas keyset is a database query technique.

### Avoiding Skipping the Extra Row

To determine `hasMore`, the server can query `size + 1` rows. If more than `size` rows return, return the first `size` rows and build `nextCursor` from **the last returned row**, not the `(size + 1)`-th probe row. Using the probe row as the checkpoint would skip that row on the next page.

## 7. Consistency Across Multiple Pages

An API must state its consistency guarantees clearly:

1. **Live list:** each page reflects data at query time; pages may not share one snapshot.
2. **Stable traversal:** minimizes duplicates/omissions during sequential scans via keyset and stable sort keys.
3. **Exact snapshot:** requires the entire dataset as of a fixed version or point in time.

Keyset alone does not guarantee a point-in-time snapshot if records are updated/deleted or sort keys change. Achieving an exact snapshot may require:
- Appropriately scoped database snapshots/MVCC.
- Persisted version/snapshot IDs.
- High-water marks with explicit immutability assumptions.
- Materializing the export set at a point in time.
- Export jobs producing fixed outputs.

Never hold a database transaction open for tens of minutes just while a client scrolls pages: that bloats MVCC retention, holds locks, and pins connections. For reports requiring strict snapshots, a dedicated export job is usually far better.

## 8. Spring Boot Example: Safe Paginated API

~~~java
@RestController
@RequestMapping("/orders")
public final class OrderQueryController {
    private static final int MAX_SIZE = 200;
    private final OrderQueryUseCase useCase;

    public OrderQueryController(OrderQueryUseCase useCase) {
        this.useCase = useCase;
    }

    @GetMapping
    public OrderListResponse list(
            @RequestParam(defaultValue = "25") int size,
            @RequestParam(required = false) String cursor,
            Authentication authentication) {

        if (size < 1 || size > MAX_SIZE) {
            throw new IllegalArgumentException(
                    "size must be between 1 and " + MAX_SIZE);
        }

        String tenantId = currentTenant(authentication);
        return useCase.list(tenantId, cursor, size);
    }
}
~~~

This is an architectural illustration: `currentTenant`, `useCase`, and DTOs must be implemented, and invalid page sizes should be mapped to `400` via an exception handler rather than `500`.

The use case typically:
1. Verifies tenant, permissions, and filter parameters.
2. Decodes and validates the cursor.
3. Queries up to `size + 1` rows with deterministic ordering.
4. Returns at most `size` rows.
5. Builds `nextCursor` from the last actually returned row if more exist.
6. Returns `hasMore` and contract metadata.

Never let clients pass arbitrary database column names into `Sort`/`Pageable`, as that can trigger expensive unindexed queries or expose internal schema details. Whitelist allowed sort and filter fields.

## 9. What Is Streaming?

Streaming sends or receives data incrementally as it is produced or read, instead of buffering the entire payload in memory.

~~~text
Without streaming:
DB → List(1 million rows) → JSON 200MB → Network → Client

End-to-end streaming:
DB → Batch → Serialize → Write → Client processes
DB → Batch → Serialize → Write → Client processes
...
~~~

**Potential benefits:**
- Improves time-to-first-byte (TTFB).
- Lowers peak memory when both the data source and serializer operate incrementally.
- Clients can start processing before the server finishes.
- Suits exports, update feeds, and large files.

**Costs:**
- Long-lived open connections.
- Must handle slow clients and backpressure.
- Proxies may buffer responses, negating early delivery to clients.
- Once headers are sent, you cannot simply change HTTP `200` to `500` on mid-stream errors.
- Database cursors or transactions risk being held open too long.
- Retries/resumes are harder because the client may have received partial data.

**Streaming does not save RAM if your code already loads the entire dataset into a `List` before streaming.**

## 10. Forms of Streaming

| Form | Direction | Best Fit |
| --- | --- | --- |
| HTTP response streaming | Server → client | CSV or large results |
| NDJSON | Server → client | Sequential line-delimited JSON objects |
| Server-Sent Events (SSE) | Server → client | Job progress, status updates |
| gRPC server streaming | Server → client | Multiple Protobuf messages |
| gRPC client streaming | Client → server | Controlled multi-record ingestion |
| gRPC bidirectional streaming | Bidirectional | Continuous message exchange |
| Multipart/resumable upload | Client → server/storage | Large files uploaded in chunks |
| Object storage download | Storage → client | Large files downloaded directly |
| Asynchronous export job | Worker builds file, client downloads later | Massive, long-running reports |

Do not pick a protocol merely because it supports streaming. Determine whether the data is bounded or continuous, whether clients need immediate incremental processing, whether resume is required, and what deadlines and quotas apply.

## 11. NDJSON: One JSON Object per Line

An NDJSON response:

~~~text
{"orderId":"o1","status":"PAID"}
{"orderId":"o2","status":"PENDING"}
{"orderId":"o3","status":"SHIPPED"}
~~~

The typical `Content-Type` is `application/x-ndjson`. Each line of JSON can be parsed independently without waiting for a closing JSON array bracket.

### Benefits

- Easy record-by-record processing.
- Batches are serialized and flushed progressively.
- Does not require assembling a complete JSON array in memory.
- Fits many ETL and export pipelines.

### Completion Contract

If a stream cuts off after 700 of 1,000 rows, the client must never mistake partial data for complete data. Options include:
- Checkpoints/cursors to resume.
- Export job status `SUCCEEDED` with a checksum.
- Manifest with expected row count when known.
- Agreed end-of-stream marker schema.
- Separate error/outcome reporting mechanism.

An initial HTTP `200` sent with headers does not guarantee the entire body arrived intact. Never emit an arbitrary error JSON object mid-stream expecting every client to distinguish it from data records; define an explicit schema or event envelope.

## 12. Spring MVC `StreamingResponseBody`

An example using a batch reader to avoid loading the entire dataset:

~~~java
@RestController
@RequestMapping("/orders")
public final class OrderExportController {
    private final ObjectMapper mapper;
    private final OrderExportReader reader;

    public OrderExportController(
            ObjectMapper mapper,
            OrderExportReader reader) {
        this.mapper = mapper;
        this.reader = reader;
    }

    @GetMapping(value = "/export",
                produces = "application/x-ndjson")
    public ResponseEntity<StreamingResponseBody> export(
            Authentication authentication) {

        String tenantId = currentTenant(authentication);

        StreamingResponseBody body = output -> {
            String cursor = null;
            do {
                ExportBatch batch =
                        reader.nextBatch(tenantId, cursor, 200);

                for (OrderExportRow row : batch.rows()) {
                    byte[] json = mapper.writeValueAsBytes(row);
                    output.write(json);
                    output.write('\n');
                }

                output.flush();
                cursor = batch.nextCursor();
            } while (cursor != null);
        };

        return ResponseEntity.ok()
                .header("Cache-Control", "no-store")
                .body(body);
    }
}
~~~

`ExportBatch`, `OrderExportRow`, and `OrderExportReader` are abstractions to implement. This snippet illustrates structure; production code requires authentication, timeouts, quotas, `IOException` handling, cancellation, and completion signaling.

Notes:
- `nextBatch` must execute truly bounded queries, never `findAll()` sliced in memory.
- Tune batch row count to balance DB round trips and serialization overhead.
- Avoid flushing every single byte if it causes excessive syscall overhead.
- Cap concurrent streams and configure the Spring MVC async executor.
- Stop reading and release resources immediately when the client disconnects.
- Verify memory stays constant regardless of total row count.

### JPA `Stream<T>` and Transaction Pitfalls

If a repository returns a `Stream<T>` tied to a JPA session, the session/transaction may close before the streaming callback executes. Conversely, holding a transaction open for 10 minutes while a slow client downloads can exhaust DB connections.

A pragmatic approach reads each batch in a short transaction, releases the connection, and streams the batch. However, that alone does not preserve a global snapshot. When strict snapshot consistency is required, build a snapshot/export job rather than chaining live batch queries.

## 13. Server-Sent Events (SSE)

SSE pushes unidirectional events from server to client over HTTP:

~~~http
GET /exports/export-471/events
Accept: text/event-stream
~~~

~~~text
id: 101
event: progress
data: {"percent":30}

id: 102
event: progress
data: {"percent":70}

id: 103
event: completed
data: {"downloadUrl":"/exports/export-471/download"}
~~~

Well suited for progress updates, job statuses, and certain event feeds. SSE is not the right default for multi-GB binary file transfers.

Upon reconnecting, a client can send `Last-Event-ID`. To replay missed events, the server must store event history/checkpoints accordingly. Having event IDs does not automatically guarantee exactly-once delivery.

Include heartbeats, connection caps, authentication, timeouts, cleanup, and proxy buffering checks.

## 14. gRPC Streaming

gRPC supports four RPC shapes:

~~~proto
service OrderExport {
  rpc GetOrder(GetOrderRequest) returns (OrderReply);
  rpc StreamOrders(StreamRequest) returns (stream OrderReply);
  rpc UploadOrders(stream UploadItem) returns (UploadSummary);
  rpc Synchronize(stream SyncRequest) returns (stream SyncReply);
}
~~~

- Unary: one request, one response.
- Server streaming: one request, multiple response messages.
- Client streaming: multiple request messages, one final response.
- Bidirectional: both sides send messages.

gRPC normally leverages HTTP/2 flow control, yet applications must still:
- Limit message size, total bytes, and concurrency.
- Avoid unbounded in-memory buffering in consumers.
- Propagate deadlines and handle cancellation.
- Manage partial-stream states and retries.
- Protect idempotency when streams carry side-effecting commands.

Transport flow control does not guarantee an underlying database query stops immediately when a client slows down. Likewise, splitting a file into multiple messages does not automatically make the upload an atomic transaction.

## 15. Backpressure and Slow Consumers

If a server produces 40,000 rows/second while a client reads only 500 rows/second, buffers will grow unless the producer is throttled:

~~~text
Producer DB → Buffer → Network → Slow client
  40k rows/s                  500 rows/s
                ↑
      Must bound or throttle producer
~~~

**Backpressure** regulates production speed to match downstream consumption capacity.

Principles:
- Fetch the next batch only after the previous batch is written or buffer space permits.
- Enforce explicit queue capacities/buffer bounds.
- In reactive pipelines, ensure the data source genuinely honors downstream demand.
- When slow consumers exceed deadlines, abort the stream and release resources.
- Apply rate limits and concurrency caps on exports.
- Propagate cancellation to halt upstream queries/producers when possible.

The following example **does not provide end-to-end streaming**:

~~~java
Flux<OrderDto> rows =
        Flux.fromIterable(repository.findAll());
~~~

If `findAll()` already loaded every record into RAM, `Flux` merely emits an existing in-memory list. Similarly, an unbounded `collectList()` operator can accumulate the entire dataset in memory.

## 16. Proxy Buffering, Compression, and Timeouts

A service may flush every batch while the browser sees nothing until the response ends. Causes include:
- A proxy/gateway buffering the response.
- Compression holding data until compression blocks fill.
- A client library buffering the entire body before returning.
- Content negotiation or middleware converting streams into buffered payloads.
- Idle timeouts cutting off long connections.
- Logging/observability agents buffering full response bodies.

Test **the actual production path through gateways, ingress, and CDNs**, not just localhost. Verify proxy-specific headers empirically instead of assuming they take effect.

With gzip/Brotli compression, bandwidth savings trade off against CPU usage and chunk flush delay. Measure Time-To-First-Byte (TTFB), total duration, bytes/s, and CPU.

## 17. Large Data Uploads

Streaming also applies in the client → server direction. For large files:
- Never load the whole file into `byte[]`.
- Read/write in bounded chunks.
- Limit actual bytes read, multipart part count, part size, and total upload time.
- Validate actual content type, checksum, and file metadata.
- Use temporary staging and clean up aborted uploads.
- Publish the object only after finalization and validation succeed.
- Enforce per-user/tenant quotas and concurrent upload limits.

Example Spring Boot multipart config for one environment:

~~~yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 25MB
~~~

These are illustrative values that must align with gateway, ingress, and infrastructure settings. If an endpoint accepts a raw streaming body instead of multipart, multipart settings do not enforce total byte limits.

For very large files, consider direct uploads to object storage via time-limited signed URLs, resumable uploads, or multipart uploads. The business service issues an upload intent, enforces permissions/quotas, verifies checksums, and marks `COMPLETE` only once finalized.

## 18. Large File Downloads and HTTP `Range`

Large export files often belong in object storage rather than streaming continuously through a backend service:

~~~text
Client ── POST /exports ──> Export service
                                |
                           enqueue job
                                |
                                v
                      Worker generates CSV/Parquet
                                |
                                v
                         Object storage
                                |
Client <── status + download link ── Export service
                                |
Client ───────── file download ─────> Storage
~~~

When storage and clients support it, HTTP byte `Range` allows resuming partial file downloads using `206 Partial Content` and `Content-Range`. A `Range` request differs from list pagination: `Range` slices bytes of one representation, whereas pagination slices records in business order.

Signed URLs require short lifetimes, access checks, and protection against leaks. Store checksums, byte sizes, and metadata so clients can verify file integrity.

## 19. When Should You Use Asynchronous Export Jobs?

When queries take minutes or export millions of rows, keeping an HTTP request open creates friction with timeouts, restarts, and resource consumption.

The API can work as follows:

~~~http
POST /exports
Content-Type: application/json

{"type":"orders","from":"2026-10-01","to":"2026-10-31"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /exports/export-471
Content-Type: application/json

{"exportId":"export-471","status":"PENDING"}
~~~

Client polls:

~~~http
GET /exports/export-471
~~~

Upon `SUCCEEDED`, the server returns metadata and a time-limited download URL.

Advantages:
- Avoids holding open HTTP requests waiting for reports.
- Allows concurrency quotas and job prioritization.
- Supports progress tracking, checkpointed retries, and crash recovery.
- Produces verified files with checksums before publishing.
- Isolates reporting/snapshot load from transactional databases.

`POST` creating an export also has side effects. If job creation times out, use an idempotency key or stable export request ID to avoid creating duplicate jobs.

## 20. Choosing an Approach by Requirement

| Need | Typically Suitable Option |
| --- | --- |
| Admin UI showing 25 rows | Bounded offset or cursor pagination |
| Very long infinite scroll | Keyset/cursor |
| Jumping directly to page numbers | Offset/page-number with size caps |
| Batch job scanning all data | Keyset with checkpoints |
| Exporting a few thousand rows incrementally | NDJSON/CSV streaming |
| Multi-million-row or long-running reports | Async export job + object storage |
| Continuous job progress updates | SSE |
| Multiple Protobuf messages | gRPC streaming |
| Multi-GB uploads | Resumable / direct object storage upload |
| Financial reports needing exact snapshots | Versioned snapshot / export job |

Some products combine techniques: paginated lists use cursors, progress updates use SSE, and final downloads follow an async export job. There is no requirement to force a single technique across every endpoint.

## 21. Timeouts, Retries, and Resumes

### Pagination

Each page is an independent request. On timeout, clients can retry with the same cursor if permitted by the contract. Since live data may mutate, replayed pages are not always byte-identical. For critical batch processing, persist a checkpoint at the last successfully processed item; consumers must be idempotent if a page is reprocessed.

### Streaming

When the network drops after 700 of 1,000 rows, an initial HTTP `200` does not prove complete delivery. Clients must be able to:
- Verify completeness via manifest, checksum, or expected row count.
- Resume from a checkpoint/cursor if supported.
- Or restart from the beginning with proper duplicate handling.
- For file exports, expose download links only once the job has succeeded.

### Deadlines and Cancellation

Distinguish connect timeouts, idle timeouts, write timeouts, total duration, and business deadlines. Client disconnects should trigger cleanup and abort database reads where possible. If an export runs as an independent job, a client disconnecting from the SSE status feed should not necessarily cancel the job.

### Retry Amplification

Gateway, services, and clients all retrying can multiply load exponentially. Designate one clear retry owner, cap attempts, use backoff/jitter, apply circuit breakers, and measure request amplification.

## 22. Security and Multi-Tenancy

- Derive `tenantId`/owner filters from authenticated identity, never from client-editable cursors.
- Enforce authorization on every page, stream, and export.
- Whitelist sort and filter fields to prevent SQL injection or query-cost abuse.
- Never expose raw domain entities or sensitive fields merely because an endpoint is an export.
- Signed URLs must scope permissions, paths, and TTLs, and be protected from leakage.
- Enforce per-user/tenant quotas on streams, rows, bytes, and export jobs.
- Audit exports of personal or financial data.
- Base64-encoded cursors provide zero security; signed tokens still do not replace authorization.

An unbounded paginated endpoint can become a bulk data-scraping vector, so enforce overall quotas beyond individual page sizes.

## 23. Observability and Measurement

| Metric | Question Answered |
| --- | --- |
| Request/response bytes | How large are actual payloads? |
| Page size, rows scanned | How much DB work does one page cost? |
| Deep offset latency | Do later pages degrade significantly? |
| p50/p95/p99 latency | Are tail latencies spiking? |
| Time-to-first-byte (TTFB) | Is streaming actually delivering early bytes? |
| Stream duration | How long are connections held? |
| Active stream count | Are too many streams running concurrently? |
| Heap and buffer usage | Is data buffering up for slow clients? |
| DB connection hold time | Are streams pinning DB connections too long? |
| Bytes/s and records/s | What are transfer and serialization rates? |
| Client cancellations / partial responses | How many streams terminate prematurely? |
| HTTP 413/429/5xx/timeouts | How effectively are limits protecting the system? |
| Export backlog / job age | Are reports waiting too long in queues? |

Separate dashboards for normal paginated endpoints from large export endpoints. Mixing 25-row GETs with 100 MB exports produces misleading p95 charts.

## 24. Deliberate Testing

**Limits:**
1. Payloads at threshold succeed; payloads over threshold are rejected.
2. Requests without `Content-Length` are still bounded by actual bytes read.
3. Small gzipped payloads that decompress hugely do not exhaust RAM.
4. Deeply nested JSON, excessive arrays, or overly complex queries fail safely.
5. Gateway and application reject consistently without either crashing first.

**Pagination:**
1. Max page size is enforced.
2. `ORDER BY` includes tie-breakers for identical timestamps.
3. Cursors encode the last returned row rather than skipping the `(size + 1)`-th row.
4. Invalid-version, expired, or cross-tenant cursors are rejected.
5. Changed filters/sorts cannot silently reuse incompatible cursors.
6. Concurrent inserts/deletes/updates between pages behave per contract.
7. Deep pages and count queries are verified with real query plans and latency tests.

**Streaming:**
1. Data is never loaded whole into memory before streaming begins.
2. TTFB genuinely improves through proxies and gateways.
3. Slow clients do not cause unbounded buffer growth.
4. Client disconnects halt queries/producers and free resources.
5. Mid-stream failures are never mistaken for complete success.
6. SSE/gRPC reconnection or resume obeys the contract.
7. Concurrency caps protect thread pools and DB connections.
8. Completed exports include clear metadata, checksums, or job statuses.

Test with representative data volumes, network throttling, slow clients, and fault injection; unit tests serializing small arrays cannot validate production resource behavior.

## 25. Common Misconceptions

**"Streaming always reduces total duration."** Not necessarily. Streaming can improve TTFB and peak memory, while total duration still depends on queries, serialization, network, and consumer speed.

**"Using `Flux` guarantees we can never run out of RAM."** False if `repository.findAll()` materializes everything upfront or unbounded buffering occurs.

**"Keyset guarantees zero duplicates or omissions."** False if sort keys mutate or an exact snapshot is needed.

**"A cursor is just a Base64-encoded offset."** Some APIs do that, missing keyset efficiency and clear contract semantics.

**"Increasing timeouts solves large exports."** It holds connections and DB resources longer; async export jobs are often cleaner.

**"`Content-Length` stops oversized uploads."** Insufficient, because streaming requests may omit it and compression can expand payloads.

**"HTTP `200` proves the entire stream arrived."** If the stream cuts off mid-way, the client holds only a partial body.

**"SSE automatically guarantees zero lost events on reconnect."** Only when the server stores and replays events with proven semantics.

**"`Range` is pagination."** `Range` selects byte offsets within a single representation; pagination selects records in a dataset.

## 26. Case Exercises

**Exercise 1.** `GET /orders` currently returns one million records while users only view 50 rows. How should it be redesigned? Hint: cap page size, paginate, query only needed fields, and add indexes.

**Exercise 2.** Page 1 returns `A, B, C`; `X` is inserted before `A`; Page 2 with `OFFSET 3` returns `C, D, E`. Why did `C` repeat and what fixes it? Hint: keyset/cursor with stable sort keys, or snapshots when strict consistency is required.

**Exercise 3.** A cursor is Base64-encoded and a client alters `tenantId` inside the token. What protections are missing? Hint: integrity signing, expiration, filter binding, and per-page authorization.

**Exercise 4.** A controller returns `StreamingResponseBody` yet calls `repository.findAll()` before writing. Why does it still OOM? Hint: the source materialized everything upfront; use batch reading or true database cursors.

**Exercise 5.** A client receives 700 of 1,000 NDJSON lines before losing connectivity. Can this be treated as success? Hint: no; enforce completeness contracts or checkpoints/resume.

**Exercise 6.** The server flushes every batch, yet the browser sees data only at the very end. What should you inspect? Hint: proxy buffering, compression, client libraries, timeouts, and gateways.

**Exercise 7.** Multi-GB file uploads hit a 20 MB gateway limit while the service buffers uploads into `byte[]`. Should you just increase heap? Hint: resumable/direct object storage uploads, bounded chunk sizes, quotas, checksums, and finalization.

**Exercise 8.** Financial reporting requires an exact 08:00 snapshot while data continues mutating. Is keyset sufficient? Hint: requires snapshots/versioning or fixed-output export jobs.

## 27. Design Checklist

- [ ] Are max request bytes, response bytes, and max page size explicitly defined?
- [ ] Are actual bytes read and decompressed bytes bounded?
- [ ] Are filter/sort fields whitelisted and query complexity capped?
- [ ] Is `ORDER BY` deterministic with a tie-breaker?
- [ ] Has offset, keyset, or cursor pagination been chosen to match UX?
- [ ] Do cursors enforce versioning, filters, tenant binding, expiration, and integrity?
- [ ] Is consistency behavior documented when data mutates between pages?
- [ ] Have `COUNT` and deep-offset query costs been measured?
- [ ] Is streaming genuinely incremental from data source to network?
- [ ] Are bounded buffers, backpressure, and slow-consumer policies enforced?
- [ ] Are deadlines, timeouts, cancellation, and cleanup handled?
- [ ] Have proxy buffering and compression been tested along the real network path?
- [ ] Can clients detect whether a stream finished completely or truncated?
- [ ] Are resume/checkpoints or async export jobs provided where needed?
- [ ] Do uploads/downloads enforce quotas, authorization, and checksums?
- [ ] Have TTFB, p95/p99, stream duration, memory, and DB connection hold times been measured?
- [ ] Have slow clients, network resets, multi-tenancy, and overload been tested?

## 28. Conclusion

**Size limits** protect every layer and resource type. **Pagination** breaks result sets into manageable requests—using offsets for numbered pages, keyset/cursors for deep traversal, and explicit contracts for ordering and consistency. **Streaming** transmits data incrementally, avoiding full-payload memory buffering and enabling faster first bytes, while demanding backpressure, cancellation, completeness checks, and network recovery.

UI lists typically fit pagination; long feeds fit keyset/cursor; progress updates fit SSE; sequential message exchanges fit gRPC streaming; massive exports or strict snapshots typically fit async jobs + object storage. Choose based on **data semantics, resource budgets, reliability, and empirical measurements**, not merely the size of one response.
