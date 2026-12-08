# Optimistic Locking, Record Versioning, and Conditional Updates

In systems where multiple users, services, or workers update the same data concurrently, a common problem is **lost update**: two parties read the same state, each computes its own change, and the later write inadvertently overwrites the earlier write's result. Both requests may return success and the database remains syntactically valid, yet a business change has been lost.

**Optimistic locking** solves this situation by attaching a **record version** to each read. When writing, the caller is allowed to update only if the version in the database still matches the version the caller read. If the record has already changed, the update statement matches nothing and reports a conflict so the application can re-read, merge, or ask the user to decide.

This pattern is commonly implemented using a `version` column with a conditional `UPDATE`, JPA's `@Version` annotation, compare-and-swap (CAS), or HTTP `ETag` combined with `If-Match`. The common requirement is that **checking and writing must occur atomically at the data owner**.

This lesson progresses from overwrite bugs, versioning principles, SQL and Java, REST conditional requests, and conflict resolution, to differences from idempotency and pessimistic locking, multi-record transactions, concurrency testing, operations, and common design pitfalls.

## 1. How Does a Lost Update Happen?

Suppose a customer profile has display name "An" and address "Quận 1". Two users open the form nearly simultaneously:

~~~text
Initial database:
  display_name = "An"
  address      = "Quận 1"

User A reads record
User B reads same record

User A changes display_name to "An Nguyễn"
User B changes address to "Quận 3"

A writes the entire form:
  display_name = "An Nguyễn"
  address      = "Quận 1"

B writes the entire form based on stale snapshot:
  display_name = "An"
  address      = "Quận 3"

Final result:
  display_name = "An"
  address      = "Quận 3"
~~~

A's name change was overwritten by B even though they edited different fields. If both edit the phone number, the later updater can likewise overwrite the earlier user's data.

Another example is inventory quantity:

~~~text
available = 5

Worker A reads 5
Worker B reads 5
A computes 5 - 3 = 2
B computes 5 - 4 = 1
A writes 2
B writes 1

Result is 1, while total demand was 7 and the system should have rejected at least one reservation.
~~~

The issue is not that two requests ran in parallel per se. The issue is that **both made decisions from the same stale snapshot without checking whether that snapshot was still current at write time**.

## 2. What Is Optimistic Locking?

Optimistic locking assumes conflicts are infrequent, allowing multiple readers without holding long locks. On write, the system verifies the version:

1. Read the record along with its current version.
2. Compute changes from that snapshot.
3. Submit the update request with the expected version.
4. The database writes only if the version still matches.
5. If the write succeeds, increment the version.
6. If zero rows are updated, report a conflict; the caller must decide whether to re-read, merge, or abort.

~~~text
Initial record: version = 7

A reads version 7
B reads version 7

A: UPDATE ... WHERE version = 7
   -> 1 row updated
   -> version = 8

B: UPDATE ... WHERE version = 7
   -> 0 rows updated
   -> CONFLICT

B re-reads version 8 and handles per policy
~~~

The database does not need to know who A or B is. It simply ensures an update based on version 7 cannot silently overwrite a record that has already advanced to version 8.

**Version check and data write must be a single atomic operation.** If the application `SELECT`s the version, checks it in Java, and then executes an unguarded `UPDATE`, another writer can still alter the data between the two steps.

## 3. What Form Should a Record Version Take?

The most common form is a monotonically increasing integer per record or aggregate:

~~~sql
CREATE TABLE customer_profiles (
    customer_id UUID PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    address VARCHAR(300),
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

On each successful write:

- Current version must equal `expectedVersion`.
- Data changes are applied.
- Version increments by one step per defined rules.
- `updated_at` can be updated in the same transaction for display/observability.

For example, starting at version 7, a successful update produces version 8. The next update must supply version 8.

### 3.1. Why Use a Version Number Instead of a Timestamp?

Timestamps can act as tokens, but an integer version is usually clearer and safer:

- Two updates can happen within the same unit of timestamp precision.
- Clocks across machines can drift.
- Timestamps can be altered or supplied by untrusted clients.
- Two updates can share a timestamp even though their commit order differs.
- A newer timestamp does not prove a request read all dependent data.

An integer version incremented by the database/owner inside the transaction represents change order within the record's scope. It is not a global system-wide version.

### 3.2. Version Is Not How Many Times a User Clicked Save

A command might not change data; policy might skip incrementing version if content is identical. Or a single transaction modifying multiple fields increments version only once. The contract must define whether version increments per **meaningful committed change** or by another rule.

Never allow clients to supply arbitrary new versions. Clients only send the version they read; the owner is responsible for comparing and incrementing it.

## 4. Conditional UPDATE in SQL

Basic pattern:

~~~sql
UPDATE customer_profiles
SET
    display_name = :display_name,
    address = :address,
    version = version + 1,
    updated_at = now()
WHERE customer_id = :customer_id
  AND version = :expected_version;
~~~

The application checks the updated row count:

- **1 row:** update succeeded; version incremented.
- **0 rows:** record does not exist or version changed; distinguish per contract.
- **More than 1 row:** sign of a broken key or predicate; treat as a design bug.

The version predicate and `UPDATE` live in a single SQL statement, so the database executes the comparison and mutation atomically under its transaction/isolation rules.

### 4.1. Conditional Statement for Inventory

~~~sql
UPDATE inventory
SET
    available_quantity = available_quantity - :requested_quantity,
    version = version + 1,
    updated_at = now()
WHERE sku = :sku
  AND version = :expected_version
  AND available_quantity >= :requested_quantity;
~~~

If one row is updated, this reservation step succeeded under the inventory row's invariant. Otherwise, the version may have changed, the SKU may not exist, or quantity may be insufficient. The application can re-read inside an appropriate transaction to determine the business outcome; do not assume every zero-row result means "out of stock".

### 4.2. Conditional Update Without Prior Read in Some Cases

If the operation is incrementing a counter, an atomic update can be used:

~~~sql
UPDATE product_metrics
SET view_count = view_count + 1
WHERE product_id = :product_id;
~~~

The database adds directly on the current value, avoiding application-level read-modify-write. When limits or multiple conditions must be checked, place them in `WHERE`:

~~~sql
UPDATE accounts
SET daily_spend = daily_spend + :amount
WHERE account_id = :account_id
  AND daily_spend + :amount <= daily_limit;
~~~

This statement enforces an invariant scoped to the updated row. If limits depend on multiple rows, multiple tables, or external data, stronger transactions/constraints/locking are needed; a single-row `WHERE` cannot automatically protect the whole domain.

## 5. CAS — Compare-and-Swap

Optimistic locking is an application of **compare-and-swap**:

~~~text
CAS(location, expected, newValue):
  if currentValue == expected:
      currentValue = newValue
      return SUCCESS
  else:
      return FAILURE
~~~

Database implementation:

~~~sql
UPDATE documents
SET body = :new_body,
    version = version + 1
WHERE document_id = :id
  AND version = :expected_version;
~~~

If the current version does not match `expected`, CAS fails without writing. CAS operations also appear in atomic variables, caches with conditional sets, distributed coordination, and ETag-based APIs.

A successful CAS only guarantees the checked condition at the managed location held during that atomic operation. It does not automatically guarantee a multi-resource workflow completed or external side effects were not duplicated.

## 6. JPA/Hibernate with @Version

JPA supports optimistic locking via the `@Version` annotation.

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class CustomerProfile {
    @Id
    private String customerId;

    private String displayName;
    private String address;

    @Version
    private Long version;

    protected CustomerProfile() {}

    public void changeDisplayName(String value) {
        this.displayName = value;
    }

    public void changeAddress(String value) {
        this.address = value;
    }

    public Long getVersion() {
        return version;
    }
}
~~~

When loading an entity, Hibernate tracks the version read. On flush/update, the ORM generates SQL equivalent to:

~~~sql
UPDATE customer_profile
SET display_name = ?,
    address = ?,
    version = 8
WHERE customer_id = ?
  AND version = 7;
~~~

If zero rows are updated because the version changed, the ORM throws an optimistic locking exception (e.g., `OptimisticLockException` or the corresponding Hibernate/Spring exception). The current transaction must not proceed as though the update succeeded.

### 6.1. Service Layer

~~~java
@Service
public class CustomerProfileService {
    private final CustomerProfileRepository repository;

    public CustomerProfileService(CustomerProfileRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProfileResult update(
            String customerId,
            UpdateProfileCommand command) {

        CustomerProfile profile = repository.findById(customerId)
            .orElseThrow(() -> new ProfileNotFoundException(customerId));

        profile.changeDisplayName(command.displayName());
        profile.changeAddress(command.address());

        // ORM dirty checking flushes on transaction commit.
        return new ProfileResult(customerId, profile.getVersion());
    }
}
~~~

The version may not have incremented on the object at `return` time if the ORM only updates it on flush/commit. If the API needs to return the new version immediately, flush intentionally and read the version after flush, or return an appropriate result. Remember the transaction can still fail at commit; never send a "saved" response before the transaction actually completes.

### 6.2. Handling Exceptions at Proper Transaction Boundaries

Do not catch `OptimisticLockException` inside the same transaction, ignore it, and continue writing other changes. The transaction may already be marked rollback-only and the persistence context is no longer safe to reuse as before.

A clean strategy:

1. The update transaction fails and rolls back.
2. The application layer catches the conflict.
3. If policy permits retry, start a **new transaction**.
4. Read the fresh entity/version.
5. Recompute changes from the business intent rather than blindly reapplying the old snapshot.
6. Retry within a bound; if conflicts persist, return conflict to the caller.

Never blindly retry the whole transaction if the command embeds decisions made on stale data or triggers external side effects.

### 6.3. Bulk Updates Can Bypass @Version

JPQL bulk `UPDATE` or native SQL bypasses regular entity dirty checking. It may fail to apply `@Version`, leave the persistence context out of sync, and leave already-loaded entities stale.

When using bulk updates, explicitly include `version` in the `WHERE` clause and increment `version` in the SQL, then clear/refresh the persistence context accordingly. Do not assume every repository update query automatically enforces optimistic locking.

## 7. REST APIs with ETag and If-Match

Internal versions can be exposed over HTTP via `ETag`. The server returns a validator for the representation:

~~~http
GET /api/profiles/customer-71
Accept: application/json

HTTP/1.1 200 OK
ETag: "profile-v7"
Content-Type: application/json

{
  "customerId": "customer-71",
  "displayName": "An",
  "address": "Quận 1"
}
~~~

The client keeps the `ETag` and sends a conditional header when updating:

~~~http
PATCH /api/profiles/customer-71
If-Match: "profile-v7"
Content-Type: application/json

{
  "displayName": "An Nguyễn"
}
~~~

If the record is still at version 7, the server updates and returns the new `ETag`:

~~~http
HTTP/1.1 200 OK
ETag: "profile-v8"

{
  "customerId": "customer-71",
  "displayName": "An Nguyễn",
  "address": "Quận 1"
}
~~~

If someone else already updated to version 8, `If-Match` no longer matches:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://example.invalid/problems/version-conflict",
  "title": "Data has changed",
  "status": 412,
  "detail": "Please reload the latest version before saving."
}
~~~

`412 Precondition Failed` is the appropriate HTTP status when an `If-Match` precondition fails. An API may also use `409 Conflict` for business conflicts not tied to an HTTP precondition. Define this consistently rather than returning 500 for an ordinary concurrency conflict.

### 7.1. What If If-Match Is Missing?

If an API requires every update to supply a version, it can return `428 Precondition Required` when the client omits the precondition. This forces callers to read the representation before writing, if the API's policy chooses that behavior.

Not every endpoint needs `If-Match`. An atomic increment command or idempotent command can have different semantics. Choose the contract based on the operation and invariants.

### 7.2. ETag Is an Opaque Token

Clients should store and echo back the `ETag` verbatim rather than parsing version numbers out of the string. The server may change token generation, hash representations, or encode multiple components.

- Strong ETags are typically used for representation comparison under HTTP semantics.
- Weak ETags start with `W/` and are unsuitable for `If-Match` under strong comparison.
- The ETag must change whenever the protected representation changes per contract.
- If an API aggregates data from multiple services, one page-level ETag does not automatically guarantee an atomic snapshot across sources.
- Never allow clients to invent a new ETag or omit `If-Match` to bypass conflicts.

## 8. Partial Updates and Merging Changes

A conflict does not always have to force the user to re-enter an entire form. If two users edit independent fields, the server can conditionally merge per policy.

Example:

- A changes `displayName`.
- B changes `address`.
- Both read version 7.
- A writes version 8.
- B sends `PATCH` containing only `address` with `If-Match` version 7.
- Server returns 412 because B's snapshot is stale.

Two handling options:

**Option 1: ask the client to reload and confirm.** Safe and easy to explain; suitable for semantically coupled data.

**Option 2: server rebases the field-level patch.** If the command only changes `address` and business rules prove the name change has no impact, the server can read version 8, apply the `address` patch onto the latest version, and commit version 9. Clear `PATCH` semantics and invariants are required; never blindly merge arbitrary fields.

For example, an API can use a dedicated `UpdateAddress` command instead of sending the whole object:

~~~json
{
  "operationId": "op-address-91",
  "address": "Quận 3",
  "expectedVersion": 7
}
~~~

Even when only one field changes, the backend must decide whether that change depends on other fields. An address change can affect taxes, shipping eligibility, or fraud rules, so auto-rebasing is not always safe.

## 9. Handling Conflicts on the Client

Upon receiving 412/409, the UI should:

1. Preserve the user's entered input so work is not lost.
2. Inform the user that the data was updated by someone else.
3. Fetch the current version from the owner.
4. Compare the old values, new values, and the user's intended changes.
5. Let the user choose to keep the new version, apply their own changes, or merge if policy permits.
6. Send a new request with the new `ETag`/version after the decision.
7. Never infinitely retry the exact same payload and stale version.

Sample notice:

~~~text
This information was updated while you were editing.

Current data:
  Address: Quận 2

Your change:
  Address: Quận 3

Please reload or confirm your changes before saving.
~~~

For independent, low-risk fields, a product can perform controlled auto-rebasing. For limits, money, approval states, or access permissions, prefer explicit conflicts so an authorized user decides.

## 10. When Is Retrying Allowed and How?

Optimistic conflicts can happen frequently on hot records. Retrying helps if the new change remains valid after re-reading.

**Retry is appropriate when:**

- The command is a transformation recomputable from the fresh state.
- The business intent remains valid.
- No external side effects outside the database ran beforehand.
- Attempts are bounded with backoff/jitter.
- Each retry runs in a new transaction and re-reads fresh data.

Example incrementing a counter:

~~~text
Command: IncreaseViewCountBy(1)

Attempt 1 reads version 7 -> conflict
Attempt 2 reads version 8 -> increments count and writes version 9
~~~

**Retry is inappropriate when:**

- A user edited an entire form and needs to confirm the exact snapshot viewed.
- The command relies on an expired quote.
- A payment or transfer already called an external provider with an unknown outcome.
- A reservation passed its deadline.
- Business invariants changed such that the old intent is no longer valid.
- Retrying could trigger another side effect or bypass approval.

### 10.1. Backoff and Bounds

A retry policy can:

- Cap internal retries at 2–3 attempts, depending on workload.
- Use small jitter to prevent contending writers from colliding again in lockstep.
- Stop when consecutive conflicts exceed a threshold.
- Emit metrics and return a structured conflict to the caller.
- Not auto-retry every 409/412; distinguish version conflicts from business conflicts.
- Avoid sleeping inside transactions or holding DB connections during backoff.

If the same row always conflicts, raising retry counts will not cure contention. You may need data partitioning, per-key command serialization, per-aggregate worker queues, or moving certain operations to atomic SQL.

## 11. Optimistic Locking Differs from Idempotency

These two concepts are often confused:

| Aspect | Optimistic Locking | Idempotency |
| --- | --- | --- |
| Problem solved | Writing based on a stale snapshot/version | Same operation sent/received multiple times |
| Token | `expectedVersion`, `ETag`, row version | `idempotencyKey`, `commandId`, `operationId` |
| Condition | Current version equals expected version | Whether operation key was already processed |
| Mismatch outcome | Conflict; must re-read/merge | Return stored outcome or skip duplicate effect |
| Example | Two people editing the same profile | Client retries `POST` create order after timeout |

A single request may need **both**:

- `Idempotency-Key` ensures retrying the same `PlaceOrder` does not create a second Order.
- `ExpectedVersion` ensures `ConfirmOrder` only updates from the version the caller relied on.
- A unique constraint protects the operation key in the database.
- A version predicate protects the snapshot.

Idempotency does not prevent lost updates between two different operations. Optimistic locking does not stop the same command from being submitted repeatedly if each retry uses a fresh version and accidentally repeats side effects. Keep the two layers distinct.

## 12. Optimistic Locking vs. Pessimistic Locking

| Criterion | Optimistic | Pessimistic |
| --- | --- | --- |
| Idea | Allow parallel reads; detect conflicts at write | Lock resource to block other writers while held |
| Mechanism | Version/ETag/conditional update | `SELECT FOR UPDATE`, row locks, lock manager |
| Cost under low contention | Usually low; no long locks held | Incurs lock/wait overhead |
| Under high contention | Retries can be expensive | Can reduce retries, yet increases wait/deadlock risk |
| Impact of slow clients | Does not hold DB locks while user edits form | Must never hold transactions/locks across user interaction |
| Use cases | Profiles, configs, documents, relatively sparse updates | Balances/quotas needing serialization, high contention in short transactions |

Never open a transaction, run `SELECT FOR UPDATE`, and hold a database lock for minutes while a user edits a form. That causes lock contention, timeouts, and outages for other users.

Use pessimistic locks inside short transactions when contention is high and invariants require serialization. Use optimistic locking when conflicts are uncommon and callers can handle 412/409.

The two approaches are not mutually exclusive system-wide; different data types and workflows can choose differently.

## 13. Atomic SQL Can Be Better Than Read-Modify-Write

Not every update needs a `GET` followed by sending `expectedVersion`. If a transformation can be safely expressed in SQL, consider an atomic update.

**Avoid:**

~~~text
SELECT balance FROM accounts WHERE id = 1;  -- 100
Application computes 100 - 20 = 80
UPDATE accounts SET balance = 80 WHERE id = 1;
~~~

Two requests can both read 100 and write 80, losing one deduction.

**Better for conditional deduction:**

~~~sql
UPDATE accounts
SET balance_minor = balance_minor - :amount,
    version = version + 1
WHERE account_id = :account_id
  AND balance_minor >= :amount;
~~~

If one row is updated, the deduction satisfied the condition. Otherwise, balance may be insufficient or the account may not exist; handle outcomes appropriately.

For transferring money between two accounts, a single `UPDATE` is not enough. You need a transaction updating both accounts in a deterministic lock order, verifying sufficient funds, protecting concurrent transfers, and writing ledger entries. Optimistic per-row versions or pessimistic locks may be used, provided the **overall transaction** invariant is protected.

## 14. Multi-Row Invariants and Phantom Writes

A version on one row only protects that row. Suppose the rule is "at most two staff members off per shift":

~~~text
A reads: currently 1 person off
B reads: currently 1 person off
A requests time off -> total 2
B requests time off -> total 3
~~~

If each time-off entry is a new row and both requests only version-check their personal rows, both can succeed. The invariant spans **a set of multiple rows**, with no shared record version protecting it automatically.

Possible solutions:

- Database constraints or unique/partial indexes if expressible.
- A guard row/counter representing the quota with atomic conditional updates.
- Pessimistic lock on the resource managing the quota.
- `SERIALIZABLE` transaction isolation with serialization-failure retry handling.
- An aggregate/service owner serializing related commands.
- A reservation model with a capacity row and atomic decrements.

Choose based on the real invariant. Never claim single-row optimistic locking protects all changes related to an entity if other operations write to other tables or depend on multiple rows.

## 15. Aggregate Version and Event Ordering

In DDD, an aggregate typically carries a version to control concurrent mutations. When committing an event, `aggregateVersion` can be recorded in the same transaction:

~~~text
Order version 7
  -> ConfirmOrder
  -> commit Order version 8
  -> outbox OrderConfirmed(version=8)

Consumer receives:
  version 8 -> apply if state/version matches
  version 7 -> stale, ignore or handle per policy
  version 10 while at 8 -> detect gap, buffer/rebuild/fetch owner
~~~

Aggregate versioning helps:

- Detect stale or out-of-order events.
- Enforce optimistic concurrency at the owner.
- Prevent consumer projections from regressing state.
- Enable comparing snapshots against command expected versions.

Do not confuse `aggregateVersion` with `schemaVersion`:

- **`aggregateVersion`** tells how many times the business record has changed.
- **`schemaVersion`** tells which contract structure the payload follows.
- **`eventId`** identifies a specific event.
- **`commandId`/`idempotencyKey`** identifies an action request.

These four fields solve four different problems.

## 16. Versions in Caches and Read Models

A read model can lag behind the owner database. A client reads version 7 from a projection while the owner is already at version 8. If the client sends `expectedVersion=7` to the owner, the server rightly returns a conflict; the caller must re-read the owner or wait for the projection.

Never take a version from a stale cache and assume it is authoritative. Clarify:

- Is the version issued by the owner or fabricated by the projection?
- Which aggregate does the version belong to?
- Does the read model guarantee applying events in version order?
- Can version 8 be returned and then version 7 due to hitting another replica?
- Does the client track `minimumVisibleVersion` to prevent UI regression?
- On version gaps, does the query service fall back to the owner or return pending?

In CQRS, write models and read models can be at different points. Conditional writes must be validated at the **write owner**, not solely on a projection.

## 17. API Contract for Conflicts

A good API lets clients distinguish:

- Resource does not exist.
- Missing version condition.
- Version no longer matches.
- Business rule rejection.
- Transient technical error.

Example:

~~~http
PATCH /orders/ord-1001
If-Match: "order-v7"
Content-Type: application/json

{
  "shippingAddress": "Quận 3"
}
~~~

Version conflict:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "code": "VERSION_MISMATCH",
  "resourceId": "ord-1001",
  "expectedVersion": 7,
  "currentVersion": 8,
  "message": "The order has already been updated."
}
~~~

Do not always expose `currentVersion` or current contents to unauthorized callers. Error bodies must follow security policy and avoid leaking other tenants' data.

Common status codes:

| Status | Suggested Usage |
| --- | --- |
| 200/204 | Conditional update succeeded |
| 404 | Resource does not exist or cannot be disclosed per policy |
| 409 | Business conflict or conflict per API contract |
| 412 | HTTP precondition like `If-Match` failed |
| 428 | Server requires client to provide a precondition |
| 422 | Syntactically valid payload failing validation/business rules |
| 429 | Overload/rate limit, not a version conflict |
| 503 | Service temporarily unavailable |

Never return 500 for an ordinary version conflict; nor turn every 409 into an automatic retry.

## 18. Safe Retries in Spring

Retries can sit at the application boundary, provided each attempt runs a fresh transaction. Illustrative structure:

~~~java
public ProfileResult updateWithRetry(
        String customerId,
        UpdateProfileCommand command) {

    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return transactionalUpdater.updateOnce(customerId, command);
        } catch (OptimisticLockingFailureException ex) {
            if (attempt == maxAttempts) {
                throw new ProfileConflictException(customerId, ex);
            }

            backoffWithJitter(attempt);
        }
    }

    throw new IllegalStateException("Unreachable");
}
~~~

Separate transactional service:

~~~java
@Service
public class TransactionalProfileUpdater {
    private final CustomerProfileRepository repository;

    public TransactionalProfileUpdater(CustomerProfileRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProfileResult updateOnce(
            String customerId,
            UpdateProfileCommand command) {

        CustomerProfile profile = repository.findById(customerId)
            .orElseThrow(() -> new ProfileNotFoundException(customerId));

        // Appropriate only if the command carries a business intent
        // that can be safely reapplied onto fresh state.
        profile.changeDisplayName(command.displayName());

        repository.flush();
        return new ProfileResult(customerId, profile.getVersion());
    }
}
~~~

In Spring, calling a `@Transactional` method via self-invocation on the same object may bypass the transaction proxy. Separate beans or use `TransactionTemplate` so each attempt has a clean transaction boundary. This snippet is structural only; imports, exception mapping, policies, and version/command semantics checks must fit your project.

In particular, retrying `changeDisplayName` above could overwrite someone else's newly saved name if policy automatically reapplies the command onto the new version. For forms needing snapshot confirmation, **returning a conflict to the user** is usually more accurate. Automatic retries suit recomputable transformations such as increments, recomputations, or business-idempotent commands.

## 19. Conditional Updates with MongoDB and Document Stores

The version pattern does not apply only to SQL. A document with a `version` field:

~~~json
{
  "_id": "customer-71",
  "displayName": "An",
  "address": "Quận 1",
  "version": 7
}
~~~

Conditional update:

~~~javascript
db.customerProfiles.updateOne(
  { _id: "customer-71", version: 7 },
  {
    $set: { displayName: "An Nguyễn" },
    $inc: { version: 1 }
  }
);
~~~

If `matchedCount` is 0, the document does not exist or its version is no longer 7. Distinguish them using an appropriate query/contract and verify the filter and update execute atomically on the document per database semantics.

Across multiple documents, transactions/constraints or proper aggregate design remain necessary. Never assume single-document atomicity spans multiple collections or services.

## 20. Not Every Version Needs to Be Public

At the database layer, `version` can be a `BIGINT`. At the API layer, an opaque `ETag` may fit better. In events, `aggregateVersion` is a metadata field. On the frontend, the client holds the version token without needing to compute or display it to users.

A clean contract:

- Server generates the version/token.
- Client echoes the token when updating the snapshot it read.
- Server validates the token at the owner.
- On mismatch, return a clear conflict.
- Client never increments tokens itself or omits the condition.
- Versions are never reused in a way that tricks stale requests into looking fresh (avoiding ABA if using CAS on values that can revert).

### ABA Problem

Suppose a CAS compares a status value:

~~~text
A reads state = READY
B changes READY -> RUNNING -> READY
A sends update with expectedState = READY
~~~

The current value is `READY` again, so comparing status alone misses two intervening changes. This is the ABA problem. A monotonically increasing version detects it:

~~~text
READY v7
RUNNING v8
READY v9
~~~

A still sends `expectedVersion=7` and gets rejected, even though the state value looks the same as before.

Do not compare only business fields if change history matters. Use a version/token covering all mutations that need protection.

## 21. Where and When Should Versions Increment?

Versions should be managed at the data owner, typically inside a database transaction:

- ORM increments version upon successful flush/update.
- Conditional SQL update increments version in the same statement.
- Stored procedures increment version when invariants are satisfied.
- Document stores use atomic `$inc` alongside the `expectedVersion` filter.

Avoid:

- Letting clients submit the new version.
- Incrementing version before commit and publishing a success event even if the transaction rolls back.
- Updating only `updatedAt` without concurrency enforcement.
- Writing through a code path that skips version while another relies on `@Version`.
- Running bulk updates without incrementing version while consumers assume version reflects every change.
- Using a single system-wide counter creating unnecessary contention.

If multiple code paths write to the same table, standardize the mechanism. Database triggers or stored procedures can help in some architectures, provided you avoid double-incrementing versions or leaving the ORM persistence context unaware of the new state.

## 22. Multi-Step and Multi-Service Transactions

Optimistic locking checks contention only at one protected boundary. A cross-service workflow may need versions at each owner:

~~~text
Order v7
  -> ConfirmOrder(expectedVersion=7)
  -> Ordering commits Order v8

Inventory v12
  -> ReserveStock(expectedVersion=12)
  -> Inventory commits Reservation v13

Payment v4
  -> AuthorizePayment(operationId=...)
  -> Payments commits Payment v5
~~~

There is no single global version locking Order, Inventory, and Payment simultaneously. A Saga/process manager orchestrates commands, tracks result events, and drives compensation. Each service uses its own optimistic locking/constraints to protect its data.

If a step conflicts, the workflow reads the fresh owner state and decides whether to continue or cancel. Never replay the entire saga from the beginning if a payment was already authorized or stock reserved; side-effect steps need idempotency and reconciliation.

## 23. Updating an Aggregate with Multiple Child Records

Suppose `Order` has multiple `OrderLine`s. If every change to an `OrderLine` must increment the `Order` version, define how the aggregate root manages concurrency.

Options:

- Route all commands through the `Order` aggregate and increment the root version.
- Have per-line sequence/versions if lines are independent.
- Use transactions and constraints to protect overall invariants.
- Use the aggregate's event sequence so consumers know ordering.

If a service updates a child row directly without incrementing the root version, another command can read root version 7, miss the child change, and overwrite old state. That is a consistency bug caused by bypassing the aggregate boundary.

Conversely, incrementing the root version on unrelated changes can cause unnecessary conflicts. Scope versioning to the real invariant: an aggregate, a row, or an independent component.

## 24. Conflicts Are Not Abnormal System Errors

In an optimistic model, conflicts are a predictable outcome when writers contend. Do not log every conflict as `ERROR` when it is normal, handled behavior. However, a sudden spike in conflict rate can indicate:

- A record has become too hot.
- Many requests are updating the same aggregate concurrently.
- UI keeps forms open too long.
- Clients use overly stale cached snapshots.
- Retries without backoff trigger cascading conflicts.
- Large batch updates extend transaction durations.
- Multiple code paths update the same resource.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `optimistic_conflict_count` | Number of conditional updates failing due to version |
| `optimistic_conflict_rate` | Ratio of conflicts to total updates |
| `retry_attempts` | Number of retries before completion |
| `retry_exhausted_count` | Commands exhausting their retry budget |
| `hot_aggregate_conflicts` | Aggregates/keys causing high contention (log/trace rather than high-cardinality labels) |
| `stale_client_version_age` | How old client-held snapshots are |
| `update_latency_p95`/`p99` | Time from request to commit |
| `user_merge_rate` | Frequency of conflicts needing user merge |
| `version_gap_count` | Consumers seeing missing or out-of-order event versions |

Break down by endpoint, command type, service, and environment. Do not put high-cardinality `customerId`/`orderId` in metric labels; use sampled logs/traces with appropriate access controls.

## 25. Meaningful Concurrency Testing

A test calling updates sequentially does not prove optimistic locking works. Force two transactions to read the same version before either commits.

Scenario:

~~~text
1. Create profile version 7.
2. Transaction A reads version 7.
3. Transaction B reads version 7.
4. Synchronize at a barrier so both are ready to write.
5. A updates and commits.
6. B attempts update with expectedVersion=7.
7. Verify B conflicts and does not overwrite A's data.
8. Re-read and verify final version/state are correct.
~~~

Assertions:

- Only one update based on version 7 succeeds.
- Version increments per rules.
- No committed changes are lost.
- Conflicting transaction rolls back cleanly.
- API returns the defined conflict status.
- Retries (if any) run in a new transaction and recompute from fresh state.
- Duplicate requests with the same idempotency key create no new side effects.

### 25.1. SQL Integration Tests

Use a real database or Testcontainers to verify row counts of conditional `UPDATE`s. In-memory databases can have different locking/isolation semantics from production; never rely solely on mocked repositories.

### 25.2. JPA Tests

- Two separate persistence contexts load the same entity.
- One context commits.
- The other flushes and receives an optimistic locking exception.
- The second context's transaction rolls back.
- Reloading in a new transaction shows the first context's version/state.

### 25.3. REST ETag Tests

- `GET` returns ETag v7.
- `PATCH` with `If-Match` v7 succeeds and returns v8.
- Another `PATCH` still using v7 receives 412.
- `PATCH` missing `If-Match` receives 428 if required by the API.
- Client preserves user form input and can fetch the new version to merge.
- Weak ETags are rejected for `If-Match` per contract.
- Caches/proxies do not mix ETags across resources.

### 25.4. Load and Contention Tests

Run many writers updating one aggregate; measure throughput, conflict rate, p95/p99, and retry exhaustion. If conflict rates are high, evaluate atomic SQL, per-key queues, sharding, or short pessimistic locks. Never simply raise max retries.

## 26. Points to Watch with Isolation Levels

Version-based optimistic locking protects updates carrying the same version token, yet transaction isolation still governs other read/write anomalies.

- `READ COMMITTED` can work well with row-version conditional `UPDATE`s.
- `REPEATABLE READ`/`SNAPSHOT` can raise serialization/update conflicts depending on the engine.
- `SERIALIZABLE` can abort transactions to protect complex invariants; callers must retry properly.
- `SELECT FOR UPDATE` acquires locks and alters concurrency behavior.
- Unique/check constraints remain strong protection for invariants the database can express.

Identical isolation level names across databases do not necessarily mean identical implementations. Test on the production engine, especially around phantom rows, predicate updates, deadlocks, and transaction retries.

Do not think adding a version column replaces all constraints. If the requirement is "each customer has at most one active subscription", a unique partial index is more direct than an optimistic version on an unrelated row.

## 27. Batch Updates and Multiple Records

When updating multiple records in a batch, decide semantics:

**All-or-nothing:** every row must have the matching `expectedVersion`; if one row conflicts, roll back the entire batch. Fits when changes form an indivisible business unit.

**Partial success:** valid rows update, conflicting rows are reported individually. Fits independent batches, provided the API clearly reports per-item results.

Example multi-record conditional update:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :qty,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version
  AND available_quantity >= :qty;
~~~

If an order contains multiple SKUs, execute this per row in the same transaction in a deterministic SKU order, check every result, and roll back the entire transaction if any item is insufficient. Deterministic lock ordering reduces deadlocks when multiple orders reserve overlapping SKUs concurrently. A single transaction does not automatically protect external events; if emitting `ReservationCompleted`, write to the outbox in the same transaction.

## 28. Optimistic Locking in Inventory Workflows

Scenario of two orders competing for one SKU:

~~~text
SKU A100: available=5, version=12

Order 1 requests 4
Order 2 requests 3

Both read v12
Order 1 UPDATE ... WHERE version=12 AND available>=4
  -> succeeds: available=1, version=13

Order 2 UPDATE ... WHERE version=12 AND available>=3
  -> 0 rows: conflict

Order 2 re-reads v13, available=1
  -> business rejection: insufficient stock
~~~

Here the initial conflict is technical due to a stale snapshot. After re-reading, "insufficient stock" is a **business outcome**. Do not keep retrying infinitely once the business condition is settled.

If Inventory uses a command queue with workers processing sequentially per SKU, contention decreases, yet conditional updates remain valuable to protect data across multiple write paths or instances.

## 29. Optimistic Locking for Document Editing

For collaborative documents, there are several tiers:

- **Whole-document version:** any change increments version; simple, but high conflict rate.
- **Section/field version:** permits merging independent edits; more complex due to cross-field invariants.
- **Operation-based collaboration:** CRDTs or Operational Transformation for concurrent character/operation edits; a different model, not merely adding a version column.

Optimistic locking suits standard CRUD forms. For Google Docs-style collaborative editing, locking the whole document per keystroke causes excessive conflicts and poor UX; specialized collaboration algorithms are needed.

## 30. Versioning and Idempotency on Command Retries

A command can carry both tokens:

~~~json
{
  "commandId": "cmd-confirm-1001",
  "idempotencyKey": "confirm-order-1001-attempt-1",
  "orderId": "ord-1001",
  "expectedVersion": 7,
  "requestedAction": "CONFIRM"
}
~~~

Logical processing order:

1. Check whether the idempotency key already has a result. If semantics match, return the stored result.
2. If it is a new operation, read/verify owner state.
3. Compare `expectedVersion` against current version.
4. Check business invariants.
5. Commit state + version + outbox/result in a local transaction.
6. Persist the idempotency outcome so retries can retrieve it.
7. On version conflict, store or omit storing the conflict outcome per published idempotency policy; the caller may need a new operation after re-reading.

Define that reusing the same idempotency key with a different payload/`expectedVersion` returns a conflict. Never reuse one key for two different business intents.

## 31. Security and Tenant Boundaries

A version token is not an authorization token. Knowing ETag v7 does not authorize modifying a resource. Every request still needs:

- User/service authentication.
- Tenant/owner and resource permission verification.
- Field-level permissions if applicable.
- Version comparison at the owner after resolving the authorized resource.
- Error responses that do not leak resource existence or versions across tenants per policy.
- Replay protection for sensitive requests via appropriate idempotency/nonces.

Do not treat version as a secret; it may be transmitted publicly in APIs. If an ETag exposes internal details, use an opaque token or designed hash.

## 32. Common Implementation Mistakes

**Mistake 1 — SELECT then UPDATE without a version predicate.** Checked in application code while another writer intervenes. Put `expectedVersion` directly into the `UPDATE`.

**Mistake 2 — Comparing only low-resolution timestamps.** Two writes can share a timestamp or suffer clock skew. Use an owner-managed version.

**Mistake 3 — Forgetting to increment version after update.** Stale clients keep thinking their snapshot is current.

**Mistake 4 — Having a code path bypass `@Version`.** Bulk updates/native SQL skip versioning; stale entities can overwrite.

**Mistake 5 — Catching conflict and continuing in the same transaction.** Persistence context/transaction may be rollback-only; retry in a new transaction.

**Mistake 6 — Retrying the same stale payload infinitely.** Conflicts every time and spikes load. Re-read, intentionally rebase, or return 412.

**Mistake 7 — Merging an entire stale form.** Fields the user never touched overwrite someone else's edits. Use patch semantics and domain-aware merging.

**Mistake 8 — Using version in place of idempotency.** Retrying the same POST can create two new operations. Use idempotency keys/unique constraints.

**Mistake 9 — Using idempotency in place of version.** Two distinct commands can still overwrite each other. Use optimistic concurrency.

**Mistake 10 — Protecting one row when the invariant spans multiple rows.** Use constraints, guard rows, serializable isolation, or appropriate locks.

**Mistake 11 — Treating a projection's version as authoritative.** Projections can lag. Conditional writes must validate at the owner.

**Mistake 12 — Letting clients increment the version.** Callers can bypass checks. The server/database must manage it.

**Mistake 13 — Version token omits related fields.** Child record edits fail to bump root version, letting stale updates slip through.

**Mistake 14 — ETag does not change when the representation changes.** Client `If-Match` may be wrongly accepted.

**Mistake 15 — Using weak ETags with `If-Match`.** Strong comparison fails HTTP semantics.

**Mistake 16 — Returning 500 for ordinary conflicts.** Clients retry wrongly and observability miscounts system failures.

**Mistake 17 — Raising retries to fix a hot row.** Worsens conflict storms. Revisit serialization, data partitioning, or atomic updates.

**Mistake 18 — Not testing against a real database.** Mocks fail to reproduce concurrency/isolation and updated row counts.

**Mistake 19 — Publishing events before transaction commit.** Consumers observe unsaved facts. Write outbox inside the state transaction.

**Mistake 20 — Ignoring side effects outside the transaction.** Retrying a transaction can send emails or charge multiple times. Use outboxes, operation keys, and reconciliation.

## 33. Practice Lab: Two People Editing a Customer Profile Simultaneously

Initial data:

~~~json
{
  "customerId": "customer-71",
  "displayName": "An",
  "address": "Quận 1",
  "version": 7
}
~~~

A changes `displayName`, B changes `address`. Both `GET` version 7.

### Tasks

1. Describe the lost update if the server replaces the whole record without versioning.
2. Write the conditional `UPDATE` with `expectedVersion=7`.
3. Define the responses for the first and second writers.
4. Design `ETag`/`If-Match` for REST.
5. Decide when the server can merge a field-level patch.
6. Design UX preserving user input upon receiving 412.
7. Write a test where two transactions both read version 7 and then write concurrently.
8. Distinguish retrying with the same idempotency key from updating from a new version.
9. Explain why timestamps are insufficient to replace versions.
10. Describe a scenario where a child record changes yet the root version does not increment.

### Expected Flow

~~~text
A: GET -> ETag profile-v7
B: GET -> ETag profile-v7

A: PATCH If-Match profile-v7
   -> 200, ETag profile-v8

B: PATCH If-Match profile-v7
   -> 412 Precondition Failed
   -> preserve B's input
   -> GET profile-v8
   -> display conflict/merge
   -> B confirms new patch with ETag profile-v8
   -> 200, ETag profile-v9
~~~

If B's change is independent and the domain allows rebasing, the server can apply the address patch onto v8 state and write v9 after rechecking invariants. Otherwise, B must confirm the new snapshot. No single merge policy fits all data.

## 34. Optimistic Concurrency Design Checklist

1. **Invariant:** Which data must be protected from lost updates?
2. **Scope:** Does the version belong to a row, aggregate, document, or stream?
3. **Owner:** Which service/database has authority to increment the version?
4. **Read:** Where does the client receive `expectedVersion`/`ETag`?
5. **Write:** Are version check and update in the same atomic operation?
6. **Increment:** When does version increment—once per transaction or per field?
7. **All writers:** Do all code paths, bulk updates, and scripts obey it?
8. **Conflict:** How is 0 rows updated interpreted?
9. **HTTP:** Which contract dictates 412, 409, or 428?
10. **Retry:** Which commands are recomputable? Are there fresh transactions and retry limits?
11. **Merge:** Can field-level changes merge safely, or is user confirmation required?
12. **Idempotency:** Could request retries create duplicate operations/side effects?
13. **Multi-row:** Does the invariant span beyond a single row/version?
14. **Cache/read model:** Does the version come from an authoritative source?
15. **Events:** Are `aggregateVersion` and `schemaVersion` distinguished?
16. **External side effects:** Are outbox/operation keys/reconciliation in place?
17. **Security:** Could version tokens be mistaken for access permissions?
18. **Metrics:** Are conflicts, retry exhaustion, hot keys, and latency tracked?
19. **Tests:** Are concurrent transactions tested against a real database?
20. **UX:** Do users keep their edits on conflict and know how to resolve them?
21. **Operations:** Are there runbooks when conflict rates spike or a record turns hot?
22. **Documentation:** Do API/command contracts clearly specify expected version and conflict semantics?

---

**Principle to remember:** Optimistic locking allows multiple concurrent readers yet accepts writes only when **the current version still matches the version the caller read**. Place the version predicate directly on the write operation, increment the version in the same transaction, and return a clear conflict on mismatch. Use `ETag`/`If-Match` for HTTP, `@Version` for JPA, or conditional `UPDATE`/CAS in the database; resolve conflicts by re-reading, controlled merging, or asking the user to confirm. Optimistic locking protects snapshots against lost updates, while idempotency protects operations against repeated execution—critical systems usually need both.
