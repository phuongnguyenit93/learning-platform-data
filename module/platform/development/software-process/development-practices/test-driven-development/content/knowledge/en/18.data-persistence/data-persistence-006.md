# Testing Transactions, Rollback, and Consistency Based on Expected Behavior

In applications with data persistence, a business action often involves multiple write operations. A money transfer needs to debit the source account balance, credit the destination account balance, and record the transaction. Placing an order may require saving the order, deducting inventory, and creating a payment record. If a step fails after an earlier step has written data, the system can end up in an inconsistent partial state.

Test-Driven Development (TDD) helps describe upfront what must happen in both success and failure scenarios. We write tests for the business outcome, run them to observe Red, implement the minimal transaction boundary to achieve Green, and then refactor once the structure is clear. With durable data, tests must verify post-commit state, post-rollback state, and invariants that must always hold.

This lesson uses a money transfer between two accounts as its running example. The goal is to test transaction atomicity, rollback capability when a write operation fails, and data consistency after every outcome.

## 1. Define Behaviors and Invariants Before Writing Tests

Before choosing transaction APIs or annotations, express business rules in terms of observable and testable outcomes.

For the transfer example, suppose the business specifies:

1. The transfer amount must be greater than 0.
2. Source and destination accounts must exist and be distinct.
3. The source account must have sufficient balance.
4. On a successful transfer, the source balance decreases by the exact amount and the destination balance increases by the exact amount.
5. The combined balance of both accounts does not change during an internal transfer.
6. A successful transfer has exactly one history record.
7. If any write operation within the transfer fails, every change belonging to that transaction must be rolled back.
8. A failed transfer must not leave behind a completed transfer record.

This is an illustrative contract for the lesson. A real system must clarify fees, limits, currencies, frozen accounts, duplicate requests, concurrency handling, and rounding rules before writing assertions.

### Data Invariants

An invariant is a condition that must hold before and after every completed business operation. For example:

- Balances must never be negative.
- Every transaction ID is unique.
- Accounts referenced in a transfer record must exist.
- Each successful transfer must have a corresponding debit and credit.
- Total debits and credits must balance within the same currency.

Not every invariant can be protected by a single SQL statement. Constraints like `CHECK`, `UNIQUE`, and foreign keys should be placed in the database where appropriate; business rules spanning multiple records must be enforced inside a transaction or an equivalent consistency mechanism.

## 2. Building a Test List for Transactions and Rollback

The list below helps identify test cases before implementation:

| ID | Scenario | Expected outcome | Priority |
|---|---|---|---|
| TX01 | Valid transfer | Source decreases, destination increases, one history record exists | P0 |
| TX02 | Zero or negative amount | Rejected, data unchanged | P0 |
| TX03 | Insufficient source balance | Rejected, no debit or credit | P0 |
| TX04 | Nonexistent destination account | Rejected, source balance unchanged | P0 |
| TX05 | Same source and destination account | Rejected per contract | P1 |
| TX06 | Debit succeeds but credit fails | Debit is rolled back | P0 |
| TX07 | Balance updates succeed but history insert fails | All related changes rolled back | P0 |
| TX08 | Two concurrent requests draw on the same source balance | No overdraft; invariants remain true | P0 |
| TX09 | Resubmitting the same request ID | Does not create duplicate transfers or debits | P1 |
| TX10 | Reading data after the service returns success | Results are committed and visible from a fresh transaction | P0 |

You do not have to implement every test at once. Start from the happy path, then add rejection cases, mid-operation failures, and concurrent contention according to risk.

## 3. Understand Transactions Through Behavior, Not Only Annotations

A transaction groups multiple data operations into a single unit of work. The ACID properties are commonly used to describe transaction behavior:

- **Atomicity:** either all changes in the transaction commit, or all roll back.
- **Consistency:** the transaction moves data from one valid state to another, preserving defined constraints and invariants.
- **Isolation:** concurrent transactions cannot observe or cause intermediate states that violate the chosen isolation level.
- **Durability:** once committed successfully, data is guaranteed by the database to persist according to system configuration and guarantees.

Isolation levels and execution details can vary across databases. Do not assume every DBMS handles every scenario identically. Write tests against the database engine the application supports and verify key behaviors in the right environment.

An annotation like `@Transactional` is merely a way to ask the framework to manage transaction boundaries. The essential proof remains the state of the data after the service succeeds or fails.

## 4. Designing Transaction Boundaries Around a Business Behavior

A transaction should wrap all write operations that must succeed or fail together. Money transfer example:

```text
Transfer request
       |
       v
Validate amount and accounts
       |
       v
Begin transaction
       |
       v
Read and lock source/destination
       |
       v
Debit source account
       |
       v
Credit destination account
       |
       v
Insert transfer history
       |
       v
Commit transaction

Any write failure -> Rollback all writes
```

If debiting, crediting, and recording history form an indivisible business behavior, they belong in the same transaction boundary. If inserting history fails while balances remain altered, the data no longer reflects a complete transfer.

Avoid opening transactions too early or holding them open while waiting on slow network calls. Long-running transactions prolong lock duration, reduce concurrency throughput, and risk timeouts. Calls to external services require appropriate designs such as transactional outbox, sagas, or compensation mechanisms; database rollback cannot undo an email already sent or a payment already accepted by another system.

## 5. Schema Example with Data Constraints

An illustrative schema may contain an account table and a transfer history table:

```sql
CREATE TABLE account (
    account_id VARCHAR(40) PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_account_balance_nonnegative CHECK (balance >= 0)
);

CREATE TABLE transfer_record (
    transfer_id VARCHAR(40) PRIMARY KEY,
    source_account_id VARCHAR(40) NOT NULL REFERENCES account(account_id),
    destination_account_id VARCHAR(40) NOT NULL REFERENCES account(account_id),
    amount DECIMAL(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT ck_transfer_amount_positive CHECK (amount > 0),
    CONSTRAINT ck_transfer_accounts_different
        CHECK (source_account_id <> destination_account_id)
);
```

Database constraints are the last line of defense for persisted data. Application validation is still necessary to return clear business errors and avoid unnecessary work. However, pre-write validation does not replace constraints: two concurrent transactions can both pass the same pre-write check.

Data types, constraint syntax, and timestamp behavior may need adjustments for specific databases. In integration tests, use the same database family or an environment compatible with production.

## 6. Writing the First Test for a Successful Transfer

The first test verifies basic behavior: the source account has enough funds, the destination account exists, and once the service returns success both balances have updated.

The example below uses Spring Boot, JUnit 5, and `JdbcTemplate` in an integration test against a test database. `TransferService` and the repositories are application components.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class TransferTransactionIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired TransferService transferService;

    @BeforeEach
    void seedAccounts() {
        jdbc.update("DELETE FROM transfer_record");
        jdbc.update("DELETE FROM account");
        jdbc.update("INSERT INTO account(account_id, balance, version) VALUES (?, ?, 0)",
                "A-100", new BigDecimal("100.00"));
        jdbc.update("INSERT INTO account(account_id, balance, version) VALUES (?, ?, 0)",
                "B-200", new BigDecimal("20.00"));
    }

    @Test
    void transfersMoneyAndPersistsOneRecord() {
        transferService.transfer("TX-001", "A-100", "B-200",
                new BigDecimal("30.00"));

        assertEquals(new BigDecimal("70.00"), balanceOf("A-100"));
        assertEquals(new BigDecimal("50.00"), balanceOf("B-200"));
        assertEquals(1, countTransfers("TX-001"));
    }

    private BigDecimal balanceOf(String accountId) {
        return jdbc.queryForObject(
                "SELECT balance FROM account WHERE account_id = ?",
                BigDecimal.class, accountId);
    }

    private int countTransfers(String transferId) {
        return jdbc.queryForObject(
                "SELECT COUNT(*) FROM transfer_record WHERE transfer_id = ?",
                Integer.class, transferId);
    }
}
```

This test illustrates database fixtures and post-action state assertions. In real projects, avoid deleting entire tables if the database is shared; use a dedicated test schema, dedicated database/container, or unique per-test identifiers. You can use migrations to build the schema and fixture helpers to clarify initial data.

When writing this test in TDD, define the `transfer(...)` API and assertions first. Run the test to observe failure because behavior is absent or results are wrong. Then implement the transfer logic and transaction until the test turns green.

## 7. Verifying Rollback When a Mid-Transaction Operation Fails

A meaningful rollback test must prove that data written in an earlier step is gone after a later step fails. Checking only that the service throws an exception is insufficient; you must read back balances and transfer history after the transaction completes.

One meaningful way to trigger an integration failure is causing a unique constraint violation when saving transfer history. For example, `transfer_id = TX-DUP` already exists, and a new request uses that same ID. If the service debits and credits before inserting history, the `PRIMARY KEY` constraint fails the final statement. The transaction must roll back both balance updates.

```java
import org.springframework.dao.DuplicateKeyException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rollsBackBothBalancesWhenTransferRecordInsertFails() {
    // Arrange: pre-insert duplicate transfer ID so the final insert violates PK.
    jdbc.update("INSERT INTO transfer_record " +
            "(transfer_id, source_account_id, destination_account_id, amount, created_at) " +
            "VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
            "TX-DUP", "A-100", "B-200", new BigDecimal("1.00"));

    // Act + Assert: database error is translated into an application-layer exception.
    assertThrows(DuplicateKeyException.class, () ->
            transferService.transfer("TX-DUP", "A-100", "B-200",
                    new BigDecimal("30.00")));

    // Assert: read back after the service call's transaction has finished.
    assertEquals(new BigDecimal("100.00"), balanceOf("A-100"));
    assertEquals(new BigDecimal("20.00"), balanceOf("B-200"));
    assertEquals(1, countTransfers("TX-DUP"));
}
```

The illustrative test assumes the service updates balances before inserting the history record and does not check for duplicate IDs before starting the transaction. In a real system, idempotency might be checked earlier; in that case, use another way to force a failure after the first write, such as another valid constraint or a persistence-layer test hook. The goal is verifying rollback at the database boundary, not encouraging unsafe write ordering.

Do not place this test inside a test-managed transaction if the objective is verifying the service's commit/rollback boundary. If the test framework wraps the test in an outer transaction, the service call may join that outer transaction and the test may only observe the end-of-test rollback instead of the boundary the application actually uses. Ensure the service runs in its own transaction per application configuration and query state after the call completes.

## 8. Avoiding Confusion Between Rollback Tests and Test-Managed Transactions

Many frameworks can automatically open a transaction for each test and roll it back when the test finishes. This is convenient for cleaning up data, yet it can mask the service's real commit behavior.

In Spring Test, `@Transactional` on a test method or class normally runs the test in a test-managed transaction and rolls back on completion. This is handy for simple read/write tests, but requires care when verifying:

- Whether the service commits properly upon completion.
- Whether the service transaction rolls back when an exception occurs.
- Whether `REQUIRES_NEW` or independent transactions behave as intended.
- Whether data is visible from a fresh connection or transaction after the call.

For those behaviors, let the service own the transaction and avoid wrapping the test in an outer transaction. Clean up data using isolated fixtures, separate schemas, or explicit cleanup. If test-managed transactions must be used, understand propagation thoroughly and verify the test measures the intended boundary.

In Spring, by default a transaction is marked for rollback when a transactional method exits with a `RuntimeException` or `Error`; checked exceptions do not trigger rollback automatically by default. If business rules require rolling back on a checked exception, configure rules such as `rollbackFor` and write a test verifying that behavior. Framework rollback rules can be customized, so test the actual configuration rather than relying solely on annotations.

## 9. Testing Rollback at Multiple Failure Points

A transaction can fail at different points. The test list should include key failure points across the sequence of operations:

| Failure point | What to verify after rollback |
|---|---|
| Reading source account fails | No data is modified |
| Destination account does not exist | Source account is not debited |
| Updating source balance fails | Destination account is not credited |
| Updating destination balance fails | Source balance is restored |
| Inserting transfer history fails | Both balances are restored and no new success record exists |
| Commit fails | Do not treat operation as successful; verify actual state per database recovery behavior |

You do not need to test every conceivable technical failure. Pick failure points representing business risks and critical write boundaries. If you want to verify rollback after a specific write, the failure must be triggered after that write has actually participated in the transaction.

## 10. Consistency: Checking Invariants Before and After Transactions

A test checking only two individual balances can miss certain bugs. Verify overarching invariants:

- Total balance before and after the transfer is equal.
- No account has a negative balance.
- Number of successful transfer records matches the number of successful transfers.
- Every record has valid source and destination accounts and a positive amount.
- No success record exists when a transaction is rolled back.

For example, you can write a helper to compute the combined balance of both accounts and assert it remains unchanged:

```java
private BigDecimal totalBalance() {
    return jdbc.queryForObject(
            "SELECT SUM(balance) FROM account WHERE account_id IN (?, ?)",
            BigDecimal.class, "A-100", "B-200");
}

@Test
void preservesTotalBalanceAfterSuccessfulTransfer() {
    BigDecimal before = totalBalance();

    transferService.transfer("TX-TOTAL", "A-100", "B-200",
            new BigDecimal("30.00"));

    assertEquals(0, before.compareTo(totalBalance()));
}
```

`compareTo` compares numeric values without requiring identical scale. For assertions checking currency formatting, inspect scale separately.

Database constraints protect simple invariants such as non-negative balances, foreign keys, and unique transfer IDs. Multi-record or multi-step invariants must be protected by transactions, appropriate locks, or concurrency strategies. A passing test only proves the tested cases; determine which invariants must hold across all execution paths.

## 11. Testing Concurrent Updates and Isolation

Two transfer requests may read the same balance before either writes. If both see sufficient funds and both deduct without protection, the system can overdraft the account or lose an update.

Common strategies:

- **Pessimistic locking:** locks rows on read so other transactions must wait, such as `SELECT ... FOR UPDATE` when supported by the database and used within a proper transaction.
- **Optimistic locking:** uses a version column; the update statement succeeds only if the version still matches the value read. Otherwise, the transaction must retry or report a conflict per contract.
- **Constraints and isolation:** combine database constraints with an appropriate isolation level to prevent invalid states.
- **Idempotency keys:** identify duplicate requests so the same request does not create multiple transfers.

Optimistic locking update example:

```sql
UPDATE account
SET balance = ?, version = version + 1
WHERE account_id = ? AND version = ?;
```

If updated rows equal 0, the data changed since being read or the account no longer exists. The application must distinguish those two cases if the contract requires it and handle conflicts explicitly.

Concurrency testing requires controlled contention, such as two threads simultaneously attempting to transfer more than half of the available balance. Assertions should focus on final invariants: non-negative balances, unchanged total balance, and no more transfers succeeding than conditions allow. Never rely on arbitrary `Thread.sleep` calls or assume which thread wins.

Isolation levels such as `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` differ in behavior and cost across databases. Choose a level based on the invariants to protect, then test on the real database or a compatible container; never infer safety solely from an isolation level's name.

## 12. Database Transactions Do Not Automatically Roll Back External Side Effects

A database transaction manages only resources participating in that transaction. If the same workflow has already sent an email, called a payment API, or published a message to a broker, database rollback cannot automatically retract external side effects.

For example, if a service deducts funds, saves an order, and sends a confirmation email, and then database commit fails even though the email succeeded, the user receives a confirmation for a nonexistent order.

A common solution is the **Transactional Outbox**:

1. Within the same transaction, persist the business change and an outbox record describing the event to send.
2. Commit the transaction. If it rolls back, neither the business data nor the outbox record exists.
3. A separate process reads the outbox and dispatches messages to the broker or external service.
4. Mark events sent or retry per policy; consumers must be idempotent because messages may be delivered more than once.

Tests should verify that business data and outbox records commit together, and that both disappear together when the transaction rolls back. A separate integration test verifies the dispatcher sends events; database transaction tests do not need to call external services.

When workflows span multiple independent systems, sagas and compensating actions may fit better than a long-lived database transaction. Clearly document intermediate states and compensation outcomes in the test list.

## 13. Organizing Fixtures and Cleanup for Persistence Tests

Integration tests need stable initial data without interfering with other tests.

- Use a dedicated test database or schema; prefer ephemeral containers/databases in CI if supported by the project.
- Create data with unique IDs per test or per run.
- Use real migrations to verify schema and constraint compatibility.
- Delete only records created by the test, respecting foreign key dependency order.
- Avoid `TRUNCATE` or resetting a shared database.
- Never let tests depend on execution order or state left by prior tests.
- When testing commit/rollback, do not let an outer test transaction mask the boundary under measurement.

You can use `@Sql`, repository fixtures, or builders to prepare data. However, understand which transaction the fixture mechanism runs in. If setup runs in a different transaction from the service's transaction, data must be committed or shared properly for the service to see it.

## 14. TDD Workflow for Transactions and Consistency

An iterative workflow step by step:

1. **Write a test for the success path:** verify source balance, destination balance, and transfer history after the service returns.
2. **Run Red:** confirm the test fails because the API or behavior is not yet implemented.
3. **Green:** implement minimal transfer logic inside a single transaction.
4. **Add rejection tests:** invalid amount, insufficient balance, missing account; verify data remains unchanged.
5. **Add rollback tests:** force a later write to fail and confirm all prior changes were rolled back.
6. **Add consistency tests:** verify total balance, constraints, and transfer history reflect the same outcome.
7. **Add concurrency/idempotency tests:** test competing or repeated requests when part of the contract.
8. **Refactor:** clarify transaction boundaries, separate policies and repositories as needed; keep related tests green.
9. **Run the integration suite in CI:** verify behavior on a database and configuration close to deployment.

In the Red step, rollback tests must run and observe real data in the test database. A mock throwing an exception can check how the service reacts, yet it does not prove the database rolled back. Use integration tests for that.

## 15. Review Checklist for Transactions and Rollback

| Question | Passing criteria |
|---|---|
| Does the transaction boundary wrap all operations that must succeed together? | Related writes commit or roll back together |
| Is the success path verified? | Reloading state after the service finishes shows expected data |
| Do mid-operation failures roll back? | Changes prior to the failure point disappear after the transaction |
| Does the test measure the real commit/rollback boundary? | Not masked by an outer test-managed transaction |
| Are invariants verified? | Balances, constraints, history, and data links remain consistent |
| Is concurrent contention protected? | Locks/versions/isolation prevent lost updates or overdrafts |
| Are repeated requests safe? | Idempotency or uniqueness prevents duplicate transfers |
| Are external side effects handled separately? | Outbox, retries, or compensation have clear contracts |
| Are fixtures isolated? | Separate database/schema, unique IDs, and properly scoped cleanup |

TDD for transactions does not stop at checking that an exception was thrown. You must prove the state of data after the transaction ends: on success, all valid changes coexist; on failure, no partial changes remain; and invariants still hold. When tests sit at the right boundaries, a team can change repositories, transaction managers, or implementations while keeping agreed business behavior intact.
