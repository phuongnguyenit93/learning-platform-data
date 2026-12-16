# Distinguishing loose coupling from eliminating all dependencies

## Objectives

In software design, components need to collaborate to complete functionality. An ordering service may need a payment gateway; a report processor needs a data source; an application needs to send requests to external systems. Each such collaboration creates a form of dependency.

Loosely coupled design aims to **control dependencies so that changing one component causes minimal ripple effects on other components**, while keeping collaboration contracts clear. Therefore, loose coupling does not mean erasing all dependencies. The goal is for components to know just enough about each other through stable contracts.

After this lesson, you can distinguish between the existence of a dependency and the degree of coupling, recognize signs of tight coupling, and explain how encapsulation, Dependency Inversion, dependency injection, and boundary testing help manage those dependencies.

## 1. Dependency and degree of coupling are two different questions

**A dependency** exists when one component requires a contract, data, or capability of another component to do its work. For example, `CheckoutService` needs a payment-collection capability to complete an order, so it has a dependency on payment functionality.

**Coupling** reflects how tightly a component is bound by the organization and implementation of the component it collaborates with. If `CheckoutService` must know a concrete SDK class, provider-specific response structures, how to initialize connections, and multiple internal status codes, coupling is high. If it only uses a small, stable payment contract, coupling is lower.

| Aspect | Eliminating all dependencies | Loosely coupled design |
|---|---|---|
| Collaboration relationship | Tries to make components not need each other | Acknowledges components must collaborate to produce complete behavior |
| Contract | No clear connection point remains | Has a small, explicit, and meaningful contract |
| Change | Unrealistic for systems with related functionality | Limits blast radius when implementation details change |
| Testability | Hard to identify boundaries to verify if relationships are hidden | A collaborator can be replaced with a fake at the boundary |

A loosely coupled component still depends on the contract it uses. The difference is that it does not need to depend on all of its partner's implementation details.

## 2. What should loose coupling preserve?

A good design preserves necessary relationships, while making them easier to understand and less fragile:

- **Clear collaboration contracts:** specify operations, input data, results, and possible errors. The caller knows what is guaranteed without reading the provider's internal code.
- **Encapsulated scope of responsibility:** each component manages its own internal state and rules. Other components interact through published methods or protocols.
- **Dependencies directed toward stable points:** business code should rely on stable concepts and contracts rather than volatile details such as specific SDKs, libraries, databases, or providers.
- **Localized changes:** when an implementation changes, the rest of the system simply continues adhering to the agreed contract.

Encapsulation supports this goal by hiding internal data and rules, exposing only the necessary interaction surface. However, marking data fields `private` alone is not enough to achieve loose coupling. If a class exposes too many methods, returns internal data types, or forces callers to understand complex operation sequences, both sides can still be tightly coupled.

## 3. Identifying tight coupling through a payment example

Suppose an order payment service instantiates a provider's SDK itself and directly processes the SDK's proprietary response type:

~~~java
final class CheckoutService {
    private final StripeClient client = new StripeClient();

    Receipt checkout(Order order) {
        StripeCharge charge = client.createCharge(
            order.total().minorUnits(),
            order.paymentToken()
        );

        if ("succeeded".equals(charge.status())) {
            return Receipt.forOrder(order);
        }

        throw new PaymentRejectedException(charge.failureCode());
    }
}
~~~

This snippet shows several signs of tight coupling:

1. `CheckoutService` creates `StripeClient` itself, so the usage site simultaneously decides both how to construct it and which implementation to choose.
2. The business flow knows the `StripeCharge` type, status strings, and provider-specific error codes.
3. Testing business logic typically requires finding ways to control the SDK or external connections.
4. If the provider changes, business code may have to change along with the adapter, data types, and error mapping.

The issue is not whether the system uses Stripe. The issue is that Stripe's details have crossed the boundary and become part of the business policy.

## 4. Keeping dependencies through a stable contract

A payment port can be defined according to business needs. The contract describes the needed capability using domain data types:

~~~java
public interface PaymentPort {
    PaymentResult charge(Money amount, PaymentMethod method);
}
~~~

The order payment service depends on this contract:

~~~java
public final class CheckoutService {
    private final PaymentPort payments;

    public CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    public Receipt checkout(Order order) {
        PaymentResult result = payments.charge(
            order.total(),
            order.paymentMethod()
        );

        if (!result.approved()) {
            throw new PaymentRejectedException(result.reason());
        }

        return Receipt.forOrder(order);
    }
}
~~~

An adapter is responsible for translating the business contract into concrete SDK calls and converting SDK responses back into result types the business logic understands:

~~~java
final class StripePaymentAdapter implements PaymentPort {
    private final StripeClient client;

    StripePaymentAdapter(StripeClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        StripeResponse response = client.createCharge(
            amount.minorUnits(),
            method.token()
        );

        return mapToPaymentResult(response);
    }
}
~~~

Dependency diagram after extracting the contract:

~~~mermaid
classDiagram
    class CheckoutService
    class PaymentPort
    class StripePaymentAdapter
    class StripeSDK
    CheckoutService --> PaymentPort : uses contract
    StripePaymentAdapter ..|> PaymentPort : implements
    StripePaymentAdapter --> StripeSDK : calls SDK
~~~

`CheckoutService` still depends on the payment capability, but does not need to know Stripe's SDK classes or response structure. The adapter isolates provider details. If the provider changes, a new adapter can be created satisfying `PaymentPort`; business code remains intact as long as the contract and business semantics still meet requirements.

The contract must accurately reflect the consumer's needs. If `PaymentPort` merely renames the Stripe SDK's methods and data types, it still passes the provider dependency through an intermediate layer. A good contract expresses business intent rather than copying the underlying implementation structure.

## 5. How do Dependency Inversion and dependency injection work together?

These two concepts are related, yet address two different parts of design.

**The Dependency Inversion Principle (DIP)** is a principle for organizing dependency direction: high-level policies should not be governed by low-level details; both should rely on an appropriate abstraction. In the example, `CheckoutService` is business policy, while the payment SDK is technical detail. Both the service and the adapter rely on `PaymentPort`.

**Dependency injection (DI)** is a technique for supplying a dependency from outside instead of letting the component create that dependency itself. `CheckoutService`'s constructor takes `PaymentPort`; the application startup site selects the concrete adapter:

~~~java
PaymentPort paymentPort = new StripePaymentAdapter(stripeClient);
CheckoutService checkout = new CheckoutService(paymentPort);
~~~

This wiring typically sits at the composition root, where the application assembles components and configures how they collaborate. When running tests, a `FakePaymentPort` or `InMemoryPaymentPort` can be passed in.

DI alone does not guarantee loose coupling. If the constructor directly takes `StripeClient`, or the interface exposes Stripe-specific data types, business logic remains bound to the provider. You must design the right contract first, and then use DI to supply the appropriate implementation to the consuming component.

## 6. Not all dependency types vanish when extracting an interface

A good boundary clarifies the remaining dependencies so the development team can manage them:

- **Type and source-code dependencies:** a component uses published interface names, data types, or libraries.
- **Data dependencies:** both sides must understand the structure, meaning, units, and rules of exchanged data.
- **Runtime dependencies:** a component requires its partner to be available, respond within a deadline, or maintain a certain state.
- **Semantic dependencies:** both sides must agree on meanings such as "paid," "processing," or "safe to retry."
- **Deployment dependencies:** components may need to be released, configured, or upgraded according to compatibility rules.

For instance, switching synchronous calls to a message queue can reduce the sender's need to know the receiver's address and response time. However, sender and receiver still depend on event schemas, event semantics, delivery rules, processing order, and retry policies. Asynchronous communication can change the shape of dependencies, not automatically eliminate them.

Similarly, two services sharing one database may not call each other directly, yet remain coupled through table schemas, update rules, and assumptions about data. A new interface also will not solve the problem if the contract still exposes those volatile details.

## 7. Boundary testing to verify the contract

Boundary testing helps verify that components collaborate properly according to their published contract:

1. **Unit tests for business policy:** pass a `FakePaymentPort` into `CheckoutService`. Verify that the order is confirmed when payment succeeds and rejected when the result is not approved. The fake allows controlling outcomes without calling the real provider.
2. **Contract tests for the adapter:** verify that `StripePaymentAdapter` converts inputs, success results, rejection results, and technical errors in accordance with `PaymentPort`.
3. **Selective integration tests:** verify configuration, authentication, and actual communication with the external system in an appropriate environment. This test type adds evidence about integration, without needing to run inside every unit test.
4. **Contract compatibility tests:** when multiple parties implement or consume the same API/event, verify that schema and behavior changes remain compatible with stakeholders.

Do not mock every internal class just to create a sense of separation. Prioritize testing contracts at meaningful boundaries: where your component communicates with external systems, other modules, or components with independent change lifecycles.

## 8. Choosing the right degree of separation

Separating dependencies is helpful when implementation details change easily, belong to another team, run out-of-process, are hard to test, or may require multiple implementations. For a small, stable class residing within the same module, calling directly can be easier to read and maintain.

Before adding an interface, adapter, or message bus, ask yourself:

- Which capability does this component truly need from its partner?
- Which details are likely to change and currently leaking across the boundary?
- Does the contract speak the business language and expose only needed data?
- Is the consuming component creating or looking up dependencies in many places itself?
- Can the component's policy be tested using a substitute collaborator?
- If the implementation changes, are expected changes confined to the adapter or configuration?

Do not create abstractions just so every class has an interface. Every indirection layer adds a contract that must be named, understood, maintained, and tested. Create a boundary when it clarifies responsibilities, protects business policy, or reduces the impact of a likely change.

## Conclusion

A useful system always contains dependencies because components must collaborate. Loose coupling is the practice of designing those dependencies to be explicit, scoped, directed toward stable contracts, and less prone to leaking implementation details. Encapsulation protects internals; DIP directs the relationship between policy and detail; DI provides implementations at initialization; boundary testing verifies that parties honor the contract. Applied in moderation, the system still collaborates tightly on needed behavior while becoming easier to change and maintain.
