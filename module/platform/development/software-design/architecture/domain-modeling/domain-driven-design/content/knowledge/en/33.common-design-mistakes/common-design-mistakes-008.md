# Adopting Microservices, CQRS, and Event Sourcing Without a Genuine Need

In Domain-Driven Design, microservices, CQRS, and Event Sourcing are architectural choices that solve different problems. They are neither indicators of a "mature" system nor mandatory parts of DDD. A common mistake is choosing all three from the outset simply because they appear together in many reference architectures, then trying to invent problems to justify those choices.

A system should start from business understanding: which domain is critical, which boundaries carry meaning, which rules must be protected, which team owns which decisions, and what limits the system is actually facing. Only then should you choose the degree of distribution, how reads and writes are handled, and how history is stored to match observed needs.

DDD provides the language and mindset to discover domain boundaries. Microservices are one way to deploy those boundaries as independently deployable processes. CQRS separates command and query models or paths when those two needs genuinely differ. Event Sourcing stores state as a sequence of business events instead of only storing current state. These three decisions can be combined, yet each carries its own cost.

## 1. The Mistake Begins When the Solution Precedes the Problem

Consider two ways to start a project.

**Approach one:**

> "We will use microservices, Kafka, CQRS, and Event Sourcing so we have a modern architecture."

The team then creates multiple services, multiple topics, multiple databases, and multiple data transformation layers. When a simple business rule arises—such as "an order cannot be cancelled after delivery"—enforcing it ends up requiring queries or messages across multiple components.

**Approach two:**

> "What states does an order have? Who is permitted to transition states? Which rules must hold at decision time? Do read and write volumes differ substantially? Do we need the entire change history as events?"

The second set of questions identifies needs before picking technology. If an order module can process hundreds or thousands of transactions per second on a standard relational database, adding network hops, brokers, and multiple databases may not deliver commensurate value.

## 2. These Three Concepts Solve Three Different Kinds of Problems

| Choice | Primary Problem It Can Solve | Price to Pay |
| --- | --- | --- |
| Microservices | Need to deploy, scale, own, or isolate bounded contexts independently | Network calls, data distribution, observability, deployment, and operations |
| CQRS | Command-handling model and read needs have substantially different characteristics | Two models, data synchronization, eventual consistency, and extra data paths |
| Event Sourcing | Need event history as the source of truth for rebuilding state, auditing, or replay | Event schema design, versioning, replay, migration, and more complex debugging |

There is no mandatory rule that using DDD requires microservices, using microservices requires CQRS, or using CQRS requires Event Sourcing.

A bounded context can live inside a modular monolith. A module can use separate command handlers and query handlers while still sharing one database. A domain can emit domain events for integration while still persisting current state in regular tables. All of these choices remain completely aligned with DDD thinking.

## 3. DDD Helps Find Boundaries Before Choosing Deployment

In DDD, a bounded context is the semantic boundary of a model. Within one context, a term should have a consistent meaning. Between two contexts, the same word can mean different things.

For example, in a commerce system:

- **Order** in Sales may be the customer's purchase commitment.
- **Order** in Fulfillment may be work requiring packing and delivery.
- **Order** in Accounting may be the basis for revenue recognition.

If we create three microservices solely because there are three names called "Order", we have confused language boundaries with deployment boundaries. First identify which decisions each context owns and what information it exchanges with other contexts.

A helpful check is drawing the model first:

```mermaid
flowchart LR
    Customer[Customer] --> Sales[Sales Context]
    Sales --> Fulfillment[Fulfillment Context]
    Sales --> Accounting[Accounting Context]
    Fulfillment --> Shipping[Shipping Context]
```

This diagram does not say each context must be a service. It only clarifies business boundaries. After understanding boundaries, the team evaluates whether operational reasons justify splitting them into independent processes.

## 4. When Do Microservices Truly Have a Reason?

Microservices are worth considering once business boundaries are sufficiently clear and there is a genuine need for independent deployment or operations. Strong signals include:

1. One bounded context must scale very differently from the remaining contexts.
2. One context needs its own deployment cadence due to frequent changes or a distinct lifecycle.
3. A team has clear ownership and the capability to operate its own service.
4. One context needs reliability or load isolation.
5. Storage technology or runtime fits one context yet does not fit the whole system.
6. Coordination costs inside a single codebase or deployment have become a bottleneck with concrete evidence.

Importantly, "having multiple teams" or "wanting to scale" is not enough. If multiple teams edit one shared domain model and must deploy together, splitting services may merely shift coupling from code into APIs, events, and release workflows.

## 5. When Microservices Do Not Yet Bring Benefits

A small application with a handful of business rules, a small team, and modest scaling needs usually benefits more from a modular monolith. Modules can still have:

- their own domain models;
- their own application services;
- their own repositories;
- their own domain events;
- explicit dependency rules;
- tests scoped per bounded context.

Module boundaries can live inside the same process:

```text
application
├── sales
│   ├── domain
│   ├── application
│   └── infrastructure
├── fulfillment
│   ├── domain
│   ├── application
│   └── infrastructure
└── accounting
    ├── domain
    ├── application
    └── infrastructure
```

This architecture lets the team learn the model and dependencies before paying the price of distribution. If a module later needs to become a service, the boundaries are already defined.

## 6. Microservices Turn Coupling Into Distributed Coupling

In a monolith, a call between two modules can be a function call. In microservices, that same relationship can become:

```text
Service A
   |
   | HTTP/gRPC
   v
Service B
   |
   | database
   v
State B
```

Every network call can fail. Timeouts, retries, duplicate requests, API versioning, authentication, tracing, and circuit breakers become part of the problem.

If a simple use case must call five services in sequence, the complexity sits not in the domain model, but in distributed coordination. The team needs a sufficiently strong business or operational reason to accept that cost.

## 7. CQRS Means More Than Naming Two Classes Command and Query

CQRS, at its core, separates the responsibility of changing state from the responsibility of reading state. There are multiple levels of adoption:

| Level | Approach | Cost |
| --- | --- | --- |
| Light | Separate command handlers and query handlers within the same module | Low |
| Medium | Read model differs from domain model, still sharing a database | Moderate |
| Strong | Dedicated read model, dedicated synchronization pipeline | High |
| Distributed | Independent write service and read service | Very high |

CQRS does not require message brokers, microservices, or Event Sourcing. If simple queries can read directly from the database without distorting the domain model, there is no reason to stand up a separate read database.

## 8. When Is CQRS Genuinely Useful?

CQRS pays off when the write model must protect rules and invariants, while the read model requires a completely different data shape.

Examples:

- order writes need an `Order` aggregate to protect state;
- admin dashboards need aggregated views by customer, region, product, and date;
- reports need to join across multiple data sources;
- read traffic exceeds write traffic by orders of magnitude;
- read models need optimization for a specific user experience.

Then you can use:

```text
Command --> Domain Model --> Write Store
                         |
                         +--> Event --> Read Model
                                      |
                                      v
                                   Query
```

However, if the application is mostly simple CRUD where the same schema satisfies both reads and writes, full-blown CQRS may only add boilerplate and data synchronization overhead.

## 9. Event Sourcing Solves History Storage, Not the Desire to "Use Events"

Event-driven architecture and Event Sourcing are frequently conflated.

In a conventional model, the system might store:

```text
Order
status = PAID
total = 1200000
```

Then emit a domain event:

```text
OrderPaid
```

This event announces a fact that occurred. It is not necessarily the sole source of truth.

With Event Sourcing, state is reconstructed from a sequence of events:

```text
OrderCreated
ItemAdded
PaymentAuthorized
OrderPaid

Current state = fold(events)
```

Without a need for event-level auditing, replay, temporal reasoning, or reconstructing state from history, Event Sourcing can become an unnecessary burden.

## 10. Event Sourcing Carries a Long-Term Data Contract

Once stored long-term, an event becomes historical data. When schemas change, the team must address:

- event versioning;
- upcasting;
- compatibility;
- replay;
- migration;
- idempotency;
- ordering;
- snapshots;
- retention.

Event example:

```json
{
  "type": "OrderPaid",
  "version": 2,
  "orderId": "O-123",
  "amount": 1200000,
  "currency": "VND",
  "paidAt": "2026-11-18T09:30:00Z"
}
```

If `amount` later needs a different monetary structure, schema evolution is not as simple as altering a table column. Old events still exist and must remain readable by new code.

This is a long-term data commitment. Do not introduce Event Sourcing merely because you want an "audit log".

## 11. An Audit Log Is Not the Same as Event Sourcing

There are multiple ways to satisfy auditing requirements:

| Need | Potentially Sufficient Solution |
| --- | --- |
| Knowing who edited which field | Audit table |
| Knowing state history | History table |
| Recording key business actions | Domain/integration events |
| Rebuilding aggregates from every change | Event Sourcing |
| Analyzing behavior over time | Event log or analytics pipeline |

If the requirement is merely "when a product price changes, record who changed it and what the old price was", an audit table is usually far easier to operate than Event Sourcing.

## 12. A Bigger Mistake: Combining All Three from Day One

A stack might look like this:

```mermaid
flowchart LR
    Client --> API
    API --> CommandService
    CommandService --> Aggregate
    Aggregate --> EventStore
    EventStore --> Broker
    Broker --> ReadModelA
    Broker --> ReadModelB
    Broker --> IntegrationService
    ReadModelA --> QueryAPI
    ReadModelB --> Reporting
```

This is a valid architecture in certain systems. Yet it introduces many moving parts to operate: APIs, services, aggregates, event stores, brokers, consumers, read models, and retry/replay strategies. If the domain lacks corresponding needs, the team pays upfront for problems that have not occurred.

A practical rule is that every new layer of complexity must have a concrete problem behind it:

```text
Observed problem
        |
        v
Required outcome
        |
        v
Architectural decision
        |
        v
Post-deployment evidence
```

If you cannot point to "which problem" and "what evidence", the decision warrants reconsideration.

## 13. Example: A Simple Ticketing System

Suppose a system has:

- 5,000 orders/day;
- 20,000 reads/day;
- a 6-person team;
- one relational database;
- consistency requirements when reserving seats;
- simple auditing for staff actions.

A modular monolith architecture may suffice:

```text
Ticketing
├── Reservation
├── Payment
├── Customer
└── Reporting
        |
        v
   PostgreSQL
```

The `Reservation` aggregate protects the invariant "a seat cannot be held by two active reservations simultaneously". Database transactions protect write operations. An audit table records who performed changes.

Turning the four modules into four microservices and adding CQRS and Event Sourcing does not make the invariant stronger by itself. It only changes how the system must coordinate to protect that invariant.

## 14. Start with Invariants Instead of Technology

DDD focuses on business rules. Write down invariants first:

```text
Invariant:
A seat can have at most one ACTIVE reservation
at any given point during sales.
```

Then ask:

1. Which aggregate owns the invariant?
2. Where does the transaction boundary lie?
3. Which context holds responsibility?
4. Is immediate consistency required?
5. Must the entire event history be persisted?
6. Must writes scale independently?

If the answers to the latter questions are "no", a simpler design can already meet the need.

## 15. Separate Bounded Contexts First, Separate Processes Later

A safer evolutionary path is:

```text
Phase 1
Modular monolith
        |
        v
Phase 2
Modules with clear boundaries
        |
        v
Phase 3
Observe load, ownership, failures
        |
        v
Phase 4
Extract contexts needing independence
```

This lets the team verify that boundaries make sense before putting a network across them.

A well-designed module minimizes direct dependencies on another module's internal model. Communicating via interfaces, commands, or events makes extracting later far less painful.

## 16. Domain Events Do Not Mandate a Message Broker

Inside a monolith, domain events can be handled in the same transaction or placed in an outbox:

```text
Aggregate
   |
   +--> State change
   |
   +--> Domain event
             |
             v
          Outbox
             |
             v
          Publisher
```

If the system needs to integrate with other contexts, an outbox helps ensure events are dispatched after the business transaction commits. Yet having domain events still does not mean the entire system must become Event Sourced.

## 17. Distinguishing Domain Events from Integration Events

**Domain events** express a meaningful fact inside a domain model:

```text
OrderPaid
PaymentFailed
ReservationExpired
```

**Integration events** are contracts for other contexts or external systems to consume:

```text
OrderPaidForFulfillment
CustomerPaymentConfirmed
```

A domain event can be translated into an integration event. Do not let one bounded context's internal model become an implicit API for all other contexts.

## 18. Eventual Consistency Must Be a Business Decision

CQRS and event-driven architectures often lead to eventual consistency. That means read models or other contexts can observe stale state for a period of time.

Before choosing this model, ask:

> During the window when data is unsynchronized, what can users tolerate?

Examples:

- revenue reports lagging by a few seconds may be acceptable;
- product view counts lagging by a few seconds may be acceptable;
- account balances may not be acceptable;
- two people reserving the same seat may not be acceptable.

Do not choose eventual consistency merely because it is convenient for the architecture. It must align with business rules.

## 19. Microservices Do Not Automatically Solve Ownership

Splitting services without clear ownership produces a distributed monolith. Common signs:

- every service depends on others to finish a single request;
- every API change requires approval from multiple teams;
- one release requires deploying multiple services simultaneously;
- one database is written to directly by multiple services;
- a failure in one service cascades across the entire system.

Deployment boundaries exist, yet ownership boundaries do not.

A service should have one team clearly accountable for its model, API, operations, and quality.

## 20. A Shared Database Can Undermine Boundaries

Suppose there are three services:

```text
Sales ------\
Fulfillment ---> Shared Database
Accounting --/
```

If all three services write directly to the same `orders` table, each service effectively depends on another context's internal schema. You end up with a distributed monolith carrying both network calls and a shared database.

If microservices are needed, data ownership must be considered alongside business ownership. Other contexts can receive information via APIs or events rather than reading internal tables.

## 21. Do Not Use CQRS to Mask a Weak Domain Model

If the domain model consists solely of CRUD entities:

```java
order.setStatus("PAID");
order.setTotal(total);
repository.save(order);
```

adding `CommandHandler`, `QueryHandler`, `EventBus`, and `ReadModel` does not automatically improve the domain model.

If the business rule is:

```java
public void markPaid(Payment payment) {
    if (status != OrderStatus.AWAITING_PAYMENT) {
        throw new IllegalStateException("Order cannot be paid");
    }
    if (!payment.matches(total)) {
        throw new IllegalArgumentException("Payment amount is invalid");
    }
    status = OrderStatus.PAID;
}
```

then the value comes from placing invariants inside the proper model. CQRS is merely an option for organizing command/query paths once read and write needs are understood.

## 22. Do Not Use Event Sourcing Just to Build an Audit Trail at Any Cost

If the requirement is:

```text
09:10 - Alice changed status from PENDING -> APPROVED
09:15 - Bob changed status from APPROVED -> CANCELLED
```

we can store history:

| Timestamp | Actor | Before | After |
| --- | --- | --- | --- |
| 09:10 | Alice | PENDING | APPROVED |
| 09:15 | Bob | APPROVED | CANCELLED |

Event Sourcing should only be chosen when event history is a central part of how the domain is modeled and the system genuinely needs the ability to rebuild state from that history.

## 23. A Sound Architectural Decision States Applicability Conditions Clearly

Instead of writing:

> "The system uses microservices because they scale easily."

write:

> "Fulfillment needs independent scaling because packing traffic surges sharply during promotions, whereas Sales does not grow proportionally. This context has dedicated ownership and can communicate via integration events."

Or:

> "We are not splitting services yet because current traffic creates no independent scaling need and the operations team is small. Boundaries remain enforced at module level so extraction stays feasible later."

Conditional decisions tell the team when architecture needs to change.

## 24. ADR Template for Adopting or Deferring Technology

You can record a short Architecture Decision Record:

```markdown
# ADR: Deferring Extraction of Order Into a Microservice

## Context
- 2 teams jointly develop the system.
- Current traffic does not require independent scaling.
- Order and Payment have related transaction boundaries.

## Decision
Keep Order and Payment inside a modular monolith.
Boundaries between the two modules are enforced via interfaces.

## Consequences
- Simpler operations.
- Local transactions available.
- No independent deployment yet.

## Revisit when
- Order requires independent scaling.
- Ownership splits into separate teams.
- Deployment coupling becomes a measurable bottleneck.
```

An ADR is not a permanent vow. It is evidence of the rationale behind a decision at a point in time.

## 25. Practical Decision Matrix

| Question | If "Yes" | If "No" |
| --- | --- | --- |
| Need to deploy context independently? | Consider microservice | Keep module |
| Need to scale writes independently? | Consider process split | Shared process may suffice |
| Read model differs sharply from write model? | Consider CQRS | Can use existing model |
| Read/write load ratios differ drastically? | CQRS may help | Avoid extra read pipelines |
| Need to rebuild state from event history? | Consider Event Sourcing | Standard state store may suffice |
| Audit only needs who and when? | History/audit table usually suffices | Not applicable |
| Contexts accept eventual consistency? | Async integration possible | Keep consistency local |
| Clear team ownership exists? | Microservices easier to operate | Module boundaries usually safer |

This matrix does not replace domain analysis. It merely helps avoid trend-driven architectural choices.

## 26. Red Flag: Everything Becomes an Event

A system might emit an event for every setter:

```text
CustomerNameChanged
CustomerPhoneChanged
CustomerAddressChanged
CustomerStatusChanged
CustomerNoteChanged
```

Event volume rises rapidly without a corresponding rise in business value. An event should matter to consumers because it describes a meaningful fact or decision.

Especially with Event Sourcing, event schemas become part of history. Overly granular events raise maintenance costs over time.

## 27. Red Flag: Every Service Has Its Own Database Yet Calls Others in a Chain

A request:

```text
API
 -> Customer Service
 -> Order Service
 -> Pricing Service
 -> Inventory Service
 -> Payment Service
 -> Shipping Service
```

can become a hidden distributed transaction. If just one service times out, the whole use case can fail or require retries.

Check which consistency the use case genuinely needs. If multiple decisions must happen in one transaction, boundaries may have been split prematurely.

## 28. Red Flag: CQRS Where the Read Model Always Mirrors the Write Model

If the read model is merely a copy of the write table:

```text
Write Order
      |
      v
Read Order
```

and queries have no differing requirements, the sync pipeline only adds moving parts. CQRS earns its keep when read models are optimized for distinct query needs.

A good read model typically answers a specific question:

> "Which pending orders belong to VIP customers in the Southern region?"

rather than blindly copying entire entities.

## 29. Red Flag: Event Sourcing Where Nobody Replays Events

If the team has no use case needing to:

- rebuild aggregates;
- audit by fact sequences;
- analyze point-in-time state;
- fix projections via replay;
- recover state from history;

revisit the reason for Event Sourcing. An event store should not exist merely because "we might need it later".

## 30. Red Flag: Reference Architectures Copied Wholesale

A template might contain:

```text
DDD
+ Microservices
+ CQRS
+ Event Sourcing
+ Kafka
+ Kubernetes
+ API Gateway
```

Yet this is a stack of technologies, not a domain model. A domain may need some, all, or none of them.

DDD starts from business language and models. Architecture should follow discovered needs.

## 31. Process for Choosing Complexity Level

You can use a seven-step process:

1. **Describe use cases.** Who does what and what outcome must be achieved?
2. **Identify invariants.** Which rules must always hold?
3. **Find bounded contexts.** Which context owns each decision?
4. **Evaluate consistency.** Which decisions need immediate transactions?
5. **Evaluate load.** Do reads and writes need separate scaling?
6. **Evaluate history.** Is event history needed as the source of truth?
7. **Evaluate ownership.** Does a team have capacity to operate an independent boundary?

Then choose the smallest solution meeting current requirements. As requirements change, architectural decisions can evolve accordingly.

## 32. Example: Evolving from Simple to Complex

Suppose a commerce system grows over time.

**Phase 1:**

```text
Modular Monolith
    |
    +-- Sales
    +-- Fulfillment
    +-- Payment
    |
    +-- Relational DB
```

**Phase 2:** Fulfillment needs a dedicated read model for dashboards:

```text
Fulfillment Module
   |
   +--> Write Model
   |
   +--> Domain Event
          |
          v
      Read Model
```

Only now does module-level CQRS make an appearance.

**Phase 3:** Fulfillment load surges and gains a dedicated owning team:

```text
Sales Module  <--> Integration Events <--> Fulfillment Service
```

Now a microservice has a clearer rationale.

**Phase 4:** Fulfillment needs state-history reconstruction for dispute resolution and complex business auditing:

```text
Command
   |
   v
Aggregate
   |
   v
Event Store
   |
   +--> Projection
   +--> Audit
   +--> Replay
```

Event Sourcing can now become an evidence-backed decision.

## 33. When Should You Stop at a Modular Monolith?

There is no mandatory technical milestone requiring a move to microservices. You can remain on a modular monolith when:

- deployments still meet needs;
- teams own modules effectively;
- database transactions satisfy invariants;
- scaling the overall application suffices;
- inter-module coupling stays controlled;
- operational simplicity delivers practical value.

A well-designed modular monolith can serve as a long-term architecture. "Splitting services" is not an end in itself.

## 34. Exercise: Detecting Imaginary Needs

Assume a booking system with 10,000 users and 1,000 bookings/day. The team proposes:

> "Use microservices + CQRS + Event Sourcing from the start so it's easy to scale."

Answer:

1. Which bounded contexts have been identified?
2. Which invariants need protection?
3. Which use cases need transactions?
4. Which traffic genuinely needs independent scaling?
5. Which queries have a different shape from the write model?
6. Are there replay or temporal audit requirements?
7. Who owns each context?
8. If one service stops responding temporarily, can the business continue?
9. Is eventual consistency acceptable?
10. Can current needs be met with a modular monolith?

If these questions cannot yet be answered, choosing all three technologies is still ahead of domain understanding.

## 35. Review Checklist Before Adding Microservices, CQRS, or Event Sourcing

- [ ] A concrete problem has been observed and measured.
- [ ] Bounded contexts and ownership are defined.
- [ ] Critical invariants are identified.
- [ ] Required transaction boundaries are known.
- [ ] Network costs and eventual consistency have been evaluated.
- [ ] Independent scaling need is established if choosing microservices.
- [ ] Distinct read/write needs are established if choosing CQRS.
- [ ] History/replay needs are established if choosing Event Sourcing.
- [ ] Versioning and operations plans exist if persisting events long-term.
- [ ] An accountable operations team is identified.
- [ ] Decision records and revisit conditions are documented.

If most checkboxes remain unanswered, continue exploring the domain before adding complexity.

## 36. Conclusion

DDD does not require a system to be distributed. DDD helps teams understand the domain, find bounded contexts, and place invariants in the right spots. From there, microservices, CQRS, and Event Sourcing become options to consider based on real needs.

Microservices fit when independent deployment, operations, or scaling boundaries are needed. CQRS fits when read and write responsibilities have substantially different characteristics. Event Sourcing fits when event history is an essential part of the domain and state reconstruction delivers real value.

A good architecture can start very simple and evolve as evidence emerges. What should remain constant is asking the right questions: what is the domain asking for, which rules must be protected, which context owns the decision, and what operational costs is the team willing to bear? When those answers change, the architecture has solid grounds to change with them.
