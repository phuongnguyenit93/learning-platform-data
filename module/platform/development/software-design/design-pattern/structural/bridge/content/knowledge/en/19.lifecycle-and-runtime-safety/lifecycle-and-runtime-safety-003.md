# Translating Technical Exceptions into Meaningful Abstraction-Level Errors

In Bridge, the Abstraction calls the Implementor through a stable contract. If a ConcreteImplementor lets exceptions specific to an SDK, driver, or operating system leak through the contract, the Abstraction will have to know backend details to handle errors. When switching backends, error-handling logic may also have to change, weakening the independence that Bridge is meant to provide.

Translate technical exceptions into meaningful errors at the ConcreteImplementor boundary. For example, a timeout from a storage SDK can become `StoreTemporarilyUnavailableException`; a provider quota error can become `StoreQuotaExceededException`. The Abstraction handles only situations meaningful to its function, without needing to import exception types from each vendor.

## 1. Why Not Let Backend Exceptions Pass Through Bridge?

Suppose `Report` uses the `ReportStore` interface to store reports. A cloud storage implementation calls an SDK and may throw exceptions such as `CloudTimeoutException`, `CloudQuotaException`, or `CloudAuthorizationException`. A local storage implementation may throw `IOException` or `AccessDeniedException`.

If `Report` catches all of those exception types directly, it must know which library the backend uses and distinguish how each library represents the same situation. When adding a third backend, the Abstraction needs to be updated again. This is an inverted dependency on implementation details.

Example of an undesirable boundary:

```java
try {
    store.save(reportId, content);
} catch (CloudTimeoutException e) {
    // Understands only a specific SDK's error.
} catch (IOException e) {
    // Understands only another backend's error.
}
```

The Abstraction should handle more stable semantics:

- The storage repository is temporarily unavailable.
- Storage capacity or quota has been exhausted.
- The application is not permitted to save documents.
- A save operation failed for an unclassified reason.

These error categories are meaningful to the report-storing contract, regardless of whether the backend is cloud storage, a filesystem, or a database.

## 2. Distinguishing Technical Exceptions from Abstraction-Level Errors

Technical exceptions describe how a library or platform reports failures. Abstraction-level errors describe what the caller needs to know to decide the next step.

| Technical Exception | Meaning at `ReportStore` Level | Possible Handling Direction |
|---|---|---|
| Storage service timeout | Store temporarily unavailable | May retry if the operation is safe and the prior call's outcome is not ambiguous |
| Quota error from provider | Out of capacity or quota | Reduce data, free space, or request a quota increase |
| Authentication/authorization error from SDK | Writing not permitted | Check credentials or permissions; do not retry continuously |
| Unclassified I/O error | Save operation failed | Log the error and decide based on context; do not assume retryability |
| Endpoint configuration error | Backend is not validly configured | Fix configuration or reject application startup |

Do not map exceptions mechanically by name. You must understand the semantics of the error in the library and decide whether the abstraction needs to distinguish it. Two differently named technical exceptions may map to the same abstraction error; one general technical exception may need to be classified based on an error code or specific status.

## 3. Defining a Neutral Error Contract

The Implementor contract can declare an application-specific exception hierarchy. These exceptions do not depend on any SDK or driver.

```java
abstract class ReportStoreException extends Exception {
    private final boolean retryable;

    protected ReportStoreException(
            String message, boolean retryable, Throwable cause) {
        super(message, cause);
        this.retryable = retryable;
    }

    public final boolean isRetryable() {
        return retryable;
    }
}

final class StoreTemporarilyUnavailableException
        extends ReportStoreException {
    StoreTemporarilyUnavailableException(
            String message, boolean retryable, Throwable cause) {
        super(message, retryable, cause);
    }
}

final class StoreQuotaExceededException extends ReportStoreException {
    StoreQuotaExceededException(String message, Throwable cause) {
        super(message, false, cause);
    }
}

final class StoreAccessDeniedException extends ReportStoreException {
    StoreAccessDeniedException(String message, Throwable cause) {
        super(message, false, cause);
    }
}

final class StoreOperationException extends ReportStoreException {
    StoreOperationException(String message, Throwable cause) {
        super(message, false, cause);
    }
}
```

`isRetryable()` is a semantic hint at the contract level, not a promise that the caller must retry. For example, a timeout can be marked retryable if the backend knows the operation can be safely retried. Quota and access-permission errors will not succeed just by calling again, so they are not marked retryable.

The Implementor interface declares these neutral errors:

```java
interface ReportStore {
    void save(String reportId, byte[] content)
            throws ReportStoreException;
}
```

`Report` depends only on `ReportStore` and `ReportStoreException`. When using checked exceptions, the caller must handle or redeclare them; this is an appropriate choice when storage failures are an expected part of the contract. For an API choosing unchecked exceptions, still preserve clear error types and semantics instead of turning every error into a generic `RuntimeException`.

## 4. Translating SDK Exceptions in the ConcreteImplementor

The ConcreteImplementor is the right boundary to translate technical errors. The following example uses simulated classes `CloudSdkException`, `CloudTimeoutException`, `CloudQuotaException`, and `CloudAuthorizationException` for illustration. In a real project, replace them with the exception types and error codes of the SDK in use.

```java
// The following exceptions represent vendor-specific errors for illustration.
class CloudSdkException extends Exception {
    CloudSdkException(String message) {
        super(message);
    }
}

final class CloudTimeoutException extends CloudSdkException {
    CloudTimeoutException(String message) {
        super(message);
    }
}

final class CloudQuotaException extends CloudSdkException {
    CloudQuotaException(String message) {
        super(message);
    }
}

final class CloudAuthorizationException extends CloudSdkException {
    CloudAuthorizationException(String message) {
        super(message);
    }
}

interface CloudArchiveClient {
    void put(String key, byte[] content) throws CloudSdkException;
}

final class CloudReportStore implements ReportStore {
    private final CloudArchiveClient client;

    CloudReportStore(CloudArchiveClient client) {
        this.client = java.util.Objects.requireNonNull(client, "client");
    }

    @Override
    public void save(String reportId, byte[] content)
            throws ReportStoreException {
        try {
            client.put(reportId, content);
        } catch (CloudTimeoutException e) {
            // This example uses a stable reportId as an idempotent PUT key.
            throw new StoreTemporarilyUnavailableException(
                    "Report storage is temporarily unavailable", true, e);
        } catch (CloudQuotaException e) {
            throw new StoreQuotaExceededException(
                    "Report storage quota has been exceeded", e);
        } catch (CloudAuthorizationException e) {
            throw new StoreAccessDeniedException(
                    "The application cannot write to report storage", e);
        } catch (CloudSdkException e) {
            throw new StoreOperationException(
                    "The report could not be stored", e);
        }
    }
}
```

Specific catch blocks must appear before catching the superclass `CloudSdkException`. If the superclass is caught first, the specific branches will fail to compile or never execute. The new exception preserves the original cause for diagnosis, while the public message describes the situation at the report-storage level.

A `LocalReportStore` must also map filesystem errors according to the same contract. For example, access-permission errors can be translated to `StoreAccessDeniedException`; unclassified I/O errors can be translated to `StoreOperationException`. Map to `StoreTemporarilyUnavailableException` only when there is evidence the error is truly transient. Not every `IOException` is retryable.

## 5. The Abstraction Handles Errors by Functional Meaning

Once every ConcreteImplementor conforms to the common error contract, the Abstraction can handle errors without knowing the concrete backend. Errors can be allowed to propagate to the caller if the caller is the best place to decide. Or the Abstraction can translate them into use-case errors if it wants to provide a higher-level API.

For example, `ReportPublisher` exposes errors according to the semantics of publishing:

```java
enum PublishFailure {
    TEMPORARILY_UNAVAILABLE,
    STORAGE_LIMIT_REACHED,
    PERMISSION_DENIED,
    UNKNOWN
}

final class ReportPublishException extends Exception {
    private final PublishFailure failure;
    private final boolean retryable;

    ReportPublishException(
            PublishFailure failure,
            boolean retryable,
            String message,
            Throwable cause) {
        super(message, cause);
        this.failure = failure;
        this.retryable = retryable;
    }

    public PublishFailure failure() {
        return failure;
    }

    public boolean isRetryable() {
        return retryable;
    }
}

final class ReportPublisher {
    private final ReportStore store;

    ReportPublisher(ReportStore store) {
        this.store = java.util.Objects.requireNonNull(store, "store");
    }

    public void publish(String reportId, byte[] content)
            throws ReportPublishException {
        try {
            store.save(reportId, content);
        } catch (StoreTemporarilyUnavailableException e) {
            throw new ReportPublishException(
                    PublishFailure.TEMPORARILY_UNAVAILABLE,
                    e.isRetryable(),
                    "The report service is temporarily unavailable", e);
        } catch (StoreQuotaExceededException e) {
            throw new ReportPublishException(
                    PublishFailure.STORAGE_LIMIT_REACHED,
                    false, "The report cannot be published because storage is full", e);
        } catch (StoreAccessDeniedException e) {
            throw new ReportPublishException(
                    PublishFailure.PERMISSION_DENIED,
                    false, "The application is not allowed to publish this report", e);
        } catch (ReportStoreException e) {
            throw new ReportPublishException(
                    PublishFailure.UNKNOWN,
                    false, "The report could not be published", e);
        }
    }
}
```

Here there are two clear boundaries:

1. `CloudReportStore` translates SDK errors into errors belonging to the `ReportStore` contract.
2. `ReportPublisher` translates storage errors into errors of the report-publishing use case.

Not every system needs two translation layers. If `ReportStoreException` is already an appropriate error contract for the caller, the Abstraction can simply let those exceptions propagate. Add another exception layer only when it creates useful semantics for a higher-level API.

## 6. Preserving the Cause and Diagnostic Information

When translating exceptions, it is usually good practice to preserve the original exception as the `cause`:

```java
throw new StoreTemporarilyUnavailableException(
        "Report storage is temporarily unavailable", true, sdkException);
```

This enables logs or observability tools to trace back to the technical root cause when needed. However, distinguish two things:

- **Contract for the caller:** error type, stable message, retryability, and necessary business data.
- **Internal diagnostic information:** SDK exception, response code, endpoint, request ID, stack trace, and technical metadata.

Do not include credentials, access tokens, sensitive report content, or personal data in messages or logs. If the preserved cause contains sensitive data, ensure appropriate log access permissions and retention policies. Some systems choose to log the original exception internally and omit exposing the cause to external callers; that is an intentional architectural decision.

Do not replace the original exception with a generic message without keeping any diagnostic information. When a backend fails in production, losing the cause significantly increases root-cause investigation time. Conversely, do not require the Abstraction to inspect `getCause()` and cast it back to a vendor exception; doing so recreates the exact coupling we just removed.

## 7. Do Not Lump All Errors into a Generic Exception or Swallow Errors

The following patterns usually make the contract unhelpful:

```java
// Avoid: loses semantics and original error details.
try {
    client.put(key, content);
} catch (Exception e) {
    throw new RuntimeException("Failed");
}

// Avoid: caller believes the operation succeeded even though saving failed.
try {
    client.put(key, content);
} catch (CloudSdkException e) {
    // ignore
}
```

Do not arbitrarily catch `Exception` or `Throwable`. Do not turn programming bugs such as `NullPointerException` or `IllegalArgumentException` caused by internal defects into generic backend errors if that is not a situation covered by the contract. Catch only exceptions that the implementation can understand and map on a sound basis.

If a broad exception class must be caught at a boundary to protect the API, preserve the cause, distinguish known errors from unclassified errors, and do not hide severe system failures. Do not return default values such as `true`, `false`, or an empty string when the save operation actually failed.

## 8. Retries Must Be Based on Semantics, Not Just Exception Type

An exception marked retryable does not mean the caller is always allowed to call again immediately. Before retrying, consider:

- Is the error genuinely transient?
- Could the backend have already completed the operation even though the response was lost?
- Is the operation idempotent, or is there an idempotency key to prevent duplicate records?
- Are there attempt limits, wait times, exponential backoff, and jitter?
- Does the total retry duration stay within the request deadline?

For example, a timeout when saving a report can occur after the backend has already written successfully but before the client receives the response. Retrying with a stable ID and an idempotent upsert operation can be safe; retrying a create operation without an idempotency key can produce duplicates.

Do not continuously retry `StoreQuotaExceededException` or `StoreAccessDeniedException`. These errors require changing inputs, quotas, or access permissions. Also, do not mark every generic error as retryable just so a retry layer can decide for itself.

## 9. Managing Resources During Exception Translation

Exception translation must not drop resource-release responsibilities. If a ConcreteImplementor opens a stream, response, or connection, use `try-with-resources` or an equivalent mechanism to close the resource even when the operation raises an error.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

interface CloudArchiveReader {
    InputStream open(String key) throws CloudSdkException;
}

final class CloudReportReader {
    private final CloudArchiveReader client;

    CloudReportReader(CloudArchiveReader client) {
        this.client = java.util.Objects.requireNonNull(client, "client");
    }

    void copyTo(String reportId, OutputStream destination)
            throws ReportStoreException {
      try (InputStream source = client.open(reportId)) {
        source.transferTo(destination);
      } catch (CloudTimeoutException e) {
        throw new StoreTemporarilyUnavailableException(
                "Report storage timed out while reading", false, e);
      } catch (CloudSdkException e) {
        throw new StoreOperationException(
                "The report could not be read", e);
      } catch (IOException e) {
        throw new StoreOperationException(
                "The report could not be copied to the destination", e);
      }
    }
}
```

This example assumes `client.open()` and the source stream belong to the ConcreteImplementor; the implementation closes the source stream. `destination` is passed in by the caller, so the implementation does not close it. In a real API, clearly document who owns each resource and which exceptions may occur at each step. If `close()` also fails while handling another error, Java preserves the close error as a suppressed exception; keeping the cause allows diagnostic tools to access that information.

A read timeout in this example is marked non-retryable because there is no guarantee that reading can be safely repeated across every backend (for instance, partial data may already have been written to `destination`). Writing in the earlier example was marked retryable because it assumes `reportId` is a stable key and `put` is idempotent. In real systems, rely on the service contract and outcome state; do not infer retry safety solely from the name `TimeoutException`.

## 10. Testing Exception Mapping

Tests should operate at two levels:

1. **Implementor contract tests:** verify that each backend translates technical errors into the right neutral exception type.
2. **Abstraction unit tests:** verify that the Abstraction reacts properly to contract error types, without knowing about the SDK or driver.

Example testing `CloudReportStore` with a fake client:

```java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

final class FailingCloudClient implements CloudArchiveClient {
    private final CloudSdkException failure;

    FailingCloudClient(CloudSdkException failure) {
        this.failure = failure;
    }

    @Override
    public void put(String key, byte[] content) throws CloudSdkException {
        throw failure;
    }
}

class CloudReportStoreTest {
    @Test
    void translatesTimeoutAndPreservesCause() {
        CloudTimeoutException technicalError =
                new CloudTimeoutException("simulated timeout");
        ReportStore store = new CloudReportStore(
                new FailingCloudClient(technicalError));

        try {
            store.save("report-42", new byte[] {1, 2, 3});
        } catch (ReportStoreException error) {
            assertInstanceOf(
                    StoreTemporarilyUnavailableException.class, error);
            assertTrue(error.isRetryable());
            assertSame(technicalError, error.getCause());
            return;
        }

        throw new AssertionError("Expected a translated store exception");
    }
}
```

The test verifies three things: the timeout is translated into a temporary contract-level error; the retryable flag has the right value; and the cause remains the original technical exception. Similar tests can be added for quota, authorization, and unclassified SDK errors.

In Abstraction unit tests, use a fake `ReportStore` that throws `StoreQuotaExceededException` or `StoreAccessDeniedException`, then assert that the caller receives the appropriate result or error. That test does not need to instantiate `CloudArchiveClient` and does not need to import any SDK types. This proves that the abstraction is isolated from the backend.

## 11. Common Mistakes When Mapping Exceptions

| Mistake | Consequence | Fix |
|---|---|---|
| Letting vendor exceptions pass through the Implementor interface | Abstraction depends on SDK/driver | Map at ConcreteImplementor |
| Mapping every error to `StoreOperationException` | Caller cannot distinguish timeout, quota, and permissions | Preserve error types meaningful to the caller |
| Marking all errors as retryable | May repeat futile operations or create duplicate data | Mark only well-founded transient errors |
| Dropping the cause when creating a new exception | Loses stack trace and diagnostic details | Preserve the cause or log internally safely |
| Catching `Exception` and continuing as success | Hides errors and creates inconsistent state | Throw a neutral error or handle explicitly |
| Abstraction inspects `getCause()`'s type | Vendor dependency sneaks back in through the back door | Use neutral exception types and contract metadata |
| Closing resources in the caller even though the backend opened them | Unclear lifecycle, prone to leaks | Define ownership and close inside the implementation |
| Retrying timeouts without considering idempotency | May save duplicates when the first attempt succeeded | Use stable IDs or idempotency keys and a retry policy |

## 12. Design and Review Workflow

1. **List possible technical errors.** Check backend APIs, drivers, I/O, and resource lifecycles to identify failure points.
2. **Group by contract meaning.** Select the situations that the Abstraction or caller genuinely needs to distinguish.
3. **Define neutral exceptions.** Name them semantically, such as temporarily unavailable, quota exceeded, or permission denied.
4. **Map at ConcreteImplementor.** Catch known technical exceptions and translate them into contract errors; preserve the cause when appropriate.
5. **Decide policy at the right layer.** The Implementor classifies backend errors; the Abstraction or caller decides the business response, retry, or error reporting.
6. **Specify resource handling.** Determine who opens, who closes, and how to handle errors during reading, writing, or closing resources.
7. **Test both mapping and reaction.** Contract tests verify the ConcreteImplementor; unit tests verify the Abstraction with fakes.
8. **Review independence.** Ensure no vendor exception types appear in the Abstraction's public signatures or logic.

## 13. Review Checklist

- [ ] The Implementor interface declares no SDK-, driver-, or OS-specific exceptions.
- [ ] Public exceptions describe situations meaningful to the abstraction or caller.
- [ ] ConcreteImplementor maps technical errors at the implementation boundary.
- [ ] New exceptions preserve the cause or follow clear internal diagnostic logging rules.
- [ ] The retryable flag reflects only justified transient errors and safely repeatable operations.
- [ ] Quota, permission, and configuration errors are not retried indefinitely.
- [ ] Errors are not swallowed, and programming bugs are not arbitrarily turned into backend errors.
- [ ] Resource ownership and lifecycle are preserved properly when exceptions occur.
- [ ] Contract tests verify mapping; unit tests verify the Abstraction has no vendor-type dependencies.

Translating exceptions at the ConcreteImplementor boundary helps Bridge keep a stable contract even when the backend changes libraries or platforms. The Abstraction receives meaningful errors to decide behavior, while technical details needed for diagnosis remain preserved under safe rules. When error classification, retries, and resource lifecycles are clearly designed, implementation substitutability does not compromise runtime reliability.
