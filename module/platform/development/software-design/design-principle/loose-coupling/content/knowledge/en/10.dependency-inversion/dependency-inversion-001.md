# Problems When High-Level Policy Depends on Low-Level Implementation

In a software system, business policy describes what the system needs to do and which rules must remain true. Implementation details such as databases, payment libraries, web frameworks, or email senders provide the mechanism to perform those concrete tasks. When high-level policy depends directly on low-level implementation classes, technical changes can leak into business logic and force multiple parts of the system to change together.

This is a common source of tight coupling. The business module has to know which technology is used, how objects are instantiated, library-specific data types, and even infrastructure-originated errors. As a result, a change in a database or third-party provider can affect a business workflow even when the business requirements have not changed.

The Dependency Inversion Principle addresses this issue by organizing dependencies around appropriate abstractions. To understand why this principle is needed, we must first identify the difficulties that arise when high-level policy depends on low-level implementation.

After this lesson, you will be able to distinguish high-level policy from low-level implementation details, recognize direct dependencies on concrete classes, analyze the cascading impact of technical changes, and explain why this dependency direction reduces testability, maintainability, and implementation substitutability.

## 1. High-Level Policy and Low-Level Implementation

**High-level policy** contains the application's important business rules and decisions. It describes goals and processing steps in business language, such as:

- Determining whether an order is eligible for confirmation.
- Calculating the amount a customer needs to pay.
- Deciding whether a refund request is valid.
- Applying credit limits or approval rules.
- Determining the next state of a workflow.

**Low-level implementation/detail** provides the technical mechanisms for the policy to carry out its work:

- Storing and querying data using PostgreSQL, MySQL, or another database management system.
- Calling a payment provider's API.
- Sending emails via SMTP or a notification service.
- Reading files, writing to object storage, or publishing messages to a broker.
- Using specific frameworks, libraries, and protocols.

These two types of components must collaborate, yet they have different reasons to change. Policy changes when business rules change; implementation changes when technologies, providers, configurations, or operational requirements change. If policy depends directly on implementation details, both kinds of changes become locked together.

## 2. Direct Dependency on Concrete Classes

Consider an order confirmation workflow. The policy needs to validate the order, collect payment, and save the result. An initial implementation might put all of this into the same service:

```java
class ConfirmOrderService {
    private final MySqlOrderRepository orders;
    private final StripePaymentClient payments;

    ConfirmOrderService(
        MySqlOrderRepository orders,
        StripePaymentClient payments
    ) {
        this.orders = orders;
        this.payments = payments;
    }

    void confirm(String orderId) {
        OrderRow order = orders.findById(orderId);
        if (order == null || !order.isReadyToConfirm()) {
            throw new IllegalStateException("Order is not valid");
        }

        StripeChargeResponse charge = payments.charge(
            order.customerToken(), order.totalInCents()
        );

        if (!charge.isSuccessful()) {
            throw new IllegalStateException("Payment failed");
        }

        order.markConfirmed(charge.transactionId());
        orders.update(order);
    }
}
```

`ConfirmOrderService` both contains the order confirmation rules and knows about `MySqlOrderRepository`, `OrderRow`, `StripePaymentClient`, and `StripeChargeResponse`. The business policy has to know how to read data from MySQL and how to call a specific payment provider. Even though the implementations are passed via the constructor, the class still depends on concrete types; Dependency Injection alone does not invert the direction of dependency.

If the class instantiates the repository and client internally, technology choice, connection configuration, and infrastructure initialization are also mixed directly into the order confirmation logic. Even when instantiated externally, concrete types still tie the policy to specific implementations. To swap implementations or test the service, developers must deal with these concrete dependencies.

## 3. Dependency Direction Causes Changes to Propagate

In the example above, the compile-time dependency relationships can be visualized as follows:

```mermaid
flowchart LR
    Policy[ConfirmOrderService\nBusiness policy]
    MySQL[MySqlOrderRepository\nStorage detail]
    Stripe[StripePaymentClient\nPayment detail]
    Policy --> MySQL
    Policy --> Stripe
```

The arrows show that `ConfirmOrderService` knows and directly uses the concrete classes. When a detail changes, the policy source code may also have to change.

For example:

- Switching from MySQL to PostgreSQL may require changing the repository, record types, and query error handling.
- Changing payment providers may require changing requests, responses, status codes, and exceptions.
- Changing the persistence framework may alter how entities are loaded or how transactions are managed.
- Adding an asynchronous payment mechanism may force the business workflow to know provider-specific callbacks or messages.

In each case, the business requirement—"confirm a valid order and collect payment"—may remain unchanged. However, because the policy depends on the implementation, technical changes force modifications to the policy.

## 4. Resulting Problems

### 4.1. Technical Changes Cause Cascading Impact

When a business class directly imports database or SDK types, changes in the library can ripple into business classes and their consumers. If multiple use cases share those implementation types, the scope of change becomes even wider.

A schema change can cause the repository to return a different type; the business service must update how it reads data; controllers or other modules then have to adjust to the new type. A change originally belonging to a single adapter or technology can turn into a cross-layer change.

### 4.2. Difficult to Replace Technologies and Providers

If business logic knows Stripe's API directly, switching to another provider is not just swapping a client. Business classes may have to understand a new payment model, state transitions, and error handling.

Similarly, if a business workflow depends on an ORM's entities or API, changing the ORM or storage structure can require modifying many use cases. Replacement cost rises because technical details have become part of the business model.

### 4.3. Testing Business Logic Requires Real Infrastructure

A service that instantiates `MySqlOrderRepository` and `StripePaymentClient` itself is hard to replace with a fake or stub. Unit tests may need to start a database, configure credentials, open network connections, or call a provider's sandbox.

This makes tests slow, hard to repeat reliably, and prone to environment failures. A connection glitch or external service rate limit can cause business rule tests to fail even though the logic under test has not changed.

### 4.4. Difficult to Control Errors and Semantics

Low-level SDKs often have their own exceptions, status codes, and response types. If business policy handles these details directly, it can become entangled with how a specific provider represents timeouts, declines, or connection errors.

Policy should work with business-meaningful concepts, such as "payment accepted", "declined", or "outcome unknown". Mapping from technical errors to meaningful outcomes should be handled at the implementation boundary.

### 4.5. Hard to Understand and Maintain Source Code

A policy class that simultaneously orchestrates business rules, opens database connections, builds HTTP requests, and converts responses has too many reasons to change. Readers must understand both the business domain and the technology just to follow one workflow.

When responsibilities are mixed, small changes easily introduce side effects, and code reviews struggle to pinpoint which part is actually responsible for a behavior.

## 5. Example of Impact When Changing Providers

Suppose a refund policy directly depends on a payment SDK:

```java
class RefundService {
    private final AcmePayClient client;

    RefundService(AcmePayClient client) {
        this.client = client;
    }

    void refund(String paymentReference, long amount) {
        AcmeRefundResult result = client.refund(
            paymentReference,
            amount,
            AcmeRefundMode.IMMEDIATE
        );

        if (result.status() == AcmeRefundStatus.ACCEPTED) {
            // Update business state...
        } else if (result.status() == AcmeRefundStatus.PENDING_REVIEW) {
            // Await processing...
        } else {
            throw new AcmePayException(result.errorCode());
        }
    }
}
```

When switching to another provider, `RefundService` might have to change:

- Request names and structures.
- Response types and status codes.
- How immediate or pending-review refunds are represented.
- Exceptions and retry rules.
- How transaction IDs and reconciliation information are retrieved.

If the refund policy only needs to know the outcome in business terms, depending on the entire `AcmePay` model is unnecessary. That dependency causes a provider change to directly impact high-level rules.

## 6. Distinguishing Source Code Dependencies from Runtime Call Direction

A common point of confusion is that the dependency direction in source code does not have to match the call direction at runtime.

For instance, a business workflow can call a `PaymentPort` port; the port's implementation calls the provider's SDK. At runtime, the policy calls the adapter, and the adapter calls the SDK. In terms of source code structure, however, the policy only needs to know the `PaymentPort` contract, while the adapter knows both the contract and the SDK.

What matters in this lesson is **which concrete types and decisions high-level policy depends on**. If it imports SDK or ORM classes, source code dependencies reach into implementation details. If it only knows an abstraction reflecting business needs, the implementation can vary behind that abstraction.

One should not conclude that all calls to infrastructure are wrong. A system needs to store data or call external services. The problem is when policy logic is forced to know how infrastructure performs that work.

## 7. Signs of High-Level Depending on Low-Level

When reviewing source code, look for the following signs:

| Sign | Example | Risk |
|---|---|---|
| Business service instantiates infrastructure classes | `new MySqlOrderRepository(...)` | Policy selects and binds itself to an implementation |
| SDK types appear in business signatures | `StripeChargeResponse` as the return type of a use case | The provider becomes part of the internal contract |
| ORM entities leak outside the data module | Controllers or other services receive `OrderEntity` | Schema and ORM lifecycle leak across boundaries |
| Policy handles technical exceptions | Catching `VendorTimeoutException` inside business logic | Business rules depend on how the provider reports errors |
| Unit tests require a database or network | Use case tests must run MySQL and a sandbox | Hard to test independently and reproducibly |
| Swapping implementations forces policy changes | Changing SDKs modifies multiple services | Abstraction boundary is not appropriate |

Not every library import is a bad dependency. A standard library or common value type can be a reasonable dependency. Focus on details that can change independently of the policy and are forcing consumers to know too much.

## 8. Scope of Change and Coordination Cost

Direct dependencies often trigger a chain of work:

1. Change the technology or provider.
2. Update the implementation's data types, API, or configuration.
3. Modify business services that use the concrete types.
4. Modify controllers, modules, or consumers that depend on the changed signatures.
5. Update numerous unit tests and integration tests.
6. Coordinate builds, releases, and error handling across multiple components.

The wider the scope of change, the harder it is to isolate bugs and determine ownership. A technical module with many consumers can become a dependency bottleneck; if business policy also depends directly on it, technical changes easily impact multiple business flows.

## 9. Solution Direction: Make Policy Depend on What It Needs

When spotting this problem, the first step is identifying what the policy actually needs from the implementation. For example, `RefundService` needs to request a refund and know the business outcome. It does not need to know which SDK is being used.

An abstraction can express that need:

```java
record RefundRequest(String paymentReference, long amountInCents) {}

enum RefundOutcome {
    ACCEPTED,
    PENDING,
    REJECTED
}

interface RefundPort {
    RefundOutcome refund(RefundRequest request);
}
```

The business policy works against the contract:

```java
class RefundService {
    private final RefundPort refunds;

    RefundService(RefundPort refunds) {
        this.refunds = refunds;
    }

    void refund(String paymentReference, long amountInCents) {
        RefundOutcome outcome = refunds.refund(
            new RefundRequest(paymentReference, amountInCents)
        );

        switch (outcome) {
            case ACCEPTED -> markRefunded(paymentReference);
            case PENDING -> markRefundPending(paymentReference);
            case REJECTED -> throw new IllegalStateException(
                "Refund request was rejected"
            );
        }
    }

    private void markRefunded(String reference) {
        // Update business state...
    }

    private void markRefundPending(String reference) {
        // Await processing result...
    }
}
```

An outer adapter translates this contract to the provider's SDK. If the SDK changes, the adapter can change while `RefundService` continues working with `RefundPort`.

This is the organizational direction expressed by Dependency Inversion: high-level modules and low-level modules both depend on an appropriate abstraction; implementation details depend on the abstraction rather than forcing the abstraction to depend on details.

## 10. The Role of Dependency Injection

When policy does not instantiate concrete implementations itself, a component at the application edge can assemble objects and supply the appropriate dependencies. Providing dependencies from the outside like this is called **Dependency Injection**.

For example, the composition root can instantiate `VendorRefundAdapter` and pass it into `RefundService` via its constructor. In tests, a fake `RefundPort` can be passed to simulate refund outcomes.

Dependency Injection helps separate implementation selection from business logic. However, merely passing a concrete class via a constructor does not fully solve the problem if the policy still depends on that class's specific types. An appropriate abstraction is required, and the contract must not expose implementation details.

## 11. Testing Policy Without Real Implementations

When policy depends on an abstraction, it can be tested with a fake or stub:

```java
class FakeRefundPort implements RefundPort {
    private final RefundOutcome nextOutcome;

    FakeRefundPort(RefundOutcome nextOutcome) {
        this.nextOutcome = nextOutcome;
    }

    @Override
    public RefundOutcome refund(RefundRequest request) {
        return nextOutcome;
    }
}
```

Tests for `RefundService` can sequentially supply `ACCEPTED`, `PENDING`, and `REJECTED` outcomes and verify the corresponding business state. The test does not need to call a payment provider or make network connections.

Real implementations still need separate testing:

- Unit tests for the adapter to verify request, response, and error mapping.
- Contract tests to verify the adapter satisfies `RefundPort`.
- Integration tests with the provider's sandbox or test environment to verify real communication.

Separating tests this way keeps policy tests fast and stable while still verifying infrastructure risks.

## 12. Not Every Low-Level Dependency Needs an Abstraction

Creating an abstraction for every class can make a system more complex without significantly reducing coupling. A pure, stable utility class or a small value type can be used directly if it does not lock policy into volatile implementation decisions.

Consider an abstraction when:

- The implementation is likely to be replaced due to technology, provider, or environment changes.
- Business policy needs to be tested independently of infrastructure.
- Multiple implementations can fulfill the same need.
- Implementation types or errors are leaking across the business boundary.
- A technical change frequently forces high-level modules to change alongside it.

An abstraction should express the policy's needs, not just rename a concrete class. If `RefundPort` exposes all SDK request types and exceptions, the dependency remains despite having an interface.

## 13. Process for Analyzing a Dependency

When a business module depends on a low-level implementation, follow this sequence:

1. **Identify the high-level policy.** Clearly state the business rules and goals the class is carrying out.
2. **List concrete dependencies.** Find the repositories, SDKs, ORM entities, clients, frameworks, and exceptions being used.
3. **Determine the actual needs.** Which operations, data, outcomes, and guarantees does the policy need from each dependency?
4. **Separate implementation decisions.** Identify which parts belong to the database, provider, or framework and can change independently.
5. **Propose an appropriate abstraction.** Define the contract in business terms and expose only what the consumer needs.
6. **Move instantiation to the application edge.** Supply implementations via Dependency Injection.
7. **Test both sides.** Test the policy with fakes and test the adapter against the contract and appropriate infrastructure.
8. **Evaluate change impact.** Try swapping the implementation or external data types and confirm the policy needs no edits if the contract holds.

## 14. Self-Assessment Checklist

- Does high-level policy directly import database, SDK, or framework classes?
- Does the policy instantiate concrete clients or repositories itself?
- Do infrastructure data types and exceptions appear in business contracts?
- Would a technical change force edits to business logic even though business rules have not changed?
- Can the policy be tested without connecting to a database or network?
- Does the abstraction accurately describe the policy's needs?
- Can implementations be swapped via Dependency Injection without modifying the consumer?
- Is the adapter responsible for converting technical types and errors into the appropriate contract?

If several answers show that policy must know implementation details, review the dependency direction and contract boundaries before expanding the system further.

## Conclusion

When high-level policy depends directly on low-level implementation, technology changes can leak into business logic, making implementations harder to swap, increasing testing costs, and widening maintenance scope. Instantiating infrastructure inside policy and letting provider data types or errors appear in contracts tighten coupling even further. Identifying and separating volatile decisions from policy is the first step toward applying Dependency Inversion, placing abstractions at the right boundaries, and providing implementations via Dependency Injection. Consequently, business rules can remain more stable as underlying technologies change.
