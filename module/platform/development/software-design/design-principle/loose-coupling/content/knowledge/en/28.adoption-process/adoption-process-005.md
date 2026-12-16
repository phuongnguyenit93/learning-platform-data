# Choosing Coupling-Reduction Techniques for Identified Problems

## Lesson Objectives

A system can apply many design techniques: encapsulation, interfaces, Dependency Inversion, dependency injection, events, adapters, composition, or architecture tests. However, applying a technique simply because it is popular does not guarantee coupling will decrease. A new interface might merely rename an old dependency; an event might turn a direct call into a distributed workflow that is hard to operate; an overly generic abstraction might make the contract harder to understand.

To pick the right technique, you must first identify the specific kind of dependency causing friction and its real impact. A service that knows too much about the database must be treated differently from two modules editing the same DTO, a class exposing internal state, or a flow that only works when steps run in a strict order.

In Loose Coupling design, the goal is to reduce ripple effects when implementations change while keeping collaboration contracts clear. This lesson helps you move from diagnosis to selecting techniques based on identified problems. After this lesson, you can:

- Classify coupling across dependency sources, data, state, lifecycle, temporal, and deployment boundaries.
- Choose encapsulation, interface segregation, DIP, DI, adapters, events, or architecture tests according to root causes.
- Distinguish techniques that address root causes from techniques that merely mask symptoms.
- Estimate trade-offs in complexity, testability, runtime, and operations.
- Select the smallest verifiable change and plan a safe migration.
- Validate effectiveness via boundary tests, architecture tests, and real change data.

## 1. Start from the Problem, Not from a Pattern Name

Suppose every time the database changes, multiple application services must be modified. You might immediately think of creating interfaces for every repository. Yet the true root cause could be that services call JDBC directly, domain models contain vendor types, transaction boundaries leak, or queries are embedded in business logic.

Before choosing a technique, state the problem in an observable form:

> When changing the persistence implementation, the order creation, order lookup, and refund use cases all require edits even though business contracts did not change.

This description is more useful than "the code has tight coupling" because it identifies:

- **Trigger:** changing the persistence implementation;
- **Affected parts:** three use cases;
- **Unexpected impact:** consumers must change despite unchanged contracts;
- **Desired behavior:** swap adapters without modifying business logic;
- **Evidence:** dependency graphs, historical diffs, test failures, and migration time.

### 1.1. Distinguish Symptoms from Root Causes

| Observable symptom | Possible root causes | What to verify |
|---|---|---|
| Changing database forces edits in multiple services | Business logic depends on JDBC/JPA or vendor types | Imports, constructors, method signatures, queries, and transactions |
| Consumers must implement unused methods | Interface bundles multiple capabilities | Method usage and implementations lacking support |
| Changing a DTO field updates many features | Data contract is too broad or semantics unclear | Which fields consumers actually use, who owns schema |
| One class changes for many kinds of requests | Multiple responsibilities or multiple reasons to change | Change sets and behavior groups inside the class |
| Modules A and B have a circular dependency | Contract placed wrongly or two responsibilities unseparated | Dependency graph and domain ownership |
| Tests require starting database/network | Dependency cannot be swapped at the boundary | Constructors, object creation, and test seams |
| Changing call order breaks the workflow | Temporal coupling or unclear state transitions | Preconditions, side effects, transactions, and retries |
| Splitting services makes debugging hard | Distributed boundary lacks observability | Traces, correlation IDs, logs, owners, and runbooks |

One symptom can have multiple causes. Do not choose a technique before checking at least one source, runtime, or change-history piece of evidence.

## 2. Classify the Type of Dependency to Reduce

Different techniques target different dimensions of coupling.

| Dependency type | Description | Common signs |
|---|---|---|
| Implementation coupling | Consumer knows concrete classes or implementation details | `new JdbcRepository()`, importing vendor SDKs |
| Interface coupling | Contract is overly broad or unstable | Consumers forced to depend on unused methods |
| Data coupling | Components share an overly large schema/DTO | Changing one field forces edits across features |
| State coupling | Multiple components read/write mutable state | An object is mutated in many places, order-dependent bugs |
| Temporal coupling | Operations must run in an implicit order or timing | B must wait for A without contract stating it |
| Lifecycle coupling | Components co-own/close shared resources | Consumer closes a shared connection pool |
| Framework coupling | Domain/application depends on a framework | Framework annotations or APIs appear in domain |
| Deployment coupling | Parts must release or scale together | Version lockstep, synchronized rollouts required |
| Diagnostic coupling | Investigating issues requires understanding internals of many parts | No unified correlation, ownership, or logging |

You do not need to eliminate every dependency. A stable, meaningful dependency expressed through a clear contract may be necessary. The goal is removing dependencies misaligned with responsibilities and boundaries.

## 3. Technique Selection Matrix by Problem

The following table serves as a starting point for selecting solutions. Read it alongside your system's evidence and constraints.

| Identified problem | Technique to consider first | Supporting techniques | What to avoid |
|---|---|---|---|
| Class exposes internal state or structure | Encapsulation, immutable values | Narrow public API, module visibility | Adding an interface without hiding state |
| Business logic depends on concrete implementation | DIP, port/abstraction at the right boundary | Constructor DI, adapter | Merely replacing `new Concrete()` with `new Factory()` in the same class |
| Consumer depends on many unused methods | Interface Segregation | Role interfaces, consumer-specific contracts | Mechanically creating one interface per method |
| Framework/vendor leaks into domain | Adapter and dependency direction | Module boundaries, architecture rules | Letting domain import SDK then wrapping with an interface name |
| Many features edit a shared DTO | Small contracts per capability | Mapping/projection, schema versioning | Creating a new composite DTO in `common` |
| Many components mutate the same object | Encapsulation, clear ownership, immutable messages | Commands/queries, events, transactions | Sharing the mutable object more broadly |
| Two modules depend on each other cyclically | Reposition abstraction/ownership | Events or module contracts | Adding a `shared` package holding everything |
| Consumer instantiates its own dependencies | Dependency Injection | Composition root, factory when runtime choice needed | Service Locator or global registry |
| Workflow relies on implicit ordering | State machine/explicit orchestration | Events, idempotency, retry policy | Switching to async without designing recovery |
| Rules are repeatedly violated | Architecture tests/build rules | Code review checklists | Only writing rules in documentation |
| Hard to diagnose after splitting processes | Structured logs, metrics, tracing | Correlation IDs, SLOs, runbooks | Splitting more services before building operational capability |

## 4. Encapsulation: Choose When Structure or State Leaks

Encapsulation fits when consumers know too much about how an object stores data or executes behavior. If a class exposes fields, mutable collections, or arbitrary state-mutating methods, any consumer can accidentally couple to internal structure.

### 4.1. Before: State Accessed Directly

```java
public class ShoppingCart {
    public List<CartItem> items = new ArrayList<>();
    public Money total;
}

// Consumer modifies structure directly and recalculates total.
cart.items.add(item);
cart.total = calculateTotal(cart.items);
```

Consumers know the cart uses a `List`, know how totals are stored, and take responsibility for keeping both fields consistent. An internal change from `List` to another structure can impact many call sites.

### 4.2. After: Object Owns the Invariant

```java
public final class ShoppingCart {
    private final List<CartItem> items = new ArrayList<>();

    public void add(CartItem item) {
        items.add(Objects.requireNonNull(item));
    }

    public List<CartItem> items() {
        return List.copyOf(items);
    }

    public Money total() {
        return items.stream()
            .map(CartItem::subtotal)
            .reduce(Money.zero(), Money::add);
    }
}
```

The object controls how state changes and exposes an unmodifiable view of its internal collection. Consumers rely on published behavior and values rather than manipulating structure directly.

### 4.3. When to Choose Encapsulation

- Consumers access fields or mutable collections directly.
- Multiple places maintain the same invariant independently.
- Changing data structures triggers unnecessary edits elsewhere.
- A class can protect its rules through domain-named methods.

Encapsulation does not fix coupling between two independent services if the collaboration contract is still wrong. It protects boundaries inside an object or module.

## 5. DIP and Port/Adapter: Choose When Dependency Direction Is Wrong

Dependency Inversion fits when high-level policies depend directly on infrastructure details or volatile implementations. Abstractions should belong to the policy/consumer side that needs them; concrete adapters implement those contracts.

### 5.1. Before: Use Case Depends on Concrete Database

```java
public final class PlaceOrderService {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();

    public void place(Order order) {
        orders.insert(order);
    }
}
```

The use case creates and depends on the JDBC repository. Swapping databases or testing without JDBC affects the use case.

### 5.2. After: Abstraction Owned by Application

```java
public interface OrderStore {
    void save(Order order);
}

public final class PlaceOrderService {
    private final OrderStore orders;

    public PlaceOrderService(OrderStore orders) {
        this.orders = orders;
    }

    public void place(Order order) {
        orders.save(order);
    }
}

public final class JdbcOrderStore implements OrderStore {
    @Override
    public void save(Order order) {
        // Map domain data and persist with JDBC.
    }
}
```

Application defines the port the use case needs. The JDBC adapter depends on that contract. The composition root wires both sides together.

### 5.3. When to Choose DIP

- Business policies import database, filesystem, HTTP SDK, or framework code.
- Implementations vary by environment/provider.
- Unit tests cannot replace dependencies with fakes without editing production code.
- The dependency graph points from stable modules toward detail modules.

Do not create interfaces for every class. Create abstractions at boundaries with volatility, multiple valid implementations, or clear dependency-control needs.

## 6. Dependency Injection: Choose When Consumers Create Collaborators

DIP governs contract ownership and dependency direction; Dependency Injection governs how implementations are supplied to consumers. If a class calls `new` for repositories, gateways, or clocks, constructor injection is usually the most direct fix.

```java
public final class CheckoutService {
    private final PaymentGateway payments;
    private final OrderStore orders;

    public CheckoutService(PaymentGateway payments, OrderStore orders) {
        this.payments = payments;
        this.orders = orders;
    }
}
```

The composition root instantiates concrete adapters and passes them into the service. If selection depends on runtime data, inject a factory. Avoid injecting an entire application context and letting services look up dependencies themselves.

### 6.1. Distinguishing DI and Factory

| Situation | Appropriate approach |
|---|---|
| One implementation selected at application startup | Constructor DI from composition root |
| Implementation selected per request/format/tenant | Inject a factory or resolver with a clear contract |
| Simple domain value objects | Instantiate directly via constructor/static factory |
| Consumer fetches beans from a global registry | Refactor to explicit dependencies |

A factory is unnecessary if it merely wraps a fixed `new` call with no decision logic, lifecycle handling, or variation.

## 7. Interface Segregation: Choose When Contracts Are Overly Broad

If consumers must depend on methods they do not use, group methods by capability or caller role.

### 7.1. Before: One Interface with Many Capabilities

```java
public interface CustomerOperations {
    BillingDetails billingDetails(CustomerId id);
    ShippingDetails shippingDetails(CustomerId id);
    SupportTier supportTier(CustomerId id);
    MarketingPreferences marketingPreferences(CustomerId id);
}
```

Billing only needs billing details yet depends on the entire contract. A change for marketing may force billing to recompile and retest.

### 7.2. After: Role Interfaces

```java
public interface BillingCustomerReader {
    BillingDetails billingDetails(CustomerId id);
}

public interface ShippingCustomerReader {
    ShippingDetails shippingDetails(CustomerId id);
}
```

One adapter can implement multiple role interfaces; each consumer injects only the role it needs. Do not split every method into a separate interface if those methods together form one cohesive capability.

### 7.3. When to Use ISP

- Multiple implementations throw `UnsupportedOperationException` or use no-ops.
- Consumers use only a small subset of an interface.
- Methods have different owners or reasons to change.
- Mocks/fakes must implement many unrelated behaviors.

## 8. Adapter: Choose When Vendor/Framework Details Leak Across Boundaries

Adapters fit when the system must collaborate with an external library, SDK, database, or protocol without letting domain/application code depend directly on its types.

```java
public interface PaymentPort {
    PaymentResult authorize(PaymentCommand command);
}

public final class AcmePaymentAdapter implements PaymentPort {
    private final AcmeSdkClient client;

    public AcmePaymentAdapter(AcmeSdkClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult authorize(PaymentCommand command) {
        AcmeResponse response = client.charge(
            command.amount().value(),
            command.currency().code()
        );
        return mapToApplicationResult(response);
    }
}
```

The adapter translates vendor types, errors, and semantics into the application contract. If the SDK changes, mapping code updates while consumers stay unchanged.

Choose an adapter when:

- SDK/vendor types appear in domain/application public signatures;
- vendor errors or responses are passed raw across multiple layers;
- swapping providers forces edits across many consumers;
- protocols or serialization need isolation.

An adapter does not by itself fix overlapping data ownership between two modules or unclear business contracts. Fix data boundaries as well when those are the real cause.

## 9. Events and Messages: Choose When Synchronous Collaboration Is Unnecessary

Events fit when a component announces something that happened and other consumers need to react independently. They reduce direct calls and let consumers evolve independently, at the cost of temporal coupling, eventual consistency, and operational overhead.

For example, after an order is confirmed, notification can send an email. The order use case does not need to wait for the email to finish sending before returning a result.

```mermaid
flowchart TD
    O[Order Application] -->|publish OrderConfirmed| B[Event Broker]
    B --> N[Notification Consumer]
    N --> E[Email Provider]
    B --> A[Analytics Consumer]
```

### 9.1. Choose Events When

- the publisher does not need to know the list of consumers;
- consumers can process independently;
- outcomes can be eventually consistent;
- subscribers need to scale out without modifying the publisher;
- retry, idempotency, observability, and ownership mechanisms exist.

### 9.2. Do Not Choose Events Just to Dodge an Interface

If a consumer needs a synchronous response to decide the next business step, events can make the contract harder to follow. If an email must be confirmed sent before confirming an order, preserve that semantics explicitly; switching to an event and returning success early changes behavior.

### 9.3. Transactional Outbox and Delivery Semantics

If an order is saved to the database but publishing the event fails, state becomes inconsistent. A transactional outbox records both the business change and the event record in the same transaction; a background publisher dispatches the outbox afterward.

Consumers need idempotency because brokers can deliver messages multiple times. Events are not automatically exactly-once end-to-end.

## 10. Data Boundaries: Choose When Schemas or Shared Objects Are Too Broad

If multiple features edit one DTO or entity, determine which data is genuinely part of a shared contract and which belongs solely to a consumer.

### 10.1. Consumer-Specific Projections

```java
public record BillingCustomerView(
    String legalName,
    PostalAddress billingAddress
) {}

public record ShippingRecipientView(
    String recipientName,
    PostalAddress deliveryAddress
) {}
```

Billing and shipping have separate projections. `PostalAddress` should only be shared if both sides share identical semantics and stable ownership.

### 10.2. Prefer Immutable Values When Sharing Data

If consumers need the same values without sharing a mutable object, use immutable value objects or message snapshots. Sharing immutable values reduces coupling caused by state mutations.

### 10.3. Do Not Split Data Mechanically

Creating separate DTOs for every endpoint can duplicate semantics and cause rules to drift apart. Share a small contract when consumers truly need the same concept. Split when access permissions, lifecycles, ownership, or reasons to change differ.

## 11. State and Temporal Coupling: Choose Techniques by Invariant

If multiple components mutate a shared object, start by establishing ownership and invariants. Encapsulation, command methods, immutable values, or transactions may fit better than turning every action into an event.

If the problem is execution ordering, model the workflow/state machine and transition conditions. Events or orchestration should only be chosen after defining retries, timeouts, duplicates, and compensation.

| Problem | Typically suitable technique | Mandatory verification |
|---|---|---|
| Multiple places mutate the same object | Encapsulation, aggregate ownership | Invariants hold after every operation |
| Shared state across threads | Immutable data, concurrency control | Race conditions and visibility |
| Implicit method call order dependency | Explicit state machine/API | Invalid transitions rejected |
| Workflow across multiple services | Orchestration/events with durable state | Retries, idempotency, timeouts, compensation |
| Resource closed by wrong owner | Lifecycle boundary/managed resource | No leaks, no double-close |

## 12. Architecture Tests: Choose When Rules Break Repeatedly

If the team has agreed on dependency directions yet new changes keep importing adapters into domain code, documentation and code reviews are not enough. Turn the rule into an automated check.

Example with ArchUnit:

```java
@ArchTest
static final ArchRule domainMustNotDependOnAdapters =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter..");
```

Architecture tests fit for protecting package boundaries, layer directions, cycles, and public APIs. They do not replace contract tests for runtime behavior or integration tests for networking.

Choose architecture rules when:

- structural rules are clear and stable;
- violations are detectable from source/bytecode/dependency graphs;
- the team wants early build failures rather than catching issues in review or production.

Do not write vague or overly broad rules. Rules need subject, relation, target, direction, scope, and managed exceptions.

## 13. When Should You Split Processes/Services?

If the problem is simply implementation coupling inside one application, interfaces/adapters/DI are usually enough. Splitting processes should only be considered when there are clear gains in ownership, scaling, isolation, security, or release autonomy.

### 13.1. Signals That May Justify a Deployment Boundary

- the capability has significantly different workload or scaling needs;
- teams have independent ownership and release schedules;
- fault or resource isolation is needed;
- distinct security/network boundaries are required;
- contracts between capabilities are sufficiently stable;
- the organization has operational capability for telemetry, on-call, and recovery.

### 13.2. Costs to Account For

- network latency and failures;
- timeouts, retries, idempotency, and eventual consistency;
- distributed tracing, correlation IDs, and log retention;
- deployment, secrets, configuration, and version compatibility;
- dashboards, alerts, runbooks, and incident ownership.

If the only benefit is "the code looks more separated," keeping a modular monolith and enforcing module boundaries may be the better choice.

## 14. Choose Just Enough Abstraction

Abstraction reduces coupling when it expresses a stable contract and hides details likely to change. It increases complexity when there are no alternative consumers, no real variation, or when it only passes dependencies through extra layers.

### 14.1. Signs of Useful Abstraction

- at least one boundary genuinely needs implementation swapping or test doubles;
- abstraction names express capability/domain concepts;
- consumers see only needed operations;
- implementation details stay in adapters;
- contracts have clear semantics, errors, and lifecycles.

### 14.2. Signs of Excessive Abstraction

- an interface has a single implementation and hides no volatility;
- a factory always returns one fixed class;
- every method gets its own interface even though they are always used together;
- consumers go through multiple wrappers just to invoke one operation;
- debugging requires jumping across many layers with no boundary benefit.

There is no rigid rule that an interface may only have one implementation or must have at least two. Evaluate the abstraction's reason to exist and the cost it introduces.

## 15. Evidence-Based Technique Selection Process

### Step 1: Describe the Change Causing Ripple Effects

Record the trigger, affected components, unexpected edits, and test/release impact.

### Step 2: Gather Evidence

Inspect dependency graphs, calls/imports, public signatures, change history, test failures, and runtime behavior. If the issue only appears in operations, gather traces/logs/metrics and incident timelines.

### Step 3: Identify Coupling Types

Classify as implementation, interface, data, state, temporal, lifecycle, framework, deployment, or diagnostic coupling. Multiple types may occur together.

### Step 4: Identify Invariants and Ownership

Ask who owns the data/rules, what must stay consistent, and what consumers need to know. Never split an invariant just to reduce import counts.

### Step 5: Pick the Smallest Technique Addressing the Root Cause

For instance: encapsulation for exposed state; ISP for overly broad contracts; DIP/adapters for wrong dependency directions; DI for mixed object creation; events for independent reactions; architecture tests for repeatedly broken rules.

### Step 6: Write the Contract Before Changing Implementations

Define inputs/outputs, error semantics, consistency, lifecycle, authorization, and compatibility. For async boundaries, add delivery/retry/idempotency.

### Step 7: Refactor One Representative Path

Pick a high-signal use case, establish the boundary, migrate the consumer, and preserve behavior. Avoid changing the whole system at once when it can be staged.

### Step 8: Test at the Right Boundaries

Run consumer unit tests with fakes, contract tests for adapters, architecture tests for dependency rules, and integration tests for wiring/networking as needed.

### Step 9: Measure Outcomes and New Costs

Compare modules edited, tests affected, coordination effort, release coupling, latency, errors, operations, and complexity.

### Step 10: Update Rules and Documentation

Document boundaries, owners, rationale, trade-offs, and revisit triggers. If appropriate, add architecture rules to protect the decision.

## 16. Synthesis Example: Selecting Techniques for an Ordering System

Suppose the team discovers four issues:

1. `PlaceOrderService` directly instantiates `JdbcOrderRepository`.
2. `OrderController` receives an `OrderOperations` interface with many unused methods.
3. Notifications are sent inside the order placement transaction and slow down requests.
4. The domain package imports JPA annotations.

Do not apply a single pattern to all four issues.

| Issue | Diagnosis | Selection | Verification |
|---|---|---|---|
| Direct JDBC repository instantiation | Implementation and creation coupling | Port + DIP + constructor DI + adapter | Unit tests with fakes; swapping adapter leaves use case untouched |
| Multi-method interface | Consumer depends on unused capabilities | Split role interfaces per ISP | Compile/test consumer with only needed contract |
| Email slows request | Notification does not need to be synchronous with order response | Event/outbox if semantics allow | Test outbox, idempotent consumer, workflow completion |
| Domain imports JPA | Framework coupling and wrong dependency direction | Persistence adapter + mapping; architecture rule | ArchUnit fails if domain depends on JPA |

### 16.1. Improved Flow

```mermaid
flowchart TD
    C[Order Controller] --> A[Place Order Use Case]
    A --> P[OrderStore Port]
    P -.implemented by.-> R[JPA Order Adapter]
    A --> O[Outbox Port]
    O -.implemented by.-> D[Database Outbox Adapter]
    D --> W[Outbox Publisher]
    W --> B[Message Broker]
    B --> N[Notification Consumer]
    N --> E[Email Adapter]
```

The diagram shows distinct boundaries. Domain does not know JPA; application depends on ports; email runs asynchronously if business rules allow. Each boundary has its own contract and tests.

### 16.2. Decisions Still Required

- If email fails permanently, what state does the order remain in?
- Must email be sent before returning a response?
- How does the outbox publisher retry and how do consumers prevent duplicates?
- Who owns email templates and event schemas?
- Does notification need a separate process now, or can a worker run inside the same application first?

These questions show that technique selection always ties to semantics and operational capability, not just code structure.

## 17. Evaluating Trade-Offs Before Accepting a Solution

| Criterion | Question to answer |
|---|---|
| Coupling reduced | Which specific dependencies were removed or stabilized? |
| Cohesion | Are methods/data better aligned with one responsibility afterward? |
| Contract | Do consumers and providers agree on semantics? |
| Testability | Can consumers/adapters be tested independently at the right boundary? |
| Complexity | Were new types, layers, configs, queues, or state machines added? |
| Runtime | How do latency, memory, throughput, and resource usage change? |
| Failure | Are new timeouts, retries, duplicates, partial failures, or recovery paths introduced? |
| Operations | Who owns alerts, dashboards, runbooks, and deployments? |
| Migration | Can consumers migrate incrementally while keeping compatibility? |
| Reversibility | If the solution underperforms, can it be rolled back or simplified? |

### 17.1. Prefer Reversible Changes

Creating internal ports, injecting dependencies, or adding architecture tests can usually be done incrementally. Splitting databases or services is harder to reverse because data, ownership, and operations have changed.

When evidence is insufficient, run small measurable experiments. Do not commit to a full distributed architecture just to test a boundary.

### 17.2. Measure Results by Change Impact

After refactoring, track:

- number of files/modules modified for the same kind of change;
- number of consumers affected even when their used contract did not change;
- number of tests edited due to implementation details;
- review, release, and coordination time;
- defects from contract mismatches or duplicate side effects;
- operational complexity and diagnosis time.

Reducing interface counts or lines of code is not the end goal. Results should show better changeability while preserving correct behavior.

## 18. Common Mistakes When Choosing Techniques

- **Choosing patterns before diagnosing:** creating factories or interfaces when the cause is data ownership or state leakage.
- **Using one technique for every problem:** DIP does not fix temporal coupling; events do not fix overly broad interfaces.
- **Creating abstractions without boundaries:** interfaces merely renaming concrete classes and still leaking vendor types.
- **Over-splitting:** too many interfaces, adapters, and wrappers make flows harder to follow.
- **Using events to dodge communication:** consumers need responses, yet publishers do not wait for outcomes.
- **Splitting processes too early:** adding networking, telemetry, deployment, and on-call without clear independence benefits.
- **Sharing composite DTOs:** every feature stays bound to one schema with many reasons to change.
- **Sharing mutable state:** multiple components can still break one another's invariants.
- **Ignoring lifecycle management:** DI containers instantiate objects without clear resource closing or scoping.
- **Writing only unit tests:** contracts or boundary wiring go unverified.
- **Writing only architecture tests:** structure is valid while runtime semantics remain broken.
- **Not measuring before/after:** unknown whether coupling actually dropped or merely shifted elsewhere.
- **Omitting ownership:** contracts gain multiple consumers with no one accountable for evolution.

## 19. Technique Selection Checklist

- [ ] Is the problem described by trigger, affected parts, and unexpected impact?
- [ ] Is there evidence from dependency graphs, change history, tests, or runtime?
- [ ] Is the primary coupling type classified?
- [ ] Are invariants and data/rule owners identified?
- [ ] Is encapsulation sufficient to protect state or internal structure?
- [ ] Is DIP/port needed because policies depend on implementations?
- [ ] Does DI resolve consumers instantiating their own dependencies?
- [ ] Is ISP appropriate because consumers are forced onto unused methods?
- [ ] Is an adapter needed to isolate framework/vendor types?
- [ ] Do events truly match asynchronous semantics and eventual consistency?
- [ ] Can architecture tests protect the agreed rules?
- [ ] Does the solution add runtime, lifecycle, or operational costs?
- [ ] Are contracts, errors, timeouts, retries, idempotency, and versioning clear?
- [ ] Can it roll out incrementally and roll back safely?
- [ ] Which tests and metrics prove coupling decreased?

## 20. Conclusion

No single technique solves every kind of coupling. Identify the exact dependency causing ripple effects: exposed state needs encapsulation; policy depending on implementation needs DIP and ports; consumers creating collaborators need DI; overly broad interfaces need ISP; framework/vendor leaks across boundaries need adapters; independent reactions can use events; repeatedly broken architectural rules need architecture tests. For every choice, check semantics, ownership, trade-offs, operability, and migration costs. Pick the smallest change addressing the root cause, and verify with tests and before/after data. Good loose-coupling design has just-enough boundaries, clear contracts, and allows implementation changes without dragging unrelated components along.
