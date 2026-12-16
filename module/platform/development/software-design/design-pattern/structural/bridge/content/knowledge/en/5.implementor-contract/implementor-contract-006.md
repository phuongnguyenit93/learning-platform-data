# Standardizing Error Semantics Across Different Implementations

In Bridge, the abstraction invokes implementations through a shared interface. That interface only enables safe implementation swapping when concrete classes obey the same **behavioral contract**, including how errors are reported. If one implementation returns null when data is missing, another throws a vendor-specific exception, and a third silently swallows network errors, the abstraction has to handle each concrete case. The two dimensions of variation remain coupled despite having an interface.

In module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, the implementor contract must clearly describe successful operations, possible failure conditions, and the meaning of each error. Each concrete implementor is responsible for translating technical errors from its own library or infrastructure into stable semantics that the abstraction can understand.

## Why are error semantics part of the contract?

Suppose a document storage system has an abstraction **DocumentRepository** and an implementor **ObjectStore**. The system might use local disk storage, a cloud object storage service, or an in-memory fake store for testing.

Different implementations can encounter different technical failures:

- Local disk runs out of space or lacks write permissions.
- Cloud service times out, hits rate limits, or rejects authentication.
- Fake store detects duplicate keys or invalid data.

If each implementation chooses its own error types and reporting style, the abstraction cannot handle failures uniformly. The contract should define error categories at a business/technical level that every implementation can map onto.

For example, clients may need to distinguish:

| Error category | Meaning to the caller | Typical handling approach |
|---|---|---|
| **NOT_FOUND** | The requested document or key does not exist. | Report not found or execute creation flow. |
| **ACCESS_DENIED** | The caller lacks permission to perform the operation. | Report authorization error; do not auto-retry with the same credentials. |
| **UNAVAILABLE** | The store is temporarily unable to serve requests. | May retry with bounds if the operation is safe to retry. |
| **TIMEOUT** | No response was received within the allowed time limit. | Determine operation status before retrying, especially for writes. |
| **CONFLICT** | Current state conflicts with the operation's condition. | Reload state or ask the caller to resolve the conflict. |
| **INVALID_REQUEST** | Input violates the contract. | Fix data or parameters; retrying as-is does not help. |

The names and count of error categories depend on the problem domain. What matters is that each error code carries a clear, stable meaning independent of SDK exception names.

## Define the contract before writing implementations

Describe both success behavior and failure behavior. For the document repository example, the contract might specify:

1. **put(key, content)** stores content under the key. If the key already exists, the operation replaces the old content atomically.
2. **get(key)** returns the full content; if the key does not exist, throws an error with code **NOT_FOUND**.
3. **delete(key)** deletes the document; if the key does not exist, the operation is treated as successful (idempotent delete).
4. Empty keys or null content are rejected with **INVALID_REQUEST**.
5. Authentication/authorization errors are standardized as **ACCESS_DENIED**.
6. Transient infrastructure errors are standardized as **UNAVAILABLE** or **TIMEOUT**, depending on the cause the implementation can identify.
7. Every standardized error preserves the original cause when available, for logging and diagnostics without forcing callers to depend on a specific library.

Rules such as whether to overwrite or not, whether deleting a missing key is an error, and whether returned content can be null must be decided explicitly. Leaving these points open allows two implementations to compile cleanly while behaving differently.

## Designing stable error types in Java

A straightforward approach uses a domain error code and a structured shared exception. Callers can handle errors by error code without importing vendor exceptions:

~~~java
enum StoreErrorCode {
    NOT_FOUND,
    ACCESS_DENIED,
    UNAVAILABLE,
    TIMEOUT,
    CONFLICT,
    INVALID_REQUEST
}

final class StoreException extends Exception {
    private final StoreErrorCode code;

    StoreException(StoreErrorCode code, String message) {
        super(message);
        this.code = code;
    }

    StoreException(
            StoreErrorCode code,
            String message,
            Throwable cause) {
        super(message, cause);
        this.code = code;
    }

    public StoreErrorCode code() {
        return code;
    }

    public boolean isTransientFailure() {
        return code == StoreErrorCode.UNAVAILABLE
                || code == StoreErrorCode.TIMEOUT;
    }
}

interface ObjectStore {
    void put(String key, byte[] content) throws StoreException;
    byte[] get(String key) throws StoreException;
    void delete(String key) throws StoreException;
}
~~~

**StoreException** retains a stable error code and the root cause (**cause**). The **isTransientFailure()** method offers a technical hint about transience; it does not decide on its own that the caller must retry. Retrying also depends on whether the operation is safe/idempotent, backoff policy, retry limits, and the potentially unknown outcome state after a timeout.

The **ObjectStore** contract must also document the meaning of each method. For instance, **put** replaces existing content; **get** throws **StoreException** with code **NOT_FOUND**; **delete** does not raise an error merely because the key is already absent. These rules form part of the contract even though Java signatures cannot express them completely.

## Standardizing errors inside concrete implementors

Each concrete implementor knows the library or platform it uses, making it the right place to translate concrete errors into **StoreException**. The example below uses simulated exceptions to illustrate the mapping:

~~~java
class LocalDiskException extends Exception {
    LocalDiskException(String message) {
        super(message);
    }
}

final class FileMissingException extends LocalDiskException {
    FileMissingException(String message) {
        super(message);
    }
}

final class LocalDiskStore implements ObjectStore {
    @Override
    public void put(String key, byte[] content) throws StoreException {
        validate(key, content);
        try {
            writeFile(key, content);
        } catch (LocalDiskException ex) {
            throw new StoreException(
                    StoreErrorCode.UNAVAILABLE,
                    "Unable to write document to storage.",
                    ex);
        }
    }

    @Override
    public byte[] get(String key) throws StoreException {
        validateKey(key);
        try {
            return readFile(key);
        } catch (FileMissingException ex) {
            throw new StoreException(
                    StoreErrorCode.NOT_FOUND,
                    "Document not found.",
                    ex);
        } catch (LocalDiskException ex) {
            throw new StoreException(
                    StoreErrorCode.UNAVAILABLE,
                    "Unable to read document from storage.",
                    ex);
        }
    }

    @Override
    public void delete(String key) throws StoreException {
        validateKey(key);
        try {
            deleteFileIfPresent(key);
        } catch (LocalDiskException ex) {
            throw new StoreException(
                    StoreErrorCode.UNAVAILABLE,
                    "Unable to delete document from storage.",
                    ex);
        }
    }

    private void validate(String key, byte[] content)
            throws StoreException {
        validateKey(key);
        if (content == null) {
            throw new StoreException(
                    StoreErrorCode.INVALID_REQUEST,
                    "Document content must not be null.");
        }
    }

    private void validateKey(String key) throws StoreException {
        if (key == null || key.isBlank()) {
            throw new StoreException(
                    StoreErrorCode.INVALID_REQUEST,
                    "Document key must not be blank.");
        }
    }

    private void writeFile(String key, byte[] content)
            throws LocalDiskException {
        // Invoke platform file write API.
    }

    private byte[] readFile(String key) throws LocalDiskException {
        // Invoke platform file read API.
        return new byte[0];
    }

    private void deleteFileIfPresent(String key)
            throws LocalDiskException {
        // No-op if the file is already absent.
    }
}
~~~

The **FileMissingException** and **LocalDiskException** types in the example represent errors from real storage APIs; in production, replace them with the actual platform exceptions. What matters is that callers outside **LocalDiskStore** receive only **StoreException**, without needing to know operating system error names.

Cloud implementations likewise map exceptions from the cloud SDK onto the same **StoreErrorCode** values. For example, SDK authentication failures map to **ACCESS_DENIED**, rate-limiting errors map to **UNAVAILABLE** (or a dedicated **RATE_LIMITED** code if the domain needs to distinguish it), and timeout errors map to **TIMEOUT**. Avoid mapping all cloud errors to **UNAVAILABLE**, as callers would be unable to distinguish permission, data, and infrastructure errors.

## Abstraction handles the contract instead of each provider

The abstraction can apply business policies based on stable error codes. It does not need to know whether storage uses local disk or the cloud:

~~~java
import java.util.Objects;

abstract class DocumentRepository {
    private final ObjectStore store;

    protected DocumentRepository(ObjectStore store) {
        this.store = Objects.requireNonNull(store);
    }

    public final byte[] fetchDocument(String key) throws StoreException {
        return store.get(key);
    }
}

final class ContractDocumentRepository extends DocumentRepository {
    ContractDocumentRepository(ObjectStore store) {
        super(store);
    }
}
~~~

The snippet shows the abstraction using the shared error contract. In real applications, the abstraction can enrich business context, convert certain errors into domain outcomes, or coordinate fallbacks according to defined policies. When no handling is needed, let the exception propagate rather than catching and rethrowing the exact same exception without adding value.

An upper-layer caller can decide how to respond:

~~~java
try {
    byte[] content = documentRepository.fetchDocument("contract-2026");
    // Continue processing content.
} catch (StoreException ex) {
    switch (ex.code()) {
        case NOT_FOUND -> System.out.println("Document not found.");
        case ACCESS_DENIED -> System.out.println("You do not have access permission.");
        case UNAVAILABLE, TIMEOUT ->
                System.out.println("Storage is temporarily unavailable.");
        case CONFLICT ->
                System.out.println("Data has changed; please reload.");
        case INVALID_REQUEST ->
                System.out.println("Invalid request details.");
    }
}
~~~

In production applications, separate mapping errors to HTTP status codes, UI messages, or API response codes in the appropriate layer.

## Distinguishing retryable errors from errors callers must fix

Not every error should be retried. A common policy is:

| Error category | Should auto-retry? | Notes |
|---|---|---|
| **UNAVAILABLE** | Possibly, with bounds and backoff. | Infrastructure may recover; avoid creating infinite retry loops. |
| **TIMEOUT** | Only when operation safety is confirmed. | A timeout does not prove the server did not execute the operation. |
| **NOT_FOUND** | Usually no. | Retry only if there is reason to expect the resource to appear. |
| **ACCESS_DENIED** | No with the same credentials. | Credentials or permissions must be fixed. |
| **CONFLICT** | Do not repeat as-is. | Must reload or resolve the conflict. |
| **INVALID_REQUEST** | No. | Caller must fix the input. |

For write operations, a timeout can happen after the server has persisted data but before the response reaches the client. Retrying a non-idempotent operation may create duplicate records or repeated side effects. The contract must specify whether an operation is idempotent, whether idempotency keys are supported, and how callers can check state after a timeout.

Do not let the implementor perform retries silently if the retry policy belongs to the abstraction's or caller's domain logic. A concrete implementor may perform very short technical retries for safe connection errors, provided it respects agreed-upon deadlines, attempt limits, and idempotency semantics.

## Error-reporting practices that break substitutability

Certain implementation patterns pull the abstraction back into coupling with concrete classes:

| Poor practice | Consequence | Better design |
|---|---|---|
| Throwing **CloudSdkTimeoutException** directly from cloud implementor | Abstraction must import the cloud SDK. | Translate into **StoreException(TIMEOUT, ..., cause)**. |
| Returning null when not found while another implementor throws | Callers must check two behavioral styles. | Standardize **NOT_FOUND** uniformly in the contract. |
| Catching all exceptions and returning false | Loses root cause and blurs failure vs. valid result. | Throw domain error with appropriate code, preserving **cause**. |
| Using **UNAVAILABLE** for both permission and network errors | Callers may retry errors that cannot be resolved by retrying. | Map to accurate error categories and preserve diagnostic info. |
| Putting provider names in public error codes | Domain API leaks infrastructure details. | Use semantic codes that callers need to act on. |
| Swallowing exceptions or only logging and continuing as success | Abstraction cannot tell the operation failed. | Report failure per contract or return structured failure result. |

Preserving **cause** is helpful for logging and diagnostics. However, never expose raw SDK or operating system error messages directly to end users; messages may contain internal paths, configuration details, or sensitive data.

## Contract testing for all implementations

A contract test suite verifies that every concrete implementor obeys the same behavior. Instead of testing each class solely against separate assumptions, run the same test suite across all implementations.

For example, define a factory method per implementor and share the assertions:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;

abstract class ObjectStoreContractTest {
    protected abstract ObjectStore createStore();

    @Test
    void getMissingKeyMustReportNotFound() {
        ObjectStore store = createStore();

        StoreException ex = assertThrows(
                StoreException.class,
                () -> store.get("missing-document"));

        assertEquals(StoreErrorCode.NOT_FOUND, ex.code());
    }

    @Test
    void putThenGetReturnsExactContent() throws StoreException {
        ObjectStore store = createStore();
        byte[] expected = "content".getBytes(StandardCharsets.UTF_8);

        store.put("document-1", expected);

        assertArrayEquals(expected, store.get("document-1"));
    }

    @Test
    void deleteMissingKeyStillSucceeds() throws StoreException {
        ObjectStore store = createStore();

        assertDoesNotThrow(() -> store.delete("missing-document"));
    }
}
~~~

Each concrete implementation provides a subclass of the contract test suite—such as **LocalDiskStoreContractTest** and **CloudObjectStoreContractTest**—implementing only **createStore()** and resource setup. For real cloud stores, use a test account or emulator; never let contract tests accidentally touch production data.

Beyond success and **NOT_FOUND** checks, the contract suite should cover:

- Invalid inputs always report **INVALID_REQUEST**.
- Permission errors map to **ACCESS_DENIED**.
- Transient failures preserve the proper code and root cause.
- Overwrite rules, idempotent deletes, and atomicity behave consistently across implementors.
- Test resources are cleaned up even when assertions fail.

Contract tests do not replace integration tests for the SDK or filesystem. They verify that from the caller's perspective, implementations share identical semantics; integration tests verify mapping real infrastructure failures onto the domain contract.

## Error contract design checklist

Before adding a new concrete implementor, verify:

1. Does every operation clearly describe success outcomes and failure conditions?
2. Do error codes have stable meanings independent of any vendor?
3. Are not-found, permission, input, conflict, and infrastructure errors distinguished?
4. Do exceptions preserve root causes for diagnostics?
5. Are retryability and idempotency specified clearly enough?
6. Does the new implementation translate its own errors onto the shared contract?
7. Does the same contract test suite run across all implementors?
8. Can callers swap implementations without branching on class names or SDKs?

A sound error contract makes Bridge implementation substitution reliable. The abstraction needs to understand only shared semantics; each concrete implementor takes responsibility for translating its platform's behavior and failures onto that contract. As a result, adding or swapping implementations does not force business logic to learn how each provider represents errors.
