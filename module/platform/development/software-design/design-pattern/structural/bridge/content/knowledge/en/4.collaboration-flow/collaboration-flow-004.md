# Keeping Backend Details Behind the Implementation Contract

## Learning Objectives

After this lesson, you will be able to:

- Describe the collaboration flow between Abstraction, Implementor, and Concrete Implementor in Bridge.
- Explain how business calls are forwarded to the backend through a stable contract.
- Design an implementation contract that is clear enough for the abstraction without exposing backend-specific SDKs, protocols, configuration, or error types.
- Swap the backend without modifying the abstraction classes that use the contract.
- Recognize signs that backend details have leaked across the Bridge boundary.

## Why Keep the Backend Behind a Contract?

In a system with multiple backends, business logic often needs to achieve the same goal even though the underlying mechanisms differ. For example, a document publishing application may save output to the local filesystem, a cloud object storage service, or an internal document repository.

If the business class directly calls each backend's API, it has to know many details such as how to build requests, bucket names, paths, credentials, error codes, and retry rules. When changing providers or adding a backend, the business code may also have to be modified. These dependencies cause both parts to change together and defeat the decoupling benefit of Bridge.

Bridge places an Implementor contract between the abstraction and the backend. The abstraction only requests an operation at a level matching its responsibility. The Concrete Implementor receives that call and translates it into backend-specific operations. Technical details stay inside the implementation class.

For example, `DocumentPublisher` only needs to ask `DocumentStore` to save a document with a key and content. It does not need to know which directory the document is written to, which SDK is used to send it, or which server region stores it.

## Roles in the Collaboration Flow

| Component | Responsibility in the Flow |
|---|---|
| Client | Creates or receives an Abstraction and invokes business functionality. |
| Abstraction | Orchestrates high-level behavior, holds a reference to the Implementor, and delegates required operations. |
| Refined Abstraction | Adds business variants while continuing to use the Implementor contract. |
| Implementor | Declares the operations required by the abstraction; does not describe a single provider's API. |
| Concrete Implementor | Translates contract calls into backend operations and handles the corresponding technical details. |
| Backend | Performs the actual work, such as writing files or sending requests to a storage service. |

The dependency flow is organized in the following direction:

```mermaid
flowchart TD
    Client[Client] --> A[Abstraction]
    A --> I[Implementor contract]
    I -. implemented by .-> C1[Concrete Implementor A]
    I -. implemented by .-> C2[Concrete Implementor B]
    C1 --> B1[Backend A]
    C2 --> B2[Backend B]
```

The Abstraction knows the Implementor contract. It does not need to know the specific Concrete Implementor class or the backend behind it. The Concrete Implementor depends on the backend's technical API and is responsible for translating between those two worlds.

## Sequence of a Call Passing Through the Bridge

Suppose a user requests publishing a Markdown document to cloud storage. The processing flow proceeds as follows:

1. Client calls `publish(document)` on a `MarkdownPublisher` object.
2. `MarkdownPublisher` generates Markdown content from the document data.
3. The Abstraction calls `save(key, content)` via the `DocumentStore` reference.
4. Java selects the method on the Concrete Implementor attached to the object, such as `S3DocumentStore`.
5. The Concrete Implementor converts the key and content into a request according to the storage service's API, then sends the request.
6. The Concrete Implementor handles the response, translates technical errors into contract errors if needed, and returns the result to the abstraction.
7. The Abstraction continues or finishes the business flow without needing to know how the backend request was built.

```mermaid
sequenceDiagram
    actor Client
    participant Publisher as MarkdownPublisher
    participant Contract as DocumentStore
    participant Concrete as S3DocumentStore
    participant SDK as Storage SDK
    Client->>Publisher: publish(document)
    Publisher->>Publisher: render(document)
    Publisher->>Contract: save(key, content)
    Note over Publisher,Contract: Call is made through the interface type
    Contract->>Concrete: dispatch save(key, content)
    Concrete->>SDK: putObject(bucket, key, body)
    SDK-->>Concrete: response or SDK error
    Concrete-->>Publisher: complete or StoreException
    Publisher-->>Client: business result
```

In Java code, `DocumentStore` is the reference type visible to the Abstraction. The actual object may be `S3DocumentStore` or `FileDocumentStore`. Dynamic dispatch selects the proper implementation at runtime.

## Java Example: Publishing Documents and Swapping the Storage Backend

In this example, the abstraction dimension is document format. The implementation dimension is storage location. The `DocumentStore` contract declares only a common save operation. Each Concrete Implementor handles its own backend details.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

final class Document {
    private final String id;
    private final String title;
    private final String body;

    Document(String id, String title, String body) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
        this.body = Objects.requireNonNull(body);
    }

    String id() { return id; }
    String title() { return title; }
    String body() { return body; }
}

final class StoreException extends RuntimeException {
    StoreException(String message, Throwable cause) {
        super(message, cause);
    }
}

// Implementor: contract independent of any provider API.
interface DocumentStore {
    void save(String key, byte[] content);
}

// Abstraction: works only with DocumentStore.
abstract class DocumentPublisher {
    private final DocumentStore store;

    protected DocumentPublisher(DocumentStore store) {
        this.store = Objects.requireNonNull(store);
    }

    public final void publish(Document document) {
        byte[] content = render(document);
        store.save(document.id() + extension(), content);
    }

    protected abstract byte[] render(Document document);
    protected abstract String extension();
}

// Refined Abstraction: business variant for format.
final class MarkdownPublisher extends DocumentPublisher {
    MarkdownPublisher(DocumentStore store) {
        super(store);
    }

    @Override
    protected byte[] render(Document document) {
        String text = "# " + document.title() + "\n\n" + document.body();
        return text.getBytes(StandardCharsets.UTF_8);
    }

    @Override
    protected String extension() {
        return ".md";
    }
}

final class HtmlPublisher extends DocumentPublisher {
    HtmlPublisher(DocumentStore store) {
        super(store);
    }

    @Override
    protected byte[] render(Document document) {
        String html = "<h1>" + escape(document.title()) + "</h1>"
                + "<p>" + escape(document.body()) + "</p>";
        return html.getBytes(StandardCharsets.UTF_8);
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }

    @Override
    protected String extension() {
        return ".html";
    }
}

// Concrete Implementor: filesystem details stay here only.
final class FileDocumentStore implements DocumentStore {
    private final Path root;

    FileDocumentStore(Path root) {
        this.root = root.toAbsolutePath().normalize();
    }

    @Override
    public void save(String key, byte[] content) {
        Path target = root.resolve(key).normalize();
        if (!target.startsWith(root) || target.equals(root)) {
            throw new IllegalArgumentException("Invalid storage key");
        }

        try {
            Files.createDirectories(target.getParent());
            Files.write(target, content);
        } catch (IOException ex) {
            throw new StoreException("Unable to save document to filesystem", ex);
        }
    }
}

// Internal technical interface for the example; a real app may use a provider SDK.
interface S3Client {
    void putObject(String bucket, String key, byte[] body);
}

final class S3Exception extends RuntimeException {
    S3Exception(String message, Throwable cause) {
        super(message, cause);
    }
}

// Concrete Implementor: S3 API and configuration are kept in this class.
final class S3DocumentStore implements DocumentStore {
    private final S3Client client;
    private final String bucket;

    S3DocumentStore(S3Client client, String bucket) {
        this.client = Objects.requireNonNull(client);
        this.bucket = Objects.requireNonNull(bucket);
    }

    @Override
    public void save(String key, byte[] content) {
        try {
            client.putObject(bucket, key, content);
        } catch (S3Exception ex) {
            throw new StoreException("Unable to save document to object storage", ex);
        }
    }
}
```

Relationships in the example:

- `DocumentPublisher` is the Abstraction. It holds a `DocumentStore` and calls `save` after rendering content.
- `MarkdownPublisher` and `HtmlPublisher` are Refined Abstractions. They decide how the document is represented.
- `DocumentStore` is the Implementor. The contract only describes the action of saving content by key.
- `FileDocumentStore` and `S3DocumentStore` are Concrete Implementors. Each class knows the details of its respective backend.
- `S3Client`, the bucket, and how `putObject` is called do not appear in `DocumentPublisher` or `DocumentStore`.

### Wiring Variants at the Composition Root

The client or composition root decides which backend to use when creating objects. The snippet below is illustrative wiring; `s3Client` is initialized using the application's configuration and SDK:

```java
Document document = new Document(
        "guide-001",
        "Bridge Guide",
        "Document content..."
);

DocumentStore cloudStore = new S3DocumentStore(s3Client, "published-documents");
DocumentPublisher cloudPublisher = new MarkdownPublisher(cloudStore);
cloudPublisher.publish(document);

DocumentStore localStore = new FileDocumentStore(Paths.get("output"));
DocumentPublisher localPublisher = new MarkdownPublisher(localStore);
localPublisher.publish(document);

DocumentPublisher htmlPublisher = new HtmlPublisher(cloudStore);
htmlPublisher.publish(document);
```

These three configurations show that the two dimensions are wired independently: the same `MarkdownPublisher` can use cloud storage or the filesystem; the same `cloudStore` can accept Markdown or HTML documents. When adding a new backend, create a class implementing `DocumentStore`. When adding a new format, create a subclass of `DocumentPublisher`. Existing classes on the other dimension do not need to know about the new details.

## Designing the Implementation Contract as a Boundary

The Implementor contract is an architectural boundary. When the contract is designed properly, the abstraction has enough capability to request the work it needs without being tied to a specific technology.

### What to Put in the Contract?

Include only the operations and data that the abstraction actually needs to fulfill its responsibility. For the document storage example, `save(key, content)` may suffice. If the business needs to verify the storage location or read back a document, the contract can add corresponding operations with stable semantics, such as `find(key)` or returning a backend-neutral `StoredDocument`.

A good contract has the following characteristics:

- **Clear semantics:** operation and parameter names describe what the abstraction wants to achieve, not how a provider executes it.
- **Neutral data types:** use domain types or common language types; avoid SDK-specific request/response types.
- **Common meaningful errors:** translate technical errors into contract errors that can be understood and handled at the calling layer.
- **Just enough scope:** do not bundle unrelated capabilities into one large interface only to force every backend to implement them.
- **Independently testable:** it should be possible to create a fake or in-memory implementation to test the abstraction without connecting to a real backend.

### Details That Should Stay Inside the Concrete Implementor

| Backend Detail | Appropriate Place to Handle |
|---|---|
| SDK client, request builder, and SDK response | Concrete Implementor |
| Bucket, region, endpoint, root path, and connection configuration | Concrete Implementor or configuration injected into it |
| Provider-specific error codes and SDK exceptions | Concrete Implementor, then mapped to contract errors |
| Retries, timeouts, and protocol conversion | Concrete Implementor or its internal infrastructure components |
| Business rules such as which documents are allowed to be published | Abstraction or appropriate business layer |
| Choosing which backend to use for a use case | Composition root, factory, or application configuration |

Do not pass an `S3PutObjectRequest`, `Connection`, `HttpRequest`, or similar SDK object across the contract and let the Abstraction populate its properties. Doing so makes the interface name look neutral while the data types still lock the abstraction to a specific backend.

## Handling Errors Without Leaking Backend Details

Backends often have different error models. A cloud service may return specific error codes for authentication, rate limiting, or a missing bucket; a filesystem may throw `IOException`; an internal API may return HTTP status codes. The Abstraction should not have to know all of these error types.

The Concrete Implementor should map technical errors to a set of errors with semantics matching the contract. For instance, `StoreException` can represent a general storage failure and retain the original exception as `cause` for logging or diagnostics. If the business layer needs to distinguish meaningful situations such as document not found, insufficient permissions, or temporary unavailability, define corresponding contract error types rather than returning raw provider error codes.

This boundary also helps place policies in the right spot:

- Retries for transient protocol errors can live inside the Concrete Implementor or an infrastructure component it uses.
- Deciding whether to retry the entire business operation, notify the user, or abort the workflow belongs to the orchestration or business layer.
- Do not blindly retry non-idempotent operations. If safe retries are needed, the contract must carry enough information such as an idempotency key or operation identifier so implementations can uphold the same semantics.

## Signs That the Backend Is Leaking Across the Bridge

Review the boundary if any of the following signs appear:

- The Abstraction imports an SDK package or has to declare provider-specific exceptions.
- The Abstraction checks `instanceof S3DocumentStore` or uses `if/else` by backend name.
- The contract includes parameters such as bucket, region, connection string, or a provider request object even though the business logic does not need them.
- Every time a backend is added, Abstraction or Refined Abstraction classes have to be modified.
- The Concrete Implementor merely forwards calls without actually isolating protocol, data, and error translation.
- The contract is overly generic, such as `execute(Map<String, Object>)`, causing each backend to interpret a structure with no unified semantics on its own.

Not every piece of configuration needs to be hidden from the entire application. The composition root may need to read configuration to instantiate the right Concrete Implementor. What must be avoided is letting those details spread into business code that only needs to work with the contract.

## Testing the Collaboration Flow

Bridge can be tested at three levels:

1. **Testing the Abstraction with a fake Implementor.** The fake records keys and content sent to it, verifying that `publish` generates the right data without needing a real backend.
2. **Testing the Concrete Implementor.** Use a test environment or SDK test double to verify requests, configuration, response mapping, and backend error handling.
3. **Configuration integration testing.** Instantiate supported Abstraction–Concrete Implementor pairs to verify that wiring and the contract work together.

For example, an `InMemoryDocumentStore` can implement `DocumentStore` using a `Map<String, byte[]>`. Use it to verify that `MarkdownPublisher` saves the expected content with a `.md` extension. This test does not need to know about S3 or the filesystem. Separate tests for `S3DocumentStore` verify how the SDK is called and how service errors are translated.

## When Backends Have Different Capabilities

Not every backend supports all the same features. A local filesystem may support an atomic rename operation, while an object storage service has a different mechanism. Do not pretend every backend has the same capabilities by adding unimplementable methods or returning inconsistent results.

There are three ways to handle this depending on semantics:

- Keep in the Implementor only operations that every required implementation can fulfill with the same semantics.
- Create a separate capability contract if a group of backends has an extra capability and the client genuinely needs it.
- Split the abstraction or use case if two backend types serve fundamentally different workflows.

If capability checking is needed, model it explicitly through a pre-designed interface or capability. Avoid forcing the abstraction to probe the Concrete Implementor's type to infer capabilities.

## Key Takeaways

A Bridge collaboration flow starts from high-level behavior in the Abstraction, passes through the Implementor contract, and is translated by the Concrete Implementor into backend operations. The contract must express the abstraction's needs using neutral data types and errors. SDKs, protocols, configuration, and backend-specific error handling belong to the Concrete Implementor. When this boundary is stable, you can swap the backend by wiring in a different implementation without modifying the abstraction variants that use it.
