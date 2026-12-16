# Recognizing Over-Decomposition That Forces One Operation Through Too Many Parts

Breaking a system into small components helps bound responsibilities and isolate change. However, if split too finely, a simple operation may have to pass through many classes, interfaces, mappers, or services just to accomplish a single task. Readers must trace across numerous forwarding points to understand the flow; debugging and changing code also take more effort because one behavior is scattered across many places.

This situation is **over-decomposition**. It often arises when a team focuses purely on shrinking individual classes or modules without examining the cohesion of the separated parts and the coordination cost between them. Loose coupling requires clear boundaries, yet good design also requires high cohesion within each component and a collaboration flow that remains reasonably simple.

After this lesson, you will be able to:

- Recognize signs that an operation passes through too many intermediate parts.
- Distinguish meaningful component separation from splitting solely for size or formality.
- Evaluate cohesion, coupling, and orchestration cost when choosing boundaries.
- Spot pass-through classes, interfaces, and services that add no distinct value.
- Consolidate or reorganize components so business flows are easy to understand while preserving necessary boundaries.

## 1. A Simple Operation with Too Many Hops

Consider an order confirmation feature. When a user clicks the "Confirm" button, the application only needs to verify that the order is valid, transition its state, and return the result. In an over-decomposed design, the processing flow might go through:

1. `OrderController` receives the request.
2. `ConfirmOrderUseCase` converts the request into a command.
3. `ConfirmOrderCommandHandler` invokes a mediator.
4. `OrderConfirmationCoordinator` locates the next service.
5. `OrderValidationFacade` calls three tiny validators.
6. `OrderStateTransitionService` computes the new state.
7. `OrderStateMapper` translates between two nearly identical enums.
8. `OrderRepositoryAdapter` calls the repository.
9. `OrderRepository` calls the ORM.

Some items in that list can be necessary in a large system. The problem appears when each part merely forwards data, renames a type, or calls one method on the next part while owning no rules or decisions of its own.

```mermaid
flowchart TD
    User[User confirms order]
    Controller[OrderController]
    UseCase[ConfirmOrderUseCase]
    Handler[CommandHandler]
    Coordinator[Coordinator]
    Facade[ValidationFacade]
    Transition[StateTransitionService]
    Mapper[StateMapper]
    Repository[RepositoryAdapter]
    DB[(Database)]
    User --> Controller --> UseCase --> Handler --> Coordinator
    Coordinator --> Facade --> Transition --> Mapper --> Repository --> DB
```

If each hop has a clear responsibility, can be tested independently, or hides a volatile detail, the number of hops may be justified. If many hops merely wrap a single call, splitting increases the number of places to read without significantly shrinking change scope.

## 2. What Is Over-Decomposition?

Over-decomposition occurs when a responsibility is split into too many small components or boundaries are placed where there is no meaningful difference in responsibility, ownership, or reason to change. Each component may look short and simple on its own, yet the whole system becomes hard to understand because behavior is fragmented and requires many coordination steps.

Common symptoms include:

- A business operation must call through many classes just to forward parameters.
- Many interfaces exist with exactly one implementation, yet the interface does not represent a boundary of change or meaningful contract.
- A mapper merely renames fields between two identical data types without performing real translation or protecting a boundary.
- A service simply calls another service without adding rules, orchestration, or policy.
- A small change requires updating many files with repetitive structure because the parts always change together.
- Readers must open many definitions to find out what one operation actually does.
- Small parts must exchange extensive data back and forth and coordinate tightly, indicating they lack genuinely independent boundaries.

You cannot conclude over-decomposition solely from class count, line count, or call-stack depth. A system with multiple layers can still be sensible if each layer protects an important boundary. Conversely, a single module can still contain unrelated responsibilities and need to be split.

## 3. Why Over-Decomposition Hurts Maintainability

### 3.1. Business Flows Become Hard to Follow

When an operation is scattered across many intermediate classes, readers must constantly context-switch: look up an interface definition, open the implementation, check the mapper, then jump back to the caller. Understanding a simple rule takes longer because the meaning of the operation is not concentrated where it is coordinated.

### 3.2. Higher Coordination Overhead

Each boundary can introduce additional data types, conversions, error handling, configuration, logging, and tests. If parts are in the same process, the cost is unnecessary calls and translations. If they are distributed services, the cost also includes network latency, retries, timeouts, serialization, and partial failure risks.

### 3.3. Changes Ripple Across Many Files

If classes are split apart yet always change together, a business change still requires updating all of them. The number of modified files grows without reducing the scope of knowledge required. This creates the appearance of modularity without enabling independent substitution.

### 3.4. Small Contracts Without Meaning

Single-method pass-through interfaces or single-field DTOs can introduce extra names without protecting any decision. With too many such abstractions, readers must learn artificial concepts just to follow an inherently simple operation.

### 3.5. Tests Focus on Structure Rather Than Behavior

Tests may end up mocking every intermediate class, verifying that class A calls B, B calls C, and C calls D in a fixed order. When refactoring a layer without changing behavior, many tests still fail. That is a sign tests are coupled to internal organization rather than the contract observed by users or other modules.

## 4. Example: Confirming an Order

Suppose the order confirmation rule only consists of checking that the order is in `PENDING` status, verifying there is at least one line item, and transitioning to `CONFIRMED`.

An over-decomposed design might look like this:

```java
final class ConfirmOrderService {
    private final OrderStatusReader reader;
    private final OrderLineChecker checker;
    private final ConfirmationDecisionFactory decisionFactory;
    private final OrderStatusMapper mapper;
    private final OrderWriter writer;

    ConfirmOrderService(
        OrderStatusReader reader,
        OrderLineChecker checker,
        ConfirmationDecisionFactory decisionFactory,
        OrderStatusMapper mapper,
        OrderWriter writer
    ) {
        this.reader = reader;
        this.checker = checker;
        this.decisionFactory = decisionFactory;
        this.mapper = mapper;
        this.writer = writer;
    }

    void confirm(String orderId) {
        OrderStatus status = reader.read(orderId);
        checker.check(orderId);
        ConfirmationDecision decision = decisionFactory.create(status);
        writer.write(orderId, mapper.toStoredStatus(decision.status()));
    }
}
```

These classes are not automatically useless, but you need to ask what each class protects. If `OrderStatusReader` only reads one field from a repository, `OrderLineChecker` only runs a simple query, `ConfirmationDecisionFactory` merely turns `PENDING` into `CONFIRMED`, and the mapper only converts between two enums with identical meaning, then these parts may be splitting one small rule into unnecessary hops.

For a small business operation, it can be organized more cleanly:

```java
final class ConfirmOrderService {
    private final OrderRepository orders;

    ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    void confirm(String orderId) {
        Order order = orders.getRequired(orderId);

        if (order.status() != OrderStatus.PENDING) {
            throw new InvalidOrderStateException(orderId);
        }
        if (order.lines().isEmpty()) {
            throw new EmptyOrderException(orderId);
        }

        order.confirm();
        orders.save(order);
    }
}
```

In this example, the confirmation rules can be read in one place. `OrderRepository` remains the storage boundary; the `Order` entity owns valid state transitions. We do not remove meaningful abstractions; rather, we bring steps belonging to the same business decision together where they are easier to understand.

```mermaid
flowchart LR
    Controller[OrderController] --> Confirm[ConfirmOrderService]
    Confirm --> Order[Order]
    Confirm --> Repository[OrderRepository]
    Repository --> Store[(Storage)]
```

## 5. Distinguishing Reasonable Separation from Over-Decomposition

A component should be split when the boundary helps manage a distinct responsibility, decision, or reason to change. Examine these dimensions:

| Criterion | Meaningful separation | Sign of over-decomposition |
|---|---|---|
| Responsibility | Component owns a distinct rule or capability | Merely forwards calls or renames data |
| Cohesion | Internal parts serve one purpose | One rule split into parts lacking independent meaning |
| Coupling | Communicates via small, stable contracts | Parts call each other constantly and share extensive state |
| Reason to change | Can change independently from other parts | Classes are always edited together |
| Testing | Behavior can be verified independently via contract | Must mock many internal layers to test a single rule |
| Coordination | Boundary clarifies flow or isolates infrastructure | Adds steps, conversions, and configuration without matching benefit |
| Deployment | Clear reason for independent deployment or replacement | Split into services despite dense synchronous coordination |

There is no universal maximum threshold for class count or call depth across all systems. Evaluate based on purpose, change frequency, coordination cost, and testability.

## 6. Cohesion and Coupling Guide Boundary Choices

**Cohesion** describes how well responsibilities inside a component serve one purpose. High-cohesion components typically contain data and behaviors that change together for the same reason.

**Coupling** describes how much a component needs to know or rely on other components. Design goals typically aim to raise cohesion inside components and control coupling between components.

The two concepts must be balanced:

- If cohesion is low, the component may bundle unrelated responsibilities and should be split by reason to change.
- If coupling is high between newly split parts, they may need reorganization or consolidation so cohesive responsibilities stay together.
- If a component has high cohesion and clear contracts, keeping related operations in one module can be simpler than splitting each operation into its own service.

For example, `Order` can own `confirm()`, `cancel()`, and `addLine()` because those operations protect the consistency rules of the order itself. Splitting each operation into an independent service can scatter state rules and force services to read and edit the same data. Conversely, sending email or calling a payment gateway are separate integration responsibilities that belong behind different contracts.

## 7. Concrete Signs in Source Code and at Runtime

When reviewing a business flow, look for these signs:

**In source code:**

- Many classes named `Manager`, `Helper`, `Processor`, or `Wrapper` whose owned decisions cannot be clearly described.
- Interfaces with a single implementation that provide no clear boundary for change, testing, or ownership.
- Successive DTOs that only rename fields without changing semantics or hiding an internal model.
- A small business change requiring simultaneous edits across multiple pass-through classes.
- Classes with minimal logic but many constructor dependencies and configurations.

**At runtime:**

- An in-process operation produces a long call chain with unnecessary translation steps.
- A distributed flow requires many synchronous requests across services to complete a simple business decision.
- Services must call back into each other or query the same data repeatedly.
- Latency and failure rates rise because one operation depends on too many intermediate components.

These signs are investigation leads, not automatic proof. For instance, a long chain may be necessary when each step performs security checks, transactions, audit logging, or coordinates a distinct system boundary. Understand the purpose of each step before merging.

## 8. Caution When Splitting into Microservices

Splitting a class into two modules in the same process differs from splitting into two networked services. When splitting into microservices, coordination costs rise substantially: every call can fail, time out, and require retries, authentication, versioning, and distributed observability.

If an order confirmation operation must synchronously call six tiny services in sequence, the response time and success probability of the entire flow depend on every hop. One slow or failing service can cause the whole operation to fail.

```mermaid
flowchart LR
    Client[Client] --> API[Order API]
    API --> A[Validation service]
    A --> B[Inventory service]
    B --> C[Pricing service]
    C --> D[State service]
    D --> E[Notification service]
```

Before extracting a service, determine:

- Does it have data or business rules that it owns independently?
- Does it need independent deployment, scaling, or security isolation?
- Can communication occur through stable contracts with appropriate granularity?
- Can synchronous calls be reduced via a more meaningful operation, an event, or an asynchronous workflow?
- Does the team have the capability to operate, monitor, secure, and handle errors across the new network boundary?

Do not split a service just because a class has few lines of code or a team wants to own a separate module name. Service boundaries should reflect business ownership and real operational needs.

## 9. How to Evaluate a Processing Chain

When an operation passes through many parts, map out a table for each hop:

| Hop | Questions to answer |
|---|---|
| Entry point | Which protocol conversions or input checks are actually needed? |
| Orchestrator | Which workflow does it own, or does it merely forward? |
| Domain component | Which rules and states belong to it? |
| Adapter/infrastructure | Which external details does it hide and how does it translate contracts? |
| Mapper/DTO | Does the conversion change semantics or protect a boundary? |
| Exit point | Which results, errors, and side effects must be published? |

For each hop, note inputs, outputs, decisions, side effects, reasons to change, and who owns it. Any hop without a distinct decision or boundary is a candidate to consider merging. Any hop protecting volatile external changes or critical consistency rules should be retained.

## 10. Refactoring Safely When Over-Decomposition Is Found

You do not need to rewrite the entire flow. You can improve it in small steps:

1. **Pick one problematic operation.** Use a flow that changes frequently, is hard to debug, or has many intermediate calls as a starting point.
2. **Map the current flow.** List each class, call, forwarded data, and side effect.
3. **Identify parts with the same reason to change.** Find steps implementing a single rule with high cohesion.
4. **Preserve valuable boundaries.** Do not merge adapters, repositories, security checks, or components with independent ownership just to reduce hop count.
5. **Merge redundant pass-through classes.** Bring related logic into a component with a clear name and responsibility; remove mappers or wrappers that add no value.
6. **Keep external contracts stable.** If external APIs or other modules depend on them, preserve signatures or provide compatibility shims during migration.
7. **Test observable behavior.** Verify outputs, errors, side effects, business ordering, and state rules.
8. **Re-evaluate after refactoring.** Compare flow length, forwarding points, scope of change, and independent testability.

For instance, if `ConfirmationDecisionFactory` merely converts `PENDING` to `CONFIRMED`, that rule can move into `Order.confirm()`. But if the factory executes a complex policy shared across multiple workflows with its own dedicated test cases, keeping it may be justified. Base decisions on responsibility and cohesion rather than naming.

## 11. Testing After Reorganization

Testing helps ensure that merging does not drop business rules and that keeping boundaries does not make the flow brittle.

| Test type | What it verifies | Example |
|---|---|---|
| Unit test | Rules inside the owning component work properly | `Order.confirm()` rejects canceled orders or orders without line items |
| Use-case unit test | Orchestration flow invokes contracts properly and handles results/errors | `ConfirmOrderService` saves the order after valid confirmation |
| Contract test | Boundaries with adapters or other modules remain meaningful | Repository saves and loads order states properly |
| Integration test | Retained separate parts collaborate properly | Confirming an order persists status in a test database |
| End-to-end test | Users complete the operation as expected | Clicking "Confirm" shows the order in the appropriate state |

Avoid writing tests for every wrapper merely to assert that the wrapper calls the next method. If a wrapper holds no decision or distinct contract, testing at that level locks down internal structure. Focus tests on behavior and boundaries worth protecting.

## 12. A Decision Example: Keep, Merge, or Split?

Suppose an order confirmation flow has three parts:

- `Order.confirm()` checks order status and updates order state.
- `InventoryReservation` reserves stock in the warehouse.
- `OrderRepository` persists changes.

These three parts have different responsibilities. You should not merge stock reservation into the `Order` entity if inventory is an independently owned component. Nor should you split `Order.confirm()` into multiple tiny services if those steps merely protect an internal state rule of the order.

A flow can be organized as follows:

```mermaid
flowchart TD
    Confirm[ConfirmOrderService]
    Order[Order.confirm]
    Inventory[InventoryReservation]
    Repository[OrderRepository]
    Confirm --> Order
    Confirm --> Inventory
    Confirm --> Repository
```

`ConfirmOrderService` orchestrates the use case; `Order` protects state rules; `InventoryReservation` owns stock reservation; the repository owns persistence. Each boundary has a reason to exist. If the workflow requires distributed handling and compensation when reservation fails, orchestration may need a meaningful workflow or saga. That is complexity arising from the domain, not intermediary classes added just to split code.

## Key Takeaways

Over-decomposition happens when an operation passes through many components whose hops do not own distinct responsibilities, rules, or change boundaries. This makes flows hard to follow, increases coordination overhead, and spreads changes across many files. Evaluate each hop by cohesion, coupling, reason to change, and contract value. Keep adapters, repositories, and meaningful domain boundaries; merge wrappers, mappers, or services that merely forward calls. Good design does not maximize the number of tiny components—it creates parts with clear responsibilities, strong internal cohesion, and collaboration through well-sized contracts.
