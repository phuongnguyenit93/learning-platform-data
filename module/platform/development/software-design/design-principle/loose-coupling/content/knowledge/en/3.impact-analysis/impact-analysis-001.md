# Listing Components, Responsibilities, and Dependencies

Impact analysis of a change begins by understanding which components make up the system, what each component is responsible for, and how they collaborate. If you look only at folder names or high-level architecture diagrams, it is easy to miss hidden dependencies in source code, shared data, configuration, events, or initialization order.

In loose coupling design, a component inventory and dependency map help answer three questions:

1. **Which components exist within the scope under consideration?**
2. **Which component owns which responsibilities, data, and contracts?**
3. **When one component changes, which components may be affected directly or indirectly?**

The goal is to create a model accurate enough to predict the scope of change, identify the right places to test, and uncover tight couplings that need improvement. This document presents how to list components, describe responsibilities, record dependencies, and use them for impact analysis.

## 1. Define the Scope Before Listing

A large system may have hundreds of modules, services, libraries, databases, and external systems. Listing everything upfront often produces a long list with little value. First, identify the change or business area to analyze.

For example, if changing the stock reservation rule during order creation, the scope to examine might include:

- The UI or API receiving the order placement request.
- The application flow orchestrating order creation.
- The inventory management component.
- The order persistence component.
- The payment gateway if the flow collects payment.
- The queue and notification-sending component.
- Databases, caches, or external services used by the components above.

The scope should include components likely to participate in the business flow, store related data, or provide contracts used by that flow. An external component also needs to be recorded if the change could affect protocols, data formats, access permissions, or integration behavior.

Three scope levels can be used:

| Level | Content | When to use |
|---|---|---|
| System context | Users, the system under consideration, and external systems | Define boundaries and integrations |
| Deployment units | Applications, services, processes, databases, brokers | Analyze runtime flows and deployment |
| Internal components | Modules, classes, use cases, adapters, repositories | Trace changes at the source code level |

It is not necessary to decompose every component down to the class level. Choose a level of detail where each item has an explainable responsibility and an identifiable owner or owning team.

## 2. Listing Components

### 2.1. What Is a Component?

In impact analysis, a **component** is a unit with an identifiable boundary that fulfills part of a responsibility and collaborates with other units through some form of communication. Depending on the architecture, a component can be:

- A module or package in an application.
- A class or group of classes with a clear business responsibility.
- An independent service or process.
- An adapter connecting to a database, external API, file, or message broker.
- A database, schema, cache, or queue.
- An external system providing services or data.

The name does not determine boundary quality. A large package containing multiple unrelated responsibilities may need to be analyzed as smaller parts. Conversely, very small classes that always change together may be treated as a single component when mapping at the architectural level.

### 2.2. Sources for Finding Components

When building the list, combine multiple perspectives:

- **Source code structure:** modules, packages, namespaces, classes, interfaces, repositories, and adapters.
- **Business flows:** processing steps from receiving a request to completion.
- **Data flows:** where data is created, read, updated, stored, and distributed.
- **Deployment topology:** applications, workers, background jobs, databases, caches, and separately deployed services.
- **Integrations:** APIs, events, messages, exchange files, and protocols with external systems.
- **Operations:** configurations, secrets, connection pools, schedules, and startup dependencies.

Do not rely solely on outdated architecture diagrams. Diagrams may not reflect a newly added adapter, background job, or direct database connection. Cross-check the list against current source code, configuration, and runtime flows.

### 2.3. Record Minimum Information

A useful catalog should describe each component using consistent fields:

| Field | Question to answer |
|---|---|
| ID and name | By what name is the component identified? |
| Type and location | Module, service, adapter, or resource? Where does it reside? |
| Primary responsibility | What outcome is the component responsible for? |
| Owned data | What data does the component create and protect? |
| Provided contracts | What operations or data does the component expose to others? |
| Dependencies | Which components or resources does the component require? |
| Technical owner | Which team or person is responsible for maintaining it? |
| Criticality | Does the component affect critical business flows? |

Not every project needs all columns right away. However, name, responsibility, contracts, and dependencies are the core information needed for impact analysis.

## 3. Describing Responsibilities and Ownership

### 3.1. Write Responsibilities in Terms of Concrete Outcomes

Responsibilities should describe what the component is accountable for achieving, rather than listing every technical operation it performs.

For example:

| Component | Unclear responsibility description | Clearer responsibility description |
|---|---|---|
| OrderService | Handle orders | Orchestrate the order creation workflow and ensure business steps execute in valid states |
| Inventory | Work with stock | Confirm and reserve sellable stock quantities by product code |
| OrderRepository | Work with database | Persist and retrieve orders according to the domain layer contract |
| NotificationWorker | Send notifications | Consume order events and send notifications via configured channels |

Clear descriptions help reveal when two components are doing the same job, or when one component is carrying too many responsibilities. If a responsibility cannot be described in one concrete sentence, the component boundary may be unclear.

### 3.2. Identify Data Owners and Invariants

A component should have clear decision authority over the data and business rules it protects. Record:

- Where is the data created and who has permission to update it?
- Which rules must always hold true for that data?
- Through which interface are other components allowed to read the data?
- Are other components allowed to write directly to the same table or state area?
- When the data changes, who emits notifications or updates related copies?

For example, the Inventory component owns the rule of not reserving more stock than the available quantity. The Order component can request a reservation through the Inventory contract, but must not directly modify the stock quantity field in Inventory's table.

Ownership does not necessarily mean only one process can read the data. Multiple components may read the same data under granted permissions. What matters is who is responsible for protecting the rules when data is modified.

### 3.3. Avoid Both Extremes of Responsibility

A component that is too large may contain multiple unrelated rules. When one rule changes, many other parts end up being retested or redeployed. A component that is too small may create excessive back-and-forth calls, requiring complex orchestration for a simple operation.

When deciding whether to split a component, consider:

- Do the parts change for the same reason?
- Do they share the same group of rules and owned data?
- Do they need to be deployed independently?
- Is communication between them simple and stable?
- Does splitting introduce excessive runtime dependencies or distributed transactions?

A good boundary groups related rules together and limits what the outside needs to know.

## 4. Recording Dependencies

### 4.1. Dependency Direction Convention

A dependency relationship means component A needs component B to fulfill its responsibility. In a dependency map, arrows should follow a consistent convention:

**A → B means A depends on B.**

For example, PlaceOrder → Inventory means the order creation flow needs the stock reservation capability from the Inventory contract.

Distinguish design-time dependency direction from runtime call direction. When applying Dependency Inversion, business logic can depend on an interface defined by the business core, while an external adapter implements that interface. At runtime, calls go from the use case to the adapter; source code relationships between classes can point toward the abstraction located in the core.

### 4.2. Types of Dependencies to Look For

Do not record only import statements or function calls. A component can depend on another in multiple ways:

| Dependency type | Signs | Example |
|---|---|---|
| Source code or compile-time | Imports, inheritance, type references, library linking | Module A imports a class from module B |
| Runtime call | Function, API, RPC, or callback calls | Use case calls payment gateway |
| Data | Reading, writing, or assuming shared data structures | Two services query the same `products` table |
| Events and messages | Depending on event names, schemas, topics, or processing rules | Consumer reads `OrderCreated` |
| Control | One component dictates internal branching of another | Passing `mode` to tell a service which algorithm to pick |
| Configuration and initialization | Depending on environment variables, startup order, or connection settings | Worker only runs after cache is populated |
| Deployment and operations | Depending on versions, addresses, permissions, resources, or schedules | Two services must deploy together because they share a schema |

A relationship can belong to multiple types. For instance, a consumer has both a runtime dependency on the broker and a data dependency on the message schema. Record the most critical dependency type and add notes when needed.

### 4.3. Specify How the Relationship Is Used

Simply noting that A depends on B is sometimes insufficient to predict impact. Also describe:

- Is the dependency mandatory or optional?
- Does A only read, only write, or both read and write B's data?
- Is communication synchronous or asynchronous?
- Does it depend on internal structure or only use a public contract?
- When B fails, does A stop, retry, use stale data, or switch to a fallback mode?
- Do the two components need to be deployed together or share the same version?

This information helps distinguish a lightweight, stable dependency from one capable of causing cascading impacts.

## 5. Example: Component Catalog and Dependency Map of an Ordering System

Suppose an e-commerce system has the following components:

| ID | Component | Responsibility | Main contract or resource |
|---|---|---|---|
| C1 | Order API | Receive and validate order placement request format | HTTP API |
| C2 | PlaceOrder | Orchestrate the order creation workflow | PlaceOrder use case |
| C3 | Inventory Adapter | Reserve and release inventory | Inventory interface |
| C4 | Order Repository Adapter | Persist and retrieve orders | Implements OrderRepository; database access |
| C5 | Payment Adapter | Send payment requests and receive results | PaymentGateway interface |
| C6 | Event Publisher Adapter | Publish business events | Implements EventPublisher; broker API |
| C7 | Notification Worker | Consume events and send notifications | Message consumer |
| C8 | Inventory Database | Store quantities and reservation states | Database schema |
| C9 | Orders Database | Store orders | Database schema |
| C10 | Payment Provider | Provide payment processing service | External API |
| C11 | Message Broker | Forward events | Topic and message schema |

This catalog clearly separates business components, adapters, data resources, and external systems. As a result, when a schema changes, we can locate the adapters or consumers using that schema without assuming every module is affected.

### 5.1. Dependency Matrix

The following matrix describes runtime interactions: the component in the row calls or uses the component in the column. For PlaceOrder, calls are made through business interfaces; the matrix records the adapter receiving the runtime call. An X indicates a direct interaction.

| Using component | C2 | C3 | C4 | C5 | C6 | C7 | C8 | C9 | C10 | C11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 Order API | X | | | | | | | | | |
| C2 PlaceOrder | | X | X | X | X | | | | | |
| C3 Inventory Adapter | | | | | | | X | | | |
| C4 Order Repository | | | | | | | | X | | |
| C5 Payment Adapter | | | | | | | | | X | |
| C6 Event Publisher | | | | | | | | | | X |
| C7 Notification Worker | | | | | | | | | | X |

The matrix provides a quick view of direct relationships. It does not fully represent data flow direction, call ordering, criticality, or indirect dependencies. That information should be recorded in the relationship catalog or an annotated diagram.

### 5.2. Dependency Diagram

Following the arrow convention where A → B means A depends on B, the component-level diagram can be represented as follows:

```mermaid
flowchart TD
    API[Order API] --> USECASE[PlaceOrder]
    USECASE --> INV[Inventory contract]
    USECASE --> REPO[OrderRepository contract]
    USECASE --> PAY[PaymentGateway contract]
    USECASE --> PUB[EventPublisher contract]
    INVADAPTER[Inventory Adapter] --> INV
    ORDERADAPTER[Order Repository] --> REPO
    PAYADAPTER[Payment Adapter] --> PAY
    EVENTADAPTER[Broker Publisher] --> PUB
    INVADAPTER --> INVDB[(Inventory Database)]
    ORDERADAPTER --> ORDERDB[(Orders Database)]
    PAYADAPTER --> PROVIDER[Payment Provider]
    EVENTADAPTER --> BROKER[(Message Broker)]
    WORKER[Notification Worker] --> BROKER
```

The diagram shows design-time dependency direction: adapters implement and depend on abstractions, while the use case also depends on those abstractions. For the consumer, Notification Worker depends on the broker to receive messages; the runtime data flow of events moves from the broker to the worker, opposite to the dependency arrow. When reviewing a dependency graph, state clearly whether you are drawing source code references, runtime dependencies, or data flow to avoid confusion.

## 6. From Inventory to Impact Analysis

Once you have the catalog and dependency map, use them to trace the blast radius of a specific change.

### 6.1. Tracing From the Changed Component

Suppose we need to change how inventory quantities are stored in the Inventory Database:

1. Identify the component directly accessing the schema: Inventory Adapter.
2. Find the contracts implemented by the adapter: Inventory.
3. Identify consumers using the contract: PlaceOrder and other flows that request reserving or releasing stock.
4. Check whether the contract changes semantics or only storage representation.
5. Determine tests to run: unit tests for the use case, contract tests for the adapter, and integration tests with the Inventory Database.
6. Check configuration, migrations, access permissions, and deployment order if the schema changes.

If the Inventory contract preserves its behavior and the adapter encapsulates the schema, most changes can stay inside the adapter along with integration tests. If the change alters the meaning of the reservation operation, consumers of the contract also need to be evaluated.

### 6.2. Distinguishing Direct and Indirect Impacts

- **Direct impact:** components that directly reference the code, data, API, or contract that changed.
- **Indirect impact:** components that depend on a directly impacted component, or participate in related data flows and business processes.
- **Operational impact:** configurations, permissions, deployments, monitoring, schedules, or recovery procedures that need adjustment.
- **Testing impact:** test suites or test data relying on old behavior that need updating.

Do not conclude that every reachable node on the diagram must be modified. That is a candidate list to evaluate. A stable contract can isolate changes and keep consumers unaware of new implementation details.

### 6.3. Assessing Dependency Strength

The following criteria can be used to evaluate risk levels:

| Criterion | Lower risk | Higher risk |
|---|---|---|
| Contract | Small, clear API, versioned when needed | Consumers rely on internal structures |
| Data ownership | One component protects write rules | Multiple components write arbitrarily |
| Dependency direction | Depends on a stable abstraction | Inverted dependency on implementation details |
| Timing | Communication with clear lifecycle | Implicit dependency on startup or call order |
| Deployment | Can be changed and deployed independently | Multiple components forced to release together |
| Testing | Dependencies replaceable with fakes and contract-tested | Must spin up multiple systems to test |

Assessment should not rely solely on the number of dependencies. A component with many small, stable, well-controlled dependencies can be less risky than one with a single dependency that directly accesses global state or critical data of another system.

## 7. How to Build an Inventory in a Real Project

You can apply the following process to a change or a business flow:

1. **Describe the change to analyze:** state the data, behavior, or contract expected to change and why.
2. **Draw boundaries:** identify systems, business flows, and resources outside the source code scope.
3. **Collect components:** cross-reference source code, configurations, data flows, APIs, and background tasks.
4. **Assign responsibilities:** describe the outcome each component is accountable for and the data it owns.
5. **Record contracts:** identify APIs, interfaces, events, schemas, or protocols that components provide and consume.
6. **Record relationships:** identify consumers, providers, communication types, read/write permissions, and lifecycle dependencies.
7. **Build a matrix or diagram:** use a consistent arrow convention and mark direct dependencies.
8. **Trace impact:** walk from the changed component to related parties, then verify each relationship via source code or tests.
9. **Identify tests and owners:** note where testing is needed, who needs to coordinate, and deployment conditions.
10. **Update the map:** revise the catalog when architecture or contracts change so future analyses do not rely on stale information.

An inventory does not need to be perfect on the first pass. Mark unverified relationships, information sources, and who can confirm them. This helps distinguish verified facts from assumptions during analysis.

## 8. Signals Requiring Deeper Investigation

When listing components, certain signs often indicate poor boundaries:

- Multiple components directly modify the same table or state variable.
- Business modules import concrete infrastructure classes or instantiate connections themselves.
- One component knows too many internal fields of another component.
- A minor change forces multiple teams to edit code simultaneously.
- Services can only deploy when all of them upgrade at the same time.
- An event changes its schema without a consumer list or compatibility rules.
- Testing one module requires starting multiple unrelated services.
- Startup order or data update sequences are only remembered by operators.

When spotting these signals, explicitly record which dependency causes the risk and which contract needs clarification. Coupling can be reduced by encapsulating state, routing dependencies through interfaces, using dependency injection at composition points, or establishing contract tests at boundaries. Only split components when splitting produces clearer ownership and contracts.

## 9. Quality Check for the Catalog and Dependency Map

Before using the map to decide change scope, verify:

- [ ] Are the system scope and the change to analyze clearly described?
- [ ] Have key components across business flows, data, and deployment been recorded?
- [ ] Does each component have sufficiently clear responsibilities and data ownership?
- [ ] Have provided and consumed contracts been identified?
- [ ] Do arrows follow a single consistent convention?
- [ ] Have source code, runtime, data, event, and operational dependencies been distinguished?
- [ ] Have direct relationships been verified via source code, configuration, or tests?
- [ ] Have indirect impacts and deployment conditions been considered?
- [ ] Have assumptions or unverified relationships been marked?
- [ ] Can you point out the boundary tests to run when each contract changes?

**Conclusion:** The component catalog tells you which units exist in the system and who is responsible for them. The dependency map shows through which contracts, data, and resources those units collaborate. When responsibilities, ownership, and dependency directions are clearly recorded, the development team can trace change impact, select the right boundaries to test, and identify where to apply encapsulation, Dependency Inversion, or dependency injection to limit cascading changes.
