# Placing Caching and Batching Where Contract Semantics Stay Intact

Bridge separates the abstraction from the implementor, yet it does not dictate where every performance optimization belongs. Caching and batching are only beneficial when they preserve the semantics callers expect. Placing a cache on the wrong boundary can return stale data or leak data across tenants; placing batching on the wrong boundary can alter ordering, error reporting, or atomicity.

A practical rule is to place an optimization in the layer that understands the data and contract being optimized. The abstraction understands business semantics; the implementor understands protocols, formats, and backend capabilities. A business-result cache may belong with the abstraction, whereas a formatted-output cache typically belongs with the implementor or a decorator around the implementor. Batching can start from a business API, yet only the implementor knows how to group calls to take advantage of a backend's bulk endpoint.

## Two Bridge Dimensions in the Report-Export Example

Suppose an application has sales and inventory reports that can be exported as CSV or JSON:

| Dimension | Bridge role | Example |
|---|---|---|
| Business content | Abstraction / Refined Abstraction | **Report**, **SalesReport**, **InventoryReport** |
| Export mechanism | Implementor / Concrete Implementor | **Exporter**, **CsvExporter**, **JsonExporter** |

**Report** determines which business data is produced. **Exporter** determines how that data is formatted or sent to a backend. Both dimensions can evolve independently.

~~~mermaid
classDiagram
    class Report {
        -Exporter exporter
        +export() String
        #createData() ReportData
    }
    class SalesReport
    class InventoryReport
    class Exporter {
        <<interface>>
        +export(data) String
        +exportBatch(data) List
    }
    class CsvExporter
    class JsonExporter
    class CachingExporter {
        -Exporter delegate
    }
    Report <|-- SalesReport
    Report <|-- InventoryReport
    Report o--> Exporter : composition
    Exporter <|.. CsvExporter
    Exporter <|.. JsonExporter
    Exporter <|.. CachingExporter
    CachingExporter o--> Exporter : decorates
~~~

The caching decorator and batch method do not alter the two Bridge dimensions. They add policy around the implementor contract.

## Identifying What Kind of Result the Cache Stores

Before introducing a cache, distinguish at least two kinds of data:

- **Business data:** query or aggregation results produced by **Report**. If this data is identical regardless of CSV or JSON formatting, caching can live in the query or abstraction layer.
- **Rendered output:** CSV strings, JSON strings, or specific artifacts. If formatting or backend calls are expensive, caching can sit around **Exporter**, which knows the format and backend version.

Do not share a single cache for both kinds of results when their lifecycles or keys differ. For example, cached **ReportData** can be reused when a user switches from CSV to JSON; a cached CSV string cannot be returned for a JSON request.

A caching decision needs to answer:

1. Is the output deterministic from known inputs?
2. Which inputs change the result?
3. When source data changes, how is the cache invalidated?
4. Do tenant, user, permissions, locale, or timezone affect the output?
5. Is the operation a side effect such as sending an email, writing a file, or charging a fee?

Caching fits repeatable computations that return the same result for the same inputs. Do not cache a side-effecting operation like sending a notification or recording a transaction merely because calls share arguments; returning a cached result is not equivalent to executing the side effect again.

## Placing Caching at the Abstraction When Caching Business Data

If multiple exporters share the same report dataset, caching at the business-data layer reuses the result before formatting. For example:

~~~java
abstract class Report {
    private final ReportDataRepository repository;

    protected Report(ReportDataRepository repository) {
        this.repository = repository;
    }

    protected final ReportData loadData(ReportQuery query) {
        return repository.load(query);
    }

    public abstract String export();
}
~~~

A **CachingReportDataRepository** can wrap the repository and cache by query key, tenant, permission scope, and data revision. **Report** does not need to know whether the cache uses LRU, TTL, or a distributed cache.

Place caching here when results are reused independently of output format. Do not cache CSV strings inside the data repository, because doing so forces the repository to know about backends and formats, leaking implementor responsibilities into the data abstraction.

## Placing Caching Around the Implementor When Caching Formatted Output

If rendering is expensive and output depends on the exporter, you can wrap the implementor with **CachingExporter**. First, the data model should be immutable and carry enough information to identify the content revision:

~~~java
import java.util.List;
import java.util.Objects;

record ReportData(
        String tenantId,
        String reportId,
        long revision,
        String locale,
        String title,
        List<String> columns,
        List<List<String>> rows) {

    ReportData {
        tenantId = Objects.requireNonNull(tenantId);
        reportId = Objects.requireNonNull(reportId);
        locale = Objects.requireNonNull(locale);
        title = Objects.requireNonNull(title);
        columns = List.copyOf(columns);
        rows = rows.stream().map(List::copyOf).toList();
    }
}
~~~

The exporter contract exposes a stable namespace for the format and rendering version. The default batch method preserves order and calls per-item export:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

interface Exporter {
    // Example: "json-v2" or "csv-v1"; must change whenever output semantics change.
    String cacheNamespace();

    String export(ReportData data);

    default List<String> exportBatch(List<ReportData> batch) {
        List<ReportData> input = List.copyOf(batch);
        List<String> output = new ArrayList<>(input.size());
        for (ReportData item : input) {
            output.add(Objects.requireNonNull(export(item)));
        }
        return List.copyOf(output);
    }
}
~~~

The cache key must include every factor that changes the output. In this example, the cache is bound to a specific exporter and the key includes tenant, report id, revision, locale, and namespace:

~~~java
record ExportCacheKey(
        String tenantId,
        String reportId,
        long revision,
        String locale,
        String exporterNamespace) {
}
~~~

The following decorator caches results for an exporter:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class CachingExporter implements Exporter {
    private final Exporter delegate;
    private final ConcurrentMap<ExportCacheKey, String> cache =
            new ConcurrentHashMap<>();

    CachingExporter(Exporter delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    public String cacheNamespace() {
        return delegate.cacheNamespace();
    }

    private ExportCacheKey key(ReportData data) {
        return new ExportCacheKey(
                data.tenantId(),
                data.reportId(),
                data.revision(),
                data.locale(),
                delegate.cacheNamespace());
    }

    @Override
    public String export(ReportData data) {
        ExportCacheKey key = key(data);
        return cache.computeIfAbsent(
                key,
                ignored -> Objects.requireNonNull(delegate.export(data)));
    }

    @Override
    public List<String> exportBatch(List<ReportData> batch) {
        List<ReportData> input = List.copyOf(batch);
        Map<ExportCacheKey, ReportData> misses = new LinkedHashMap<>();

        for (ReportData item : input) {
            ExportCacheKey key = key(item);
            if (!cache.containsKey(key)) {
                misses.putIfAbsent(key, item);
            }
        }

        if (!misses.isEmpty()) {
            List<ReportData> missingData =
                    new ArrayList<>(misses.values());
            List<String> rendered = delegate.exportBatch(missingData);
            if (rendered.size() != missingData.size()) {
                throw new IllegalStateException(
                        "Exporter must return one result per input item");
            }

            int index = 0;
            for (ExportCacheKey key : misses.keySet()) {
                cache.putIfAbsent(
                        key, Objects.requireNonNull(rendered.get(index++)));
            }
        }

        List<String> output = new ArrayList<>(input.size());
        for (ReportData item : input) {
            String value = cache.get(key(item));
            if (value == null) {
                throw new IllegalStateException(
                        "Missing cache value after batch export");
            }
            output.add(value);
        }
        return List.copyOf(output);
    }
}
~~~

**CachingExporter** preserves the **Exporter** interface, so **Report** does not need to know whether it uses a raw exporter or a wrapped one. In batch mode, the decorator sends only cache misses down to the delegate, then reconstructs the output in exact input order. If the same key appears multiple times in a batch, only one item goes to the delegate and the result is reused for the corresponding positions.

This code focuses on cache and batch semantics; it does not yet include capacity bounds or TTL. **ConcurrentHashMap** does not automatically evict old entries, so real applications need eviction policies, TTL, or an external cache like Caffeine. On the batch path, two threads could see the same cache miss and compute the same key simultaneously; if that cost is significant, add single-flight coordination or per-key synchronization.

## Cache Keys Must Reflect Output Semantics

A key missing even one field can return incorrect data:

| Field omitted from key | Risk |
|---|---|
| **tenantId** | One tenant's data may be served to another tenant. |
| **reportId** | Two different reports may collide on the same key. |
| **revision** or content version | Data changes while stale output continues to be served. |
| **locale** or timezone | Numbers, dates, and labels may be formatted incorrectly. |
| Exporter namespace/version | CSV/JSON output or a different format version may be served by mistake. |
| Permissions or data scope | Results may contain data the user is not authorized to see. |

If output depends on filters, report parameters, feature flags, or display settings, those factors must also be part of the key. Another option is combining them into a stable content fingerprint. Do not use an object's **toString()** as a cache key if that format is not stably defined.

The revision must increment whenever any data or attribute affecting output changes. If that cannot be guaranteed, use a content hash or active invalidation. A cache without a clear freshness policy turns consistency bugs into hard-to-diagnose failures.

## Placing Batching in the Implementor When the Backend Has Bulk Operations

Batching pays off when the backend can process multiple items in one request, reducing round trips, handshake costs, or protocol overhead. The **Exporter** interface provides **exportBatch**; its default implementation calls item by item, while implementors can override it to use a bulk API.

Example of a remote JSON backend:

~~~java
import java.util.List;
import java.util.Objects;

interface BulkJsonApi {
    // Contract: one result per input item, preserving order.
    List<String> exportAll(List<ReportData> data);
}

final class RemoteJsonExporter implements Exporter {
    private final BulkJsonApi api;

    RemoteJsonExporter(BulkJsonApi api) {
        this.api = Objects.requireNonNull(api);
    }

    @Override
    public String cacheNamespace() {
        return "remote-json-v2";
    }

    @Override
    public String export(ReportData data) {
        return exportBatch(List.of(data)).get(0);
    }

    @Override
    public List<String> exportBatch(List<ReportData> batch) {
        List<ReportData> input = List.copyOf(batch);
        if (input.isEmpty()) {
            return List.of();
        }

        List<String> result = api.exportAll(input);
        if (result.size() != input.size()) {
            throw new IllegalStateException(
                    "Bulk API returned a different number of results");
        }
        return List.copyOf(result);
    }
}
~~~

The implementor knows the bulk endpoint and sends the entire list in a single call. The abstraction only needs to know the **exportBatch** contract and does not need to know whether the backend uses HTTP, RPC, or a specific SDK.

The batch contract in this example requires:

- Result count equals input item count.
- The result at index **i** corresponds to the input at index **i**.
- Elements are never silently dropped.
- If an item fails, the backend must report failure according to the published policy; this example fails the entire batch.

If a bulk API can return per-item results, do not force it into an all-or-nothing contract by discarding errors. Define an explicit result type such as **BatchItemResult** containing the id and either output or error per item. Callers can then handle partial failures properly.

If the backend returns results out of order, the implementor must match them by a stable id and restore input order. Do not rely on response order unless the protocol guarantees it.

## Grouping Data in the Business Layer, Optimizing Requests in the Implementor

The abstraction or application service can decide **which reports belong to the same business batch**. The implementor decides **how to send that batch efficiently to the backend**. Those are two distinct responsibilities.

For example, a batch job receives data already produced by multiple refined abstractions:

~~~java
import java.util.List;
import java.util.Objects;

final class ReportBatchJob {
    private final Exporter exporter;
    private final List<ReportData> reports;

    ReportBatchJob(Exporter exporter, List<ReportData> reports) {
        this.exporter = Objects.requireNonNull(exporter);
        this.reports = List.copyOf(reports);
    }

    List<String> run() {
        return exporter.exportBatch(reports);
    }
}
~~~

The composition root chooses the exporter, creates data from the report types, and passes it into the batch job:

~~~java
Exporter exporter = new CachingExporter(
        new RemoteJsonExporter(bulkJsonApi));

List<ReportData> data = List.of(
        salesReport.createData(),
        inventoryReport.createData());

ReportBatchJob job = new ReportBatchJob(exporter, data);
List<String> output = job.run();
~~~

The application service decides which set of reports belongs to a single request. **CachingExporter** eliminates cache hits, and **RemoteJsonExporter** packs cache misses into a bulk request. **Report** does not need protocol logic or knowledge of a provider's optimal batch size.

In larger systems, a batch job also needs batch-size limits, timeouts, backpressure, and partial-failure handling. Do not accumulate all data into an unbounded list solely to reduce request count.

## How Can Caching and Batching Compose in Order?

With **CachingExporter** wrapping **RemoteJsonExporter**, the processing order is:

1. Receive the data list and create an immutable snapshot.
2. Look up cache hits for each key.
3. Collect cache misses, deduplicating keys within the batch.
4. Send misses down to **RemoteJsonExporter.exportBatch**.
5. Validate result count and order against the contract.
6. Store successful results in the cache.
7. Return results in the exact order and count of the original input.

~~~mermaid
sequenceDiagram
    participant C as ReportBatchJob
    participant K as CachingExporter
    participant R as RemoteJsonExporter
    participant A as BulkJsonApi
    C->>K: exportBatch(reports)
    K->>K: look up cache and collect misses
    K->>R: exportBatch(cache misses)
    R->>A: exportAll(misses)
    A-->>R: ordered outputs
    R-->>K: outputs
    K->>K: store successful results
    K-->>C: outputs in input order
~~~

If a cache sits outside a batch exporter, it can cache the entire batch result, though the key must then accurately represent the entire list, its order, and every affecting context. Per-item caching is usually more flexible when batches contain repeated items or when only part of a batch changes.

## When Caching or Batching Is Placed on the Wrong Boundary

| Misplacement | Consequence | Fix |
|---|---|---|
| Caching CSV output in the **Report** abstraction | Switching to JSON may still return a CSV string. | Cache business data in the abstraction or cache output within the corresponding exporter namespace. |
| Caching solely by report id | Returns stale data when revision, tenant, or locale changes. | Include every output-affecting factor in the cache key. |
| Caching a side-effecting operation | Returns an old result without performing the new side effect. | Cache only repeatable transformations; use dedicated idempotency for commands. |
| Batching inside the report class with a loop calling single export | Does not reduce round trips when the backend has a bulk API. | Define a batch contract and override it in concrete implementors. |
| Backend arbitrarily groups unrelated business items | Loses business boundaries and complicates permissions and error handling. | Let the application service choose which items belong to the same batch. |
| Failing to preserve order or id mapping | Output may be matched to the wrong report. | Require stable ordering or re-correlate by id. |
| Swallowing partial errors and returning a shorter list | Callers cannot tell which items failed. | Choose all-or-nothing failure or a per-item result type with id and error. |
| Unbounded batches | Increases memory, latency, and timeout risk. | Use chunk sizes, deadlines, backpressure, and payload limits. |

## Performance Trade-offs to Measure

Caching and batching carry their own costs. Do not add them simply because call counts look high:

- **Caching:** reduces computation or round trips, but consumes memory, requires invalidation, and can return stale data if keys omit context.
- **Batching:** lowers per-item overhead, but can increase first-item latency due to waiting to fill a batch; one failure can impact multiple items.
- **Decorator:** makes toggling caching around an implementor easy, but adds an extra call layer and requires measuring contention, eviction, and behavior when the delegate fails.
- **Batch API:** enriches the contract; every implementor needs a fallback or a clear definition of supported batch capabilities.

Measure at least: cache hit ratio, cache miss latency, eviction rate, items per batch, request count, batch latency, p95/p99 latency, per-item errors, and payload sizes. Compare before and after on production-like data rather than inferring effectiveness from lines of code or call counts in a small example.

## Testing Cache and Batch Contracts

A fake exporter lets you verify that the cache invokes the delegate only once for the same key:

~~~java
import java.util.List;

final class CountingExporter implements Exporter {
    int singleCalls;
    int batchCalls;

    @Override
    public String cacheNamespace() {
        return "counting-v1";
    }

    @Override
    public String export(ReportData data) {
        singleCalls++;
        return "output:" + data.reportId() + ":" + data.revision();
    }

    @Override
    public List<String> exportBatch(List<ReportData> batch) {
        batchCalls++;
        return batch.stream().map(this::export).toList();
    }
}
~~~

JUnit tests verifying caching and order preservation:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class ExportPerformanceContractTest {
    private ReportData report(String id, long revision) {
        return new ReportData(
                "tenant-a", id, revision, "vi-VN",
                "Report " + id,
                List.of("Value"),
                List.of(List.of("42")));
    }

    @Test
    void cacheHitDoesNotCallExporterAgain() {
        CountingExporter delegate = new CountingExporter();
        CachingExporter cached = new CachingExporter(delegate);
        ReportData data = report("sales", 1);

        String first = cached.export(data);
        String second = cached.export(data);

        assertEquals(first, second);
        assertEquals(1, delegate.singleCalls);
    }

    @Test
    void newRevisionCreatesNewCacheEntry() {
        CountingExporter delegate = new CountingExporter();
        CachingExporter cached = new CachingExporter(delegate);

        cached.export(report("sales", 1));
        cached.export(report("sales", 2));

        assertEquals(2, delegate.singleCalls);
    }

    @Test
    void batchReturnsResultsInExactInputOrder() {
        CountingExporter delegate = new CountingExporter();
        CachingExporter cached = new CachingExporter(delegate);

        List<String> output = cached.exportBatch(List.of(
                report("sales", 1),
                report("inventory", 1)));

        assertEquals(
                List.of("output:sales:1", "output:inventory:1"),
                output);
    }

    @Test
    void cacheKeyIncludesTenantAndLocale() {
        CountingExporter delegate = new CountingExporter();
        CachingExporter cached = new CachingExporter(delegate);

        ReportData vi = report("sales", 1);
        ReportData otherTenant = new ReportData(
                "tenant-b", "sales", 1, "vi-VN",
                "Report sales", List.of("Value"), List.of(List.of("42")));
        ReportData english = new ReportData(
                "tenant-a", "sales", 1, "en-US",
                "Report sales", List.of("Value"), List.of(List.of("42")));

        cached.export(vi);
        cached.export(otherTenant);
        cached.export(english);

        assertEquals(3, delegate.singleCalls);
    }
}
~~~

Beyond these tests, verify delegate batches returning the wrong count, mid-batch failures, duplicate keys, cache eviction, and concurrent access. If the system uses partial failures, tests must verify each item's id and status rather than checking list size alone.

## Checklist for Choosing the Right Place for Caching and Batching

Before introducing optimizations into Bridge, confirm:

1. Is the cached result business data or implementor output?
2. Does the cache key include tenant, id, revision, locale, and every output-affecting context?
3. Are there invalidation, TTL, and capacity-bound policies?
4. Is the operation pure or sufficiently idempotent to cache safely?
5. Is the batch formed around a clear business unit?
6. Does the implementor have a genuine bulk API to reduce round trips?
7. Does the batch contract preserve count, order, id mapping, and error semantics?
8. Are partial failures explicitly represented or defined as all-or-nothing?
9. Does the cache decorator preserve the implementor interface for substitutability?
10. Are metrics sufficient to prove the optimization improves latency, throughput, and cost?

Bridge decouples the abstraction from execution. Caching should live at the boundary that fully understands the result's data and context; batching should be executed in the implementor when the backend supports bulk operations, while the application service defines which tasks belong in the same batch. When contracts preserve ordering, keys, errors, and side effects, performance optimizations will not alter business meaning.