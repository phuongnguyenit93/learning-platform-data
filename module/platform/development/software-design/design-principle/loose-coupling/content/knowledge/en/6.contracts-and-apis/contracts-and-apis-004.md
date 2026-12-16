# Defining Preconditions, Postconditions, and Invariants

Two components can collaborate reliably only when they clearly understand each other's responsibilities and guarantees. An API with method names and parameter types can still cause misunderstandings if it fails to state what conditions the caller must provide, what the callee guarantees after execution, and what state must always remain valid.

**Design by Contract** clarifies those guarantees using three concepts: *preconditions*, *postconditions*, and *invariants*. Preconditions describe what the caller must ensure before an operation. Postconditions describe what the provider must ensure when the operation completes successfully. Invariants describe state rules that must hold at the public boundaries of an object or module.

In loosely coupled design, clear contracts allow callers to use a component without knowing its implementation. A component can swap algorithms, data structures, or storage technologies as long as it continues to satisfy its guarantees. After this lesson, you will be able to:

- Distinguish preconditions, postconditions, and invariants.
- Write a contract for an API using business language and testable expressions.
- Identify the responsibilities of caller and callee when conditions are not met.
- Recognize contracts that are too vague or leak implementation details.
- Use tests to verify contracts and protect collaboration boundaries.

## 1. The Contract Between Caller and Provider

Imagine an account service offering a withdrawal operation. The caller wants to withdraw an amount from an account; the service must validate the request and update the balance. If the API only publishes `withdraw(amount)`, the two sides could still interpret it differently:

- Must the caller ensure the amount is greater than 0?
- Can a withdrawal be made in a currency different from the account's currency?
- Can an account have a negative balance?
- If the withdrawal succeeds, how exactly does the balance change?
- If the request is invalid, is the account state partially modified?

The contract answers these questions. It defines what the caller must do and what the callee promises to execute. When both sides share the same understanding of the contract, the caller does not need to know how the service checks the balance or whether it stores the balance in memory or a database.

```mermaid
flowchart LR
    Caller[Caller]
    Contract[API Contract]
    Callee[Callee / Provider]
    Caller -->|satisfies preconditions| Contract
    Contract -->|specifies outcomes and invariants| Callee
    Callee -->|satisfies postconditions| Caller
```

The three concepts are commonly summarized as follows:

| Contract Element | Question | Primary Responsibility |
|---|---|---|
| Preconditions | What must be true before calling? | The caller ensures valid initial inputs and state |
| Postconditions | What must be true after the operation succeeds? | The callee guarantees the promised outcome and effects |
| Invariants | Which rules must always hold at public boundaries? | The component owning the state protects those rules |

## 2. Preconditions: What Must the Caller Ensure?

A **precondition** is a condition that must be true before an operation begins. It defines the input domain or state that the callee accepts in order to fulfill its guarantees.

For the `withdraw(amount)` operation, preconditions might be:

- `amount` is not `null`.
- The amount is greater than 0.
- The currency of the withdrawal matches the account's currency.
- The account is active and permits transactions.
- The current balance is sufficient to cover the withdrawal.

Preconditions must be concrete and checkable. Saying "a valid amount" is not enough without defining what valid means.

### Example in Java

```java
void withdraw(Money amount) {
    Objects.requireNonNull(amount, "amount");
    if (amount.isZeroOrNegative()) {
        throw new InvalidAmountException();
    }
    if (!balance.currency().equals(amount.currency())) {
        throw new CurrencyMismatchException();
    }
    if (balance.isLessThan(amount)) {
        throw new InsufficientFundsException();
    }

    balance = balance.subtract(amount);
}
```

The code checks these conditions before updating the balance. In the API documentation, these conditions must be described so callers can prepare valid requests and handle expected errors.

Do not place every rule into caller-enforced preconditions. If the caller cannot know or guarantee a condition—such as when the balance could change due to concurrent transactions—the callee must check that condition safely where the state is owned. The contract can require "sufficient balance at the time the transaction is processed," while the implementation must use locking, transactions, or conditional updates to guarantee it.

## 3. Postconditions: What Does the Callee Guarantee?

A **postcondition** is what must be true after an operation completes successfully, assuming preconditions were satisfied. Postconditions describe the observable outcomes the caller is entitled to rely on.

For `withdraw(amount)`, postconditions might be:

- The new balance equals the balance before the operation minus `amount`.
- The currency of the balance remains unchanged.
- A withdrawal transaction is recorded with the exact amount and account.
- No other funds are deducted.

Part of the postcondition can be expressed with a formula:

\[
balance_{after} = balance_{before} - amount
\]

This is a behavioral guarantee. The caller does not need to know whether the implementation executes a SQL statement, updates an in-memory object, or sends a command to another accounting system. Any substitute implementation must satisfy the same postcondition.

Postconditions should also describe the outcome when an operation fails. For example, if the balance is insufficient, the API can guarantee throwing `InsufficientFundsException` and leaving the balance unchanged. The guarantee of "no state change on failure" is very useful because callers can handle errors without guessing whether the operation partially executed.

## 4. Invariants: State Rules That Must Always Hold

An **invariant** is a condition about state that must hold before and after every public operation of an object or module. While a method is executing, the implementation may temporarily pass through an intermediate state; what matters is that the invariant is restored before control returns to the caller and is never broken at the public boundary.

For an account object, invariants might be:

- The balance is non-negative.
- The balance always has a defined currency.
- The account ID is non-empty and immutable after creation.
- Every recorded transaction belongs to that account.

For example, if `balance` is a private field but has a public setter allowing a negative balance, data hiding alone has not protected the invariant. Every operation that can alter state must be controlled.

```java
final class Account {
    private final AccountId id;
    private Money balance;

    Account(AccountId id, Money openingBalance) {
        this.id = Objects.requireNonNull(id);
        this.balance = Objects.requireNonNull(openingBalance);
        if (openingBalance.isNegative()) {
            throw new IllegalArgumentException("Opening balance cannot be negative");
        }
    }

    void deposit(Money amount) {
        requirePositive(amount);
        requireSameCurrency(amount);
        balance = balance.add(amount);
    }

    void withdraw(Money amount) {
        requirePositive(amount);
        requireSameCurrency(amount);
        if (balance.isLessThan(amount)) {
            throw new InsufficientFundsException();
        }
        balance = balance.subtract(amount);
    }

    Money balance() {
        return balance;
    }
}
```

In this example, the constructor and public operations keep the balance non-negative. There is no arbitrary setter exposed to callers. This is how invariants are protected through encapsulation and business-meaningful methods.

## 5. Viewing All Three Concepts in the Same Contract

For the account withdrawal operation, the contract can be written as a table:

| Category | Guarantee |
|---|---|
| Preconditions | Account is active; `amount` is non-null, greater than 0, same currency, and balance is sufficient at processing time |
| Postconditions on success | Balance decreases by `amount`; withdrawal transaction is recorded; currency is unchanged |
| Postconditions on failure | Error is represented by a published error type; balance and transaction history are not partially updated |
| Invariants | Balance is non-negative; account ID is immutable; every transaction belongs to the right account |

A common formal notation is the **Hoare triple**:

\[
\{P\}\; operation \;\{Q\}
\]

Where:

- (P) is the *precondition*.
- `operation` is the operation executed.
- (Q) is the *postcondition*.

Example:

\[
\{amount > 0 \land balance \ge amount\}
\ withdraw(amount)\
\{balance' = balance - amount\}
\]

The notation (balance') denotes the balance after the operation. The invariant (balance \ge 0) must continue to hold after the operation completes.

## 6. Dividing Responsibilities Between Caller and Callee

A contract is useful when it clearly defines who is responsible for each condition. If responsibility is poorly divided, caller and callee might each assume the other already checked.

| Situation | What the Caller Should Do | What the Callee Must Do |
|---|---|---|
| Inputs with clear format rules | Send data formatted per contract | Validate required conditions and return published errors when invalid |
| Conditions depending on current state | May pre-check to improve UX | Re-check safely where state is owned |
| Operation outcomes | Consume outcomes per published semantics | Return outcomes satisfying postconditions |
| Internal state | Do not directly mutate callee state | Protect invariants through public operations |
| Errors | Handle published errors | Do not leave state in a condition disallowed by the contract |

For instance, a UI can pre-check the balance before the user clicks confirm, but that check is not enough to guarantee the transaction. Another transaction could withdraw funds before the current request is processed. The account service must still verify the balance at update time to prevent two transactions from spending the same funds.

## 7. How Contracts Reduce Dependence on Implementations

Suppose the application has two implementations of `AccountRepository`:

- `InMemoryAccountRepository` stores accounts in a map.
- `SqlAccountRepository` stores accounts in a relational database.

The caller only needs the contract:

```java
interface AccountRepository {
    Optional<Account> findById(AccountId id);
    void save(Account account);
}
```

The contract needs to clarify guarantees such as:

- `findById` returns `Optional.empty()` when the account is not found.
- `save` persists the account state under its identifier.
- If saving fails, an error is published and the caller must not mistakenly assume the data was saved successfully.
- Concurrent updates must be handled in accordance with the promised consistency requirements.

The caller does not need to know whether the implementation uses a map or SQL. However, if `save` in the in-memory implementation writes immediately while the SQL implementation only writes to an uncommitted cache, the two implementations might not satisfy the same postcondition. Having the same interface signature is not enough to prove they are interchangeable; they must obey the same contract semantics.

```mermaid
flowchart LR
    Service[AccountService] --> Contract[AccountRepository]
    Memory[InMemoryAccountRepository] -. implements .-> Contract
    SQL[SqlAccountRepository] -. implements .-> Contract
```

Dependency injection selects the implementation at the assembly point. The contract defines the behavior to preserve; the implementation decides how to achieve that behavior.

## 8. Contracts and the Liskov Substitution Principle

The Liskov Substitution Principle (LSP) relates directly to contracts: an implementation or subtype must be usable wherever the base type is expected without breaking the guarantees relied upon by consumers.

When swapping implementations:

- Do not add stronger preconditions that callers did not previously have to satisfy.
- Do not weaken postconditions that callers are entitled to rely on.
- Do not break invariants of the abstraction or base type.
- Important errors and side effects must continue to conform to the contract.

For example, if `AccountRepository.save` promises to persist state before returning success, a new implementation cannot simply enqueue the data into an unguaranteed queue and return as if it were already saved. If the new implementation requires an extra condition—such as requiring the caller to supply its own transaction—that can be a precondition change that breaks substitutability for existing callers.

LSP does not require every implementation to work the same way internally. They can use different algorithms, storage structures, and synchronization mechanisms, as long as observable behavior satisfies the contract.

## 9. How to Write Clear Contracts for APIs

When designing a method or endpoint, describe at least the following:

1. **Purpose:** what business need does the operation serve?
2. **Preconditions:** what inputs, state, and permissions must be valid before processing?
3. **Success postconditions:** what data or state is guaranteed after completion?
4. **Errors:** which failure conditions can occur and how are they represented?
5. **Invariants:** which rules always hold at public boundaries?
6. **Atomicity and consistency:** can the operation update partially; what happens on mid-operation failure?
7. **Side effects:** does it emit events, create audit records, or trigger other tasks?

Example API specification:

| Property | `POST /accounts/{id}/withdrawals` |
|---|---|
| Purpose | Withdraw funds from an account |
| Preconditions | Caller is authorized to transact on the account; positive amount; supported currency |
| Success postconditions | Balance decreases by the exact amount; withdrawal transaction recorded; returns transaction ID |
| Business errors | Account does not exist, is locked, insufficient balance, or invalid currency |
| Invariants | Non-negative balance; transaction tied to the right account |
| Side effects | Records transaction history and emits events per API guarantees |

For distributed APIs, also clarify idempotency if callers may resend requests after a timeout. If the same request is sent twice, the contract must specify whether it creates two transactions or returns the result of the first transaction.

## 10. Both Vague and Overly Rigid Contracts Cause Coupling

A contract that is too vague forces callers to guess how to use it. A contract that is too tight forces callers to know implementation details.

| Poor Contract | Problem | Better Phrasing |
|---|---|---|
| "Pass valid data" | Does not define what valid means | State required fields, value ranges, and corresponding errors |
| "Return a result" | Does not specify what the result represents | Define states and the meaning of each value |
| "Save data to the `accounts_v2` table" | Exposes storage structure | Guarantee account data is durably persisted under stated conditions |
| "Caller must call `validate()`, then `prepareMap()`, then `commitRow()`" | Forces caller to orchestrate internal algorithm | Provide meaningful operations like `save(account)` or `withdraw(amount)` |
| "Never throws errors" | Unrealistic and untestable promise | List business and infrastructure errors that can occur |

A good API publishes enough for callers to use it and handle outcomes. It hides internal step ordering, table names, algorithms, libraries, and data structures unless they are an intentional part of the contract.

## 11. Testing Preconditions, Postconditions, and Invariants

Contract testing should cover both valid and invalid cases. Each group of tests answers a different question:

| Test Group | Question | Example |
|---|---|---|
| Preconditions | Are invalid inputs rejected properly? | Withdrawing 0 or wrong currency |
| Postconditions | On success, does the result match guarantees? | Balance drops by the exact amount and transaction is recorded |
| Invariants | Does state stay valid after all public operations? | Non-negative balance after deposits and withdrawals |
| Failure cases | On failure, are partial updates avoided? | Overdrawing leaves the balance unchanged |
| Contract tests | Do implementations consistently obey the contract? | Run the same test suite on in-memory and SQL repositories |

A JUnit test example can describe behavior:

```java
@Test
void withdrawReducesBalanceByRequestedAmount() {
    Account account = accountWithBalance("100.00", "VND");

    account.withdraw(money("30.00", "VND"));

    assertEquals(money("70.00", "VND"), account.balance());
}

@Test
void withdrawMoreThanBalanceLeavesAccountUnchanged() {
    Account account = accountWithBalance("100.00", "VND");

    assertThrows(
        InsufficientFundsException.class,
        () -> account.withdraw(money("120.00", "VND"))
    );

    assertEquals(money("100.00", "VND"), account.balance());
}
```

These two tests verify the success postcondition and the unchanged-state guarantee when preconditions are violated. Additional tests should be added for negative amounts, different currencies, and related invariants.

For an interface with multiple implementations, create a shared contract test suite. The suite should verify semantics without requiring implementations to share the same data structures or query statements.

## 12. Process for Defining Contracts Before Implementation

When adding or modifying an API, follow this sequence:

1. **Identify caller and callee.** Who calls, who owns the data, and who is responsible for the operation?
2. **Write preconditions.** What data, permissions, and state must the caller provide?
3. **Write postconditions.** On success, what is guaranteed about outputs and effects?
4. **Define invariants.** Which rules must hold before and after public operations?
5. **Describe errors and side effects.** What happens when preconditions fail or the implementation encounters an error?
6. **Check abstraction level.** Does the contract accidentally leak algorithms, data tables, libraries, or internal processing order?
7. **Write contract tests.** Check observable conditions, outcomes, and error states.
8. **Test swapping implementations.** Verify callers still work when changing storage or algorithms without changing the contract.

If you cannot clearly write postconditions or invariants, module responsibilities may not be well defined yet. Review state ownership and split operations into more meaningful contracts.

## Key Takeaways

Preconditions define what the caller must ensure before an operation; postconditions define what the callee guarantees after success; invariants protect state rules at public boundaries. These three concepts form a contract that lets components collaborate without knowing each other's algorithms or storage structures. Contracts must be explicit about inputs, outcomes, errors, and side effects while remaining independent enough from implementations to allow safe substitution. Contract tests verify those guarantees and help maintain loose coupling as the system evolves.
