# Replacing Implementations Arbitrarily Causes Loss of State, Resources, or Invariants

## Why Is Swapping an Implementor Not Always Safe?

Bridge decouples the Abstraction from the Implementor via composition. Because of that, a `SessionService` can work with `InMemorySessionRepository`, `FileSessionRepository`, or `RedisSessionRepository` through the same contract. Having classes implement the same interface allows them to be used at the same site in source code; that alone does not guarantee we can replace a running instance with another at any arbitrary moment.

A Concrete Implementor can own active data, open resources, or protocol state. When replacing it, the system may:

- Lose data not yet transferred to the new implementation.
- Leave behind unclosed transactions, file handles, sockets, connection pools, or subscriptions.
- Lose pending state, offsets, sequence numbers, or checkpoints.
- Violate invariants such as uniqueness, ordering, expiration deadlines, atomicity, or data ownership.
- Route concurrent calls to two different implementations and produce inconsistent results.

Therefore, Bridge enables decoupling and choosing how work is implemented; it does not automatically provide state migration, lifecycle management, or synchronization during replacement. Before swapping an Implementor, determine whether it is stateless or stateful, who owns its resources, and which guarantees must be preserved across the transition point.

## Distinguishing Replacing an Object from Migrating a Running System

Swapping an implementation at application startup is usually simpler than swapping it while the system is serving requests. If a new repository is instantiated before receiving traffic and holds no data yet, choosing a repository may simply be dependency injection configuration.

Conversely, replacing a repository that already holds active sessions is a data migration operation. You must preserve contents, expiration deadlines, revisions, ownership, and read/write availability for in-flight requests.

| Situation | Primary Risk | Appropriate Handling |
|---|---|---|
| Swapping a stateless, resource-free strategy | New algorithm behavior may differ from contract | Test semantic equivalence; swap reference at a safe boundary. |
| Swapping a renderer with internal cache | Cache lost or stale results become invalid | Warm the new cache if needed; caches must be rebuildable or migrated by explicit rules. |
| Swapping a repository holding data | Lost or missing records | Snapshot, import, verify, and only then route traffic. |
| Swapping a client owning a connection pool | In-flight requests aborted; old sockets leaked | Stop accepting new work, drain old requests, close pool once unused. |
| Swapping a consumer with offsets or checkpoints | Missed or duplicate event processing | Transfer checkpoints and apply idempotency or fencing appropriately. |
| Swapping an implementation with open transactions | Leftover transactions or out-of-order commits | Complete or roll back transactions before cutover; do not arbitrarily migrate live transactions across backends. |

A shared interface describes the operations the Abstraction may call. For safe replacement, you also need a lifecycle and state contract: which data is preserved, when the new implementation is ready, when the old implementation can stop, and how to handle failure during the switch.

## Example: Bridge for a Session Management Service

Suppose an application has an Abstraction `SessionService` and two Concrete Implementors:

- `InMemorySessionRepository` stores sessions in a `Map`.
- `RedisSessionRepository` stores sessions in Redis to share across multiple application instances.

Both repositories support `find`, `save`, and `delete`. However, if `SessionService` is currently using the in-memory repository with thousands of sessions, simply replacing the field with a new `RedisSessionRepository` makes existing sessions disappear. The code still compiles and calls remain type-safe, yet business behavior has changed.

```mermaid
classDiagram
    class SessionService {
        -SessionRepository repository
        +find(id)
        +save(session)
        +delete(id)
        +replaceRepository(candidate)
    }
    class SessionRepository {
        <<interface>>
        +find(id)
        +save(session)
        +delete(id)
        +flush()
        +close()
    }
    class InMemorySessionRepository
    class RedisSessionRepository
    class SnapshotSource {
        <<interface>>
        +snapshotMigrationState()
    }
    class SnapshotTarget {
        <<interface>>
        +importIntoEmptyStore(snapshot)
    }

    SessionService --> SessionRepository : Bridge composition
    SessionRepository <|.. InMemorySessionRepository
    SessionRepository <|.. RedisSessionRepository
    SnapshotSource <|.. InMemorySessionRepository
    SnapshotSource <|.. RedisSessionRepository
    SnapshotTarget <|.. RedisSessionRepository
```

In this design, `SessionRepository` is the Implementor. Both repositories are Concrete Implementors. The `SnapshotSource` and `SnapshotTarget` capabilities represent state-migration capability; not every Implementor needs to support snapshotting if the application never replaces them at runtime.

## Identify State and Invariants That Must Be Preserved

Before writing replacement mechanics, document the repository's data and guarantees. For example, a session may contain:

| Component | Why It Must Be Preserved |
|---|---|
| `sessionId` | Identifying key must remain unique and unchanged. |
| `ownerId` or `tenantId` | Sessions must never transfer to another user or tenant. |
| Session payload | Users continue their work session with the same contents. |
| `expiresAt` as an absolute timestamp | Migration must not accidentally extend or shorten TTL. |
| `revision` or version | Prevents overwriting newer data with an older snapshot. |
| Revocation status | Revoked sessions must not resurrect after import. |

Invariants may include:

- Each `sessionId` maps to at most one session.
- Expired sessions must not be returned as active.
- Tenant A cannot read or write Tenant B's sessions.
- Revoked records must not be restored by a stale snapshot.
- Updates must preserve published atomicity semantics.
- Expiration deadlines stay fixed in absolute time rather than resetting from import time.

If the old implementation uses relative TTLs while the new implementation stores absolute timestamps, the migration step must convert relative TTLs based on snapshot time and preserve remaining duration. Never reset a full TTL across all sessions, as doing so extends session lifetimes beyond what was promised.

## Repository Contract and State Migration Capabilities

The example below uses Java 8. `SessionRecord` is immutable data so snapshots cannot mutate while the repository continues serving. `snapshotMigrationState()` returns active sessions together with revocation tombstones that must still be kept to prevent stale records from returning. Real implementations must guarantee point-in-time consistent snapshots and ensure `importIntoEmptyStore()` never exposes partial data to live traffic.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class SessionRecord {
    final String sessionId;
    final String tenantId;
    final String ownerId;
    final long expiresAtEpochMillis;
    final long revision;
    final String payload;
    final boolean revoked;

    SessionRecord(String sessionId, String tenantId, String ownerId,
                  long expiresAtEpochMillis, long revision,
                  String payload, boolean revoked) {
        this.sessionId = Objects.requireNonNull(sessionId, "sessionId");
        this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
        this.ownerId = Objects.requireNonNull(ownerId, "ownerId");
        this.expiresAtEpochMillis = expiresAtEpochMillis;
        this.revision = revision;
        this.payload = Objects.requireNonNull(payload, "payload");
        this.revoked = revoked;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof SessionRecord)) return false;
        SessionRecord that = (SessionRecord) other;
        return sessionId.equals(that.sessionId)
                && tenantId.equals(that.tenantId)
                && ownerId.equals(that.ownerId)
                && expiresAtEpochMillis == that.expiresAtEpochMillis
                && revision == that.revision
                && payload.equals(that.payload)
                && revoked == that.revoked;
    }

    @Override
    public int hashCode() {
        return Objects.hash(sessionId, tenantId, ownerId,
                expiresAtEpochMillis, revision, payload, revoked);
    }
}

interface SessionRepository {
    Optional<SessionRecord> find(String sessionId);
    void save(SessionRecord session);
    void delete(String sessionId);
    void flush();
    void close();
}

// Capability: source capable of producing a consistent snapshot.
interface SnapshotSource {
    List<SessionRecord> snapshotMigrationState();
}

// Capability: target capable of importing a snapshot into a new, empty namespace.
interface SnapshotTarget {
    void importIntoEmptyStore(List<SessionRecord> sessions);
}

// Capability: target must be ready before receiving traffic.
interface RepositoryHealthCheck {
    void verifyReady();
}

final class ReplacementResult {
    final boolean oldRepositoryClosed;
    final RuntimeException cleanupFailure;

    ReplacementResult(boolean oldRepositoryClosed,
                      RuntimeException cleanupFailure) {
        this.oldRepositoryClosed = oldRepositoryClosed;
        this.cleanupFailure = cleanupFailure;
    }
}

final class SessionService {
    private final ReentrantReadWriteLock gate = new ReentrantReadWriteLock();
    private SessionRepository repository;

    SessionService(SessionRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    Optional<SessionRecord> find(String sessionId) {
        gate.readLock().lock();
        try {
            return repository.find(sessionId);
        } finally {
            gate.readLock().unlock();
        }
    }

    void save(SessionRecord session) {
        gate.writeLock().lock();
        try {
            repository.save(session);
        } finally {
            gate.writeLock().unlock();
        }
    }

    void delete(String sessionId) {
        gate.writeLock().lock();
        try {
            repository.delete(sessionId);
        } finally {
            gate.writeLock().unlock();
        }
    }

    ReplacementResult replaceRepository(SessionRepository candidate) {
        Objects.requireNonNull(candidate, "candidate");
        SessionRepository previous;

        gate.writeLock().lock();
        try {
            previous = repository;
            if (previous == candidate) {
                return new ReplacementResult(true, null);
            }

            if (!(previous instanceof SnapshotSource)
                    || !(candidate instanceof SnapshotTarget)
                    || !(candidate instanceof SnapshotSource)
                    || !(candidate instanceof RepositoryHealthCheck)) {
                throw new IllegalArgumentException(
                        "Both repositories must support the required migration capabilities");
            }

            // Block requests through SessionService during snapshot and cutover.
            previous.flush();
            List<SessionRecord> expected =
                    ((SnapshotSource) previous).snapshotMigrationState();

            // Candidate must be a fresh, isolated repository receiving no traffic yet.
            ((SnapshotTarget) candidate).importIntoEmptyStore(
                    Collections.unmodifiableList(new ArrayList<>(expected)));
            candidate.flush();
            ((RepositoryHealthCheck) candidate).verifyReady();

            List<SessionRecord> actual =
                    ((SnapshotSource) candidate).snapshotMigrationState();
            if (!sameSnapshot(expected, actual)) {
                throw new IllegalStateException(
                        "Candidate repository does not preserve the session snapshot");
            }

            // Switch the reference only after import and verification succeed.
            repository = candidate;
        } catch (RuntimeException migrationFailure) {
            // Before cutover, the old repository remains the active source.
            if (candidate != repository) {
                try {
                    candidate.close();
                } catch (RuntimeException closeFailure) {
                    migrationFailure.addSuppressed(closeFailure);
                }
            }
            throw migrationFailure;
        } finally {
            gate.writeLock().unlock();
        }

        // Write lock waited for earlier operations to finish; after cutover no new
        // requests through this service use previous.
        try {
            previous.close();
            return new ReplacementResult(true, null);
        } catch (RuntimeException cleanupFailure) {
            // New repository is already active; failure closing the old one needs separate monitoring.
            return new ReplacementResult(false, cleanupFailure);
        }
    }

    private static boolean sameSnapshot(List<SessionRecord> left,
                                        List<SessionRecord> right) {
        if (left.size() != right.size()) {
            return false;
        }
        return indexBySessionId(left).equals(indexBySessionId(right));
    }

    private static Map<String, SessionRecord> indexBySessionId(
            List<SessionRecord> sessions) {
        Map<String, SessionRecord> indexed = new HashMap<>();
        for (SessionRecord session : sessions) {
            if (indexed.put(session.sessionId, session) != null) {
                throw new IllegalStateException(
                        "Duplicate session id in migration snapshot: " + session.sessionId);
            }
        }
        return indexed;
    }
}
```

The code illustrates the core ideas of a controlled cutover:

1. `SessionService` blocks operations going through that service instance during transition via a write lock.
2. The old repository flushes data and captures a snapshot.
3. The new repository imports the snapshot while isolated from live traffic.
4. The new repository flushes, runs a health check, and takes a snapshot again for comparison.
5. Only after verification does the `repository` reference switch.
6. The old repository closes once no requests through the service are still using it.

This is an illustrative example, not a ready-made migration protocol for every system. The lock only protects operations passing through that single `SessionService` instance. It does not block writers in other instances, other processes, scheduled jobs, or clients accessing the repository directly. Multi-writer systems require distributed synchronization, a maintenance window, dual-write/change-data-capture, fencing tokens, or an appropriate cutover protocol.

Additionally, the candidate must be a fresh, isolated repository not yet shared with another service. `importIntoEmptyStore()` should reject non-empty targets or execute in an abortable staging namespace. Do not import directly over a repository actively serving traffic.

## Why Must State Be Migrated Before Switching the Reference?

A naive implementation typically looks like:

```java
public void setRepository(SessionRepository next) {
    this.repository = next;
}
```

This method only swaps a reference. It does not:

- Move sessions from the old repository to the new one.
- Wait for in-flight requests using the old repository to finish.
- Check whether the new repository is ready or has the right schema.
- Close connection pools, file handles, or listeners of the old repository.
- Preserve expiration deadlines, revisions, revocation states, and ownership.
- Handle partial imports or failing candidates.

If the implementation is merely a stateless algorithm, swapping the reference may suffice once the contract is verified. If the implementation holds state or resources, replacement requires an explicit protocol.

## Resource Lifecycles Must Have a Clear Owner

A Concrete Implementor may own resources that do not disappear automatically when a reference changes:

| Resource | Risk During Replacement | Lifecycle Action |
|---|---|---|
| JDBC connection pool | Old connections keep holding database sockets and connections. | Stop issuing new connections, wait for borrowed connections to return, close pool. |
| HTTP client or gRPC channel | In-flight requests aborted or threads/sockets remain open. | Drain requests, close channel after active requests complete. |
| File handle or memory-mapped file | Unflushed data or file remains locked. | Flush, close handle, confirm data durability. |
| Message consumer | Two consumers process concurrently or the new one starts at the wrong offset. | Transfer checkpoints, fence the old consumer, handle duplicates. |
| Event listener/subscription | Old listener keeps receiving events, causing double processing. | Unsubscribe the old one once the new listener is ready and cut over. |
| Thread pool/background worker | Old threads keep running or tasks are abandoned. | Stop accepting tasks, drain queue, await completion or cancel per policy. |
| Open transaction | Unclear commit/rollback when backend changes. | Complete or roll back before cutover; never migrate transactions arbitrarily. |

A useful rule is that a resource must be closed by the component that created or took ownership of it. The Abstraction should coordinate lifecycle at the contract level; the Concrete Implementor knows how to close a specific pool, channel, or file. Avoid having both the Abstraction and Implementor close the same resource without an ownership rule, as that can cause double-closes or closing while users remain active.

## Transitions Can Fail: Commit and Rollback Points Are Needed

A safe replacement procedure must clearly separate the preparation phase from the phase after traffic has switched.

```mermaid
flowchart TD
    A[Initialize new candidate] --> B[Check configuration and health]
    B --> C{Candidate ready?}
    C -- No --> X[Close candidate; keep old implementation]
    C -- Yes --> D[Quiesce writers and flush old data]
    D --> E[Snapshot state]
    E --> F[Import into candidate staging]
    F --> G[Verify data and invariants]
    G --> H{Verification passed?}
    H -- No --> X
    H -- Yes --> I[Swap reference / route traffic]
    I --> J[Drain and close old implementation]
    J --> K[Monitor new implementation]
```

Before the commit point, if import or verification fails, the candidate must be isolated and discarded while the old implementation keeps serving. After the commit point, traffic has switched to the new implementation. Do not automatically fall back to the old implementation if it did not receive writes occurring after cutover. Rolling back after commit may require reverse replication or a reverse migration rather than simply reassigning the old reference.

For large systems that cannot pause writes during snapshotting, an online migration protocol is needed: initial snapshot, streaming/syncing changes that occur during copy, a brief writer pause at cutover, applying final changes, verifying offsets/versions, and routing traffic. Dual-write must handle cases where one side succeeds and the other fails; never assume two backends automatically form a distributed transaction.

## Invariants Commonly Broken When Swapping Backends

| Invariant | Example Violation | How to Verify Before/After Cutover |
|---|---|---|
| Uniqueness | Two sessions share the same ID after import. | Count records, check duplicate keys and target constraints. |
| Ownership | Sessions of one tenant can be read by another tenant. | Compare tenant/owner fields against snapshot and run cross-access tests. |
| Expiration | TTL resets to full duration during import. | Compare absolute `expiresAt` values and test expired sessions. |
| Versioning | Lower-revision records overwrite newer ones. | Check revisions and optimistic locking rules. |
| Revocation | Previously revoked sessions reappear. | Include revocation status or required tombstones in snapshots. |
| Atomicity | Only part of a batch is written yet the service reports success. | Check commit markers, batch status, and recovery behavior. |
| Ordering | Events with smaller sequence numbers get processed after newer ones. | Compare offsets/sequences and verify duplicate or missing handling. |
| Durability | New repository reports success before flushing data. | Verify durability guarantees against backend commitments. |

Not every backend offers the same guarantees. For instance, a cache may not survive restarts whereas a database provides durability. If the Abstraction requires durable storage, you cannot swap a database for a cache merely because both offer `get` and `put`. Make capabilities and guarantees explicit in the contract.

## When Should You Avoid Hot-Swapping Implementations?

In some situations, it is better to choose the implementation at startup and swap only during a controlled maintenance process:

- The backend does not support snapshotting or consistent data export.
- Open transactions or streams cannot be migrated.
- The two backends differ in durability, ordering, or isolation semantics.
- Data synchronization requires downtime or a separate migration process.
- Old resources lack a safe drain/close mechanism.
- There is no way to verify data and invariants after import.

In those cases, keep a single stable implementation for the lifetime of the process, or run migration at the operational level before starting the new application version. Bridge remains valuable because it decouples the Abstraction from Concrete Implementors; there is no need to turn every reference into a public hot-swap point.

## Test the Replacement Process, Not Only Each Implementation

Contract tests for each Concrete Implementor are necessary but insufficient. You must also test the transition itself:

1. **Data preservation:** create multiple sessions across tenants, revisions, and expirations; replace the repository; verify valid sessions remain readable.
2. **Invariant preservation:** test duplicate IDs, revoked sessions, expired sessions, and tenant access isolation.
3. **Import failure:** fail the candidate midway; verify the old repository remains active.
4. **Unhealthy candidate:** fail the health check; verify traffic has not switched.
5. **Old resources:** after cutover, verify old connection pools, channels, or file handles close after draining.
6. **Concurrent requests:** run readers/writers through `SessionService` during replacement; verify no request is split across repositories in a way that violates the contract.
7. **Cleanup failure:** make `close()` on the old repository fail; verify the new repository remains active and the cleanup error is reported/monitored.
8. **Restart:** if the contract requires durability, restart the new implementation and verify data persists.

An important test is confirming the old repository keeps serving after a migration failure. If tests only check that the candidate received data in the happy path, they can miss half-migrated broken states.

## Common Design Mistakes

- **Merely reassigning the reference:** leaves behind data, pending state, and old resources.
- **Assuming the same interface means identical semantics:** two repositories can differ on TTL, durability, ordering, or transactions.
- **Inconsistent snapshots:** taking a snapshot while writers keep updating drops changes made mid-copy.
- **Importing directly into an actively serving backend:** clients can observe partial data or overwrite one another.
- **Closing the old implementation as soon as the swap starts:** in-flight requests using it can fail.
- **Closing the old implementation too late or never:** connections, threads, and subscriptions leak.
- **Rolling back by reassigning the old reference after new writes occurred:** data written to the new backend is lost.
- **Failing to distinguish migration errors from cleanup errors:** migration failure before cutover differs from failing to close old resources after cutover.
- **Using a local lock to claim system-wide safety:** a lock protects only callers passing through that instance; external writers can still mutate data.
- **Failing to define resource ownership:** multiple components close the same resource or none close it at all.

## Decision Checklist Before Replacing an Implementor

1. Identify what state and resources the current implementation holds.
2. Document the invariants and semantics required by the Abstraction.
3. Verify whether the candidate supports state import, health checks, and appropriate lifecycle operations.
4. Choose the cutover window: startup, maintenance window, or online migration.
5. Block or synchronize writers across the true scope of the system.
6. Snapshot, import, flush, and verify data along with invariants.
7. Switch traffic at an explicit commit point.
8. Drain and close the old implementation; monitor cleanup errors.
9. Prepare a rollback plan accounting for writes occurring after cutover.
10. Test success paths, mid-way failures, concurrent requests, and restart recovery.

## Key Takeaways

Bridge allows swapping Concrete Implementors without forcing the Abstraction to depend on concrete classes, yet replacing a live implementation can lose state, leak resources, or break invariants. For stateful implementations, treat replacement as a migration workflow: prepare the candidate, quiesce writers, snapshot, import, verify, cut over, drain, and close the old implementation. Use direct reference swapping only when the implementation is truly stateless or its state can be safely discarded while preserving all remaining contracts.
