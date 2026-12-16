# Placing Contracts on the Consumer Side with Appropriate Ownership

A business module needs to persist orders, process payments, or retrieve shipping information. If that module directly references concrete classes of a database, SDK, or vendor, the dependency direction pulls business policy toward technical details. When details change, the business module may have to change as well.

The Dependency Inversion Principle (DIP) proposes inverting source-code dependencies: high-level and low-level modules should both depend on appropriate abstractions; abstractions should not depend on details, while implementation details should depend on abstractions. A crucial decision when applying this principle is **where to place the contract and who owns it**.

For a capability needed by a business module, the contract should usually be defined on the side that has that need. The consuming module describes what it needs in business language; adapters on the infrastructure side implement the contract and translate to specific APIs or SDKs. This placement gives the consumer control over the contract it depends on, while external details can change independently.

After this lesson, you will be able to:

- Explain why abstraction ownership location affects dependency direction.
- Place ports/contracts on the module that has the need and place adapters on the implementation side.
- Distinguish source-code dependencies from runtime call flows and understand the role of the composition root.
- Recognize contracts dominated by technical details or placed in the wrong module.
- Distinguish internal consumer-owned contracts from public APIs published by providers.
- Test dependency direction and implementation substitutability through contracts.

## 1. Why Does Contract Placement Matter?

Suppose `CheckoutService` needs to process a payment. An initial design might have the business class import and instantiate the vendor's concrete client:

```java
package checkout;

import com.vendor.payments.VendorClient;
import com.vendor.payments.VendorCharge;

final class CheckoutService {
    private final VendorClient client = new VendorClient();

    Receipt pay(Order order) {
        VendorCharge charge = client.createCharge(order.total());
        return new Receipt(charge.reference());
    }
}
```

`CheckoutService` both executes order orchestration rules and knows how to instantiate the SDK, response types, and vendor-specific APIs. If the vendor changes, business code may have to be edited. The high-level module depends on a low-level detail.

We can add an interface, yet the interface's placement still matters. If the interface is placed in the SDK adapter's package and uses `VendorCharge`, dependency on the vendor remains in the contract. Simply changing a class to an interface is not enough to invert dependencies.

```mermaid
flowchart LR
    Checkout[CheckoutService] --> VendorContract[Contract with Vendor Types]
    VendorContract --> VendorSDK[Vendor SDK]
```

A good contract must express `CheckoutService`'s needs rather than copying the SDK's structure. Then the business module can own the abstraction, and the adapter depends on this abstraction to connect to the vendor.

## 2. Contracts Belong to the Side with the Need

Across an internal collaboration boundary, start with the question: **what capability does the consuming module need to carry out its policy?** That module defines the contract expressing the needed capability.

For example, checkout needs a capability to "collect payment for an order" and a business outcome sufficient to continue the workflow. The contract could be:

```java
package checkout.application;

public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

The `PaymentRequest` and `PaymentResult` types also belong to the application's language. They should not contain SDK-specific types such as `VendorCharge`, `VendorErrorCode`, or vendor HTTP settings.

`CheckoutService` uses that contract:

```java
package checkout.application;

final class CheckoutService {
    private final PaymentGateway payments;

    CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }

    Receipt pay(Order order) {
        PaymentResult result = payments.charge(
            new PaymentRequest(order.id(), order.total())
        );
        return Receipt.from(result);
    }
}
```

The checkout module decides the needed operation, input data, results, and business errors it can handle. The contract is designed around those needs, so the module does not have to change just because an SDK renames methods or alters response shapes.

## 3. Adapters on the Implementation-Detail Side

The infrastructure module provides adapters implementing the application's contracts. Adapters are responsible for translating between the application model and specific APIs:

```java
package infrastructure.payment;

import checkout.application.PaymentGateway;
import checkout.application.PaymentRequest;
import checkout.application.PaymentResult;

final class VendorPaymentAdapter implements PaymentGateway {
    private final VendorClient client;

    VendorPaymentAdapter(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        VendorCharge response = client.createCharge(
            request.orderId().value(),
            request.amount().value(),
            request.amount().currency().code()
        );

        return PaymentResult.accepted(response.reference());
    }
}
```

The adapter knows the SDK and depends on it. The adapter also knows the `PaymentGateway` contract because it must implement it. Source-code dependency direction points toward the abstraction owned by the application module.

```mermaid
flowchart LR
    subgraph App[Application Module]
        Checkout[CheckoutService]
        Port[PaymentGateway]
        Checkout --> Port
    end
    subgraph Infra[Infrastructure Module]
        Adapter[VendorPaymentAdapter]
        SDK[Vendor SDK]
        Adapter -. implements .-> Port
        Adapter --> SDK
    end
```

When changing vendors, you can write `AnotherVendorPaymentAdapter` also implementing `PaymentGateway`. `CheckoutService` continues depending on the same contract. The new adapter handles translating vendor differences.

## 4. Source-Code Dependencies Differ from Runtime Call Flows

Architecture diagrams must distinguish two directions:

- **Source-code dependency direction:** which module imports, references, or implements types from which module.
- **Runtime control flow:** which implementation actual calls reach after the application is wired.

In the example above, `CheckoutService` source code depends on `PaymentGateway`. `VendorPaymentAdapter` also depends on `PaymentGateway` because it implements the interface. At runtime, `CheckoutService` calls `payments.charge(...)`; the injected object is `VendorPaymentAdapter`, so the call executes in the adapter and passes through to the SDK.

```mermaid
sequenceDiagram
    participant C as CheckoutService
    participant A as VendorPaymentAdapter
    participant S as Vendor SDK
    C->>A: charge(request) via injected PaymentGateway
    A->>S: createCharge(...)
    S-->>A: VendorCharge
    A-->>C: PaymentResult
```

Runtime call flow can go from the application module outward to infrastructure while source-code dependency direction still points inward to the application's abstraction. That is the core meaning of Dependency Inversion; it does not require every runtime call to go from details toward business logic.

## 5. Composition Root Connects Contracts to Implementations

If business modules only know interfaces, something must select concrete implementations. That place is commonly called the **composition root**: the application's wiring point, such as startup configuration or a dependency injection container.

```java
final class ApplicationBootstrap {
    Application start() {
        VendorClient vendorClient = new VendorClient(loadVendorConfig());
        PaymentGateway payments = new VendorPaymentAdapter(vendorClient);

        CheckoutService checkout = new CheckoutService(payments);
        return new Application(checkout);
    }
}
```

The composition root knows both abstractions and implementations to connect them. It is the right place to decide whether to use a production adapter, sandbox adapter, or test fake. Business modules do not instantiate adapters themselves and do not look up implementations through a global service locator.

With a DI framework, configuration may declare a binding between `PaymentGateway` and `VendorPaymentAdapter`. Whether using a framework or manual instantiation, the principle stays the same: choosing implementations happens at the wiring point, while consuming modules only receive the contracts they need.

## 6. Contracts Must Be Written in the Owner's Language

An interface placed in the right package can still be semantically wrong if it mirrors implementation details. Check the contract's names and data types:

| Detail-Driven Contract | Need-Expressing Contract |
|---|---|
| `VendorClientWrapper` | `PaymentGateway` |
| `createVendorCharge(VendorChargeRequest)` | `charge(PaymentRequest)` |
| Returns `VendorCharge` | Returns `PaymentResult` |
| Throws `VendorTransportException` directly | Maps to handleable application errors |
| Accepts `VendorConfig` | Accepts business data needed for the operation |

A contract should declare:

- Operation purpose and input preconditions.
- Outcome meaning, including accepted or declined statuses.
- Business errors the caller can handle.
- Side effects and consistency guarantees, if any.
- What callers can rely on without knowing the implementation.

For example, `PaymentResult.accepted(reference)` expresses the outcome in application language. An adapter can map one or more SDK statuses to this outcome. If a new provider has different statuses, the adapter handles translation and tests must verify that semantics remain valid.

## 7. Avoid Creating Abstractions Just to Invert on Paper

Not every class needs an interface. Creating an interface for every class can increase type counts and configuration without producing useful boundaries.

A separate contract is valuable when:

- A business module needs isolation from a detail likely to change.
- Multiple valid implementations exist, such as production, sandbox, and fake.
- A boundary needs independent testing or has distinct ownership.
- The contract describes a meaningful business capability.

A contract may be unnecessary when:

- A class is a small, stable internal detail used only within the same module.
- An interface merely duplicates one implementation without protecting any boundary.
- Generic contracts like `IManager` or `IProcessor` express no concrete need.
- The interface forces creating extra data types and conversions with no clear benefit.

The goal is not to increase the number of abstractions, but to place needed abstractions where decisions and needs are owned.

## 8. Interface Segregation and Need-Specific Contracts

When a module consumes an overly broad interface, it depends on many operations it does not need. The Interface Segregation Principle (ISP) recommends splitting contracts by client need groups so each client depends only on relevant operations.

For example, a broad infrastructure interface:

```java
interface PaymentPlatform {
    PaymentResult charge(PaymentRequest request);
    void refund(RefundRequest request);
    SettlementReport settle(SettlementPeriod period);
    void configureWebhook(WebhookConfig config);
}
```

`CheckoutService` needs only `charge`, yet must depend on refund, settlement, and webhook types. Contracts can be split by need:

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

interface RefundProcessor {
    RefundResult refund(RefundRequest request);
}

interface SettlementReader {
    SettlementReport read(SettlementPeriod period);
}
```

These contracts can be implemented by the same physical adapter if appropriate, while each module depends only on the capability it uses. Splitting contracts should reflect meaningful groups of needs, not mechanically splitting every single method.

## 9. When Should a Contract Belong to the Provider?

The rule of placing contracts on the consumer side applies primarily to internal abstractions that a module uses to invoke an external capability. However, not every contract in every context is consumer-defined.

For a public API or distributed service, the provider is typically responsible for publishing and managing the service contract: endpoints, request/response schemas, status meanings, authentication, rate limits, and compatibility policies. The provider owns the capability and must ensure the published API operates according to commitments.

A consumer cannot unilaterally change a provider's public contract. However, the consumer can define an **internal port** tailored to its own needs and use an adapter to translate between that port and the external API.

```mermaid
flowchart LR
    subgraph Consumer[Consumer Application]
        UseCase[Use case]
        Port[Consumer-owned internal port]
        Adapter[Consumer adapter]
        UseCase --> Port
        Adapter -. implements .-> Port
    end
    API[Provider-managed public API]
    Adapter --> API
    Provider[Provider service] --> API
```

For example, a shipping provider publishes a REST API with its own schema. Your application should not ask the provider to change its schema just to match your internal `ShippingQuote`. Instead, `ShippingRateProvider` can be your application's port; `PartnerShippingAdapter` calls the REST API and translates responses into `ShippingQuote`.

Distinguish the two ownerships:

- **The provider owns the public service contract** and is responsible for compatibility with consumers.
- **The consumer owns the internal abstraction** expressing what its use cases need, while deciding how to isolate external APIs.

In an event-driven system, publishers typically manage the schema and semantics of public events they emit. Consumers can verify their assumptions using consumer-driven contract tests and use adapters to translate payloads into internal models. Testing from consumer expectations provides compatibility evidence; it does not transfer ownership of the public API from publisher to consumer.

## 10. Testing Dependency Direction and Contracts

Tests must verify both source-code dependency direction and implementation behavior at the boundary.

| Test Type | What to Verify | Example |
|---|---|---|
| Use-case unit tests | Business logic only needs the port and handles results/errors properly | Use `FakePaymentGateway` to verify checkout when payment succeeds or declines |
| Adapter contract tests | Adapter translates API/SDK to application contract properly | `VendorCharge` maps to `PaymentResult` and errors map appropriately |
| Integration tests | Adapter integrates properly with external systems or sandboxes | Requests sent to vendor contain accurate data and configuration |
| Architecture tests | Business modules do not depend on infrastructure packages | Verify `checkout.application` does not import `infrastructure.payment` |
| Consumer/provider contract tests | Public API meets agreed schemas and expectations | Provider verifies responses are compatible with registered consumers |

A fake should implement the semantics of the port, not simulate SDK details. If `CheckoutService` unit tests have to construct `VendorCharge` or mock `VendorClient`, the abstraction is not hiding external details.

Architecture tests can check package or module dependency rules in CI. For instance, the application module may depend on domain and its ports; the infrastructure module may depend on application ports; the application module must not import infrastructure packages. Rules must be tailored to the project's actual structure.

## 11. Signs a Contract Is on the Wrong Side

When reviewing architecture, watch for:

- Business modules importing vendor SDKs, ORMs, or vendor data types.
- Interfaces placed in infrastructure modules while describing an internal use case's need.
- Contracts containing table names, SQL statements, HTTP headers, or SDK response types even though callers do not need to know them.
- Swapping implementations forcing changes to the consuming module's signatures or types.
- Callers having to invoke multiple internal steps in a strict sequence to complete one operation.
- Large interfaces forcing modules to depend on unrelated capabilities.
- Business unit tests having to mock concrete infrastructure classes.
- Unclear composition root; business modules looking up or instantiating implementations themselves.

These are signals to investigate. An infrastructure module may reasonably provide a shared abstraction in some cases, yet you must determine who owns the contract's semantics and who is responsible when it changes.

## 12. Process for Placing Contracts Properly

When designing a new collaboration boundary or refactoring existing dependencies, follow this sequence:

1. **Identify the need.** Write down clearly what capability, input data, and meaningful results the use case requires.
2. **Identify the semantic owner.** Which module decides the rules and owns responsibility for the behavior the caller needs?
3. **Define a minimal port.** Place the contract near the consuming module if it is an internal abstraction; use domain data types.
4. **Remove implementation details from the contract.** Do not expose SDK types, ORMs, storage schemas, or provider configs unless intentional.
5. **Write the adapter.** Place the adapter on the integration side; translate requests, responses, and errors between the internal contract and the concrete API.
6. **Wire at the composition root.** Choose implementations and supply them via dependency injection.
7. **Test contracts and dependency direction.** Test the use case with fakes, adapters with contract/integration tests, and module dependencies with architecture tests.
8. **Assess public API ownership.** When integrating with external services, respect provider-published contracts and keep consumer internal ports separate.

Once complete, try swapping the adapter with another implementation in a test environment. If the business module still compiles and contract behavior remains unchanged, the boundary successfully isolates implementation details.

## 13. Applied Scenario: Replacing a Shipping Provider

An application needs shipping rate quotes. Initially, `CheckoutService` calls `PartnerClient` directly, reads `PartnerQuoteResponse`, and handles partner status codes. Later, the business wants to support a second provider.

If the contract is placed on the checkout side, the application can define:

```java
interface ShippingRateProvider {
    ShippingQuote quote(ShippingRequest request);
}
```

`PartnerOneShippingAdapter` and `PartnerTwoShippingAdapter` implement this port. Each adapter translates internal requests into the partner's API and maps responses back to `ShippingQuote`. `CheckoutService` simply selects quotes according to the application's business rules.

If the second partner represents delivery times or surcharges differently, the adapter handles the difference. If the two providers have non-equivalent semantics, the contract must be extended intentionally or the use case must represent the difference. Do not force all differences into a vague generic field just to keep the interface unchanged.

## Takeaways

For internal abstractions, place contracts on the side of the module that has the need and owns the operation's semantics. Business modules define ports in their own language; infrastructure adapters implement ports and translate to specific SDKs, databases, or APIs. The composition root wires implementations via dependency injection. Source-code dependency direction can point toward abstractions while runtime call flow goes outward to adapters. For public APIs, providers still own and manage service contracts; consumers can create their own internal ports and adapters to protect their use cases. A contract only adds value when it accurately describes needs, avoids exposing unnecessary details, and is tested with substitutable implementations.
