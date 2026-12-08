# Distinguishing Business Errors, Conflicts, and Infrastructure Failures

When a customer places an order, the system might reject it because inventory has insufficient stock, detect that the order was already updated by another request, or fail to reach the database. All three situations prevent the use case from completing as hoped, yet their meanings and handling are completely different.

If all of them are collapsed into a single generic error like `REQUEST_FAILED`, the UI will not know whether to ask the customer to change quantities, reload data, or try again later. If every failure is retried, the system may repeat a business command that was already rejected or trigger a side effect twice. If raw technical messages are returned to users, the system leaks internal details and leaves users unsure what to do next.

In Domain-Driven Design (DDD), the Use Case/Application Service coordinates user or system actions. It must distinguish expected business outcomes, conflicts with current state, and technical failures so it returns an appropriate outcome. The domain model decides business rules; persistence and integration adapters detect infrastructure failures; the application layer translates those outcomes into a contract the caller can understand.

After this lesson, you will be able to:

- Distinguish business rejections, state conflicts, concurrency conflicts, and infrastructure failures.
- Identify whether an error belongs to the domain, application, or infrastructure layer.
- Design stable outcome types and error codes for a use case.
- Choose when to return a rejection result, throw an exception, or retry.
- Handle optimistic locking, unique constraints, timeouts, and unknown outcomes from external systems.
- Map errors to HTTP/APIs without coupling the domain to transport protocols.
- Test failure branches and recovery behavior of a use case.

## 1. Not Every Unsuccessful Use Case Is the Same Kind of Error

Consider the `PlaceOrder` use case:

| Situation | What happened | Meaning |
|---|---|---|
| Requested quantity exceeds available stock | Inventory cannot fulfill the request | Rejection under business rules |
| Order is already shipped so it cannot be cancelled | Current state does not permit the action | Business state conflict |
| Two staff members edit the same Order; the second request uses an old version | Data changed after it was read | Concurrency conflict |
| Database is temporarily unreachable | Application cannot complete persistence | Infrastructure failure |
| Payment provider times out after receiving capture command | Unknown whether provider processed it | External outcome unknown |

The critical distinction is: **a business error indicates the request is disallowed or cannot be satisfied under rules; a conflict indicates an assumption about state is no longer true; an infrastructure failure indicates the system cannot execute or confirm an operation due to a technical dependency.**

A single use case can encounter multiple error types in sequence. For example, a request initially hits an optimistic locking conflict; after reloading, the system discovers stock ran out and returns a business rejection. Do not keep the `CONCURRENT_UPDATE` label once state has been re-evaluated and the final cause is insufficient stock.

## 2. Three Primary Outcome Groups

### 2.1. Business Error or Rejection (Business Rejection)

A business rejection occurs when the system understands the request and has enough data to evaluate it, but a domain rule forbids the action or business conditions are unmet.

For example:

- Insufficient stock to place the order.
- Account balance is insufficient per policy.
- Order has already shipped and cannot be cancelled.
- Customer is not eligible for credit terms.
- Subscription renewal window has expired.
- Order quantity exceeds promotional cap.

These are predictable outcomes during normal system operation. The user can modify their request, pick another option, or take a different action. Therefore, business rejections do not always need to be represented as exceptions.

For example, `InsufficientStock` is a routine outcome when placing orders. The use case can return `Rejected(INSUFFICIENT_STOCK)` so the UI can display remaining stock or suggest reducing quantity.

### 2.2. Conflict

A conflict occurs when an action is performed based on an assumption about state or version, yet that assumption no longer holds when the system processes it.

Two common forms exist:

- **State conflict:** the current state is no longer compatible with the operation, such as an `Order` already being shipped when the user requests cancellation.
- **Concurrency conflict:** another operation modified the data after the current request read it, such as optimistic locking detecting a version mismatch.

A conflict may require the user to reload and confirm. For relative commands like `IncreaseQuantityBy(2)`, the system might reload and re-apply if the domain still permits it. For absolute commands like `SetQuantityTo(5)`, automatic retries risk overwriting someone else's intent.

### 2.3. Infrastructure Failure

An infrastructure failure occurs when a technical dependency fails to behave as expected or the application cannot complete a technical operation.

For example:

- Database is unavailable.
- Connection to the message broker is interrupted.
- External service returns a transient error or times out.
- Connection pool is exhausted.
- Serialization or adapter configuration error.
- Disk or storage resources are unavailable.

Some infrastructure failures are transient and retryable; others are configuration or invalid-data issues and should not be retried. Never label an error `RETRYABLE` solely because it originated in the infrastructure layer.

## 3. Distinguishing Business Validation from Business Rejection

Validation generally checks the shape and basic validity of input data. Business rejection checks a structurally valid request that fails domain rules at execution time.

| Case | Group | Example |
|---|---|---|
| Missing `orderId` | Input validation | Request missing a required field |
| `quantity = 0` | Validation or command invariant | Quantity must be greater than 0 |
| SKU does not exist | Domain/application lookup result | Product not found within context scope |
| Warehouse has 2 left, customer orders 5 | Business rejection | Insufficient stock |
| Customer is blocked from purchasing | Business rejection | Policy forbids placing order |
| Malformed JSON | Protocol/input parsing | Syntax error in payload |

The boundary between validation and domain rules depends on a field's meaning. `quantity > 0` may be a validity rule of the `Quantity` Value Object; `quantity <= availableStock` is a business rule requiring Inventory state. Do not push every check into the controller merely because it happens before calling the domain model.

A helpful rule of thumb:

- Check syntax, data types, and required fields at the input edge.
- Check value invariants inside Value Objects or appropriate constructors.
- Check state- and policy-dependent conditions inside Entities/Aggregates or Domain Services.
- Let the application layer translate outcomes into use case responses.

## 4. Distinguishing Business Conflicts from Concurrency Conflicts

These two cases are easily conflated because both can return HTTP `409 Conflict`, yet recovery strategies differ.

**State conflict:** a user requests cancelling an `Order` already in `Shipped` status. Even with zero concurrent requests, the domain rejects the action. Reloading the `Order` does not alter the rule: shipped status does not permit cancellation under current policy.

**Concurrency conflict:** a user opens an `Order` at version 7. While they edit it, someone else updates the `Order` to version 8. The first request sends `If-Match` or expected version 7. The system rejects it because data changed after being read. After reloading version 8, the user can review it and submit a new command.

| Criterion | State conflict | Concurrency conflict |
|---|---|---|
| Cause | Current domain state disallows the action | Data changed after caller read it |
| Requires version mismatch? | No | Usually yes |
| Does reloading help? | Usually no, unless state changes later | Can help the caller re-evaluate |
| Automatic retry | Usually no | Only when command is safe and re-evaluated |
| Example | Cancelling a shipped order | Updating an Order with a stale version |

A state conflict is often also a form of business rejection: the domain rejects the action because current state fails preconditions. This lesson treats it separately to emphasize how recovery differs from a concurrency conflict. With a state conflict, reloading usually only helps the user see the current state; with a concurrency conflict, reloading is a necessary step to re-evaluate the command against the new version.

A concurrency conflict can turn into a business rejection after reloading. For example, two users both reserve the last remaining stock; the second request hits a version mismatch, reloads, and discovers stock is gone. The final outcome must reflect the insufficient-stock rule.

## 5. Which Layer Does an Error Belong To?

DDD does not require every error to be an exception class. However, identifying where errors originate and where they are translated prevents inverted dependencies across layers.

| Layer | Responsibility | Outcome/error examples |
|---|---|---|
| Domain | Business rules and state | `InsufficientStock`, `OrderAlreadyShipped`, `InvalidTransfer` |
| Application | Use case coordination and outcome translation | `OrderNotFound`, `ConcurrentModification`, `OperationTemporarilyUnavailable` |
| Infrastructure | Database, broker, HTTP client, filesystem | `SQLTransientConnectionException`, timeout, broker unavailable |
| API/Presentation | Protocol and error formatting | HTTP status, error code, message, field errors |

The Domain layer should never throw `ResponseStatusException`, `HttpException`, `SQLException`, or ORM exceptions. The Domain knows only its own rules. The Application layer can recognize errors from repositories/adapters and translate them into use case outcomes. The API adapter maps those outcomes into HTTP or another protocol.

## 6. When to Use Exceptions vs. Typed Outcomes?

Exceptions are suited to signaling abnormal situations that interrupt the current execution flow, or when framework/persistence APIs use exceptions to report failures. However, common business rejections can be represented as typed outcomes so callers handle them explicitly.

For example, an order placement use case might return:

```text
Placed(orderId)
Rejected(INSUFFICIENT_STOCK)
Rejected(CUSTOMER_NOT_ELIGIBLE)
Conflict(VERSION_MISMATCH)
TemporarilyUnavailable(RETRY_LATER)
```

Callers must distinguish the branches. This can be clearer than throwing exceptions for every unsuccessful outcome.

### Use Exceptions When

- An invariant is violated where code expects valid data.
- A domain operation is called under a contract requiring success, yet preconditions no longer hold.
- An infrastructure dependency throws an exception that the application must translate.
- A transaction must roll back due to an unrecoverable error.
- Frameworks use exceptions to signal optimistic locking, constraint violations, or timeouts.
- An unexpected programming bug occurs and must be logged as a system failure.

### Use Typed Outcomes When

- Rejection is a normal outcome of the use case.
- Callers must branch on error codes.
- The API needs to return a list of validation failures or unmet conditions.
- You want to avoid using exceptions as control flow for expected cases.

Both approaches can coexist. A domain method may throw `InsufficientFundsException`, while the Application Service catches it and converts it to `Rejected(INSUFFICIENT_FUNDS)`. Alternatively, a domain policy can return `EligibilityResult`. Keep conventions consistent within a codebase and never catch and swallow exceptions.

## 7. Designing Stable Error Codes

An error code is a contract between a use case and its caller. It should express a stable meaning, independent of library exception names or database wording.

For example:

| Code | Meaning | Retryable? | Guidance |
|---|---|---|---|
| `INSUFFICIENT_STOCK` | Available stock is insufficient | Not with same quantity and state | Reduce quantity or choose another item |
| `CUSTOMER_NOT_ELIGIBLE` | Customer fails policy criteria | Not unless facts change | Review requirements or contact support |
| `ORDER_STATE_CONFLICT` | Order state disallows the action | Not automatically | Load current state and choose a valid action |
| `VERSION_CONFLICT` | Data changed since last read | Conditionally | Reload and re-evaluate command |
| `DEPENDENCY_UNAVAILABLE` | Dependency temporarily unavailable | Possibly, with limits | Retry later or defer to pending processing |
| `DEPENDENCY_OUTCOME_UNKNOWN` | Unknown whether external system processed it | Do not blindly resend | Query via idempotency/reference and reconcile |
| `UNEXPECTED_ERROR` | Unexpected failure | Depends on cause | Log and handle per incident policy |

Never use raw exception messages as error codes. For instance, `duplicate key value violates unique constraint ...` is a database detail, not a domain contract.

Error codes must be governed as the API evolves. Renaming an internal exception should not force clients to update if the contract meaning has not changed.

## 8. Representing Use Case Outcomes in Java

Java 17 can use sealed interfaces and records to model typed outcomes. Simplified example:

```java
public sealed interface PlaceOrderOutcome
        permits OrderPlacementSucceeded, OrderRejected, OrderConflict,
                OrderTemporarilyUnavailable {
}

public record OrderPlacementSucceeded(OrderId orderId)
        implements PlaceOrderOutcome {
}

public record OrderRejected(String code, String message)
        implements PlaceOrderOutcome {
}

public record OrderConflict(String code, String message)
        implements PlaceOrderOutcome {
}

public record OrderTemporarilyUnavailable(String code)
        implements PlaceOrderOutcome {
}
```

The Application Service can return this outcome to a controller or message consumer. In production code, prefer an enum or dedicated type for error codes instead of free-form strings, and omit sensitive details from exception messages in responses.

Example usage:

```java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.dao.TransientDataAccessException;

public PlaceOrderOutcome execute(PlaceOrderCommand command) {
    try {
        return transactionRunner.execute(() -> placeWithinTransaction(command));
    } catch (OptimisticLockingFailureException ex) {
        return new OrderConflict(
            "VERSION_CONFLICT",
            "Order has been updated. Please reload before continuing."
        );
    } catch (TransientDataAccessException ex) {
        return new OrderTemporarilyUnavailable("DEPENDENCY_UNAVAILABLE");
    }
}
```

This snippet is a method inside an Application Service; class declarations and dependencies are omitted. This follows Spring conventions and places `try/catch` outside the transaction boundary to catch errors that may only surface during flush/commit. With raw JPA, an adapter may catch `jakarta.persistence.OptimisticLockException` before translating it to Spring's exception. Do not catch all `RuntimeException`s and map them to `DEPENDENCY_UNAVAILABLE`; programming bugs or violated business rules could be masked.

## 9. How Should Domain Rules Be Expressed?

The domain model must protect invariants regardless of whether the caller comes from a REST API, message consumer, batch job, or admin UI.

For example:

```java
public class StockItem {
    private int availableQuantity;

    public void reserve(int requested) {
        if (requested <= 0) {
            throw new InvalidQuantityException();
        }
        if (availableQuantity < requested) {
            throw new InsufficientStockException();
        }
        availableQuantity -= requested;
    }
}
```

`InvalidQuantityException` and `InsufficientStockException` are errors with domain meaning. The domain does not need to know whether the API will return 400, 409, or 422.

If out-of-stock is a common outcome, the application can convert the exception into `OrderRejected`. If the codebase prefers typed results, `reserve()` can also return `ReservationDecision`. What matters is preventing callers from directly modifying `availableQuantity` and bypassing invariants.

### Distinguishing Input Errors from Invariants

A request can validate `quantity > 0` in the `Quantity` Value Object. Yet if the domain model can be invoked through multiple entry points, the Aggregate must still guard its core invariants. Never rely on the controller to keep domain state valid.

## 10. Handling Optimistic Locking Conflicts

Optimistic locking detects when a request tries to write against a stale version. With JPA, `@Version` usually causes the provider to throw `OptimisticLockException` or a framework-translated exception during flush/commit.

Appropriate handling flow:

1. The current transaction fails and rolls back.
2. The application layer recognizes the version conflict error.
3. If the contract dictates, return `VERSION_CONFLICT` so the client reloads.
4. If safe to auto-retry, start a new transaction and load the fresh Aggregate.
5. Re-apply the command against the new state and re-run domain rules.
6. If rules no longer permit it, return a business rejection instead of retrying further.

Never reuse the stale Aggregate or the failed persistence context. Retries must be bounded and ensure the command has appropriate semantics.

For example:

```text
Requests A and B both read StockItem version 4, available = 10

A reserves 7 -> commits successfully, version = 5, available = 3
B reserves 6 -> version mismatch
B rolls back and reloads version 5
B re-runs reserve(6) -> InsufficientStock

Final outcome: A succeeds, B is rejected on business rules
```

Conflict is a technical signal about stale state; the outcome after re-evaluation is a business decision.

## 11. Handling Unique Constraints and Duplicate Requests

Unique constraints can enforce invariants such as a customer cannot create two reservations with the same request code, or an `Order` can have only one active `Invoice` under specific rules.

When an insert violates a unique constraint, the database raises a persistence error. The application must know what that constraint represents:

- If it enforces a known domain rule, translate it into a business conflict like `DUPLICATE_RESERVATION`.
- If the duplicate stems from a retried request carrying the same idempotency key, return the stored result.
- If the constraint violation is unexpected due to a bug or bad data, log it as a system failure and investigate.

Do not classify every `DataIntegrityViolationException` as `DUPLICATE_REQUEST`. It could be a foreign key violation, not-null violation, check constraint, or other data issue. Adapters must identify specific constraints, and application mappings must be deliberate.

### Idempotency Keys

Clients can supply an idempotency key for commands creating transactions. The server stores the key alongside the outcome. Upon receiving the same key again:

- If the command has completed, return the prior outcome.
- If the command is in progress, return an in-progress status or retry instructions per contract.
- If the key is reused with a different payload, reject per policy.

Idempotency is especially critical when a client times out and does not know whether the server committed. Resending with a new key risks creating a second transaction.

## 12. Infrastructure Failures: Transient, Permanent, and Unknown Outcome

Not all infrastructure failures are alike. Classify them by recoverability and certainty of outcome.

### Transient Failure

Temporary issues such as database failover, brief broker disconnection, or an external service returning 503. Retrying after a pause may succeed.

### Permanent/Configuration Failure

Examples include missing credentials, wrong URLs, incompatible schemas, or denied permissions. Repeated retries will not fix the root cause. Configuration or access rights must be fixed.

### Unknown Outcome

A request was sent to an external system, yet the client timed out before receiving a response. The provider may have processed it successfully without the application knowing. This is not an error you can blindly retry.

For instance, a payment provider captured funds, yet the response was lost. Sending another capture command as a fresh request risks double-charging. Use an idempotency key, query status by reference, or run reconciliation before deciding.

| Error type | Example | Retry? | Action |
|---|---|---|---|
| Transient | Connection reset, temporary 503 | Conditionally | Bounded retry with backoff and jitter |
| Permanent | Bad credentials, schema mismatch | No | Fix configuration or contract |
| Unknown outcome | Timeout after sending payment command | Do not blindly resend | Query status / reconcile using idempotency key |
| Business rejection | Insufficient stock | Not with same conditions | Adjust request or wait for new state |
| Concurrency conflict | Version mismatch | Conditionally | New transaction, reload, and re-evaluate |

## 13. Retries Must Be Conditional

Retrying is a policy, not a default reflex when catching exceptions.

Before retrying, ask:

- Is the failure likely transient?
- Is the operation idempotent?
- Are we certain the previous attempt did not commit?
- Can the command be re-evaluated against fresh state?
- Are there limits on attempt count and total retry duration?
- Are backoff and jitter applied to prevent thundering herds?
- When retries are exhausted, what outcome does the system return and is an alert needed?

### Do Not Retry Business Rejections

If stock is insufficient, retrying immediately with the same quantity and state will keep failing. Retrying only makes sense when state changes or the request is adjusted. You can schedule a retry when new stock arrives, yet that is an event-driven workflow rather than a tight retry loop.

### Retrying Concurrency Conflicts

Some commands can be retried after reloading the Aggregate. Distinguish relative commands from absolute ones:

- `IncreaseQuantityBy(2)`: can be re-applied if invariants still hold.
- `SetQuantityTo(5)`: need to know whether the user still intends to overwrite the new value.
- `CancelOrder`: must re-evaluate the `Order`'s state after reloading.

### Retrying Transient Infrastructure Failures

Safe to retry if the operation is safe or idempotent. Use exponential backoff and time bounds. Never hold a transaction open while waiting to retry; each attempt needs a fresh transaction/connection and must reload data if state can change.

## 14. Transaction Rollback and When Errors Surface

An error might only occur when the ORM flushes or the transaction commits, not necessarily on the line calling `save()`. Therefore, catching exceptions solely around a single repository call may miss it.

Spring example:

```java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.transaction.support.TransactionTemplate;

public PlaceOrderOutcome execute(PlaceOrderCommand command) {
    try {
        return transactionTemplate.execute(status -> {
            Order order = orders.findById(command.orderId())
                .orElseThrow(OrderNotFoundException::new);

            order.place(command.quantity());
            orders.save(order);
            return new OrderPlacementSucceeded(order.id());
        });
    } catch (OptimisticLockingFailureException ex) {
        return new OrderConflict(
            "VERSION_CONFLICT",
            "Order has changed. Please reload before continuing."
        );
    } catch (TransientDataAccessException ex) {
        return new OrderTemporarilyUnavailable("DEPENDENCY_UNAVAILABLE");
    }
}
```

The snippet places `try/catch` outside `transactionTemplate.execute()` to capture failures raised during transaction completion. Depending on configuration, `TransactionTemplate` rolls back when the callback throws a runtime exception. When using `@Transactional`, note that exceptions can surface at the proxy boundary when the method returns and commit executes.

Mapping `TransientDataAccessException` to unavailable is only appropriate when the adapter is certain the operation has not committed and is safe to retry. If the connection drops precisely while sending `COMMIT` and the application cannot tell whether the database committed, represent it as `OUTCOME_UNKNOWN` and reconcile by idempotency key/reference. Never assume every commit-time connection error means the transaction rolled back.

Never catch an exception and continue using a transaction already marked rollback-only. When retrying, start a brand-new transaction.

### Do Not Swallow Errors

Code like this is dangerous:

```java
try {
    orders.save(order);
} catch (Exception ignored) {
    // continue and return success
}
```

The use case might report success even though data was never saved. If an error is an expected outcome, translate it into an explicit outcome; if it is a technical failure, let the transaction roll back and handle it at the appropriate boundary.

## 15. Mapping Errors to HTTP/API

Domain and application layers should not know HTTP status codes. Controllers/API adapters translate use case outcomes into responses per contract.

Reference mapping table:

| Use case outcome | Possible HTTP status | Meaning to client |
|---|---:|---|
| Malformed syntax/types | `400 Bad Request` | Fix request |
| Unauthenticated/unauthorized | `401` / `403` | Log in or check permissions |
| Resource not found | `404 Not Found` | Check ID or access scope |
| Business validation failed | `422 Unprocessable Content` or `400` per contract | Adjust data/conditions |
| State/concurrency conflict | `409 Conflict` | Reload or pick another action |
| `If-Match` no longer holds | `412 Precondition Failed` | Read fresh representation then decide |
| Dependency temporarily unavailable | `503 Service Unavailable` | Retry later if request is safe |
| Gateway timed out waiting on external system | `504 Gateway Timeout` | Outcome may require lookup if side effect was sent |
| Unexpected failure | `500 Internal Server Error` | Cannot self-recover from current request |

This is reference guidance; the system's API contract must be consistent. A business rejection does not always have to be 422, nor must every conflict return 409. For instance, an unsatisfied `If-Match` condition has dedicated HTTP semantics of 412.

### What Should an Error Response Contain?

An error response might include:

```json
{
  "code": "VERSION_CONFLICT",
  "message": "Order has been updated. Please reload before continuing.",
  "correlationId": "c7a2f8...",
  "retryable": false
}
```

Validation errors can include a list of field errors. Transient errors can include `Retry-After` if appropriate. Never return stack traces, SQL, table names, credentials, internal addresses, or raw exception messages to clients.

## 16. Business Errors Should Not Leak Sensitive Data

Messages should help users understand the next step without disclosing information they are not entitled to see.

For example, when a user enters a non-existent customer ID, returning "this customer is locked due to overdue debt" leaks account status. Depending on the use case, the response may simply state "Unable to process request with the provided information."

The domain still needs internal reason codes for auditing and handling. The API adapter decides how much detail can be disclosed publicly based on permissions and security policy.

## 17. Handling Errors When Using Domain Events and Outbox

A use case may commit an `Order` and outbox record successfully, yet the publisher or consumer fails later. Do not turn the initial command's outcome into a failure once the `Order` has committed.

For example:

```text
PlaceOrder
  -> Order + Outbox record commit succeeds
  -> API returns OrderPlaced

Outbox Publisher
  -> dispatches Integration Event
  -> broker temporarily unavailable
  -> retries per policy
```

The `PlaceOrder` command succeeded; event delivery is a separate process to monitor. If a consumer fails to process it, the message can be retried or routed to a dead-letter queue. A Process Manager can keep the `Order` awaiting Inventory if reserving stock is mandatory before fulfillment.

Distinguish between:

- **Command committed:** the source context's fact is durably recorded.
- **Message published:** the broker received the message per publisher contract.
- **Consumer processed:** the target context finished its reaction.

These three milestones are not synonymous. An API must not claim "stock reserved" merely because `ReserveStock` was published; wait for `StockReserved` if that is a business precondition.

## 18. External System Failures and Unknown Outcomes

Timeouts are a special case. Failing to receive a response does not prove the server or provider never processed the request.

Payment example:

1. Payment Context sends a capture command with idempotency key `PAY-ORDER-123`.
2. Provider receives it and captures funds successfully.
3. The response is lost in transit.
4. Payment Context hits a timeout.

Never automatically issue a new payment attempt with a different key. Query the provider using the old reference/key or resend the same key if the provider guarantees idempotency. If the outcome cannot be determined, keep the transaction in `OutcomeUnknown`/`PendingReconciliation` status and reconcile.

An unknown state is a meaningful operational state. It prevents the system from falsely concluding a payment succeeded or failed without evidence.

## 19. Observability, Logging, and Correlation

When a use case fails, capture enough information to diagnose the root cause without logging sensitive data.

Useful fields:

| Field | Purpose |
|---|---|
| `correlationId` / `traceId` | Trace a request across services |
| `useCase` | Identify the executing operation |
| `errorCode` | Classify failure per internal contract |
| `aggregateId` | Identify the involved Aggregate, if logging is allowed |
| `expectedVersion` / `actualVersion` | Investigate concurrency conflicts |
| `dependency` | Identify failing database, broker, or provider |
| `attempt` | Track retry count |
| `duration` | Detect timeouts or rising latency |
| `idempotencyKey` | Correlate retried requests without logging sensitive payloads |

Metrics can track rates of business rejections, version conflicts, transient failures, unknown-outcome timeouts, retry counts, outbox backlog, and dead-letter counts. A sudden spike in business rejections may indicate a policy change or data issue rather than an infrastructure outage.

## 20. Testing Each Error Category

A use case should test both successful outcomes and meaningful failure branches. Do not simply assert that any exception was thrown.

| Category | Required tests |
|---|---|
| Input validation | Missing fields, bad formats, negative or zero quantity |
| Business rejection | Insufficient stock, ineligible customer, disallowed state |
| State conflict | Cancelling shipped Order, editing closed entity |
| Concurrency conflict | Two transactions read same version; one is rejected on commit |
| Infrastructure transient | Database/broker temporarily unavailable; bounded retries |
| Permanent infrastructure | Bad credentials/config; no infinite retries |
| Unknown outcome | Timeout after sending payment command; lookup by idempotency key |
| Duplicate request/event | Same key or event ID does not apply business effect twice |
| Transaction rollback | Failure in final step rolls back all atomic changes |
| Error mapping | Domain outcome maps to proper status/code without leaking internals |

### Business Rejection Test Example

```java
@Test
void rejectsOrderWhenStockIsInsufficient() {
    StockItem stock = new StockItem(2);

    assertThrows(InsufficientStockException.class,
        () -> stock.reserve(3));

    assertEquals(2, stock.availableQuantity());
}
```

The test verifies the domain rule and confirms state remains unchanged when the action is rejected.

### Concurrency Test Example

Integration tests need two independent transactions or persistence contexts:

```text
Given StockItem has quantity 10 and version 4
And transaction A and B both load version 4
When A reserves 7 and commits
And B attempts to reserve 6 and commits
Then B receives a concurrency conflict
And latest available quantity remains 3
```

Optimistic locking cannot be proven with a unit test against a single in-memory object.

### Retry and Idempotency Test Example

```text
Given Payment provider has accepted capture for key K
And the response was lost
When the application retries with the same key K
Then provider returns the existing outcome
And only one capture exists
```

This test verifies the application does not initiate a new payment attempt when the previous outcome is unclear.

## 21. Common Mistakes

**Collapsing all errors into `500`.** Callers cannot tell whether to fix the request, reload data, or retry later.

**Using exceptions for every business rejection.** Predictable outcomes become hard-to-read control flow and get logged as system errors. Use typed outcomes for normal branches.

**Returning technical errors from the domain.** The domain should not depend on HTTP, SQL, or ORM exceptions. Translate at the application/adapter boundary.

**Retrying every exception.** Business rejections, configuration errors, and unknown outcomes cannot be fixed by blind retries.

**Treating every unique constraint violation as a duplicate request.** Identify the specific constraint and understand the invariant it protects.

**Catching an exception inside a transaction and continuing.** The transaction may already be marked rollback-only or the persistence context may be corrupted.

**Reusing a stale Aggregate after an optimistic conflict.** Roll back, reload in a new transaction, and re-evaluate the command.

**Treating timeouts as guaranteed failures.** External systems may have processed the request. Use idempotency and reconciliation.

**Letting APIs return stack traces or SQL.** This leaks internal details and creates unstable contracts.

**Using error messages for control logic.** Clients should not parse Vietnamese strings or exception messages to drive behavior. Use stable error codes.

## 22. Workflow for Classifying and Handling Errors in a Use Case

When designing a use case, follow these steps:

**Step 1: List business outcomes.** What forms of success exist? Which rejection reasons are normal?

**Step 2: Identify state conflicts.** Are there actions only valid in certain states? When state no longer matches, what should the caller do?

**Step 3: Identify concurrency points.** Which Aggregates are versioned? Which unique constraints or atomic write conditions protect invariants?

**Step 4: List infrastructure dependencies.** How can databases, brokers, API providers, or file stores fail?

**Step 5: Classify retryability.** Transient, permanent, or unknown outcome? Is the command idempotent?

**Step 6: Define outcomes/error codes.** Which code, details, and next action does the caller need?

**Step 7: Place translations at the right layers.** Domain expresses rules; application coordinates and classifies; adapters map to HTTP/message contracts.

**Step 8: Define transaction behavior.** Which errors must roll back? Do exceptions appear at flush/commit or directly at repository calls?

**Step 9: Design retries and idempotency.** Bounded retries, fresh transactions, identical idempotency keys, and reconciliation when needed.

**Step 10: Test and observe.** Test every error class, track metrics, correlation IDs, and alerts for non-self-healing failures.

## 23. Error Handling Review Checklist

- [ ] Business rejections are distinguished from technical errors.
- [ ] State conflicts are distinguished from concurrency conflicts.
- [ ] Validation sits at the right boundary and does not replace domain invariants.
- [ ] Domain does not depend on HTTP, SQL, ORM, or broker exceptions.
- [ ] Use case exposes stable outcomes/error codes.
- [ ] Callers have clear guidance for each outcome category.
- [ ] Only recoverable failures and safe operations are retried.
- [ ] Retries have bounds, backoff, and proper transaction boundaries.
- [ ] After a version conflict, the Aggregate is reloaded in a fresh transaction.
- [ ] Unique constraints are mapped according to their specific constraint meaning.
- [ ] Unknown outcomes are handled via idempotency or reconciliation.
- [ ] Persistence errors at flush/commit are caught at the transaction boundary.
- [ ] Transactions roll back when a mandatory change fails.
- [ ] API does not leak stack traces, SQL, or sensitive information.
- [ ] Logs/metrics include correlation and useful error codes.
- [ ] Tests cover business rejections, conflicts, transient failures, duplicates, and rollbacks.

## 24. Self-Check Exercise

A `ConfirmBooking` use case must reserve a room for a date range and collect a deposit. The system encounters these situations:

1. User submits a check-out time earlier than check-in time.
2. The room was booked by someone else while the user was filling out the form.
3. Optimistic locking detects that `RoomAvailability`'s version changed.
4. Database loses connection on commit.
5. Payment provider times out after receiving the charge command.
6. Client resends the same request after receiving no response.
7. Confirmation email fails after `Booking` has committed.

Classify each situation and answer:

- Which situations are validation, business rejection, state/concurrency conflict, or infrastructure failure?
- Which situations can be retried automatically?
- Which situations require reloading and re-evaluating domain rules?
- Which situations require an idempotency key or reconciliation?
- When the email fails, should `Booking` roll back?
- Which error codes or statuses should the API return so the client knows the next step?

Suggested answers:

| Situation | Classification | Appropriate handling |
|---|---|---|
| Check-out earlier than check-in | Validation/domain value rule | Reject request and ask user to fix times |
| Room already booked | Business rejection or state conflict depending on model | Do not confirm booking; suggest other dates |
| `RoomAvailability` version changed | Concurrency conflict | Roll back, reload, and re-evaluate booking availability |
| Database loses connection on commit | Infrastructure failure; commit outcome may need verification | Do not assert failure if commit outcome is unclear; check via booking/idempotency reference |
| Payment provider timeout | Unknown outcome | Query/retry with same idempotency key, reconcile before creating a new charge |
| Client resends request | Duplicate command | Return stored result by idempotency key |
| Email fails after commit | Side-effect delivery failure | Retry via outbox; `Booking` remains confirmed if email is not a mandatory invariant |

Specific HTTP statuses depend on the API contract. For example, stale `If-Match` can return 412; state conflict can return 409; validation can return 400 or 422; transient dependency errors can return 503. For unknown payment outcomes, the response should indicate a verifying/pending state rather than asserting payment failed.

## Conclusion

Business rejections, conflicts, and infrastructure failures are distinct outcomes requiring different handling. Business rejections reflect domain rules; state conflicts indicate an action incompatible with current state; concurrency conflicts indicate data changed after being read; infrastructure failures reflect technical dependency outages. Timeouts from external systems can also produce unknown outcomes, requiring idempotency and reconciliation.

Let the domain model protect rules, the application layer coordinate and translate use case outcomes, and adapters map them to HTTP or message contracts. Retry only when errors are recoverable and operations are safe; after concurrency conflicts, reload and re-evaluate commands. Stable error codes, proper transaction rollbacks, idempotency, and testing every branch help callers know what to do and keep the system accurate when failures occur.
