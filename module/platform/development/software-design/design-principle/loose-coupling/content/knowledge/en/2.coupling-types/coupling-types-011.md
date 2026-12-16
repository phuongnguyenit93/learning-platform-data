# Distinguishing Static, Runtime, and Business Dependencies

When evaluating coupling between components, looking solely at import statements or class diagrams is not enough. A module can depend on another module in source code, require a specific object or service at runtime, and simultaneously rely on business rules not fully expressed by technical contracts. These three aspects are commonly called **static dependency**, **runtime dependency**, and **business dependency**.

They describe three distinct questions:

- **Static dependency:** During compilation, packaging, or source-code analysis, which components does this component need to know about?
- **Runtime dependency:** When executing a workflow, which objects, services, or resources must this component call, receive, or coordinate with?
- **Business dependency:** For this component's behavior to be meaningful and rule-compliant, which business assumptions, policies, or sequences does it rely on?

All three dependency types can coexist in a single flow. They are not mutually exclusive choices. An interface can reduce static dependency on an implementation class, Dependency Injection can control the object used at runtime, yet two services can still share a business dependency on the same definition of order status. To reduce coupling effectively, all three aspects must be identified accurately.

## 1. Static Dependency: Relationships Visible in Source Code and Build Structure

A static dependency is a relationship that developer tools can detect from source code, type declarations, compiler configurations, or module/package graphs before the program runs. A class calling another class's method, a module importing another module's package, or a project declaring a required library to compile all create this kind of dependency.

For example, an order service directly instantiates a concrete implementation class:

~~~java
import com.acme.payment.StripePaymentClient;

public final class CheckoutService {
    private final StripePaymentClient paymentClient =
            new StripePaymentClient();

    public void checkout(Order order) {
        paymentClient.charge(order.total());
    }
}
~~~

`CheckoutService`'s source code knows the name and API of `StripePaymentClient`. It therefore has a direct static dependency on the payment package and provider implementation class. Changing SDKs or reorganizing packages may require modifying and recompiling this code.

Static dependencies do not come only from imports. Common forms include:

- Declaring fields, parameters, return types, or inheriting from a concrete class.
- Directly calling functions or constructors from another module.
- Declaring a library, module, or package version in build configuration.
- Sharing internal data structures that force one module to know another module's structural details.

### Why Care?

Static dependencies expose the system's dependency structure. If business modules directly reference many infrastructure modules, changes in those modules can propagate into business source code. The dependency graph can also become hard to follow, introduce dependency cycles, or force rebuilding large parts of the system for a small change.

One way to reduce static dependencies is having the consumer depend on an abstraction describing its needs:

~~~java
public interface PaymentGateway {
    PaymentResult charge(Money amount);
}

public final class CheckoutService {
    private final PaymentGateway paymentGateway;

    public CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    public void checkout(Order order) {
        paymentGateway.charge(order.total());
    }
}
~~~

`CheckoutService` needs to know only the `PaymentGateway` contract. An adapter using Stripe can implement this contract in an integration module. Depending on project layout, the business module still has a static dependency on the module holding the interface, yet does not need to reference `StripePaymentClient`.

The aim is not to erase every static dependency. Source code still needs data types and contracts to compile. The goal is pointing dependencies toward stable abstractions meaningful to the consumer and avoiding letting business policy depend directly on infrastructure details.

> **Terminology note:** "Static" here refers to relationships determinable from source-code or build structure. It is not synonymous with the `static` keyword in Java, C#, or another programming language, nor does it refer only to static linking by a linker.

## 2. Runtime Dependency: Relationships Appearing During Program Execution

A runtime dependency is an object, service, resource, or execution condition that a component needs to complete its work while the program is running. It can be an in-memory object, database connection, HTTP service, message queue, filesystem, clock, or dynamically discovered service.

For example, `CheckoutService` receives `PaymentGateway` via its constructor. At application startup, the composition root creates a concrete adapter and passes it in:

~~~java
PaymentGateway gateway = new StripePaymentAdapter(stripeClient);
CheckoutService checkoutService = new CheckoutService(gateway);
~~~

In source code, `CheckoutService` statically depends on the `PaymentGateway` interface. During this production run, the actual object invoked is `StripePaymentAdapter`. In a test, the application can pass `RecordingPaymentGateway`. Thus, one static contract can be realized by different runtime objects.

Runtime dependencies also exist across processes or services:

~~~mermaid
flowchart LR
    A[Checkout Service] -->|HTTP request| B[Payment Service]
    A -->|SQL query| C[(Order Database)]
    A -->|publish event| D[Message Broker]
~~~

This diagram illustrates collaborations when the checkout flow executes. A service can compile successfully yet still fail to complete its work if Payment Service is unavailable, credentials expire, the database is unreachable, or the broker rejects messages.

### Common Forms of Runtime Dependencies

| Dependency Form | Example | Concerns to Manage |
| --- | --- | --- |
| In-memory objects | Service calling an injected Repository | Lifecycle, shared state, object graph configuration |
| Networked services | Calling Payment API or Identity Service | Timeouts, retries, authentication, network failures, API versions |
| Storage resources | Reading database, files, or object storage | Connections, transactions, permissions, availability |
| Asynchronous messaging | Publishing events through a message broker | Ordering, duplicate delivery, error handling, consistency |
| Dynamically loaded dependencies | Plugins or implementations resolved via config | Compatibility, configuration, missing-implementation errors |

### What Does Dependency Injection Help Control?

Dependency Injection (DI) supplies required objects from outside the consuming component. As a result, creating and configuring the object graph is more centralized; components do not look up or instantiate every service they need themselves.

DI helps control **how dependencies are supplied**, yet does not automatically make all runtime dependencies safe. The application still must manage timeouts, retries, transactions, connection lifecycles, availability, and error handling. An injected service can still be a runtime failure point if the underlying system is down.

For testing, fakes or stubs can be passed in place of real services. For deployment, the composition root or DI container selects adapters based on environment configuration. This wiring lets implementations change without altering consumer logic, provided the new implementation honors the contract.

## 3. Business Dependency: Relationships of Meaning and Rules

A business dependency is a reliance on rules, policies, concepts, or business assumptions of a domain. This relationship may not be obvious from imports, data types, or API calls. A component can communicate technically with full success yet still yield wrong results if two sides hold different understandings of status, sequence, or data meaning.

Consider an ordering workflow:

1. The system checks inventory.
2. The system reserves the needed quantity.
3. The system executes payment.
4. When payment succeeds, the order is confirmed.
5. If payment fails, the system releases reserved stock.

`CheckoutService` may call `InventoryService` and `PaymentService` using completely stable APIs. Yet it still relies on a critical business rule: stock must be reserved before payment, and reservations must be released if the transaction fails. If `InventoryService` changes what "reserved" means without updating `CheckoutService`, the integration can still return HTTP 200 while the sales process breaks.

Other examples of business dependencies:

- An invoicing service assumes every order is already confirmed before issuing an invoice.
- Revenue reporting treats "paid" as settled funds, whereas the payment service uses that status for "authorized" funds.
- A shipping service assumes delivery addresses have already been verified and normalized.
- Two systems interpret time zones, currency units, rounding rules, revenue recognition timing, or business-day calculations differently.
- A workflow requires notifications to be sent only after a transaction commits, yet the notification sender reads uncommitted data.

These examples show that technical contracts must describe semantics adequately. An API declaring only field names, data types, and HTTP status codes may fail to explain what a state represents, when it becomes effective, or what the caller may do next.

### Why Are Business Dependencies Easy to Miss?

Business dependencies often reside in workflow docs, inter-team conventions, data interpretations, or scattered conditional checks. They can exist even when two components never import each other and never call each other directly.

For example, a reporting service consumes an `OrderPaid` event from a broker. Technically, it depends only on the event schema and the broker. Business-wise, it also depends on the meaning of `OrderPaid`: is the event emitted when payment is authorized, when funds are settled, or when the order is confirmed? If producer and consumer disagree, reporting data can be wrong even though messages are sent and received cleanly.

To reduce this type of dependency, teams need to clarify:

- Domain vocabulary: what exact meanings do "placed", "reserved", "paid", and "completed" carry?
- Business invariants: which conditions must always hold, such as never confirming an order if payment is declined?
- Data ownership: which component is the authoritative source for a state or policy?
- Lifecycle and order: when do events occur, can they arrive late or duplicated, and how must consumers handle them?
- Error behavior: which operations require compensation, retries, or intervention?

Contracts can be expressed through domain data types, versioned event schemas, API documentation, invariant rules, contract tests, and end-to-end workflow tests. The aim is to make shared meaning explicit and verifiable.

## 4. Comparing the Three Dependency Types

| Criterion | Static Dependency | Runtime Dependency | Business Dependency |
| --- | --- | --- | --- |
| Primary question | What does source code/build need to know? | What objects or resources are needed during execution? | What rules or assumptions does behavior rely on? |
| When easiest to spot | Reading code, build configs, module graphs | Initializing and observing runtime flows | Analyzing domain, workflows, and data semantics |
| Signs | Imports, type references, packages, libraries | Method calls, DB access, HTTP, events, resources | Business sequence, invariants, statuses, domain conventions |
| Risk when tightly coupled | Changes spread across modules, cycles, complex builds | Hard to swap environments, integration failures, hard to test and operate | Broken workflows, wrong data, or conflicting interpretations of outcomes |
| How to control | Abstractions, module boundaries, dependency rules | DI, adapters, timeouts, retries, observability, integration tests | Shared domain language, semantic contracts, ownership, workflow tests |

You can picture an ordering flow across three observation layers:

~~~mermaid
flowchart TB
    subgraph S["Static dependency"]
        S1[Checkout module] --> S2[PaymentGateway interface]
    end
    subgraph R["Runtime dependency"]
        R1[CheckoutService instance] --> R2[Stripe adapter]
        R1 --> R3[Order repository]
    end
    subgraph B["Business dependency"]
        B1[Reserve stock] --> B2[Process payment]
        B2 --> B3[Confirm order]
        B2 -->|Failure| B4[Release stock]
    end
~~~

The diagram separates the three views for analysis; in a real system, they interlock. The `PaymentGateway` contract appears in the static dependency graph, concrete adapters are chosen at runtime, while rules for when to charge and what to do on failure belong to business logic.

## 5. A Cross-Cutting Example: Switching Payment Providers

Suppose a retail application currently uses Stripe and wants to support another payment provider. Analyze the change across each dependency type.

**Static view:** If `CheckoutService` imports the Stripe SDK and uses SDK-specific data types, business code is bound to the provider. Placing `PaymentGateway` in the business module keeps static relationships at the contract level. Each integration adapter references only its own SDK.

**Runtime view:** Production must select the right adapter and configure endpoints, credentials, and connections. Tests can use fakes. Switching providers requires checking timeouts, retries, error handling, idempotency, and transaction management in the new adapter.

**Business view:** Two providers may define `pending`, `authorized`, `captured`, `refunded`, or `failed` differently. The application must map those states onto a consistent domain model and decide clearly when an order is considered paid. Ignoring semantic differences means swapping adapters can alter sales behavior even with an unchanged interface.

An illustrative contract can express results with domain data types:

~~~java
public enum PaymentStatus {
    APPROVED,
    PENDING,
    REJECTED
}

public record PaymentResult(
        PaymentStatus status,
        String transactionId
) {}

public interface PaymentGateway {
    PaymentResult charge(Money amount, PaymentRequestId requestId);
}
~~~

Each provider's adapter is responsible for translating its own responses into `PaymentResult`. Beyond method signatures, the contract must specify clearly:

- Does `APPROVED` mean funds are settled or only authorized?
- Is `PENDING` resolved via polling, webhooks, or another continuation flow?
- Can `REJECTED` be retried, and under what conditions?
- Does `requestId` guarantee that a repeated request does not create multiple charges?
- Does `transactionId` represent a provider-level transaction or an internal transaction ID?

These questions connect all three dependency types. Interfaces and data types form static structure; adapters and clients are used at runtime; status meanings, retries, and order confirmation are business rules. A loosely coupled design must handle all three consistently.

## 6. How to Identify Dependencies in a System

When inspecting a component, you can perform three successive passes.

### Pass 1: Read Static Structure

- Inspect imports, type references, inheritance, constructors, and packages the component uses.
- Inspect build configuration files to identify dependent libraries and modules.
- Look for dependency cycles across packages or modules.
- Check whether business classes directly reference SDKs, frameworks, or infrastructure data types.

The expected output is a graph showing which module knows which module, and where source-code changes can propagate.

### Pass 2: Observe Runtime Behavior

- Trace the object graph: who creates, owns, and passes dependencies?
- List calls to databases, APIs, brokers, filesystems, and external services.
- Identify call order, timeouts, retries, transactions, and handling when dependencies are unavailable.
- Run tests with fakes to determine which components can be isolated; run integration tests to verify adapters against real systems.

The expected output is a runtime collaboration diagram and a list of potential operational failure points.

### Pass 3: Verify Business Semantics

- Ask business owners or domain experts about the meaning of statuses and data.
- Write down invariants and workflow preconditions/postconditions.
- Check whether events, APIs, and integration docs define timing, order, and semantics clearly.
- Identify which component owns policies and data; find assumptions duplicated across multiple places.
- Add contract tests or workflow tests for critical rules.

The expected output is clearly documented rules and assumptions, with owners and ways to verify them.

## 7. Choosing the Right Coupling-Reduction Approach

Do not apply the same technique to every dependency type:

| Identified Issue | Appropriate Remedy |
| --- | --- |
| Business module references concrete SDK classes | Pull an appropriate contract toward the consumer; place adapters at the integration boundary |
| Component creates or locates many services itself | Use constructor injection and centralize wiring at the composition root |
| Calling external services without timeouts or error handling | Define timeout, retry, circuit-breaker, and observability policies suited to business needs |
| Two sides interpret statuses or data units differently | Standardize domain language, data types, and semantic contracts |
| A workflow depends on the order of multiple operations | Model workflows, transactions, or compensating mechanisms explicitly |
| Multiple components co-own a rule | Identify the authoritative source and clarify policy ownership |

These techniques complement one another. Interfaces do not automatically resolve semantic differences; DI does not automatically handle network errors; business docs do not automatically eliminate inverted imports. Select measures based on the actual dependency type causing ripple effects.

Signs that a design is improving include:

- SDK changes affect only adapters and related integration tests.
- Implementations can be swapped in tests without booting the whole system.
- External service call sites have well-defined failure and timeout behavior.
- Business statuses and events share consistent meaning between producers and consumers.
- A rule change has a clear owner, and relevant tests catch incorrect behavior.

## 8. Common Misconceptions

**Thinking an interface alone guarantees loose coupling.** An interface can reduce references to concrete classes, yet if it exposes SDK-specific data types or contains too many unrelated operations, dependencies still leak across the boundary. Contracts must reflect the consumer's real needs.

**Thinking DI eliminates dependencies.** DI clarifies and externalizes object provisioning. The component still needs those services to perform work; they are simply supplied in a more controllable way.

**Thinking no imports means no dependencies.** Two services may share zero source code and still depend on event schemas, event order, status meanings, or coordination workflows. These can be very strong runtime and business dependencies.

**Thinking a successful API return means business success.** HTTP 200 or an acknowledged message proves only part of technical communication. You must verify whether the outcome meets domain rules and the final state expected by the workflow.

**Thinking every dependency must be abstracted.** An abstraction with no need to change or only one implementation can add complexity. Prioritize boundaries with volatility, high change cost, or a need for independent testing.

## 9. Conclusion

Static dependencies reveal what source code and build structures know about; runtime dependencies reveal what objects, services, and resources a program collaborates with; business dependencies reveal which domain rules and assumptions behavior relies on. These three perspectives complement each other and frequently appear together in one processing flow.

When designing for loose coupling, point static dependencies toward stable abstractions, supply and manage runtime dependencies explicitly, and clearly express business semantics and invariants between components. Doing so keeps implementation changes localized, makes integrations easier to test, and keeps overall system behavior consistent as components evolve.
