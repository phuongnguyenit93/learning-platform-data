# Keeping Rules and Data Protecting the Same Invariant in the Right Place

A component has good cohesion when data and the behaviors responsible for maintaining that data are organized together around a clear purpose. If state resides in one place while the rules protecting that state are scattered across controllers, services, and other modules, the system easily develops update paths that bypass validation. A small change can also force all consumers of that data to be modified at the same time.

Loose coupling design requires identifying the right owner for data and its **invariants**. An invariant is a condition that must always hold true for valid system state. When data and the rules protecting its invariants are placed at an appropriate ownership boundary, the component can protect its own state and other parties collaborate through clear contracts.

After this lesson, learners can identify invariants, choose where to place corresponding data and rules, distinguish the responsibilities of business objects from orchestrating services, and test boundaries to ensure every update path preserves valid state.

## 1. Invariants and Data Ownership

An invariant describes a condition that the state of an object or a group of objects must satisfy throughout its valid lifecycle. For example:

- An account balance must not be negative.
- Sellable stock quantity must not be less than zero.
- A delivered order cannot revert to awaiting payment.
- The total amount allocated across invoice lines must match the invoice total under published rounding rules.
- Each external identifier may only be linked to one profile within a defined scope.

To protect an invariant, you must first answer three questions:

1. **Which data makes up the state to protect?** Identify the relevant fields, objects, or records.
2. **Which rules determine whether a change is valid?** Identify preconditions and postconditions around updates.
3. **Which component is responsible for ensuring the condition always holds?** This component must control the operations that mutate state.

For example, if `Account` owns the balance, every operation that changes the balance needs to go through `Account`'s behavior. Another module should not read the balance and write a new value directly into a public field, because it could bypass withdrawal rules, limits, or history recording.

## 2. When Data and Rules Are Separated

Consider a banking application with an `Account` class that only holds data, while `TransferService` validates and updates the balance itself:

```java
import java.math.BigDecimal;

class Account {
    public BigDecimal balance;

    Account(BigDecimal balance) {
        this.balance = balance;
    }
}

class TransferService {
    void withdraw(Account account, BigDecimal amount) {
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        if (account.balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient balance");
        }

        account.balance = account.balance.subtract(amount);
    }
}
```

At first glance, the withdrawal rule appears checked. But because `balance` is public data, any class can modify it without calling `withdraw`:

```java
account.balance = new BigDecimal("-500");
```

A controller, batch job, or refund process can accidentally bypass the non-negative balance condition. If each place rewrites the rule itself, validation versions may diverge. When policy changes, the team must locate and edit every place performing updates.

The problem lies in the ownership boundary: `Account` holds the data but does not control how it is modified. The rules protecting state live in another component, leaving no single trustworthy place to guarantee the invariant.

## 3. Placing Data and Behavior Together Where the Invariant Is Owned

A better organization is to encapsulate the balance and provide business-meaningful behaviors:

```java
import java.math.BigDecimal;

class Account {
    private BigDecimal balance;

    Account(BigDecimal openingBalance) {
        if (openingBalance == null || openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Invalid opening balance");
        }
        this.balance = openingBalance;
    }

    BigDecimal balance() {
        return balance;
    }

    void deposit(BigDecimal amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    void withdraw(BigDecimal amount) {
        requirePositive(amount);
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient balance");
        }
        balance = balance.subtract(amount);
    }

    private void requirePositive(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}
```

`balance` is kept private inside `Account`. The class validates the opening balance, rejects invalid amounts, and only modifies the balance through `deposit` or `withdraw`. Consumers can request a business behavior without needing to know how state is stored.

This design provides three benefits:

- **Centralized invariant protection:** all normal update paths go through methods responsible for validation.
- **Higher cohesion:** data and behavior jointly serve one business concept, the account.
- **Reduced coupling to implementation:** consumers do not need to know which field `Account` uses or how it updates the balance.

Encapsulation here is a mechanism for protecting boundaries. Merely changing a `public` field to `private` while still exposing an arbitrary setter like `setBalance(...)` does not protect the invariant; that setter still allows external callers to put the object into an invalid state.

## 4. Choosing the Right Location for Rules

Not every rule belongs inside an entity. The appropriate location depends on the protected data, the scope of the invariant, and the business responsibility.

| Rule type | Typically appropriate location | Example |
|---|---|---|
| Single-object invariant | The object owning the state itself | `Account.withdraw` guarantees non-negative balance |
| Invariant across a group of objects sharing a lifecycle | Aggregate root or component managing the group | `Order` controls adding line items and transitioning order status |
| Use-case orchestration rule | Application service | Load accounts, validate request, and invoke necessary behaviors |
| Business policy using multiple data sources or requiring a dedicated algorithm | Domain service or specialized policy | Calculate insurance premiums based on multiple factors |
| Storage-level integrity constraint | Database, combined with domain checks | `NOT NULL`, `UNIQUE`, `CHECK` |

What matters is that the rule is enforced at a boundary capable of guaranteeing it. A check in a controller only protects requests passing through that controller. An invariant of `Account` must hold even when changes arrive from an API, batch job, message consumer, or test.

### 4.1. Single-Object Invariants

If a condition involves only the state of one object, let that object own the data and the behavior that modifies it. For example, `Account` can check that the withdrawal amount does not exceed its balance.

### 4.2. Invariants Across a Group of Objects

If a condition spans multiple objects that share a lifecycle and must be updated consistently, define a boundary that manages the group. In domain-driven design, an aggregate root is the entry point for mutating an aggregate's state. External objects ask the aggregate root to perform operations rather than modifying internal members directly.

For example, `Order` can manage its list of line items and ensure confirmed orders cannot have new lines added. If `OrderLine` is accessed and mutated directly from multiple places, the rules of the entire order become difficult to protect.

### 4.3. Orchestration Rules or Multi-Component Policies

An application service is well-suited to orchestrate multiple objects and infrastructure for a use case. It can load accounts, start a transaction, call `withdraw` and `deposit`, and save results. It should not mutate internal fields directly or duplicate each object's rules.

A domain service or policy can hold business rules that genuinely involve multiple objects without naturally belonging to any single object. Pass in the required data and keep the policy's contract clear.

## 5. Example: Transferring Funds Across an Orchestration Boundary

Transferring money involves two accounts. Each `Account` is responsible for protecting its own balance invariant. The transfer use case is responsible for ensuring both debit and credit either succeed together or are rolled back together.

```java
import java.math.BigDecimal;

interface AccountRepository {
    Account getById(String accountId);
    void save(Account account);
}

interface TransactionRunner {
    void run(Runnable work);
}

class TransferService {
    private final AccountRepository accounts;
    private final TransactionRunner transactions;

    TransferService(
        AccountRepository accounts,
        TransactionRunner transactions
    ) {
        this.accounts = accounts;
        this.transactions = transactions;
    }

    void transfer(String fromId, String toId, BigDecimal amount) {
        if (fromId.equals(toId)) {
            throw new IllegalArgumentException("Accounts must be different");
        }

        transactions.run(() -> {
            Account from = accounts.getById(fromId);
            Account to = accounts.getById(toId);

            from.withdraw(amount);
            to.deposit(amount);

            accounts.save(from);
            accounts.save(to);
        });
    }
}
```

In this example, `TransferService` orchestrates the use case and defines the transaction boundary. `Account` remains the sole authority deciding whether a debit or credit is valid. If `withdraw` fails, the transaction must roll back so no partial change occurs. If saving both accounts successfully cannot be guaranteed within the same transaction, the system needs another consistency design, such as a saga workflow with explicitly defined states and compensations.

The example assumes both accounts reside in the same transaction store. If they belong to two independent services or databases, you cannot assume a local transaction will guarantee cross-service atomicity. Invariant boundaries must be reconsidered based on the system's actual consistency capabilities.

## 6. Balancing Cohesion and Coupling

Keeping data and rules together helps a component protect its state, but it does not mean stuffing every rule into one large class. Keep boundaries just right so each component has one clear responsibility.

**High cohesion** means data and behavior inside a component jointly serve a single business purpose. For instance, `Account` holds the balance and operations that change the balance.

**Loose coupling** means other components collaborate through stable contracts, knowing only what they need. `TransferService` calls `Account.withdraw` instead of knowing how the `balance` field is stored.

Avoid two extremes:

- **Anemic data models:** entities have only getters/setters while all rules reside in various services. State easily gets mutated inconsistently.
- **Overloaded objects:** a single entity contains network calls, email sending, logging, database queries, and workflow orchestration. The object has too many reasons to change and infrastructure dependencies.

Keep invariant-protecting rules close to the data being protected. Route persistence, external communication, and use-case orchestration through separate abstractions when they have different lifecycles or reasons to change.

## 7. Dependency Inversion and Dependency Injection at the Boundary

Application services often need repositories, transaction managers, or communication gateways. To prevent business logic from being locked into a specific library or database, define abstractions based on the use case's needs.

In the transfer example, `TransferService` depends on `AccountRepository` and `TransactionRunner`. Implementations can use PostgreSQL, another data store, or a fake in tests. This applies **Dependency Inversion**: high-level logic and low-level details both depend on appropriate abstractions.

**Dependency Injection** supplies the required implementations, such as passing the repository and transaction runner through the constructor. This makes service dependencies explicit and allows swapping implementations per environment. Injecting dependencies does not automatically create loose coupling if the abstraction still leaks implementation schemas or provider-specific types.

For an entity like `Account`, there is usually no need to inject repositories or HTTP clients inside it. An entity should hold pure business rules related to its own state; the application service coordinates loading, saving, and transactions.

## 8. Testing Invariants at the Right Boundary

Tests should verify that valid state is maintained through the public behaviors exposed by the component.

### 8.1. Unit Tests for the Invariant Owner

Example for `Account`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class AccountTest {
    @Test
    void withdrawReducesBalanceWhenFundsAreSufficient() {
        Account account = new Account(new BigDecimal("100.00"));

        account.withdraw(new BigDecimal("30.00"));

        assertEquals(0,
            account.balance().compareTo(new BigDecimal("70.00")));
    }

    @Test
    void withdrawRejectsAmountGreaterThanBalance() {
        Account account = new Account(new BigDecimal("20.00"));

        assertThrows(IllegalStateException.class,
            () -> account.withdraw(new BigDecimal("30.00")));

        assertEquals(0,
            account.balance().compareTo(new BigDecimal("20.00")));
    }
}
```

These tests verify the object's behavior and state after invoking behavior. They do not need to know which internal field stores the balance beyond the observable interface.

### 8.2. Testing the Application Service at the Boundary

Use a fake repository and transaction runner to test `TransferService`:

- On a valid transfer, the source account decreases and the target account increases by the exact amount.
- When the source account has insufficient funds, no changes are committed.
- When saving the target account fails, the transaction rolls back according to contract.
- When both account IDs are identical or the amount is invalid, the use case rejects the request before writing data.

### 8.3. Integration Tests for Persistence Mechanisms

Unit tests do not prove database transactions work properly. Integration tests are needed to verify rollback, isolation, `CHECK` constraints, and concurrent behavior according to the guarantees the system requires.

## 9. The Database's Role in Protecting Invariants

Encapsulation in application code does not eliminate the need to protect data at the storage layer. Certain invariants should be reinforced with constraints:

- `NOT NULL` for required fields.
- `UNIQUE` for values that must be unique.
- `CHECK (balance >= 0)` for non-negative balance conditions if schema and business rules allow expressing it that way.
- Foreign keys to protect referential integrity.

Constraints serve as an additional layer of protection, especially when multiple processes write data concurrently. However, constraints do not replace business contracts. A database can reject a negative balance, but it cannot fully express business reasons, user permissions, or the workflow required when a withdrawal is rejected.

When multiple writers exist, consider transactions, locks, or conditional updates to prevent two concurrent requests from reading the same stale state and overwriting results. Invariants must hold under concurrent load, not just in single-threaded execution.

## 10. Process for Finding the Right Place for Data and Rules

When designing or refactoring a component, you can follow this sequence:

1. **Write the invariant as a verifiable statement.** Example: "An account balance must never be less than 0."
2. **List the data involved in the invariant.** Identify the fields, objects, and storage locations holding that data.
3. **Find all state-mutation paths.** Inspect controllers, services, batches, message consumers, jobs, and other modules.
4. **Identify the owner.** Choose the entity, aggregate, or service responsible for validating and performing changes.
5. **Encapsulate update operations.** Expose business-meaningful behaviors; restrict arbitrary setters or APIs allowing unchecked writes.
6. **Set the transaction scope appropriately.** If an invariant spans multiple records, ensure they are updated consistently within a transaction boundary or appropriate consistency workflow.
7. **Test both behavior and storage boundaries.** Verify valid states, rejection cases, rollbacks, and concurrent updates where applicable.

After refactoring, verify whether any consumer still mutates data directly or duplicates rules. If so, the ownership boundary has not been fully enforced.

## 11. Self-Assessment Checklist

- Is the invariant described concretely and verifiably?
- Does the data forming the invariant have one clear owning component?
- Do all state changes pass through behavior that protects the invariant?
- Are rules placed at the right scope: object, aggregate, domain policy, or application service?
- Does the application service orchestrate through abstractions instead of directly mutating internals?
- Does the transaction cover all updates that need to be consistent?
- Are there tests for valid cases, rejected cases, rollbacks, and concurrent access?
- Do storage-layer constraints reinforce appropriate conditions?

If a rule is duplicated in multiple places or a piece of data has uncontrolled write paths, revisit ownership and update contracts before adding checks in yet another layer.

## Conclusion

Keeping data and invariant-protecting rules together allows a component to control the state it owns, reduce arbitrary mutations, and limit cascading impact. The right place may be an entity, aggregate root, or policy; application services handle orchestration and transactions, while repositories and infrastructure are supplied via abstractions. Combining encapsulation, Dependency Inversion, Dependency Injection, storage constraints, and boundary testing helps a system preserve consistency while components collaborate through clear contracts.
