# Testing Transactions, Concurrency Conflicts, and Repeated Requests

In Domain-Driven Design (DDD), a use case typically loads an aggregate, checks permissions, executes domain behavior, persists state, and records events. When only one request runs sequentially, this flow looks simple. In a real environment, however, two requests can read the same state concurrently, multiple transactions can update the same aggregate together, clients can resend commands after timeouts, and message brokers can deliver an event multiple times.

Those situations can introduce bugs ordinary unit tests miss: lost updates, overselling stock, double charging, duplicate reservations, or saving an aggregate without its outbox event. Thus, testing is needed across multiple layers: domain behavior, application orchestration, real transactions, concurrency control, and handling of repeated requests.

This lesson focuses on **testing transactions, concurrency conflicts, and repeated requests**. The goal is designing tests that prove final state remains accurate when transactions commit or roll back, when concurrent requests contend, and when the same intent arrives multiple times. Tests must verify business-meaningful outcomes, not merely that a method was invoked.

## After This Lesson

You will be able to:

- Distinguish domain unit tests, application tests, and persistence integration tests.
- Verify transaction commits, rollbacks, flushes, and rollback rules.
- Recognize the effects of Spring Test-managed transactions.
- Test optimistic locking and pessimistic locking using independent transactions.
- Write concurrency tests with deterministic synchronization instead of sleeps.
- Verify invariants when multiple requests concurrently update an aggregate.
- Design and test idempotency keys for repeated commands.
- Test unique constraints, outbox, inbox, and consumers receiving duplicate messages.
- Distinguish safe retries from retries that can repeat side effects.
- Select database/test environments close enough to production to verify transactional behavior.

## 1. Why Test Transactions and Concurrency?

A unit test can prove an aggregate refuses to confirm a cancelled order. Yet that does not prove two concurrent requests cannot confirm the order together, or that a transaction rolls back when writing to the outbox fails.

Suppose stock has 1 item available. Two customers simultaneously submit requests to reserve 1 item:

1. Request A reads `available = 1`.
2. Request B also reads `available = 1`.
3. A checks sufficient stock.
4. B also checks sufficient stock.
5. Both write reservations.

If the system only checks in code on loaded objects without concurrency control, both can succeed. The business outcome is reserving two units when only one exists.

Another situation occurs when a client sends an order confirmation command, the server commits successfully, yet the response is lost. The client times out and retries. If the server re-executes side effects without idempotency, the system might capture payment twice or create two reservations.

### Properties to Prove

| Property | Testing Question |
|---|---|
| Atomicity | If one step fails, do all changes in the same transaction roll back together? |
| Isolation/concurrency control | Can two competing transactions violate an invariant? |
| Optimistic locking | Are writes based on a stale version detected? |
| Idempotency | Does resending the same command/request ID produce extra side effects? |
| Delivery reliability | Do outbox/inbox handle publish failures and duplicate messages? |
| Retry safety | After a timeout or conflict, does a retry use fresh state without repeating side effects? |

## 2. Choosing the Right Testing Level

Not every test needs a Spring context or database. Place each check at the appropriate level.

| Test Level | Components | What to Prove |
|---|---|---|
| Domain unit test | Aggregate, entity, value object | Invariants, state transitions, and Domain Events are right. |
| Application unit test | Command/query handler with fake ports | Orchestration, authorization, outcomes, and behavior on dependency errors. |
| Persistence integration test | Repository, ORM, database | Mapping, flush, constraints, version, and real transactions. |
| Concurrency integration test | Multiple transactions/connections | Conflicts are detected and invariants still hold. |
| Messaging integration test | Outbox, publisher, inbox, consumer | Duplicate delivery, retries, checkpoints, and atomicity. |
| API/contract test | HTTP endpoint and DTOs | Repeated requests, status codes, idempotency contract, and permissions. |

### Domain Unit Tests Do Not Need Spring

Example:

~~~java
@Test
void cannotReserveMoreThanAvailableStock() {
    InventoryItem item = InventoryItem.withStock(productId, 1);

    item.reserve(Quantity.of(1), reservationId);

    assertThrows(
        InsufficientStockException.class,
        () -> item.reserve(Quantity.of(1), anotherReservationId)
    );
}
~~~

This test verifies invariants in a sequential instance. It is very useful, yet does not simulate two transactions reading the same database version.

### Application Unit Tests Verify Orchestration

Fake repositories and fake outboxes can verify a handler invokes the right behavior, saves the aggregate, and records events. This test does not prove real database transaction rollbacks; it only verifies application logic with replaced dependencies.

### Integration Tests Verify Real Persistence Behavior

When testing transactions, locks, or constraints, run through real Spring proxies and a real database (or a test database with equivalent semantics). Mocking a transaction manager cannot prove the database rolled back data.

## 3. Testing Commit, Rollback, and Flush

A transaction can fail at several points:

- Before saving, when the domain rejects the behavior.
- When calling the repository, due to mapping or constraint errors.
- On flush, when SQL is sent to the database.
- On commit, due to optimistic locks, deadlocks, or deferred constraints.

Do not merely check that an exception was thrown; read back persisted state to verify the transaction took effect as intended.

### Example: Aggregate and Outbox Must Commit Together

Suppose the confirm-order use case saves the aggregate and appends an Integration Event to the outbox in the same transaction:

~~~java
@Service
public class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final IntegrationEventOutbox outbox;

    @Transactional
    public void handle(ConfirmOrder command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.confirm();
        orders.save(order);
        outbox.append(OrderConfirmed.from(order));
    }
}
~~~

If appending to the outbox fails, the order status must also roll back. Conversely, if the transaction rolls back because a later step fails, no outbox record may exist for the publisher to emit an event for an uncommitted change.

### Testing Rollback with Spring

~~~java
@SpringBootTest
class ConfirmOrderTransactionTest {
    @Autowired ConfirmOrderHandler handler;
    @Autowired OrderRepository orders;
    @Autowired IntegrationEventOutbox outbox;
    @Autowired OutboxFailureSwitch failureSwitch;

    @Test
    void rollsBackOrderWhenOutboxAppendFails() {
        OrderId id = givenAcceptedOrder();
        failureSwitch.failNextAppend();

        assertThrows(
            OutboxWriteException.class,
            () -> handler.handle(new ConfirmOrder(id))
        );

        Order reloaded = orders.findById(id).orElseThrow();
        assertEquals(OrderStatus.ACCEPTED, reloaded.status());
        assertEquals(0, outbox.countFor(id));
    }
}
~~~

This is an illustrative skeleton; the fixture and failure switch must be implemented in tests. The test must invoke the handler through the injected Spring bean so the transaction interceptor activates.

### Why Is Flush Needed?

ORMs can defer SQL execution until flush or commit. A test that merely calls `repository.save` and ends may not trigger constraints or optimistic locks.

With JPA:

~~~java
entityManager.persist(entity);
entityManager.flush();
~~~

Flushing forces the persistence context to synchronize changes to the database within the current transaction. It surfaces SQL errors early in tests, yet flush does not equal commit. Some errors appear only at commit, particularly deferred constraints or specific transaction manager/provider behaviors.

### Clear Before Reloading

If reading back from the same persistence context, the ORM may return the managed instance rather than fresh data from the database. Use:

~~~java
entityManager.flush();
entityManager.clear();
OrderEntity reloaded = entityManager.find(OrderEntity.class, id);
~~~

In tests verifying actual rollback/commit, ensure reads do not just pull objects from the first-level cache. Open a fresh transaction or query via a separate connection when appropriate.

## 4. Watch Out for Spring Test-Managed Transactions

Tests using `@DataJpaTest` or `@Transactional` on the test class usually run inside a transaction opened by Spring Test and rolled back when the test finishes.

This isolates data nicely, yet can mask behaviors:

- Service methods with `REQUIRED` join the already-open test transaction.
- The test ends with a rollback, so the service's real commit is never observed.
- Constraints/SQL may not run if the test does not flush.
- The test may read objects back from the persistence context, hiding cache issues.
- A concurrency test sharing the test transaction does not simulate two independent transactions.

### When to Use Test-Managed Transactions?

Suitable for simple repository tests or mapping tests needing temporary data. `@DataJpaTest` with flush/clear works well for round-trip checks.

### When Are Service-Owned Transactions Needed?

For tests proving a use case's commit/rollback, consider omitting `@Transactional` on the test method. The service invoked via proxy opens its own transaction; after the method returns, the test reads back data in a new transaction.

Another option is using `TestTransaction` to explicitly end the test transaction, though commit timing and subsequent transactions must be managed carefully.

### Avoid Preemptive Timeouts Switching Threads in Transaction Tests

Some timeout mechanisms execute the test body on another thread. Spring Test transactions are typically bound to the current thread; if a test switches threads, the test transaction may no longer apply as expected. When testing concurrency, explicitly create separate transactions per worker rather than relying on an outer test transaction.

## 5. Testing Rollback Rules and Propagation

Spring rolls back by default for `RuntimeException` and `Error`; checked exceptions require `rollbackFor` when policy demands. Tests must verify actual behavior rather than just inspecting annotations.

~~~java
@Transactional(rollbackFor = InventoryUnavailableException.class)
public void placeOrder(PlaceOrder command)
        throws InventoryUnavailableException {
    // ...
}
~~~

Cases to test:

- `RuntimeException` after modifying the aggregate rolls back the transaction.
- Checked exception listed in `rollbackFor` triggers rollback.
- Checked exception outside rollback rules behaves as designed.
- `noRollbackFor` commits only when that is business intent.
- Caught exceptions do not cause the use case to report false success.
- Inner `REQUIRED` marking rollback-only can cause outer commit to throw `UnexpectedRollbackException`.
- `REQUIRES_NEW` commits independently even if the outer transaction rolls back.

### Testing Propagation Must Call Through Proxy

If a test invokes a method within the same object via self-invocation, the proxy does not intercept the inner method. Inject the bean and invoke from outside, or place the two transaction boundaries on separate beans.

Do not test propagation by instantiating classes directly with `new`; transaction annotations are not applied by Spring in that case.

## 6. Concurrency Conflicts and Optimistic Locking

Optimistic locking suits scenarios where conflicts are infrequent. Each aggregate/entity carries a version; on update, the ORM/database updates only if the version still equals the read value.

~~~java
@Entity
public class InventoryItemEntity {
    @Id
    private UUID id;

    private int onHand;
    private int reserved;

    @Version
    private long version;

    protected InventoryItemEntity() {}
}
~~~

If two transactions both read version 7:

1. A updates successfully and version becomes 8.
2. B attempts to update assuming version is still 7.
3. Database updates 0 rows or provider detects a conflict.
4. Transaction B rolls back and the application receives an optimistic locking error.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: Read item version 7
    B->>DB: Read item version 7
    A->>DB: Update WHERE version = 7
    DB-->>A: Updated, version 8
    B->>DB: Update WHERE version = 7
    DB-->>B: Conflict, zero rows updated
    B-->>B: Rollback
~~~

### Testing Optimistic Locking with Two Independent Transactions

Tests must ensure both transactions read the same version before either is allowed to write. Do not use `Thread.sleep` hoping two threads collide at the exact right moment.

One approach uses `TransactionTemplate` per thread and `CountDownLatch` as a barrier:

~~~java
@SpringBootTest
class InventoryConcurrencyTest {
    @Autowired PlatformTransactionManager transactionManager;
    @PersistenceContext EntityManager entityManager;

    @Test
    void oneConcurrentUpdateLosesWithOptimisticLock() throws Exception {
        TransactionTemplate tx = new TransactionTemplate(transactionManager);
        UUID itemId = givenInventory(1, 0);

        CountDownLatch bothLoaded = new CountDownLatch(2);
        CountDownLatch allowWrite = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<Boolean> attempt = () -> {
            try {
                tx.execute(status -> {
                    InventoryItemEntity item =
                        entityManager.find(InventoryItemEntity.class, itemId);
                    bothLoaded.countDown();
                    await(allowWrite);

                    item.reserveOne();
                    entityManager.flush();
                    return null;
                });
                return true;
            } catch (OptimisticLockingFailureException |
                     OptimisticLockException ex) {
                return false;
            }
        };

        Future<Boolean> first = pool.submit(attempt);
        Future<Boolean> second = pool.submit(attempt);

        assertTrue(bothLoaded.await(5, TimeUnit.SECONDS));
        allowWrite.countDown();

        List<Boolean> outcomes = List.of(
            first.get(10, TimeUnit.SECONDS),
            second.get(10, TimeUnit.SECONDS)
        );
        pool.shutdownNow();

        assertEquals(1, outcomes.stream().filter(Boolean::booleanValue).count());
        assertEquals(1, outcomes.stream().filter(v -> !v).count());
        assertEquals(1, readReservedQuantityInNewTransaction(itemId));
    }
}
~~~

This is an illustrative skeleton. The `await` helper must handle `InterruptedException` and restore the interrupt flag; real tests also need to shut down the executor in `finally`/try-with-resources and set appropriate timeouts. Depending on the JPA provider, exceptions may be wrapped in Spring `DataAccessException` or surface only at commit; check the cause chain and actual exceptions of your stack.

The `EntityManager` injected in Spring applications is typically a transaction-context proxy, giving each thread its own persistence context. Never share a single raw `EntityManager` instance across two threads.

### Why Do Barriers Matter?

Without a barrier, transaction A might commit before B reads. Then B reads the new version and both succeed sequentially. The test still passes yet never reproduces the conflict it aimed to test.

Barriers guarantee both have read the same version before proceeding together. This makes tests deterministic and far less sensitive to machine speed.

### Verify Final State, Not Only Exception Counts

Tests should verify:

- Exactly one operation succeeded.
- The losing transaction left no partial mutations.
- Total reservations do not exceed stock.
- Events/outbox entries exist only for the committed operation.
- Version incremented by the exact number of successful commits.

## 7. Pessimistic Locking and Testing Locks

Pessimistic locking locks rows or resources while a transaction processes, for example in JPA:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select i from InventoryItemEntity i where i.id = :id")
Optional<InventoryItemEntity> findForUpdate(UUID id);
~~~

The second transaction must either wait for the first transaction to release the lock or fail upon lock timeout. Behavior depends on the database and lock timeout configuration.

### What to Test?

- Transaction A acquires the write lock.
- Transaction B requests the same lock and waits or times out per configuration.
- After A commits, B reads the updated state and re-evaluates preconditions.
- No two reservations exceed invariants.
- Locks release when transactions commit or roll back.

### Do Not Use Sleep to Verify Locks

Use latches or synchronization signals to know A acquired the lock before B begins. To verify B is blocked, a bounded timeout on a `Future` can be used, but never treat an arbitrary sleep duration as proof that locking works.

### Choosing Optimistic vs. Pessimistic?

| Criterion | Optimistic | Pessimistic |
|---|---|---|
| Assumption | Conflicts are rare | Conflicts may be frequent |
| Mechanism | Version check on write | Lock during processing |
| On conflict | One transaction fails, may retry | Other requests wait or time out |
| Risk | Excessive retries under high contention | Lock waits, deadlocks, held resources |
| Best suited for | Low-contention aggregates, short processing | Scarce resources, decisions needing serialization |

Do not choose locking solely by intuition. Measure contention and test with realistic workloads.

## 8. Testing Invariants Under Concurrent Load

Critical invariants must be checked after multiple transactions run concurrently. For example, inventory:

~~~java
assertTrue(item.reserved() <= item.onHand());
assertTrue(item.available() >= 0);
~~~

Or accounts:

~~~java
assertTrue(account.balance().isGreaterThanOrEqualTo(Money.zero(account.currency())));
~~~

Tests can launch multiple concurrent requests, each requesting one unit. Total successful operations must not exceed initial inventory.

### Testing Properties/Invariants After Multiple Commands

Beyond a fixed scenario, multiple command sequences can be generated and invariants verified after each commit. This helps uncover edge-state bugs, provided each command executes in a real transaction when concurrency is the goal.

### Verify Zero Lost Updates

If multiple requests increment a counter, the final result must equal the number of committed operations. Read-modify-write without locks or atomic updates causes lost updates. Tests must generate clear contention to expose this bug.

## 9. Repeated Requests and Idempotency

Clients can resend the same request because:

- The response was lost after the server committed.
- Gateway timeouts or automatic retries.
- Users clicking buttons multiple times.
- Mobile clients switching networks and retrying.
- Message brokers redelivering messages when consumers fail to ack.

Idempotency ensures processing the same intent repeatedly produces no extra unintended side effects.

### Idempotency Key

Commands can carry a key identifying the request:

~~~java
public record CapturePayment(
    PaymentId paymentId,
    Money amount,
    String idempotencyKey
) {}
~~~

Keys need clear scoping, such as tenant + actor/client + operation type. Do not use unscoped global keys if clients can pick colliding values.

### Store a Request Hash

Besides the key, store a hash of the normalized payload. If the same key arrives with a different payload, the server must reject the conflict rather than returning an old result for a semantically different request.

Example:

| Key | Request Hash | Behavior |
|---|---|---|
| K1 | H1 | Process first time and store result. |
| K1 | H1 | Return stored result, do not repeat side effects. |
| K1 | H2 | Reject because key was already used for different content. |

### Write Idempotency Records with Business Changes

For synchronous commands within one database, the transaction should include:

1. Claim/insert the idempotency key.
2. Execute aggregate behavior.
3. Save the aggregate.
4. Write outbox.
5. Save command result.
6. Commit.

If the transaction rolls back, the key is not marked completed with a fake success result. If the transaction commits, retries can read the stored result.

### Unique Constraints Protect Competing Requests

Two initial requests with the same key can arrive nearly simultaneously. Both check "does not exist yet" and attempt to insert the record. A `SELECT` check before `INSERT` is not enough.

Place a unique constraint on scope + idempotency key so the database arbitrates races. When one request wins, the other reads the committed record and compares the request hash.

If `INSERT` hits a unique violation, the current transaction may already be marked rollback-only. Do not catch that exception inside the transaction and keep reusing the same transaction as if healthy. Handle it at the appropriate boundary: roll back the failed transaction and read the result in a new transaction, or use database-supported upsert/claim primitives.

## 10. Testing Idempotency for HTTP Commands

An API command can accept an `Idempotency-Key` header:

~~~http
POST /payments/pay-1042/capture
Idempotency-Key: capture-order-1042-attempt-1
Content-Type: application/json

{
  "amount": "250000",
  "currency": "VND"
}
~~~

Key tests:

- First send: command executes and returns result.
- Retry with same key and payload: receives equivalent result, does not create a second capture.
- Same key with different payload: receives conflict per API contract.
- Two concurrent requests with same key: only one side effect commits.
- First request rolls back mid-way: retry can execute per policy.
- Response times out after commit: retry still returns stored result.
- Expired key per policy: post-expiry behavior is clearly defined.

### API-Level Test Example

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CapturePaymentApiTest {
    @Autowired MockMvc mvc;
    @Autowired PaymentRepository payments;

    @Test
    void repeatedRequestWithSameKeyDoesNotCaptureTwice() throws Exception {
        String key = "capture-pay-1042-1";

        mvc.perform(post("/payments/pay-1042/capture")
                .header("Idempotency-Key", key)
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"amount":"250000","currency":"VND"}
                    """))
            .andExpect(status().isOk());

        mvc.perform(post("/payments/pay-1042/capture")
                .header("Idempotency-Key", key)
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"amount":"250000","currency":"VND"}
                    """))
            .andExpect(status().isOk());

        assertEquals(1, payments.countCapturesFor("pay-1042"));
    }
}
~~~

This example uses Java text blocks and omits authentication/setup. The vital assertion is the count of committed business effects, not merely that both responses returned status 200.

## 11. Idempotency for Message Consumers and Inbox

Message brokers typically provide at-least-once delivery in common configurations. A consumer may finish processing yet crash before acking, causing redelivery.

An Inbox records processed event IDs. Updating the aggregate/projection and marking the Inbox should share the same transaction if residing in the same database:

~~~java
@Transactional
public void handle(StockReserved event) {
    if (inbox.exists(event.eventId())) {
        return;
    }

    OrderProcess process = processes.get(event.orderId());
    process.recordReservation(event.reservationId());
    processes.save(process);
    inbox.markProcessed(event.eventId());
}
~~~

If the transaction commits, both the state change and the Inbox marker persist together. If it rolls back, both roll back and the broker can redeliver for processing.

### Testing Duplicate Messages

1. Deliver event E the first time.
2. Verify process state/projection updated properly.
3. Redeliver the exact event ID E.
4. Verify state did not change further.
5. Verify no extra events/outbox records or side effects occurred.

### Event ID and Business Key Differ

Event ID identifies a specific message. Business key identifies a business intent or resource, such as a payment capture operation. Two events with different IDs may still represent the same business operation. In some use cases, deduplication is needed on both event ID and business key.

## 12. Retries After Conflicts and Transient Failures

Retrying is not a cure-all for every error. Classify failures:

| Error Type | Should Retry? | Condition |
|---|---|---|
| Optimistic lock conflict | Possibly | Reload fresh state and rerun logic; do not reuse stale aggregate. |
| Deadlock/serialization failure | Possibly | Retry full transaction with limits and backoff. |
| Timeout with unknown outcome | Possibly after lookup or with same idempotency key | Do not create unintended new operations. |
| Domain rule rejection | Usually no | Current state forbids action; caller must change request or wait for conditions. |
| Validation error | No | Payload needs fixing. |
| Schema/contract error | Never infinitely | Fix consumer or quarantine message. |
| Service unavailable | Possibly | Bounded retries, backoff, and appropriate circuit breaker. |

### Retries Must Re-Evaluate the Full Decision on Fresh State

After an optimistic lock conflict, never merely replay the `UPDATE` computed from the stale aggregate. Reload the aggregate, re-verify permissions and invariants, and decide whether the command is still valid.

### Retries Need Bounds

A policy typically defines:

- Maximum retry count.
- Exponential backoff.
- Jitter to prevent synchronized worker retries.
- Retryable/non-retryable error classification.
- Overall deadline.
- Logging/metrics and dead-letter handling when limits are exceeded.

Never retry in a tight loop inside a transaction marked rollback-only. Each transaction retry requires a fresh transaction boundary if required by the database.

## 13. Testing Transactional Outbox with Aggregates

The outbox solves dual writes between database and broker by writing outbound messages in the same transaction as the aggregate. Tests must prove both sides commit or roll back together.

### Scenarios

- Aggregate save succeeds and outbox append succeeds: both exist.
- Aggregate changes yet outbox append fails: both roll back.
- Transaction rolls back after outbox append: outbox entry is never published.
- Publisher sends message successfully yet crashes before marking sent: message may be redelivered; consumer must be idempotent.
- Publisher encounters broker error: record stays pending and retryable.
- Event published twice: consumer does not repeat side effects.

### Test Publisher and Consumer Separately

Do not use a mocked broker test to claim end-to-end exactly-once delivery. Test producer/outbox, broker delivery, and consumer idempotency at their respective boundaries. Systems achieve effective business-level exactly-once through durable messages plus deduplication/idempotent handling, not through a naive assumption that messages are delivered only once.

### Do Not Call the Real Broker Inside Database Transaction Tests

A database transaction test cannot roll back a message already accepted by a broker. Verify outbox records inside the transaction, then test the publisher separately. For end-to-end integration tests, isolate topics/queues and clean up test data.

## 14. Testing Isolation, Lost Updates, and Phantom Behavior

Isolation levels determine what data a transaction sees. Tests can target specific anomalies:

- Dirty read: reading uncommitted data.
- Non-repeatable read: the same row shows a different value on a second read.
- Phantom read: a range query returns a different row set because another transaction inserted/deleted rows.
- Lost update: one transaction's update overwrites another's changes.
- Write skew: two transactions update different rows yet jointly violate a multi-row invariant.

Not every database exhibits identical anomalies under the same isolation level name. Write tests against the real database engine grounded in application invariants.

### Write Skew Example

Suppose a rule requires at least one doctor on call at all times. Two transactions both read that two doctors are currently on call. A takes doctor 1 off call; B takes doctor 2 off call. Because each updates a different row, both can commit under insufficient isolation, leaving zero doctors on call.

Solutions can include:

- Modeling the schedule as a single aggregate owning the shared invariant.
- Locking a representative resource.
- Using appropriate constraints/atomic updates.
- Raising isolation levels if supported by the database and workload.

Tests need to run two transactions reading initial state concurrently and then updating, confirming the system prevents violating the invariant.

## 15. Which Database to Test Against?

In-memory databases are convenient and fast, yet do not always behave like production:

- Isolation and locking can differ.
- Deadlock/serialization failure generation differs.
- Data types, constraints, and SQL dialects differ.
- Sequence, timestamp, and index behavior differ.
- JPA providers generate different SQL per dialect.

### When Is H2 or a Lightweight DB Enough?

Suitable for simple mappings, basic repository queries, or fast tests when behavior under test does not depend on production database specifics.

### When Should Testcontainers Be Used?

For PostgreSQL, MySQL, SQL Server, or the specific production database, Testcontainers spins up the matching engine in integration tests. This is essential for optimistic/pessimistic locks, unique constraints, isolation, JSON/array types, and dialect-specific SQL.

Do not spin up containers for every unit test. Reserve database integration tests for behaviors genuinely depending on the database.

## 16. Designing Stable Concurrency Tests

Concurrency tests easily become flaky if tied to timing or machine load. Guidelines:

- Use `CountDownLatch`, `CyclicBarrier`, or `Phaser` to synchronize read/write points.
- Give each worker its own transaction and persistence context.
- Never share an `EntityManager` or Hibernate `Session` across threads.
- Set timeouts on latches and `Future`s so tests never hang indefinitely.
- Use isolated test data per test and clean up explicitly.
- Do not rely on thread scheduler order or `Thread.sleep`.
- Collect all `Future`s and inspect exceptions from workers.
- Verify final state from a fresh transaction.
- Run controlled repetitions in CI to detect flakiness, without substituting repetition counts for proper synchronization design.

### Avoid Tests Checking Only That One Thread Wins

A good concurrency test proves both the success outcome and the conflict/rejection outcome, while verifying the final invariant. Asserting only that one `Future` succeeded can miss both succeeding.

### Do Not Swallow Exceptions in Workers

If a `Callable` catches every `Exception` and returns `false`, tests might mistake configuration errors, timeouts, or `NullPointerException` for a valid conflict. Classify only expected conflict exceptions; any other error must fail the test with a clear cause.

## 17. Testing API Retries and Double Submits

Beyond service tests, verify behavior over HTTP:

- Two POSTs with identical idempotency key and body.
- Same key with different body.
- Two different keys for the same business operation.
- Response lost after commit followed by client retry.
- User double-click.
- Gateway retrying a request.
- Unauthorized caller resending a command.

Tests can verify the first and repeated responses return the same operation/result ID while the capture/reservation count increases only once.

### HTTP Status Codes Are Part of the Contract

Depending on API design, a duplicate completed request may return the earlier success response; a key conflict may return 409; an in-flight request may return 202 or an appropriate status response. Crucially, the contract must be documented so clients know whether to retry, poll, or fix the request.

Do not rely solely on status codes to verify idempotency. Inspect real side effects in the database or simulated target systems.

## 18. Common Testing Mistakes

- **Aggregate unit tests only:** misses transactions, database constraints, and concurrency.
- **Mocking the transaction manager:** fails to prove real commits/rollbacks.
- **Forgetting to flush:** constraint or optimistic lock errors never trigger.
- **Forgetting to clear the persistence context:** reads stale objects back from first-level cache.
- **Using `@Transactional` on concurrency tests:** workers may not run in independent transactions as intended.
- **Using `Thread.sleep`:** tests depend on timing and turn flaky.
- **Sharing `EntityManager` across threads:** violates thread safety and fails to simulate separate persistence contexts.
- **Asserting exceptions only:** skips checking whether partial data committed.
- **Testing aggregates without outbox:** risks publishing events for rolled-back transactions or losing events after commit.
- **Testing idempotency by method call counts:** fails to prove external side effects occurred only once.
- **Not testing same key with different payload:** keys can be misused across operations.
- **Retrying with stale aggregates:** logic executes against outdated versions.
- **Catching all exceptions in workers:** hides real test bugs.
- **Using in-memory DBs to conclude production locking behavior:** semantics can differ.
- **Claiming exactly-once solely from broker acks:** consumers can still reprocess after crashes.
- **Not cleaning up executors/threads:** test suites can hang or leak resources.

## 19. Process for Designing a Use Case Test Suite

For critical commands like `PlaceOrder`, `ReserveStock`, or `CapturePayment`, follow these steps:

1. **List invariants:** non-negative balance, non-negative stock, one capture per operation.
2. **Identify transaction boundaries:** which data and outbox entries must commit together?
3. **Write domain tests:** valid and invalid behaviors.
4. **Write application tests:** permissions, orchestration order, results, and dependency failures.
5. **Write persistence tests:** flush, constraints, versions, rollbacks, and round-trips.
6. **Write concurrency tests:** two transactions reading and writing behind barriers.
7. **Write idempotency tests:** repeated requests with same key, same key different payload, and concurrent requests.
8. **Write messaging tests:** outbox, retries, duplicate deliveries, and inbox.
9. **Write API tests:** double submits, timeout/retry contracts, and authorization.
10. **Run against an appropriate database:** Testcontainers or production-equivalent environments when needed.
11. **Verify final state:** aggregate, reservations, payments, outbox, and audit logs.
12. **Set timeouts/cleanup:** prevent dangling workers or transactions after tests.

## Review Checklist

- [ ] Domain unit tests verify invariants and events.
- [ ] Application tests verify orchestration and authorization.
- [ ] Integration tests invoke through real Spring proxies.
- [ ] Rollback tests reload data after failed transactions.
- [ ] Flush/clear are used when verifying SQL and persisted state.
- [ ] Test-managed transactions do not mask service commits.
- [ ] Optimistic locking tests have two independent transactions reading the same version.
- [ ] Pessimistic locking tests verify wait/timeout and final state.
- [ ] Concurrency tests use barriers/latches instead of sleep.
- [ ] Tests verify invariants after all transactions complete.
- [ ] Idempotency keys have scopes and request hashes.
- [ ] Same key/same payload does not repeat side effects; same key/different payload is rejected.
- [ ] Concurrent requests with the same key produce only one operation.
- [ ] Outbox and aggregate commit/roll back together.
- [ ] Inbox/consumers handle duplicate messages safely.
- [ ] Retries reload fresh state and re-run logic, with bounds.
- [ ] Tests use an appropriate database engine for critical locking/isolation behavior.
- [ ] Executors, latches, test data, and transactions are cleaned up properly.

## Conclusion

Testing transactions, concurrency, and repeated requests must prove that final business state remains accurate under failures and contention. Unit tests verify aggregates protect invariants; integration tests verify transactions and databases execute commits/rollbacks; concurrency tests verify locks/versions prevent conflicting updates; idempotency tests verify repeated requests or messages create no extra side effects. Synchronize concurrency tests with barriers, run each worker in its own transaction, inspect data post-commit, and use a database close to production for engine-dependent behavior. By combining outbox/inbox, unique constraints, request hashes, and bounded retries, systems can recover safely from timeouts, conflicts, and duplicate deliveries.
