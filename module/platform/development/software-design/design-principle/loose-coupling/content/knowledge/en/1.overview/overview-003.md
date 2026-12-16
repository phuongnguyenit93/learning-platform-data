# Why a small change can trigger many other changes

A change spanning only a few lines of code sometimes forces many other components to be modified as well: screens no longer display correctly, tests fail, reports are inaccurate, or a seemingly unrelated process breaks. This phenomenon often appears when components know too much about each other's implementations. One side changes an internal detail, and the others must change too because they rely on that detail.

In software design, that relationship is called **coupling** (the linkage or dependency between components). The goal of loose coupling is to reduce how much one component is affected by changes in another component, while keeping the collaboration contract clear enough for the system to function properly.

After this lesson, you can:

- Explain why a local change can propagate across multiple components.
- Recognize signs of tight coupling in source code and data structures.
- Explain the role of encapsulation, Dependency Inversion, and dependency injection.
- Choose boundary testing approaches to detect changes that break a collaboration contract.

## 1. How can a small change spread widely?

Imagine a sales system with a payment processing component. Initially, `CheckoutService` directly instantiates an object from a payment provider, calls the provider's proprietary method, and reads its response structure directly. The invoicing component also uses that exact same response structure to retrieve the transaction ID.

When the provider renames the `transactionId` field to `paymentReference`, a change that seemed limited to the payment connector can force the development team to modify:

1. The connector to read the new field.
2. `CheckoutService` because it expects the old response structure.
3. The invoicing component because it also reads that field.
4. Tests that construct sample data using the old structure.
5. Possibly reports or reconciliation jobs if they store and use the transaction ID in their own way.

The problem is not that the provider changed. Providers, libraries, and business requirements can all change. The problem is that multiple components depended directly on the same implementation detail. That detail became an implicit contract that no one actively managed.

```mermaid
flowchart TD
    Provider[Payment provider]
    Gateway[Payment connector]
    Checkout[CheckoutService]
    Invoice[Invoicing component]
    Tests[Tests]
    Provider --> Gateway
    Gateway --> Checkout
    Gateway --> Invoice
    Provider -. exposed response structure .-> Checkout
    Provider -. exposed response structure .-> Invoice
    Provider -. dependent test fixtures .-> Tests
```

The diagram illustrates dependencies on the provider's response structure. When that structure changes, every place relying on it risks having to change as well.

## 2. What is coupling?

Coupling describes the degree to which a component needs to know about, rely on, or coordinate with another component to finish its job. Two components with high coupling typically share many assumptions about data structures, invocation methods, execution order, state, or implementation details.

Not every dependency is bad. A `CheckoutService` needs to call a payment gateway to process an order; that is a necessary business relationship. What must be controlled is **the degree of dependency on volatile details**. If `CheckoutService` only needs to know the contract "execute payment and return a payment result," it is less affected when the provider changes its SDK or response format.

Coupling can be viewed across several dimensions:

| Dimension | Signs of tight coupling | Direction to reduce coupling |
|---|---|---|
| Implementation | Component directly instantiates and calls concrete classes of another party | Depend on a stable contract; provide implementations from outside |
| Data | Multiple components read or mutate shared internal structures | Hide data representation; exchange contract-owned data types |
| Control | One component must know the internal sequence of steps of another | Encapsulate the workflow behind an operation with clear meaning |
| Temporal | Components must be called in an exact order or at the same time | Clarify lifecycle; use queues or events when appropriate for the business |
| Semantic | Caller relies on secondary behavior, side effects, or undocumented conventions | Clearly define contract semantics, errors, states, and preconditions |

The number of imports or function calls can be a clue, but it is not enough on its own to draw conclusions. Two components can call each other frequently and still have low coupling if they communicate through a small, stable contract. Conversely, even a single call can create high coupling if the caller must deeply understand the receiver's internal structure.

## 3. Why do changes propagate from one component to another?

### 3.1. Component depends directly on a concrete class

When a component instantiates objects from a specific library or service itself, it decides which implementation must be used. Changing providers, swapping libraries, or altering initialization can force that component to change. If multiple components instantiate the same kind of object themselves, implementation details become scattered throughout the codebase.

For example, `CheckoutService` creates `StripeGateway` itself. The business class both handles payment rules and knows how to select and initialize the provider. If you need to switch to another gateway, business code may have to be edited even though payment rules have not changed.

### 3.2. Internal details leak through data or APIs

A component may hide its implementation class yet still expose internal data structures. For example, it returns the provider's SDK object instead of an application-model payment result. Callers then directly access SDK-specific fields, status codes, or error types.

When internal data leaks out, a structural change becomes a contract change for all consumers. Encapsulation is not just marking fields `private`; it is also controlling what information is allowed to cross a component boundary.

### 3.3. Multiple components share a mutable data structure

A database table or a shared data class is sometimes treated by multiple modules as their own internal model. When one module renames a field, splits a table, or changes a value's meaning, the remaining modules can also be affected.

Sharing data is not automatically wrong. Risk increases when components write to the data together, depend on storage layout, or interpret the same field with different meanings. Distinguish data intentionally shared through a contract from internal storage structures that accidentally become a shared interface.

### 3.4. Transitive dependencies and dependency cycles

A component may not directly call the changing component, yet depend on an intermediate component. When changes propagate across multiple layers, finding the root cause and determining the blast radius becomes difficult. Dependency cycles also make separating, testing, or replacing individual parts complicated because components need each other to initialize or compile.

### 3.5. Implicit contracts and side effects

A method may be invoked under a very clear name while still having undocumented behavior: writing to a database, sending emails, updating a cache, or mutating shared state. Callers may rely on those side effects without realizing it. When the implementation changes the order or removes a side effect, behavior elsewhere is affected.

Contracts must therefore describe input preconditions, results, possible errors, and significant side effects. Method names and data-type signatures are only part of a contract.

## 4. Separating contracts from implementations

One way to reduce coupling is to have the business component depend on a contract describing what it needs, while the details of connecting to the provider live in a separate adapter.

The concise Java example below illustrates the difference.

**Direct dependency on a concrete implementation:**

```java
final class CheckoutService {
    private final StripeGateway gateway = new StripeGateway();

    Receipt pay(Order order) {
        StripeCharge charge = gateway.createCharge(order.total());
        return new Receipt(charge.id(), charge.status());
    }
}
```

`CheckoutService` knows the provider's class name, how the SDK is called, and the `StripeCharge` response type. Changing providers can force changes to the business class itself.

**Depending on an application contract:**

```java
interface PaymentGateway {
    PaymentResult charge(Money amount);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    Receipt pay(Order order) {
        PaymentResult result = gateway.charge(order.total());
        return Receipt.from(result);
    }
}
```

`CheckoutService` only needs to know `PaymentGateway` and `PaymentResult` from the application's contract. An adapter such as `StripePaymentAdapter` can implement `PaymentGateway`, convert SDK data types to `PaymentResult`, and handle provider differences.

```mermaid
flowchart LR
    Checkout[CheckoutService] --> Contract[PaymentGateway]
    Adapter[StripePaymentAdapter] -. implements .-> Contract
    Adapter --> SDK[Provider SDK]
    SDK --> Provider[Payment provider]
```

When the provider changes its API, the parts needing modification mainly reside inside the adapter and the adapter's tests. `CheckoutService` continues working with the contract it understands.

The contract must belong to the consumer's needs. If `PaymentGateway` still returns `StripeCharge`, accepts a Stripe-specific configuration, or exposes Stripe-only error codes, the dependency has crept back through the interface. Creating an interface while letting provider data types and semantics leak through it does not establish a useful boundary.

## 5. Three techniques supporting loose coupling

### 5.1. Encapsulation: protecting internal decisions

Encapsulation groups related data and behavior into a component while restricting what the outside can observe or mutate. The component exposes only the operations needed to collaborate.

For example, instead of letting other modules directly read and update multiple fields of an order object, the object can provide a `confirm()` operation to check conditions and transition state according to its own rules. Other modules do not need to know which fields store the state or which attributes must be updated simultaneously.

Good encapsulation allows changing the internal representation without forcing callers to change. However, if the public interface is too broad or returns internal objects that can be freely mutated, the encapsulation boundary exists in name only.

### 5.2. Dependency Inversion Principle: inverting dependency direction

The Dependency Inversion Principle (DIP) is a principle in SOLID. It recommends:

- High-level modules containing business policy should not depend directly on low-level modules containing technical details. Both should depend on an appropriate abstraction.
- Abstractions should not depend on details; details should depend on abstractions.

In the payment example, `CheckoutService` is the high-level business logic. The payment SDK is the low-level technical detail. The `PaymentGateway` contract expresses the business's needs; the provider adapter implements that contract.

DIP does not mean creating an interface for every class. Abstractions should be introduced only where a real change boundary exists, where implementations need to be substituted, or where dependencies need to be controlled. A meaningless interface created merely to duplicate method names can make the design harder to understand.

### 5.3. Dependency Injection: supplying dependencies from the outside

Dependency injection (DI) is a way to provide a dependency to an object instead of letting the object find or create that dependency itself. Constructor injection is a common approach: the object receives required dependencies through its constructor.

In the example above, `CheckoutService` receives a `PaymentGateway` via its constructor. At the application's composition root, the program decides whether to use `StripePaymentAdapter`, another adapter, or a fake for testing.

DI separates the responsibility of creating objects from the responsibility of using them. However, DI by itself does not guarantee loose coupling. If a class receives an overly large object, depends on many proprietary details, or calls a global service locator to fetch other dependencies, coupling can still be high. The quality of the contract and boundary remains the decisive factor.

## 6. Practical example: changing a shipping rate API

Suppose an application needs to fetch shipping fees from an external partner. If `OrderService`, the checkout screen, and reports all read the partner's JSON directly, a field change can ripple across all three places.

The boundary can be organized as follows:

1. Define a `ShippingRateProvider` contract with an operation to retrieve a quote by address and package details.
2. Define a `ShippingQuote` result in the application's business language, such as monetary amount, currency, and validity period.
3. Place `PartnerShippingAdapter` in the integration layer. The adapter calls the API, validates the response, and converts the partner's JSON into `ShippingQuote`.
4. Inject `ShippingRateProvider` into components needing a quote. Business components only handle `ShippingQuote`.
5. Write contract tests for the adapter to verify conversion of the partner's responses.

When the partner renames a field or changes a date format, the adapter may be the only place that needs editing. If the partner changes business semantics—such as how surcharges are calculated—the contract or business rules may need updating. Loose coupling reduces the propagation scope of changes; it cannot eliminate the need for updates in places that genuinely depend on the changed behavior.

## 7. Boundary testing to control change impact

Tests should verify the contract a component provides to others, rather than forcing tests to know too much about internal structure.

| Test type | What should be verified? | Example |
|---|---|---|
| Business unit test | Business rules work properly with dependent contracts | Use `FakePaymentGateway` to verify an order is confirmed when payment succeeds |
| Contract test | Adapter complies with the agreed contract | Verify partner response converts properly to `ShippingQuote` and errors map properly |
| Integration test | Real components actually coordinate in an integrated environment | Verify configuration, connectivity, and transactions against the provider's sandbox |
| End-to-end test | Critical business flow works from start to finish | Create an order and receive payment results in a test environment |

You do not need to replace every dependency with a mock. If mocks simulate internal implementation too closely, tests can remain green even though the actual contract is broken, or fail when refactoring details that do not affect behavior. Choose simple fakes or stubs for unit tests, verify contracts at the adapter, and reserve integration tests for risks that only appear when real systems connect.

A good boundary helps tests focus on what is externally observable: inputs, results, errors, and promised side effects. Inside the boundary, code can be refactored without rewriting all tests of consuming components.

## 8. Signs that coupling is too high

When reviewing a module or preparing to modify a feature, watch for these signs:

- A small change frequently requires editing multiple modules with different responsibilities.
- Business code directly imports vendor SDKs, frameworks, or implementation classes.
- Multiple components access internal fields or mutate the same data structure together.
- One module's tests fail simply because another module's internal implementation changed.
- Modules form dependency cycles or must be initialized in an order that is hard to explain.
- An operation has significant side effects that the contract does not describe.
- Replacing an implementation requires finding and editing many object instantiation sites.

Do not judge from a single sign alone. For example, multiple modules using a stable, immutable data type can be a reasonable choice. Trace actual changes: which component knows which decision, what information crosses the boundary, and which party truly needs to know that information?

## 9. Step-by-step approach to reducing coupling

When you observe changes spreading too widely, you can improve the design incrementally in this order:

1. **Trace the change path.** Record which components must be edited and identify which behavior, data, or implementation details they depend on.
2. **Find meaningful boundaries.** Group responsibilities that usually change together; separate volatile parts caused by vendors, frameworks, or storage from business rules.
3. **Define a minimal contract.** Expose only the operations, data, and errors needed by consumers. Use data types meaningful in the business domain.
4. **Encapsulate details.** Move reading external data, initializing SDKs, and converting formats into an adapter or the component owning that decision.
5. **Supply dependencies from outside.** Use constructors or an explicit wiring mechanism at the composition root.
6. **Protect the boundary with tests.** Add unit tests for business rules and contract tests for adapters; add integration tests when real connectivity must be verified.
7. **Migrate incrementally.** Keep the old contract during a transition period if necessary, move each consumer to the new contract one by one, and only then remove the old path.

After each step, review how many components must change when an external implementation changes, how clear the contract is, and whether independent testing is possible. The goal is to reduce blast radius and clarify responsibilities, not to achieve a coupling score of zero.

## 10. Loose coupling does not mean zero dependencies

A software system cannot operate if components have no connection to one another at all. Payment logic needs a payment capability; an order needs to know the result in order to transition state. What matters is depending strictly on what the component actually needs.

Adding more indirection layers, interfaces, or events does not automatically make a system better. Every new boundary has costs: extra data types, configuration, conversions, error handling, and difficulty tracing execution flow. For a stable, simple detail with only one implementation, a direct dependency may be a reasonable choice.

Choose loose coupling when the benefits of isolating change, swapping implementations, testing independently, or managing ownership outweigh the cost of abstraction. Keep contracts small, meaningful, and stable; leave volatile details behind those boundaries.

## Key takeaways

A small change spreads when multiple components rely on the same implementation detail or implicit contract. Encapsulation limits exposed information; Dependency Inversion directs dependencies toward appropriate abstractions; dependency injection allows supplying implementations from the outside. Combined with clear contracts and boundary testing, these techniques keep changes localized and make the system easier to maintain.
