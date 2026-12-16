# Distinguishing Direct Dependencies from Transitive Dependencies

When a module changes, the important question is not only “which modules call it?” but also “which modules can be affected through intermediate layers?”. A component can depend directly on another module while simultaneously having transitive dependencies on many components behind that module. If you look only at import statements or immediate calls within a single file, it is easy to miss change propagation paths.

In loose-coupling software design, distinguishing between these two types of dependencies helps identify the right scope of impact, locate where implementation details are leaking, and decide which boundaries need protection with clear contracts. The goal is not to eliminate every transitive dependency; the goal is to know where they exist, whether they are exposed unintentionally, and which paths changes can propagate along.

After this lesson, you will be able to:

- Define and identify direct dependencies, indirect dependencies, and transitive dependencies.
- Read dependency graphs to find paths between modules.
- Distinguish source-code dependencies, runtime dependencies, and dependencies declared by package managers.
- Analyze how a change in one component can affect other components across multiple hops.
- Use encapsulation, abstraction, dependency inversion, and boundary testing to limit impact.

## 1. Starting From a Simple Dependency Chain

Consider an ordering application consisting of three components:

- `CheckoutService` orchestrates order completion.
- `OrderService` saves and updates orders.
- `DatabaseClient` performs database operations.

If `CheckoutService` calls `OrderService`, and `OrderService` calls `DatabaseClient`, we have the chain:

```mermaid
flowchart LR
    Checkout[CheckoutService] --> Order[OrderService]
    Order --> Database[DatabaseClient]
```

By convention in this lesson, the arrow `A --> B` means **A depends on B**: A needs B to perform part of its work. Therefore:

- `CheckoutService` depends directly on `OrderService`.
- `OrderService` depends directly on `DatabaseClient`.
- `CheckoutService` depends transitively on `DatabaseClient`, through `OrderService`, if `CheckoutService`'s operation requires that processing path.

`CheckoutService` might not import `DatabaseClient`, might not instantiate it, and might not directly call any of its methods. However, the business flow orchestrated by `CheckoutService` still relies on the storage capability provided by `DatabaseClient` behind the scenes.

## 2. What Is a Direct Dependency?

Component A has a **direct dependency** on B when A's source code, configuration, or contract explicitly references B to perform its task. Depending on the architecture and language, that reference may appear as:

- Importing or declaring B's type in a method signature.
- Calling a method or reading a property of B.
- Instantiating or receiving an instance of B via a constructor.
- Declaring B in a build configuration, runtime configuration, or manifest file.
- Sending a request to an API or emitting an event directly owned by B.

Example:

```java
final class CheckoutService {
    private final OrderService orders;

    CheckoutService(OrderService orders) {
        this.orders = orders;
    }

    void complete(String orderId) {
        orders.markCompleted(orderId);
    }
}
```

`CheckoutService` depends directly on the `OrderService` type and the `markCompleted` operation. If the type name, method signature, or semantics of this operation change, `CheckoutService` may need to change.

A direct dependency is not inherently bad. A component must collaborate with others to fulfill its responsibility. What needs examination is whether it depends on a **stable contract or volatile implementation details**, and the breadth of knowledge the contract requires.

## 3. What Are Indirect Dependencies and Transitive Dependencies?

If A depends on B and B depends on C, A has an indirect dependency path to C. C is a **transitive dependency** of A through B. In other words, there is a chain of at least two edges in the dependency graph leading from A to C.

```mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
    C --> D[Module D]
```

In this graph:

- B is a direct dependency of A.
- C is a transitive dependency of A via B.
- D is a transitive dependency of A via B and C.
- C is a direct dependency of B, but a transitive dependency of A.

A module can be both a direct dependency of one component and a transitive dependency of another. Classification always depends on the starting point under consideration.

In the ordering example, if `CheckoutService` knows only `OrderService`, it does not need to know that `DatabaseClient` is used internally. This is a benefit of encapsulation: details behind the boundary can change without requiring the orchestrator to change, provided the `OrderService` contract and observable behavior are preserved.

## 4. Do Not Confuse Dependency Paths With Direct Call Paths

A dependency graph typically describes relationships required for a component to function, not necessarily a diagram of every function call at runtime.

For example, `CheckoutService` calls `OrderService`, and `OrderService` calls `DatabaseClient`. When a checkout completion request runs through the system, there may be a corresponding call chain. However, in asynchronous systems, events, queues, or callbacks, the dependency path and actual execution order can differ.

Distinguish three questions:

1. **Who knows whom?** Which component references another's types, APIs, configurations, or contracts?
2. **Who calls whom in a runtime flow?** When a specific request is processed, which components are actually invoked or emit events?
3. **Who is affected by a change?** Which components may have to be edited, retested, or redeployed due to changes in contracts, data, or behavior?

The three answers are related but not identical. One module may not directly call another yet still depend on the event schema published by that module. Conversely, a component can be invoked through a stable interface without depending on the concrete implementation class.

## 5. Source Code Dependencies and Package Manager Dependencies

The concepts of direct and transitive also appear in build systems and library management.

Suppose an application declares the library `reporting-core`. That library in turn declares `chart-engine`, and `chart-engine` requires `image-codec`:

```mermaid
flowchart TD
    App[Application] --> Reporting[reporting-core]
    Reporting --> Chart[chart-engine]
    Chart --> Codec[image-codec]
```

For the application:

- `reporting-core` is a direct dependency because the application declares it.
- `chart-engine` and `image-codec` are transitive dependencies pulled in through other libraries.

Package managers can download transitive dependencies to resolve the dependency graph. How those dependencies are placed on the classpath, compile scope, or runtime depends on the ecosystem and build configuration. You should not assume every transitive library can be referenced directly by application code.

If the application begins importing `image-codec` without declaring it as a direct dependency, the source code is relying on a detail coming from a transitive dependency. When `reporting-core` drops `chart-engine` or changes versions so `image-codec` is no longer pulled in, the application may fail to compile or run.

If the application genuinely uses a library as part of its own contract, declare it as a direct dependency and manage its version/scope appropriately via the build tool. This clarifies ownership and avoids accidental reliance on another library's dependency tree.

## 6. How Do Changes Propagate Across Edges?

Consider the chain `CheckoutService -> OrderService -> DatabaseClient`. Suppose `DatabaseClient` changes how query results are represented.

**Case 1: details are kept hidden.** `OrderService` converts query results into business data types. The public signature and behavior of `OrderService` do not change. `CheckoutService` does not need to know `DatabaseClient` changed.

**Case 2: details leak.** `OrderService` returns the `DatabaseRow` object directly to `CheckoutService`. When `DatabaseClient` renames a field or changes a data type, the change can propagate through `OrderService` to `CheckoutService`, because the public contract exposed a storage-layer type.

```mermaid
flowchart LR
    Checkout[CheckoutService] --> Order[OrderService]
    Order --> DB[DatabaseClient changes]
    Checkout -. leaked DatabaseRow type .-> DB
```

The dependency graph indicates where to investigate. Contracts and encapsulation determine whether a change actually has to propagate up to upstream components.

Not every change in a dependency forces all dependent components to be modified. If only internal implementation changes while compatibility is maintained, callers may notice no difference. Conversely, a small change in a public data type or API semantics can affect many places.

## 7. Impact Analysis Using Dependency Graphs

When preparing to change a module, identify both traversal directions on the graph:

- **Dependencies of a module:** components that the module needs to operate. These are outgoing edges under the convention A depends on B.
- **Dependents of a module:** components that depend on the module. These are incoming edges to the module under consideration.

If preparing to change `OrderService`, locate components that directly depend on it, such as `CheckoutService`, `RefundService`, and `OrderQueryFacade`. Then inspect components that depend transitively through them, along with shared contracts or data.

A useful analysis workflow:

1. **Identify the point of change.** Clearly state which module, API, data type, configuration, or behavior will change.
2. **Find direct dependents.** Inspect imports, build declarations, constructors, configurations, API clients, event schemas, and related call sites.
3. **Trace transitive dependents.** Walk further through intermediate modules to find components that may experience indirect impact.
4. **Verify affected contracts.** Determine whether the change touches public types, schemas, semantics, errors, processing order, or side effects.
5. **Assess compatibility level.** Distinguish compatible internal changes from contract-breaking or behavior-breaking changes.
6. **Select test scope.** Run tests for the changed component, contract tests, and integration flows related to the dependency path.
7. **Update the dependency map.** Record new dependencies, removed dependencies, and critical contract assumptions to make future analyses easier.

You do not have to modify or retest every reachable node simply because a path exists. Use the graph to build a candidate list, then verify against contracts, usage flows, and actual risk.

## 8. Example: Separating Payment Details From Order Business Logic

An initial design might cause `CheckoutService` to know the payment provider's SDK directly:

```java
final class CheckoutService {
    private final StripeClient stripe;

    CheckoutService(StripeClient stripe) {
        this.stripe = stripe;
    }

    PaymentReceipt pay(Order order) {
        StripeResponse response = stripe.charge(order.total());
        return new PaymentReceipt(response.id(), response.status());
    }
}
```

Here `CheckoutService` depends directly on `StripeClient` and `StripeResponse`. When the provider changes its SDK, those details can force the business class to change.

An application contract can be placed in between:

```java
interface PaymentGateway {
    PaymentResult charge(Money amount);
}

final class CheckoutService {
    private final PaymentGateway payments;

    CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }

    PaymentReceipt pay(Order order) {
        PaymentResult result = payments.charge(order.total());
        return PaymentReceipt.from(result);
    }
}

final class StripePaymentAdapter implements PaymentGateway {
    private final StripeClient stripe;

    StripePaymentAdapter(StripeClient stripe) {
        this.stripe = stripe;
    }

    public PaymentResult charge(Money amount) {
        StripeResponse response = stripe.charge(amount);
        return PaymentResult.from(response.id(), response.status());
    }
}
```

The reorganized dependency graph:

```mermaid
flowchart LR
    Checkout[CheckoutService] --> Contract[PaymentGateway]
    Adapter[StripePaymentAdapter] -. implements .-> Contract
    Adapter --> SDK[StripeClient / SDK]
```

`CheckoutService` depends directly on the `PaymentGateway` abstraction. `StripePaymentAdapter` depends directly on the SDK and also depends on the `PaymentGateway` contract it implements. During application assembly, a concrete adapter is supplied to `CheckoutService` to fulfill that contract. At the source code level, the SDK remains a dependency of the adapter; it does not become a direct dependency in the contract or source code of `CheckoutService`. This is the boundary that enables swapping SDKs without forcing order business logic to know provider details.

This example illustrates Dependency Inversion: the business module relies on an abstraction tailored to its needs, while the adapter depends on the abstraction to connect to technical details. Dependency injection supplies the adapter when assembling the application. Both techniques help control dependencies, though small contracts and proper data translation are still required.

## 9. When Do Transitive Dependencies Become a Risk?

Transitive dependencies are normal in layered systems. Risk increases when one or more of the following appear:

- **Implementation detail leakage:** data types or exceptions of a deep dependency appear in the public API of an upstream module.
- **Accidental dependency:** application code uses a library pulled in only through another dependency without declaring direct usage.
- **Long, opaque dependency chains:** a change in one module creates hard-to-trace impacts because there is no dependency map or clear contract.
- **Dependency cycles:** A needs B, B needs C, and C needs A. Cycles complicate module separation, testing, and initialization ordering.
- **Unstable contracts:** intermediate modules pass through raw data, errors, or state from deep dependencies to the outside.
- **Tests depending on too many layers:** testing a single business rule requires starting multiple unrelated infrastructure components.

Conversely, a dependency chain can be well-controlled when each layer keeps clear responsibilities, translates data at boundaries, and publishes stable contracts.

## 10. How to Limit the Impact of Transitive Dependencies

### 10.1. Encapsulation and Adapters

Place library, database, or external service details behind a component that owns the integration. The adapter translates external data types and errors into the model used by the application. Business components do not need to know how deep dependencies are initialized or invoked.

### 10.2. Dependency Inversion

Have the business module depend on an abstraction expressing what it needs. The abstraction should not contain data types or semantics specific to a low-level library. The detail-implementing module depends on that contract.

### 10.3. Dependency Injection

Provide implementations at the composition root or an appropriate wiring mechanism. Consuming components receive the exact contract via constructor or a clear configuration point. This makes swapping adapters in tests easier and reduces instantiating concrete dependencies in multiple places.

### 10.4. Intentional Library Dependency Management

Directly declare libraries that the module's source code or contract actually uses. Pin or control versions per project policy, review licenses, and apply security updates according to project processes. Avoid relying on a library accidentally appearing in another library's dependency tree.

### 10.5. Boundary-Based Testing

- Unit tests verify module rules with appropriate abstractions or fakes.
- Contract tests verify adapters adhere to contracts and translate data accurately.
- Integration tests verify components and real dependencies work together.
- End-to-end tests verify a few critical business flows across the entire system.

Do not mock every layer. Testing should focus on contracts and risks at each boundary; mocking too deeply can tie tests to implementation details and miss real integration bugs.

## 11. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Transitive dependencies are always bad | They are a natural result of layering; they only become a problem when uncontrolled or exposed unintentionally |
| Not importing a library means not depending on it | A module can still depend indirectly via APIs, schemas, configurations, or intermediate components |
| Every change in a deep dependency forces upstream modules to change | If upstream contracts hide details and preserve compatibility, upstream modules may not need changes |
| Adding an interface automatically removes dependencies | An interface helps when it forms an appropriate contract; if it still exposes implementation types and semantics, the dependency persists |
| Dependency injection removes all dependencies | DI changes how implementations are supplied; the component still depends on the contract it uses |
| Every node with a path to the changed module needs editing | The graph shows the scope to inspect; contracts and usage flows determine what is actually impacted |

## 12. Quick Analysis Exercise

An application has the following graph:

```mermaid
flowchart LR
    Web[WebController] --> Checkout[CheckoutService]
    Checkout --> Payment[PaymentGateway]
    Adapter[BankAdapter] -. implements .-> Payment
    Adapter --> SDK[Bank SDK]
    Checkout --> Orders[OrderRepository]
    Orders --> ORM[ORM Library]
```

Try answering these questions yourself:

1. What are the direct dependencies of `CheckoutService`?
2. Is `Bank SDK` a direct dependency of `WebController`? Explain the dependency path.
3. If `Bank SDK` changes its response type, which components need to be checked first?
4. If `BankAdapter` completely translates SDK types to `PaymentResult` and does not expose SDK types, does `CheckoutService` need to change? Which conditions must hold?
5. If `CheckoutService`'s source code starts importing `Bank SDK`, what changed in the dependency boundary?

Hint: `CheckoutService` depends directly on `PaymentGateway` and `OrderRepository`. In the source code graph, `BankAdapter` depends on `Bank SDK` and implements `PaymentGateway`; `WebController` does not directly reference the SDK. At runtime, `CheckoutService` is supplied the adapter as the contract implementation, which does not make `CheckoutService`'s source code depend on SDK types. When the SDK changes, inspect the adapter, contract tests, and integration tests first. `CheckoutService` may not need changes if the contract and observable behavior of `PaymentGateway` remain compatible. If it imports the SDK, implementation details have been pulled across the boundary into the business module.

## Takeaways

A direct dependency is a relationship where one component explicitly references another. A transitive dependency is a relationship obtained through one or more intermediate components in the dependency graph. Distinguishing the two helps trace blast radius and detect details leaking across boundaries. Read the graph in the direction “A depends on B”, verify impacted contracts, encapsulate deep dependencies behind appropriate adapters or abstractions, and test at boundaries. A system can have many layers of dependencies and still remain maintainable when each layer exposes only what callers truly need.
