# Handling Partial Failures When a High-Level Behavior Consists of Multiple Implementation Operations

In the **Bridge** pattern, the abstraction holds a reference to the implementation contract and delegates underlying operations to a concrete implementor. A high-level behavior sometimes consists of multiple sequential implementation operations: preparing resources, writing data, verifying, activating, and cleaning up. If one step fails after earlier steps have already produced effects, the system can be left in a **partially completed** state.

Bridge decouples business logic from execution technology, but the pattern itself does not create transactions, rollbacks, or atomicity. To handle failures safely, you must define the operation lifecycle, which states have been recorded, which operations can be repeated, which steps can be compensated, and how to handle uncertainty when it is unknown whether the backend has committed.

This lesson uses a software package release workflow as an example. The abstraction decides release policy; the implementation may store packages on a filesystem or object storage. Both backends must fulfill the shared contract, though how they prepare, write, verify, and activate resources may differ.

## 1. Recognizing Partial Failures in a High-Level Behavior

Suppose a `publish()` command performs these steps:

1. Prepare temporary staging storage.
2. Write the release package content.
3. Verify checksum and metadata.
4. Activate the new version so users can access it.
5. Clean up temporary resources or old versions per policy.

If the write step fails, the staging area may already exist. If the activation step times out, the backend may have activated successfully while the response failed to reach the application. If cleanup fails, the new version may already be live while temporary resources remain.

```mermaid
flowchart TD
    A[Publish request] --> B[Prepare]
    B --> C[Write]
    C --> D[Verify]
    D --> E[Activate]
    E --> F[Cleanup]
    F --> G[Completed]
    B -. error .-> X[Partial failure]
    C -. error .-> X
    D -. error .-> X
    E -. timeout / unknown outcome .-> Y[Reconcile state]
    F -. error .-> Z[Cleanup pending]
```

Do not treat every failure as "the operation never happened." Distinguish:

- **Failure before any effect:** the backend rejected the request before creating resources.
- **Failure after partial effects:** staging data or partial content has already been written.
- **Failure with unknown outcome:** the backend may have completed the operation, but the application received no response.
- **Cleanup failure:** the main behavior succeeded, but auxiliary resources remain.

## 2. Identifying the Two Bridge Dimensions and Responsibilities

In the release example:

- **Abstraction dimension:** `RoutineRelease` and `CriticalRelease`. They represent business policies such as approval requirements, validation levels, or release conditions.
- **Implementation dimension:** `FilePublicationBackend` and `ObjectStoragePublicationBackend`. They execute storage and activation operations using their respective technologies.

The abstraction coordinates the high-level workflow using operations with shared meaning. Concrete implementors translate those operations into specific filesystem or object-storage steps.

```mermaid
classDiagram
    class Release {
        -PublicationBackend backend
        +publish(id, package)
        #validate(package)
    }
    class RoutineRelease
    class CriticalRelease
    class PublicationBackend {
        <<interface>>
        +prepare(id, metadata)
        +write(id, content, checksum)
        +verify(id, checksum)
        +activate(id)
        +state(id)
        +abortIfNotActive(id)
    }
    class FilePublicationBackend
    class ObjectStoragePublicationBackend
    Release <|-- RoutineRelease
    Release <|-- CriticalRelease
    Release --> PublicationBackend : delegates
    PublicationBackend <|.. FilePublicationBackend
    PublicationBackend <|.. ObjectStoragePublicationBackend
```

Not every backend has to use the same internal transaction mechanism. The contract only specifies the semantics of the steps: preparing a publication, writing content, verifying, activating, querying state, and aborting unactivated staging. The backend is responsible for executing those steps appropriately for its technology.

### Keep Backend Details Out of the Abstraction

`Release` should not know temporary file paths, bucket names, multipart upload IDs, SQL transactions, or vendor-specific APIs. Those details belong in concrete implementors. However, the states and operations in the interface must have shared semantics clear enough for the abstraction to coordinate.

If backends cannot provide the same semantics for a sequence of steps, do not force them into an overly granular interface. You can define a higher-level operation such as `publishAtomically(request)` so each backend handles multi-step execution internally. Expose primitives in the contract only when the abstraction genuinely needs to orchestrate them and the steps mean the same thing across implementations.

## 3. Designing States and Transition Points

Before writing error-handling code, specify the valid states of a publication. A minimal model:

| State | Meaning | Possible Next Actions |
|---|---|---|
| `NOT_FOUND` | Backend has no record of this publication. | `prepare` |
| `PREPARED` | Staging area or publication session has been created. | `write`, `abort` |
| `WRITTEN` | Content has been written. | `verify`, `abort` |
| `VERIFIED` | Content matches checksum and can be activated. | `activate`, `abort` |
| `ACTIVE` | Version has been published. | Return receipt; must not abort as temporary resources. |
| `ABORTED` | Unactivated resources have been canceled. | Terminate or start a new publication with a different ID. |
| `UNKNOWN` | Authoritative state cannot be determined. | Reconcile before retrying or compensating. |

```mermaid
stateDiagram-v2
    [*] --> NOT_FOUND
    NOT_FOUND --> PREPARED: prepare
    PREPARED --> WRITTEN: write
    WRITTEN --> VERIFIED: verify
    VERIFIED --> ACTIVE: activate
    PREPARED --> ABORTED: abort
    WRITTEN --> ABORTED: abort
    VERIFIED --> ABORTED: abort
    ACTIVE --> [*]
    ABORTED --> [*]
    PREPARED --> UNKNOWN: connection lost / state unreadable
    WRITTEN --> UNKNOWN: connection lost / state unreadable
    VERIFIED --> UNKNOWN: connection lost / state unreadable
    UNKNOWN --> ACTIVE: reconcile
    UNKNOWN --> ABORTED: reconcile and compensate
```

States are part of the runtime contract. Do not rely solely on a boolean `success` flag because it cannot distinguish prepared, written, activated, or cleaned-up states.

## 4. Queryable and Recoverable Implementation Contract

Each publication needs a stable ID. This ID acts as an idempotency key so the backend recognizes repeated calls for the same request.

```java
import java.util.Objects;

record PublicationId(String value) {
    PublicationId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Publication ID must not be blank");
        }
    }
}

record ReleasePackage(
    String name,
    byte[] content,
    String checksum,
    String approvalToken
) {
    ReleasePackage {
        Objects.requireNonNull(name);
        Objects.requireNonNull(content);
        Objects.requireNonNull(checksum);
        content = content.clone();
    }

    @Override
    public byte[] content() {
        return content.clone();
    }
}

enum PublicationState {
    NOT_FOUND,
    PREPARED,
    WRITTEN,
    VERIFIED,
    ACTIVE,
    ABORTED,
    UNKNOWN
}

enum PublicationPhase {
    PREPARE,
    WRITE,
    VERIFY,
    ACTIVATE
}

record PublicationReceipt(PublicationId id) {}

interface PublicationBackend {
    void prepare(PublicationId id, String name, String checksum);
    void write(PublicationId id, byte[] content, String checksum);
    void verify(PublicationId id, String expectedChecksum);
    void activate(PublicationId id);
    PublicationState state(PublicationId id);
    void abortIfNotActive(PublicationId id);
}
```

The contract above should specify these additional guarantees:

- Repeated calls with the same `PublicationId` and the same content must yield a deterministic result; if the ID is reused with a different checksum, the backend must reject it.
- `state(id)` returns the authoritative state or `UNKNOWN` if the backend cannot determine it yet.
- `abortIfNotActive(id)` must be safe when called multiple times and must never delete an already `ACTIVE` publication.
- `activate(id)` must have idempotent semantics by ID. If a backend cannot guarantee this, the caller must not automatically retry when the outcome is unknown.
- Backend errors must preserve the original root cause for diagnosis; never return success when the backend has not confirmed the outcome.

## 5. Coordinating High-Level Behavior in the Abstraction

`Release` orchestrates the steps under one protocol. Refined abstractions apply their own policy before starting—for example, critical releases require an approval token.

```java
final class PartialPublicationException extends RuntimeException {
    private final PublicationId publicationId;
    private final PublicationPhase failedAt;
    private final PublicationState lastKnownState;

    PartialPublicationException(
        PublicationId id,
        PublicationPhase phase,
        PublicationState state,
        Throwable cause
    ) {
        super("Publication incomplete at phase " + phase + "; state=" + state,
              cause);
        this.publicationId = id;
        this.failedAt = phase;
        this.lastKnownState = state;
    }

    PublicationId publicationId() { return publicationId; }
    PublicationPhase failedAt() { return failedAt; }
    PublicationState lastKnownState() { return lastKnownState; }
}

abstract class Release {
    private final PublicationBackend backend;

    protected Release(PublicationBackend backend) {
        this.backend = Objects.requireNonNull(backend);
    }

    public final PublicationReceipt publish(
        PublicationId id,
        ReleasePackage releasePackage
    ) {
        Objects.requireNonNull(id);
        Objects.requireNonNull(releasePackage);
        validate(releasePackage);

        PublicationPhase phase = PublicationPhase.PREPARE;
        try {
            backend.prepare(id, releasePackage.name(), releasePackage.checksum());

            phase = PublicationPhase.WRITE;
            backend.write(id, releasePackage.content(), releasePackage.checksum());

            phase = PublicationPhase.VERIFY;
            backend.verify(id, releasePackage.checksum());

            phase = PublicationPhase.ACTIVATE;
            backend.activate(id);

            return new PublicationReceipt(id);
        } catch (RuntimeException failure) {
            PublicationState observed = readStateOrUnknown(id, failure);

            // Losing a response after commit does not mean activation failed.
            if (observed == PublicationState.ACTIVE) {
                return new PublicationReceipt(id);
            }

            if (observed == PublicationState.PREPARED
                || observed == PublicationState.WRITTEN
                || observed == PublicationState.VERIFIED) {
                try {
                    backend.abortIfNotActive(id);
                    observed = backend.state(id);
                } catch (RuntimeException compensationFailure) {
                    failure.addSuppressed(compensationFailure);
                }
            }

            // State may transition to ACTIVE between the first read and abort.
            if (observed == PublicationState.ACTIVE) {
                return new PublicationReceipt(id);
            }

            throw new PartialPublicationException(id, phase, observed, failure);
        }
    }

    private PublicationState readStateOrUnknown(
        PublicationId id,
        RuntimeException originalFailure
    ) {
        try {
            return backend.state(id);
        } catch (RuntimeException statusFailure) {
            originalFailure.addSuppressed(statusFailure);
            return PublicationState.UNKNOWN;
        }
    }

    protected abstract void validate(ReleasePackage releasePackage);
}

final class RoutineRelease extends Release {
    RoutineRelease(PublicationBackend backend) {
        super(backend);
    }

    @Override
    protected void validate(ReleasePackage releasePackage) {
        if (releasePackage.content().length == 0) {
            throw new IllegalArgumentException("Release package must not be empty");
        }
    }
}

final class CriticalRelease extends Release {
    CriticalRelease(PublicationBackend backend) {
        super(backend);
    }

    @Override
    protected void validate(ReleasePackage releasePackage) {
        if (releasePackage.approvalToken() == null
            || releasePackage.approvalToken().isBlank()) {
            throw new SecurityException("Critical release requires approval");
        }
        if (releasePackage.content().length == 0) {
            throw new IllegalArgumentException("Release package must not be empty");
        }
    }
}
```

The code illustrates a synchronous protocol using runtime exceptions for backend errors. In production, adjust error types to match the actual API and avoid holding locks or blocking threads for long periods if backend operations are asynchronous.

Two points deserve attention:

1. `validate` runs before any backend operations. Business validation errors here leave no partial state because no side effects have occurred yet.
2. When a backend operation fails, the abstraction queries state. If already `ACTIVE`, it returns a success receipt because the backend confirmed commit. If still in a temporary state, it requests a safe abort. If the state is `UNKNOWN`, it does not guess and does not delete resources itself.

In real implementations, `CriticalRelease` must verify the approval token against a trust service or policy; checking for a non-blank token merely illustrates where the rule sits, not complete security validation.

## 6. Why Check State Before Compensating?

Suppose `activate(id)` sends a request to the backend. The backend successfully activates the new version, but the connection drops before the response reaches the application. The application receives a timeout.

If the application assumes activation failed and deletes resources, it may delete the version currently serving users. If it automatically resends a non-idempotent command, it may create a duplicate release or trigger repeated side effects.

Safe rules:

- Query state using the same `PublicationId`.
- If `ACTIVE`, treat the operation as succeeded and return the receipt.
- If `PREPARED`, `WRITTEN`, or `VERIFIED`, you may call `abortIfNotActive` per contract.
- If `ABORTED`, record that the publication has been compensated.
- If `UNKNOWN`, retain the operation ID and hand off to reconciliation; do not retry or delete blindly.

This is the **ambiguous commit** problem: the caller does not know whether the backend committed. Only the backend or an authoritative state source can resolve that ambiguity.

## 7. Compensation Is Not Transaction Rollback

If a backend supports an ACID transaction spanning the entire operation, a rollback can ensure uncommitted changes never appear. However, a Bridge behavior may span multiple systems: creating files, uploading objects, updating manifests, emitting events, and activating versions. No single local transaction automatically reverses all of them.

When no distributed transaction fits, systems typically use **compensating actions** following the Saga approach:

| Executed Action | Possible Compensating Action | Limitation |
|---|---|---|
| Create staging area | Delete staging area | May fail if resources are currently in use. |
| Upload unactivated content | Abort multipart upload or delete temporary object | May require cleanup retries. |
| Write unpublished manifest | Restore previous manifest | Needs versioning or compare-and-set to avoid overwriting newer changes. |
| Activate version | Point back to previous version | Cannot recall requests that already read the new version. |
| Send notification email | Send correction notice | Cannot unsend an already-delivered email. |

Compensation is a new business action designed to bring the system to an acceptable state. It does not erase event history and does not guarantee the outside world never observed the initial side effect.

If an operation has already produced irreversible side effects, model business states such as `PENDING`, `ACTIVE`, `REVOKED`, or `COMPENSATION_REQUIRED` rather than pretending to perform a complete rollback.

## 8. Mapping the Protocol to Concrete Implementors

Two backends can implement the same contract differently:

| Contract Step | File Backend | Object Storage Backend |
|---|---|---|
| `prepare` | Create a directory or temporary file bound to the ID. | Create a multipart upload or staging prefix. |
| `write` | Write content to the temporary file. | Upload data parts. |
| `verify` | Re-read or compute checksum of the file. | Check object checksum/metadata. |
| `activate` | Rename or update manifest pointing to the new version. | Complete upload and update pointer/manifest. |
| `state` | Read manifest and inspect temporary resources. | Query object metadata, upload state, and pointer. |
| `abortIfNotActive` | Delete temporary resources if the manifest does not point to them. | Abort incomplete upload or delete unreferenced staging objects. |

Do not assume every `rename` operation is atomic. Rename atomicity depends on the filesystem, same-filesystem vs. cross-filesystem moves, and how the manifest is updated. Object storage also has its own rules regarding multipart upload completion, consistency, and pointer updates. Concrete implementors must verify real backend guarantees and declare capabilities if shared semantics cannot be provided.

If a backend can only provide `publishAtomically` rather than safely splitting `prepare/write/verify/activate`, define a different interface or use a coarse-grained method. Bridge needs a semantically accurate contract, not one that exposes every internal step of a technology.

## 9. Idempotency and Retry Policy

Retrying is safe only when you can determine that repeated calls produce no unintended side effects. For multi-step workflows, each publication should have a stable ID and the backend must recognize the same request via that ID.

Practical rules:

1. Generate `PublicationId` once at the start of the workflow; preserve the same ID across retries or reconciliation.
2. Bind the content checksum or fingerprint to the ID. If the same ID arrives with a different payload, the backend must reject it.
3. Design `prepare`, `write`, `verify`, `activate`, and `abortIfNotActive` to be safely repeatable or return the current state.
4. Retry only errors classified as transient, such as certain connection errors or throttling; do not retry validation, permission, or checksum-mismatch errors.
5. Use bounded exponential backoff and jitter; set an overall workflow timeout.
6. After a timeout on a step with side effects, query state before resending.
7. Never generate a new ID per retry attempt, or the backend will treat it as a different publication.

| Scenario | Recommended Behavior |
|---|---|
| `prepare` times out, state is `NOT_FOUND` | May call `prepare` again with the same ID if the contract is idempotent. |
| `write` times out, state is `WRITTEN` | Do not write a new version; verify checksum and proceed. |
| `verify` returns checksum mismatch | Do not blindly retry; abort staging and investigate data or transport. |
| `activate` times out, state is `ACTIVE` | Treat as success, return receipt. |
| `activate` times out, state is `VERIFIED` | May retry with the same ID if activation is idempotent. |
| State is `UNKNOWN` | Send to reconciliation; do not invent a new ID or delete resources. |

## 10. Reconciliation When Immediate Conclusion Is Impossible

Sometimes `state(id)` also fails because the backend lost connectivity. In that case, the workflow must persist information so a reconciliation process can retry later:

- `PublicationId` and expected checksum.
- The last step the application knows for certain completed.
- Start time, last attempt timestamp, and original error.
- The last state read from the backend (if any).
- Compensation status: not attempted, pending, succeeded, or failed.

A reconciler can run on a schedule or react to events:

1. Read workflows in `UNKNOWN` or `CLEANUP_PENDING` state.
2. Query the backend with the same `PublicationId`.
3. If `ACTIVE`, mark complete and emit the necessary receipt/event.
4. If still in a temporary state, continue verification or request compensation per policy.
5. If `ABORTED`, mark the failure as handled.
6. If still indeterminate, retry up to a limit and alert operations when thresholds are exceeded.

Do not rely solely on logs to recover state. Logs aid diagnosis; a durable workflow record or authoritative backend state enables reliable reconciliation after application restarts.

## 11. Concurrency Control and Operation Ordering

Two requests publishing the same artifact can run concurrently. If both update the current pointer, one workflow can overwrite the other's result.

Clarify:

- Are two publications with the same ID allowed? If so, they must have the same fingerprint and be handled idempotently.
- Can two different IDs activate the same release name concurrently?
- Are optimistic locking, version numbers, or compare-and-set required when updating pointers?
- Does the backend guarantee only one `activate` wins?
- Could cleanup delete resources another workflow is actively using?

One approach is using versions or fencing tokens. When starting a workflow, the backend issues a version; when activating, the request must match the current version. If the version has changed, the backend rejects the activation rather than letting a stale workflow overwrite a newer result.

Do not resolve all conflicts solely with `synchronized` inside one JVM. When multiple application instances operate on the same backend, local locks cannot coordinate across instances. Synchronization at the shared state store or an appropriate distributed locking/arbitration protocol is required.

## 12. Testing Partial Failures at Each Transition Point

A good test suite must actively inject failures at each step, not just test the happy path.

| Failure Injection Point | Expected State | What to Assert |
|---|---|---|
| `prepare` before side effect | `NOT_FOUND` | No staging resources; error reported. |
| `prepare` after backend created staging but response lost | `PREPARED` or `UNKNOWN` | Retry with same ID or reconciliation finds staging; no duplicate created. |
| `write` mid-way | `PREPARED` or `WRITTEN` | Incomplete data is not activated; safe cleanup. |
| `verify` checksum mismatch | `WRITTEN` | `activate` is not called; abort or retain staging per policy. |
| `activate` committed but response lost | `ACTIVE` | Query state and return receipt, do not abort. |
| `activate` did not commit and returned clear error | `VERIFIED` | Idempotent retry or abort per policy. |
| `abortIfNotActive` fails | Temporary state or `UNKNOWN` | Attach compensation error as suppressed/cause and mark cleanup pending. |
| `state` unreachable | `UNKNOWN` | Do not guess; record workflow for reconciliation. |

### Fault-Injection Backend

In abstraction unit tests, use a fake backend capable of throwing errors at a chosen step and simulating failures before or after side effects. This fake tests orchestration logic and does not replace integration tests against concrete backends.

```java
enum FailurePoint {
    NONE,
    PREPARE_BEFORE_EFFECT,
    PREPARE_AFTER_EFFECT,
    WRITE_AFTER_EFFECT,
    VERIFY,
    ACTIVATE_AFTER_COMMIT,
    ABORT
}

// Pseudocode illustrating fake behavior:
// - state(id) returns the state stored by the fake.
// - ACTIVATE_AFTER_COMMIT sets state = ACTIVE before throwing timeout.
// - WRITE_AFTER_EFFECT sets state = WRITTEN before throwing error.
// - ABORT can throw an error to test compensation failure.
```

Tests should verify not only the thrown exception, but also final state, invocation counts, that subsequent steps are skipped after an earlier step fails, and preservation of the original error.

### Integration Tests with Real Backends

Fakes do not prove a backend performs atomic renames, multipart aborts, transactions, or compare-and-set as assumed. For each concrete implementor, write a dedicated integration test suite:

- Write staging data and verify checksum with the actual backend.
- Activate and read back the active version.
- Induce failures or disconnect at targeted moments to observe real state.
- Verify abort does not delete an already active version.
- Verify repeated commands with the same ID do not create duplicates.
- Check post-failure cleanup and leftover resources.

Run tests against isolated or sandbox backends, never production data. If inducing failures requires a network proxy or fault-injection service, document which layer is simulated and which real backend is under test.

## 13. Operational Observability and Alerting

Partial failures sometimes cannot be resolved within the user's request. Design observability so operations teams can locate stuck workflows.

Each publication should record:

- A stable correlation ID (`PublicationId`) across logs, metrics, and events.
- Current state and last phase.
- Time spent in `PREPARED`, `VERIFIED`, `UNKNOWN`, or `CLEANUP_PENDING`.
- Retry count and last reconciliation timestamp.
- Original error along with any compensation error.
- Count of expired staging resources or stale workflows.

Avoid logging secrets, approval tokens, or sensitive data. You may log checksums, resource IDs, and metadata necessary for investigation.

Set alert thresholds for workflows stuck in indeterminate states too long, repeated cleanup failures, or spikes in activation errors. A status dashboard helps distinguish transient backend errors from business or configuration errors.

## 14. Common Design Mistakes

- **Treating Bridge as a transaction:** Bridge only separates abstraction and implementation; it does not automatically roll back multiple operations.
- **Using a single `success` flag for the whole workflow:** cannot tell which steps produced side effects and which remain incomplete.
- **Blindly aborting after a timeout:** the backend may have already activated successfully; query state first.
- **Retrying with a new ID:** the backend treats each attempt as a new request and can create multiple versions.
- **Retrying non-idempotent operations:** causes duplicate uploads, repeated notifications, or multiple activations.
- **Assuming compensation is rollback:** external side effects may be unrecoverable; use business states and compensating actions.
- **Letting the abstraction know technology details:** file paths, upload tokens, or SQL couple the two dimensions together.
- **Overly granular interfaces:** if backends have completely different operation sequences, forcing them into identical primitives corrupts contract semantics.
- **Ignoring cleanup failures:** staging resources are left orphaned without a tracking state or cleanup process.
- **Using only in-process locks:** fails to protect when multiple application instances access the same backend.

## 15. Design and Review Workflow

When a high-level behavior invokes multiple implementation operations, follow these steps:

1. List the steps and mark which points have external side effects.
2. Define states before/after each step and valid terminal states.
3. Determine which operations are retryable, which are idempotent, and the stable identifier key.
4. Determine whether any transaction can wrap the workflow; if not, design compensation and reconciliation.
5. Put operations with shared semantics into the implementor contract; keep backend details inside concrete implementors.
6. Specify how unknown outcomes after timeouts or disconnects are handled.
7. Define resource lifecycles, cleanup, concurrency, and version conflicts.
8. Write fault-injection tests for every failure point and integration tests on real backends.
9. Add logs, metrics, alerts, and reconciliation tools for incomplete workflows.

## 16. Self-Check

**Scenario A:** `activate()` times out. Can we conclude the release failed and call `abort()` immediately?

**Suggested Answer:** No. The backend may have committed while the response was lost. Query state using the same ID; if `ACTIVE`, return the receipt. Only compensate per contract if the state is unactivated and determinable.

**Scenario B:** `write()` fails after the backend wrote partial content. What must be preserved for handling?

**Suggested Answer:** The Publication ID, expected checksum, backend state, and original error. Do not activate unverified data; instruct the backend to resume an idempotent write or safely abort staging.

**Scenario C:** `abortIfNotActive()` also fails. Should this error be ignored since the main operation already failed?

**Suggested Answer:** No. This is a compensation failure, which can leave orphaned resources or partial state. Preserve the original error and attach the compensation error, record cleanup pending, and route the workflow to reconciliation.

**Scenario D:** A concrete backend can perform the entire operation inside one internal transaction. Is it mandatory to expose `prepare`, `write`, `verify`, `activate` to the abstraction?

**Suggested Answer:** No. If the abstraction does not need to orchestrate individual steps, a coarse-grained method with clear semantics such as `publishAtomically` may fit better. The Bridge contract should reflect common capabilities without exposing unnecessary details.

**Scenario E:** A workflow is in `UNKNOWN` state after an application restart. Logs show only that `activate` was called last. Is that enough information to delete staging resources?

**Suggested Answer:** Not yet. Query the backend or authoritative state source using the publication ID. If still indeterminate, keep the state for continued reconciliation and do not blindly delete resources that might currently be in use.

When a Bridge behavior comprises multiple implementation operations, runtime safety depends on the state contract and recovery strategy rather than merely calling the right interface. Design idempotent IDs, queryable states, conditional compensation, and reconciliation for uncertain outcomes. That keeps high-level logic in the abstraction, backend details in each concrete implementor, and prevents mid-flight failures from turning into corrupted data or accidentally deleted resources.
