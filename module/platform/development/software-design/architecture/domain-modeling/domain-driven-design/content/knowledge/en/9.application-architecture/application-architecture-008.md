# Choosing Just-Enough Architecture Instead of Applying Every Pattern at Once

Domain-Driven Design (DDD) helps development teams understand the business domain, identify Bounded Contexts, and build models reflecting important rules. Application architecture determines how source code is organized, dependency boundaries, communication between parts, and how the system is deployed and operated.

Many architectural patterns are useful, such as Layered Architecture, Hexagonal Architecture, Modular Monolith, Microservices, CQRS, and Event-Driven Architecture. However, they solve problems at different levels. Applying all of them simultaneously can introduce intermediate layers, protocols, databases, and operational overhead that the business does not yet need.

A practical principle is to **choose architecture based on the problem to solve, existing constraints, and key quality attributes**. Start with a simple structure capable of protecting the domain model; add architectural patterns only when evidence shows the current structure cannot meet requirements.

## 1. What Must Application Architecture Serve?

Application architecture is the set of structural decisions having long-term impact on how software is developed and operated. It includes how responsibilities are divided, dependency directions, how components communicate, where data is managed, and how the system is packaged and deployed.

In a DDD system, architecture should help:

- Keep critical business rules easy to find, understand, and test.
- Protect each Bounded Context's model from frequently changing technical details.
- Clarify data ownership and responsibilities across contexts.
- Allow changing one part of the system with a controllable blast radius.
- Meet performance, reliability, security, scalability, and operability requirements.
- Support the team in developing, deploying, and handling incidents within its real capabilities.

A good architecture does not necessarily have many services, many layers, or many technologies. It fits the scale of the problem and enables the organization to change software at an acceptable cost.

### 1.1. Distinguishing Business Architecture from Deployment Architecture

DDD speaks of domains, subdomains, and Bounded Contexts to describe how business responsibilities are understood and divided. Application architecture makes decisions about how to realize those boundaries.

For example:

- **Bounded Context:** Ordering is responsible for orders and order confirmation rules.
- **Module:** Ordering source code can be organized as a separate module within the application.
- **Process or service:** the module can run in the same process as other modules or be deployed as an independent service.
- **Database:** the module can own its own schema within a shared database, or have its own database depending on requirements.

There is no mandatory one-to-one mapping among Bounded Context, module, service, and database. Separating Bounded Contexts is a decision about models and language; splitting services is a deployment decision that adds communication, operational, and distributed data management costs.

### 1.2. Do Not Choose Architecture Just Because a Technology Is Popular

A technology or architectural pattern may fit one organization very well yet be unnecessary for another. Before choosing, express the problem in concrete terms:

- Pricing policies change frequently, yet every edit affects many unrelated parts.
- Reporting requires querying large datasets and is slowing down order transactions.
- Teams need to deploy independently, yet currently must release the entire system together.
- An external provider changes its schema, impacting the internal model.
- Sending emails may be slow or retried without blocking the customer's request.

Concrete problems help select the right solution. Saying "we need microservices" or "we must use CQRS" is not yet a problem statement.

## 2. Identifying Constraints and Quality Attributes

Before comparing architectural patterns, identify what the system must do well and which limits the team cannot ignore.

### 2.1. Common Quality Attributes

| Attribute | Question to Answer | Requirement Example |
|---|---|---|
| Maintainability | Can rules be understood and changed with small blast radius? | Changing the refund policy does not break customer reports |
| Modifiability | Can one part change without modifying many others? | Promotion rules can be adjusted independently |
| Performance | What response time and throughput must be met? | 95% of order lookup requests respond within 300 ms under expected load |
| Scalability | Which parts need increased capacity as load grows? | Search needs to scale with read traffic |
| Availability | How much downtime can the system tolerate? | Ordering service must meet committed availability targets |
| Reliability | How do we avoid lost, duplicate, or corrupted transactions? | A duplicate payment request does not create two postings |
| Security | Who is permitted to view or modify data? | Only authorized staff may approve refunds |
| Testability | Can rules be verified without standing up the whole infrastructure? | Fee calculation rules are tested independently |
| Operability | Can the team deploy, observe, and recover from incidents? | Suitable logs, metrics, traces, and recovery procedures exist |

Do not mark every attribute as "critical". Select a few with the greatest impact, describe concrete scenarios, and establish acceptable thresholds.

### 2.2. Writing Quality Scenarios

A quality scenario should include:

1. **Stimulus source:** which user, external system, or event triggers the situation.
2. **Environment/Condition:** load, system state, data volume, or circumstances when it happens.
3. **Desired response:** what the system must do.
4. **Response measure:** timing, success rate, data loss bounds, or other metrics.

Example:

> When customers send order confirmation requests during peak hours at 1,000 requests per second, the system must return an acceptance response within 500 ms at the 95th percentile and not confirm the same order twice due to retried requests.

This scenario helps the team evaluate whether to optimize synchronous flows, idempotency mechanisms, storage, or scalability. It is far more useful than saying "the system must be fast and handle high load".

### 2.3. Recording Practical Constraints

Constraints may include:

- Team capabilities and experience.
- Budget, deadlines, and risk tolerance.
- Legacy systems and partner contracts.
- Legal regulations, data retention, and auditing requirements.
- Available infrastructure, deployment platforms, and operational tooling.
- Team topology and product ownership.
- Required degree of independence between teams.

An architecture must be operable within the current organization. A microservices system requires teams capable of managing multiple services, distributed observability, automated deployments, securing inter-service communication, and handling network failures. If the organization lacks those capabilities yet, switching costs may exceed benefits.

## 3. Architectural Patterns Solve Different Problems

The patterns below are not mutually exclusive options. They act along different dimensions: organizing code dependencies, protecting the domain, splitting deployment units, read/write modeling, and communication styles.

### 3.1. Layered Architecture

Layered Architecture divides an application into responsibility layers. A common structure:

- **Presentation:** receives requests, validates input at the interface level, and returns responses.
- **Application:** orchestrates use cases, manages workflow, and invokes needed components.
- **Domain:** holds the domain model, rules, invariants, and business behavior.
- **Infrastructure:** implements storage, network access, email sending, and technical integrations.

~~~mermaid
flowchart TD
    P["Presentation"] --> A["Application"]
    A --> D["Domain"]
    A --> I["Infrastructure"]
    I --> D
~~~

This diagram only shows high-level separation of responsibilities. Actual dependency directions must be controlled so the domain is not bound to frameworks or databases.

**Suitable when:**

- The application is small to medium-sized with relatively clear processing flows.
- The team needs an easy-to-understand structure with straightforward onboarding.
- Responsibility layers can be separated without needing complex communication mechanisms.

**Risks when misused:**

- Creating too many layers that only forward calls without real responsibility.
- Putting all business logic into Application Services or controllers.
- Domain depending directly on ORMs, frameworks, or infrastructure.
- Layered structure without clear module boundaries, leading to cross-dependencies.

Layered Architecture does not mean every operation must pass through every layer. Keep layers with clear responsibilities and leave flows simple when a use case does not require extra orchestration.

### 3.2. Hexagonal Architecture

Hexagonal Architecture (Ports and Adapters) places application and domain logic at the center, communicating with the outside world through **ports** and **adapters**.

- **Port:** describes a communication point or capability the application needs to provide/receive.
- **Adapter:** implements a concrete connection, such as HTTP, databases, message brokers, or payment providers.

Examples:

- An HTTP Controller is an adapter receiving commands from users.
- `OrderRepository` is a port the application needs to save and load orders.
- An adapter using JPA or SQL implements that port.
- A payment adapter communicates with an external payment gateway.

~~~mermaid
flowchart TB
    subgraph External["External"]
        HTTP["HTTP / UI"]
        DB["Database"]
        PSP["Payment Provider"]
    end
    subgraph App["Application and Domain"]
        IN["Input Port / Use Case"]
        DOMAIN["Domain Model"]
        OUT["Output Ports"]
        IN --> DOMAIN
        IN --> OUT
    end
    HTTP --> IN
    OUT --> DB
    OUT --> PSP
~~~

**Suitable when:**

- You want to protect the domain model from frameworks and external technologies.
- You need to test use cases using simulated adapters.
- Multiple channels interact with the same capability, such as HTTP and a message consumer.
- You want to swap databases or providers with minimal impact on the domain.

**Risks when misused:**

- Creating interfaces for every class even when there is no need for replacement or dependency control.
- Adapters that merely rename calls without performing real translation.
- Ports designed after database or framework APIs rather than application needs.
- Directory structures far more complex than the actual number of use cases.

Hexagonal Architecture does not require six sides or a hexagonal diagram in source code. The core idea is defining communication boundaries and keeping dependencies pointing toward important logic.

### 3.3. Modular Monolith

A Modular Monolith is an application deployed as a single unit, while source code and responsibilities are divided into modules with clear boundaries.

Examples:

- Ordering Module owns order rules and order data.
- Pricing Module owns quoting rules.
- Inventory Module owns stock state and rules.
- Identity Module manages accounts and access rights.

Modules can communicate through internal APIs, application interfaces, or internal events. Avoid letting one module directly access tables or internal classes of another module.

**Suitable when:**

- The product or team is not yet large enough to warrant independently deploying multiple services.
- You want clear domain boundaries while keeping operations simple.
- Many use cases need consistent transactions within the same application.
- The organization wants to evolve and validate boundaries before splitting deployments.

**Risks when misused:**

- Modules are merely folders, and everything still calls everything else directly.
- A shared database exists without clear table ownership per module.
- Changing one module forces edits across many other modules.
- Gradually degenerating into a big ball of mud without real boundaries.

A Modular Monolith is often a sensible starting point for a new product. It lets teams learn about business boundaries while keeping deployment and operational costs low.

### 3.4. Microservices

Microservices divide a system into independently deployable and operable services. Each service should own a sufficiently clear business capability, data responsibilities, and managed communication contracts.

In DDD, a Bounded Context can be a candidate for organizing service boundaries, though there is no rule requiring one context per service. One context may be deployed as multiple services for load or operational reasons; multiple small contexts can also reside in one deployment unit if appropriate.

**Potential benefits:**

- Independent deployment and scaling of each capability.
- Teams can own service lifecycles more clearly.
- Isolating certain failures and limiting blast radius.
- Choosing technologies suited to individual needs when the organization has adequate governance.

**Costs and risks:**

- Network communication brings latency, failures, and uncertain states.
- Distributed transactions and eventual consistency are harder to handle.
- API, event, and inter-service contract versioning must be managed.
- Observability requires logs, metrics, traces, and request correlation.
- Deployment, security, configuration, and incident response are more complex.
- A use case spanning multiple services can create dependency chains and become hard to test.

Microservices are appropriate when there are clear reasons around independent deployment, differing load profiles, team ownership, or operational boundaries. They do not automatically improve the domain model and are not a prerequisite for applying DDD.

### 3.5. CQRS – Separating Read and Write Models

CQRS (Command Query Responsibility Segregation) separates the responsibility of handling state changes (**Command**) from querying data (**Query**).

- Commands express intent to change state, such as `ConfirmOrder`.
- Queries request information, such as `GetOrderDetails`.
- The write model focuses on protecting rules and invariants.
- The read model can be organized to return data conveniently for each screen or report.

CQRS can simply be two processing paths inside one application using the same database. It does not require a message broker, event sourcing, or two separate services.

**Consider CQRS when:**

- Read and write models have markedly different needs or data shapes.
- Complex queries impact critical update flows.
- Multiple screens or reports require dedicated projections.
- Read capacity needs to scale independently of write capacity.

**Do not use CQRS when:**

- Simple CRUD where queries and updates share the same structure.
- A single data model remains easy to understand and performs adequately.
- The team does not yet have a need to handle synchronization lag or derived read data.

CQRS increases the number of models to maintain and can introduce lag between written data and read data. When using asynchronous projections, UIs and business logic must understand that read results may not immediately reflect a just-executed command.

### 3.6. Event-Driven Architecture

Event-Driven Architecture uses events to announce that something has happened and allow other components to react. Events can be passed within the same process or via a message broker across applications.

Example:

- Ordering emits `OrderConfirmed`.
- Fulfillment receives the event and creates a pick-and-pack request.
- Notification receives the event and notifies the customer.
- Analytics receives the event to update metrics.

**Suitable when:**

- Parties can process independently and do not require an immediate synchronous result.
- You want to reduce temporal coupling between producer and consumer.
- Multiple consumers need to react to the same event.
- Background tasks, retries, or queue-based load leveling are needed.

**Risks to manage:**

- Consumers may receive duplicate or out-of-order events.
- Events may arrive late or be lost if the system lacks appropriate delivery guarantees.
- Data across contexts is typically eventually consistent rather than immediately consistent.
- Tracing a workflow across multiple consumers becomes harder.
- Schema changes can affect multiple consuming parties.

Event-driven does not mean every call must become an event. If the user needs an immediate result to decide what to do next, synchronous communication can be simpler and clearer.

### 3.7. Quick Comparison

| Architectural Pattern | Primary Problem Solved | Notable Cost or Risk |
|---|---|---|
| Layered | Separates responsibilities into layers | Empty pass-through layers, wrong dependency direction |
| Hexagonal | Protects domain logic via ports and adapters | Too many unnecessary interfaces and adapters |
| Modular Monolith | Module boundaries in a single deployment unit | Module boundaries eroding over time |
| Microservices | Independent deployment, scaling, and ownership | Distributed operations, networking, data, and contracts |
| CQRS | Separates read and write needs | Projection synchronization, multiple models |
| Event-Driven | Asynchronous coordination via events | Duplicates, ordering, latency, and observability |

These patterns can be combined. For example, a Modular Monolith can use Hexagonal Architecture inside each module, CQRS for a complex read use case, and internal events to announce changes. You do not need to deploy Microservices just because you use CQRS or Event-Driven patterns.

## 4. Viewing Architecture Across Separate Dimensions

One reason teams apply too many patterns is treating them as alternatives at the same level. In reality, each pattern affects a different dimension.

| Architectural Dimension | Question | Options to Consider |
|---|---|---|
| Responsibility organization | How is source code divided? | Layered, modules by Bounded Context |
| Dependency direction | How does the domain depend on frameworks and infrastructure? | Hexagonal, Clean Architecture, Dependency Inversion |
| Deployment boundary | Are components released together or independently? | Modular Monolith, Microservices |
| Interaction model | Do components communicate synchronously or asynchronously? | APIs, messaging, Event-Driven |
| Read/write model | Do reads and updates need separate structures? | CRUD, CQRS |
| Change history management | Is current state or an event stream the primary source of truth? | State-based persistence, Event Sourcing |

A system can choose one option along each dimension without picking every option in a single row. For example: Modular Monolith + Hexagonal + CRUD + synchronous calls is a valid architecture if it meets requirements.

### 4.1. Event-Driven Does Not Mean Event Sourcing

These two concepts are often confused:

- **Event-Driven Architecture:** components communicate or react based on events.
- **Event Sourcing:** the current state of an object is reconstructed from a sequence of stored events serving as the primary data source.

A system can emit domain events after updating state normally without using Event Sourcing. Event Sourcing is valuable in certain problems requiring a complete decision history, yet increases demands on versioning, replay, projections, and historical data management. Choose it only when business requirements truly warrant it.

### 4.2. CQRS Does Not Mean Microservices

CQRS can live inside one module or one process. A microservices system can also use a simple read/write model inside each service. The two choices solve different problems:

- CQRS separates read and write responsibilities.
- Microservices separate deployment and operational units.

Combine them only when there are reasons for both.

### 4.3. Hexagonal Can Combine with Layered

Layered helps divide responsibilities; Hexagonal emphasizes communication boundaries and dependency direction. A module can organize application/domain/infrastructure by layers while using ports and adapters to invert dependencies. Do not create two duplicate structures just to attach two architecture labels.

## 5. Process for Choosing Just-Enough Architecture

### Step 1: State the Problem to Solve

Write the problem in one verifiable sentence. For example: "Changing the refund policy frequently forces the team to modify both reporting and payment gateway integration." Identify impact, frequency, and consequences.

Avoid starting with technology names. If you cannot articulate the problem clearly, you lack grounds to choose an architectural pattern.

### Step 2: Identify Business Boundaries

Examine relevant domains, subdomains, and Bounded Contexts. Document which context owns which rules, which data, and who is responsible. Identify dependencies between them via a Context Map.

If business boundaries are unclear, splitting services or databases may merely transfer ambiguity into technical architecture.

### Step 3: Rank Quality Attributes

Select roughly three to five attributes most important for the current situation. Describe scenarios, measurement criteria, and acceptable thresholds. Note attributes that must not degrade, such as financial accuracy or auditability.

### Step 4: Check Constraints and Team Capabilities

Assess skills, infrastructure, deployment tooling, monitoring capabilities, and incident-handling capacity. Estimate total cost of ownership, not just initial coding cost.

### Step 5: Pick the Simplest Option Meeting Requirements

Start with clear module structure and dependencies. You can use Layered or Hexagonal to protect the domain, deploy as a Modular Monolith, and use synchronous communication until asynchronous needs arise.

Propose one or two alternatives, stating why one was chosen and why others were not. You do not need an exhaustive list of every possible pattern.

### Step 6: Validate with Scenarios and Small Prototypes

Test a critical use case, such as confirming an order or issuing a refund. Verify:

- Are domain rules located where they are easy to understand and test?
- Can an adapter or database be replaced without modifying the domain model?
- Do modules retain data ownership?
- Do performance and reliability satisfy quality scenarios?
- Can the team deploy, observe, and recover when errors occur?

### Step 7: Record Architectural Decisions

Document decisions concisely using a structured format:

- Context and problem.
- Quality attributes and constraints.
- Chosen option.
- Options considered.
- Rationale and trade-offs.
- Consequences to accept.
- Conditions triggering a review of the decision.

### Step 8: Re-evaluate When New Evidence Emerges

Architecture is not an immutable decision. When load, team structure, business rules, or deployment needs change, re-evaluate. Do not split services on vague forecasts; rely on metrics about bottlenecks, change scope, and independent deployment needs.

~~~mermaid
flowchart TD
    A["Describe real problem"] --> B["Identify Bounded Contexts and dependencies"]
    B --> C["Select key quality attributes"]
    C --> D["Check constraints and team capabilities"]
    D --> E["Propose simplest architecture meeting requirements"]
    E --> F["Test with use case and quality scenarios"]
    F --> G{"Meets requirements?"}
    G -->|Not yet| H["Adjust structure or choose additional pattern"]
    H --> F
    G -->|Yes| I["Record decision and trade-offs"]
    I --> J["Monitor and revisit when context changes"]
~~~

## 6. Example: Choosing Architecture for an Online Retail System

Suppose a small team is building an online retail system. The system has these capabilities:

- Catalog manages product information.
- Pricing calculates prices and promotions.
- Ordering receives and confirms orders.
- Inventory manages stock.
- Payment integrates with payment gateways.
- Notification sends emails and messages.

In the early stage, traffic is moderate, the team has six engineers, and there is a small operations group. Top priorities are controllable rule changes, preserving transactions, and frequent releases.

### 6.1. Starting Option

A suitable choice may be:

- **Modular Monolith:** organize modules by business responsibility.
- **Controlled Hexagonal or Layered:** keep the domain independent of frameworks and databases.
- **Synchronous communication for use cases needing immediate results:** e.g., requesting quotes or reserving stock.
- **Internal events for work not needing immediate responses:** e.g., sending email after order confirmation.
- **CRUD or simple read models:** until evidence emerges for CQRS.

~~~mermaid
flowchart TB
    UI["Web / Mobile API"] --> APP["Application Layer"]
    APP --> ORDER["Ordering Module"]
    APP --> PRICE["Pricing Module"]
    APP --> INV["Inventory Module"]
    APP --> PAY["Payment Module"]
    ORDER --> DB1[("Ordering Data")]
    PRICE --> DB2[("Pricing Data")]
    INV --> DB3[("Inventory Data")]
    PAY --> DB4[("Payment Data")]
    ORDER --> EVT["Internal Domain Events"]
    EVT --> NOTI["Notification Handler"]
    NOTI --> EMAIL["Email Provider"]
~~~

Modules can share one process and deployment infrastructure, while each module owns its own business model and data. If sharing one physical database, keep table access scoped per module and avoid cross-querying internal schemas.

### 6.2. Why Are Microservices Not Needed Yet?

Currently, there is no sufficiently large need for independent deployment or differing scaling profiles. A small team can coordinate releasing the whole application. Splitting into many services upfront adds pipelines, configuration, monitoring, service-to-service authentication, network error handling, and distributed data workflows.

Keeping a Modular Monolith helps the team learn whether Ordering, Pricing, and Inventory boundaries fit. When evidence on load, ownership, or independent release needs appears, a module can be extracted with already-clear contracts.

### 6.3. Why Still Use Events for Certain Work?

After an order is confirmed, sending a notification email does not need to sit within the response time of the confirm-order request. A handler can receive `OrderConfirmed` and send the notification in the background.

Email sending can retry if the provider temporarily fails. This does not force the entire system into a distributed event-driven architecture. A sufficient queue or internal event mechanism can meet the need.

### 6.4. When Should CQRS Be Added?

Over time, order history reports may need to combine multiple sources, run complex queries, and slow down update operations. If metrics show this is an actual bottleneck, the team can create a dedicated read model for reports or summary screens.

Only use cases with clear needs require separate read models. Order updates continue using the write model protecting invariants. Simple screens can continue using regular queries.

### 6.5. When to Consider Extracting a Service?

For example, Notification experiences sudden campaign spikes, needs independent deployment, and can operate solely on published event data. In that case, extracting Notification into a service can yield real benefits.

Before extracting, you need:

- Stable, versioned event contracts.
- Mechanisms for handling duplicate events and retries.
- Monitoring for errors, latency, and queue backlogs.
- Independent deployment and recovery procedures.
- An owner responsible for operating the service.

Without those prerequisites, splitting out a service may simply push complexity into operations.

## 7. Signs Indicating a Pattern Should Be Added

| Observed Sign | Direction to Consider | Evidence to Gather |
|---|---|---|
| Domain directly depends on ORM or framework | Hexagonal / Dependency Inversion | Hard to test, hard to swap adapters, tech changes leak into domain |
| Modules frequently edit each other's internal data | Clarify module boundaries, internal APIs | Change history, bugs from cross-access, unclear ownership |
| One part needs independent deployment or scaling | Selective service extraction | Load, release cadence, isolation needs, and team capacity |
| Read queries slow down updates | Dedicated read model or CQRS | Query plans, latency, CPU, contention, and query shapes |
| Background work holds requests too long | Queue or Event-Driven | Processing duration, latency tolerance, retry needs |
| Multiple consumers must react to one change | Published Domain Event | Number of consumers, contracts, ordering, and idempotency needs |
| Vendor has a model ill-suited to internal domain | Anti-Corruption Layer | Semantic mismatch, change frequency, and blast radius |
| History of every state change is a business requirement | Consider Event Sourcing | Audit, replay, traceability requirements, and storage cost |

Signs are reasons to investigate, not automatic orders to apply a pattern. For example, slow queries may stem from missing indexes, SQL queries, or caching; they do not necessarily require CQRS.

## 8. Managing Data and Transactions Across Boundaries

DDD application architecture must clarify which context owns data and the rules for modifying it.

### 8.1. Each Context Owns Its Model and Rules

Ordering owns order status and confirmation rules. Inventory owns quantities and reservations. Payment owns payment transactions. Other contexts can receive data via contracts but should not directly update tables internal to the owning context.

If multiple contexts update the same table or jointly decide the meaning of a field, responsibility boundaries are unclear.

### 8.2. Local Transactions and Multi-Step Workflows

Within one module or service, database transactions are usually suitable for protecting local invariants. When a use case spans multiple contexts, do not assume a single ACID transaction can span all systems.

For example, confirming an order may consist of:

1. Ordering accepts the request.
2. Inventory reserves stock.
3. Payment verifies payment conditions.
4. Ordering confirms the order once all results are gathered.

If the payment step fails after stock reservation, the system must release the reservation or handle it per policy. This is a multi-step workflow that may require a Saga or corresponding orchestration mechanism when deployed distributedly. A **Saga** coordinates a sequence of local transactions across contexts; when one step fails, the workflow can run defined compensating actions to bring the business to an acceptable state. A Saga does not create a global ACID transaction and must handle retries, timeouts, late events, and failed compensations.

Do not force Sagas into every use case. Consider them only when multiple local transactions must be coordinated, and clearly define compensating actions, timeouts, retries, and intermediate states.

### 8.3. Eventual Consistency Must Be Reflected in Business Logic

When using asynchronous events, one context may not immediately see changes from another context. This must be reflected in user experience and rules:

- UI displays a "Processing" status rather than confirming completion prematurely.
- Users can query the latest status from the owning context.
- Consumers handle duplicate events safely.
- Mechanisms exist to detect and handle lost or stuck events.
- Business rules define acceptable windows for unsynchronized state.

Do not use eventual consistency where the business demands immediate decisions, such as confirming the last remaining inventory item without a reliable reservation mechanism.

## 9. Principles for Keeping Architecture Just-Enough

**Protect what matters most first.** The domain model and core rules need to be clear and testable. Do not create many layers if they fail to protect a specific boundary or responsibility.

**Split by reason to change.** Two parts can live in the same module if they typically change together and share the same responsibility. Two parts should be separated when rules, ownership, or rates of change differ markedly.

**Keep business boundaries ahead of deployment boundaries.** Understand Bounded Contexts and contracts before deciding on services, databases, or message brokers.

**Distribute only for measurable gain.** Networking, independent deployment, and separate scaling have value, yet bring observability, security, error handling, and distributed data costs.

**Use synchronous communication when an immediate answer is needed.** Request/response APIs are usually easier to understand for decisions requiring immediate outcomes. Use events when parties can react independently and tolerate latency.

**Do not create abstractions ahead of need.** Interfaces, adapters, factories, event buses, or separate services need concrete responsibilities. Empty abstractions force readers through many files without adding business understanding.

**Document trade-offs.** Every choice has a cost. Record reasons for choosing and review conditions so others understand the decision in its original context.

**Measure before optimizing.** Use metrics, traces, logs, profiles, and user feedback to pinpoint bottlenecks. Do not use Microservices, CQRS, or caches as default fixes for every performance issue.

## 10. Template for Recording Architectural Decisions

You can use the following short Architecture Decision Record (ADR) template:

~~~text
# ADR: [Decision Name]

## Status
Proposed / Accepted / Superseded

## Context
- Business or technical problem:
- Related Bounded Contexts:
- Key quality attributes:
- Constraints:

## Decision
- Chosen option:
- Applicable scope:
- Options not chosen:

## Rationale
- Evidence:
- Expected benefits:
- Why other options do not fit yet:

## Trade-offs and Consequences
- Development cost:
- Operational cost:
- Risks:
- Impact on other contexts:

## Review Conditions
- Triggering metrics or events:
- Owner:
- Review date:
~~~

Example:

| Item | Content |
|---|---|
| Problem | Small team needs clear business boundaries without needing independent deployment yet |
| Decision | Use Modular Monolith with modules by Bounded Context |
| Rationale | Keeps operations simple, easy to release and test; module boundaries provide a basis for future change |
| Trade-offs | Modules release together and share process resources |
| Review Conditions | A module has scaling or independent release needs proven by metrics |

## 11. Common Mistakes

**Applying every pattern at once.** Combining Microservices, CQRS, Event Sourcing, Event-Driven, and Hexagonal from the start can introduce many mechanisms before there is a need. Choose by problem and add pieces as evidence dictates.

**Equating DDD with Microservices.** DDD focuses on models and domain boundaries. DDD can be applied in a Modular Monolith or a simple application.

**Splitting services by nouns or database tables.** One service for Customer, one for Product, and one for Address does not necessarily create meaningful business boundaries. Split by capability and responsibility.

**Using CQRS for every screen.** Two read/write models increase synchronization and maintenance effort. Use only when read and write needs truly diverge.

**Turning every operation into an event.** Events do not replace every API. Flows needing immediate results are often clearer with synchronous communication.

**Confusing Event-Driven with Event Sourcing.** Emitting events after saving state does not mean the event stream is the primary source of truth.

**Creating purposeless interfaces and adapters.** Each abstraction should protect a boundary, support replacement, or clarify a contract. Otherwise, it just makes control flow harder to follow.

**Ignoring operational capacity.** Splitting services without logs, metrics, traces, alerts, and recovery procedures increases incident resolution time.

**Letting a shared database break module boundaries.** Modules can share a physical database, yet need clear schema ownership and access rules.

**Never revisiting decisions.** An architecture fitting an early stage may no longer fit when load, team, or strategy changes. Tie decisions to metrics and review conditions.

## 12. Self-Check Criteria

Before finalizing application architecture, verify:

- Has the problem to solve been described concretely?
- Are the relevant Bounded Contexts and business responsibilities clear?
- Do key quality attributes have scenarios and measurement criteria?
- Have team, infrastructure, security, and operational constraints been factored in?
- Does each chosen architectural pattern solve an identified problem?
- Have source-code organization, dependency direction, deployment units, and communication models been distinguished?
- Has a simpler alternative been considered?
- Are data ownership and contracts between contexts clear?
- Have transactions, retries, idempotency, and latency been addressed where needed?
- Does the team have capacity to deploy, monitor, and recover the chosen architecture?
- Are trade-offs and review conditions documented?

An effective application architecture is one that solves current problems, protects key business rules, and allows evolution as needs change. Choosing just enough lets the team focus on the domain model and business value while avoiding the cost of mechanisms the system does not yet need.
