# Preventing Backend-Specific Types, Exceptions, and Resources from Leaking Through the Contract

In the Bridge pattern, **Implementor** is the contract that Abstraction calls to execute foundational operations. This contract determines how genuinely independent the two dimensions of variation remain. If the Implementor interface exposes data types, exceptions, or resource objects proprietary to a single backend, the Abstraction gradually becomes coupled to that backend even though it calls through an interface.

For example, a `DocumentService` should not return `S3Object`, accept `PutObjectRequest`, or force clients to handle `AmazonS3Exception`. Those types belong to a specific storage SDK. Switching from object storage to a filesystem or another provider would force changes on clients and abstractions alike. A sound Bridge contract expresses business capabilities with stable data types, application-level meaningful exceptions, and clear resource-ownership rules.

## 1. The Implementor contract is an architectural boundary

Implementor is not merely a place to declare a few methods so classes can connect. It is the boundary between high-level behavior and concrete execution. Everything crossing this boundary can become a dependency of the Abstraction.

A neutral contract should answer three questions:

1. **What data is exchanged?** Use business-domain types or deliberately chosen universal platform types.
2. **How are errors represented?** Use stable exceptions or error codes with semantics the application understands.
3. **Who owns resources and for how long?** State explicitly which side opens, closes, retains, and releases streams, connections, sessions, or handles.

These three questions are interconnected. An interface with neutral parameter types that returns a response containing an SDK-managed stream still leaks backend lifecycle. Likewise, an interface without SDK types that throws raw driver exceptions still couples callers to the underlying technology.

## 2. Keep backend types out of signatures

Suppose an application stores documents. An interface tied directly to an SDK might look like this:

```java
// Design bound to a specific storage provider.
interface S3DocumentAccess {
    PutObjectResponse save(PutObjectRequest request);
    ResponseInputStream<GetObjectResponse> open(GetObjectRequest request);
}
```

The Abstraction must know how to build requests, read responses, and handle SDK-specific streams. A filesystem-based implementation cannot implement this contract naturally. Switching backends ripples out beyond the ConcreteImplementor.

Instead, describe operations around application needs:

```java
interface DocumentStore {
    void save(DocumentId id, byte[] content, MediaType mediaType);

    void copyTo(DocumentId id, OutputStream destination)
            throws IOException;
}
```

`DocumentId` and `MediaType` are application value types; `byte[]`, `OutputStream`, and `IOException` are universal Java types. The contract makes no mention of requests, responses, object keys, file descriptors, or SDK types. If metadata is needed, define a small result type such as `StoredDocumentInfo` with stable fields like identifier, content type, size, and storage timestamp.

Value type example:

```java
record DocumentId(String value) {
    DocumentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Document id is required");
        }
    }
}

record MediaType(String value) {
    MediaType {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Media type is required");
        }
    }
}
```

These types express application concepts rather than reflecting a provider's internal structure. Each ConcreteImplementor translates `DocumentId` into a path, object key, or record key appropriate for its backend.

Not every library type must be excluded. A standard Java type such as `InputStream`, `OutputStream`, `Duration`, or `URI` can be suitable if its semantics and lifecycle are explicitly specified. What must be avoided is letting the public contract depend on types meaningful only to one driver, SDK, or specific platform. Also think carefully before using generic types like `Map<String, Object>`: they avoid importing SDKs yet often strip structure from the contract and push type casting onto callers.

## 3. Translate backend exceptions into application-level errors

Each backend typically has its own error hierarchy. One SDK may throw `S3Exception`, a JDBC driver throws `SQLException`, and a file library may throw various `IOException` subclasses. If those exceptions pass straight through the Implementor, the Abstraction must know which backend is running to decide how to handle them.

Identify the failure situations the application genuinely needs to distinguish, for example:

- Document does not exist.
- Data or identifier is invalid.
- Storage resource is temporarily unavailable.
- Capacity or quota limit has been reached.
- An unclassified internal error.

Then represent them using neutral domain exceptions or error codes:

```java
enum StoreFailure {
    NOT_FOUND,
    UNAVAILABLE,
    CAPACITY_EXCEEDED,
    INVALID_CONTENT,
    INTERNAL
}

class DocumentStoreException extends RuntimeException {
    private final StoreFailure failure;
    private final boolean retryable;

    DocumentStoreException(
            StoreFailure failure,
            boolean retryable,
            String message) {
        super(message);
        this.failure = failure;
        this.retryable = retryable;
    }

    public StoreFailure failure() {
        return failure;
    }

    public boolean retryable() {
        return retryable;
    }
}

final class DocumentNotFoundException extends DocumentStoreException {
    DocumentNotFoundException(DocumentId id) {
        super(StoreFailure.NOT_FOUND, false,
                "Document not found: " + id.value());
    }
}
```

Callers can handle `NOT_FOUND` distinctly without knowing which status code the backend returned. What matters is that callers react according to business meaning and retry policy, not SDK class names.

ConcreteImplementors are responsible for mapping errors:

```java
final class ObjectStorageDocumentStore implements DocumentStore {
    private final ObjectStorageClient client;

    ObjectStorageDocumentStore(ObjectStorageClient client) {
        this.client = client;
    }

    @Override
    public void save(DocumentId id, byte[] content, MediaType mediaType) {
        try {
            client.put(id.value(), content, mediaType.value());
        } catch (ObjectStorageNotFound e) {
            throw new DocumentNotFoundException(id);
        } catch (ObjectStorageThrottled e) {
            // Log internal details; caller receives a neutral error.
            throw new DocumentStoreException(
                    StoreFailure.UNAVAILABLE, true,
                    "Document storage is temporarily unavailable");
        } catch (ObjectStorageFailure e) {
            // Do not expose vendor exception types on the public contract.
            throw new DocumentStoreException(
                    StoreFailure.INTERNAL, false,
                    "Could not store document");
        }
    }

    @Override
    public void copyTo(DocumentId id, OutputStream destination)
            throws IOException {
        // Illustrative code: client opens a backend stream and the implementation
        // must close that stream after copying.
        try (InputStream source = client.open(id.value())) {
            source.transferTo(destination);
        } catch (ObjectStorageNotFound e) {
            throw new DocumentNotFoundException(id);
        } catch (ObjectStorageFailure e) {
            throw new DocumentStoreException(
                    StoreFailure.UNAVAILABLE, true,
                    "Could not read document from storage");
        }
    }
}
```

`ObjectStorageClient`, `ObjectStorageNotFound`, and `ObjectStorageFailure` here are illustrative names for a backend's proprietary API; they appear only inside ConcreteImplementor. In production code, catch the exact exceptions declared by the real SDK and place the mapping right at the boundary.

### Should the original exception be kept as cause?

In Java, `throw new DocumentStoreException(message, vendorException)` preserves the backend exception in the `getCause()` chain. This helps diagnostics, though callers could still access and depend on the vendor type. If the goal is strict isolation, log the original exception to internal logs or observability systems, then throw a neutral error without exposing that cause. If the application accepts keeping the cause for operational diagnostics, treat `cause` strictly as diagnostic detail and never let business logic inspect its type.

Do not collapse all errors into a single generic exception. Otherwise, clients cannot distinguish transient retryable failures from invalid input or missing resources. A good contract retains the necessary semantics while stripping vendor-specific details.

## 4. Manage resources without exposing backend objects

Some backend APIs return objects representing open resources: object storage response streams, database cursors or result sets, driver sessions, file handles, or library transactions. If the Implementor returns these objects to the Abstraction, callers must know how and when to close them according to backend rules.

For instance, the following API creates lifecycle issues:

```java
// Avoid: caller must know how to close an SDK-owned response.
VendorObjectResponse open(DocumentId id);
```

There are two common design approaches to keep resources inside the ConcreteImplementor.

**Approach 1: complete the operation within a single call.** For bounded-size content, return `byte[]` or an immutable value. The backend opens, reads, and closes the resource before returning. This approach is simple, though size limits are needed to avoid excessive memory usage.

**Approach 2: the caller provides a universal destination or source.** For instance, `copyTo(id, destination)` above lets the backend open and close its own source. The contract must state clearly:

- `DocumentStore` owns the source stream opened by the backend and must close it, even if copying fails.
- The caller owns `OutputStream destination`; the implementation does not close this stream.
- The caller must keep `destination` writable for the duration of the call.
- Business errors are represented by neutral exceptions; output-writing errors can be declared with standard `IOException`.

For large writes, you can design a method accepting a standard `InputStream`:

```java
void saveFrom(DocumentId id, InputStream source, MediaType mediaType)
        throws IOException;
```

In this contract, the caller owns and closes `source`; ConcreteImplementor owns the backend-created destination resource and closes it upon completion. The rule must be documented explicitly because a Java signature alone does not indicate who is responsible for closing streams.

Avoid returning proprietary SDK connections, sessions, transactions, cursors, or streams if clients do not genuinely need to manage those resources. If a use case strictly requires a multi-step operation, provide a dedicated resource abstraction with an explicit `AutoCloseable` contract, or use a callback to scope usage. Do not pass raw backend objects outward simply because it is convenient for the implementation.

## 5. Example of proper dependency flow in Bridge

Suppose the high-level abstraction is `DocumentArchive`. It uses `DocumentStore` to store and read documents. A refined abstraction can add backup policies, while concrete implementors can be local storage or object storage.

```mermaid
classDiagram
    class DocumentArchive {
        -DocumentStore store
        +archive(id, content, type)
        +restore(id, destination)
    }
    class DocumentStore {
        <<interface>>
        +save(id, content, mediaType)
        +copyTo(id, destination)
    }
    class LocalDocumentStore
    class ObjectStorageDocumentStore
    class AuditedDocumentArchive

    DocumentArchive --> DocumentStore : delegates
    DocumentStore <|.. LocalDocumentStore
    DocumentStore <|.. ObjectStorageDocumentStore
    DocumentArchive <|-- AuditedDocumentArchive
```

In this structure:

- `DocumentArchive` knows the neutral operations `save` and `copyTo`.
- `LocalDocumentStore` can use `Path`, `Files`, and `FileChannel` internally.
- `ObjectStorageDocumentStore` can use requests, responses, SDK clients, and response streams internally.
- Both ConcreteImplementors translate their own errors into errors published by the `DocumentStore` contract.
- `AuditedDocumentArchive` extends high-level behavior without needing to know which backend is active.

When switching the backend from local storage to object storage, the composition root swaps the implementation. `DocumentArchive` and `AuditedDocumentArchive` continue working against the same contract. This is the direct payoff of keeping the Implementor boundary neutral.

## 6. Signs that a contract is leaking backend details

Re-examine the interface if you encounter any of the following signs:

| Sign | Why it is problematic | How to address it |
|---|---|---|
| Signatures contain types from an SDK or driver package | Callers become bound to a specific library | Replace with domain types or standard types with clear semantics |
| Callers catch vendor exceptions for business decisions | High-level logic knows which backend is running | Map onto neutral exceptions or error codes |
| Returning backend responses, cursors, sessions, or streams | Callers must manage lifecycle via vendor rules | Close resources inside the implementation or scope with callbacks |
| Returning `Map<String, Object>` with vendor field names | Contract lacks structure and still leaks schema | Create DTOs/value objects with well-defined fields |
| Interface has many methods supported by only one backend | Abstraction is dragged into proprietary capabilities | Split into capability interfaces or create a specialized abstraction |
| Callers close resources opened by the implementation | Ownership is ambiguous and prone to leaks | Specify owner, closing timing, and error behavior explicitly |

Not every backend difference needs to be hidden. If the application genuinely needs a specialized feature, model it as a named capability with its own contract, and supply it only to the appropriate abstraction. Avoid quietly slipping optional parameters or secret configuration strings into the shared interface.

## 7. Contract design and review process

When creating or refactoring an Implementor, follow this sequence:

1. **Write down the abstraction's needs.** List the operations and data the high-level behavior truly needs—do not start from the SDK's API.
2. **Choose stable data types.** Prefer business-domain types, value objects, and standard types with universal semantics. Never put vendor requests/responses or models in signatures.
3. **Define errors in application semantics.** Categorize errors clients must handle, retry policies, and unrecoverable scenarios.
4. **Specify resource ownership.** For each stream, connection, session, or handle, record who opens it, who closes it, its usage scope, and behavior on error.
5. **Map inside ConcreteImplementor.** Translate backend-specific data types, exceptions, and lifecycles right at the implementation boundary.
6. **Test with a second implementation.** Try another backend or a test fake. If you have to add vendor types to the interface or edit the abstraction, the contract may be over-coupled.
7. **Test contract and failure paths.** Confirm implementations uniformly honor outcomes, exceptions, ownership, and failure behavior.

A useful contract test does more than verify that `save()` succeeds. It must verify that data can be read back, invalid IDs raise the proper error type, missing documents are represented consistently, transient failures can be recognized, and internal resources are closed even when operations fail. For `copyTo`, also verify that the caller's `destination` remains open after the method completes.

## 8. Checklist before accepting an Implementor

- [ ] No backend-specific request, response, exception, or resource types appear in public signatures.
- [ ] Exchanged types express business concepts or are deliberately chosen standard types.
- [ ] Public exceptions represent meanings the application can act upon; callers are not forced to inspect vendor types.
- [ ] Policy for keeping or stripping vendor exception `cause` is clearly defined.
- [ ] Every resource has a clear owner and closing point.
- [ ] Callers do not have to close resources opened by ConcreteImplementor unless the public contract explicitly states ownership transfer.
- [ ] Another implementation can conform to the interface without emulating the current backend's API.
- [ ] Contract tests cover outcomes, errors, and resource lifecycles.

The Implementor contract is the junction that determines whether Bridge truly decouples abstraction from implementation. Keeping data types neutral, translating errors at the boundary, and specifying resource lifecycles allow both sides to evolve independently while keeping high-level code readable, testable, and less locked into any single vendor.
