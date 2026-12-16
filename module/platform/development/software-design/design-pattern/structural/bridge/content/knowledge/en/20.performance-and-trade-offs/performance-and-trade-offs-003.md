# Analyzing I/O and Serialization Costs When the Implementation Calls a Remote Service

## Bridge Does Not Turn a Remote Call Into a Local Call

In Bridge, the Abstraction calls the Implementor through an interface. A Concrete Implementor may run in the same process, call an OS library, or send requests to a remote service. When the implementation sits behind a network boundary, a single method call can involve substantial work: building a request, serializing data, waiting on the network, server-side processing, receiving the response, and deserializing it.

Consequently, a simple-looking Java interface such as `renderer.render(report)` does not mean the operation costs the same as an ordinary object method call. Bridge decouples the abstraction from its implementation; it does not eliminate network latency, CPU usage, memory allocation, or the failure modes of distributed systems.

This lesson focuses on the case where a Concrete Implementor calls a remote service. The goal is to identify the cost components, design an appropriate API boundary, and measure before optimizing.

## Components That Make Up the Cost

A request from a client to a service typically consists of the following components:

1. **Data preparation:** converting business data into a DTO or transmittable request structure.
2. **Serialization:** encoding objects into bytes or text according to the protocol format.
3. **Network I/O:** establishing or reusing a connection, sending bytes, waiting for the server, and receiving the response.
4. **Server-side processing:** authentication, deserialization, business execution, resource access, and response generation.
5. **Deserialization:** converting the response into types used by the client.
6. **Post-processing:** validating the result, translating protocol errors into application errors, and updating state in the Abstraction.

Components can overlap when using streaming or asynchronous processing. However, the following model is useful for initial estimation:

\[
T_{total} \approx N \times RTT + T_{encode} + T_{transfer} + T_{server} + T_{decode} + T_{queue}
\]

Where:

- `N` is the number of sequential network calls in one business operation.
- `RTT` is the network round-trip time of one request/response.
- `T_encode` and `T_decode` are client-side serialization and deserialization times.
- `T_transfer` depends on payload size, bandwidth, and network conditions.
- `T_server` covers service-side processing and I/O time.
- `T_queue` is queuing time at the client, gateway, load balancer, or server.

This is an approximation for sequential calls. If independent requests run concurrently, you cannot simply sum all RTTs; instead, measure actual latency and completion time of the entire group.

## Many Small Calls Can Be More Expensive Than One Large-Payload Call

Suppose a report has 100 rows and a remote Implementor exposes a protocol consisting of `begin()`, `defineColumns()`, `addRow()`, and `finish()`. If every method triggers a network request, a single report can require over 100 round trips.

```mermaid
sequenceDiagram
    participant A as Abstraction
    participant I as Remote Implementor
    participant S as Report Service
    A->>I: begin(title)
    I->>S: request 1
    S-->>I: response 1
    A->>I: defineColumns(columns)
    I->>S: request 2
    S-->>I: response 2
    loop Each report row
        A->>I: addRow(cells)
        I->>S: request
        S-->>I: response
    end
    A->>I: finish()
    I->>S: final request
    S-->>I: artifact
    I-->>A: result
```

If average RTT is 40 ms and there are 103 sequential requests, round-trip wait time alone is roughly 4.12 seconds, before counting encoding, data transfer, and server processing. A local implementation might tolerate a fine-grained API; a remote implementation generally should not map each tiny step to an independent network request.

Fewer requests are not better in every situation. Massive payloads can increase transfer time, buffering memory, and GC pressure. You need to balance round-trip count, request size, streaming capability, and partial-processing needs.

## Choosing an Implementor Contract Around a Meaningful Unit of Work

When a remote backend is a valid option, consider designing the interface at a sufficiently coarse business-operation level. Rather than sending row by row, the Abstraction can construct a complete `ReportDocument` and call `render(document)` once.

```mermaid
classDiagram
    class SalesReport {
        -ReportRenderer renderer
        +export(sales) RenderedReport
    }
    class ReportRenderer {
        <<interface>>
        +render(document) RenderedReport
    }
    class LocalHtmlRenderer
    class RemotePdfRenderer
    class ReportDocument
    class RenderedReport

    SalesReport --> ReportRenderer : composition
    ReportRenderer <|.. LocalHtmlRenderer
    ReportRenderer <|.. RemotePdfRenderer
    SalesReport ..> ReportDocument : creates business data
    ReportRenderer ..> RenderedReport : returns result
```

This interface remains the Implementor in Bridge. `LocalHtmlRenderer` can render in-process; `RemotePdfRenderer` can encode the document and send it to a PDF service. The Abstraction does not need to know where execution happens or which network protocol is used.

### Java Example: DTOs and a Remote Implementor

The classes below illustrate the API boundary. Specific HTTP/gRPC transport is abstracted behind `RemoteReportClient` so the example does not depend on a networking library.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class ReportDocument {
    private final String title;
    private final List<String> columns;
    private final List<List<String>> rows;

    ReportDocument(String title, List<String> columns, List<List<String>> rows) {
        this.title = Objects.requireNonNull(title, "title");
        this.columns = Collections.unmodifiableList(new ArrayList<>(columns));

        List<List<String>> copy = new ArrayList<>();
        for (List<String> row : rows) {
            copy.add(Collections.unmodifiableList(new ArrayList<>(row)));
        }
        this.rows = Collections.unmodifiableList(copy);
    }

    String title() { return title; }
    List<String> columns() { return columns; }
    List<List<String>> rows() { return rows; }
}

final class RenderedReport {
    private final String mediaType;
    private final byte[] content;

    RenderedReport(String mediaType, byte[] content) {
        this.mediaType = Objects.requireNonNull(mediaType, "mediaType");
        this.content = Objects.requireNonNull(content, "content").clone();
    }

    String mediaType() { return mediaType; }
    byte[] content() { return content.clone(); }
}

interface ReportRenderer {
    RenderedReport render(ReportDocument document);
}

interface ReportCodec {
    byte[] encode(ReportDocument document);
    RenderedReport decode(byte[] response);
}

interface RemoteReportClient {
    byte[] render(byte[] requestBytes, int timeoutMillis);
}

final class RemotePdfRenderer implements ReportRenderer {
    private final ReportCodec codec;
    private final RemoteReportClient client;
    private final int timeoutMillis;

    RemotePdfRenderer(ReportCodec codec, RemoteReportClient client,
                      int timeoutMillis) {
        this.codec = Objects.requireNonNull(codec, "codec");
        this.client = Objects.requireNonNull(client, "client");
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("timeoutMillis must be positive");
        }
        this.timeoutMillis = timeoutMillis;
    }

    @Override
    public RenderedReport render(ReportDocument document) {
        Objects.requireNonNull(document, "document");
        byte[] request = codec.encode(document);
        byte[] response = client.render(request, timeoutMillis);
        return codec.decode(response);
    }
}

final class SalesReport {
    private final ReportRenderer renderer;

    SalesReport(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    RenderedReport export(List<List<String>> salesRows) {
        ReportDocument document = new ReportDocument(
                "Revenue report",
                java.util.Arrays.asList("Date", "Product", "Amount"),
                salesRows);
        return renderer.render(document);
    }
}
```

`RemotePdfRenderer` encodes one DTO and performs one request/response operation. `SalesReport` still calls only the `ReportRenderer` contract. A `LocalHtmlRenderer` can implement the same interface without any networking.

DTOs should have a stable schema and serializable data. Avoid sending complex domain objects directly if they contain lazy proxies, database connections, callbacks, threads, or circular references. Small, immutable, explicitly versioned DTOs help control payload size, compatibility, and testability.

## Serialization Cost Is More Than CPU Time

Serialization can consume more resources than just the encode/decode time reported by a profiler:

- **CPU:** converting objects to bytes, parsing JSON, validating schemas, compressing, and encrypting.
- **Memory:** allocating buffers, intermediate strings, decoded objects, and payload copies.
- **Garbage collection:** numerous short-lived objects and large buffers raise allocation rate and GC pressure.
- **Payload size:** repeated fields, long property names, or redundant data increase bytes transmitted.
- **Compatibility:** schema evolution may require data transformations or maintaining multiple decoder versions.

Do not pick JSON, Protocol Buffers, Avro, or another format based solely on a generic benchmark. Measure using real data, typical and peak payload sizes, languages on both ends, debugging needs, schema evolution requirements, and operational constraints.

### Estimating Payload and Transfer Time

If a request has size `S` bytes and effective throughput is `B` bytes/second, ideal transfer time has an approximate lower bound of:

\[
T_{transfer} \geq \frac{S}{B}
\]

Actual time is also affected by TLS, TCP congestion, packet loss, proxies, framing, and buffer copies. For small requests, RTT usually dominates transfer time. For large requests, transfer time, encoding/decoding, and memory can become the bottleneck.

Measure separately:

| Metric | What it helps determine |
|---|---|
| Requests per business operation | Whether the API is too chatty. |
| p50, p95, p99 request/response sizes | Whether payloads are bloated or have a heavy tail. |
| Encode/decode time | Whether serialization uses significant CPU. |
| RTT and server processing time | Whether latency comes from the network or service processing. |
| Allocation rate and GC pauses | Whether intermediate buffers/objects cause memory pressure. |
| Timeouts, retries, and errors by type | Whether performance optimizations increase failures or duplicate requests. |

## Batching: Reducing Round Trips While Bounding Payload Size

When a business operation produces many data items, batching can group them into a single request or several bounded-size batches. Instead of calling `addRow()` over the network for each row, the Abstraction builds a `ReportDocument` and sends it once.

Benefits:

- Reduces sequential RTTs.
- Reduces repeated header, framing, and authentication overhead.
- Lets the server optimize batch processing.
- Often compresses one combined payload better than many tiny payloads.

Trade-offs:

- Larger requests require more memory to build, encode, and decode.
- A batch failure can fail many items together.
- Retrying an entire batch can duplicate side effects if the operation is not idempotent.
- Per-item completion time can increase while waiting for a batch to fill or flush.

Do not pack everything into an unbounded payload. Enforce limits on row count, maximum bytes, and flush wait time. For very large datasets, streaming or chunking may fit better; in that case, the protocol must define chunk numbering, completion, cancellation, and recovery on connection drop.

## Connection Pooling and Connection Reuse

Opening a new connection for every operation costs DNS lookup, TCP handshake, TLS handshake, and server-side resources. Remote clients should use a connection pool or connection reuse mechanism appropriate for the protocol and library.

A pool needs bounds:

- Maximum connection count to avoid overloading the service.
- Connection acquisition timeout so requests do not queue indefinitely.
- Idle timeout policy and stale/closed connection checks.
- Per-request timeout and proper resource closing.
- Backpressure handling when the pool is exhausted.

Too small a pool increases wait times; too large a pool increases socket count, context switching, and server load. Monitor connection-acquisition wait time alongside RTT to distinguish pool saturation from network congestion.

## Timeouts, Retries, and Uncertain Outcomes

A remote call can time out even though the server finished the operation. The client cannot always infer that a timeout means the server never received the request. This is a critical difference from local calls.

For example, the rendering service may have finished generating the PDF, only for the response to be lost. If the client retries and the server creates a new artifact or overwrites another resource, duplicate side effects can occur.

Measures to consider:

- **Explicit timeouts:** bound connection time, response wait time, and the overall business deadline. Never use infinite timeouts.
- **Idempotency keys:** send a stable identifier for a logical business request; the server uses it to recognize retries of the same operation.
- **Selective retries:** retry only appropriate transient errors, cap retry attempts, and use exponential backoff with jitter.
- **No blind retries:** authentication failures, invalid input, or business errors rarely resolve themselves on resend.
- **Preserve error semantics:** translate transport errors into error types the Abstraction can handle while keeping the underlying cause for observability and diagnostics.

The Implementor interface should document how timeouts and errors are represented. Do not turn a timeout into an empty result or a dummy artifact, as that causes the Abstraction to falsely report success.

## Compression and Streaming: Choosing by Data Characteristics

Compression reduces bytes transferred at the cost of CPU and memory. It typically helps when payloads are large and compressible; it can increase latency for small payloads or already-compressed data. Measure total time across encoding, compression, transfer, decompression, and decoding, not just compressed byte size.

Streaming processes data incrementally without holding the entire request or response in memory. It fits large reports, media files, or continuous datasets. In return, streaming complicates the protocol:

- You must define stream start and end boundaries.
- You must handle mid-stream errors and release resources.
- You must decide whether clients can consume partial chunks before the entire result finishes.
- You must define cancellation and backpressure for slow consumers.

If the client only needs a small artifact, ordinary request/response is usually easier to operate. Do not add streaming solely because it sounds faster in an unmeasured scenario.

## Where to Cache and What to Cache

Caching can cut down remote calls, but you must distinguish caching rendered results from caching input data. For instance, a PDF rendered from an immutable report can be cached by report ID and data version; a report pulling live data requires a different freshness policy.

Before caching, determine:

- Does the cache key include every factor affecting output, such as template version, locale, renderer version, and input data?
- What is the TTL or invalidation rule?
- Is stale data acceptable?
- Could two clients see different results due to permissions or personal settings?
- Will concurrent cache misses trigger multiple identical requests?

Do not cache transient errors as if they were valid results. Do not bypass authorization checks just because an artifact is cached. Caching is an optimization with explicit consistency semantics, not a substitute for the Implementor's contract.

## Keeping the Abstraction Independent of Transport Details

`SalesReport` should not know URLs, HTTP headers, JSON libraries, TLS certificates, or HTTP status codes. Those details belong in the Concrete Implementor or a transport client it uses.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as SalesReport (Abstraction)
    participant I as RemotePdfRenderer
    participant T as RemoteReportClient
    participant S as PDF Service
    C->>A: export(sales)
    A->>A: create ReportDocument
    A->>I: render(document)
    I->>I: encode DTO
    I->>T: render(requestBytes, deadline)
    T->>S: send request over network
    S->>S: decode, process, encode response
    S-->>T: response bytes
    T-->>I: response bytes
    I->>I: decode artifact
    I-->>A: RenderedReport
    A-->>C: RenderedReport
```

Because of this boundary, you can swap `RemotePdfRenderer` for `LocalHtmlRenderer` or another remote renderer without modifying report-generation logic. At the same time, you can test `SalesReport` using a fake renderer that performs no I/O.

## Measure Before Optimizing

Optimizing a remote system without measurements can simply shift cost from one place to another. Create repeatable benchmarks with representative data and break down each component.

Suggested workflow:

1. **Define the workload:** row counts, field sizes, concurrent clients, call rates, and response sizes.
2. **Record a baseline:** p50/p95/p99 latency, throughput, error rate, requests per business action, and payload sizes.
3. **Break down timing:** measure client encode/decode, connection wait, RTT, server time, and post-processing.
4. **Test concurrent load:** observe queues, connection pools, CPU, heap, and GC as concurrency rises.
5. **Change one factor at a time:** test batching, smaller payload schemas, pooling, compression, or caching individually.
6. **Compare both performance and correctness:** verify results, errors, timeouts, retries, and consistency still adhere to the contract.
7. **Set operational thresholds:** deadlines, max payloads, retry counts, and concurrency limits should be published and monitored.

Benchmark reports should record the environment, service version, payload sizes, iteration counts, and concurrency levels. Recording only an average can hide tail latency and timeouts.

## Example Comparison of Two Designs

Suppose the same report has 200 rows:

| Attribute | Chatty API | Batched API |
|---|---|---|
| Contract | `begin`, repeated `addRow`, `finish` | `render(ReportDocument)` |
| Sequential requests | Roughly 203 | 1 |
| RTT at 30 ms per request | Roughly 6.09 seconds in RTT alone | Roughly 30 ms in RTT alone |
| Payload | Many small requests | One larger request |
| Client memory | Less data held per call, but high overhead | Must construct/hold DTO and batch buffer |
| Error recovery | Knows which steps were sent, but must manage partial state | One failed request may require resending the whole job; needs idempotency |
| Best fit | Streaming or protocols truly requiring step-by-step interaction | Work expressible as one request/response unit |

These numbers only illustrate the effect of round trips; they exclude transfer time, encoding/decoding, server processing, or request pipelining/concurrency. Real results must be benchmarked in the target environment.

## Trade-offs to Record

| Optimization | Potential benefit | Cost or risk |
|---|---|---|
| Grouping operations into one request | Reduces RTT and protocol overhead. | Larger payloads, failures affect multiple items, requires batch limits. |
| Binary format | Can reduce size and parse CPU in some workloads. | Harder to inspect directly; requires schema and versioning management. |
| Compression | Reduces bytes transferred. | Increases CPU, memory, and latency for small or incompressible data. |
| Connection pooling | Cuts connection setup cost. | Requires pool limits, stale-connection handling, and backpressure. |
| Result caching | Reduces duplicate requests and response time. | Stale data, invalidation complexity, and access-control leak risks. |
| Async/parallel calls | Increases throughput or lowers total wait time for independent tasks. | More complex error coordination, cancellation, result ordering, and concurrency limits. |
| Streaming | Lowers peak memory and enables early processing. | More complex lifecycle protocol, retries, and cleanup. |

No single optimization fits every Concrete Implementor. Keep the Abstraction contract stable, choose strategies inside Concrete Implementors, and re-verify semantics after every optimization.

## Common Design Mistakes

- **Treating remote calls like local calls:** creating an overly fine-grained interface that turns one business operation into hundreds of RTTs.
- **Sending domain objects directly:** payloads pull in unwanted state, proxies, or incompatible structures.
- **Unbounded payloads:** unlimited batches put pressure on heap, network, and server.
- **Retrying every exception:** can duplicate side effects or prolong outages.
- **Unclear timeouts:** threads wait indefinitely or layers use conflicting deadlines.
- **Optimizing serialization by guesswork:** a new format may reduce bytes while raising CPU or hindering schema evolution.
- **Measuring only average latency:** p95/p99, timeouts, and errors can worsen even if the mean improves.
- **Letting the Abstraction know HTTP/JSON:** breaks implementor substitutability and leaks transport details into the business layer.
- **Caching without freshness rules:** clients silently receive stale results.
- **Not testing mid-flight failures:** data or resources can remain inconsistent after a timeout.

## Key Takeaways

When a Concrete Implementor calls a remote service, the cost of an operation includes RTT, data transfer, serialization/deserialization, server processing, queuing, and intermediate memory. Design contracts around meaningful units of work to avoid chatty APIs; use DTOs with clear schemas, bounded payloads, deadlines, and safe retries. Batching, pooling, compression, caching, and streaming each bring benefits alongside trade-offs. Measure percentile latencies, request counts, payload sizes, CPU, and GC on representative workloads before choosing optimizations. Bridge keeps the Abstraction independent of the backend, while the Concrete Implementor is responsible for managing remote I/O details.