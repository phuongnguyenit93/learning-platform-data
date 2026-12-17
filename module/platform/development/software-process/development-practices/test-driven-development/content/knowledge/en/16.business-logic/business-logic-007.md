# Clarifying Safe Repeatability and Scoped Side Effects

In a system involving networks, databases, or message brokers, the same request can be sent multiple times. A client might time out even though the server finished processing; a broker might redeliver a message when a consumer has not acknowledged it; a user might click a button twice; a process might restart after completing part of its work. If every received request creates another order, another charge, or another email, the system will produce unintended side effects.

To handle this situation, two things must be clarified: **repeating the same intent must produce a stable business outcome**, and **each side effect may only execute within the scope permitted by the contract**. Safe repeatability is commonly called *idempotency*. It is not simply ignoring all duplicate requests. The system must accurately recognize an intent, distinguish a repeat request from a new one, store enough outcome state to answer retries, and control external side effects that might occur multiple times.

In Test-Driven Development (TDD), these rules should be described with tests before implementation. Tests must verify both return values and state/side effects: the same request key does not create two orders or two transactions; different keys still represent two independent intents; the same key with different content is handled explicitly; and mid-flight failures do not leave half-finished states behind.

## 1. Understanding Safe Repeatability Properly

An operation is idempotent when executing it once or multiple times with the same intent and initial conditions has the same business effect as executing it once. For a state transformation, it can be pictured as:

\[
f(f(x)) = f(x)
\]

For example, setting an account status to `LOCKED` is safely repeatable: setting `LOCKED` again does not create another lock event. Conversely, an "increment quantity by 1" operation is not idempotent: calling it twice increases the quantity by two.

| Operation | Safely repeatable? | Reason |
|---|---|---|
| `setStatus(LOCKED)` | Usually yes | The final state remains `LOCKED`. |
| `replaceAddress(address)` with the same address | Usually yes | The value is set to the same content. |
| `incrementBalance(10000)` | No | Each call adds more money. |
| `createOrder(request)` | Not naturally | Each call can create a new order. |
| `chargeCard(100000)` | Not naturally | Each call can create a new charge. |
| `sendEmail(message)` | Not naturally | Each call can send another email. |
| `PUT /profiles/42` setting the whole profile | Usually yes | The same content brings the resource to the same state, assuming no extra side effects. |
| `DELETE /profiles/42` | Usually yes regarding resource state | After the first call the resource is absent; individual responses may differ. |

Idempotency refers to business effect, and does not necessarily require byte-for-byte identical HTTP responses across calls. For example, deleting a resource the first time might return `204`, while a subsequent call returns `404`; the final state is the same. However, for an order-creation API using an idempotency key, callers typically need to receive the same order ID and result from the first execution so they know the request succeeded.

## 2. Why Can the Same Request Appear Multiple Times?

Resending requests is a common recovery mechanism. It does not always mean the user intentionally triggered the operation again.

- **Ambiguous timeout:** the server created the order and wrote the data, but the response was lost on the way back. The client does not know if the operation completed, so it resends.
- **Connection drop after sending:** the client receives no acknowledgment even though the server may have processed the request.
- **Automatic retries:** HTTP clients, SDKs, service meshes, or job schedulers retry upon transient failures.
- **At-least-once message delivery:** a broker redelivers a message when the consumer has not ACKed or the ACK was lost.
- **Repeated user action:** a submit button is clicked twice or a page is reloaded after the browser missed a response.
- **Process recovery:** a worker restarts and picks up work not yet marked complete.

The hard part is that the server may have executed side effects before the client learns the result. You cannot infer that "no response received" means "the server did nothing". Therefore, retrying state-creating operations or external service calls requires a mechanism to recognize repeated intent.

## 3. Idempotency Keys Identify a Business Intent

A common approach is for the client to send an **idempotency key** alongside the request. This key represents one decision by a user or system to perform an action. If the same intent is resent, the client must reuse the old key. If the user initiates a new action, the client generates a new key.

Example order-creation request:

```http
POST /api/orders
Idempotency-Key: checkout-2026-04-001
Content-Type: application/json

{
  "cartId": "cart-17",
  "paymentMethodId": "card-42"
}
```

The server can store the key along with its scope, request fingerprint, processing status, and generated response. When the same key arrives again:

1. If the previous request completed and the content is equivalent, return the stored result.
2. If the previous request is still in progress, apply the published policy: wait, return an in-progress status, or let the caller poll status.
3. If the same key has a different payload, reject it because one key must not represent two different intents.
4. If the key has never been used, start processing and record the outcome in a concurrency-safe manner.

Never generate a new key on the server for each client retry. If every resend gets a new key, the system cannot recognize them as the same intent.

## 4. Key Scope Must Be Explicitly Defined

A standalone key could accidentally collide between two customers or two operation types. Thus, keys usually need to be combined with a scope, such as:

- Tenant or API-calling account.
- User or customer owning the operation.
- Action type, such as `CREATE_ORDER` or `CAPTURE_PAYMENT`.
- Related resource, if the contract specifies the key is unique only within a resource.
- Caller-generated idempotency key.

You can think of the unique key as the tuple `(tenant_id, operation_type, idempotency_key)`. Another system might use `(customer_id, endpoint, key)`. Choose the scope so that the same key does not accidentally block a valid action by another caller, while also preventing a caller from reusing a key to trigger a second side effect.

For example, customer A and customer B both send the string `request-1`. If the system stores only the key string, B's request could be mistaken for a repeat of A's. Combining tenant or customer scope keeps the two independent intents separate.

Scope also needs to tie into access control. When replaying a stored response, the server must verify the current caller is authorized to view the result belonging to that key. Do not let idempotency keys become a way to access someone else's data.

## 5. Same Key with Different Payload Must Follow Explicit Rules

A key should be bound to the content of the first request. If the same key is reused with a different payload, the server must not silently return the old result or execute a new side effect.

Example:

| Call | Idempotency key | Payload | Expected behavior |
|---|---|---|---|
| 1 | `checkout-001` | Cart `cart-17`, method `card-42` | Process and store result. |
| 2 | `checkout-001` | Cart `cart-17`, method `card-42` | Return the stored result. |
| 3 | `checkout-001` | Cart `cart-18`, method `card-42` | Reject because key is already bound to a different payload. |
| 4 | `checkout-002` | Cart `cart-18`, method `card-42` | Treat as a new intent and process per business rules. |

To compare requests, you can compute a fingerprint from business-meaningful fields after normalization. Do not hash raw JSON directly if field order, whitespace, or number formatting can vary without changing meaning. Conversely, do not omit critical fields such as amount, currency, recipient account, or items.

Fingerprints should be generated from validated, normalized data. For sensitive information, avoid storing raw payloads or weak hashes that could leak data via guessing. You can store the fingerprint alongside the fields needed for conflict detection according to the system's security policy.

## 6. Storing Processing State and Generated Responses

An idempotency table can store the following information:

| Field | Purpose |
|---|---|
| `scope_key` | Unique scope and key of the intent. |
| `request_fingerprint` | Detects same key with a different payload. |
| `status` | `IN_PROGRESS`, `COMPLETED`, or retryable failure status. |
| `resource_id` | ID of the created order, transaction, or resource. |
| `response_code` | Result code returned to the caller, if response replay is needed. |
| `response_body` or `result_reference` | Stored result or reference to the result. |
| `created_at`, `completed_at` | Tracks lifecycle and retention policy. |
| `expires_at` | Key expiration timestamp per contract. |

Not every system needs to store the entire response. If a stable response can be reconstructed from `resource_id` and persisted data, keeping a reference suffices. If the response contains point-in-time details that might later change, storing a result snapshot may be more suitable.

The key needs a unique constraint in storage with appropriate consistency guarantees. Checking with a `SELECT` followed by an `INSERT` without a unique constraint or locking is not enough: two concurrent requests could both see the key missing and both start processing.

## 7. Preventing Race Conditions When Concurrent Requests Share a Key

A naive implementation can fail like this:

1. Request A queries and does not find the key.
2. Request B queries and also does not find the key.
3. A begins creating the order.
4. B also begins creating the order.
5. Both persist side effects.

To prevent this scenario, you need an atomic claim operation. You can use a database unique constraint, `INSERT ... ON CONFLICT`, a transaction with appropriate locking, or a lease-based claim mechanism. Only one request gets permission to insert the key record; the other reads the existing record's state and applies the replay or in-progress policy.

Illustrative schema example:

```sql
CREATE TABLE idempotency_record (
    scope_key VARCHAR(200) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    status VARCHAR(20) NOT NULL,
    resource_id VARCHAR(100),
    response_code INTEGER,
    response_body TEXT,
    created_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    expires_at TIMESTAMP,
    PRIMARY KEY (scope_key)
);
```

Here `scope_key` has already been constructed from tenant, operation type, and idempotency key per application conventions. Actual DDL must adjust column types, indexes, encoding, partitioning, and retention according to the database in use.

When two requests race for the same key, one succeeds in creating the record; the other hits the unique conflict and reads the existing record. Never handle a unique conflict as a generic error and generate a new key to continue, as that defeats duplicate prevention.

## 8. Distinguishing In-Progress, Completed, and Retryable States

An idempotency record should not have only two states, "present" or "absent". You need to know whether a request is still in progress or completed to decide how to respond.

| Status | Meaning | Behavior on receiving the same key again |
|---|---|---|
| `IN_PROGRESS` | A process currently holds execution ownership. | Return in-progress status, wait up to a bound, or provide a polling endpoint. |
| `COMPLETED` | Side effect and result were recorded successfully. | Replay the stored result. |
| `RETRYABLE_FAILURE` | Failure known to be retryable without irreversible side effects. | Allow continuation under the defined retry policy. |
| `FINAL_FAILURE` | Request definitively rejected per contract. | Replay the same error result or require caller to create a new intent. |

Not every failure can be retried. Validation errors, invalid amounts, or declined payments are usually final business outcomes for that request. A timeout when calling a provider can be an ambiguous state: the provider might have collected payment even though the client received no response. Never treat a timeout as a guaranteed failure and retry with a new key.

If using a lease for `IN_PROGRESS`, specify its duration, renewal mechanism, and recovery when a worker crashes. When a lease expires, another worker should only continue if it can safely determine that the prior side effect did not occur or that the downstream system itself enforces idempotency.

## 9. Do Not Confuse "Once-Delivered Message" with "Once-Executed Side Effect"

Message brokers typically provide at-least-once delivery. A consumer may receive the same message again if its ACK was not recorded. Therefore, consumers must be idempotent by event ID or message ID.

An inbox/deduplication table can track processed messages. Within the same transaction as the business change, the consumer checks and stores the event ID, then updates domain state. If the event ID already exists, skip re-execution and ACK the message.

```java
interface ProcessedMessageRepository {
    boolean claim(String consumerName, String messageId);
}

interface AccountRepository {
    void apply(AccountChange change);
}

final class AccountChangeConsumer {
    private final ProcessedMessageRepository processed;
    private final AccountRepository accounts;

    AccountChangeConsumer(
            ProcessedMessageRepository processed,
            AccountRepository accounts) {
        this.processed = processed;
        this.accounts = accounts;
    }

    void handle(AccountChangeMessage message) {
        if (!processed.claim("account-change", message.messageId())) {
            return;
        }

        accounts.apply(message.change());
    }
}
```

This snippet is an interface sketch; in a real implementation, `claim` and `apply` must participate in the same transaction if they share the same database. If `claim` commits first and `apply` fails, redelivery could be skipped even though the account change never happened. If `apply` commits first and recording the message ID fails, redelivery could apply the change a second time.

The essential point is that recording the processed message and updating business state must be atomic within the same transaction boundary, or use an equivalent recovery protocol. An in-memory boolean `claim` is insufficient to protect a consumer running across multiple instances.

## 10. Limits of "Exactly Once"

In distributed systems, you cannot rely solely on sending once or receiving once to guarantee a side effect executes exactly once. Requests can be resent, responses can be lost, and systems may not participate in a single shared transaction.

Many platforms advertise "exactly once" within a specific scope, such as delivery or offset processing inside a broker. That does not automatically guarantee an email is sent only once, a payment is charged only once, or a database and external provider always stay in sync. Identify the technology's exact guarantee boundary and any boundaries outside it.

A practical target is typically:

- Message delivery may repeat.
- Consumers process idempotently by message ID.
- Database changes and processed-message records commit together.
- External side effects use their own idempotency keys or provider deduplication mechanisms.
- Reconciliation or recovery workflows exist for ambiguous outcomes.

In this way, the system achieves business effects equivalent to "once" within a defined scope, even though infrastructure may redeliver multiple times. Describe that scope precisely rather than claiming broadly that the entire workflow is end-to-end exactly-once.

## 11. Ensuring Side Effects Are Scoped Properly with Transactional Outbox

A common bug is updating a database and publishing a message in the same method without a shared transaction:

1. Database commits the order successfully.
2. Sending the message fails due to a brief broker outage.
3. The system has an order but no event for downstream systems to process.

Or in reverse order:

1. Message is sent successfully.
2. Database rolls back.
3. Consumers receive an event for an order that does not exist.

Transactional Outbox closes this gap by writing both the business change and an outbox record within the same database transaction. A separate publisher reads the outbox and sends messages. The publisher may send duplicates if it crashes after publishing but before marking sent; thus consumers still need idempotency.

```mermaid
flowchart TD
    A[Use case receives request] --> B[Database transaction]
    B --> C[Write order]
    C --> D[Write outbox event]
    D --> E[Commit in same transaction]
    E --> F[Outbox publisher reads event]
    F --> G[Send to broker]
    G --> H[Mark as published]
    G --> I[Consumer receives message]
    I --> J[Deduplicate by event ID]
    J --> K[Apply business change and write inbox]
```

Outbox guarantees that event creation and business state changes in the database commit or roll back together. It does not guarantee the broker receives only one copy. Consumers must still tolerate duplicate messages.

An outbox record should carry a stable event ID, aggregate ID, event type, payload, creation timestamp, and publish status. The publisher needs to handle retries, backoff, error observability, and record cleanup per retention policy. Do not mark an event as published before confirming broker receipt according to the client's semantics.

## 12. Controlling Side Effects in Payment Services

Payment is an example with high stakes if retries go wrong. Suppose a client sends a request to charge 250,000 VND. The provider creates the transaction, but the response times out. The system does not know whether the transaction succeeded.

A safe workflow requires:

1. Generate a stable idempotency key for the payment intent.
2. Persist the request and key in your own system.
3. Send that key to the provider if the provider supports idempotency.
4. On retry, reuse the exact same key and business payload.
5. If the provider returns the previously created transaction, update internal state within the same transaction or recovery workflow.
6. If the outcome remains unclear, look up the transaction by reference or perform reconciliation; never generate a new key to charge again.

```java
record ChargeCommand(
    String customerId,
    long amountMinor,
    String currency,
    String idempotencyKey
) {}

record ChargeResult(String providerTransactionId, ChargeStatus status) {}

interface PaymentProvider {
    ChargeResult charge(ChargeCommand command);
}
```

`amountMinor` represents the smallest unit of the currency; do not assume all currencies have two decimal places. Contracts must state the currency and monetary representation rules explicitly. The key must remain stable for the same payment attempt, not a fresh UUID on every retry.

If a provider does not support idempotency or reference lookup, the system needs retry limits and manual/automated reconciliation procedures. No standard database transaction can roll back a charge already executed by an external provider.

## 13. Side-Effect Scope: Once per Intent or Once per Event?

"Happens only once" always begs the next question: once within what scope? For example, a confirmation email could be sent:

- Once per confirmed order.
- Once per transition of an order from `PENDING` to `CONFIRMED`.
- Once per recipient.
- Once per event ID.

These scopes are not identical. If an order is re-confirmed after cancellation under a permitted flow, a new email may be a valid side effect. If deduplicated solely by `orderId`, the system might accidentally suppress the new confirmation email. If deduplicated by event ID while the publisher generates a new event ID on each retry, duplicate emails could still be sent.

Define deduplication keys according to the semantics of the side effect. For confirmation emails, you might use `(order_id, confirmation_version, notification_type)`. For emitting an event, use a stable event ID. For payments, use a payment intent or provider idempotency key.

Do not share a single key across different kinds of side effects if they have separate lifecycles. Creating an order, charging money, sending email, and publishing events are distinct actions; each may need its own state, retry, and deduplication handling.

## 14. TDD for Safe Retry Behavior

Start with examples that have observable outcomes. For an order-creation use case, the test suite should verify:

1. First call with a new key creates one order and returns a receipt.
2. Same key, same payload returns the same receipt.
3. Same key, different payload is rejected.
4. Two concurrent requests with the same key create only one order.
5. Different keys create two independent intents when business rules allow.
6. If processing fails before side effects, state permits retry per policy.
7. If the provider outcome is ambiguous, the system keeps a reconciliation-needed state rather than charging again with a new key.
8. Side effects such as emails or events are emitted only within the defined scope.

### Unit Test: Same Key Returns Same Result

Suppose `IdempotentOrderService` uses a store and an order-creator port. The following example illustrates expected caller behavior; interface names can be adjusted to fit the project's architecture:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class IdempotentOrderServiceTest {

    @Test
    void returnsTheOriginalOrderForRepeatedRequest() {
        FakeOrderStore store = new FakeOrderStore();
        CountingOrderCreator creator = new CountingOrderCreator("order-91");
        IdempotentOrderService service = new IdempotentOrderService(store, creator);
        PlaceOrderCommand command = new PlaceOrderCommand(
            "tenant-1", "cart-17", "checkout-001"
        );

        OrderReceipt first = service.place(command);
        OrderReceipt second = service.place(command);

        assertEquals(first.orderId(), second.orderId());
        assertEquals(1, creator.callCount());
    }
}
```

The test verifies both the return value and the number of times order creation occurred. `CountingOrderCreator` is a test double counting invocations; `FakeOrderStore` simulates persisting idempotency records. In use-case tests, what must be verified is that a second order is not created for the same intent.

### Payload Conflict Test

```java
@Test
void rejectsSameKeyWhenRequestPayloadChanges() {
    IdempotentOrderService service = serviceWithEmptyStore();

    service.place(new PlaceOrderCommand(
        "tenant-1", "cart-17", "checkout-001"
    ));

    assertThrows(
        IdempotencyConflictException.class,
        () -> service.place(new PlaceOrderCommand(
            "tenant-1", "cart-18", "checkout-001"
        ))
    );
}
```

This test enforces the rule that one key represents only one payload. `IdempotencyConflictException` is an illustrative error type; the API can map it to a dedicated status code and error code per contract.

### Test That Different Keys Remain Two Intents

```java
@Test
void createsSeparateOrdersForDifferentKeys() {
    FakeOrderStore store = new FakeOrderStore();
    CountingOrderCreator creator = new CountingOrderCreator();
    IdempotentOrderService service = new IdempotentOrderService(store, creator);

    OrderReceipt first = service.place(command("checkout-001"));
    OrderReceipt second = service.place(command("checkout-002"));

    assertNotEquals(first.orderId(), second.orderId());
    assertEquals(2, creator.callCount());
}
```

Do not test only repeated calls with the same key. If the system deduplicates too broadly, it could block valid actions that use different keys. This test verifies that key scoping does not drop new intents.

## 15. Testing Concurrency at a Layer That Proves Atomicity

Unit tests using simple fakes can check key-handling logic, but cannot prove that unique constraints and transactions in a real database work properly. For two concurrent requests sharing a key, you need integration tests running against the real persistence adapter or infrastructure with equivalent semantics.

An integration test can:

1. Create a fresh test database or clean state before running.
2. Use two threads/barriers to send the same command and same idempotency key nearly simultaneously.
3. Wait for both results with a finite timeout.
4. Verify that both callers receive the same order ID or one receives an in-progress status per contract.
5. Query the database and verify that only one order, one idempotency record, and one payment intent exist.

Do not use `Thread.sleep` to try to induce contention. Use `CountDownLatch`, `CyclicBarrier`, or equivalent synchronization tools so the two calls start in a controlled way. Tests must include timeouts so CI does not hang if a deadlock occurs.

If a test runs only with a single service instance and a fake repository guarded by `synchronized`, it does not prove the database or multiple application instances can prevent race conditions. Pick test infrastructure suited to the risk being mitigated.

## 16. Testing Outbox and Idempotent Consumers

For an outbox, test at least two groups of behavior:

- When the order-creation transaction commits, both the order record and the outbox event exist.
- When the transaction rolls back, neither exists.
- The publisher can resend an event after a crash while keeping the same event ID.
- A consumer receiving the same event ID again does not apply the business change a second time.
- A consumer treats different event IDs as distinct events, even with identical payloads if the contract treats them as independent events.

Consumer tests should inspect domain state after the first delivery and after a duplicate delivery. For instance, if a `BalanceCredited` event adds 100,000 VND, delivering the same event ID twice still increases the balance only once. Delivering a different event ID with the same amount may be a new credit and should be applied per contract.

Verify that writing the inbox record and updating the balance occur in the same transaction. If the consumer sends an email or calls an external API, the database transaction does not cover that side effect; you need a subsequent outbox, provider idempotency, or a dedicated deduplication mechanism.

## 17. Expiration and Retention Policy for Idempotency Keys

Idempotency records do not necessarily have to be kept forever. However, deleting records too early can allow a late retry to execute a side effect again. The expiration policy must cover the window during which clients, brokers, and intermediary systems might retry.

When designing retention, determine:

- How long can clients retry?
- How long after can brokers redeliver messages?
- Are there jobs or reconciliation processes that resend old requests?
- How long does the payment provider retain idempotency keys?
- After a record expires, must the caller create a new key or does the server keep a tombstone to reject old keys?
- Does response data contain personal or sensitive details that must be purged earlier than metadata?

For financial side effects, simply deleting an idempotency record based on time expiration is insufficient if a transaction could still be retried or reconciled. You can keep a minimal trace longer than the full response to prevent re-execution. Timeframes must be aligned across callers, services, and providers when multiple systems are involved.

## 18. Observability and Operations for Repeated Requests

Idempotency needs observability to distinguish normal retries from errors or anomalous behavior. Logs and metrics can track:

- Counts of new requests, replayed requests, and payload-conflict requests.
- Counts of requests stuck in `IN_PROGRESS` for too long.
- Retry counts by error type and provider.
- Counts of outbox records pending publish or failing to publish.
- Counts of messages deduplicated at consumers.
- Completion times and retention durations for idempotency records.
- Counts of transactions in ambiguous states requiring reconciliation.

Do not log idempotency keys or sensitive payloads if doing so could leak information. You can log a hashed identifier or a separate correlation ID, provided requests remain traceable across services under security policy.

Metrics also help spot key misuse: a spike in same-key payload conflicts may indicate clients generating unstable keys or a bug in retry flows. Many expired `IN_PROGRESS` records may indicate crashed workers or unreleased leases.

## 19. Common Design Mistakes

- **Generating a new key on every retry:** the server treats each attempt as a new intent and triggers extra side effects.
- **Storing only the key without a fingerprint:** same key with a different payload wrongly returns an old result.
- **Missing unique constraint:** two concurrent requests both process and both create orders.
- **Marking complete before side effects succeed:** retries are skipped even though the business work did not finish.
- **Executing side effects before saving the idempotency record:** a crash in between allows a retry to run the side effect again.
- **Writing dedupe record and domain update in separate transactions:** a crash between steps loses or duplicates the effect.
- **Sharing one key across multiple action types:** creating an order and sending an email have different lifecycles yet block each other.
- **Using an overly broad key scope:** one caller accidentally blocks valid operations of another caller.
- **Using an overly narrow key scope:** retries routed to another instance or tenant fail to be recognized.
- **Treating timeouts as guaranteed failures:** the provider may have already completed the side effect.
- **Assuming outbox guarantees single delivery to consumers:** the publisher can resend after a crash.
- **Deleting records too early:** late retries create duplicate transactions or notifications.
- **Tests checking only responses:** missing duplicate orders, charges, or messages created behind the scenes.

## 20. TDD Workflow for Operations with Side Effects and Retries

When building a command that may be retried, develop one behavior at a time:

1. **Describe the business intent:** determine which actions count as the same intent and which count as new.
2. **Define the key scope:** tenant, caller, operation type, and idempotency key.
3. **Write a Red test for the first call:** verify side effects and expected result.
4. **Write a Red test for retry:** same key, same payload must return the same result and not trigger a second side effect.
5. **Write a test for conflict:** same key, different payload must be explicitly rejected.
6. **Write a test for a new key:** valid new actions must not be falsely deduplicated.
7. **Implement atomic state persistence:** use unique constraints/transactions or an equivalent claim mechanism.
8. **Test mid-flight failures:** clarify retryable states, final states, and ambiguous outcomes.
9. **Add concurrency integration tests:** verify two simultaneous requests do not create duplicate side effects.
10. **Add outbox/inbox or provider idempotency:** when workflows span multiple systems.
11. **Check retention and replay:** ensure keys live long enough and replayed responses remain meaningful.
12. **Run regression tests:** verify existing business behavior holds and side effects stay within defined bounds.

```mermaid
flowchart TD
    A[Receive command and idempotency key] --> B[Normalize payload and compute fingerprint]
    B --> C[Claim key in transaction]
    C --> D{Key already exists?}
    D -->|No| E[Execute behavior per contract]
    E --> F[Save result and completed state]
    F --> G[Return response]
    D -->|Yes| H{Fingerprint matches?}
    H -->|No| I[Reject conflict]
    H -->|Yes| J{Already completed?}
    J -->|Yes| K[Replay stored result]
    J -->|No| L[Apply IN_PROGRESS / retry policy]
```

The diagram outlines the general logic. For operations calling external providers, you cannot hold a database transaction open and assume the provider and database commit atomically. Use provider idempotency keys, store intermediate states, and design appropriate recovery/reconciliation.

## 21. Safe Repeatability Review Checklist

Before completing a use case with side effects, check:

- [ ] Have all operations that could be resent due to timeouts, retries, or redeliveries been identified?
- [ ] Does the same intent carry a stable idempotency key?
- [ ] Does the key scope include the appropriate tenant/caller and operation type?
- [ ] Is the same key with a different payload detected and rejected?
- [ ] Is claiming the key atomic when multiple requests arrive concurrently?
- [ ] Are `IN_PROGRESS`, `COMPLETED`, and retryable failure states handled clearly?
- [ ] Is the initial result stored or stably reconstructible for replay?
- [ ] Are side effects and idempotency records persisted within appropriate transaction boundaries?
- [ ] Does the external provider support idempotency or transaction lookup for handling timeouts?
- [ ] Are outbox/inbox mechanisms needed for event delivery and consumer deduplication?
- [ ] Do tests verify response, state, and side-effect counts?
- [ ] Are there integration tests for concurrency, transactions, and real adapters?
- [ ] Is the retention policy longer than the window in which retries/redeliveries can occur?
- [ ] Do logs/metrics support investigation without leaking sensitive data?

Clarifying safe repeatability helps systems withstand timeouts, retries, and message redeliveries without duplicating orders, charges, or notifications. Contracts must define the scope within which an intent is recognized, how same-key different-payload conflicts are handled, how state is stored, and which side effects are permitted. When those rules are turned into appropriate unit, integration, and contract tests, TDD helps teams build side-effecting flows with fast feedback, recoverability, and higher reliability.
