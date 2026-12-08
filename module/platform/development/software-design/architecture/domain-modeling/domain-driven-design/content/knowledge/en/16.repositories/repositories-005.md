# Transaction Ownership and the Limits of Repository Responsibility

In a funds transfer use case, the application must load the source and destination accounts, validate transfer rules, debit one account, and credit the other. If debiting succeeds while crediting fails, the system must not leave half of the transaction saved. Both changes must commit together or roll back together according to business requirements.

A Repository enables the domain model to retrieve and save Aggregates through an abstraction expressed in language close to the domain. Yet a repository does not determine the entire boundary of a use case on its own. One repository typically focuses on loading and saving one kind of Aggregate Root; a transaction may span multiple repositories and multiple domain operations. Therefore, we must clearly distinguish **the data retrieval responsibility of a repository** from **the transaction orchestration responsibility of the application layer**.

In Domain-Driven Design (DDD), a repository is often described as a collection of domain objects accessible in a collection-like manner. The Application Service orchestrates the use case, invokes the needed repositories, and defines the transaction boundary. A Unit of Work or transaction manager coordinates commit/rollback at the persistence layer. Repositories participate in the same Unit of Work rather than independently committing after every save.

After this lesson, you will be able to:

- Explain which responsibilities a repository owns and where its limits lie.
- Distinguish Repository, DAO, Unit of Work, and Transaction Manager.
- Determine transaction boundaries by use case and consistency requirements.
- Use multiple repositories within one transaction when business rules require atomicity.
- Recognize operations that can break Aggregate invariants or transactions.
- Design repositories for Aggregate Roots, query models, and integration across Bounded Contexts.

## 1. What Is a Repository Responsible For?

A Repository provides a way to access Aggregates in domain language without forcing the rest of the model to know storage details. A repository typically has the following responsibilities:

- Finding and loading Aggregate Roots by identifier or necessary domain criteria.
- Reconstituting the Aggregate together with members within its boundary according to the chosen mapping.
- Putting new or modified Aggregates into the persistence mechanism.
- Hiding database, ORM, SQL, mapping, and query details.
- Expressing retrieval operations meaningful to the use case/domain.

For example:

```java
public interface AccountRepository {
    Optional<Account> findById(AccountId id);
    void add(Account account);
    void save(Account account);
}
```

This interface states that the application can find, add, and save `Account`. It does not reveal whether data lives in PostgreSQL, a document store, or another persistence mechanism.

A Repository is usually defined per Aggregate Root. If `OrderLine` is accessed and modified only through `Order`, we typically use `OrderRepository` and do not create `OrderLineRepository` for external code to edit lines independently. This rule keeps the Aggregate Root as the entry point for changes and protects invariants.

### A Repository Is Not a Mirror of Every Table

A database might contain tables `orders`, `order_lines`, `order_addresses`, and `order_events`. There is no need to create one repository per table. Repositories focus on Aggregates that the domain needs to work with as a unit.

A single call to `orderRepository.findById(orderId)` can read multiple tables to reconstitute one `Order` Aggregate. That detail belongs to the persistence adapter. Domain callers work only with `Order` and its behaviors.

## 2. Repository Is Not Synonymous with DAO

Repository and DAO (*Data Access Object*) both help separate data access, yet usually have different focuses.

| Criterion | Repository in DDD | DAO |
|---|---|---|
| Language | Domain and Aggregate | Storage structure or data operations |
| Primary unit | Usually Aggregate Root | Can be table, view, or query |
| Goal | Provide access/persistence for domain objects | Encapsulate persistence operations |
| API | `findById(OrderId)`, `save(Order)` | `selectOrderRow`, `updateOrderStatus` |
| Consumer | Application/domain layer | Usually persistence adapter or application layer |

DAOs remain useful inside infrastructure. A repository adapter can use one or more DAOs to read and write data. What matters is keeping the domain model from depending on DAOs shaped around table structures or SQL.

For example:

```text
Application Service
       |
       v
OrderRepository (domain-facing port)
       |
       v
JpaOrderRepository (adapter)
       |
       +--> OrderDao
       +--> OrderLineDao
       +--> AddressDao
       |
       v
Database
```

The diagram illustrates a possible organization. A small project can implement a repository with a single JPA class directly without multiple separate DAOs. Do not create extra classes unless they help separate responsibilities or clarify access.

## 3. A Repository Does Not Own the Transaction of the Entire Use Case

A repository generally should not open, commit, or roll back its own transaction after every `save()` method. If each repository commits independently, a use case involving two repositories could end up partially saved.

Unsafe example:

Suppose each `save()` below opens and commits a separate transaction:

```java
public void transfer(Account source, Account destination, Money amount) {
    source.debit(amount);
    accountRepository.save(source);       // Commits on its own

    destination.credit(amount);
    accountRepository.save(destination);  // Commits separately
}
```

If the second save fails, the source account has been debited while the destination account has not been credited. That state violates atomic funds transfer requirements.

A better organization lets the Application Service define the transaction for the use case:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void transfer(TransferMoneyCommand command) {
    Account source = accounts.findById(command.sourceId())
        .orElseThrow(AccountNotFoundException::new);
    Account destination = accounts.findById(command.destinationId())
        .orElseThrow(AccountNotFoundException::new);

    fundsTransferService.transfer(source, destination, command.amount());

    accounts.save(source);
    accounts.save(destination);
}
```

In this example, both `save()` calls participate in the same transaction. If one persistence operation fails and the transaction rolls back, both changes are rolled back. `@Transactional` is an example in Spring; other frameworks may use a Unit of Work or dedicated transaction boundary.

### Who Actually Commits?

The Application Service decides the *use case boundary* and declares where the transaction begins/ends. The infrastructure transaction manager or Unit of Work executes the commit/rollback against the database. Repositories participate in that Unit of Work to load and save Aggregates.

Thus, saying "the Application Service owns the transaction" refers to orchestration and boundary definition. It does not mean the Application Service implements the database commit protocol itself.

## 4. Unit of Work Coordinates Multiple Repositories

A Unit of Work is a mechanism that tracks changes to be written within a unit of work and coordinates their commit/rollback within the same transaction.

In an ORM such as Hibernate, the persistence context can act as a Unit of Work:

- Entities are loaded into the persistence context.
- The ORM tracks changes (dirty checking).
- Upon flush, the ORM issues the required insert/update/delete statements.
- The transaction manager commits or rolls back all changes belonging to the transaction.

For example, a use case might update `Order` and create an `Invoice` within the same database transaction. `OrderRepository` and `InvoiceRepository` retain separate responsibilities, yet their operations are coordinated by one Unit of Work.

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void issueInvoice(OrderId orderId) {
    Order order = orders.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    order.ensureCanBeInvoiced();
    Invoice invoice = Invoice.issueFrom(order);
    order.markInvoiced(invoice.id());

    orders.save(order);
    invoices.add(invoice);
}
```

If the business requirement is that `Order` is marked invoiced if and only if `Invoice` is created successfully, a shared transaction can fit when both Aggregates are stored in the same transactional resource. If the two parts belong to two databases or two services, a local transaction is insufficient; another coordination workflow is required.

### Can a Repository Call `flush()`?

A persistence adapter may need to flush in certain technical scenarios, but flushing does not mean committing. Flushing pushes pending changes to the database within the current transaction; the transaction can still roll back afterward.

Do not confuse:

- `save()`: submits changes to the persistence mechanism per the adapter's contract.
- `flush()`: pushes pending changes down to the database within the current transaction.
- `commit()`: finalizes the transaction.

A repository may provide a flush method if the application layer genuinely needs to control synchronization timing, but the domain API should not turn flush into a business operation. Most use cases can let the Unit of Work/transaction manager flush automatically.

## 5. One Transaction Can Use Multiple Repositories

Transaction boundaries should be determined by use cases and consistency requirements, not by the number of repositories.

For example, a "confirm order and issue invoice" use case may need to:

1. Load `Order` via `OrderRepository`.
2. Load tax policies or required information.
3. Invoke domain behavior to confirm `Order`.
4. Create the `Invoice` Aggregate.
5. Save `Order` and `Invoice` in the same transaction if they share a transactional resource and require atomicity.

Using two repositories does not imply two transactions. Conversely, using one repository does not mean every method on it must run in a separate transaction.

### Use Case Boundary Example

```text
Use case: ConfirmOrderAndIssueInvoice

BEGIN TRANSACTION
  OrderRepository.findById()
  Order.confirm()
  Invoice.issueFrom(order)
  OrderRepository.save(order)
  InvoiceRepository.add(invoice)
COMMIT
```

If any persistence operation fails before commit, the transaction rolls back. If an event needs to be published after commit, write an outbox record within the same transaction and let a publisher dispatch it afterward.

## 6. Transaction Boundaries Should Not Span User Interaction Time

A common design mistake is opening a transaction when a user starts editing a form and holding it open until they click Save several minutes later. This holds connections and potentially locks for a long time, increasing contention and deadlocks.

Typically, a transaction should wrap only server-side use case processing:

```text
Client reads data
    |
    | user edits outside transaction
    v
Client sends command/update with read version
    |
    v
Application Service opens transaction
    |
    +--> Repository loads Aggregate
    +--> Domain behavior
    +--> Repository saves
    |
    v
Commit / Rollback
```

If the Aggregate changed while the user was editing, optimistic locking or an ETag can detect stale state. The application reloads and asks the user to confirm or reapply changes per policy.

Repositories should not hold connections or transactions open throughout user interaction time.

## 7. Repositories and Aggregate Roots

One repository is typically defined per Aggregate Root that needs to be loaded/saved independently. It should not allow callers to modify internal members of an Aggregate in a way that bypasses the Root.

For example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void add(Order order);
    void save(Order order);
}
```

If `OrderLine` belongs to the `Order` Aggregate, an API like this is questionable:

```java
public interface OrderLineRepository {
    void updateQuantity(OrderId orderId, OrderLineId lineId, int quantity);
}
```

Callers could update quantity without checking `Order` invariants, such as quantity limits, locked prices, or editable status. Instead, load `Order` and invoke behavior:

```java
Order order = orders.findById(orderId).orElseThrow();
order.changeLineQuantity(lineId, quantity);
orders.save(order);
```

Not every child table must be loaded all at once. The persistence adapter can use lazy loading, batch queries, or other optimization techniques. What must be preserved is that domain mutations still go through the Aggregate Root and invariants remain protected.

## 8. Repositories Should Not Become Places for Business Rules

A Repository can execute queries and persistence mapping, but should not own rules such as:

- Whether an `Order` is allowed to be canceled.
- Whether a `Customer` qualifies for credit purchases.
- How much inventory is allowed to be reserved.
- Whether a payment can be refunded.

Those decisions belong to the domain model or an appropriate Domain Service. The Repository only provides required data and persists changes.

For example, `findEligibleOrdersForCancellation()` can make sense in the domain if it solely retrieves Orders matching defined criteria. However, if the repository itself decides and performs cancellation, emits events, issues refunds, and sends emails, it has exceeded data access responsibility.

Distinguish querying from deciding:

- Repository can find pending Orders.
- Aggregate decides whether an Order can be canceled.
- Application Service orchestrates the cancellation use case.
- Payment Context handles refunds if policy requires it.

## 9. Distinguishing Command-Side Repositories from Read-Side Queries

Repositories in DDD primarily serve loading and saving Aggregates for write behaviors. A reporting or search screen may need aggregated data from multiple Aggregates and contexts. Loading full Aggregates just to display them is not necessary.

A dedicated query service or read model can be used:

```java
public interface OrderSummaryQueries {
    Optional<OrderSummaryView> findSummary(OrderId id);
    Page<OrderSummaryView> search(OrderSearchCriteria criteria, PageRequest page);
}
```

`OrderSummaryView` may contain customer name, total amount, payment status, and shipping status. It is a read model, not an Aggregate to mutate.

In CQRS, write models and read models can be separated. However, you do not need full CQRS just because you have a complex query. Choose a simple read approach matching needs and keep the boundary between query data and domain behavior clear.

### Avoid Using a Repository to Load the World

A method like `findEverythingForDashboard()` returning a massive object graph can increase database load and coupling. Dashboard screens usually fit projections/queries optimized for read needs with pagination and aggregated data.

## 10. Repositories and Transactions Across Multiple Bounded Contexts

A Repository usually belongs to one Bounded Context and accesses data owned by that context. Do not use a Sales repository to directly read or modify Payment or Inventory tables just because they share the same database.

Each context has its own model and data ownership. When a use case needs coordination:

- The Application Service in the context owning the use case orchestrates its part of the work.
- Other contexts receive commands or integration contracts via an agreed mechanism.
- Each context uses its own repository to load/save its Aggregates.
- Outcomes are exchanged via events, APIs, or message contracts.
- A Process Manager/Saga tracks progress if multiple steps and compensation are needed.

A local ACID transaction cannot atomically commit two independent databases or two services with separate deployment lifecycles. If a workflow spans contexts, model intermediate states and eventual consistency rather than assuming repositories can open global transactions.

## 11. Outbox and Publishing Events After Commit

A use case may need to save an Aggregate and publish an event so other contexts react. If the application commits the database first and then publishes a message, the following can happen:

1. Database commit succeeds.
2. Application crashes before publishing.
3. Other contexts never receive the event even though domain state changed.

If publishing occurs before commit, a message might be sent outward while the database transaction rolls back. Consumers then react to an event that was never truly recorded.

Transactional Outbox solves this coordination problem by writing domain state and an outbox record in the same transaction:

```text
BEGIN TRANSACTION
  OrderRepository.save(order)
  OutboxRepository.add(OrderAcceptedMessage)
COMMIT

Outbox Publisher
  -> read unsent messages
  -> publish to broker
  -> mark as sent (or save checkpoint)
```

The outbox record can be saved by a separate infrastructure repository/adapter, yet creating the record must participate in the same transaction as the domain change. The publisher dispatches messages after commit and must handle retries, duplicates, and idempotency at the consumer.

Outbox does not guarantee exact-once delivery in every circumstance. A publisher might send successfully but stop before marking it sent, causing redelivery. Consumers must process idempotently or deduplicate by event ID.

## 12. Repositories and Optimistic Locking

Repository adapters must cooperate with persistence concurrency mechanisms. If an Aggregate has a version, the save operation must ensure updates succeed only when the version still matches what was read.

With JPA:

```java
@Entity
class OrderRecord {
    @Id
    private UUID id;

    @Version
    private long version;

    // Other persistence fields
}
```

When two transactions load the same `Order`, the one committing first increments the version. The other encounters an optimistic locking conflict on flush/commit. The Repository should not swallow the exception and force-commit stale data; the application layer must roll back the transaction and decide whether to reload, retry, or return a conflict.

If the adapter uses bulk updates or custom SQL, it must explicitly include the expected version in the `WHERE` clause, increment the version, and check affected row counts. Never let a write path bypass the versioning protocol.

### Does `save()` Mean Commit?

Not necessarily. In many ORMs, `save()` only registers an entity in the persistence context or marks it for persistence. SQL may be emitted at flush time; commit happens at the end of the transaction. Read the contract of the framework in use and do not assume a `save()` call equals durable persistence.

## 13. Handling Multiple Repositories When Errors Occur

When a use case uses multiple repositories, define failures at each step and how transactions react.

| Scenario | Within Same Local Transaction | Across Multiple Contexts/Services |
|---|---|---|
| First repository saves successfully, second fails | Roll back entire transaction | May require compensation or continuing a recovery process |
| Version conflict on second Aggregate | Roll back whole transaction, reload and re-evaluate | Handle within context owning that Aggregate and update process state |
| Publishing event fails after commit | Use outbox to retry | Message contract, retry, and deduplication |
| Target context temporarily unavailable | Not applicable if same DB transaction | Keep pending state, bounded and observable retries |
| Unknown external outcome | Reconcile before repeating side effects | Process Manager/Saga and reconciliation |

Do not catch and ignore errors just to commit the remainder if the use case requires atomicity. Conversely, do not hold a long transaction open to roll back over an external call that can be processed asynchronously if the domain permits pending states.

## 14. When Can a Repository Manage Transactions?

In some small or legacy systems, a repository/DAO may open and close a transaction for a single simple operation. This can be acceptable if the operation is genuinely standalone and the contract makes that scope clear.

However, when use cases coordinate multiple repositories, hidden transactions inside individual repositories make atomicity hard to guarantee. If a repository self-commits, the application service cannot easily group operations into one transaction.

Some frameworks allow repositories to join the current transaction even without transaction declarations on application methods. That does not mean the repository owns the transaction. Distinguish:

- **Joining a transaction:** repository uses the active connection/persistence context.
- **Starting a transaction:** a new boundary is opened.
- **Committing a transaction:** changes are confirmed.
- **Rolling back a transaction:** changes are discarded.

A common design in DDD places transaction boundaries on the application use case or equivalent command handler. Repositories participate in that boundary.

## 15. Designing Right-Sized Repository APIs

Repositories should not expose every query capability of the database. APIs should focus on known domain/use case needs.

Example of a meaningful API:

```java
public interface SubscriptionRepository {
    Optional<Subscription> findById(SubscriptionId id);
    List<Subscription> findDueForRenewal(Instant at, int limit);
    void add(Subscription subscription);
    void save(Subscription subscription);
}
```

`findDueForRenewal()` expresses a meaningful domain criterion. Still, if it returns thousands of Aggregates or serves only a report, a query service might be more suitable.

Avoid overly generic APIs such as:

```java
List<Object> find(String table, String field, String operator, Object value);
void update(String table, Map<String, Object> values);
```

These APIs leak storage structure and allow domain callers to access or modify data outside Aggregate boundaries.

### No Need to Call `save()` for Every Change If Unit of Work Tracks It

In an ORM with dirty checking, an Aggregate loaded within a transaction can be mutated and flushed automatically at commit. A Repository may still provide `save()` to clarify intent or support other persistence adapters, but do not call `save()` after every setter out of fear the database will miss changes without it.

Standardize repository semantics in the project: is `save()` persist/merge, marking dirty, or upsert? Do not leave callers guessing.

## 16. Repositories and Pagination, Locking, and Large Queries

A repository can provide criteria queries with result limits. However, avoid loading entire Aggregates just for search or statistics.

For large datasets:

- Use pagination or cursor/keyset pagination.
- Choose projections containing only needed fields.
- Use query services for screens and reports.
- Avoid eager-loading overly large graphs.
- Use pessimistic locks only when the domain and workload truly require them.
- Evaluate indexes and execution plans in the persistence layer.

If a query informs a write decision, ensure results are sufficiently fresh and the final decision still executes where invariants are owned. For instance, querying `availableQuantity` for display cannot replace `reserve()` on the `Inventory` Aggregate.

## 17. Testing Repositories and Transaction Boundaries

Unit tests for Aggregates check domain rules without a database. Repository adapters need tests for mapping and persistence behavior. Application use cases need tests for transaction boundaries and multi-repository coordination.

A test suite can include:

**Domain unit tests:** `Order` rejects cancellation once shipped; `Account` rejects debiting beyond overdraft limits.

**Repository integration tests:** saving and reloading an Aggregate preserves identity, Value Objects, collections, and state.

**Transaction integration tests:** if the second repository fails, changes from the first repository also roll back within the same transaction.

**Concurrency tests:** two transactions update the same Aggregate concurrently; one fails with an optimistic conflict rather than overwriting.

**Outbox tests:** domain changes and outbox records commit or roll back together; publishers can retry and consumers handle duplicates.

Example transaction test scenario:

```text
Given Order is in Pending status
When use case confirms Order and creates Invoice
And InvoiceRepository fails during save
Then transaction rolls back
And Order remains in Pending status when read back
And no Invoice is recorded
```

This test must run against real transactions/persistence or an appropriate test container. Mocking both repositories and verifying method calls does not prove the database rolled back atomically.

## 18. Common Mistakes

**Each repository commits on its own.** A multi-repository use case can end up partially persisted. Let the transaction boundary encompass all operations requiring atomicity.

**Repositories containing business rules.** Repositories should retrieve/save Aggregates; rules belong in Entities, Value Objects, Domain Services, or appropriate policies.

**Creating a repository for every table.** This can permit modifying child Entities outside the Aggregate Root and expose database layout.

**Using write repositories for all reports.** Large queries should use appropriate projections/read models to avoid loading unnecessary Aggregates.

**Confusing `save()` with commit.** ORMs can defer SQL until flush or commit. Understand the Unit of Work lifecycle.

**Calling repositories across Bounded Contexts.** One context should not directly access data owned by another. Use integration contracts and separate models.

**Bulk updates bypassing invariants and versions.** Direct updates can break Aggregate consistency or fail to detect concurrency conflicts.

**Holding transactions open too long.** Do not hold database transactions while users edit forms or wait on external APIs.

**Publishing events before commit or after commit without an outbox.** Both approaches can emit false messages or lose events. Use transactional outbox when domain changes and publication intent must be persisted together.

**Assuming multiple repositories mean multiple transactions.** Transaction boundaries are determined by use cases and transactional resources, not repository counts.

## 19. Process for Defining Transaction Boundaries for a Use Case

When designing a use case with multiple persistence operations, follow these steps:

**Step 1: Write the business goal.** Describe the desired outcome in domain experts' language.

**Step 2: Identify involved Aggregates.** Note which Aggregate Roots are read or changed and which contexts own them.

**Step 3: Identify invariants.** Which conditions must hold immediately after the use case completes?

**Step 4: Classify consistency requirements.** Which changes must commit together? Which can be processed eventually?

**Step 5: Check transactional resources.** Can the repositories join the same database transaction? Are there independent services or databases?

**Step 6: Place the transaction boundary in the application layer.** Wrap operations requiring atomicity, keep transactions short, and avoid unnecessary network I/O inside.

**Step 7: Let repositories join the Unit of Work.** Repositories perform load/save and mapping; they do not commit independently and break the boundary.

**Step 8: Define concurrency and failure paths.** Optimistic/pessimistic locking, rollback, retry, idempotency, and compensation.

**Step 9: Handle post-commit events.** Use an outbox if domain changes must accompany message publication intent.

**Step 10: Write integration tests.** Verify full rollback, version conflicts, and adapter behavior with real persistence.

## 20. Checklist for Evaluating Repositories and Transactions

- [ ] Repositories are defined per Aggregate Root needing retrieval/persistence.
- [ ] Repository APIs use domain identifiers and terminology.
- [ ] Domain model does not depend on SQL, ORMs, or table structures.
- [ ] Repositories do not contain business rules or orchestrate entire use cases.
- [ ] Repositories do not commit independently when a use case needs a shared transaction.
- [ ] Application Service defines transaction boundaries according to consistency requirements.
- [ ] Repositories requiring atomicity participate in the same Unit of Work/transaction.
- [ ] Flush is distinguished from commit.
- [ ] Child Entity modifications go through the Aggregate Root.
- [ ] Queries/reporting use appropriate projections when Aggregates are not needed.
- [ ] Bulk updates do not bypass invariants and versioning protocols.
- [ ] Each Bounded Context accesses only data it owns.
- [ ] Events are reliably published via outbox when needed.
- [ ] Tests verify rollback when an operation inside a transaction fails.
- [ ] Concurrency tests cover Aggregates subject to contention.

## 21. Self-Check Exercise

An e-commerce platform has a `ConfirmOrderAndReserveStock` use case. When a customer confirms an order, the system must:

1. Load `Order` and check whether it can be confirmed.
2. Record that `Order` has been accepted.
3. Request Inventory to reserve quantities for each SKU.
4. Record reservation results.
5. If all items are reserved, transition `Order` to ready-for-fulfillment status.

Answer the following:

1. Which repositories should exist and which Aggregate does each own?
2. Should an `OrderLineRepository` be created to update quantities separately? Why or why not?
3. If Sales and Inventory share the same transactional database resource, can a single shared transaction be used? What trade-offs should be weighed?
4. If Inventory is an independent service/database, can `OrderRepository` directly open a transaction to update stock?
5. How do an Application Service and a Process Manager differ in this use case?
6. If Inventory reserves successfully but the reply event is lost, how can a second duplicate reservation be prevented?
7. If `OrderRepository.save()` succeeds but `OutboxRepository.add()` fails, what must the outcome be?
8. Should an order list screen load full `Order` Aggregates or use a read model?

Hints:

- Sales has `OrderRepository`; Inventory has its own repository for the Stock/Reservation Aggregate. Each repository operates only on Aggregates in its own context.
- `OrderLine` should be modified through `Order` if it is part of the `Order` Aggregate.
- If sharing a transactional resource and business rules demand immediate atomicity, a shared transaction can be used, though coupling and contention must be considered. If across separate services/databases, use messages/contracts and an eventual consistency workflow.
- Sales should not access Inventory's database or internal repositories. Application Service/Process Manager coordinates through contracts.
- An idempotency key or unique reservation reference enables Inventory to recognize duplicate commands. Consumers/outbox must handle duplicates.
- If `Order` and outbox must be written together, failure writing to outbox must roll back the transaction containing the `Order` changes.
- List screens usually suit paginated projections/read models instead of loading full Aggregates.

## Conclusion

A Repository is an abstraction for retrieving and saving Aggregates in domain language. It is not a place for business rules and generally should not commit independently after every operation. A single use case can use multiple repositories in the same transaction when Aggregates share a transactional resource and business rules demand atomic changes.

The Application Service defines transaction boundaries; the Unit of Work and transaction manager coordinate commit/rollback; repositories participate in that mechanism to load/save Aggregates. When workflows span Bounded Contexts or independent services, local transactions are not enough: integration contracts, intermediate states, idempotency, and Sagas/Process Managers are needed where appropriate. Clearly separating these responsibilities keeps repository APIs simple, allows Aggregates to protect invariants, and gives use cases consistent behavior on both success and failure.
