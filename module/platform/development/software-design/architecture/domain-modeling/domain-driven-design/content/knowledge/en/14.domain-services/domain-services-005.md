# Operations Involving Multiple Entities or Aggregates and Consistency Boundaries

In a banking system, transferring funds from account A to account B involves two `Account`s. The source account must have sufficient balance and be allowed to transfer; the destination account must be able to receive funds; the amount must be valid and both accounts must use compatible currencies. No single `Account` has enough information to execute the entire funds transfer decision on its own.

In Domain-Driven Design (DDD), behavior that naturally belongs to an Entity or Aggregate should be placed on that object itself. However, there are business rules involving multiple objects where no single object is suited to act as owner. In such cases, a **Domain Service** can represent this behavior as an operation named in the business language.

A Domain Service helps the model express coordination rules without turning an Entity into a catch-all for every responsibility. However, calling a Domain Service method does not automatically create atomicity across multiple Aggregates. Each Aggregate still has its own consistency boundary; when an operation spans multiple Aggregates or multiple Bounded Contexts, the development team must explicitly choose the consistency level and failure-handling strategy.

After this lesson, you will be able to:

- Identify when a behavior should belong to an Entity/Aggregate and when it fits a Domain Service.
- Design a Domain Service for operations involving multiple entities or Aggregates.
- Distinguish a Domain Service from an Application Service and a Process Manager.
- Understand the limits of an Aggregate's consistency boundary.
- Choose between a local transaction, eventual consistency, and a Saga when coordinating multiple Aggregates.
- Avoid creating Domain Services merely to bundle code or hide dependencies between contexts.

## 1. Why Do Some Behaviors Not Naturally Belong to a Single Entity?

An Entity should be responsible for state and behaviors tied to its own identity, lifecycle, and invariants. For example:

- `Account.withdraw()` checks and deducts funds from a single account.
- `Order.cancel()` checks cancellation conditions and transitions `Order` state.
- `Reservation.release()` releases a reservation according to its rules.
- `Subscription.renew()` checks subscription renewal conditions.

These behaviors have a natural owner. Moving them to a service merely to leave Entities with getters/setters strips the model of where invariants are protected.

Yet some behaviors must consider multiple objects:

- Transferring funds between two `Account`s.
- Determining whether a `Customer` is eligible to buy on credit based on profile and open debts.
- Calculating the final price from `Product`, customer policy, promotions, and shipping conditions.
- Matching a doctor with work schedules and appointment requests.
- Evaluating transferring an employee to a new position based on competencies, position, and organizational rules.

Placing the entire behavior in one Entity may force that object to know and control objects outside its responsibility. Placing the behavior arbitrarily in an Application Service may mix domain logic with technical orchestration.

A Domain Service is an option when an operation has business meaning, needs to coordinate multiple objects, and has no Entity or Value Object suited to own it.

## 2. What Is a Domain Service?

A Domain Service is a component of the domain model representing a business behavior or rule that does not naturally belong to a specific Entity or Value Object. It typically has no identity and holds no business state of its own between calls.

A well-designed Domain Service typically has these characteristics:

- Its name describes a business action or rule recognizable to domain experts.
- It contains domain logic that coordinates multiple objects or uses knowledge not belonging to a single object alone.
- It invokes Entity/Aggregate behaviors so those objects continue protecting their own invariants.
- It does not become the home for an entire use case, HTTP calls, sending emails, or driving the database in a way that couples the domain to infrastructure.
- It is typically stateless: it does not retain data from one transaction for subsequent calls.

Example names that can be used:

- `FundsTransferService`: executes funds transfer rules between two accounts.
- `PricingService`: determines price according to a policy combining multiple factors.
- `EligibilityPolicy`: evaluates eligibility across multiple domain facts.
- `RoutePlanningService`: evaluates delivery routes under business constraints.

Service names should be concrete and belong to the Bounded Context's Ubiquitous Language. A class named `CommonHelper`, `GeneralManager`, or `BusinessUtils` usually fails to tell readers which rule it owns.

### A Domain Service Is Not an Entity

A Domain Service usually needs no ID, lifecycle state, or dedicated repository. It provides a behavior. If a service begins having its own state, history, approval authority, pending states, retries, and business lifecycle, consider whether that concept is actually an Entity or Aggregate.

For example, `FundsTransferService` can execute a funds transfer immediately within a use case. However, if the business needs to track each transfer instruction, approve it, wait for reconciliation, handle failures, refund, and audit, `FundsTransfer` may need to be its own Aggregate. The service can then create and coordinate this Aggregate.

## 3. Deciding Whether Behavior Belongs in an Entity, Domain Service, or Application Service

Do not choose a Domain Service merely because an operation has many lines of code. Determine who owns the behavior and what kind of responsibility is being carried out.

| Where to Place Behavior | Appropriate When | Example |
|---|---|---|
| Entity/Aggregate | Behavior changes or protects the state and invariants of the object itself | `Order.cancel()`, `Account.debit()` |
| Value Object | Calculations or rules tied to immutable values | `Money.add()`, `DateRange.overlaps()` |
| Domain Service | Domain rule coordinating multiple objects with no natural owner | `FundsTransferService.transfer(source, destination, amount)` |
| Application Service | Orchestrates a use case, loads/saves Aggregates, manages transactions, and calls external ports | `TransferMoneyUseCase.execute(command)` |
| Process Manager/Saga | Tracks a long-running process across multiple transactions or contexts | Coordinating payment, stock reservation, and shipping |

### Questions to Choose the Right Place

1. Does the behavior mutate state or protect invariants of a single Entity? If yes, prefer placing that part on the Entity.
2. Is the behavior only a calculation on immutable values? If yes, a Value Object may be the right place.
3. Does the rule need to coordinate multiple Entities/Aggregates and lack a natural owner? Consider a Domain Service.
4. Is the work mainly loading data, calling repositories, opening transactions, sending messages, or calling APIs? That is the responsibility of an Application Service or adapter.
5. Does the process span multiple transactions, wait for responses, or require compensation? Consider a Process Manager/Saga.

A single use case can use all three layers. The Application Service orchestrates; the Domain Service executes cross-object rules; the Aggregates protect internal invariants.

## 4. Example: Transferring Funds Between Two Account Aggregates

Suppose a Banking Bounded Context has two `Account` Aggregates. Each `Account` owns its balance, currency, and active status.

Local invariants may include:

- A locked account cannot be debited.
- The debit amount must be greater than 0.
- The balance must not fall below the permitted overdraft limit.
- A closed account cannot receive funds.
- The transaction currency must match the account's currency rules.

The `debit()` behavior belongs to the source `Account`; the `credit()` behavior belongs to the destination `Account`. However, the rule “transfer a monetary amount from this account to that account” involves both. A Domain Service can coordinate the two behaviors.

```java
import java.util.Objects;

public final class FundsTransferService {

    public void transfer(Account source,
                         Account destination,
                         Money amount) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(destination);
        Objects.requireNonNull(amount);

        if (source.id().equals(destination.id())) {
            throw new SameAccountTransferException();
        }

        if (!source.currency().equals(destination.currency())
                || !source.currency().equals(amount.currency())) {
            throw new CurrencyMismatchException();
        }

        // Check cross-object conditions before mutating state.
        source.ensureCanDebit(amount);
        destination.ensureCanReceive(amount);

        // Each Aggregate still protects its own invariants.
        source.debit(amount);
        destination.credit(amount);
    }
}
```

The code assumes `Account` has the corresponding check and behavior methods. It illustrates the coordinating role of the Domain Service; transactions and persistence are handled by the Application Service and infrastructure.

### Why Not Put `transfer()` on the Source Account?

Writing `source.transferTo(destination, amount)` is not necessarily wrong. Some domains may treat transfer behavior as a responsibility of the source account. However, if the rule must coordinate receiving conditions, destination account limits, account types, interbank transfer policies, and fees, putting everything on the source `Account` can force it to know too much about another object.

Let each `Account` keep its own responsibility:

- The source `Account` determines whether it can be debited.
- The destination `Account` determines whether it can receive funds.
- The Domain Service coordinates the transfer rule between both sides.

If domain experts view a “transfer” as belonging to a separate object with a lifecycle, model the transfer instruction as an Aggregate instead of forcing the entire concept into a stateless service.

## 5. Application Service Manages Transactions and Repositories

A Domain Service does not automatically make two Aggregates persist atomically. The Application Service orchestrates loading, invoking domain behaviors, and saving Aggregates within an appropriate transaction.

```java
import org.springframework.transaction.annotation.Transactional;

public final class TransferMoneyApplicationService {
    private final AccountRepository accounts;
    private final FundsTransferService transfers;

    public TransferMoneyApplicationService(
            AccountRepository accounts,
            FundsTransferService transfers) {
        this.accounts = accounts;
        this.transfers = transfers;
    }

    @Transactional
    public void execute(TransferMoneyCommand command) {
        Account source = accounts.getById(command.sourceAccountId());
        Account destination = accounts.getById(command.destinationAccountId());

        transfers.transfer(source, destination, command.amount());

        accounts.save(source);
        accounts.save(destination);
    }
}
```

This example assumes both `Account`s are persisted within the same transactional resource and the transaction spans both saves. If writing one `Account` fails, the transaction must roll back both changes. If the repository uses optimistic locking, a version conflict on one Aggregate must prevent the transaction from partially committing.

The `ensureCanDebit()` and `ensureCanReceive()` calls check state already loaded into memory. Another transaction can still modify an `Account` before the current transaction commits. Therefore, the repository/persistence layer must check versions or use an appropriate concurrency mechanism for both Aggregates. If either side conflicts, the entire transaction must roll back; the application reloads fresh state and re-evaluates the transfer instruction.

The Domain Service does not need to know `@Transactional`, SQL, JPA, or how connections are opened. It receives domain objects and executes rules. The Application Service knows which repositories and transactions the use case needs.

### Can a Domain Service Use a Repository?

In some designs, a Domain Service may need additional domain data and depend on an abstraction such as a repository or domain policy. However, take care that the service does not turn into a second Application Service.

An approach that is usually easier to control is having the Application Service load the needed Aggregates and pass them into the Domain Service. If a rule needs a complex domain lookup, pass an appropriate domain abstraction or keep querying/orchestration in the application layer. Do not let a Domain Service open transactions itself, call an ORM directly, or perform network I/O.

## 6. Aggregate Consistency Boundaries

An Aggregate is a *consistency boundary* within which invariants must be protected synchronously. The Aggregate Root is the primary entry point for changing the state of the objects inside.

For example, an `Order` Aggregate may protect:

- An `Order` must have at least one Order Line when placed.
- The quantity of each line item must be valid.
- The total amount must be calculated from line items according to `Order`'s policy.
- An `Order` in a state that forbids cancellation cannot be canceled.

Changes that must be consistent together are persisted in one Aggregate transaction. External callers should not modify child Entities directly to bypass the Root's invariants.

When an operation requires multiple Aggregates, several limits must be understood:

- Aggregate A's version does not protect Aggregate B.
- Optimistic locking per Aggregate only detects conflicts on each Aggregate individually.
- Calling two domain methods sequentially does not automatically create an atomic transaction.
- A database transaction can update multiple Aggregates if they share a transactional resource, but doing so widens the consistency scope and must be chosen intentionally.
- When Aggregates reside in different databases or services, no local ACID transaction guarantees all of them commit together.

### Do Not Merge Aggregates Just Because a Use Case Touches Multiple Objects

An order may involve `Customer`, `Payment`, `Inventory`, and `Shipment`. That does not mean all of them belong inside one Aggregate. Identify which invariants must always hold together synchronously and which data has an independent lifecycle and ownership.

Putting `Customer`, `Payment`, `Inventory`, and `Shipment` into one giant `Order` Aggregate means every change in any part can increase contention and make the model difficult to evolve. Large Aggregates also increase the amount of data loaded and the blast radius of rollbacks.

A Domain Service can coordinate Aggregates, but it does not erase their consistency boundaries.

## 7. When Can a Single Transaction Span Multiple Aggregates?

DDD does not strictly forbid a database transaction from updating multiple Aggregates. If the Aggregates reside in the same database/transactional resource and the business genuinely requires immediate atomicity, a single transaction can be a valid choice.

For example, an internal funds transfer may require:

> Once the operation completes, the source account has been debited and the destination account has been credited; having only one side changed is unacceptable.

If both `Account`s reside in the same database, the Application Service can load both, call the Domain Service, and save within one transaction. Ensure that:

- Both Aggregates commit or roll back together.
- All local invariants remain protected by each Aggregate.
- Version/concurrency checks apply to both.
- The transaction stays short and does not call external services while holding the transaction.
- Conflict handling exists if either Aggregate changes concurrently.

This is consistency provided by the database transaction for a specific use case. It does not mean the two Aggregates have become one Aggregate, nor should every cross-Aggregate operation be turned into a large transaction.

### When Should You Revisit Aggregate Boundaries?

If very many use cases always have to update two Aggregates together to preserve a core invariant, the current boundary may be off. Ask:

- Do the two parts truly have independent lifecycles and ownership?
- Does the invariant need synchronous protection, or can intermediate states be tolerated?
- Do the two Aggregates change together frequently?
- Can ownership of the invariant be moved to a better-fitting Aggregate Root?
- Do cross-Aggregate transactions create contention or coupling that is hard to manage?

Do not merge Aggregates solely to reduce repository calls. Base the decision on the domain's invariants and consistency requirements.

## 8. When Is Eventual Consistency Needed?

When a process spans multiple independent Aggregates or Bounded Contexts, the system often accepts separately committed steps that converge toward a final outcome. This is **eventual consistency**.

Online ordering example:

1. Sales accepts the `Order`.
2. Payment processes the payment.
3. Inventory reserves the stock.
4. Fulfillment receives the preparation request.

Each context owns its own data and transactions. Following an event, another context receives the information and continues the workflow. For a period of time, `Order` may be in `PendingPayment`, Payment in `Authorized`, Inventory not yet reserved, or Fulfillment not yet notified. These are modeled intermediate states, not necessarily errors.

```mermaid
sequenceDiagram
    participant S as Sales Context
    participant P as Payment Context
    participant I as Inventory Context
    participant F as Fulfillment Context

    S->>S: Accept Order
    S-->>P: OrderAccepted
    P->>P: Authorize Payment
    P-->>S: PaymentAuthorized
    S-->>I: ReserveStock
    I->>I: Check and reserve stock
    I-->>S: StockReserved
    S-->>F: FulfillmentRequested
    F->>F: Start fulfillment
```

The diagram is an example of orchestration via events/commands. The actual sequence depends on business policy: some organizations reserve stock before payment, some reserve only after payment is authorized, and some use time-limited holds.

Eventual consistency fits when the domain allows pending states, supports retries, and defines policies for failure outcomes. Do not use it if the business requires an invariant to hold immediately at commit time without a corresponding protection mechanism.

## 9. Sagas and Process Managers for Long-Running Processes

A workflow spanning multiple Aggregates or Bounded Contexts may run over time, wait for partner responses, and cannot hold a database transaction throughout. In such cases, a Saga or Process Manager can track progress.

For example, an `Order` can transition to `ReadyForFulfillment` only after payment has been confirmed and inventory has reserved sufficient stock. A Process Manager can record:

```text
OrderAccepted
    |
    +--> RequestPayment
    |       |
    |       +--> PaymentAuthorized
    |       +--> PaymentFailed
    |
    +--> ReserveStock
            |
            +--> StockReserved
            +--> StockUnavailable
```

Upon receiving results, the Process Manager updates progress and dispatches the next command. It should not replace the internal rules of Payment or Inventory. Payment still owns authorize/refund decisions; Inventory still owns reserve/release decisions.

### Compensating Actions

If payment has been authorized but stock cannot be reserved, the workflow may request voiding the authorization or issuing a refund depending on transaction type and policy. This is a *compensation* action, not a database rollback across services.

A Saga may have these steps:

| Step | Action | If Failed |
|---|---|---|
| 1 | Sales accepts `Order` | Reject request |
| 2 | Payment authorizes | Transition `Order` to payment-failed or awaiting-retry state |
| 3 | Inventory reserves | Request void/refund per policy; update `Order` |
| 4 | Fulfillment receives request | Retry, wait, or escalate to exception handling |

Not every compensating action completely reverses the prior action. For example, captured funds may require a refund rather than deleting a transaction; goods already handed to a carrier may require a return workflow. Compensation is a new business behavior and must carry its own state, audit trail, and rules.

## 10. Domain Services and Application Services When Coordinating Multiple Aggregates

Both service types are often used together, but their responsibilities must not be mixed.

| Responsibility | Domain Service | Application Service |
|---|---|---|
| Expresses domain rules | Yes | Should not own rules in place of the domain model |
| Coordinates behavior of multiple Entities/Aggregates | Yes, when it is a domain rule | Orchestrates use cases calling domain components |
| Loads Aggregates from Repositories | Usually not its primary responsibility | Yes |
| Manages transactions | No | Yes |
| Calls HTTP, message brokers, email | Should not | Through appropriate ports/adapters |
| Decides use case step ordering | Only parts belonging to domain rules | Yes |
| Holds long-running process state | Not its typical role | May delegate to Process Manager/Saga |

Funds transfer example:

- Application Service receives command, loads two `Account`s, and opens a transaction.
- Domain Service validates cross-object transfer rules and calls `debit()`/`credit()`.
- Repository saves both Aggregates.
- Transaction manager commits or rolls back.
- If external notification is required, an outbox publisher publishes the event after commit.

Multi-context order placement example:

- Application Service receives the order request and initiates the workflow.
- Sales Aggregate decides to accept the `Order`.
- Process Manager tracks Payment and Inventory outcomes.
- Domain Service appears only where a specific cross-object domain rule exists; it does not replace the Process Manager as the system-wide orchestrator.

## 11. Domain Services Should Not Cross Bounded Context Boundaries

A Domain Service belongs to a specific domain model and Bounded Context. If an operation needs to directly invoke another context's Aggregate, read another context's database, or depend on internal classes of another context, model boundaries may be breaking down.

For example, Sales should not create an `Order` and pass that entire Aggregate into Payment so Payment can mutate its state. Payment should receive a contract containing the required data, create its own Payment Aggregate, and publish outcomes in Payment's language.

When coordinating across contexts:

- An Application Service or Process Manager orchestrates the use case.
- Integration contracts express published data and events.
- An Anti-Corruption Layer can translate the source model into the target model.
- Each context retains its own decision authority and invariants.

If a business rule genuinely needs data from another context, clarify what data is supplied, required freshness, how unavailability is handled, and who owns the final decision. Do not let a Domain Service become an arbitrary cross-system API caller.

## 12. Another Example: Pricing Requiring Multiple Concepts

Suppose an order's final price depends on list price, customer policy, promotion campaign, and shipping terms. No single object contains all of these rules.

A `PricingService` can accept the loaded domain facts and return a `PriceQuote`:

```java
public final class PricingService {

    public PriceQuote calculate(
            ProductOffer offer,
            CustomerPricingProfile customer,
            Promotion promotion,
            ShippingTerms shippingTerms,
            Quantity quantity) {

        Money base = offer.priceFor(quantity);
        Money customerPrice = customer.applyTo(base);
        Money discounted = promotion.apply(customerPrice);
        Money shipping = shippingTerms.feeFor(quantity);

        return PriceQuote.create(
            discounted,
            shipping,
            offer.taxPolicy()
        );
    }
}
```

This is a conceptual example. Input objects must belong to the same model or be translated into appropriate domain types. `PricingService` needs to express the combination rule; each object remains responsible for its own rules.

If pricing is solely calculations on `Money`, `Rate`, and `Quantity`, Value Objects can handle most of the logic. If `Promotion` already knows how to apply its own discount policy, there is no need to move all of that logic into `PricingService`. The Domain Service should contain only the part that truly requires coordination.

If pricing depends on external data such as market exchange rates or carrier fees, the Application Service can fetch data via a port and pass a snapshot into the Domain Service. The Domain Service should not call provider APIs directly during calculation.

## 13. When Should a Multi-Object Operation Become a New Aggregate?

Sometimes the participation of multiple objects in a process signals a new domain concept with its own lifecycle.

Consider creating a new Aggregate if:

- An object is created to represent the coordinated transaction itself.
- It has its own identity and is looked up independently.
- It has its own states, history, and state transitions.
- There are rules for approval, expiration, retries, cancellation, or compensation.
- Multiple use cases need to reference that process.

For example, `FundsTransfer` might have states `Requested`, `Approved`, `Debited`, `Credited`, `Completed`, `Failed`, or `Reversed`. At that point, it is no longer just a `transfer()` function. It is a business concept with a lifecycle and should be modeled as an Entity/Aggregate.

A Domain Service can create or evaluate behaviors for this Aggregate, while the Application Service / Process Manager coordinates persistence steps and long-running progress.

## 14. Checking Atomicity and Partial Failures

When operating on multiple Aggregates, list what happens if each step fails.

For a funds transfer in a single database transaction:

| Scenario | Outcome to Guarantee |
|---|---|
| Source debit fails | Destination is not credited |
| Source debit succeeds but destination credit errors | Roll back both changes |
| Source version conflicts | Transaction commits no changes |
| Destination version conflicts | Transaction commits no changes |
| Event publishing fails after commit | Outbox/retry mechanism ensures notification is not lost |

For a workflow across multiple services:

| Scenario | Handling to Model |
|---|---|
| Payment succeeds, Inventory fails | Void/refund or pending state per policy |
| Consumer receives event twice | Idempotency/deduplication |
| Context temporarily unavailable | Bounded retry, backoff, and pending state |
| External outcome indeterminate | Reconcile before replaying side effects |
| Compensation fails | Track progress and escalate to exception handling |

Do not merely write `try/catch` and flip in-memory fields back. Compensation must be an auditable domain behavior with clear rules.

## 15. Common Mistakes

**Putting all behaviors into a Domain Service.** Entities become passive data structures and invariants scatter. Keep object-owned behaviors directly on the Entity/Aggregate.

**Using a Domain Service in place of an Application Service.** A class loading repositories, opening transactions, calling REST, and sending emails is usually orchestrating a use case, not just executing domain behavior.

**Assuming a Domain Service creates a transaction by itself.** Calling two Aggregates in one method does not guarantee they commit atomically. Transaction boundaries must be designed in the application/infrastructure layer.

**Moving all Aggregate rules into a service.** A service can coordinate, yet each Aggregate must still protect its local invariants.

**Using one giant Aggregate to solve every cross-object operation.** Identify which invariants truly require synchronous consistency and the lifecycle of each concept.

**Letting a Domain Service call another context directly.** This couples the model to another context's classes, database, or internal APIs. Use contracts and integration mechanisms.

**Retrying an entire workflow without idempotency.** Side effects such as charging money, issuing documents, or sending shipping commands can be executed twice.

**Using a Saga without intermediate states.** A long-running process needs to represent waiting, failure, retry, and compensation rather than pretending everything completes in one step.

**Creating services without clear domain names.** `Helper` or `Manager` classes easily become dumping grounds for ownerless logic. Name after business behavior and review responsibilities.

## 16. Process for Designing Multi-Entity/Aggregate Operations

When encountering a use case requiring multiple objects, proceed step by step:

**Step 1: Write the rule in business language.** Describe goals, conditions, results, and exceptions confirmed by domain experts.

**Step 2: Identify the owner of each invariant.** Which rules belong to the source Account, destination Account, Promotion, Inventory, or Order?

**Step 3: Find behaviors with natural owners.** Place local behaviors into Entities/Aggregates or Value Objects.

**Step 4: Identify the remaining rule.** If a rule coordinating multiple objects remains with no natural owner, consider a Domain Service.

**Step 5: Define consistency requirements.** Which changes must commit together? Which parts can be eventually consistent?

**Step 6: Choose the transaction boundary.** If sharing a transactional resource and needing atomicity, the Application Service can coordinate one transaction. If spanning multiple contexts/services, consider a Saga or Process Manager.

**Step 7: Model failure paths.** Define retries, timeouts, duplicates, compensation, and recovery.

**Step 8: Verify context boundaries.** Use explicit identifiers and contracts; do not pass internal Aggregates across context boundaries.

**Step 9: Name using Ubiquitous Language.** Domain experts must understand the service's name and its behaviors.

## 17. Domain Service Review Checklist

- [ ] The behavior has business meaning and a clear name.
- [ ] The behavior genuinely involves multiple objects or lacks a suitable Entity/Value Object owner.
- [ ] Local invariants remain protected inside each Aggregate.
- [ ] The Domain Service does not retain process state between calls without a domain reason.
- [ ] The Domain Service contains no database, HTTP, or message broker details.
- [ ] The Application Service is responsible for loading/saving Aggregates and managing transactions.
- [ ] Consistency requirements between Aggregates are explicitly defined.
- [ ] Mechanisms exist for handling version conflicts and concurrent updates.
- [ ] If eventual consistency is used, pending states and failure paths are modeled.
- [ ] If a Saga is used, compensation is a trackable business behavior.
- [ ] There are no direct dependencies on the internal model of another Bounded Context.
- [ ] Tests exist for domain rules and appropriate transaction/integration boundaries.

## 18. Self-Check Exercise

A medical appointment booking platform has the concepts `Patient`, `Doctor`, `Appointment`, and `Invoice`. When confirming an appointment, the system needs to check:

- Whether the patient is permitted to book an appointment.
- Whether the doctor has an available work schedule.
- Whether the time slot is still open.
- Whether the patient has overdue debt that restricts booking under policy.
- Consultation fee calculated by service type and insurance contract.

Answer the following:

1. Which rules naturally belong to `Appointment`?
2. Which rules belong to `DoctorSchedule` or `PatientAccount`?
3. Is an `AppointmentEligibilityService` or `ConsultationPricingService` needed? Why?
4. Which Aggregates should the Application Service load and how should it manage transactions?
5. If doctor schedules and patient records belong to two different Bounded Contexts, should Aggregates be passed directly into a Domain Service?
6. If two patients book the last slot concurrently, what mechanism protects the invariant?
7. If the insurance system responds slowly, should it be handled synchronously or via a stateful pending workflow?

Hints:

- `Appointment` protects appointment lifecycle rules such as confirming, canceling, and completing.
- `DoctorSchedule` owns booking capacity; `PatientAccount` owns account status and related policies.
- A Domain Service fits if there is an eligibility or pricing rule that needs to coordinate multiple domain facts not belonging to a single object.
- The Application Service coordinates loading data, transactions, and persisting results. If Aggregates share a database and require atomicity, an intentional local transaction can be used.
- If crossing Bounded Contexts, use contracts/references and integration mechanisms; do not use another context's internal classes.
- Slots must be protected where the resource is owned, such as an Aggregate/unique constraint or reservation mechanism; each `Appointment`'s own version alone is not enough.
- Slow insurance responses may require a `PendingEligibility` state and a Process Manager tracking the outcome, depending on business commitments.

## Conclusion

A Domain Service is appropriate when a business rule needs to coordinate multiple Entities or Aggregates and no single object naturally owns that behavior. The service expresses the coordination logic while each Aggregate continues protecting the invariants and state under its responsibility.

A Domain Service does not automatically create atomicity across multiple Aggregates. The Application Service manages repositories and transactions; if the Aggregates reside in the same transactional resource and the business requires atomicity, an intentional local transaction can be used. When a process crosses multiple contexts or systems, model intermediate states, eventual consistency, Process Managers/Sagas, and compensating actions. Choosing the right boundaries keeps responsibilities clear in the domain model while still supporting complex business workflows.
