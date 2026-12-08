# Storage, Queue, and Notification Client Suites per Infrastructure Provider

## 1. Real-World Problem: One Workflow, Multiple Providers

Suppose a document intake platform lets customers upload files for asynchronous processing. Each request needs to perform three steps:

1. **Storage:** write the document content to an object store.
2. **Queue:** send a document processing job to a worker.
3. **Notification:** inform the requester that the system has accepted the request.

Initially the application used only one infrastructure provider. Later, the system needs to operate across two deployment environments: **Cloud Alpha** and **Cloud Beta**. These are two *hypothetical* providers used in this lesson; the class names and calls below do not represent real SDK APIs.

Each provider has three corresponding service types, yet authentication, endpoint configuration, SDK syntax, and operational mechanics may differ. The design requirement is: **a processing session must use a storage, queue, and notification suite configured for the same provider and deployment environment**.

This problem fits **Abstract Factory** because we need to create **a family of multiple related objects**, rather than selecting just one type of object. Document intake business logic should operate through shared interfaces without needing to know each cloud's SDK and concrete class names.

> In this architecture, Abstract Factory selects and creates a same-family suite of *adapters/clients*. The design pattern does not turn network services into an atomic transaction, nor does it automatically resolve latency, connection failures, or delivery guarantee differences.

## 2. Signs That Provider Selection Should Be Separated From Business Logic

An initial design might scatter provider-selection conditions directly inside the business service:

```java
// Snippet illustrating the problem, not a standalone program.
void accept(Submission submission, String provider) {
    if ("alpha".equals(provider)) {
        new AlphaStorageClient().put(...);
    } else {
        new BetaStorageClient().put(...);
    }

    if ("alpha".equals(provider)) {
        new AlphaQueueClient().enqueue(...);
    } else {
        new BetaQueueClient().enqueue(...);
    }

    if ("alpha".equals(provider)) {
        new AlphaNotificationClient().send(...);
    } else {
        new BetaNotificationClient().send(...);
    }
}
```

This design carries several risks:

- **SDK/concrete class coupling:** the business class knows the class names and instantiation details of every provider.
- **Repeated conditional branches:** three decisions all depend on `provider`. Adding a third provider requires editing business code in multiple places.
- **Risk of mixing infrastructure:** a missed branch could use Alpha storage with a Beta queue, causing the worker not to find the object where it is configured to read.
- **Hard to test:** business tests can get dragged into SDKs, connection parameters, or provider API mocks.
- **Policy drift:** independently configured clients might use different namespaces, regions, accounts, or environments.

Two concerns must be separated: **choosing the provider** is an application startup decision; **executing the document intake workflow** is the business service's responsibility. Abstract Factory helps separate these two responsibilities.

## 3. Identifying Abstract Products and Concrete Product Families

| Role | Shared Contract | Alpha Family | Beta Family |
| --- | --- | --- | --- |
| Storage | `StorageClient` | `AlphaStorageClient` | `BetaStorageClient` |
| Queue | `QueueClient` | `AlphaQueueClient` | `BetaQueueClient` |
| Notification | `NotificationClient` | `AlphaNotificationClient` | `BetaNotificationClient` |
| Suite creation | `InfrastructureFactory` | `AlphaInfrastructureFactory` | `BetaInfrastructureFactory` |

The contracts of the three products describe only the operations the business logic truly needs:

- `StorageClient.put(key, content)`: stores content under a logical key.
- `QueueClient.enqueue(job)`: places a processing request onto the queue.
- `NotificationClient.sendAccepted(recipient, documentId)`: sends an **accepted** notice, without claiming processing has finished.

`InfrastructureFactory` provides `createStorageClient()`, `createQueueClient()`, and `createNotificationClient()`. Each concrete factory creates all three clients belonging to the same family. The `DocumentIntakeService` class receives the factory through its constructor and needs no `provider` parameter on each call.

```mermaid
classDiagram
    class InfrastructureFactory {
        <<interface>>
        +createStorageClient() StorageClient
        +createQueueClient() QueueClient
        +createNotificationClient() NotificationClient
    }
    class AlphaInfrastructureFactory
    class BetaInfrastructureFactory
    class StorageClient {
        <<interface>>
        +put(key, bytes) void
    }
    class QueueClient {
        <<interface>>
        +enqueue(job) void
    }
    class NotificationClient {
        <<interface>>
        +sendAccepted(recipient, id) void
    }
    class DocumentIntakeService {
        -storage StorageClient
        -queue QueueClient
        -notification NotificationClient
        +accept(submission) void
    }

    InfrastructureFactory <|.. AlphaInfrastructureFactory
    InfrastructureFactory <|.. BetaInfrastructureFactory
    InfrastructureFactory ..> StorageClient : creates
    InfrastructureFactory ..> QueueClient : creates
    InfrastructureFactory ..> NotificationClient : creates
    DocumentIntakeService --> InfrastructureFactory : constructor
    DocumentIntakeService --> StorageClient
    DocumentIntakeService --> QueueClient
    DocumentIntakeService --> NotificationClient
```

The diagram emphasizes that **the business client uses the product interfaces**, while family instantiation is centralized in the concrete factories.

## 4. Self-Contained Java 17 Example

The following example compiles and runs on JDK 17 without registering cloud accounts. The Alpha/Beta adapters **only print simulated calls** and do not store real data, push messages, or send actual emails. The purpose is to observe Abstract Factory's responsibility boundaries.

Create a file `InfrastructureFactoryDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class InfrastructureFactoryDemo {

    // Business data independent of provider SDKs.
    record Submission(String documentId, String recipient, String text) {}

    record ProcessingJob(String documentId, String objectKey) {}

    // Three abstract products.
    interface StorageClient {
        void put(String key, byte[] content);
    }

    interface QueueClient {
        void enqueue(ProcessingJob job);
    }

    interface NotificationClient {
        void sendAccepted(String recipient, String documentId);
    }

    // Abstract factory: always supplies the complete set of 3 client types.
    interface InfrastructureFactory {
        StorageClient createStorageClient();
        QueueClient createQueueClient();
        NotificationClient createNotificationClient();
    }

    // ===== Alpha Product Family =====

    static final class AlphaStorageClient implements StorageClient {
        private final String namespace;

        AlphaStorageClient(String namespace) {
            this.namespace = namespace;
        }

        @Override
        public void put(String key, byte[] content) {
            System.out.printf(
                "[ALPHA storage][%s] PUT %s (%d bytes)%n",
                namespace, key, content.length
            );
        }
    }

    static final class AlphaQueueClient implements QueueClient {
        private final String namespace;

        AlphaQueueClient(String namespace) {
            this.namespace = namespace;
        }

        @Override
        public void enqueue(ProcessingJob job) {
            System.out.printf(
                "[ALPHA queue][%s] ENQUEUE %s -> %s%n",
                namespace, job.documentId(), job.objectKey()
            );
        }
    }

    static final class AlphaNotificationClient
            implements NotificationClient {
        private final String namespace;

        AlphaNotificationClient(String namespace) {
            this.namespace = namespace;
        }

        @Override
        public void sendAccepted(String recipient, String documentId) {
            // Simulate sending. Do not log recipient address.
            System.out.printf(
                "[ALPHA notification][%s] ACCEPTED %s%n",
                namespace, documentId
            );
        }
    }

    static final class AlphaInfrastructureFactory
            implements InfrastructureFactory {
        private final String namespace;

        AlphaInfrastructureFactory(String namespace) {
            this.namespace = namespace;
        }

        @Override
        public StorageClient createStorageClient() {
            return new AlphaStorageClient(namespace);
        }

        @Override
        public QueueClient createQueueClient() {
            return new AlphaQueueClient(namespace);
        }

        @Override
        public NotificationClient createNotificationClient() {
            return new AlphaNotificationClient(namespace);
        }
    }

    // ===== Beta Product Family =====

    static final class BetaStorageClient implements StorageClient {
        private final String namespace;

        BetaStorageClient(String namespace) {
            this.namespace = namespace;
        }

        @Override
        public void put(String key, byte[] content) {
            System.out.printf(
                "[BETA storage][%s] PUT %s (%d bytes)%n",
                namespace, key, content.length
            );
        }
    }

    static final class BetaQueueClient implements QueueClient {
        private final String namespace;

        BetaQueueClient(String namespace) {
            this.namespace = namespace;
        }

        @Override
        public void enqueue(ProcessingJob job) {
            System.out.printf(
                "[BETA queue][%s] ENQUEUE %s -> %s%n",
                namespace, job.documentId(), job.objectKey()
            );
        }
    }

    static final class BetaNotificationClient
            implements NotificationClient {
        private final String namespace;

        BetaNotificationClient(String namespace) {
            this.namespace = namespace;
        }

        @Override
        public void sendAccepted(String recipient, String documentId) {
            System.out.printf(
                "[BETA notification][%s] ACCEPTED %s%n",
                namespace, documentId
            );
        }
    }

    static final class BetaInfrastructureFactory
            implements InfrastructureFactory {
        private final String namespace;

        BetaInfrastructureFactory(String namespace) {
            this.namespace = namespace;
        }

        @Override
        public StorageClient createStorageClient() {
            return new BetaStorageClient(namespace);
        }

        @Override
        public QueueClient createQueueClient() {
            return new BetaQueueClient(namespace);
        }

        @Override
        public NotificationClient createNotificationClient() {
            return new BetaNotificationClient(namespace);
        }
    }

    // ===== Business client, unaware of Alpha or Beta =====

    static final class DocumentIntakeService {
        private final StorageClient storage;
        private final QueueClient queue;
        private final NotificationClient notification;

        DocumentIntakeService(InfrastructureFactory factory) {
            this.storage = factory.createStorageClient();
            this.queue = factory.createQueueClient();
            this.notification = factory.createNotificationClient();
        }

        void accept(Submission submission) {
            String objectKey =
                "incoming/" + submission.documentId() + ".txt";

            storage.put(
                objectKey,
                submission.text().getBytes(StandardCharsets.UTF_8)
            );

            queue.enqueue(new ProcessingJob(
                submission.documentId(), objectKey
            ));

            // Confirm request acceptance only, not processing completion.
            notification.sendAccepted(
                submission.recipient(), submission.documentId()
            );
        }
    }

    // ===== Composition root: select factory once =====

    static InfrastructureFactory selectFactory(
            String rawProvider, String namespace) {
        return switch (rawProvider.strip().toLowerCase(Locale.ROOT)) {
            case "alpha" -> new AlphaInfrastructureFactory(namespace);
            case "beta" -> new BetaInfrastructureFactory(namespace);
            default -> throw new IllegalArgumentException(
                "Unsupported provider: " + rawProvider
            );
        };
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                "Usage: java InfrastructureFactoryDemo [alpha|beta]"
            );
        }

        String provider = args.length == 0 ? "alpha" : args[0];
        InfrastructureFactory factory =
            selectFactory(provider, "training");

        DocumentIntakeService service = new DocumentIntakeService(factory);
        service.accept(new Submission(
            "DOC-001", "sample@example.com", "Sample contract"
        ));
    }
}
```

### Compiling and Running

```bash
javac -encoding UTF-8 InfrastructureFactoryDemo.java
java InfrastructureFactoryDemo alpha
```

Expected output:

```text
[ALPHA storage][training] PUT incoming/DOC-001.txt (15 bytes)
[ALPHA queue][training] ENQUEUE DOC-001 -> incoming/DOC-001.txt
[ALPHA notification][training] ACCEPTED DOC-001
```

Switch to provider Beta:

```bash
java InfrastructureFactoryDemo beta
```

Only the client family in the output changes:

```text
[BETA storage][training] PUT incoming/DOC-001.txt (15 bytes)
[BETA queue][training] ENQUEUE DOC-001 -> incoming/DOC-001.txt
[BETA notification][training] ACCEPTED DOC-001
```

`DocumentIntakeService` remains unchanged across both runs. The `training` value in the example is merely an illustrative namespace; in a real deployment, the factory must receive provider-meaningful configuration such as tenant, account, endpoint, region, and credentials through a secure mechanism.

## 5. Why Does This Guarantee Selecting the Right Client *Family*?

Without a factory, the business service might obtain clients from three different sources: one helper creating Alpha storage, another container creating a Beta queue, and a singleton creating Alpha notification. No single place is responsible for checking whether they belong to the same environment.

In the example, `DocumentIntakeService` receives **one** `InfrastructureFactory` and obtains all three products from that factory. When the provider needs to change, the composition root swaps the concrete factory:

```mermaid
flowchart TD
    CONFIG["Config: provider=alpha / beta"] --> SELECT["selectFactory()"]
    SELECT -->|alpha| ALPHA["AlphaInfrastructureFactory"]
    SELECT -->|beta| BETA["BetaInfrastructureFactory"]
    ALPHA --> SERVICE["DocumentIntakeService"]
    BETA --> SERVICE
    SERVICE --> S["StorageClient.put()"]
    S --> Q["QueueClient.enqueue()"]
    Q --> N["NotificationClient.sendAccepted()"]
```

The factory can manage or pass in shared dependencies of the client family: namespace, account, region, credential provider, connections, or retry configuration. As a result, created clients **share the same deployment configuration by design**.

However, Java interfaces **do not automatically verify** that actual accounts, bucket names, queues, or permissions match. Concrete factories and configuration mechanisms still need to validate those invariants. If the queue resides in a different region from storage, the worker can still read the data when properly configured; the technical requirement is that **paths and access permissions must be consistent**, not necessarily that every service sits in the same region in all architectures.

## 6. Mapping to Real SDKs and Services

The example uses hypothetical Alpha/Beta to avoid tying the lesson to specific SDK names or versions. When implementing with a real cloud, concrete clients are typically **adapters** wrapping the provider's SDK and translating from the application's contract:

| Business Need | Shared Application-Owned API | Adapter's Job |
| --- | --- | --- |
| Store content | `put(key, bytes)` | Resolve bucket/container, authenticate, and upload via SDK |
| Enqueue job | `enqueue(ProcessingJob)` | Serialize message, choose queue/topic, and publish |
| Acceptance notice | `sendAccepted(recipient, id)` | Select delivery channel, build payload, and call notification service |
| Select client suite | `InfrastructureFactory` | Wire the right adapters, resources, and environment configuration |

A real implementation might use class names like `AlphaStorageAdapter` instead of `AlphaStorageClient` to emphasize that the class wraps an SDK. Business logic must not depend on SDK-specific request/response types; if results must be returned, create application data types such as `StoredObjectRef` or `EnqueueReceipt` with **shared, clearly documented semantics**.

For example, `StorageClient.put` in a real system might return a reference:

```java
record StoredObjectRef(String logicalKey, String version) {}

interface StorageClient {
    StoredObjectRef put(String key, byte[] content);
}
```

You must decide whether `version` is mandatory, how to handle providers without versioning support, and what overwriting an object means. **Do not assume** every cloud shares the same size limits, delivery ordering, durability, APIs, or consistency guarantees.

### Configuration and Lifecycle

In real deployments, clients typically live longer than a single request. A factory may create a client safely shared across requests or manage a cache/pool, depending on thread safety and SDK recommendations. The example code instantiates a new object on each `create...` call to keep learning simple; a real application must manage closing clients, streams, connections, and resources after use.

Select the factory at the **composition root**, for instance based on environment configuration:

```properties
provider=alpha
namespace=production
```

After reading and validating the configuration, create an `AlphaInfrastructureFactory` and inject it into the service. Avoid having business clients read environment variables or initialize SDKs inside individual methods.

## 7. Important Point: Abstract Factory Does Not Create Distributed Transactions

In the example, `accept()` calls three services sequentially:

```text
1. Storage.put()            -> may succeed
2. Queue.enqueue()          -> may fail
3. Notification.sendAccepted() -> may fail
```

If step 1 succeeds but step 2 fails, the document is stored without a processing job. If step 2 succeeds but step 3 fails, the document may already be processing while the requester never receives confirmation.

Abstract Factory only solves **assembling an object family**; it does not guarantee *all-or-nothing* execution across three independent services.

Several design measures may be needed when taking the system into production:

- **Idempotency:** use `documentId` or a request key to detect retried submissions. Workers must tolerate duplicate messages.
- **Bounded retries:** classify transient vs. permanent errors, apply backoff, and avoid sending duplicate notifications during retries.
- **Transactional outbox:** when the system has a database storing request state, write the state and the event to emit within the same database transaction, then have a separate process publish events to the queue. This mechanism does not automatically make an object storage upload transactional with the database.
- **Reconciliation:** detect stored documents missing jobs and have a plan to recreate jobs or clean up orphaned objects.
- **Dead-letter queues and observability:** track failed jobs, processing latency, request IDs, and provider-specific metrics.
- **Distinguish statuses:** `sendAccepted` only confirms request intake and must not be phrased as "document processed successfully." Completion notifications should be emitted by the worker after successful processing.

In particular, assembling three clients from the same provider does not guarantee **exactly-once delivery**. The delivery guarantee must be determined from the actual queue service and consumer design.

## 8. Testing Without Cloud Connectivity

Because `DocumentIntakeService` depends only on three interfaces, you can build a fake factory (*test double*) producing clients that record calls.

Example of a factory recording operation order, using the interfaces from Section 4:

```java
import java.util.ArrayList;
import java.util.List;

// Supplementary illustrative snippet placed in the same scope as the interfaces above.
final class RecordingFactory implements InfrastructureFactory {
    final List<String> calls = new ArrayList<>();

    @Override
    public StorageClient createStorageClient() {
        return (key, content) -> calls.add("save:" + key);
    }

    @Override
    public QueueClient createQueueClient() {
        return job -> calls.add("enqueue:" + job.objectKey());
    }

    @Override
    public NotificationClient createNotificationClient() {
        return (recipient, documentId) ->
            calls.add("notify:" + documentId);
    }
}
```

The snippet above illustrates the fake structure **when placed in the proper visibility scope of the interfaces** (such as a nested class inside `InfrastructureFactoryDemo`). It is not a standalone Java file to compile on its own. With a test harness, after calling `service.accept(...)`, verify the sequence:

```text
save:incoming/DOC-001.txt
enqueue:incoming/DOC-001.txt
notify:DOC-001
```

Useful test cases:

| Test Group | Expectation |
| --- | --- |
| Select provider `alpha` | Alpha factory creates all three clients from the Alpha family |
| Select provider `beta` | Beta factory creates all three clients from the Beta family |
| Unsupported provider value | Fails clearly before creating the service |
| Successful workflow | Calls storage → queue → acceptance notification |
| Storage failure | Does not enqueue and does not send acceptance notification |
| Queue failure | Does not send acceptance notification; has a mechanism to handle stored document |
| Notification failure | Does not conclude intake completely failed; has a separate retry plan |
| Resubmitting same request | Does not cause wrong side effects or unintended duplicate notifications |
| Switching from Alpha to Beta | `DocumentIntakeService` requires no edits |
| Adding a third provider | Only add adapter/factory family and update the selection point |

Fake tests verify **order and business decisions**. Integration tests against each provider are still required to verify authentication, resource names, data contracts, network errors, and real SDK behavior.

## 9. When to Use Abstract Factory, When to Choose a Simpler Structure?

Abstract Factory is effective when:

- There are **multiple infrastructure providers or environments**.
- Each provider must create **multiple clients belonging to the same suite** (storage, queue, notification).
- Multiple business services reuse the shared interfaces.
- A deployment must be guaranteed to use the right set of dependencies and configuration.
- Adding new providers occurs more often than changing the client types supported by the shared interface.

Abstract Factory may not be needed if the application uses a single provider and has only one `StorageClient`. Direct constructor injection or a simple factory can be easier to read.

Also distinguish two kinds of change:

| Change | Expected Impact |
| --- | --- |
| **Add provider Gamma** | Add `GammaStorageClient`, `GammaQueueClient`, `GammaNotificationClient`, and `GammaInfrastructureFactory`; update factory selection point |
| **Add a new client type, e.g., SearchClient** | Add a method to `InfrastructureFactory` and implement it in **all** concrete factories; possibly modify business clients using search |

Abstract Factory is convenient for **adding product families**, while adding **product types** can require broad edits. If providers' service types differ drastically, do not force them into a single interface just to "use Abstract Factory."

### Should you use one factory per tenant?

Yes, but the lifetime scope of the factory and clients must be clearly defined. In multi-tenant applications, a shared factory hardcoded to one tenant can cause wrong data access if used by another tenant. You may need a registry providing factories by **tenant + environment**, while validating credentials before selection. If switching providers at runtime is needed, you must account for jobs still sitting in the old queue and objects still in old storage; **swapping the factory does not migrate data automatically**.

## 10. Practice Exercise

An e-commerce platform has two environments:

- **Provider Green:** stores product images, queues thumbnail generation, notifies when images are processed.
- **Provider Blue:** provides the corresponding suite of services, but SDKs and resource naming conventions differ.

The current application has `ProductImageService` containing multiple `if (provider)` checks to instantiate each client.

Complete the following steps in order:

1. Identify the **three abstract products** and **two concrete product families**.
2. Sketch `MediaInfrastructureFactory` with three creation methods.
3. Write `ProductImageService` accepting only the factory via constructor, unaware of Green/Blue concrete classes.
4. Describe the case where upload succeeds but enqueue fails. What state must be saved to recover without pushing duplicate jobs?
5. Propose how to test that **a factory only creates products from the right family**, as well as client call order.
6. If one provider only has storage and queue services without a notification service, evaluate whether to adapt notification via another channel, split the contract, report unsupported, or redesign. Explain the impact on factory consistency.

**Hint:** first define the **business contracts** of the three clients, then choose the provider's adapter classes. When replacing one provider with another, image-processing code should still interact only through the shared interfaces.

---

**Takeaway:** in this scenario, **infrastructure provider is the variation axis**, while **storage, queue, and notification are three product types of the same family**. Abstract Factory centralizes instantiation of compatible client suites and keeps business logic independent of SDK wiring. Requirements for authentication, error handling, durability, and data consistency still need dedicated design and testing.
