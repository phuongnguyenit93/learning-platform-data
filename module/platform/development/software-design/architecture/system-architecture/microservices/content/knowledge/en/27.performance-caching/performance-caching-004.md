# Compression, Serialization, and Message Size Choices in Microservices

A microservices system communicates continuously over HTTP, gRPC, message brokers, and other data-exchange mechanisms. Even when business code runs fast, transferring and processing payloads can still drive up latency, CPU, memory, network costs, and queue load. Conversely, compressing every payload at maximum strength does not automatically make a system faster: compression burns CPU, decompression allocates memory, and tiny messages can actually grow larger after compression.

This article explains three related yet distinct decisions:

1. **Serialization:** converting an in-memory data model into a transmittable/storable interchange format such as JSON, Protocol Buffers, or Avro.
2. **Compression:** shrinking the serialized representation using an algorithm such as gzip, Zstandard, Snappy, or LZ4.
3. **Message size design:** choosing a reasonable data volume per request, response, event, or batch; avoiding excess fields and avoiding stuffing an entire workflow into one giant message.

In microservices, evaluate **encode/decode cost, bandwidth, latency, heap impact, schema compatibility, protocol limits, and failure behavior** together. This belongs to the *Performance and Caching* topic in microservices architecture.

## 1. Learning objectives

After this article, you will be able to:

- Distinguish payload bytes before compression, after compression, and actual bytes sent over the wire.
- Compare JSON, Protocol Buffers, Avro, and other binary formats across API and event contexts.
- Understand compression ratios and CPU–latency–bandwidth trade-offs of gzip, Brotli, Zstandard, Snappy, and LZ4.
- Choose compression policies based on message size, content type, and network conditions.
- Design requests, responses, and events without redundant data and with clean schema evolution.
- Handle large payloads via pagination, streaming, batching, or object storage references when appropriate.
- Mitigate decompression bombs, unbounded allocations, timeouts, and logging of sensitive payloads.
- Measure using p50/p95/p99, throughput, CPU, heap, network, broker lag, and real errors.
- Apply Java/Spring Boot examples and messaging configurations within appropriate bounds.

## 2. Lifecycle of a message

A typical request can be viewed as:

~~~text
Domain object
    |
    | Serialize
    v
JSON / Protobuf / Avro bytes
    |
    | Compress (if enabled)
    v
Compressed payload bytes
    |
    | HTTP/gRPC/message broker + TLS + framing
    v
Bytes over the wire
    |
    | Decompress (if applicable)
    v
Serialized bytes
    |
    | Deserialize + validate
    v
Domain input / business command
~~~

On the return path, the process runs in reverse. Each step has its own latency, temporary memory, failure modes, and limits. Payload compression **does not replace** serialization; a compression algorithm has no concept of an Order or a Payment. Conversely, choosing a more compact binary format can cut wire bytes even with compression turned off.

In asynchronous systems, producers typically serialize and may compress a batch of records; brokers store and forward them; consumers decompress and deserialize. Depending on the technology, compression may occur at record, batch, frame, or transport level. Know the exact compression layer to avoid misinterpreting measurements.

## 3. Measure size in bytes, not just character count

When designing APIs, many teams check "the body has 10,000 characters" and assume it equals 10 KB. That is inaccurate in UTF-8: an ASCII character takes 1 byte, accented Vietnamese characters commonly take multiple bytes, and emojis can take 4 bytes. Encoding, JSON escaping, and metadata all affect size.

Distinguish:

| Measure | Description | When to use |
|---|---|---|
| Character count | Text length per chosen counting unit | UI or content limits |
| Serialized size | Bytes after JSON/Proto/Avro encoding | Estimating memory and raw payload |
| Compressed size | Bytes after compression | Selecting codecs and size thresholds |
| Wire size | Transmitted bytes including protocol/frame/headers and framing overhead | Tracking real network bandwidth |
| Decoded object footprint | Memory of objects/arrays/strings allocated after deserialization | Analyzing GC and heap pressure |
| Batch size | Total bytes and record count in one batch | Tuning throughput and queue latency |

Example:

~~~java
String text = "Thông điệp tiếng Việt có dấu";
int javaChars = text.length();
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length;
System.out.println("UTF-16 code units: " + javaChars);
System.out.println("UTF-8 bytes: " + utf8Bytes);
~~~

In Java, `String.length()` counts UTF-16 code units, not UTF-8 bytes sent over the wire. For JSON, measure the **bytes of the serialized body**, because field names, braces, escaping, and numeric formatting all alter payload size.

### 3.1. Illustrative size example

Suppose an `OrderCreated` event has this structure:

~~~json
{
  "eventId": "evt-001",
  "orderId": "order-101",
  "customerId": "customer-202",
  "occurredAt": "2026-11-12T02:00:00Z",
  "items": [
    {"sku": "A-01", "quantity": 2, "unitPriceMinor": 19900},
    {"sku": "B-03", "quantity": 1, "unitPriceMinor": 5000}
  ],
  "totalMinor": 44800,
  "currency": "VND"
}
~~~

This event gives a consumer enough context to track the order without embedding full customer profiles, hundreds of images, HTML receipts, or audit histories if the consumer does not need them. A 2 MB image base64-encoded inside JSON becomes even larger than the original image due to base64 expansion before even counting JSON framing.

**Rule:** select fields from business needs and contracts first, then optimize format and compression.

## 4. Serialization: choosing a format

**Serialization** maps objects into a binary or textual representation readable by other processes. Serializer choice affects size, speed, language support, observability, schema evolution, and maintenance cost.

| Format | Characteristics | Good fit | Trade-offs |
|---|---|---|---|
| JSON | Ubiquitous UTF-8 text, easy to read/debug | Public REST APIs, heterogeneous clients | Repeated field names, larger parsing and payload size |
| Protocol Buffers | Binary with `.proto` schema and field numbers | gRPC, internal communication needing strict schemas | Requires schema/code generation management, not human-readable directly |
| Avro | Binary bound to writer/reader schemas, well integrated in data ecosystems | Kafka/event streaming, data pipelines | Needs schema storage/lookup strategy and versioning |
| MessagePack / CBOR | Compact binary encoding for object-like structures | Systems wanting binary without `.proto` schemas | Interoperability and schema conventions must be managed manually |
| XML | Structured text with namespaces/schemas | Legacy systems or existing contracts | Verbose syntax overhead, parsers require secure configuration |
| Java native serialization | Format tightly bound to Java classes | Unsuitable as a public wire contract | Class/version coupling, severe security risks on untrusted deserialization |

No single format is fastest in every scenario. Payload shape, library, configuration, JIT behavior, memory, and workload decide the winner. For public APIs, JSON wins on client ubiquity; between two internally controlled services, Protobuf fits well if schema and operational overhead are acceptable.

### 4.1. Where JSON shines

JSON is ubiquitous, readable in logs, and backed by rich tooling. Adding an optional field can remain compatible for consumers that ignore unknown properties. However, consumers using strict parsers, exhaustive enums, or rigid validation can still break on seemingly additive changes.

Watch out for:

- Never convert currency silently to imprecise floating-point types when exact precision is required.
- Specify timezone/timestamp formats clearly; prefer ISO-8601 with offset or UTC per contract.
- Distinguish **absent field**, **null value**, and default value.
- Standardize field naming, casing, enums, and handling of unknown fields.
- Avoid deeply nested object graphs that bloat memory and can fail parsers.
- Never serialize persistence entities directly onto APIs if that pulls in relations, sensitive fields, or unintended lazy-loading.

### 4.2. Protocol Buffers

Example gRPC message:

~~~proto
syntax = "proto3";

package orders.v1;

message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  int64 total_minor = 3;
  string currency = 4;
  repeated LineItem items = 5;
}

message LineItem {
  string sku = 1;
  int32 quantity = 2;
  int64 unit_price_minor = 3;
}
~~~

Protobuf uses field numbers and wire types to encode data. Never reuse old field numbers after deletion; mark removed fields with `reserved` per schema hygiene. New fields must account for legacy consumer behavior and default/presence rules. Protobuf eliminates repeated field names in every message, yet you still must test with real data; very long strings or large image byte fields still consume substantial space.

### 4.3. Avro and schema registries

For Kafka event streaming, Avro commonly pairs with a schema registry or schema management mechanism. Producers write records using a writer schema; consumers decode using compatible reader schemas. Schema registries enforce structural compatibility rules, yet cannot automatically guarantee semantic changes—such as changing currency units or enum interpretations—are safe.

General principles:

1. Bind schema versions/revisions explicitly to topics/events.
2. Verify old consumers can read new events if they may receive them.
3. Verify new consumers can read historical events if replays occur.
4. Add defaults/nullability deliberately without changing field semantics.
5. For genuine breaking changes, use versioned events/adapters or an explicit migration plan.

## 5. When do binary formats truly pay off?

Suppose there are 100,000 events/second, each a JSON payload repeating many key names. A schema-based binary encoding can cut bandwidth and parsing cost, though actual savings must be measured.

When choosing a format, ask:

- Do all clients support the format, or will proxies need to translate it?
- If a service uses the wrong schema version, will errors be diagnosable?
- How critical is schema evolution?
- Do engineers need to inspect payloads directly during incident debugging?
- Are payloads polymorphic, optional-heavy, or rapidly shifting in shape?
- Are reliable libraries, code generators, and compatibility tests available?

Switching from JSON to Protobuf just to save a few hundred bytes on a 1 request/second endpoint can add more maintenance cost than value. Conversely, on high-volume streaming, saving dozens of bytes per message adds up rapidly.

## 6. Compression: trading CPU and memory for fewer bytes

Compression generally has two sides: a compressor turns serialized bytes into compressed bytes, and a decompressor restores serialized bytes at the receiver. Measure efficiency in two ways:

~~~text
Compression ratio = Original_bytes / Compressed_bytes

Savings (%) = (Original_bytes - Compressed_bytes)
              / Original_bytes × 100
~~~

Example reducing 100 KB to 25 KB:

~~~text
Compression ratio = 100 / 25 = 4:1
Savings = (100 - 25) / 100 × 100 = 75%
~~~

This is just arithmetic illustration. Real ratios depend on the data. Repetitive JSON text compresses well; already-compressed data like JPEG, PNG, ZIP, or ciphertext rarely shrinks meaningfully and can even expand due to codec headers.

### 6.1. Comparing common codecs

| Codec | Typical characteristics | Common use cases |
|---|---|---|
| gzip / DEFLATE | Ubiquitous, wide HTTP support, tunable compression levels | JSON/HTML/text over HTTP |
| Brotli | Strong ratios on web content, especially static assets | Delivering web assets when clients/proxies support it |
| Zstandard (zstd) | Balances speed and compression ratio across many levels | Streaming, file/data pipelines, supported brokers |
| Snappy | Prioritizes fast encode/decode over maximum ratio | High-throughput events, logs, batches |
| LZ4 | Very high speed, suited to fast decompression | Streaming, caches, storage where supported |
| Uncompressed | Zero codec cost, larger payloads | Tiny messages, pre-compressed data, CPU-bound paths |

This table reflects general tendencies, not an absolute ranking. Always benchmark each codec on representative datasets, identical levels, identical hardware, and realistic size mixes.

### 6.2. Compression levels

Many codecs expose compression strength levels. Higher levels use more CPU and can delay flushing bytes onto the wire, with diminishing size returns.

For latency-sensitive requests, moderate compression levels often outperform maximum strength. For one-time large snapshots sent over slow links, stronger compression can pay off. Evaluate both **compression time** and **decompression time**, especially when fan-out produces many consumers.

## 7. Total latency: does compression make things faster?

Break down total time roughly as:

~~~text
End-to-end time
≈ serialize
 + compress
 + network transport
 + decompress
 + deserialize
 + queueing
 + application processing
~~~

Not every step is strictly sequential: streams can overlap transfer and decompression and transports can pipeline, yet this model helps locate costs.

Illustrative comparison:

| Component | Uncompressed | Compressed |
|---|---:|---:|
| Serialize | 1 ms | 1 ms |
| Compress | 0 ms | 4 ms |
| Network | 14 ms | 3 ms |
| Decompress | 0 ms | 2 ms |
| Deserialize | 2 ms | 2 ms |
| Sum of listed steps | 17 ms | 12 ms |

On this link, compression wins. On a very fast internal network, uncompressed transfer might take only 2 ms, making compressed total latency worse. These numbers are **illustrative assumptions**, not benchmarks.

Watch p95/p99 latency too: a large payload or CPU spike can degrade tail latency even when average throughput improves.

### 7.1. Compressing very small payloads

A 60-byte JSON payload can grow to 80 bytes once wrapped in codec headers and metadata. Codec initialization cost is also significant compared to sending 60 bytes. Hence many stacks enforce a **minimum response size** or compress only above a threshold.

Set thresholds from real size distributions. Start by bucketing payloads: under 1 KiB, 1–8 KiB, 8–64 KiB, 64 KiB–1 MiB, and over 1 MiB. Then measure CPU, ratio, and latency per bucket.

## 8. HTTP compression: `Content-Encoding` and `Accept-Encoding`

In HTTP, two headers govern compression:

- **`Accept-Encoding`:** the receiver advertises content codings it accepts for responses, such as `gzip`.
- **`Content-Encoding`:** the sender declares which codec encoded the body.

Example:

~~~http
GET /api/catalog HTTP/1.1
Host: catalog.internal
Accept-Encoding: gzip, br
~~~

The server may reply:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[binary gzip body]
~~~

The actual body consists of compressed bytes, represented symbolically here. The client must decompress before parsing JSON.

### 8.1. Implementation rules

1. The server must only pick encodings supported by the client and transport path.
2. When compression is inappropriate, return uncompressed responses if contracts and negotiation allow.
3. Configure proxies/CDNs/gateways consistently; avoid double-compressing the same payload unnecessarily.
4. For cached responses varying by encoding, configure cache keys and the `Vary` header accurately.
5. Never blindly gzip images, videos, or pre-compressed files.
6. When accepting compressed requests, explicitly support `Content-Encoding` and enforce size limits **after decompression**.
7. Verify `Content-Length` and request size limits at every proxy, because wire size and decoded size differ.
8. For streaming responses, check whether the codec buffers excessively and delays time-to-first-byte.

**Note:** enabling server response compression does not mean the server automatically accepts compressed request bodies. Those are separate capabilities; verify the exact framework, filters, and gateway behavior.

### 8.2. Spring Boot configuration example

A configuration enabling server response compression in Spring Boot:

~~~yaml
server:
  compression:
    enabled: true
    min-response-size: 2KB
    mime-types:
      - application/json
      - application/xml
      - text/plain
      - text/html
~~~

The 2 KB threshold is illustrative only. Actual behavior depends on the web stack, servlet/server version, client negotiation, and upstream proxies. Verify actual response headers and wire bytes after configuring—never enable compression and assume speed improved.

### 8.3. Compress at the gateway or at the service?

Compressing at the gateway saves public Internet bandwidth and keeps services simple; compressing at services cuts internal network traffic if the internal network is constrained. Conversely, if a proxy decompresses only for a downstream service to re-compress, total CPU climbs without saving end-to-end bandwidth.

Topology to inspect:

~~~text
Client <--(compressed?)--> Gateway <--(compressed?)--> Service
                                 |
                                 +--> downstream service
~~~

Measure **each hop**. Compressing well on the client–gateway hop does not automatically reduce bandwidth between gateway and backends.

## 9. Compression in gRPC

gRPC typically uses Protocol Buffers for payloads, yet serialization and compression remain distinct steps. Small protobuf messages rarely benefit from compression; large ones can be compressed if sender and receiver negotiate a shared codec.

Check:

- Compression methods supported by peers/servers and proper negotiation.
- Compression/decompression cost per unary or streaming message.
- Message size limits on both sender and receiver.
- Stream deadlines, flow control, and backpressure.
- Differences between raw protobuf size, compressed size, and HTTP/2 frames.

**Do not confuse** the ability to send large gRPC messages with permission to allocate unbounded memory; many implementations enforce default message size caps for protection. For multi-hundred-MB blobs, prefer streaming protocols or dedicated object storage.

## 10. Compression in Kafka and message brokers

Kafka supports batch-level record compression at the producer, with codec support depending on client and broker versions. Compressing repetitive records together in a batch is usually much more effective than compressing tiny individual records separately.

Illustrative producer configuration:

~~~properties
# Illustrative; codec must be supported by running Kafka clients/brokers
compression.type=zstd

# Target batch size in bytes accumulated per partition
batch.size=65536

# Maximum wait time to accumulate more records, in milliseconds
linger.ms=5
~~~

These values are examples, not universal optimal settings. Kafka enforces limits across producers, brokers, topics, replica fetches, and consumer fetches. If a single record is huge, bumping one parameter is rarely enough; inspect the entire read/write path and effects on memory, disk, replication, and rebalances.

### 10.1. Batching and compression

Batching groups multiple records to improve transport and compression efficiency. However, increasing `linger.ms` or `batch.size` can add batching delay during low traffic. Under heavy load, batches fill before the linger timer expires.

Trade-offs:

| Increasing parameter | Potential benefit | Risk |
|---|---|---|
| `batch.size` | Better compression, fewer requests | Higher producer memory; batches may still flush partial |
| `linger.ms` | Accumulates more records for higher throughput | Higher latency during low traffic |
| Stronger compression | Fewer bytes across network/broker | Higher CPU, worse tail latency |
| Partition count | Higher parallelism for suitable workloads | Higher broker/consumer overhead and ordering complexity |
| Larger messages | Fewer messages when bundled | Heavier retries, memory, replication, and error handling |

### 10.2. Differences across records, batches, and consumers

Kafka's record/batch size limits do not equal the length of a single Java object. Record framing, headers, keys, serialized values, and compression add overhead. Consumers must also have enough memory and capacity to fetch, decompress, and deserialize large batches.

If an event payload is tens of megabytes, stuffing it into Kafka simply by raising size limits is poor practice. Large messages slow down replication, raise memory pressure, and delay smaller events sharing the same pipeline.

### 10.3. RabbitMQ and other brokers

Message brokers differ in limits, framing, acknowledgements, TTLs, and payload handling. Never copy Kafka settings verbatim to RabbitMQ or cloud queues. On any broker, inspect:

- Message size limits and rejection behavior when exceeded.
- Retry policies, DLQs, and delivery guarantees.
- Whether transport/broker compression exists or payloads must compress themselves.
- Decompression cost across fan-out consumers.
- Backlog tracking by both **message count** and **total bytes**.
- Whether chunking/reassembly preserves idempotency, ordering, and timeouts.

## 11. Choosing message size

"Smaller messages are always better" is an incomplete rule. Overly tiny messages incur excessive headers, round-trips, per-message overhead, and acknowledgements. Overly huge messages cause memory spikes, processing lag, painful retries, and limit breaches.

Pick **granularity** aligned with the business unit of work:

- **A business event:** describes an occurrence with the fields consumers need.
- **A command:** requests an identifiable action with verifiable outcomes.
- **A batch:** groups items for efficiency when partial failures or safe retries are well-defined.
- **A stream:** transfers large datasets incrementally with flow control.
- **A reference:** a compact message carrying an ID/URI pointing to a blob stored elsewhere.

### 11.1. Maintain a size budget

No single byte limit fits every microservice. Teams should establish budgets per *boundary*:

| Boundary | Questions |
|---|---|
| Public HTTP API | Are clients on constrained mobile networks? What body caps do gateways/CDNs enforce? |
| Service-to-service HTTP/gRPC | What are internal latency, memory, deadline, and retry constraints? |
| Event broker | What byte/batch limits apply to producers, brokers, and consumers? |
| Cache | Do large values trigger evictions, hot-key contention, or network amplification? |
| Object storage | Is it suited for large blobs, checksums, and scoped access? |
| Logs/traces | Are large payloads and sensitive fields kept out of observability streams? |

A solid design rule specifies **p50, p95, p99, and maximum payload sizes**, along with behavior when limits are exceeded. Relying solely on averages misses tail payloads that trigger OOMs or timeouts.

### 11.2. Mean vs. distribution tail

Suppose 99% of events are under 4 KiB while 1% carry 10,000-item lists. Average payload size looks fine, yet those giant 1% events trigger GC pauses and consumer lag spikes. Dashboards therefore need payload size histograms per endpoint/event type, not just aggregate bandwidth.

## 12. Batching: grouping intentionally

Suppose Inventory Service receives 1,000 inventory update requests, each with one SKU and delta. If the protocol and semantics allow, batching 100 items cuts round-trips sharply compared to 1,000 standalone requests.

Illustrative request:

~~~json
{
  "batchId": "inventory-batch-123",
  "updates": [
    {"sku": "SKU-A", "delta": -1},
    {"sku": "SKU-B", "delta": 3}
  ]
}
~~~

Before batching, decide:

1. Is the batch **atomic** (one failed item rolls back everything) or does it allow **partial success**?
2. On retry, can already-succeeded items be safely re-applied?
3. Must ordering be preserved across updates for the same SKU?
4. Are oversized batches split by the client or server? What are item and byte caps?
5. If one item is slow, will it time out the entire batch?
6. How are errors mapped back to individual items?

Batching boosts throughput when per-call overhead is significant, though it is not always ideal when individual operations demand ultra-low latency.

## 13. Pagination, filtering, and projections for APIs

A common mistake is having `GET /orders` return a customer's entire order history in one response and then trying to gzip the JSON to cope. Compression shrinks wire bytes but does not eliminate reading, serializing, and allocating thousands of entities on the heap.

Better practices:

- **Pagination:** bound returned records and support fetching subsequent pages.
- **Cursor-based pagination:** great for mutating lists when stable ordering is required.
- **Filtering:** fetch only the statuses, time ranges, or types actually needed.
- **Field projection:** return only fields the client uses.
- **Aggregation endpoints:** return computed totals/counts instead of raw records when the UI only renders summaries.
- **Streaming:** transfer incrementally when exporting large datasets.

Example:

~~~http
GET /orders?status=PAID&limit=50&cursor=next-token
~~~

Responses should return at most the agreed item count plus metadata/cursor. Cursors must be validated, tamper-protected when necessary, and never leak sensitive internal structures.

### 13.1. Avoiding the N+1 problem

Even a 2 KB response can take 2 seconds if building it fires 100 database queries. Payload optimization must go hand in hand with query, caching, and downstream call reduction. Small wire size does not mean cheap execution.

## 14. Large payloads: using object storage references

For images, videos, PDF reports, or large data exports, storing the blob in object storage and sending metadata over APIs/events is usually far better.

~~~text
Producer
   |
   | 1. Upload object + checksum
   v
Object Storage
   ^
   |
   | 3. Download when authorized
   |
Consumer <--- 2. Event { objectId, version, size, checksum, type }
~~~

Example reference event:

~~~json
{
  "eventId": "export-ready-123",
  "eventType": "ReportReady",
  "reportId": "report-123",
  "objectKey": "reports/report-123/v2.csv.gz",
  "objectVersion": "v2",
  "contentType": "text/csv",
  "compressed": true,
  "sizeBytes": 5823451,
  "sha256": "<checksum-value>"
}
~~~

Fields are illustrative. Consumers need read authorization, checksum verification, version tracking, and retry logic if uploads are not yet visible or credentials expire. Never embed long-lived public URLs to sensitive data in messages; use scoped, time-bound authorization mechanisms.

### 14.1. Lifecycle of referenced objects

- Producers must commit the object upload before emitting the event, or use an outbox/compensation flow if event publishing fails.
- Objects must outlive retries, replays, and lagging consumers.
- Events can be reprocessed; checksums and versions prevent reading stale/wrong contents.
- When an object expires, consumers need diagnosable errors and explicit retry policies.
- Object cleanup must respect retention, auditing, and active consumer state.
- Sensitive objects require encryption, authorization, and access logging.

## 15. Chunking and streaming: not a free lunch

If you are forced to move a large payload through a message broker, you can split it into smaller chunks:

~~~text
File 100 MB
   |
   +--> Chunk 1: {jobId, index=0, count=100, checksum}
   +--> Chunk 2: {jobId, index=1, count=100, checksum}
   ...
   +--> Chunk 100
~~~

Consumers must then handle:

- Missing or delayed chunks.
- Duplicate chunks caused by retries.
- Non-guaranteed ordering across certain partition/queue topologies.
- State retention during reassembly and memory/disk bounds.
- Integrity verification per chunk and across the full payload.
- Timeouts, DLQs, and cleanup for incomplete jobs.
- Mapping chunks to the right data version.

When transferring files or huge byte streams, object storage or flow-controlled streaming protocols are usually simpler than inventing a custom chunking protocol atop queues. If streaming, still enforce backpressure and cap concurrent bytes in flight.

## 16. CPU, allocations, and garbage collection

Compression and serialization consume more than CPU—they allocate byte arrays, strings, buffers, and intermediate objects.

An unoptimized pipeline:

~~~text
Object graph
   -> JSON String
   -> UTF-8 byte[]
   -> gzip byte[]
   -> HTTP client buffer
   -> TLS/network buffer
~~~

Along this path, multiple copies of the same data can reside on the heap simultaneously. Across hundreds of concurrent large requests, memory spikes and GC pressure can become severe.

Optimizations:

- Use streaming serializers/parsers for large payloads where libraries support them.
- Avoid unnecessary `String` ↔ `byte[]` round-trips.
- Avoid logging full request/response bodies or large events.
- Bound concurrent compression and concurrent message decoding.
- Manage buffer pools so idle memory shrinks when traffic drops.
- Monitor heap, direct memory, thread stacks, and off-heap memory against container limits.
- Test with representative payloads and measure GC pauses, allocation rates, and RSS—not just committed heap.

**Note:** streaming does not eliminate all buffering. Some codecs buffer blocks to achieve good ratios, and proxies/libraries may buffer full bodies. Verify behavior empirically.

## 17. Security during deserialization and decompression

Network payloads are untrusted input, even from internal services. Enforce multi-layer limits:

1. **Compressed byte limit:** reject oversized requests/frames before or while reading.
2. **Decompressed byte limit:** stop tiny compressed payloads from expanding into gigabytes.
3. **Abnormal compression ratio:** alert or block when decompressed/compressed ratios exceed safe bounds.
4. **Schema/field validation:** constrain types, nesting depth, array lengths, item counts, and string lengths.
5. **Timeouts and CPU budgets:** prevent requests from monopolizing CPU during decompression/parsing.
6. **Allocation/concurrency limits:** keep simultaneous large decompressions from causing OOMs.
7. **Trusted serializers:** never deserialize native Java objects from untrusted sources via mechanisms capable of invoking arbitrary gadgets/classes.
8. **Content-type/encoding validation:** never blindly trust `Content-Encoding` or declared schema versions.
9. **Sensitive data hygiene:** keep secrets out of logs/body dumps and apply proper auth and encryption.

### 17.1. Decompression bombs

Suppose an attacker sends 10 KB of compressed data that expands past 500 MB. A server checking only `Content-Length` (10 KB) and decompressing everything into RAM can suffer denial of service.

The defense is **streaming decompression with a running byte counter and hard cap**, paired with timeouts and concurrency limits. Never rely solely on compressed size or client-supplied size headers.

### 17.2. Compression and sensitive information

Under certain side-channel attack models, ciphertext lengths vary with compressed payload size and can leak secrets when secret data shares a compression context with attacker-controlled input. Systems must therefore carefully assess compressing responses that combine secrets with user-controlled data. Never automatically trade away security for better compression ratios.

## 18. Compatibility requirements

Switching JSON to Protobuf or enabling compression can break consumers without coordinated contracts:

- Old clients only support JSON while the service suddenly returns protobuf.
- Producers manually compress event payloads while consumers still parse raw JSON.
- A gateway decompresses a response yet mistakenly leaves `Content-Encoding` intact.
- Consumers receive a new enum value in a `switch` lacking a safe fallback branch.
- Requests pass through multiple decoding layers where only one layer enforces byte caps.
- Schema registry checks PASS while currency/amount semantics silently change.

For HTTP, content negotiation and versioned endpoints/media types ease transitions. For events, apply schema evolution and consumer migration plans. Format transitions need an active producer/consumer version matrix, contract tests, rollback plans, and telemetry.

### 18.1. Deterministic serialization

If payloads are used for signing, hashing, deduplication, or idempotency keys, standardize canonical byte representation. Differing JSON key ordering or whitespace produces different hashes for semantically identical payloads. Never assume two serializers emit identical bytes. Use canonical serialization or hash normalized business fields directly.

## 19. Designing a compression experiment

A solid benchmark uses representative payloads:

- Frequent small events, e.g., 100–500 B.
- Medium JSON payloads, e.g., 5–20 KiB.
- Large JSON lists with repetitive fields, e.g., 100–500 KiB.
- Pre-compressed or high-entropy payloads.
- Payloads containing Vietnamese / Unicode text.
- Edge cases: long strings, large arrays, nulls/missing fields, nested objects.

Record at least:

| Metric | Meaning |
|---|---|
| Original bytes | Size prior to compression |
| Compressed bytes | Size after compression |
| Ratio / savings | Compression efficiency |
| Serialize/deserialize latency | Format processing cost |
| Compress/decompress latency | Codec processing cost |
| End-to-end p50/p95/p99 | User impact and tail latency |
| CPU utilization | System-wide compute cost |
| Allocation/GC | Temporary memory overhead |
| Throughput and error rate | Capacity under identical SLOs |
| Broker lag / network egress | Downstream impact and cost |

Never extrapolate production behavior from repeating one identical synthetic payload; real entropy, size variance, and distributions govern outcomes.

### 19.1. Measurement procedure

1. Build a non-sensitive dataset matching production size and type distributions.
2. Hold hardware, JVM, dataset, codec level, and concurrency constant across variants.
3. Warm up JVM benchmarks to avoid mistaking JIT cold starts for steady-state performance.
4. Measure serialize, compress, transport, decompress, deserialize, and end-to-end separately.
5. Observe both idle CPU and near-saturation load.
6. Repeat across load levels with confidence intervals or at least medians and distributions.
7. Judge success by SLOs and cost, not compression ratio alone.
8. Test error paths, retries, oversized payloads, and no-compression fallbacks.

### 19.2. Example results table to fill in

| Payload shape | Format | Codec | Raw bytes | Wire bytes | p95 latency | CPU% | Conclusion |
|---|---|---|---:|---:|---:|---:|---|
| Small event | JSON | None | Measured | Measured | Measured | Measured | Data-driven |
| Small event | JSON | gzip | Measured | Measured | Measured | Measured | Data-driven |
| Order batch | JSON | gzip | Measured | Measured | Measured | Measured | Data-driven |
| Order batch | Protobuf | None | Measured | Measured | Measured | Measured | Data-driven |
| Order batch | Protobuf | zstd if supported | Measured | Measured | Measured | Measured | Data-driven |

Before comparing, ensure all variants carry **identical business meaning** and validate decoded content.

## 20. Java example: measuring bytes and gzip round-trip

This Java snippet demonstrates compressing a serialized JSON string, measuring byte counts, and verifying exact round-trip decompression.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public class CompressionDemo {

    static byte[] gzip(byte[] input) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (GZIPOutputStream zip = new GZIPOutputStream(out)) {
            zip.write(input);
        }
        return out.toByteArray();
    }

    static byte[] gunzip(byte[] encoded, int maxBytes)
            throws IOException {

        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];

        try (GZIPInputStream zip =
                 new GZIPInputStream(new ByteArrayInputStream(encoded))) {
            int read;
            int total = 0;

            while ((read = zip.read(buffer)) != -1) {
                total += read;
                if (total > maxBytes) {
                    throw new IOException("Decompressed size limit exceeded");
                }
                out.write(buffer, 0, read);
            }
        }

        return out.toByteArray();
    }

    public static void main(String[] args) throws Exception {
        String json = """
            {
              "eventType": "OrderCreated",
              "orderId": "order-123",
              "customerId": "customer-456",
              "currency": "VND"
            }
            """;

        byte[] raw = json.getBytes(StandardCharsets.UTF_8);

        long start = System.nanoTime();
        byte[] compressed = gzip(raw);
        long encodedNs = System.nanoTime() - start;

        byte[] restored = gunzip(compressed, 1024 * 1024);
        boolean same = Arrays.equals(raw, restored);

        System.out.println("Raw: " + raw.length + " bytes");
        System.out.println("Compressed: " + compressed.length + " bytes");
        System.out.println("Encode ns: " + encodedNs);
        System.out.println("Round trip exact: " + same);
    }
}
~~~

This example uses Java text blocks. Because the sample JSON is tiny, gzip may barely shrink it—**which is the expected lesson**. This code is not a proper microbenchmark: single-run timings reflect JIT, allocation, and OS scheduling noise. For Java performance conclusions, run warmed-up benchmarks (e.g., JMH) and end-to-end service tests.

`gunzip` enforces a byte cap to illustrate guarding against over-budget decompression. Production systems also need timeouts, concurrency caps, input byte limits, content-type validation, and structured error handling.

## 21. Java example: avoiding serializing huge object graphs

A controller can inadvertently return the full list of `Order` entities and every relation:

~~~java
@GetMapping("/orders")
List<OrderEntity> listAllOrders() {
    return orderRepository.findAll();
}
~~~

This is an anti-pattern for large-dataset APIs. Problems include:

- No pagination, risking loading huge row counts onto the heap.
- Persistence entities may expose sensitive fields or nested relations.
- Serialization can trigger lazy-loading / N+1 queries depending on ORM settings.
- GC and compression times spike under peak traffic.
- Responses are hard to retry and lack reliable byte limits.

A better approach returns DTOs with only needed fields and budgeted pagination:

~~~java
record OrderSummary(
    String orderId,
    String status,
    long totalMinor,
    String currency
) {}

record OrderPage(
    List<OrderSummary> items,
    String nextCursor
) {}
~~~

The API must implement real paginated queries, deterministic ordering, and capped `limit` values; the records above define only the output contract, not a complete runnable implementation.

## 22. End-to-end walkthrough: optimizing an `OrderCreated` event

Suppose Order Service currently emits 150 KiB JSON events embedding full product details, images, and customer info. There are 3 consumers:

- Inventory needs `orderId`, `sku`, `quantity`.
- Analytics needs `orderId`, `timestamp`, total amount, and minimal item list.
- Notification needs `orderId`, `customerId`, and identifiers to fetch templates or drive its own workflow.

**Phase 1 — Define essential content**

Strip fields unused by consumers or outside event ownership. Mutable details like long product descriptions require deciding between a business snapshot vs. a reference; images belong outside the broker. Re-measure byte sizes after trimming the schema.

**Phase 2 — Evaluate format**

Keep JSON if consumers are diverse and overhead is modest, or consider Avro/Protobuf with a schema registry if volume is high and teams can manage schemas. Test backward compatibility with existing consumers; never swap serializers abruptly.

**Phase 3 — Evaluate compression**

Measure both small events and multi-item events. Compare no compression, gzip, and broker-supported codecs. With Kafka, test producer batch compression and `linger.ms`/`batch.size` effects. Never re-compress already-compressed files.

**Phase 4 — Set limits**

Define max items per event, max serialized bytes, and behavior when an abnormally large order exceeds limits. For over-budget orders, emit a reference event pointing to a consistent snapshot or a separate export workflow, per consumer contract.

**Phase 5 — Verify**

Monitor broker ingress/egress, producer CPU, consumer decode latency, p99 processing, consumer lag, and schema/oversize error counts. Test retries, duplicate events, and historical replays.

**Phase 6 — Rollout**

Deploy consumers able to read the new format before producers emit it, if required by compatibility rules. For breaking changes, maintain versioned events/translators and a clear sunset schedule. Retire the old format only after all supported consumers have migrated.

## 23. Common anti-patterns

| Anti-pattern | Symptom | Adjustment |
|---|---|---|
| Gzipping every response even when tiny | Higher CPU, small payloads grow or barely shrink | Size and content-type compression thresholds |
| Measuring only compression ratio | Strong codec hits high ratio yet worsens p99 | Measure end-to-end latency, CPU, and SLOs |
| Swapping JSON to Protobuf without migration | Old consumers fail to deserialize | Contracts, versioning, canarying, clear fallbacks |
| Embedding images/large files in JSON events | Broker lag, costly retries | Object storage references with checksums |
| API returning entire tables | OOMs, timeouts, high bandwidth | Pagination, filtering, DTOs/projections |
| Unnecessary base64 encoding for binary data | Body inflates significantly | Transfer binary directly or via reference |
| Compressing the same payload multiple times | Wasted CPU, negligible size drop | Define clear compression boundaries |
| Ignoring decompressed size | Decompression bomb vulnerability | Streaming decode byte caps |
| Continuously raising broker max message size | Memory, replication, and retries bloat | Redesign events or move blobs off-broker |
| Uncontrolled batch retries | Duplicate side effects or skipped items | Idempotency, partial results, correlation |
| Caching unversioned binary payloads | Old clients fail decoding new formats | Embed schema/content-type/version in keys |
| Relying on average payload size | Giant p99 events go unnoticed | Size histograms and hard max guardrails |
| Logging full raw payloads | Bloated log cost and data exposure | Log metadata, IDs, sizes, and hashes safely |
| Assuming one serializer is fastest everywhere | Wrong conclusions when shapes/sizes change | Benchmark on representative datasets |

## 24. Technology selection questionnaire

When designing an interface between two microservices, answer in order:

1. **What must the message carry?** Which fields are genuinely required by business logic?
2. **Can we trim data at the model level first?** Projections, DTOs, cursors, lean business events?
3. **What are byte counts and distributions?** What are p50/p95/p99/max serialized sizes?
4. **Who are the consumers?** Languages, SDKs, schema evolution needs, debugging needs?
5. **Which transport is used?** Public HTTP, service-to-service, gRPC, broker, cache?
6. **What limits apply?** Proxies, frames, brokers, request/response caps, heap, queue retention?
7. **What codecs/formats already exist?** Avoid redundant conversions or double compression.
8. **How critical are latency vs. throughput?** Optimizing p99 latency or network cost?
9. **Are CPU and memory headroom available?** Will strong codecs cause GC or CPU saturation?
10. **Is sensitive data involved?** Auth, logging, compression side channels, encryption?
11. **What are failure and retry behaviors?** Duplicates, timeouts, missing chunks, partial batches?
12. **Do we need rollbacks or legacy consumers?** Contract versioning and rollout order?

Never choose a codec before answering the foundational questions about data, limits, and user requirements.

## 25. Practice exercises

### Exercise A — Identify the right lever

For each scenario, prioritize payload redesign, serializer change, compression, batching, or object storage:

1. An API returns 1,000 orders while the UI renders 20 orders per page.
2. A 200-byte JSON event is sent 100 times/second over a fast internal network.
3. A Kafka batch holds thousands of JSON events with repeated fields; broker egress is saturated.
4. A producer sends an MP4 video inside an event body.
5. Consumers fail because JSON introduced a new enum value despite a tiny payload.
6. The server OOMs decompressing a 50 KB request into hundreds of MB.
7. Mobile clients on weak networks repeatedly fetch a 500 KB JSON catalog.
8. An orders API is slow due to N+1 queries even though gzipped responses are only 5 KB.

Explain both **benefits** and **risks** for your choice. Several cases are not solved by compression.

### Exercise B — Compression ratio math

A JSON payload is 120,000 bytes. gzip shrinks it to 36,000 bytes; zstd shrinks it to 30,000 bytes. Calculations:

~~~text
gzip ratio = 120000 / 36000 = 3.33:1
gzip savings = (120000 - 36000)/120000 = 70%

zstd ratio = 120000 / 30000 = 4:1
zstd savings = (120000 - 30000)/120000 = 75%
~~~

If zstd spends 8 ms more CPU while saving only 6 KB over a fast internal link, is zstd guaranteed to yield lower latency than gzip? No. Run end-to-end and resource benchmarks on the exact workload.

### Exercise C — Spring Boot experiment

1. Build an endpoint returning a list of DTOs with configurable item counts.
2. Measure raw response bytes and p95 latency with compression disabled.
3. Enable server response compression with a chosen threshold.
4. Measure via clients with and without appropriate `Accept-Encoding`.
5. Compare body size, latency, CPU, GC, request count, and cache behavior.
6. Test 100 B, 2 KB, 20 KB, and 200 KB payloads.
7. Verify responses carry matching `Content-Encoding` and parse cleanly after decompression.
8. Test image/binary responses to confirm they are not compressed unnecessarily.
9. Record measurements rather than guessing from config alone.

### Exercise D — Designing an event within broker limits

A service exports a 50 MB report and needs to notify three consumers. Design a lean event with metadata, object reference, checksum/version, time-bound access control, retries, retention, and cleanup. Explain how consumers detect missing, expired, or altered files after receiving the event.

## 26. Implementation checklist

- [ ] Serializer, content type, and schema/version defined per interface.
- [ ] Actual bytes measured after serialization, compression, and transport where relevant.
- [ ] Payload size histograms track p50/p95/p99 and hard maximums.
- [ ] No unused fields, unbounded object graphs, or large blobs inside events.
- [ ] Format matches client capabilities, schema evolution, and debugging requirements.
- [ ] Contract tests cover all supported producers and consumers.
- [ ] Compression enabled only at beneficial layers and content types, with minimum size thresholds.
- [ ] Codecs benchmarked on representative data across CPU, heap, GC, and tail latency.
- [ ] HTTP/gRPC negotiation and `Content-Encoding` verified end-to-end through gateways/proxies.
- [ ] Broker limits aligned across producers, topics, replication, and consumers rather than bumping one setting.
- [ ] Batching enforces byte/item limits and explicitly defines partial success and idempotency.
- [ ] Large payloads use pagination, streaming, or object storage references where appropriate.
- [ ] Hard limits enforced on both compressed requests and decompressed sizes with safe parser validation.
- [ ] Timeouts, backpressure, rate limiting, and memory/concurrency budgets in place.
- [ ] Logs/traces exclude full sensitive payloads while keeping diagnostic size metadata.
- [ ] Abnormal payloads, retries, duplicates, missing chunks, old versions, and rollbacks tested.
- [ ] Dashboards/alerts monitor oversized events, latency, CPU, and broker lag.
- [ ] Bandwidth/storage savings weighed against compute and operational cost.

## 27. Conclusion

To optimize messaging across microservices, follow an effective order of reasoning: **cut unnecessary data → pick a fitting representation → choose transfer granularity → compress only where measurements show gains → verify compatibility and safety**. Serialization defines how data is represented; compression trades CPU for fewer bytes; message size design governs how much work the system must process, store, retry, and observe.

JSON excels when readability and broad tooling compatibility matter; Protobuf or Avro suit internal/streaming systems with clear schemas and high volume. gzip, zstd, Snappy, and LZ4 each shine in specific contexts. No single threshold or codec is optimal for every organization.

In microservices, success is not achieving the highest compression ratio, but **upholding business contracts, meeting latency and throughput SLOs, using resources efficiently, and handling large or malformed payloads safely**. Base final decisions on benchmarks over representative workloads, and re-verify whenever the system evolves.
