# Identifying Anemic Models and Logic Scattered in the Service Layer

In many long-running systems, Entities mainly contain fields, getters, and setters, while Service classes decide almost everything: checking state, calculating prices, verifying permissions, mutating data, and orchestrating multiple business steps. In this situation, the domain model only reflects data, while meaning and rules are scattered across application services, controllers, batch jobs, or message handlers. This way of organizing code is commonly called an **Anemic Domain Model**.

An Anemic Domain Model is not simply a class with few methods. The problem arises when domain objects cannot protect the rules that belong to them, forcing every caller to know how to mutate state properly. A rule may be duplicated across multiple services; a new entry point may forget to check an invariant; and changing a policy often requires searching many code branches with no clear owner.

In DDD, the goal of migration is to place behavior and invariants into the right model elements: Entities hold identity and lifecycle-bound behavior; Value Objects represent values together with their rules; Aggregate Roots protect consistency within the Aggregate boundary; Domain Services handle rules that do not naturally belong to a single Entity; Application Services orchestrate use cases and infrastructure. This article guides how to identify the issue, trace business logic, distinguish business rules from orchestration, and migrate slice by slice safely in a running system.

`DOMAIN_DRIVEN_DESIGN` uses strategic design via subdomains, Bounded Contexts, and Context Maps; and tactical design via Entities, Value Objects, Aggregates, Repositories, and Domain Events. When migrating an anemic model, you must first know which context a rule belongs to and what terms mean in that context. Do not lump all logic into a shared domain model if contexts have different policies and lifecycles.

## 1. What Is an Anemic Domain Model?

### 1.1. Data Lives in the Entity, Decisions Live in the Service

An anemic domain model typically has an Entity that is little more than a bag of data:

```java
public class Order {
    private UUID id;
    private String status;
    private BigDecimal total;
    private Instant placedAt;

    public UUID getId() { return id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }
    public Instant getPlacedAt() { return placedAt; }
    public void setPlacedAt(Instant placedAt) { this.placedAt = placedAt; }
}
```

The rules live in the Service instead:

```java
@Service
public class OrderService {
    public void cancel(Order order, Instant now) {
        if (!"PLACED".equals(order.getStatus())) {
            throw new IllegalStateException("Order cannot be cancelled");
        }
        if (now.isAfter(order.getPlacedAt().plus(Duration.ofHours(2)))) {
            throw new IllegalStateException("Cancellation window expired");
        }
        order.setStatus("CANCELLED");
    }
}
```

The Service knows too much about how to mutate `Order`. Another controller, scheduler, or listener can rewrite the conditions and call `setStatus` directly. As a result, the Entity cannot guarantee that every change is valid.

### 1.2. The Core Sign Is Missing Rule Ownership

An Anemic Domain Model is not defined by method count. A class with many getters, formatters, or helpers can still be a rich model if critical rules are protected in the right place. Conversely, an Entity with a few simple methods can still be anemic if all real decisions live outside.

Ask: **if a new caller wants to change this object, can it invoke a behavior with business meaning, or must it know the order of checks and which fields to modify?** If callers must check state, perform calculations, update multiple fields, and emit events in the right sequence themselves, the model is likely anemic.

### 1.3. Scattered Logic Causes Multiple Versions of the Same Rule

An order cancellation rule might appear in:

- `OrderController.cancel()` checking status.
- `OrderService.cancel()` checking the deadline.
- `OrderBatchJob.expireOrders()` updating status directly.
- `PaymentEventHandler` modifying `Order` when payment is declined.
- `AdminOrderService.forceCancel()` bypassing some conditions.

Each path may make sense in its own scope, but without a shared model and policy, behaviors diverge over time. A new entry point can easily omit a rule that existed in an older entry point.

## 2. Signs to Spot in the Codebase

No single sign is enough to conclude. Look for a cluster of signs related to behavior ownership, consistency, and changeability.

### 2.1. Entities Are Mostly Getters and Setters

Classes like `Order`, `Invoice`, `Subscription`, or `Account` only have an empty constructor, getters/setters, or a public builder. Operations like `approve`, `close`, `renew`, `reserve`, or `refund` do not appear in the model.

Getters and setters are not automatically wrong. Persistence frameworks, serializers, or mappers may need them. The notable sign is that callers can arbitrarily create invalid states by calling multiple setters in any order.

### 2.2. Services Contain Many Decision Branches About the Same Object

Look for service methods with many conditions on status, permissions, time, limits, or transaction types:

```java
if (order.getStatus() == ...)
if (order.getCustomerType() == ...)
if (order.getPaymentStatus() == ...)
order.setStatus(...)
```

Some conditions in an application service are normal, especially input validation or access checks. The problem is when the service repeats intrinsic rules of `Order` or modifies multiple fields without going through `Order`'s behavior.

### 2.3. The Same Rule Appears Across Multiple Entry Points

Cross-check controllers, REST endpoints, GraphQL resolvers, scheduled jobs, consumers, command handlers, and batch processes. If multiple places check `status == ACTIVE`, calculate fees, or mutate status, determine whether they are applying the same policy or different policies across contexts.

### 2.4. Generic Service Names and Overly Broad Scope

Classes such as `CommonService`, `ManagerService`, `ProcessService`, `Helper`, `Util`, or `BusinessService` may centralize logic without showing a business owner. A single `OrderService` might contain order creation, pricing, stock allocation, payment collection, email sending, and invoicing.

Class names are not conclusive proof. Check whether methods share a single reason to change and a common business language.

### 2.5. State Is Modified Directly from Many Places

Search for `setStatus`, `status =`, `update status`, SQL updates, or direct repository operations. If a state has a business lifecycle yet can be changed from many places, the system lacks a state-transition gate responsible for checking conditions.

Not every direct update is concerning. A read model, projection, or technical data may not need domain behavior. Focus on state transitions with business significance.

### 2.6. Tests Focus on Services and Mock Too Many Collaborators

If testing a simple rule requires mocking Repositories, Clock, Clients, Mappers, Event Publishers, and several other services, business logic may be overly coupled to orchestration. Domain behavior can usually be tested with real objects, explicit data, and fixed time.

Still, mock count alone does not prove an anemic model. A use case that genuinely coordinates multiple systems still needs multiple collaborators. Check whether tests verify domain rules or merely method call ordering.

### 2.7. Invariants Exist Only on One Path

For instance, an Order must have at least one line when placed. If this condition only lives in `PlaceOrderService`, a batch import or admin endpoint could save an empty Order. Invariants belonging to an Aggregate must be protected across every way the Aggregate is created and modified, not rely on callers remembering to check.

### 2.8. Changing One Policy Requires Editing Unrelated Classes

If changing the cancellation rule requires modifying controller, service, batch job, event handler, and mapper, logic may not be grouped around domain concepts. However, changes spanning multiple contexts or adapters are sometimes appropriate; distinguish coupling from duplicated rules from coupling due to integration contracts.

## 3. Distinguishing Anemic Models from Legitimate Cases

Not every data class needs to become a behavior-rich domain object. Over-diagnosing can introduce unnecessary abstraction.

| Case | Is it an Anemic Domain Model? | Appropriate handling |
|---|---|---|
| DTO only transporting data across an API | No | Keep DTO simple, validate at boundary |
| Projection used for reporting screens | No | Optimize queries and data formatting |
| Configuration entity with a few independent values | Not necessarily | Keep simple if there are no significant rules |
| Simple CRUD with few invariants | Not necessarily | Simple application service and persistence model may suffice |
| Aggregate with many state transitions where all logic is in services | Strong sign | Move behavior and invariants into the domain model |
| Domain model only holds data while services duplicate the same policy | Strong sign | Find rule owner, group logic by domain concept |

### 3.1. Application Services Still Need to Exist

DDD does not require deleting Services. The Application Service orchestrates the use case:

- Receive the command and validate input structure.
- Load the Aggregate via Repository.
- Invoke domain behavior or a Domain Service.
- Save the Aggregate.
- Coordinate transactions, authorization boundaries, and integrations.
- Dispatch or schedule side effects using an appropriate mechanism.

A thin Application Service does not mean it does nothing; it represents a use case and coordinates components with clear responsibilities. What to avoid is letting it hold all rules about domain objects.

### 3.2. Domain Services Are Also Valid Homes for Some Rules

Not every behavior has to live inside an Entity. A rule that naturally involves multiple Entities or Value Objects without a single natural owner can belong to a Domain Service or Domain Policy.

For example, `ExchangeRatePolicy` can calculate converted amounts from `Money` and daily exchange rates. A Domain Service should still use domain terminology and remain independent of Spring, JPA, HTTP, or brokers.

### 3.3. Do Not Turn DTOs into Aggregates

DTOs serve communication; Aggregates protect invariants and have lifecycles. Adding methods to every DTO merely to avoid feeling "anemic" does not improve the domain model.

## 4. Trace Business Logic Before Changing Architecture

Before moving methods, know where current logic resides, where it is called from, and which rules are actually in force.

### 4.1. Start from a Specific Use Case

Pick a behavior with clear boundaries such as:

- Cancelling an order.
- Approving an expense.
- Renewing a subscription.
- Closing an account.
- Reserving or releasing inventory.

Do not start by refactoring the entire `OrderService` or `CustomerService`. A specific use case helps the team identify actors, input states, decisions, and outcomes.

### 4.2. Map Entry Points and Call Paths

Sketch the paths leading to the behavior:

```mermaid
flowchart TD
    API[REST Controller] --> APP[Application Service]
    JOB[Scheduled Job] --> APP
    MSG[Message Handler] --> APP
    ADMIN[Admin Command] --> APP
    APP --> RULE[Business Rules]
    RULE --> ENTITY[Mutable Entity / Aggregate]
    APP --> REPO[Repository]
    APP --> EXT[External Systems]
```

The goal of the diagram is to find all callers and decision points. If each entry point goes through a different service and mutates the Entity directly, record which policies are duplicated or skipped.

### 4.3. Build a Rule Inventory Table

Example for cancelling an Order:

| Rule | Where found | Related object | Confidence | Questions |
|---|---|---|---|---|
| Only placed orders can be cancelled | OrderService | Order | Confirmed | Are there admin exceptions? |
| Cancel only within 2 hours | Controller and Service | Order | Conflicting | Measured from placement or payment time? |
| Shipped orders cannot be cancelled | Event Handler | Order/Fulfillment | Observed | Does the return flow differ from cancellation? |
| Refund when already captured | Payment Service | Payment | Partially confirmed | Is refund synchronous or asynchronous? |

Do not jump to conclusions that all conditions belong to `Order`. Some conditions may belong to the Payment or Fulfillment Context and require coordination via contracts.

### 4.4. Record Source and Confidence Level

Distinguish:

- `CONFIRMED`: confirmed by a domain expert or policy owner.
- `OBSERVED`: seen in code, logs, or production data, though business correctness is unclear.
- `DISPUTED`: sources or stakeholders conflict.
- `UNKNOWN`: insufficient information.

Current code shows what the system does; it does not prove that is the right rule. Tickets, audit logs, and production data are observational evidence. Domain experts confirm business meaning.

### 4.5. Identify Invariants and State-Transition Conditions

For each Aggregate, ask:

- Which states are valid?
- Which actions are allowed from each state?
- Which fields must change together?
- What must always be true before and after an action?
- Who is authorized to perform the action?
- Does the rule depend on time, tenant, or a versioned policy?
- Are there side effects to emit after a successful state transition?

An invariant is what must hold within an Aggregate's consistency boundary. A workflow spanning multiple services is not automatically a single Aggregate's invariant.

## 5. Example: From Service-Centric to Behavior-Centric

### 5.1. Old Style: Service Decides and Mutates Data

Suppose a subscription management system has an Entity holding only data:

```java
public class Subscription {
    private UUID id;
    private String status;
    private Instant expiresAt;
    private Instant cancelledAt;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Instant getExpiresAt() { return expiresAt; }
    public void setExpiresAt(Instant expiresAt) { this.expiresAt = expiresAt; }
    public Instant getCancelledAt() { return cancelledAt; }
    public void setCancelledAt(Instant cancelledAt) { this.cancelledAt = cancelledAt; }
}
```

The Service contains all rules:

```java
@Service
public class SubscriptionService {
    private final SubscriptionRepository repository;
    private final Clock clock;

    public void cancel(UUID id) {
        Subscription subscription = repository.findById(id).orElseThrow();

        if (!"ACTIVE".equals(subscription.getStatus())) {
            throw new IllegalStateException("Subscription is not active");
        }

        Instant now = clock.instant();
        subscription.setStatus("CANCELLED");
        subscription.setCancelledAt(now);
        repository.save(subscription);
    }
}
```

If a batch job, admin API, and message handler also cancel subscriptions, each place may perform different checks and set different fields. The model does not prevent a `CANCELLED` status with an empty `cancelledAt`.

### 5.2. Identify Domain Concepts Before Moving Code

From the use case, we can identify:

- `SubscriptionId`: identity of the subscription.
- `SubscriptionStatus`: clear meaningful status.
- `SubscriptionPeriod`: validity period.
- `Cancellation`: cancellation decision and timestamp.
- `Subscription`: Aggregate Root managing the lifecycle.

Domain experts must confirm questions such as: can an expired subscription be cancelled? Does cancellation take effect immediately or at the end of the cycle? Is there a refund? How does suspension differ from cancellation? Do not infer these answers solely from field names or old `if` branches.

### 5.3. Move State Transitions into the Aggregate

```java
public enum SubscriptionStatus {
    ACTIVE, SUSPENDED, EXPIRED, CANCELLED
}

public final class Subscription {
    private final SubscriptionId id;
    private SubscriptionStatus status;
    private Instant expiresAt;
    private Instant cancelledAt;

    public Subscription(
        SubscriptionId id,
        SubscriptionStatus status,
        Instant expiresAt,
        Instant cancelledAt
    ) {
        this.id = Objects.requireNonNull(id);
        this.status = Objects.requireNonNull(status);
        this.expiresAt = Objects.requireNonNull(expiresAt);
        this.cancelledAt = cancelledAt;
        if (status == SubscriptionStatus.CANCELLED && cancelledAt == null) {
            throw new IllegalArgumentException("Cancelled subscription needs a timestamp");
        }
    }

    public void cancel(Instant now) {
        if (status != SubscriptionStatus.ACTIVE) {
            throw new SubscriptionCannotBeCancelled(status);
        }
        status = SubscriptionStatus.CANCELLED;
        cancelledAt = Objects.requireNonNull(now);
    }

    public SubscriptionId id() { return id; }
    public SubscriptionStatus status() { return status; }
    public Optional<Instant> cancelledAt() { return Optional.ofNullable(cancelledAt); }
}
```

The Aggregate controls the state transition and ensures related fields change together. `Clock` does not need to reside in the Aggregate; the Application Service reads the timestamp and passes it in so behavior can be tested deterministically. If the cancellation policy is more complex, the Aggregate can receive a decision calculated by a Domain Policy.

### 5.4. The Application Service Becomes an Orchestrator

```java
@Service
public class CancelSubscriptionService {
    private final SubscriptionRepository subscriptions;
    private final Clock clock;

    public CancelSubscriptionService(
        SubscriptionRepository subscriptions,
        Clock clock
    ) {
        this.subscriptions = subscriptions;
        this.clock = clock;
    }

    @Transactional
    public void cancel(SubscriptionId id) {
        Subscription subscription = subscriptions.findById(id)
            .orElseThrow(() -> new SubscriptionNotFound(id));

        subscription.cancel(clock.instant());
        subscriptions.save(subscription);
    }
}
```

Controllers, batch jobs, and message handlers can invoke the same use case or the same application command handler. There is no need to duplicate cancellation rules across adapters. The Application Service remains responsible for transactions and coordinating the Repository; the Aggregate decides whether the state transition is valid.

### 5.5. Side Effects Belong to the Orchestration Process

Cancelling a subscription may require stopping recurring billing, revoking access rights, and sending notifications. These operations may belong to other contexts or systems. Do not call every external system directly from the Aggregate.

The Aggregate can record a `SubscriptionCancelled` Domain Event. The application layer or outbox publisher processes the event after state is saved successfully. If steps require long-running consistency, use an appropriate workflow/Saga and define retry, idempotency, and compensation.

## 6. Place Behavior in the Right Tactical Building Block

### 6.1. Entity: Behavior Tied to Identity and Lifecycle

An Entity fits behavior that mutates the state of an object with identity:

- `Subscription.cancel()`.
- `Order.place()`.
- `Invoice.issue()`.
- `Account.block()`.

Behavior should live close to the state it protects. Callers request actions using business language rather than modifying state fields themselves.

### 6.2. Value Object: Rules Tied to Values

Some logic gets scattered because primitives are used in many places. For instance, each service independently checks negative amounts, currencies, rounding, or date ranges.

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.scale() > 2) {
            throw new IllegalArgumentException("Unsupported precision");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

A Value Object encapsulates value rules and equality. The example above only suits currency domains with fixed two-decimal precision; real domains may require currency-specific fraction digits and rounding policies. Do not copy the same check into multiple services.

### 6.3. Aggregate Root: Protecting Invariants Within a Consistency Boundary

If `Order` owns `OrderLine`, the root can ensure total price, quantities, and order status are updated consistently. Callers should not load a child from a Repository and modify it directly outside the root.

An Aggregate is not a huge object graph containing every related object. Keep Aggregates small enough for transaction and concurrency boundaries to be meaningful; reference other Aggregates by ID when appropriate.

### 6.4. Domain Service: Rules Without a Natural Entity Owner

For example, determining whether a transaction can be allocated across multiple accounts under a policy may involve several objects. `AllocationPolicy` can be a Domain Service if it is a domain rule and does not naturally belong to a specific Entity.

A Domain Service should be stateless, use domain naming, and not depend on frameworks. If the logic is simply calling an API, saving to a database, or sending an email, that is an application/infrastructure responsibility rather than a Domain Service.

### 6.5. Application Service: Orchestrate, Do Not Duplicate Rules

An Application Service typically does the following:

1. Receive command and validate data structure.
2. Identify actor/tenant and apply authorization boundaries.
3. Load Aggregates and required data.
4. Call Entity/Aggregate behavior or Domain Service.
5. Save changes and record events/outbox in the appropriate transaction.
6. Return results or coordinate next steps.

An Application Service should not know all details of rules like "change status from A to B if X, Y, Z"; it should invoke a named behavior with clear meaning.

## 7. Classify Logic Currently Living in Services

When reviewing a service method, separate code blocks by responsibility. One method may contain multiple types of logic.

| Logic type | Example | Typical appropriate home |
|---|---|---|
| Input structure validation | ID non-null, required fields present | API/Application boundary |
| Authorization | Does actor have access to tenant/resource | Security/Application boundary; domain policy if permission is a business rule |
| Intrinsic invariant | Shipped order cannot be cancelled | Aggregate/Entity |
| Value rule | Money can only be added in the same currency | Value Object |
| Multi-object policy | Allocation across multiple accounts | Domain Service/Policy |
| Use case orchestration | Load Order, call cancel, save | Application Service |
| Persistence | SQL, JPA mapping, queries | Repository Adapter |
| Integration | Send message, call Payment API | Application/Infrastructure Adapter |
| Presentation | Format dates, currency for UI | Presentation/Query layer |

### 7.1. Authorization Is Not Always an Aggregate Invariant

Checking whether a user has access to a tenant or resource usually belongs at the application/security boundary. However, a policy like "the creator of an expense cannot approve it themselves" is a business rule and needs protection in domain behavior or a Domain Policy.

Do not move every `if` into the Entity. Ask whether the condition describes system access permission or what is permitted in the business domain.

### 7.2. Validation Is Not Always Domain Behavior

Checking well-formed JSON or string length limits on a request is boundary validation. Checking that a contract can only be renewed while active is a domain rule. Both are important, but they have different owners.

### 7.3. Side Effects Do Not Automatically Become Domain Services

Calling email, HTTP, database, or message brokers are infrastructure side effects. The domain can declare that an event happened; the application layer decides how to notify or integrate.

## 8. Finding and Handling Duplicated Logic

### 8.1. Duplicated Code Is Not Necessarily a Duplicated Rule

Two contexts may both have a `calculateFee` method, yet one calculates shipping fees and the other calculates payment fees. Names and formulas may look similar while semantics, owners, timing, and rounding rules differ.

Do not merge logic just because code looks identical. Compare:

- Business language.
- Input data and units of measure.
- Timing of application.
- Versioning policy.
- Owner and reason to change.
- Consequences if one context changes the rule.

### 8.2. A Rule Duplicated Within the Same Context

If multiple services in the same Bounded Context apply the same invariant, find a model element or policy that owns the rule. You can start with a pure domain method or policy and then migrate callers one by one.

### 8.3. Different Rules Across Contexts

Keep them independent and communicate through contracts, Published Language, or an Anti-Corruption Layer. Do not create a `CommonDomainService` shared across multiple contexts if it forces models with different languages and lifecycles to follow a single definition.

### 8.4. Build a Decision Table Instead of a Confusing Chain of Ifs

For rules with many combinations, a decision table helps domain experts confirm:

| Status | Paid? | Within window? | Illustrative outcome |
|---|---|---|---|
| DRAFT | No | Yes | No cancellation needed; draft can be deleted |
| PLACED | No | Yes | Allow cancellation |
| PLACED | Yes | Yes | Cancel order and initiate refund |
| PLACED | Any | No | Reject or route to support workflow |
| SHIPPED | Any | Any | Follow return workflow |

These outcomes only illustrate discussion structure. Real policies must be confirmed per context and business regulation.

## 9. Incremental Migration Roadmap in a Running System

You do not need to rewrite the entire application. Pick a use case with suitable risk and scope, then transfer responsibilities step by step.

### 9.1. Step 1: Pick a Valuable Slice

Prioritize a behavior that:

- Currently has duplicated logic or bugs across different entry points.
- Has an identifiable domain expert/owner.
- Has tests or can have characterization tests added.
- Has a relatively clear Aggregate boundary.
- Can be deployed independently without immediate major schema changes.

Do not pick an overly broad service simply because it contains lots of code. Start from a specific rule or state transition.

### 9.2. Step 2: Protect Current Behavior

Write characterization tests for observed scenarios. Then classify each outcome as correct, bug, exception, or unclear. Tests recording old code do not automatically become the specification for the new model.

### 9.3. Step 3: Confirm Language and Rules

Discuss with domain experts, recording Given–When–Then, invariants, exceptions, and open questions. Name behaviors using the ubiquitous language inside the right Bounded Context.

### 9.4. Step 4: Create Domain Behavior and Keep the Old Adapter

Create methods on the Aggregate or Value Object. The legacy Application Service can delegate to the new method so existing APIs and callers do not all have to change at once.

Example:

```text
Before:
  Controller -> LegacyOrderService -> setStatus(...)
  BatchJob   -> SQL UPDATE orders SET status = ...

Transition:
  Controller -> CancelOrderUseCase -> Order.cancel(...)
  BatchJob   -> CancelOrderUseCase -> Order.cancel(...)

Target:
  all cancellation commands go through a single domain behavior
```

If a batch job is using direct SQL updates, migrate it to the command/use case or a processing path with the same invariants. A write path bypassing the Aggregate leaves the migration incomplete.

### 9.5. Step 5: Migrate Callers One by One

Move controllers, batch jobs, message handlers, and admin commands to the same application use case or domain behavior. Keep external contracts unchanged if there is no requirement to change the API.

### 9.6. Step 6: Remove Legacy Logic After Confirming Zero Callers Remain

Search references, routes, scheduled tasks, consumers, and operational scripts. Only delete legacy branches once you have proven no write path uses them and tests cover the target behavior.

### 9.7. Step 7: Monitor After Rollout

Track state transition error counts, conflicts, retries, invalid data, and discrepancies across entry points. If possible, log decision codes and correlation IDs; do not log unnecessary sensitive data.

## 10. Example of Refactoring a Use Case Commit by Commit

A reviewable sequence of changes might include:

| Commit | Change | Required evidence |
|---|---|---|
| 1 | Add characterization tests | Tests reproducing legacy cases |
| 2 | Add new domain types and behavior | Unit tests for invariants |
| 3 | Switch old service to call new behavior | Use case tests still pass |
| 4 | Migrate batch/message/admin callers | Test each entry point |
| 5 | Remove unused setters or SQL paths | Caller search and integration tests |
| 6 | Delete legacy code, update docs | Full test suite and rollout monitoring |

Keeping changes small makes it easier to pinpoint causes when tests fail and enables slice-level rollback. If schema changes are required, have a compatible migration plan and phased rollout.

## 11. Testing the New Model

### 11.1. Unit Tests for Aggregate Behavior

Tests focus on input state, action, and outcome:

```java
@Test
void activeSubscriptionCanBeCancelled() {
    Subscription subscription = activeSubscription();
    Instant now = Instant.parse("2026-11-18T04:00:00Z");

    subscription.cancel(now);

    assertEquals(SubscriptionStatus.CANCELLED, subscription.status());
    assertEquals(Optional.of(now), subscription.cancelledAt());
}

@Test
void suspendedSubscriptionCannotBeCancelledByThisOperation() {
    Subscription subscription = suspendedSubscription();

    assertThrows(
        SubscriptionCannotBeCancelled.class,
        () -> subscription.cancel(Instant.parse("2026-11-18T04:00:00Z"))
    );
}
```

Time is passed in instead of reading the system clock inside the Aggregate, keeping tests deterministic and making business timestamps explicit.

### 11.2. Testing the Application Service

Verify that the use case loads the right Aggregate, invokes behavior, saves, and publishes events according to contract. Mocking the Repository can be useful at this layer, but there is no need to mock the Aggregate itself.

### 11.3. Integration Tests for Repositories and Transactions

Verify mapping, optimistic locking, transaction rollback, outbox, and real queries. Aggregate unit tests cannot prove that a JPA adapter saves properly or that a batch job no longer updates SQL directly.

### 11.4. Test Invariants Across All Entry Points

If REST, batch, and message handlers can all cancel a subscription, have tests confirming they go through the same behavior and produce the same outcome. Tests do not need to repeat every rule; you can verify each adapter invokes the right use case and add integration scenarios.

### 11.5. Architectural Checks

Tools like ArchUnit or module boundary tests can prevent the domain package from depending on Spring/JPA and prevent controllers from accessing persistence entities directly. These are guardrails for dependency direction, not substitutes for reviewing model quality.

## 12. Migration Risks

### 12.1. Only Moving Code from Service to Entity

If a method is copied verbatim into the Entity while still depending on Repositories, HTTP clients, and static utilities, the model only moved code locations. Separate pure domain decisions from side effects and orchestration.

### 12.2. Creating an Overly Large Aggregate

Putting every related object into one Aggregate to "put all logic in the model" can cause long transactions, heavy data locking, and poor scalability. An Aggregate should only protect invariants that must be consistent together.

### 12.3. Creating a Domain Service for Every Method

If every legacy method becomes an `XxxDomainService`, the domain model remains fragmented. Domain Services are only appropriate when a rule has no natural owner in an Entity/Value Object.

### 12.4. Introducing Frameworks into the Domain Layer

Adding `@Service`, `@Transactional`, `JpaRepository`, or `ApplicationEventPublisher` to Entities can create new coupling. Keep the domain model independent; adapters and the application layer handle frameworks.

### 12.5. Forgetting Write Paths Outside the Main Application

SQL scripts, stored procedures, ETL jobs, admin tools, cron jobs, or legacy consumers may continue changing state without going through the Aggregate. Inventory all writers, not just REST endpoints.

### 12.6. Dual Writes During Transition

Do not let code update both the new model and legacy tables/logic without clear idempotent semantics and transactions. If synchronizing two models is required, use a controlled migration strategy such as outbox, CDC, or shadow reads; avoid two independent write sources.

### 12.7. Unintended Behavior Changes

Refactoring may inadvertently change rounding, timezones, check ordering, exceptions, audits, or events. Keep characterization tests and specification tests separate; every difference must be classified and approved.

## 13. Using Domain Events to Connect Behavior to the Rest of the System

After an Aggregate performs a valid state transition, a Domain Event describes what happened:

```java
public record SubscriptionCancelled(
    SubscriptionId subscriptionId,
    Instant occurredAt
) {}
```

An event is not a command telling another context to change. It is a fact that occurred inside the owning context. Consumers can stop billing, revoke access, or send notifications according to that context's policies.

To avoid losing events when the database commits but broker publishing fails, an outbox record can be saved within the same transaction. Consumers require idempotency because messages may be redelivered. If related steps are long-running and can partially fail, use a Saga/process manager with appropriate state and compensating actions.

Do not turn Domain Events into a way to call every other service from an Entity. The Aggregate only records the event; Application/Infrastructure coordinates publishing and handling.

## 14. Criteria to Evaluate Migration Effectiveness

Do not judge by the number of methods moved out of Services or the number of new classes created. Look at changeability and consistency:

- Each state transition has a clear domain behavior and owner.
- Entry points use the same rules instead of mutating fields themselves.
- Invariants are protected when creating and modifying Aggregates.
- The domain model can be tested without booting Spring or a database.
- Application Services clearly express use cases and orchestration.
- Repositories only load/save Aggregates and do not become policy containers.
- Rules of different Bounded Contexts preserve their own distinct meanings.
- Side effects have clear retry, idempotency, and failure handling.
- Policy changes can be traced to corresponding tests, model elements, and owners.

A good model helps readers understand rules through object names and behaviors while reducing the chance of callers accidentally bypassing invariants.

## 15. Identification and Migration Process

```mermaid
flowchart TD
    A[Pick a specific use case] --> B[List all entry points and writers]
    B --> C[Trace call paths and decision logic]
    C --> D[Classify orchestration, validation, rules, persistence, side effects]
    D --> E[Cross-check examples with domain experts]
    E --> F[Define Bounded Context, Aggregate, and invariants]
    F --> G[Write characterization and specification tests]
    G --> H[Move behavior into Entity, Value Object, or Domain Service]
    H --> I[Route callers through Application Service]
    I --> J[Verify all write paths and roll out]
    J --> K[Remove replaced legacy logic]
```

Execution steps:

1. Pick one use case and one Bounded Context.
2. List controllers, jobs, listeners, batches, and scripts that can mutate data.
3. Trace where conditions are checked and where state is modified.
4. Classify logic by responsibility; do not dump everything into the domain.
5. Confirm business examples, terms, invariants, and exceptions.
6. Identify the Entity, Value Object, Aggregate Root, or Domain Service owning the behavior.
7. Write characterization tests for observed behavior and specification tests for target behavior.
8. Add domain behavior, keeping the Application Service as orchestration.
9. Migrate each caller to the new use case and verify transactions/integrations.
10. Remove old write paths after proving no callers remain.
11. Monitor production and update model documentation.

## 16. Checklist

When evaluating a model and planning migration, verify:

- [ ] Entities have clear identity and lifecycles.
- [ ] Key state transitions have named domain behaviors.
- [ ] Callers do not need to modify multiple fields themselves to complete an action.
- [ ] Invariants are protected at the Aggregate Root.
- [ ] Value Objects hold rules tied to values.
- [ ] Domain Services only contain rules with no natural Entity owner.
- [ ] Application Services focus on use case orchestration.
- [ ] Boundary validation is distinguished from business rules.
- [ ] Technical authorization is distinguished from business policies.
- [ ] Controllers, jobs, consumers, batches, and direct database writers are inventoried.
- [ ] Duplicated logic is confirmed to share semantics before merging.
- [ ] Rules from different Bounded Contexts are not forced to be shared.
- [ ] Appropriate characterization tests and specification tests exist.
- [ ] Tests exist for all critical state transitions and invariants.
- [ ] Transaction and concurrency boundaries are defined.
- [ ] Domain Events and side effects are handled outside Aggregates.
- [ ] Plans exist for rollout, rollback, and removing legacy code.
- [ ] Data errors and state transitions are monitored after rollout.

## 17. Self-Check Questions

1. How does an Anemic Domain Model differ from a DTO or projection?
2. Why are many getters/setters insufficient to conclude a model is anemic?
3. What signs indicate rules are scattered in the service layer?
4. What does an Application Service still need to do in DDD?
5. When should a rule belong to an Entity/Aggregate versus a Domain Service?
6. Why should you not move every `if` condition from a Service into an Entity?
7. How do you distinguish observed behavior from confirmed business policy?
8. Why must batch jobs and direct database writers be inventoried during migration?
9. Where should Domain Events be emitted and handled?
10. What criteria show that refactoring has genuinely reduced scattered logic?

**Suggested Answers:**

- Question 1: DTOs/projections serve data transport or reading and are not responsible for protecting invariants. An Anemic Domain Model is a domain model where key business behaviors are placed outside in services.
- Question 2: Getters/setters may be needed for serialization or persistence. Check whether callers must make decisions and mutate state themselves.
- Question 3: Multiple services repeating the same conditions, multiple places directly setting status, or the same action yielding different results across REST/job/message handlers.
- Question 4: Receive commands, establish boundaries, load Aggregates, invoke domain behavior, save, manage transactions, and coordinate integrations.
- Question 5: Entities/Aggregates own behavior tied to their identity and invariants; Domain Services handle rules with domain meaning that do not naturally belong to a single Entity/Value Object.
- Question 6: Because some conditions are input validation, authorization, orchestration, or another context's policy. Misplacing them creates coupling and bloated Aggregates.
- Question 7: Use code/logs as observed evidence, then confirm with domain experts/owners; label as confirmed, disputed, or unknown.
- Question 8: Those paths can change state outside the Aggregate, causing invariants to be bypassed even if the REST path was refactored.
- Question 9: The Aggregate records Domain Events when behavior is valid; application/infrastructure saves to outbox and publishes/dispatches after commit.
- Question 10: Clear domain behavior ownership, all entry points going through the same rules, tested invariants, and no old write paths bypassing the model.

## Conclusion

An anemic model appears when Entities primarily hold data while business decisions and state transitions are scattered across Services or multiple entry points. The solution is not moving every method into Entities, but finding the right Bounded Context, confirming rules, separating invariants from orchestration, and placing behavior into the appropriate Entity, Value Object, Aggregate, or Domain Service. Application Services still orchestrate use cases, Repositories still handle persistence, and Domain Events connect contexts after behavior has occurred. Migrating slice by slice with characterization tests, specification tests, and verification of all write paths reduces duplicated logic while preserving confirmed behavior.
