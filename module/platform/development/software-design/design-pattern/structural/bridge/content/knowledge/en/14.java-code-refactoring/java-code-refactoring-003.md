# Moving Backend Code to ConcreteImplementors

When refactoring an inheritance-based system to Bridge, a key step is moving backend-dependent code out of the abstraction classes and placing it into appropriate `ConcreteImplementor` classes. Backend code typically includes external SDK or API calls, filesystem operations, database connections, provider configuration, protocol-specific data conversions, and technical error handling.

The Abstraction still retains business rules and coordinates high-level actions. The Implementor defines the contract for the primitive operation; each concrete implementor fulfills that contract using a specific backend. This boundary lets you add or replace backends without duplicating business rules across every class combination.

This lesson uses a report-exporting example. Report types such as invoices and audit reports are abstraction variants. Storage targets such as the local filesystem and cloud object storage are implementation variants. The refactoring goal is to move storage-specific operations into concrete implementors while keeping report content and generation rules on the abstraction side.

## 1. Identifying Misplaced Backend Code

Start by finding code snippets that exist solely because a class uses a specific backend. In a report-exporting application, symptoms may include:

- Calling `Files.write(...)`, `Files.createDirectories(...)`, or manipulating `Path` inside a report class.
- Creating cloud provider clients, configuring buckets, containers, or storage regions.
- Manually building HTTP requests, authentication headers, or calling provider SDKs.
- Handling error codes, retries, timeouts, and connection state specific to a storage service.
- Converting data into a proprietary format required by a backend.

These operations describe **how to store**. They do not decide **what content a report has**, **when it is exported**, or **which business rules apply**. If an `InvoiceReport` class both computes invoice content and calls a cloud API, that class is carrying responsibilities from both axes.

Another symptom is multiple classes sharing the same business rules while duplicating backend code. For example:

```java
final class InvoiceLocalReport {
    void publish(Invoice invoice) throws IOException {
        String content = formatInvoice(invoice);
        Path directory = Path.of("reports");
        Files.createDirectories(directory);
        Files.writeString(directory.resolve("invoice-" + invoice.id() + ".txt"), content);
    }
}

final class InvoiceCloudReport {
    private final ObjectStoreClient client;

    InvoiceCloudReport(ObjectStoreClient client) {
        this.client = client;
    }

    void publish(Invoice invoice) throws IOException {
        String content = formatInvoice(invoice);
        client.putObject("reports", "invoice-" + invoice.id() + ".txt",
                content.getBytes(StandardCharsets.UTF_8));
    }
}
```

Both classes know how to format an invoice, yet one writes a file while the other calls a storage service. If `AuditLocalReport`, `AuditCloudReport`, and more report types are added, formatting logic and storage rules are easily duplicated across the combined classes.

## 2. Classifying Code to Keep vs. Code to Move

Before splitting classes, classify each field, method, and external call. Not every line in the existing class should move to the backend.

| Code or Data | Appropriate Responsibility | Reason |
|---|---|---|
| Checking whether a report has enough business data | Abstraction or domain service | Report validity rule |
| Summing totals, formatting invoice lines, selecting report content | Refined Abstraction or domain object | Depends on report type |
| Filename or report storage key | Abstraction | Identifies output in business terms |
| Creating directories and writing bytes to disk | Local storage Concrete Implementor | Filesystem dependency |
| Calling SDK, bucket, or object storage API | Cloud storage Concrete Implementor | Provider dependency |
| Retrying based on backend error codes | Concrete Implementor or backend infrastructure | Protocol and technical policy dependency |
| Choosing which backend to use | Composition root, factory, or application config | Decision wiring the two dimensions |

A piece of data can cross the boundary without becoming state owned by the backend. For instance, `reportKey` and byte content are inputs to the save operation. The backend uses them to fulfill the request, but does not need to hold the invoice's business state.

## 3. Defining the Implementor Contract Before Moving Code

The implementor contract should express the primitive operation the abstraction requires at a level neutral enough for multiple backends to implement. For the report-saving example, the contract can be:

The Java snippets in the following sections are parts of the same example and can reside in the same package. When assembling them into a runnable file, place the required imports at the top of the file—including `java.io.IOException`, `java.nio.charset.StandardCharsets`, `java.nio.file.Files`, `java.nio.file.Path`, and `java.util.Objects`; the types are declared package-private, except for the demo class with `main`.

```java
interface ReportBackend {
    void save(String key, byte[] content) throws IOException;
}
```

`ReportBackend` makes no mention of `Path`, `Files`, buckets, or SDKs. It accepts a key and already-generated content, then commits to storing that content. Both a local backend and a cloud backend can implement this contract.

Do not put an entire provider's API into the shared interface. For example, if `ReportBackend` has `createBucket()`, `setAcl()`, `uploadMultipartPart()`, and `resolveLocalPath()`, the interface is describing backend details rather than the abstraction's needs. Declare only the operations the abstraction truly requires.

Conversely, do not make the contract overly vague by accepting `Object` or a `Map<String, Object>`. Explicit types like `String` and `byte[]` let the compiler check call sites and help implementors understand their exact responsibility.

## 4. Moving Backend Code into ConcreteImplementor

Once the contract exists, create one class per implementation strategy. Filesystem code moves into `LocalFileBackend`; object-storage code moves into `CloudObjectBackend`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

final class LocalFileBackend implements ReportBackend {
    private final Path root;

    LocalFileBackend(Path root) {
        this.root = Objects.requireNonNull(root).toAbsolutePath().normalize();
    }

    @Override
    public void save(String key, byte[] content) throws IOException {
        Objects.requireNonNull(key);
        Objects.requireNonNull(content);

        Path target = root.resolve(key).normalize();
        if (!target.startsWith(root) || target.equals(root)) {
            throw new IOException("Report key is outside the configured root");
        }

        Path parent = target.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.write(target, content);
    }
}
```

This class owns `root` and knows how to normalize paths, create directories, and write bytes. Checking `target.startsWith(root)` prevents relative keys like `../../other-folder/file` from escaping the configured root directory.

The cloud backend depends on the provider's client. You can wrap that client behind a small interface so the concrete implementor does not have to manage all SDK initialization details itself:

```java
interface ObjectStoreClient {
    void putObject(String bucket, String key, byte[] content) throws IOException;
}

final class CloudObjectBackend implements ReportBackend {
    private final ObjectStoreClient client;
    private final String bucket;

    CloudObjectBackend(ObjectStoreClient client, String bucket) {
        this.client = Objects.requireNonNull(client);
        this.bucket = Objects.requireNonNull(bucket);
    }

    @Override
    public void save(String key, byte[] content) throws IOException {
        Objects.requireNonNull(key);
        Objects.requireNonNull(content);
        client.putObject(bucket, key, content);
    }
}
```

In a real application, `ObjectStoreClient` can be a thin adapter around the SDK. `CloudObjectBackend` is responsible for bucket configuration and translating the neutral `save(...)` call into client operations. If the SDK throws proprietary exceptions, the concrete implementor should translate them into the errors defined in the contract (here `IOException`) or a structured backend error type. It should never silently ignore errors or turn failures into success.

## 5. Keeping Report Rules in Abstraction and RefinedAbstraction

After moving backend code, the `Report` class knows only `ReportBackend`. It builds content and delegates the save operation:

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

abstract class Report {
    private final ReportBackend backend;

    protected Report(ReportBackend backend) {
        this.backend = Objects.requireNonNull(backend);
    }

    protected abstract String reportKey();

    protected abstract String buildContent();

    public final void publish() throws IOException {
        String content = buildContent();
        backend.save(reportKey(), content.getBytes(StandardCharsets.UTF_8));
    }
}
```

Refined abstractions hold the data and rules specific to each report type:

```java
final class InvoiceReport extends Report {
    private final String invoiceNumber;
    private final String customerName;
    private final long totalAmount;

    InvoiceReport(ReportBackend backend, String invoiceNumber,
                  String customerName, long totalAmount) {
        super(backend);
        this.invoiceNumber = Objects.requireNonNull(invoiceNumber);
        this.customerName = Objects.requireNonNull(customerName);
        this.totalAmount = totalAmount;
    }

    @Override
    protected String reportKey() {
        return "invoice-" + invoiceNumber + ".txt";
    }

    @Override
    protected String buildContent() {
        return "INVOICE: " + invoiceNumber
                + "\nCustomer: " + customerName
                + "\nTotal amount: " + totalAmount;
    }
}

final class AuditReport extends Report {
    private final String period;
    private final int eventCount;

    AuditReport(ReportBackend backend, String period, int eventCount) {
        super(backend);
        this.period = Objects.requireNonNull(period);
        this.eventCount = eventCount;
    }

    @Override
    protected String reportKey() {
        return "audit-" + period + ".txt";
    }

    @Override
    protected String buildContent() {
        return "AUDIT REPORT: " + period
                + "\nEvent count: " + eventCount;
    }
}
```

`Report` owns the shared publishing flow: generate content, then invoke the backend. `InvoiceReport` and `AuditReport` determine the content and storage key for each report type. Neither class needs to know whether the report will be written to disk or uploaded to the cloud.

## 6. Wiring Both Dimensions at the Composition Root

The instantiation point creates the concrete implementor and passes it into the refined abstraction. The example below shows that the same report type can be saved via two backends, and the same backend can serve multiple report types:

```java
public class BridgeBackendRefactoringDemo {
    public static void main(String[] args) throws IOException {
        ReportBackend local = new LocalFileBackend(Path.of("output/reports"));

        ObjectStoreClient objectStore = new DemoObjectStoreClient();
        ReportBackend cloud = new CloudObjectBackend(objectStore, "company-reports");

        Report invoiceOnDisk = new InvoiceReport(
                local, "INV-2026-001", "Nguyen An", 2_500_000L);
        Report auditInCloud = new AuditReport(cloud, "2026-Q4", 148);
        Report invoiceInCloud = new InvoiceReport(
                cloud, "INV-2026-002", "Tran Binh", 1_800_000L);

        invoiceOnDisk.publish();
        auditInCloud.publish();
        invoiceInCloud.publish();
    }
}

final class DemoObjectStoreClient implements ObjectStoreClient {
    @Override
    public void putObject(String bucket, String key, byte[] content) {
        System.out.println("Upload " + key + " to bucket " + bucket
                + " (" + content.length + " bytes)");
    }
}
```

`DemoObjectStoreClient` simply simulates the upload operation so the example needs no external service account. In a real application, the composition root obtains the configured client from a DI container or factory. The abstraction remains unchanged when the client is swapped for an SDK or another backend.

Matrix after refactoring:

| Abstraction | Local Backend | Cloud Backend |
|---|---|---|
| `InvoiceReport` | `InvoiceReport(local)` | `InvoiceReport(cloud)` |
| `AuditReport` | `AuditReport(local)` | `AuditReport(cloud)` |

There is no need for `InvoiceLocalReport`, `InvoiceCloudReport`, `AuditLocalReport`, and `AuditCloudReport`. The two dimensions are combined by composition via the `ReportBackend` reference.

## 7. Refactoring Process for Existing Code

When migrating a running system, proceed in small steps so verification stays straightforward:

1. **List the combined classes.** Document each class's business variant and backend.
2. **Locate backend code.** Mark filesystem, SDK, HTTP, database, configuration, and provider-specific error-handling calls.
3. **Extract the implementor contract.** Choose operations at the level the abstraction needs, without pulling backend-specific APIs into the interface.
4. **Extract the first concrete implementor.** Move one backend block into a new class and have it implement the interface.
5. **Switch the abstraction to the interface type.** Replace concrete fields and parameters with `ReportBackend` or the corresponding contract.
6. **Keep business rules in refined abstractions.** Move only technical dependencies; do not move report-content computation into the backend.
7. **Inject the implementor at instantiation.** A factory, composition root, or DI container decides the concrete class.
8. **Replace combined classes one by one with object composition.** Verify pre- and post-refactoring behavior with the same inputs.
9. **Remove legacy code paths once verified.** Delete redundant combined classes after all callers have migrated to the new structure.

You do not need to move every backend at once. You can extract one backend first, migrate one report type, verify results, and then continue. Working in small slices lowers risk and clearly pinpoints whether an error belongs to the abstraction or the concrete implementor.

## 8. Boundary Testing After Moving Backend Code

After refactoring, test both sides independently as well as how they collaborate:

- **Abstraction tests:** pass a fake backend into `InvoiceReport` and verify the key and byte content sent; no filesystem or cloud service access is needed.
- **Concrete implementor tests:** verify `LocalFileBackend` writes to the right location and `CloudObjectBackend` calls the client with the right bucket, key, and content.
- **Combination tests:** pair each report type with each compatible backend; verify results do not depend on concrete class names.
- **Error tests:** an unavailable backend must return errors per the contract; the abstraction must not report success when saving fails.
- **Regression tests:** content, keys, and business rules must remain identical after moving code.

Example of a simple fake backend:

```java
final class RecordingBackend implements ReportBackend {
    String savedKey;
    byte[] savedContent;

    @Override
    public void save(String key, byte[] content) {
        savedKey = key;
        savedContent = content.clone();
    }
}
```

A test can instantiate `RecordingBackend`, pass it into `InvoiceReport`, call `publish()`, and check `savedKey` and `savedContent`. This confirms the abstraction delegates properly without depending on a real backend.

## 9. Common Pitfalls When Moving Backend Code

**Renaming classes without reversing dependency direction.** If `Report` still holds `CloudObjectClient` or `Path`, the abstraction still depends on the backend. Have the abstraction hold only `ReportBackend`.

**Moving business rules into concrete implementors.** A backend should not calculate invoice totals or decide which events an audit report includes. Those rules depend on the report type and belong on the abstraction/domain side.

**Packing all backend operations into one universal implementor.** A `UniversalBackend` class full of `if (type == ...)` branches merely moves complexity from the old classes into one place. Each concrete implementor should represent one clear execution strategy.

**Letting the abstraction inspect concrete types.** `instanceof LocalFileBackend` or `instanceof CloudObjectBackend` branches inside `Report` destroy independence. If different capabilities are needed, design appropriate capability interfaces or contracts and resolve them during configuration.

**Swallowing exceptions in the backend.** If a backend catches an error and only logs it, the abstraction may assume the report was saved. Propagate errors according to the contract so callers can decide whether to retry, alert, or recover.

**Moving business state to the backend.** A backend may hold a client, connection pool, or technical cache; it should not become the owner of invoice data or audit state for individual reports.

**Creating an interface just to wrap one class with no variation axis.** If a system has only one fixed backend, no need for substitution or extension, and no pairing with an independent abstraction axis, a direct class may be enough. Bridge makes sense when both dimensions need to evolve separately.

## 10. Refactoring Completion Checklist

Before considering the backend migration complete, confirm:

1. The Abstraction depends only on the implementor interface or abstract types.
2. Concrete implementors contain the corresponding backend calls and backend-specific configuration.
3. Business rules and per-abstraction data remain on the proper side.
4. No concrete backend type checks remain in the abstraction.
5. Concrete implementors do not need to know which specific abstraction class is calling them.
6. Backend creation and wiring happen at the composition root, factory, or DI container.
7. Technical errors are propagated through a clear contract without being swallowed or misinterpreted.
8. Required combinations and legacy behaviors have been tested.
9. Old combined classes are removed only after callers have switched to the new structure.

Moving backend code into `ConcreteImplementor` is about cleanly separating technical dependencies from business rules. When the abstraction knows only a shared contract and each concrete implementor owns its own execution mechanism, you can add new backends without duplicating business classes, and expand abstraction types without touching already capable backend code.
