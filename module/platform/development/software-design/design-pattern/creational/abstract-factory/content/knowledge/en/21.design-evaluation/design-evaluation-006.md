# Synthesizing Design Decisions, Extension Costs, and Suitable Maintenance Approaches

When learning **Abstract Factory**, being able to write a factory interface and concrete factories is only the first step. More important decisions are **whether to apply this pattern in the system being designed**, where to place product-family boundaries, what extension costs look like over time, and how the development team will maintain compatibility contracts.

Abstract Factory is useful when a client needs to create **multiple related product types** whose variants must be selected **synchronously from the same family**. The pattern centralizes family selection, but also increases the number of abstractions, concrete factories, configuration steps, and tests to manage.

This **Design Evaluation** lesson synthesizes a practical decision-making approach: analyzing requirements, building a product matrix, evaluating both extension axes, choosing the right level of abstraction, designing lifecycles, building a testing strategy, and planning maintenance as product families evolve.

## 1. Do Not Start from the Pattern Name

Before deciding to use Abstract Factory, answer questions about **the system's needs**:

1. **Which object types** does the client need to complete a task? Which independent interfaces do they have?
2. Must those object types **vary together** when selecting a variant, provider, platform, or protocol?
3. If products are accidentally taken from two different families, will the program fail with a type error, semantic error, configuration error, or keep working normally?
4. In the future, is the system more likely to **add new families** or **add new product types**?
5. Is it necessary to isolate client logic from concrete classes for testing, substitution, or configuration by environment/tenant?
6. Is the scope for selecting a factory an entire application, a screen, a request, a transaction, or a session?

If there is only one interface with multiple interchangeable implementations, **Simple Factory**, Factory Method, or dependency injection may suffice. If multiple products do not need to share a single variation axis, each dependency can be managed independently. **Abstract Factory is most worth considering when there is a requirement to create an entire compatible product set.**

### Running Example: Exporting Reports to Two Storage Services

A report-export application needs:

- `FileUploader`: uploads report content to a service.
- `ShareLinkGenerator`: generates an access link to the uploaded file.

The application supports **Cloud A** and **Cloud B**. A file identifier issued by Cloud A cannot be used by Cloud B to generate a link. This is a **semantic compatibility** constraint: even though both products communicate through valid Java interfaces, they must belong to the same provider, account, and environment.

Product matrix:

| Product Type / Family | Cloud A | Cloud B |
| --- | --- | --- |
| `FileUploader` | `CloudAUploader` | `CloudBUploader` |
| `ShareLinkGenerator` | `CloudALinkGenerator` | `CloudBLinkGenerator` |
| Shared convention | File ID and account of A | File ID and account of B |

From the matrix, we can define a `StorageFactory` with `createUploader()` and `createLinkGenerator()`. The client receives **one** factory for the report-export flow, then creates both products from that factory.

## 2. Evaluating Benefits and Trade-Offs

| Criterion | Benefit of Using Abstract Factory | Cost / Risk to Accept |
| --- | --- | --- |
| **Product-family compatibility** | The same concrete factory provides a product set designed to collaborate | Concrete factories can still be misimplemented; contracts and tests are required |
| **Implementation independence** | Client depends on interfaces; swap families by changing the factory | More classes/interfaces and dependency configuration steps |
| **Adding new families** | Can add a concrete factory without modifying client business logic | Must implement **all product types** and register family selection |
| **Adding product types** | Shared contract explicitly expresses client needs | Usually requires editing the abstract factory and **all** concrete factories |
| **Testing** | Inject fake factories or run a contract suite across all families | Test matrix grows with number of families and cross-product interactions |
| **Maintenance** | Separates business workflow from adapter creation | If family boundaries are wrong, the factory easily bloats into a grab-bag of dependencies |
| **Lifecycle** | A factory can hold shared configuration or context | Must manage ownership, thread safety, and resources in the right scope |

A good decision is not "using the most powerful pattern," but **choosing a solution that solves the actual problem at a sustainable cost**. When there is only one product role or no family constraint, increasing abstraction can hurt readability without clear benefit.

## 3. Two Extension Axes: Adding Families and Adding Product Types

In Abstract Factory, there are two distinct axes of change:

- **Adding a family (*family*)**: For example, adding Cloud C still needs two product types: `FileUploader` and `ShareLinkGenerator`.
- **Adding a product type (*product type*)**: For example, adding `FileDeleter` to delete files requires both Cloud A and Cloud B to provide implementations.

Suppose there are **F families** and **P product types**. If each *(family, type)* pair needs a distinct implementation, the matrix has at most **F × P implementation cells**. This is an estimation model for discussing scope of work, **not a mandatory class count**: one class may be shared across multiple cells if contracts and configs allow, or one cell may require multiple helper classes.

| Change | Product Cells to Consider Adding | Typical Impact |
| --- | ---: | --- |
| Add a new family | **P** cells | New concrete factory, family-selection config, testing all product types |
| Add a shared product type | **F** cells | New method in factory, updating every concrete factory, affected tests and clients |
| Add both a family and a type | **F + P + 1** cells over the old matrix | Both change axes plus new integration cases |

The initial example has **2 families × 2 types = 4 cells**. Adding Cloud C increases it to **3 × 2 = 6 cells**; adding `FileDeleter` with three families increases it to **3 × 3 = 9 cells**.

**Note:** Do not use cell count as the sole measure of implementation effort. Each cell also involves configuration, contract test suites, API characteristics, error management, documentation, and environment deployment. A seemingly simple adapter can take substantial work if a provider has a complex protocol.

### Cost of Changing Interfaces

If you change:

```java
interface StorageFactory {
    FileUploader createUploader();
    ShareLinkGenerator createLinkGenerator();
}
```

to:

```java
interface StorageFactory {
    FileUploader createUploader();
    ShareLinkGenerator createLinkGenerator();
    FileDeleter createDeleter();
}
```

then every prior concrete factory must fulfill the new method. For classes implementing an interface, **adding an abstract method is a source-level contract change** and can break compilation of older implementations on rebuild.

In Java, a `default method` can avoid forcing immediate edits across every class in some situations, yet if the new default method throws `UnsupportedOperationException` while clients assume every family supports file deletion, **the semantic contract is still broken**.

If deletion applies only to certain providers or an independent flow, consider a separate capability or a smaller-scoped factory. **Do not put a product into a shared abstract factory merely because it falls under the same domain name.**

## 4. Java Example: Factory Owns the Family, Service Orchestrates Business Logic

The example below is a **self-contained** program. It illustrates provider-independent design in the orchestrating class `ReportExportService`. The adapters only simulate uploading files and creating links in memory; they **do not access real cloud services**.

```java
import java.util.Objects;

public class DesignEvaluationDemo {
    enum Provider { CLOUD_A, CLOUD_B }

    // Receipt holding the context of where the file was uploaded.
    static final class UploadedFile {
        final Provider provider;
        final String account;
        final String fileId;

        UploadedFile(Provider provider, String account, String fileId) {
            this.provider = Objects.requireNonNull(provider);
            this.account = Objects.requireNonNull(account);
            this.fileId = Objects.requireNonNull(fileId);
        }
    }

    // Two product types that must belong to the same family.
    interface FileUploader {
        UploadedFile upload(String reportId, String content);
    }

    interface ShareLinkGenerator {
        String createLink(UploadedFile file);
    }

    // Abstract Factory: creates two product types with the same provider and account.
    interface StorageFactory {
        FileUploader createUploader();
        ShareLinkGenerator createLinkGenerator();
    }

    static final class CloudAUploader implements FileUploader {
        private final String account;

        CloudAUploader(String account) {
            this.account = account;
        }

        public UploadedFile upload(String reportId, String content) {
            Objects.requireNonNull(content);
            System.out.println("Cloud A: tải " + reportId);
            return new UploadedFile(
                    Provider.CLOUD_A, account, "A-" + reportId);
        }
    }

    static final class CloudALinkGenerator implements ShareLinkGenerator {
        private final String account;

        CloudALinkGenerator(String account) {
            this.account = account;
        }

        public String createLink(UploadedFile file) {
            requireContext(file, Provider.CLOUD_A, account);
            return "cloud-a://" + account + "/" + file.fileId;
        }
    }

    static final class CloudBUploader implements FileUploader {
        private final String account;

        CloudBUploader(String account) {
            this.account = account;
        }

        public UploadedFile upload(String reportId, String content) {
            Objects.requireNonNull(content);
            System.out.println("Cloud B: tải " + reportId);
            return new UploadedFile(
                    Provider.CLOUD_B, account, "B-" + reportId);
        }
    }

    static final class CloudBLinkGenerator implements ShareLinkGenerator {
        private final String account;

        CloudBLinkGenerator(String account) {
            this.account = account;
        }

        public String createLink(UploadedFile file) {
            requireContext(file, Provider.CLOUD_B, account);
            return "cloud-b://" + account + "/" + file.fileId;
        }
    }

    private static void requireContext(
            UploadedFile file, Provider provider, String account) {
        if (file == null || file.provider != provider
                || !account.equals(file.account)) {
            throw new IllegalArgumentException(
                    "Sản phẩm không cùng provider hoặc account");
        }
    }

    static final class CloudAFactory implements StorageFactory {
        private final String account;

        CloudAFactory(String account) {
            this.account = Objects.requireNonNull(account);
        }

        public FileUploader createUploader() {
            return new CloudAUploader(account);
        }

        public ShareLinkGenerator createLinkGenerator() {
            return new CloudALinkGenerator(account);
        }
    }

    static final class CloudBFactory implements StorageFactory {
        private final String account;

        CloudBFactory(String account) {
            this.account = Objects.requireNonNull(account);
        }

        public FileUploader createUploader() {
            return new CloudBUploader(account);
        }

        public ShareLinkGenerator createLinkGenerator() {
            return new CloudBLinkGenerator(account);
        }
    }

    // Business orchestration uses abstractions, unaware of concrete classes.
    static final class ReportExportService {
        private final StorageFactory factory;

        ReportExportService(StorageFactory factory) {
            this.factory = Objects.requireNonNull(factory);
        }

        String exportAndShare(String reportId, String content) {
            if (reportId == null || reportId.trim().isEmpty()) {
                throw new IllegalArgumentException("Thiếu mã báo cáo");
            }
            if (content == null || content.isEmpty()) {
                throw new IllegalArgumentException("Báo cáo rỗng");
            }

            FileUploader uploader = factory.createUploader();
            ShareLinkGenerator links = factory.createLinkGenerator();
            UploadedFile file = uploader.upload(reportId, content);
            return links.createLink(file);
        }
    }

    // Composition root selects one family and context before running business logic.
    static StorageFactory selectFactory(
            Provider provider, String account) {
        if (provider == Provider.CLOUD_A) {
            return new CloudAFactory(account);
        }
        if (provider == Provider.CLOUD_B) {
            return new CloudBFactory(account);
        }
        throw new IllegalArgumentException("Provider không được hỗ trợ");
    }

    public static void main(String[] args) {
        Provider selected = args.length > 0
                && "B".equalsIgnoreCase(args[0])
            ? Provider.CLOUD_B : Provider.CLOUD_A;

        StorageFactory factory = selectFactory(selected, "demo-account");
        ReportExportService service = new ReportExportService(factory);
        String link = service.exportAndShare("REPORT-001", "Nội dung báo cáo");
        System.out.println("Đường dẫn: " + link);
    }
}
```

Save as `DesignEvaluationDemo.java`, compile, and run with the JDK:

```bash
javac -encoding UTF-8 DesignEvaluationDemo.java
java DesignEvaluationDemo
java DesignEvaluationDemo B
```

Expected output for the first run:

```text
Cloud A: tải REPORT-001
Đường dẫn: cloud-a://demo-account/A-REPORT-001
```

Second run using Cloud B:

```text
Cloud B: tải REPORT-001
Đường dẫn: cloud-b://demo-account/B-REPORT-001
```

`cloud-a://` and `cloud-b://` are only **simulated strings**, not valid share URLs of real providers. The example intentionally focuses on class boundaries and does not simulate authentication, network upload, or access control.

### Design Evaluation of the Example

- **Fits the problem:** link generation must rely on the file produced by the uploader of the **same provider and account**.
- **Clear boundaries:** the factory provides the adapter set and shared context; `ReportExportService` handles input validation and the upload → link-generation sequence.
- **Substitutability point:** `CloudAFactory` can be swapped with `CloudBFactory` at the wiring point without changing service code.
- **Semantic constraint enforced:** `requireContext(...)` catches mixed providers or accounts. Shared interfaces alone do not prevent this error.
- **Cost still exists:** adding Cloud C requires new adapters, a new factory, updating the selection point, and re-running the contract test suite.

Limitation of the example: each run processes a single report and does not need persisted state. In a real system, if a report is already stored on Cloud A and the default configuration switches to Cloud B the next day, regenerating a link **must rely on the provider/account recorded on the receipt**, rather than arbitrarily using the new default factory. Idempotency, access permissions, retries, and resource lifecycles must also be controlled per real service contracts.

## 5. Choosing Factory Scope: What Is a "Family"?

A common risk when applying Abstract Factory is lumping every dependency with a related name into one interface. **A product family must be defined by compatibility constraints or synchronous replacement needs**, rather than merely sharing a folder, module, or vendor.

In the Cloud problem:

| Dependency | Should It Be in `StorageFactory`? | Reason |
| --- | --- | --- |
| `FileUploader` | Yes | Creates file and returns identifier specific to the chosen cloud |
| `ShareLinkGenerator` | Yes | Must understand the identifier and context from the uploader |
| `ReportTemplateEngine` | Usually no | Building report content can be independent of cloud storage |
| `AuditLogger` | Usually no | Logging may not depend on the storage provider |
| `FileDeleter` | Depends on contract | Should share the family if deleting files on the same storage is mandatory across all clouds |
| `MetricReporter` | Usually no | Metrics can be a shared infrastructure service |

If `ReportTemplateEngine` has versions for Cloud A and Cloud B **only by naming coincidence**, placing it into the factory forces every concrete factory to create an extra product that does not actually need synchronized switching.

### When Should a Factory Be Split into Smaller Factories?

Consider splitting when:

- Product groups have **different axes of variation**, such as renderers varying by Light/Dark while storage varies by Cloud A/B.
- Some product types are supported by only a subset of families; the shared interface starts accumulating methods that throw `UnsupportedOperationException`.
- Different clients typically need only a small subset of products, while the factory grows into an oversized "service locator table."
- Product lifecycles and contexts differ substantially, such as per-transaction connections versus an application-wide immutable config client.

Splitting must be based on **business boundaries and actual compatibility**, not mechanically creating one interface per method.

## 6. Comparison with Simpler Alternatives

| Context | Suitable Choice | Reason |
| --- | --- | --- |
| One product type with multiple implementations, such as `Parser` | Simple Factory, Factory Method, or DI | No set of multiple product types sharing a family yet |
| Only one pre-configured instance needed across the whole application | Inject the abstraction directly | No need for creation on the client side |
| Two or more product types must share protocol, provider, or theme | Abstract Factory | Keeps variant selection consistent |
| A product family needs creation from complex pre-configured prototypes | Abstract Factory combined with Prototype | Factory manages the family; Prototype manages cloning |
| A product has complex assembly/configuration without multiple families | Builder or a suitable factory | The main complexity lies in constructing one product |
| Only one usage site, and variants may never appear | Instantiate directly via constructor | Premature abstraction adds cost without clear benefit |

These choices are not mutually exclusive. For instance, `selectFactory(...)` in the Java code uses conditionals to pick a **concrete factory**, while Abstract Factory manages **the products of the chosen family**. A dependency injection container or registry can replace the selection point when dynamic configuration is needed, but DI tools should not be treated as an automatic replacement for **compatibility contracts among products**.

## 7. Evaluating Lifecycle, State, and Resources

A design with sound class structure can still fail if factories and products hold resources without defining **who owns them, who closes them, and when**.

### Questions to Answer

1. Does the factory hold only immutable configuration, or does it hold an HTTP client, connection pool, thread pool, or closeable resources?
2. Are products created fresh per call or shared? Are they thread-safe?
3. If a request creates an uploader and a link generator, must both objects share the same session, tenant, account, or credentials?
4. Is the factory safe to use as a singleton, or must it be created per request or session?
5. If a product initialization step fails after opening resources, **who cleans up what was already allocated**?

If products hold resources like streams or connections, they can implement `AutoCloseable` so the **product owner** uses `try-with-resources`. If the factory owns a shared pool, the component owning the factory must close it when its scope ends. Individual requests should not close a shared pool.

**Same factory class does not guarantee same context.** Two `CloudAFactory` instances configured for different accounts can produce two products that cannot collaborate, even though both are "Cloud A" products. The design must capture account, tenant, environment, and version boundaries accurately, not rely solely on concrete class names.

## 8. Contract Testing: A Prerequisite for Safe Family Swapping

The benefit of swapping factories is trustworthy only when **every concrete factory obeys the same contract suite**. Separate two layers of tests:

1. **Contract tests for product families:** verify every factory creates the right product types, maintains required config consistency, and completes cross-product interactions.
2. **Tests for business workflows:** verify the service determines the right sequence and handles errors, typically using test doubles for dependencies not under integration in that test.

Example of a **simple contract test** using classes in `DesignEvaluationDemo`:

```java
// This method can be placed inside DesignEvaluationDemo.
static void verifyFactory(StorageFactory factory) {
    FileUploader uploader = factory.createUploader();
    ShareLinkGenerator generator = factory.createLinkGenerator();

    UploadedFile uploaded = uploader.upload("CHECK-001", "nội dung");
    String link = generator.createLink(uploaded);

    if (link == null || link.isEmpty()) {
        throw new AssertionError("Factory tạo cặp sản phẩm không hoạt động");
    }
}

static void verifyAllFactories() {
    verifyFactory(new CloudAFactory("account-test"));
    verifyFactory(new CloudBFactory("account-test"));
}
```

The test above verifies collaboration in the example's **simulated model**; in a real application, add an oracle verifying that the link actually points to the uploaded file, has the right permissions, belongs to the right account, and is accessible under policy. Do not embed the same flawed logic in both products and conclude "round-trip succeeded so it is enough": independent golden data and expectations are required.

### Maintenance Test Matrix

| Case | Expectation | Target |
| --- | --- | --- |
| Upload A → create link with A, same account | Succeeds | Product pair of the same family |
| Upload B → create link with B, same account | Succeeds | Product pair of the same family |
| Upload A → create link with B | Rejected per example contract | Detects family mixing |
| Upload A/account X → create link A/account Y | Rejected | Detects context mixing |
| Upload fails | Service does not report export success | Error orchestration |
| Upload succeeds but link creation fails | Recovery or reconciliation state exists | No orphaned created resources |
| Add Cloud C | Re-run contract suite across all product types | Limits regressions when extending |

In a system requiring cross-compatibility or cross-account sharing, the matrix must be adjusted **according to published business rules**. The Abstract Factory pattern does not dictate that cross-family combinations are always forbidden.

## 9. Maintenance Strategy When Requirements Change

### Scenario A: Adding a Concrete Family

Suppose Cloud C is added. Reasonable workflow:

1. Define the shared contract Cloud C must satisfy: upload, link creation, identifier, account, access permissions.
2. Implement `CloudCUploader` and `CloudCLinkGenerator` sharing context.
3. Create `CloudCFactory` implementing `StorageFactory` completely.
4. Add selection/registration of Cloud C at the wiring point, along with configuration and validation.
5. Run the shared contract suite, Cloud C–specific tests, and report-export flow tests.
6. Update documentation on provider limits, operations, configuration, and error reconciliation procedures.

Clients using abstractions can remain unchanged, **yet** registration points, configuration, and environments still need management. Do not claim that merely creating a new concrete factory makes the entire system recognize the new provider automatically.

### Scenario B: Adding a Shared Product Type

Suppose all clouds must support `FileDeleter` to clean up files after reports expire. Before adding `createDeleter()`, check:

- Does every provider **truly** offer equivalent deletion capability under the contract?
- Does file deletion share the same provider/account constraints as upload and link generation?
- If one provider deletes asynchronously, does the shared interface clearly express `PENDING`, `DONE`, `FAILED` states?
- Which clients need the delete product, and can the contract be extended without confusing existing clients?

If the answers align, extend the Abstract Factory and update each concrete factory. Otherwise, consider a **separate capability interface**, an independent maintenance job, or redesigning factory boundaries rather than adding default methods that throw errors.

### Scenario C: Changing Business Workflow

If the application needs to verify sharing permissions, persist metadata, or send notifications after creating a link, that change usually belongs in **ReportExportService** or related orchestration components. Only modify the factory if there is a new requirement regarding **product types or product configuration**.

This avoids having concrete factories for Cloud A, B, and C contain three duplicated copies of different business workflows.

### Scenario D: Migrating from Legacy Code

A low-risk migration path:

1. **Document current behavior:** provider names, involved objects, resources, and compatibility rules for each pair.
2. **Create product interfaces:** wrap existing adapters while preserving tested behavior.
3. **Create the Abstract Factory:** each concrete factory is solely responsible for supplying adapters of the same family.
4. **Move variant selection:** consolidate `if/switch` branches from clients into a configuration point or composition root.
5. **Inject the factory into services:** so business logic works only through abstractions and preserves required execution order.
6. **Test each family and migrate incrementally:** add contract tests; when approved, switch one flow at a time to the new mechanism, monitor errors, then remove legacy instantiation branches.

You do not have to refactor all clients at once. In systems with multiple providers or environments, migration can proceed flow by flow, as long as products from two configuration paths are not mixed within the same transaction.

## 10. Signals to Revisit the Design Decision

| Signal in Code or Operations | Root Cause Worth Checking | Remediation |
| --- | --- | --- |
| Client frequently casts to `CloudAUploader` | Product interface lacks required contract or wrong abstraction is used | Re-examine shared capabilities without letting provider conditionals leak into the client |
| Concrete factory has dozens of loosely related creation methods | Product-family boundary is too broad | Regroup by actual variation and interaction |
| Many methods return `null` or throw `UnsupportedOperationException` | Not every family supports the same capabilities | Revisit shared contract, split capabilities or factories |
| Adding one product type forces edits to every factory and many clients | Extension cost along the product-type axis | Evaluate whether the new type is mandatory and split interfaces appropriately |
| A shared factory has its config mutated during active requests | Wrong lifecycle/configuration scope | Use immutable factories or scope per tenant/request |
| Tests check only `instanceof` | Semantic compatibility is untested | Add integration/contract tests across product pairs |
| Same-provider adapters operate on different accounts | Factory does not preserve context | Enforce account constraints and verify on outputs |
| Upload → link-generation logic lives inside each concrete factory | Mixing product creation with orchestration | Move workflow to the service |
| Many factory classes exist for a single simple product | Possible premature abstraction | Evaluate Simple Factory or direct injection |

**Not every signal requires immediate refactoring.** Prioritize based on actual defects, expected change rate, testing cost, and impact on clients.

## 11. Pre-Implementation Design Evaluation Rubric

The table below can serve as a discussion aid in design reviews. Score **0 = not met**, **1 = partially met**, **2 = clearly met** for each criterion; scores help the team spot issues, **not serve as an automatic formula deciding pattern usage**.

| Criterion | 0 Points | 1 Point | 2 Points |
| --- | --- | --- | --- |
| **Need for a family** | Products are independent | Related, but without clear constraints | Must be chosen in the same variant to collaborate properly |
| **Compatibility contract** | Only class/interface names exist | Described, but missing edge cases | Clear semantic invariants, measurable/testable |
| **Stability of product types** | Types are frequently added/removed | Some types still change | Shared types are relatively stable |
| **Need to swap families** | Single variant, no plans to swap | Anticipated need | Multiple families in use or clearly planned |
| **Responsibility boundaries** | Factory contains business logic | A few scattered creation branches remain | Product creation and workflow are cleanly separated |
| **Testing strategy** | Compile/type checks only | Per-implementation tests exist | Contract/integration tests cover families and contexts |
| **Ownership/lifecycle** | Undefined | Documented, not yet verified | Clear scope, configuration, and closing/cleanup mechanism |

After scoring, discuss rows marked **0 or 1**: do contracts need clarification, should factory scope be narrowed, should tests be added, or would a simpler solution fit better? A project may decide **not to use Abstract Factory yet** even when technical criteria score well, if structural overhead does not justify the need.

## 12. Sample Design Decision Ready for Review

**Context:** Reports are stored on Cloud A or Cloud B. Uploader and LinkGenerator must use the same provider and account; the application needs to support additional providers over time.

**Decision:** Use `StorageFactory` with two creation methods for `FileUploader` and `ShareLinkGenerator`. The composition root selects a concrete factory from job configuration. `ReportExportService` orchestrates input validation, upload, and link generation; the receipt stores the provider/account needed for later reprocessing.

**Expected benefits:** Client does not depend on concrete adapter classes; products are supplied through one factory sharing context; adding Cloud C can leave service logic unchanged if the shared contract holds.

**Trade-offs:** Increases abstractions and wiring code; adding a product type to the factory affects all concrete factories; adapters must be tested not to mix providers/accounts and to follow uniform error rules.

**Acceptance criteria:** Contract tests exist for at least Cloud A and B; family/account-mixing tests exist; factory configuration is clearly scoped; error handling when upload succeeds but link generation fails is specified in the workflow.

**When to revisit:** If only one provider remains later, the client no longer needs multiple product types, or types evolve independently, evaluate collapsing the factory and removing abstraction layers that no longer add value. If product types emerge that not every provider supports, revisit boundaries/capabilities rather than adding unimplementable methods.

## 13. Self-Evaluation Exercise

A company deploys a notification tool with three channels: **Email**, **SMS**, and **Push**. Each channel has a `MessageSender`. Meanwhile, an analytics system runs two engines, **Engine X** and **Engine Y**; each engine needs a `QueryBuilder` and a `ResultMapper` that must share dialect, mapping rules, and schema version.

Evaluate:

1. For `MessageSender`, should Simple Factory/DI or Abstract Factory be preferred? Why?
2. Do `QueryBuilder + ResultMapper` form a product family? Which semantic constraints must be checked?
3. If analytics engines grow from 2 to 4 while product types stay at 2, how does the matrix cell count change?
4. If `SchemaValidator` must be added for every engine, on which axis does the change cost lie? What must be verified before adding the method to the factory?
5. If Engine X and Engine Y share a single mapper that is genuinely dialect-independent, is it mandatory to create two mapper classes?
6. If the query builder depends on an open connection, how should ownership and lifecycle be described?

**Hints:** For a single `MessageSender` type, Simple Factory or DI may suffice. For `QueryBuilder` and `ResultMapper` needing synchronized engine/dialect selection, Abstract Factory is worth considering. The matrix grows from **2 × 2 = 4** to **4 × 2 = 8 cells**; adding a product type across 4 engines creates **4 × 3 = 12 cells**. Each cell does not strictly require its own separate class if a shared implementation fulfills the contract. Check schemas, data types, units, connection ownership, and compatibility when the mapper reads results produced by the builder.

## Summary

Evaluating Abstract Factory requires examining **three factors** together: whether a **product family that must collaborate** genuinely exists, extension costs along **both family and product-type axes**, and the ability to maintain **contracts, lifecycles, and tests** over time.

Use Abstract Factory when the client needs to swap **an entire set of compatible products** through a stable interface. Place family selection at one configuration point, keep workflows in an orchestration layer, state semantic invariants explicitly, and run contract tests on every concrete factory. When a system is small or has only one independent product type, choosing a simpler solution remains a sound design decision. A good design pattern is one that makes **expected changes easier to implement without shifting undue burden onto other parts of the system**.
