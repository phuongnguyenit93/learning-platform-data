# Logging, Measuring, and Tracing Across Bridge Without Leaking Backend Details

A system using Bridge often has multiple ConcreteImplementors for the same contract, such as writing to local files, storing in memory, or sending data to a remote service. When operating the system, we need to know which high-level operations occurred, how long they took, where they failed, and whether the backend encountered issues. Putting vendor-specific loggers, metric registries, or tracing APIs directly into the Abstraction couples the design to observability technology and exposes backend details across the Bridge boundary.

The right organization is to record semantic events at the Abstraction boundary, record technical operations at the Implementor boundary, and forward both through a neutral telemetry contract. Concrete observability adapters can use SLF4J, Micrometer, or OpenTelemetry; the Abstraction and Implementor only know stable concepts such as operation name, outcome, and duration.

This lesson focuses on designing logging, metrics, and distributed tracing around a Bridge; choosing where to place instrumentation; keeping telemetry labels low-cardinality; propagating trace context; protecting sensitive data; and ensuring observability failures do not break business logic.

## 1. Determining What to Observe on Each Side

A call across Bridge can have two levels of observation:

- **Business semantics at the Abstraction:** the user requests exporting a document, saving a report, or sending a notification. This activity is meaningful to the product and independent of the backend.
- **Technical operations at the Implementor:** writing an object, executing a query, sending an HTTP request, or writing a file. This is the activity of the underlying contract and ConcreteImplementor.

For example, when a client calls `DocumentPublisher.publish()`, the Abstraction can record `document.publish`. The delegated Implementor can record `blob.write`. If the backend changes from a filesystem to object storage, the business event `document.publish` stays the same; technical details appear only in the implementation class or observability adapter.

| Boundary | Should Record | Should Not Expose |
|---|---|---|
| Client / Abstraction | Business operation name, outcome, duration, controlled correlation ID | SDK class names, internal URLs, credentials, document content |
| Implementor | Underlying operation name, normalized error category, backend duration | Sensitive response bodies, access tokens, connection strings |
| ConcreteImplementor | Technical details needed to diagnose a specific backend | Vendor details in Abstraction APIs or public metric labels |
| Telemetry adapter | Maps events to logs, metrics, and spans of the chosen tool | Reverse dependencies from domain into observability libraries |

Not every operation needs two events. Start from the operational questions that must be answered and add instrumentation at the boundary that produces useful information.

## 2. Keeping the Bridge Contract Independent of Observability Tools

Suppose the application stores documents through an underlying contract:

~~~java
import java.io.IOException;

interface BlobStore {
    void write(String key, byte[] content) throws IOException;
}
~~~

ConcreteImplementors may write to a filesystem, memory store, or remote storage service. The Abstraction only needs to know the `write` operation; it does not need to know whether the implementation uses JDBC, an SDK, or HTTP.

Do not place types such as `MeterRegistry`, `Tracer`, `Span`, or a library logger into `BlobStore` signatures or each Abstraction's constructor. Doing so forces every module using Bridge to depend on the observability library, and swapping libraries can ripple across many classes.

Instead, declare a small telemetry port with neutral semantics:

~~~java
interface OperationTelemetry {
    OperationScope start(String operation, String component);

    static OperationTelemetry noop() {
        return (operation, component) -> NoopOperationScope.INSTANCE;
    }
}

interface OperationScope extends AutoCloseable {
    void success();
    void failure(Throwable cause);

    @Override
    void close();
}
~~~

`operation` is a stable operation name such as `document.publish` or `blob.write`. `component` is a logical role with a bounded set of values, such as `document-publisher` or `primary-store`. The contract does not accept concrete class names, URLs, user IDs, or SDK details.

`OperationScope` represents the observation lifecycle of a single operation. The adapter can start a span and timer in `start()`, record the outcome in `success()` or `failure()`, and finish the span and record duration in `close()`.

`OperationTelemetry` is a separate cross-cutting port for emitting operational signals; it does not replace the `BlobStore` contract and is not a ConcreteImplementor for data storage.

## 3. Placing Semantic Instrumentation at the Abstraction

The Abstraction knows which action the client is performing. This is the right place to emit a high-level observation named in business language.

For example, a publisher coordinates encoding a document to bytes and delegating storage:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

record Document(String id, String title, String body) {
    Document {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
    }
}

abstract class DocumentPublisher {
    private final BlobStore store;
    private final OperationTelemetry telemetry;

    protected DocumentPublisher(
            BlobStore store,
            OperationTelemetry telemetry
    ) {
        this.store = Objects.requireNonNull(store, "store");
        this.telemetry = Objects.requireNonNull(telemetry, "telemetry");
    }

    public final void publish(Document document) throws IOException {
        Objects.requireNonNull(document, "document");

        try (OperationScope observation =
                     telemetry.start("document.publish", "document-publisher")) {
            try {
                byte[] content = encode(document);
                store.write(document.id() + ".md", content);
                observation.success();
            } catch (IOException | RuntimeException error) {
                observation.failure(error);
                throw error;
            }
        }
    }

    protected abstract byte[] encode(Document document);
}

final class MarkdownDocumentPublisher extends DocumentPublisher {
    MarkdownDocumentPublisher(
            BlobStore store,
            OperationTelemetry telemetry
    ) {
        super(store, telemetry);
    }

    @Override
    protected byte[] encode(Document document) {
        String markdown = "# " + document.title()
                + "\n\n" + document.body() + "\n";
        return markdown.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

`DocumentPublisher` is the Abstraction because it coordinates the publishing workflow and delegates storage to `BlobStore`. `MarkdownDocumentPublisher` is a RefinedAbstraction because it adds the Markdown content-preparation variant. Neither needs to know which library implements telemetry.

The name `document.publish` describes the business action. Do not name the span `MarkdownDocumentPublisher.publishMarkdownToS3`, as that mixes the content variant with a specific backend and causes dashboards to break when implementation details change.

Observing at the Abstraction also enables comparing backends on the same operation type. If the same publisher is wired with two different `BlobStore` implementations, the business metric retains the same name and meaning.

## 4. Observing Technical Operations at the Implementor

The Abstraction should not log on behalf of every backend detail. If you need to know write latency or connection errors, instrument at the Implementor boundary. A decorator can wrap any `BlobStore` without modifying the Abstraction or ConcreteImplementor:

~~~java
import java.io.IOException;
import java.util.Objects;

final class ObservedBlobStore implements BlobStore {
    private final BlobStore delegate;
    private final OperationTelemetry telemetry;
    private final String component;

    ObservedBlobStore(
            BlobStore delegate,
            OperationTelemetry telemetry,
            String component
    ) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.telemetry = Objects.requireNonNull(telemetry, "telemetry");
        this.component = Objects.requireNonNull(component, "component");
    }

    @Override
    public void write(String key, byte[] content) throws IOException {
        try (OperationScope observation =
                     telemetry.start("blob.write", component)) {
            try {
                delegate.write(key, content);
                observation.success();
            } catch (IOException | RuntimeException error) {
                observation.failure(error);
                throw error;
            }
        }
    }
}
~~~

`ObservedBlobStore` is a decorator that still implements `BlobStore`; it measures the technical operation and forwards the call to the delegate. The real backend does not need to know the decorator exists. The Abstraction likewise sees only the `BlobStore` contract as before.

The composition root passes `primary-store` to the constructor to represent its logical role. If the application has an `archive-store`, that can be another value in a small, stable set. Avoid using dynamic bucket names, file paths, hostnames, tenant IDs, or implementation class names as metric labels.

`ObservedBlobStore` is a Decorator placed around an Implementor. It adds observability while keeping the contract intact; there is no need to create a separate API per backend.

Decorators are especially useful when adding observability across multiple ConcreteImplementors without editing each class. If a backend needs to record specialized information such as an SDK error code, keep that translation inside the backend adapter and expose only a normalized error type outward.

## 5. Wiring Bridge and Telemetry at the Composition Root

The object-assembly site knows which backend and which telemetry adapter the application chooses. This is the right place to construct decorators and pass dependencies:

~~~java
import java.io.IOException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.Objects;

final class MemoryBlobStore implements BlobStore {
    private final ConcurrentMap<String, byte[]> objects =
            new ConcurrentHashMap<>();

    @Override
    public void write(String key, byte[] content) {
        objects.put(
                Objects.requireNonNull(key, "key"),
                Objects.requireNonNull(content, "content").clone()
        );
    }
}

public class BridgeObservabilityExample {
    public static void main(String[] args) throws IOException {
        OperationTelemetry telemetry = OperationTelemetry.noop();

        BlobStore concreteStore = new MemoryBlobStore();
        BlobStore observedStore =
                new ObservedBlobStore(
                        concreteStore,
                        telemetry,
                        "primary-store"
                );

        DocumentPublisher publisher =
                new MarkdownDocumentPublisher(observedStore, telemetry);

        publisher.publish(new Document(
                "doc-42",
                "System Operations",
                "Report content."
        ));
    }
}
~~~

The example uses no-op telemetry so it runs without any observability library. In a real application, the composition root swaps in an adapter that records logs, metrics, and traces. Swapping the adapter does not change `DocumentPublisher`, `BlobStore`, or business classes.

You can visualize the call flow as follows:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as DocumentPublisher
    participant T as Telemetry
    participant O as ObservedBlobStore
    participant I as Concrete BlobStore
    C->>A: publish(document)
    A->>T: start(document.publish)
    A->>A: encode(document)
    A->>O: write(key, bytes)
    O->>T: start(blob.write)
    O->>I: write(key, bytes)
    I-->>O: success / error
    O->>T: success / failure, close
    O-->>A: return / throw
    A->>T: success / failure, close
    A-->>C: return / throw
~~~

In a tracing system, the `blob.write` span can be a child span of `document.publish`. The telemetry adapter uses the current context to build the parent-child relationship. There is no need to add `traceId` to every method of `BlobStore`.

## 6. Mapping One Contract to Logs, Metrics, and Tracing

A telemetry port can be implemented by one composite adapter or multiple cooperating adapters:

| Signal | Question to Answer | Appropriate Data |
|---|---|---|
| Structured log | What happened and what details are needed to investigate? | operation, outcome, component, error category, correlation/trace ID |
| Counter | How many operations succeeded or failed? | operation, outcome, component with a finite set of values |
| Timer / histogram | How long did the operation take and what is its latency distribution? | duration by operation and component |
| Trace span | Which steps did a request go through and which step was slow? | span name, parent-child, status, allowlisted attributes |

An adapter implementing `OperationTelemetry` can:

- Create a span when `start()` is called and place it into the current trace context.
- Start a timer at the same time to measure duration.
- Emit a structured log when the operation finishes, including status and error category.
- Increment counters by operation, component, and outcome.
- End the span in `close()` and record an exception filtered of sensitive data.

SLF4J can serve as the logging API, Micrometer can provide meter abstractions, and OpenTelemetry can provide the tracing API. These libraries sit behind the adapter; do not expose their types in Bridge interfaces or the domain model.

Each signal does not require its own separate adapter. A composite implementation can emit logs, metrics, and spans together. What matters is that the internal contract stays stable, and the absence of an observability backend does not alter business behavior.

## 7. Keeping Metric Labels Low-Cardinality

Metrics are stored as time series and typically create a separate series per label combination. Using values with too many possibilities causes series counts to explode, increasing memory usage, storage cost, and query latency.

**Use stable, finite labels:**

- `operation`: `document.publish`, `blob.write`.
- `component`: `document-publisher`, `primary-store`, `archive-store`.
- `outcome`: `success`, `failure`.
- `error.type`: a normalized set of error categories such as `timeout`, `unavailable`, `invalid-input`.

**Do not use high-cardinality values as metric labels:**

- Document ID, user ID, request ID, or trace ID.
- File names, object keys, full URLs, or query strings.
- Raw exception messages, free-form error strings, or stack traces.
- Tenant names, emails, or personal data if counts can grow large.

Values needed for per-item investigation can appear in controlled logs or trace attributes according to data policy. Do not copy them into metric labels.

If backends must be distinguished, use a logical role from a bounded set such as `primary-store` or `archive-store`. Do not use class names, arbitrary bucket names, or concrete endpoints. This keeps dashboards stable when swapping ConcreteImplementors.

## 8. Propagating Trace Context Across Bridge

A trace typically contains multiple sequential or nested spans. When the Abstraction calls the Implementor synchronously on the same thread, tracing SDKs can usually pick up the current context and create child spans automatically. When calls cross an executor, message queue, or another process, context must be propagated via the library's propagation mechanism.

Principles:

1. Create a business span at a meaningful request or Abstraction boundary.
2. When calling the Implementor, create a child span for the technical operation if helpful for diagnosis.
3. Use OpenTelemetry's or the tracing platform's context propagation when crossing threads or protocols.
4. Close spans in `finally` or `try-with-resources`, even if the operation throws.
5. Do not generate a new trace ID in every class and do not pass trace IDs manually through every method signature.

With asynchronous processing, capture context at task submission and restore context during execution. Otherwise, logs or spans inside workers lose their link to the original request.

Not every internal call needs its own span. Create spans for operationally meaningful steps that should be measured or diagnosed independently. Too many tiny spans make traces hard to read and add overhead.

## 9. Avoiding Sensitive Data Leaks Through Telemetry

Logs and traces are often sent to centralized systems accessible by multiple teams. Therefore, telemetry must follow the same data classification rules as APIs and storage.

Avoid recording:

- Access tokens, API keys, passwords, cookies, or connection strings.
- Document content, request bodies, or response bodies unless explicitly required and protected.
- Personal data such as emails, phone numbers, addresses, or identifying info.
- URLs with query strings containing credentials or user data.
- Verbatim exception messages if they may contain sensitive data.

Prefer logging a non-sensitive correlation ID, operation type, status, and normalized error code. If linking to a business record is required, use an ID allowed by logging policy; do not put that ID into metric labels.

For specific backends, record only what is needed to troubleshoot. For example, translate SDK errors into `StorageUnavailableException` or `StorageTimeoutException`, keep the original cause in the internal exception, and control what data gets serialized to logs.

## 10. Ensuring Telemetry Never Breaks Business Logic

Observability is a supporting component. If a collector is temporarily unavailable, publishing documents or storing data should continue according to application policy. An error recording a metric should never fail a business operation.

The `OperationTelemetry.noop()` factory method was declared in the interface earlier. The no-op scope performs no work yet lets the Abstraction use the same try-with-resources flow:

~~~java
import java.util.Objects;

final class SafeOperationTelemetry implements OperationTelemetry {
    private final OperationTelemetry delegate;

    SafeOperationTelemetry(OperationTelemetry delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public OperationScope start(String operation, String component) {
        try {
            OperationScope scope = Objects.requireNonNull(
                    delegate.start(operation, component),
                    "telemetry scope"
            );
            return new SafeScope(scope);
        } catch (RuntimeException telemetryFailure) {
            return NoopOperationScope.INSTANCE;
        }
    }

    private static final class SafeScope implements OperationScope {
        private final OperationScope delegate;

        private SafeScope(OperationScope delegate) {
            this.delegate = delegate;
        }

        @Override
        public void success() {
            safely(delegate::success);
        }

        @Override
        public void failure(Throwable cause) {
            safely(() -> delegate.failure(cause));
        }

        @Override
        public void close() {
            safely(delegate::close);
        }

        private static void safely(Runnable action) {
            try {
                action.run();
            } catch (RuntimeException telemetryFailure) {
                // Do not let telemetry errors change business outcomes.
                // If alerting is needed, use an independent emergency channel.
            }
        }
    }
}

enum NoopOperationScope implements OperationScope {
    INSTANCE;

    @Override
    public void success() {
    }

    @Override
    public void failure(Throwable cause) {
    }

    @Override
    public void close() {
    }
}
~~~

In production, wrap the real adapter in a fail-safe wrapper. If `start`, `success`, `failure`, or `close` on the adapter throws a `RuntimeException`, the wrapper falls back to no-op behavior and sends an alert through an independent emergency channel if available. Do not have the wrapper log back into the failing adapter itself, as that can create an error loop.

Another key rule is preserving business errors. If `BlobStore.write()` throws `IOException`, the Abstraction records the failure and rethrows that exact exception. Never replace the original error with a telemetry exception and never return a fake success just because the metric was recorded.

## 11. Avoiding Duplicate Logs and Miscounting Operations

If the Abstraction, decorator, and ConcreteImplementor all log the same error message, a single failure produces duplicate log entries and confuses counts. Separate purposes clearly:

- The Abstraction logs the business outcome: `document.publish` failed.
- The Decorator logs the underlying operation outcome: `blob.write` failed.
- The ConcreteImplementor logs additional technical details only when needed, such as a filtered SDK error code.

For counters, decide explicitly what each layer measures. `document.publish.failure` counts failed publications; `blob.write.failure` counts failed backend writes. Do not sum both counters into one total error count when they describe the same failure at two levels.

Retries must also be represented clearly. If one `document.publish` operation attempts to write three times, there can be one business span with three `blob.write` child spans, or a clearly defined retry span structure. Do not blindly increment success/failure counters at every layer without defining the counting unit.

## 12. Testing Observability Without Depending on a Real Backend

You can use a fake telemetry implementation to test that the Abstraction emits the right events without starting a collector, metrics database, or tracing backend.

~~~java
import java.util.ArrayList;
import java.util.List;

final class RecordingTelemetry implements OperationTelemetry {
    private final List<String> events = new ArrayList<>();

    @Override
    public OperationScope start(String operation, String component) {
        events.add("start:" + operation + ":" + component);
        return new OperationScope() {
            @Override
            public void success() {
                events.add("success:" + operation);
            }

            @Override
            public void failure(Throwable cause) {
                events.add("failure:" + operation + ":"
                        + cause.getClass().getSimpleName());
            }

            @Override
            public void close() {
                events.add("close:" + operation);
            }
        };
    }

    List<String> events() {
        return List.copyOf(events);
    }
}
~~~

Useful tests:

- On successful publication, start and success-completion events are emitted.
- When the backend throws an error, the scope is marked failed, closed, and the original exception propagates to the caller.
- When replacing `MemoryBlobStore` with `FileBlobStore`, business event names remain unchanged.
- When wrapping the backend with `ObservedBlobStore`, the technical `blob.write` event is emitted as well.
- No document IDs, document contents, or credentials appear in metric labels.
- If the telemetry adapter fails, business operations still follow the fail-safe policy.

Besides unit tests, write integration tests for telemetry adapters to verify spans are closed, metrics are exported, and logs are structured properly. Those tests belong to the specific adapter; do not force Abstraction or ConcreteImplementor classes to depend on the observability SDK.

## 13. Safe Implementation Checklist

Before instrumenting a Bridge, verify:

1. Events at the Abstraction describe business actions and contain no specific backend names.
2. Events at the Implementor describe underlying operations with stable names.
3. Loggers, meter registries, and tracers are kept behind a telemetry adapter.
4. Metric labels use a finite set of values; no IDs, dynamic URLs, or free-form error text.
5. Trace context is propagated via the platform's propagation mechanism, not by adding trace IDs to every API.
6. Spans and scopes are closed even when operations fail.
7. Original exceptions are preserved; telemetry failures never replace business errors.
8. Logging is structured, applies redaction, and never logs secrets or sensitive data.
9. Retries and multiple instrumentation layers do not double-count metrics.
10. A no-op or fail-safe adapter exists so the application continues operating when observability fails.
11. Unit tests cover Bridge boundaries and integration tests cover telemetry adapters.
12. Swapping a ConcreteImplementor does not force the Abstraction or client to learn new SDK/backend names.

When logging, metrics, and tracing are placed at the right boundaries, Bridge preserves two independent dimensions of variation. The Abstraction emits stable semantic signals; the Implementor and decorators record technical operations; telemetry adapters forward those signals to operational tools. As a result, teams can investigate latency and errors across multiple backends without leaking technology details into business contracts.
