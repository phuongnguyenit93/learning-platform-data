# Organizing the Dependency Graph by Responsibility and Stability

## Objectives

A software system consists of many collaborating classes, packages, modules, and services. How components depend on one another forms a **dependency graph**. This graph directly affects how far a change can propagate, which components must be recompiled or re-released, and whether a development team can swap an implementation detail without modifying business policy.

Loose coupling design aims to reduce cascading impact when implementations change while keeping collaboration contracts clear. To achieve this, the dependency graph should be organized around two factors: **the responsibilities a component owns** and **the stability of the contracts a component provides**. Business code should rely on concepts and contracts with aligned reasons to change, while volatile details should sit at the edges and depend on stable contracts.

This lesson explains how to read a dependency graph, distinguish source-code dependency direction from runtime call flow, define boundaries by responsibility, evaluate stability, and detect cycles that hinder maintainability.

After this lesson, you will be able to:

- Describe a dependency graph and distinguish it from runtime call flow.
- Group packages or modules by clear responsibilities and ownership.
- Evaluate which components are more stable based on contracts, number of consumers, and change frequency.
- Direct dependencies from volatile details toward appropriate abstractions.
- Detect dependency cycles and choose strategies to break them.
- Verify architecture with diagrams, change scenarios, and boundary tests.

## 1. What Does a Dependency Graph Show?

A dependency graph represents components and the relationships one component must know about to compile, configure, or operate with another component. It can be represented as a directed graph:

- Each **node** represents a class, package, module, library, or service.
- Each **edge** represents a directed dependency relationship.
- Edge direction must be defined consistently. In this lesson, an edge `A → B` means A's source code or contract depends on B.

For example, if `CheckoutService` declares a field of type `PaymentGateway`, the package containing `CheckoutService` has a source-code dependency on the package defining `PaymentGateway`. If `StripeAdapter` implements `PaymentGateway`, the adapter also depends on that abstraction.

~~~mermaid
flowchart LR
    C[CheckoutService] --> P[PaymentGateway]
    S[StripeAdapter] --> P
    S --> SDK[Stripe SDK]
~~~

This graph shows that `CheckoutService` knows the `PaymentGateway` contract; `StripeAdapter` knows both the contract and the concrete SDK. The business component does not need to depend directly on the SDK.

Distinguish the **source-code dependency graph** from **runtime control flow**. In the example above, when checkout needs to process payment, `CheckoutService` invokes a method on `PaymentGateway`; the actual injected object may be `StripeAdapter`. Execution flow runs from checkout to the adapter, while source-code dependency direction can still point from the adapter toward the abstraction it implements. The two diagrams describe different aspects.

Do not use a single diagram to answer every architectural question. When checking change impact, examine source-code dependencies; when checking response times, examine runtime call flows; and when checking releases, examine deployment and version relationships.

## 2. Start Organizing the Graph from Responsibilities

A component should have a clear enough responsibility that developers know which data, rules, and behaviors fall under its ownership. Meaningful boundaries typically group elements that:

- Serve the same business capability or policy.
- Protect the same group of invariants.
- Share the same source of change decisions or ownership.
- Need to be reviewed and tested together when that policy changes.

For example, in an e-commerce system, responsibilities might include:

- Orders managing order state and state-transition rules.
- Payments managing authorization, capture, and refunds.
- Inventory managing stock levels and reservations.
- Notifications managing delivery of content via email or SMS.

These responsibilities collaborate in an order-placement use case, yet they do not have to belong to the same module. If everything is lumped into `OrderManager`, a change to email templates or payment providers could force editing and re-releasing the part that owns order rules.

A conceptual responsibility diagram:

~~~mermaid
flowchart TD
    UC[Place Order Use Case]
    O[Orders]
    P[Payments]
    I[Inventory]
    N[Notifications]
    UC --> O
    UC --> P
    UC --> I
    UC --> N
~~~

The use case coordinates collaboration. Each component still owns the policies and state belonging to it. The fact that a use case calls multiple components does not mean those components should be merged into a single module.

### 2.1. Do Not Group Only by Technical Layer

Splitting a project into `controllers`, `services`, and `repositories` packages can help organize code by technical role, but it does not necessarily create good responsibility boundaries. A `services` package may contain many unrelated policies; a `models` package may bundle data types from different domains.

As the system grows, consider organizing by business capability or domain, then using layers inside each boundary when they help clarify the architecture. For example:

~~~text
orders/
  domain/
  application/
  ports/
  adapters/

payments/
  domain/
  application/
  ports/
  adapters/

inventory/
  domain/
  application/
  ports/
  adapters/
~~~

This structure helps pinpoint where order, payment, and inventory rules are owned. It also helps restrict one module from directly accessing the internals of another.

Folder names are only a hint. Real boundaries must be protected by access modifiers, public APIs, dependency rules, and architecture tests. If every package can still import every other package, directory structure alone does not create separation.

## 3. Evaluating Component Stability

A stable component is one whose contract changes less frequently relative to the components that depend on it. Stability does not mean old, large, rarely developed, or never changing. A new API designed around a clear business concept can be more stable than a long-lived library that changes constantly.

When evaluating stability, check:

- **Change frequency:** does the contract or responsibility change often?
- **Number of consumers:** how many modules, teams, or systems must coordinate when it changes?
- **Level of control:** can the owner change both the provider and consumers at the same time?
- **Generality:** does the contract express a stable concept, or does it expose details of a specific vendor?
- **Compatibility cost:** can the contract be extended while still supporting older consumers?
- **Source of volatility:** do changes stem from business policies, technical platforms, or external organizations?

A vendor SDK library often fluctuates with external versions and decisions. A `PaymentGateway` contract designed around business needs can be more stable because it does not carry SDK-specific types and error codes.

Stability can also vary across parts of the same module. A payments module may have a stable business contract while the adapter connecting a specific provider changes frequently. Therefore, evaluate the specific component and specific contract rather than labeling an entire part of the system stable based solely on module name.

## 4. Directing Dependencies Toward Stable Contracts

The Stable Dependencies Principle is often stated as: a component should depend on components more stable than itself. If a module has many consumers and can rarely change without coordination, other modules should not depend deeply on its volatile details.

This principle helps limit how far a change in a volatile detail propagates through the graph. However, simply picking a package that looks stable and depending on it is not enough. The contract must be semantically stable and avoid exposing implementation structure.

For example, `CheckoutService` needs to process a payment. A design depending directly on the SDK:

~~~java
final class CheckoutService {
    private final StripeClient stripe;

    CheckoutService(StripeClient stripe) {
        this.stripe = stripe;
    }

    Receipt checkout(Order order) {
        StripeCharge charge = stripe.createCharge(
            order.total().minorUnits(),
            order.paymentToken()
        );

        return Receipt.from(order, charge.id());
    }
}
~~~

Business code depends on `StripeClient`, `StripeCharge`, and the SDK's money representation. When switching providers, business code must learn the new API.

An abstraction reflecting business needs can be placed at the boundary:

~~~java
public interface PaymentGateway {
    PaymentResult charge(Money amount, PaymentMethod method);
}
~~~

The checkout service depends on that contract:

~~~java
final class CheckoutService {
    private final PaymentGateway payments;

    CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }

    Receipt checkout(Order order) {
        PaymentResult result = payments.charge(
            order.total(),
            order.paymentMethod()
        );

        if (!result.approved()) {
            throw new PaymentRejectedException(result.reason());
        }

        return Receipt.from(order, result.reference());
    }
}
~~~

The adapter translates the business contract into concrete SDK calls:

~~~java
final class StripePaymentAdapter implements PaymentGateway {
    private final StripeClient client;

    StripePaymentAdapter(StripeClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        StripeCharge charge = client.createCharge(
            amount.minorUnits(),
            method.providerToken()
        );

        return mapToPaymentResult(charge);
    }
}
~~~

The source-code dependency graph becomes:

~~~mermaid
flowchart LR
    C[CheckoutService] --> P[PaymentGateway]
    A[StripePaymentAdapter] --> P
    A --> SDK[Stripe SDK]
~~~

`CheckoutService` still depends on payment capability. That dependency is essential for the business logic. What changed is that it depends on a contract defined by the application rather than vendor details. The adapter isolates the volatile part.

## 5. Applying Dependency Inversion to Invert Dependency Direction

The Dependency Inversion Principle (DIP) guides how to structure the relationship between high-level policy and low-level detail:

- High-level policy should not be dictated by low-level implementation details.
- Both policy and detail should rely on an appropriate abstraction.
- The abstraction expresses the consumer's needs rather than merely copying the provider's API.

In the payment example, `CheckoutService` holds business orchestration policy; the SDK is a technical detail. `PaymentGateway` is the contract the application needs. The adapter depends on both the contract and the SDK, translating between the two worlds.

**Dependency injection (DI)** provides concrete implementations for contracts at the application startup point. For example:

~~~java
PaymentGateway gateway =
    new StripePaymentAdapter(stripeClient);

CheckoutService checkout =
    new CheckoutService(gateway);
~~~

This startup point is commonly called the composition root. It is responsible for wiring components together and deciding which implementations are used in a given environment.

DIP and DI are related, not synonymous. DIP is a principle for directing dependency relationships; DI is a technique for supplying dependencies. Injecting `StripeClient` directly into `CheckoutService` still creates tight coupling even though the constructor receives the object from outside. The contract must be designed properly before DI can enable swapping implementations.

## 6. Organizing the Graph with an Inward-Pointing Rule

In layered or domain-oriented architectures, a common organization puts core policies on the inside and technical details on the outside.

For example, in an orders module:

- **Domain:** entities, value objects, and core business rules.
- **Application:** use cases orchestrating business flows and defining required ports.
- **Infrastructure/adapters:** databases, message brokers, external APIs, and port implementations.
- **Composition root:** configuring and wiring concrete implementations.

The source-code dependency graph can point like this:

~~~mermaid
flowchart TD
    INF[Infrastructure / adapters] --> APP[Application / use cases]
    INF --> DOM[Domain]
    APP --> DOM
    BOOT[Composition root] --> INF
    BOOT --> APP
~~~

In this model, Domain does not import Application or Infrastructure. Application can use Domain and define the contracts that use cases need. Infrastructure depends on those contracts to implement external connections.

Runtime call flow may go from Application to a port and then to an adapter. That is not a reason to invert source-code dependencies. The interface lives on the side that owns the need; the adapter on the outside implements the interface.

Not every project needs exactly four layers or the exact package structure in the example. What matters is keeping business policy free from depending on specific frameworks, databases, protocols, and vendors.

## 7. Avoiding Cycles in the Dependency Graph

A graph has a cycle when A depends on B, B depends on C, and C depends back on A. Cycles make components hard to understand and hard to change independently:

~~~mermaid
flowchart LR
    A[Orders] --> B[Payments]
    B --> C[Customers]
    C --> A
~~~

If `Orders` needs the `PaymentStatus` type, `Payments` needs to call `CustomerRepository` in `Customers`, and `Customers` imports `Order` to compute customer eligibility, the three modules are locked together. One change may require modifying and testing the entire group.

Common consequences include:

- Difficulty compiling, packaging, or releasing modules independently.
- Unclear ownership of rules and data types.
- Unit tests requiring setup of multiple modules or deep mocking.
- Small changes causing unpredictable cascading effects.
- Reusing one module pulling along the entire dependency cluster.

Several ways to break a cycle:

1. **Move the contract to the consumer side:** the module needing a capability defines an appropriate port, and the providing module implements it.
2. **Extract meaningful shared types:** if two sides genuinely share a stable concept, place that type in a small contract module with clear ownership.
3. **Use events or messages:** when the relationship fits change notifications or asynchronous processing, the emitter does not need to call the receiver directly.
4. **Merge components that lack an independent boundary:** if two modules always change and release together, splitting them may offer no benefit.

Do not solve every cycle by creating a `common` package containing all shared data types. An overgrown common package can become a new dependency hub. Extract only meaningful abstractions with clear change policies.

## 8. Measuring Coupling and Identifying Change-Propagation Hotspots

Several structural metrics can support graph analysis:

- **Fan-in:** the number of components depending on a component. High fan-in indicates many consumers; contract changes can have wide impact.
- **Fan-out:** the number of components a component depends on. High fan-out can make a component hard to test and sensitive when dependencies change.
- **Cycles:** groups of components reachable from one another along dependency edges. Cycles reduce separability.
- **Dependency depth:** the number of layers or modules to traverse to trace a behavior; excessive depth can obscure the flow of responsibility.

These metrics are signals to investigate, not absolute quality scores. A shared module with high fan-in can be a very well-designed stable contract. An orchestrating use case with moderate fan-out can also be reasonable. Combine metrics with change scenarios and ownership.

You can build an evaluation table:

| Component | Responsibility | Depends On | Consumers | Volatility | Questions to Check |
|---|---|---|---|---|---|
| Domain Order | Order rules and state | Stable domain types | Application, reporting via contracts | Low to medium | Does it import an SDK or ORM? |
| CheckoutService | Orchestrates checkout use case | Domain, PaymentGateway, InventoryPort | Application API | Medium | Does it own inventory or payment rules? |
| StripePaymentAdapter | Provider integration | PaymentGateway, Stripe SDK | Composition root | Higher | Do Stripe types leak outside? |
| OrderReadProjection | Serves order queries | Published events and schemas | Query API | Varies with read needs | Does it depend on another module's internal tables? |

Volatility must be determined from actual history and ownership. Do not label Domain "low" just because it sits in a `domain` folder; if business rules change frequently, that contract also needs versioning and compatibility management.

## 9. Separating Volatile Details from Stable Policy

Details that typically have high volatility include:

- External vendor SDKs and APIs.
- Web frameworks, ORMs, or storage libraries.
- Databases and schema layout.
- Environment configuration and authentication mechanisms.
- Deployment infrastructure, message brokers, or cloud services.
- Mechanisms for sending email, SMS, or push notifications.

Core policies typically describe the business rules the application must protect. To keep them stable across implementation changes:

- Define ports around use-case needs.
- Use business domain types instead of SDK-specific types.
- Translate data and errors inside adapters.
- Keep configuration and implementation instantiation in the composition root.
- Do not let persistence entities become public contracts if consumers do not need to know about them.
- Place contract tests at the boundary between abstractions and adapters.

An abstraction is valuable only when it clarifies a capability or policy. If an interface merely renames SDK methods while still exposing all SDK data types, it does not create a genuinely stable boundary.

## 10. Process for Reorganizing a Dependency Graph

When a module is hard to change or has many cycles, analyze it in sequence:

1. **Identify components and contracts:** list packages/modules, public APIs, and shared data types.
2. **State responsibilities:** which policies, state, or capabilities does each component own?
3. **Draw source-code dependency directions:** record edge A → B when A needs to import or know B's contract.
4. **Mark volatility:** based on change frequency, ownership, and number of consumers.
5. **Find risky edges:** where are volatile details directly imported or used by core policies?
6. **Find cycles:** identify mutually dependent module clusters and the reason for each edge.
7. **Redefine contracts:** move abstractions to the side owning the need, or extract meaningful stable contracts.
8. **Place adapters at the edges:** have adapters depend on abstractions and technical details.
9. **Re-check the graph:** confirm dependency direction, ownership, and releasability match goals.
10. **Protect with tests:** add architecture rules and contract tests to prevent cycles or backward dependencies from returning.

You do not have to reorganize the entire system at once. Pick one high-impact change flow, clarify its boundaries, and re-measure how many components must change afterward.

## 11. Testing and Enforcing Dependency Rules

Architecture must be checked continuously because one convenient import can introduce a backward dependency after boundaries are designed.

Useful types of checks include:

- **Unit tests:** test business policy with mocked/faked ports without starting real SDKs or databases.
- **Contract tests:** verify adapters adhere to port signatures and semantics.
- **Integration tests:** verify adapters communicate properly with external systems.
- **Architecture tests:** verify core packages do not depend on infrastructure packages, modules do not import another module's internals, and the graph has no forbidden cycles.
- **Build boundaries:** configure modules or packages so the compiler rejects disallowed dependencies.

Example architectural rules in descriptive form:

~~~text
domain:
  may_depend_on: []
  must_not_depend_on:
    - application
    - infrastructure
    - web-framework

application:
  may_depend_on:
    - domain
  must_not_depend_on:
    - infrastructure
    - vendor-sdk

infrastructure:
  may_depend_on:
    - application-ports
    - domain
    - vendor-sdk
~~~

These are illustrative rules; a project must map its actual packages and modules accurately. If a port lives in application, adapters can depend on application to implement the port. If a port belongs to domain, dependency direction must be adjusted according to contract ownership.

When testing architecture, check both import directions and allowed exceptions. Avoid creating overly broad blocklists that make valid code hard to implement. The goal is to protect chosen boundaries and keep changes localized.

## 12. Common Mistakes

**Organizing packages only by layer name.** A `controller/service/repository` structure does not by itself express business ownership. Check each module's responsibilities and change policies.

**Letting core policies depend on an SDK or framework.** Technical details can change by vendor. Place abstractions around application needs and translate in adapters.

**Confusing call direction with dependency direction.** Runtime flow can go from a use case to an adapter while the adapter's source code depends on an interface owned by the use case. Draw the right kind of graph for what you are analyzing.

**Creating a `common` package for everything.** A shared module without clear responsibility can become a place everything depends on. Share only genuinely stable types or contracts with clear owners.

**Breaking cycles by moving every interface into a central module.** This can create an overgrown contract module. Place abstractions where the need and responsibility belong.

**Treating high fan-in as bad.** A component used in many places may be a stable foundation. Risk depends on contract volatility and compatibility.

**Splitting modules while still sharing internal state.** Two modules with separate directories that access the same tables, entities, or global variables remain tightly coupled. Boundaries must control both data and behavior.

**Creating abstractions with no benefit.** Every interface and adapter increases the number of contracts to maintain. Add them only when they isolate change, express policy, or support independent deployment/implementation.

## Conclusion

The dependency graph should reflect responsibility ownership and point toward contracts with appropriate stability. Business components should rely on abstractions expressing their needs; volatile details implement abstractions at the edges; modules should have clear boundaries and avoid unnecessary cycles. Evaluate the graph using change scenarios, consumer counts, volatility, and coordination costs, then protect dependency direction with architecture and contract tests. Organizing dependencies this way limits how widely implementation changes spread while components continue collaborating through clear contracts.
