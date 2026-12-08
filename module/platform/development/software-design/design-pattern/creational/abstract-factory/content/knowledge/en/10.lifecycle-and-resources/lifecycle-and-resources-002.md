# Determining Ownership and Where Resources Must Be Closed

## 1. The Lifecycle Problem in Abstract Factory

**Abstract Factory** allows a client to create products belonging to the same family without depending on concrete implementation classes. For example, `LocalExportFactory` creates a pair of `LocalReportWriter` and `LocalAssetStore` to export reports to disk; `CloudExportFactory` creates `CloudReportWriter` and `CloudAssetStore` to export reports to a cloud service.

Products can hold **resources that must be released**: file handles, streams, network connections, transactions, sessions, or a connection lease borrowed from a pool. Abstract Factory resolves *which products are created*, but **does not automatically decide who is allowed to close those resources**.

Without a clear ownership contract, clients can:

- Forget to close a stream returned by the factory, causing file or connection leaks.
- Close a connection pool actively used by other products, causing runtime failures.
- Close the same resource twice because both the factory and the client assume they are the owner.
- Close products in the wrong order, preventing another product from finalizing or flushing buffered data.
- Let the factory partially create multiple products before throwing an exception, leaving previously opened resources unreleased.

This lesson belongs to the **Lifecycle and Resources** chapter, focusing on how to **determine ownership and where responsibility for closing resources lies** when implementing Abstract Factory: writing clear contracts, placing close operations in the right scope, handling error paths, and making those rules testable.

## 2. Distinguishing Creation, Usage, and Ownership

Three concepts are easily confused:

| Concept | Corresponding question | Example |
| --- | --- | --- |
| **Creator** | Who allocates or opens the resource? | `CloudExportFactory` opens a `CloudReportWriter` |
| **Consumer/borrower** | Who invokes methods on the resource? | `ReportExporter` calls `writer.write(...)` |
| **Owner** | Who decides when to release and is responsible for closing? | The `export()` method owns the received writer and closes it once export finishes |

**The creator is not necessarily the owner after returning.** A factory can *transfer ownership* to the caller via `openWriter()`. Conversely, a factory injected with a shared connection only *borrows* that connection; creating multiple product wrappers does not grant the factory permission to close the underlying connection itself.

Terms that should appear in the API contract:

- **Owned:** The recipient is responsible for calling `close()` when no longer needed.
- **Borrowed:** The recipient may only use it within the agreed timeframe; it must not close the underlying resource.
- **Shared:** Used concurrently/across multiple parties; requires a higher-level owner or a lifecycle management mechanism such as a pool, lease, or reference counting.
- **Transferred:** The right to close is explicitly handed from giver to recipient; the giver must not continue closing the same resource.

Do not infer “wherever `new` appears, that place must always call `close`”: for resources returned to a caller, the **transfer contract** decides responsibility.

### 2.1. Closing a Lease Differs from Closing the Underlying Resource

Suppose a product uses a connection obtained from a pool:

- `ReportWriter.close()` returns the **lease** to the pool and releases the writer's own buffers.
- `CloudPool.close()` closes the **pool** and the physical connections belonging to it.
- Closing a writer **does not mean** closing the entire pool; closing the pool while writers are still in use is a lifecycle violation.

In another library, `close()` on a handle may terminate the physical connection. Always read the library's contract to know **which object** `close()` releases, rather than guessing from the method name.

## 3. Mapping Ownership by Scope

For the report-export application, there are three primary scopes:

1. **Application scope:** The application initializer (composition root/bootstrap) owns the `CloudPool` used throughout the application's lifetime.
2. **Operation scope:** Each call to `ReportExporter.export()` owns the `AssetStore` and `ReportWriter` product handles returned by the factory.
3. **Borrowed dependency:** `CloudExportFactory` borrows the pool; `ReportExporter` borrows the factory. Neither closes the pool or the factory itself.

~~~mermaid
flowchart TB
    Root["Bootstrap / composition root"] -->|"owns and closes at shutdown"| Pool["Shared CloudPool"]
    Root -->|"creates and injects"| Factory["CloudExportFactory"]
    Factory -.->|"borrows pool only"| Pool
    Client["ReportExporter.export()"] -.->|"borrows factory"| Factory
    Client -->|"owns and closes after export"| Assets["CloudAssetStore (handle)"]
    Client -->|"owns and closes after export"| Writer["CloudReportWriter (handle)"]
    Factory -.->|"creates same-family product"| Assets
    Factory -.->|"creates same-family product"| Writer
    Assets -.->|"borrows lease from"| Pool
    Writer -.->|"borrows lease from"| Pool
~~~

**Core rule:** Every resource needs **one owner with the right to close it** at any given time. Multiple objects may use it, but closing must be coordinated by the lifecycle contract. The owner of a wrapper or lease may differ from the owner of the underlying physical resource.

### 3.1. Responsibility Table for Closing Locations

| Resource | Who creates/issues | Owner during use | Where closed | When closed |
| --- | --- | --- | --- | --- |
| `AssetStore` for one export | Concrete factory | `export()` scope | `try-with-resources` inside `export()` | After completion or on error |
| `ReportWriter` for one export | Concrete factory | `export()` scope | `try-with-resources` inside `export()` | Before `AssetStore` if the writer still needs assets during finalization |
| Connection lease used by writer | Pool issued via factory/product | Writer holding the lease | `ReportWriter.close()` per product contract | When the writer finishes |
| Shared `CloudPool` | Bootstrap | Bootstrap | `try-with-resources`/shutdown hook in bootstrap | After all work using the pool finishes |
| `CloudExportFactory` merely borrowing pool | Bootstrap | Bootstrap manages reference | No separate close action if factory owns no resource | Ceases use when bootstrap stops |
| Factory that **creates and owns** the pool | Concrete factory | Factory | `OwnedCloudExportFactory.close()` | After all dependent products/sessions have closed |

The last two rows represent **two alternative designs**; a single consistent contract must be chosen across the system, avoiding situations where both bootstrap and factory believe they own the pool at the same time.

## 4. Designing Product and Factory Contracts

The Java example below uses two product families: **Local** and **Cloud**. Each family consists of `AssetStore` (stores images) and `ReportWriter` (writes reports referencing images). An image reference from Local might be a file path; from Cloud it might be a URI. Mixing a Local store with a Cloud writer could produce a report containing invalid references.

Define the abstract products and abstract factory:

~~~java
import java.io.IOException;

interface AssetStore extends AutoCloseable {
    // Opened by the factory; handle ownership is transferred to the caller.
    String save(String name, byte[] bytes) throws IOException;

    @Override
    void close() throws IOException;
}

interface ReportWriter extends AutoCloseable {
    // The writer must understand references created by the same-family AssetStore.
    void write(String text, String assetRef) throws IOException;

    @Override
    void close() throws IOException;
}

interface ExportFactory {
    // Each call returns a new handle; the caller must close().
    AssetStore openAssets() throws IOException;
    ReportWriter openWriter() throws IOException;
}

record ExportPayload(String text, byte[] logoBytes) {}
~~~

These interfaces **do not force the factory to extend `AutoCloseable`**. Why? Closing the factory only makes sense if the factory itself owns resources or a managed scope that must be released. A factory that merely borrows a pool owned by bootstrap may have nothing to close.

The contract must state explicitly beyond data types:

- Both `open...()` methods transfer **handle** ownership to the caller.
- `AssetStore` and `ReportWriter` from the same factory must be compatible.
- `close()` on a product releases resources **belonging to the product**; it does not automatically close a pool borrowed from elsewhere.
- After closing a handle, do not continue using it; if the API requires safe repeated closes, specify and test that separately. `AutoCloseable` does not guarantee all implementations are idempotent.
- The lifetime of the factory or pool must encompass all usages of products that depend on it.

## 5. Placing Close Operations at the Calling Method Level

`ReportExporter` receives the factory externally through its constructor. It neither creates nor owns the factory; on each `export` call, it **receives ownership** of two new product handles.

~~~java
import java.io.IOException;
import java.util.Objects;

final class ReportExporter {
    private final ExportFactory factory; // borrowed dependency

    ReportExporter(ExportFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    void export(ExportPayload payload) throws IOException {
        // AssetStore is opened first so it outlives ReportWriter.
        try (AssetStore assets = factory.openAssets();
             ReportWriter writer = factory.openWriter()) {

            String assetRef = assets.save("logo.png", payload.logoBytes());
            writer.write(payload.text(), assetRef);
        }
        // Java calls writer.close() first, then assets.close().
        // Both are still closed if the try block throws an exception.
    }
}
~~~

This establishes a clear **ownership boundary**: as soon as `openAssets()` succeeds, `assets` lies within the scope managed by `try-with-resources`. If `openWriter()` fails during creation, Java still closes the successfully initialized `assets`. If `write()` fails, Java still attempts to close both writer and assets.

**Closing order is the reverse of declaration order.** In this example `ReportWriter.close()` may need to flush the report and still require `AssetStore` to exist, so `assets` is declared before `writer` so that `writer` closes before `assets`. The proper order varies with actual dependencies; there is no universal rule to always close writer before store across all applications.

### 5.1. Where to Close a Shared Pool

Suppose bootstrap initializes the pool and passes it to the concrete factory:

~~~java
// Illustrative code at the composition root; Cloud* classes are adapters
// of a specific system, not built-in Java classes.
try (CloudPool pool = CloudPool.open(configuration)) {
    ExportFactory factory = new CloudExportFactory(pool);
    ReportExporter exporter = new ReportExporter(factory);

    exporter.export(payloadA);
    exporter.export(payloadB);
}
// The pool closes only after both exports have finished
// and their product handles have all been released.
~~~

`CloudExportFactory` and the products may hold a *borrowed reference* to the pool. `ReportExporter` itself does not call `pool.close()`, because the pool serves other exports.

If a concrete factory **creates its own pool**, one can define a resource-owning factory class that implements `AutoCloseable`. Then whoever creates the factory (e.g., bootstrap) must call `factory.close()` at shutdown. The contract must clarify whether the factory permits closing while products are still open: rejecting the close, waiting for operations to finish, or closing active sessions. Do not assume `factory.close()` will automatically track down and close every product ever returned.

## 6. Which Situations Require Whom to Close?

Before writing a new factory, answer these questions and document them in the API documentation:

| Question | Required design decision |
| --- | --- |
| Is the returned product a fresh handle or a shared singleton? | Fresh handles typically transfer closing responsibility to the caller; singletons need an owner in a higher scope |
| Does the product borrow an underlying resource? | The product's `close()` releases only its lease/own state, without closing the borrowed underlying resource |
| How many operations share the resource? | Use a long-lived owner for a shared pool and short scopes per operation |
| Which product still needs another product during finalization? | Order creation/closing to ensure the dependency stays alive long enough |
| Who handles errors when a product family is only partially created? | The side that partially opened a handle must clean up; the caller closes every handle already received successfully |
| Can tasks run asynchronously or concurrently? | The owner waits for tasks to finish or cancels and joins safely before closing |
| How are concrete factories swapped by configuration/theme/tenant? | Close operations/handles of the old family per contract before releasing the old family's dependencies |
| Who handles errors from `close()`? | Define logging, propagation, and inspection of suppressed exceptions; avoid masking the primary error |

A useful heuristic: **the owner usually aligns with the smallest usage scope where it is known for certain that the resource is no longer needed**. However, a shared pool has many consumers, so its owner usually resides in the bootstrap/application scope.

## 7. Error Paths and Proper Cleanup Responsibility

### 7.1. Factory Fails Mid-Way While Opening a Product

Suppose `CloudReportWriter` needs to open a temporary buffer file and acquire a connection lease. If opening the buffer file succeeds but acquiring the lease fails, `CloudExportFactory.openWriter()` **has not returned any writer to the caller**. The caller has no object through which to close the buffer file. The concrete factory must clean up intermediate resources itself before throwing the exception.

Example of product creation code with partial cleanup:

~~~java
ReportWriter openWriter() throws IOException {
    // TemporaryBuffer, FactoryLease, and CloudReportWriter are
    // illustrative adapters. The factory retains ownership until
    // the constructor returns successfully.
    TemporaryBuffer buffer = TemporaryBuffer.open();
    FactoryLease lease = null;

    try {
        lease = pool.borrowLease();
        // Contract: the constructor does not close arguments if it throws.
        // Only after successful construction does the writer own buffer and lease.
        return new CloudReportWriter(buffer, lease);
    } catch (IOException | RuntimeException cause) {
        if (lease != null) {
            try {
                lease.close();
            } catch (Exception closeError) {
                cause.addSuppressed(closeError);
            }
        }
        try {
            buffer.close();
        } catch (Exception closeError) {
            cause.addSuppressed(closeError);
        }
        throw cause;
    }
}
~~~

The snippet above cleans up **both buffer and lease** if the factory has not finished creating the writer, while preserving the original error if the close step also fails. It relies on the contract that the constructor takes ownership only upon **returning successfully**. If a specific library transfers ownership the moment the constructor is called, follow that convention and avoid closing a resource already taken over by the constructor.

A more auditable alternative is for the factory to hold resources in auto-closing scopes and then **transfer ownership after successful initialization** via a clearly defined intermediate object or transfer API. Under any approach, ensure a resource is closed by only one party after the handoff point.

### 7.2. Business-Logic Exceptions and Close Exceptions

With `try-with-resources`:

- If `writer.write()` throws an exception and `writer.close()` also fails, the exception from `write()` is preserved as the primary error; the close error appears in `getSuppressed()`.
- Java still attempts to close the remaining resources in reverse order, even if an earlier close failed.
- If the body does not fail but a close fails, the close exception can become the thrown exception.
- If a resource fails to initialize, only the resources **already initialized** are closed automatically by the scope.

Do not use an unchecked `finally { resource.close(); }` when multiple interdependent resources exist: an exception from close can hide the original root cause or prevent subsequent resources from being closed.

When logging errors, inspect both the primary exception and suppressed exceptions if cleanup failures matter. Never swallow every close error just to make the business flow look successful: some resources, such as writers, only finish flushing on `close()`.

### 7.3. Shared Resources and Asynchronous Operations

Example of exporting a report on another thread:

~~~java
// Do not close the pool right after submitting if the task is still running.
CompletableFuture<Void> task = CompletableFuture.runAsync(() -> {
    try {
        exporter.export(payload);
    } catch (IOException cause) {
        throw new CompletionException(cause);
    }
}, executor);

// The pool's ownership scope ends only after the task completes
// (or is cancelled and confirmed no longer using the resource).
task.join();
~~~

The snippet above illustrates **lifecycle ordering**; `CompletableFuture` and `CompletionException` must be imported from `java.util.concurrent`, and exceptions reported by `join()` must be handled if the operation fails. In a real system, track all active tasks and handle cancellation and executor shutdown per contract before closing shared dependencies.

If a product is not thread-safe, do not let multiple threads share a single product instance merely because they came from the same factory. A commonly safe pattern is sharing a **thread-safe pool** at application scope and creating **a separate handle per operation**.

## 8. Testing Ownership Instead of Testing Product Behavior Alone

For Abstract Factory, testing that `CloudFactory` creates the right `CloudReportWriter` is necessary but insufficient. You must verify that every exit path releases resources in the right scope and does not affect other products sharing a dependency.

### 8.1. Lifecycle Test Matrix

| ID | Scenario | Expected observation |
| --- | --- | --- |
| **OWN-01** | Successful export | Both Writer and AssetStore are closed exactly once |
| **OWN-02** | Fails to open writer after opening assets | Assets are still closed; no attempt to close an unreturned writer |
| **OWN-03** | `save()` or `write()` fails | Both opened product handles are closed; business error is still reported |
| **OWN-04** | `writer.close()` fails | Still attempts to close assets; close error is preserved/surfaced |
| **OWN-05** | Two exports sharing a pool | Closing products of the first does not close the pool or break the next export |
| **OWN-06** | Factory returns two same-family products | Both operate with valid asset references without mixing Local/Cloud |
| **OWN-07** | Switching from Cloud to Local | Cloud handles/sessions finish before releasing dependent Cloud resources |
| **OWN-08** | Product initialization fails mid-way | Factory cleans up all internal resources not yet transferred |
| **OWN-09** | Async task active during shutdown | Shared dependency is not closed while task is still using it |

### 8.2. Testing Closing Order with a Fake Factory

The example below uses the interfaces and `ReportExporter` from earlier sections. The fixture records actions to verify **each resource is opened, used, and closed in the exact order** without needing a real Cloud connection.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ResourceOwnershipTest {
    static class RecordingFactory implements ExportFactory {
        final List<String> events;
        final boolean failOpeningWriter;

        RecordingFactory(List<String> events, boolean failOpeningWriter) {
            this.events = events;
            this.failOpeningWriter = failOpeningWriter;
        }

        @Override
        public AssetStore openAssets() {
            events.add("open-assets");
            return new AssetStore() {
                @Override
                public String save(String name, byte[] bytes) {
                    events.add("save");
                    return "asset://logo";
                }

                @Override
                public void close() {
                    events.add("close-assets");
                }
            };
        }

        @Override
        public ReportWriter openWriter() throws IOException {
            events.add("open-writer");

            if (failOpeningWriter) {
                throw new IOException("cannot open writer");
            }

            return new ReportWriter() {
                @Override
                public void write(String text, String assetRef) {
                    events.add("write");
                }

                @Override
                public void close() {
                    events.add("close-writer");
                }
            };
        }
    }

    @Test
    void success_closes_writer_before_assets() throws IOException {
        List<String> events = new ArrayList<>();
        var exporter = new ReportExporter(
            new RecordingFactory(events, false)
        );

        exporter.export(new ExportPayload("Report", new byte[] {1}));

        assertEquals(List.of(
            "open-assets",
            "open-writer",
            "save",
            "write",
            "close-writer",
            "close-assets"
        ), events);
    }

    @Test
    void opening_writer_failure_still_closes_assets() {
        List<String> events = new ArrayList<>();
        var exporter = new ReportExporter(
            new RecordingFactory(events, true)
        );

        IOException failure = assertThrows(IOException.class, () ->
            exporter.export(new ExportPayload("Report", new byte[] {1}))
        );

        assertEquals("cannot open writer", failure.getMessage());
        assertEquals(List.of(
            "open-assets",
            "open-writer",
            "close-assets"
        ), events);
    }
}
~~~

These two tests verify `try-with-resources` behavior at the client layer. They **do not** prove that a concrete `CloudExportFactory` manages leases/pools correctly. Add integration tests using the real factory or a fake pool with `borrow()`/`release()`/`close()` counters to confirm **product close returns the lease**, **bootstrap closes the pool**, and **the pool is not closed prematurely**.

### 8.3. Testing Across Both Product Families

For each concrete factory (Local, Cloud), run the same contract test suite:

1. Open both product kinds and verify compatibility; save an asset and then write a report with the generated reference.
2. Close both and verify no handle/lease remains owned by the operation.
3. Inject failures into each step—opening, using, and closing; verify already-opened resources are cleaned up.
4. If the factory uses a shared pool, run two sequential operations and a concurrent run within supported bounds; prove one operation does not terminate the other's resources.

The fact that the two families have different underlying resource mechanisms does not alter the **ownership invariants** that clients must follow. However, leak assertions should use counters or hooks exposed by the implementation or library, rather than inferring from Java objects not yet garbage-collected.

## 9. Common Design Pitfalls

### “The factory created it, so the factory must close every product”

Not necessarily. A factory commonly **transfers handle ownership** immediately upon return, because the client knows precisely when an operation ends. If the factory silently retains a list of every product to close at shutdown, it can hold resources for too long, increasing memory footprint and the number of open file handles or connections.

If the requirement is for the factory to manage an entire session, model it explicitly with an `ExportSession extends AutoCloseable` created by the factory, with the contract that the session owns the products inside it. Then the client owns the **session**, rather than closing individual products, and the session handles teardown in dependency order.

### “Everything uses the pool, so closing a product should close the pool”

Wrong when the pool is borrowed. Closing a product should only return the lease or release the product's state. Closing the pool must be performed by the owner in the longer-lived scope. If the underlying resource was created exclusively for the product and belongs solely to it, closing the product may close that underlying resource; distinguish the two cases in the contract.

### “Java has GC, so closing is unnecessary”

The garbage collector manages heap memory; it does not guarantee timely release of file handles, sockets, or transactions. For resources with finite lifespans, use deterministic and testable closing mechanisms.

### “Calling close multiple times is always safe”

`AutoCloseable` does not guarantee that every implementation supports calling `close()` multiple times safely. Design for a single owner, prevent double-close, and require idempotency only when it is explicitly part of the product contract.

### “Close the factory first; the products will handle themselves”

If products still depend on a pool owned by the factory, closing the factory first can cause a product's flush, commit, or release call to fail. Decompose dependencies and close in proper order, usually **operation/products first, shared dependencies last**.

## 10. Code Review Checklist

- [ ] Every factory method returning a resource specifies **owned** or **borrowed**.
- [ ] Each resource has a specific owner and a clear closing point.
- [ ] Callers close received product handles, even when a subsequent step fails.
- [ ] The factory cleans up resources it opened internally but has not yet transferred when product initialization fails.
- [ ] Product `close()` does not arbitrarily close a shared dependency it borrowed.
- [ ] Closing order ensures dependencies stay alive during flush/finalization.
- [ ] Bootstrap/owner closes the shared pool only after dependent operations have finished.
- [ ] Errors during use/close are handled and observed according to contract.
- [ ] Tests cover success, mid-creation failure, usage failure, close failure, and shared usage scenarios.
- [ ] When adding a new product family, the same ownership rules are applied to the abstract products.

## 11. Practice Exercise

A payment application uses `PaymentFactory` to create two same-family products: `PaymentGateway` and `ReceiptWriter`. There are two concrete factories: `SandboxPaymentFactory` and `ProductionPaymentFactory`. Both borrow an `HttpClientPool` initialized by bootstrap. Each payment command runs in one operation; a receipt is written only after transaction confirmation.

**Tasks:**

1. Identify who owns the factory, the pool, the gateway handle, and the receipt writer handle; place close operations in the appropriate scopes.
2. Design the creation/closing order if `ReceiptWriter.close()` must send the receipt through the open gateway.
3. State where cleanup must happen when the factory has created the gateway but fails to create the receipt writer.
4. List three tests needed when either `charge()` or `writeReceipt()` throws an exception.
5. Explain why a gateway must not close the entire shared `HttpClientPool`.

**Hints:** Bootstrap owns the pool; the payment coordinator borrows the factory and owns the handles returned for each operation. If the receipt writer needs the gateway to finalize, open the gateway before the writer so the writer closes before the gateway. The caller closes the gateway if creating the writer fails; the factory closes internal resources not yet transferred. Test the happy path, partial-creation failure, business or close errors, and verify the pool remains usable for the next operation.

## 12. Key Takeaways

In Abstract Factory, **creating the right product family** and **managing lifecycles properly** are two related yet distinct responsibilities. Identify which scope each resource lives in, who truly owns it, and when the owner knows for certain it is no longer needed. A factory may transfer product handle ownership to the caller or retain ownership of shared dependencies, depending on the design contract. Closing in the right place, in the right order, and along error paths as well lets product families collaborate safely without leaking or prematurely closing resources.
