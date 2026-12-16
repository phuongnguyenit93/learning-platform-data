# Distinguishing Dependency Inversion from Merely Adding an Interface

A business class may call an interface instead of calling a concrete class directly, yet the system may still not have applied the **Dependency Inversion Principle (DIP)**. If the interface is placed in an infrastructure module and the business module has to import it, source-code dependency direction still runs from business policy toward technical details. The call syntax became more abstract, but contract definition authority and dependency direction have not changed.

DIP requires that high-level policies not depend on low-level details; both should depend on appropriate abstractions. The abstraction expresses the policy's stable needs, while implementation details depend on that abstraction. Therefore, to distinguish DIP from merely adding an interface, examine **who defines the contract, which module imports which module, and whether implementation details must conform to policy needs**.

In loose coupling design, dependency direction matters because it determines which changes can spread where. When business logic depends on policy-owned abstractions, swapping a database, payment gateway, or external library can be handled in adapters without forcing policy to change alongside it.

## 1. DIP Is About Dependency Direction

Dependency Inversion is a design principle in the SOLID group. It can be stated in two parts:

1. High-level modules containing policies or business rules should not depend directly on low-level modules containing technical details. Both should depend on abstractions.
2. Abstractions should not depend on details; details should implement and depend on abstractions.

**High-level modules** decide what the system must do and under which rules. For example: confirming an order, applying a refund policy, or deciding whether a request qualifies for acceptance.

**Low-level modules** execute the details serving those policies. For example: SQL access, HTTP calls, file writes, sending emails, or calling a vendor SDK.

**Abstractions** describe capabilities that high-level modules need from the outside. They can be interfaces, abstract classes, function types, protocols, or message contracts. What matters is that the abstraction is designed around consumer needs and does not force business policy to understand technical details.

DIP does not require removing all dependencies. A use case still needs to persist data or submit payments. This principle structures dependencies so policy is not bound to how those capabilities are implemented.

## 2. Interfaces and DIP Answer Two Different Questions

An interface is a language construct for describing a communication shape. DIP is a principle for organizing modules and dependency direction. Adding an interface can reduce coupling to a concrete class, but that action alone does not prove dependency direction has been inverted.

| Organization | What Changed | What to Check |
|---|---|---|
| Calling a concrete class directly | Consuming module depends on a concrete implementation | Swapping implementations usually forces modifying the consuming module |
| Adding an interface in the infrastructure module; business imports it | Calls rely on an abstract type | Business module still depends on the infrastructure package owning the interface |
| Placing a port at the policy boundary; infrastructure adapter implements it | Details depend on the contract needed by policy | This matches DIP dependency direction if the contract and boundary genuinely reflect business needs |

For example, creating **IStripePaymentService** does not make the system independent of Stripe. If the use case must import that type, pass Stripe-specific request/response objects, or understand SDK-specific error codes, policy remains shaped by vendor details.

A generically named interface such as **IPaymentGateway** is also insufficient. If it merely copies a concrete SDK's API verbatim, contains SDK-specific data types, or lives in an infrastructure package that application must depend on, that abstraction does not genuinely protect policy.

## 3. Case 1: Direct Dependency on Technical Details

Suppose an order-placement use case needs to collect payment. The first version instantiates a vendor's SDK itself:

~~~ts
class PlaceOrderService {
  private readonly payment = new StripeClient(process.env.STRIPE_KEY!);

  async execute(order: Order): Promise<void> {
    await this.payment.charges.create({
      amount: order.totalMinor,
      currency: order.currency,
      metadata: { orderId: order.id }
    });

    order.markPaid();
  }
}
~~~

**PlaceOrderService** is doing multiple jobs at once:

- Orchestrating the ordering workflow.
- Selecting the payment provider.
- Instantiating the SDK and reading vendor-specific configuration.
- Converting the `Order` model into an SDK request.
- Interpreting the payment outcome.

When switching providers, changing SDKs, or changing authentication, the business class may need edits. When testing, it easily becomes tied to configuration and environments of the real service.

This is a direct dependency from high-level policy to low-level detail. Renaming the class or wrapping the SDK in a helper does not solve it fundamentally if the use case still knows and depends on those details.

## 4. Case 2: Adding an Interface Without Inverting Dependency Direction

An interface can be created inside the infrastructure package:

~~~ts
// infrastructure/payment/stripe-payment.ts
export interface PaymentGateway {
  charge(request: StripeChargeRequest): Promise<StripeChargeResponse>;
}

export class StripePaymentGateway implements PaymentGateway {
  async charge(
    request: StripeChargeRequest
  ): Promise<StripeChargeResponse> {
    // Call Stripe SDK.
    return stripeClient.charges.create(request);
  }
}
~~~

Then application imports this interface:

~~~ts
// application/place-order.ts
import type { PaymentGateway } from "../infrastructure/payment/stripe-payment";

class PlaceOrderService {
  constructor(private readonly payment: PaymentGateway) {}

  async execute(order: Order): Promise<void> {
    await this.payment.charge({
      amount: order.totalMinor,
      currency: order.currency,
      metadata: { orderId: order.id }
    });

    order.markPaid();
  }
}
~~~

The business class no longer instantiates **StripePaymentGateway**, and can accept another object at runtime. This improves implementation substitutability and can be a helpful intermediate step.

However, the compile-time dependency graph still points this way:

~~~text
Application / PlaceOrderService
              |
              | import
              v
Infrastructure / PaymentGateway
              ^
              | implements
              |
Infrastructure / StripePaymentGateway
~~~

Application still must know the infrastructure package to find the contract. Moreover, types **StripeChargeRequest** and **StripeChargeResponse** give the abstraction the vendor's language. When changing SDKs, the contract may have to change with it.

There is an interface, yet contract definition authority remains with infrastructure details. This is why you must inspect the location and contents of the abstraction rather than simply counting interfaces in the codebase.

## 5. Case 3: Inverting Dependencies with a Policy-Owned Port

Start from the use case's need: it needs to request collecting an amount for an order and receive a business-meaningful outcome. Application defines a **port** at the policy boundary:

~~~ts
// application/ports/payment-gateway.ts
export type ChargeRequest = Readonly<{
  orderId: string;
  amountMinor: number;
  currency: string;
}>;

export type ChargeResult =
  | Readonly<{ status: "accepted"; transactionId: string }>
  | Readonly<{ status: "declined"; reason: string }>
  | Readonly<{ status: "pending"; referenceId: string }>;

export interface PaymentGateway {
  charge(request: ChargeRequest): Promise<ChargeResult>;
}
~~~

The use case depends on this port:

~~~ts
// application/place-order.ts
import type {
  PaymentGateway,
  ChargeResult
} from "./ports/payment-gateway";

class PlaceOrderService {
  constructor(private readonly payment: PaymentGateway) {}

  async execute(order: Order): Promise<void> {
    const result: ChargeResult = await this.payment.charge({
      orderId: order.id,
      amountMinor: order.totalMinor,
      currency: order.currency
    });

    if (result.status === "declined") {
      order.rejectPayment(result.reason);
      return;
    }

    if (result.status === "pending") {
      order.markPaymentPending(result.referenceId);
      return;
    }

    order.markPaid(result.transactionId);
  }
}
~~~

The infrastructure adapter depends on the port and translates between the internal contract and the external SDK:

~~~ts
// infrastructure/payment/stripe-payment-adapter.ts
import type {
  PaymentGateway,
  ChargeRequest,
  ChargeResult
} from "../../application/ports/payment-gateway";

export class StripePaymentAdapter implements PaymentGateway {
  constructor(private readonly client: StripeClient) {}

  async charge(request: ChargeRequest): Promise<ChargeResult> {
    const response = await this.client.charges.create({
      amount: request.amountMinor,
      currency: request.currency,
      metadata: { orderId: request.orderId }
    });

    if (response.status === "succeeded") {
      return {
        status: "accepted",
        transactionId: response.id
      };
    }

    if (response.status === "pending") {
      return {
        status: "pending",
        referenceId: response.id
      };
    }

    return {
      status: "declined",
      reason: response.failureCode ?? "payment-declined"
    };
  }
}
~~~

Source-code dependency direction is now:

~~~text
Application / PlaceOrderService
              |
              | defines and uses
              v
Application / PaymentGateway port
              ^
              | implements, imports
              |
Infrastructure / StripePaymentAdapter
              |
              | calls
              v
External Stripe SDK
~~~

Both the use case and the adapter connect to the port, but in different roles:

- Application defines the needed capability and uses the contract.
- The adapter depends on the contract to provide that capability.
- The adapter translates data types and semantics between the internal model and the SDK.
- The SDK does not need to be imported into the business module.

This is dependency direction inversion at the module level. Runtime call flow still goes from the use case to the adapter, while source-code dependencies point inward toward the application-owned abstraction. Runtime call direction and source-code dependency direction are two distinct perspectives.

The example above is illustrative. A real adapter must fully map errors, timeouts, uncertain outcomes, idempotency, and other commitments in the contract; not every unsuccessful response should be treated as having the same declined semantics.

## 6. Abstractions Should Be Designed from Consumer Needs

A good port describes the capability policy needs, not the entire API a provider happens to offer.

For instance, the ordering use case only needs `charge`, whereas a payment SDK has dozens of operations such as managing customers, payment methods, disputes, webhooks, reports, and account settings. Do not pull the entire SDK into a catch-all interface just to "abstract it."

A suitable abstraction typically has these traits:

- **Business language:** operation names and data types express what the use case needs.
- **Small scope:** contains only the operations that consumer uses.
- **Clear semantics:** specifies outcomes, errors, timing, and important side effects.
- **Relative stability:** does not change simply because an adapter's library or internal schema changes.
- **No leaked details:** avoids request types, exceptions, enums, or objects belonging to external SDKs.
- **Substitutability:** different adapters can satisfy the same contract.

For example, if a use case only needs to send an order confirmation notification, the port can be:

~~~ts
export interface OrderNotifier {
  sendOrderConfirmation(
    message: OrderConfirmation
  ): Promise<NotificationResult>;
}
~~~

The port does not need to expose whether the adapter uses SMTP, a cloud email service, or a queue. Those technical choices belong to the adapter and the application wiring point.

Not every interface must live in `domain`. Ports can live in the `application` layer if they serve use cases; an abstraction belongs in `domain` when it genuinely expresses a domain concept or policy. Placement should reflect ownership and role, not a mechanical rule that every interface must sit in an `interfaces` directory.

## 7. Distinguishing DIP from Dependency Injection

These two concepts are often used together, but they are not synonymous.

**Dependency Inversion Principle** is a design principle: high-level modules and low-level modules both depend on abstractions, and details depend on abstractions.

**Dependency Injection (DI)** is a technique for supplying dependencies from outside a component instead of having it create or locate them itself. DI can be implemented via constructors, setters, function parameters, or containers.

Constructor injection example:

~~~ts
class PlaceOrderService {
  constructor(private readonly payment: PaymentGateway) {}
}
~~~

DI makes explicit that **PlaceOrderService** needs a **PaymentGateway** and lets the instantiator choose the implementation. Yet if **PaymentGateway** is an infrastructure interface and application still imports it, DI is used while DIP is not properly organized.

Conversely, an application can apply DIP without a DI container. The wiring point can instantiate manually:

~~~ts
const stripeClient = new StripeClient(config);
const paymentAdapter = new StripePaymentAdapter(stripeClient);
const placeOrder = new PlaceOrderService(paymentAdapter);
~~~

Manual wiring is still supplying dependencies from outside. You do not need a complex container to have DIP or DI.

| Situation | Has DI? | Has DIP? |
|---|---:|---:|
| Class instantiates `StripeClient` internally | No | No |
| Constructor accepts concrete `StripePaymentGateway` | Possibly | Not necessarily; policy still depends on details |
| Constructor accepts an interface placed in an infrastructure package | Yes | Not necessarily; inspect import direction and abstraction ownership |
| Application defines port, infrastructure adapter implements, composition root wires | Possibly | Yes, if boundaries and contracts are sound |
| DI container supplies implementation, yet application imports infrastructure types | Yes | Not necessarily; a container does not invert dependencies automatically |

## 8. Composition Root: Where Components Are Wired

When application knows only abstractions, the system still must pick concrete adapters to run. Selection should be centralized at the **composition root**—the application's wiring point, typically startup, bootstrap, or dependency injection configuration.

~~~ts
const database = new PostgresClient(config.database);
const stripeClient = new StripeClient(config.stripe);

const orderRepository = new PostgresOrderRepository(database);
const paymentGateway = new StripePaymentAdapter(stripeClient);

const placeOrder = new PlaceOrderService(
  orderRepository,
  paymentGateway
);
~~~

The composition root can import both application and infrastructure because it connects the pieces together. Having one place know concrete implementations is normal; the goal is keeping that knowledge out of business policy.

Do not let every module access a service locator or global container. If a use case calls `container.resolve("payment")` internally, dependencies are no longer visible in the constructor and testing can become harder. The wiring point should know how to build objects; business components should explicitly declare what they need.

## 9. When Is Simply Adding an Interface Enough?

Not every change needs a major restructuring. An interface alone may be sufficient if:

- The consumer and implementation share the same lifecycle and intentionally change together.
- The interface is a stable contract owned at the right boundary.
- No high-level policy must import or understand implementation details.
- Replacing the implementation is not a goal, or the current scope is very small.
- The abstraction does not leak technology-specific data types, errors, or behaviors.

For example, a small internal class can use an interface to support two implementations within the same module. That can still be reasonable design, even though it is not necessarily a major architectural instance of DIP.

Avoid turning DIP into a mandate to create an interface for every class. If a pure, stable helper with no significant dependency boundary has only one implementation, adding an interface can increase conceptual overhead without reducing coupling.

## 10. Signs an Interface Is Only a Shell

When reviewing a design, look for these signs:

- The interface is placed in an infrastructure package, yet application must import it.
- Names and methods mirror a specific library's API verbatim.
- Parameters or results contain SDK, ORM, HTTP framework, or database driver types.
- Consumers must understand vendor-specific error codes or statuses.
- Every consumer is forced to depend on one large interface even when using only a small slice.
- Swapping adapters still requires modifying business policy.
- The interface exists solely to mock tests while dependency graph and ownership remain unchanged.
- The adapter merely forwards calls without protecting boundaries or translating semantics.

An interface can be very helpful for test doubles and still not represent a good architectural abstraction. Evaluate it by its purpose: controlling a local substitution point or inverting dependencies between policy and infrastructure?

## 11. Design Mistakes When Applying DIP

### Interfaces Copying Vendor APIs

If a port contains `StripeChargeRequest`, `AxiosResponse`, or `SqlTransaction`, policy still depends on details. Define internal types around business needs and let adapters translate.

### Overly Broad Abstractions

An `IInfrastructureService` covering database, email, files, cache, and HTTP forces every consumer to depend on one massive contract. Split ports by capability and each consumer's needs.

### Creating Abstractions Without a Reason to Change

Adding interfaces for every class can make a codebase hard to navigate and force readers through many indirection layers. Create abstractions only when they protect a boundary, express a capability, or create a valuable substitution point.

### Putting Business Logic in Adapters

Adapters should translate protocols, data, and errors. If an adapter decides refund eligibility or order confirmation conditions itself, business rules have been placed into infrastructure details. Let use cases or domains own those decisions.

### Using a DI Container as a Service Locator

A global container called everywhere hides dependencies and creates runtime coupling to resolution mechanics. Declaring dependencies via constructors or parameters keeps usage contracts clearer.

### Confusing Call Direction with Dependency Direction

A use case calling an adapter at runtime does not mean application source code must import the adapter. Distinguish execution flow from import/compile-time dependency direction.

## 12. Testing Under Dependency Inversion

DIP makes swapping implementations easier, yet tests are needed to confirm abstractions truly protect consumers.

**Unit testing policy:** pass fakes or stubs for ports and verify the use case makes the right decisions for defined outcomes.

~~~ts
const calls: ChargeRequest[] = [];

const fakePayment: PaymentGateway = {
  async charge(request) {
    calls.push(request);
    return {
      status: "accepted",
      transactionId: "tx-test-1"
    };
  }
};

const service = new PlaceOrderService(fakePayment);
await service.execute(sampleOrder);

expect(calls).toHaveLength(1);
~~~

This test verifies the use case uses the port as expected without an SDK or network. It does not prove the real adapter transacts properly.

**Testing adapters:** verify adapters translate requests, responses, errors, and statuses from external technology into the internal contract. Sandboxes or suitable integration environments can be used.

**Contract testing:** verify interchangeable implementations meet the same commitments the application relies on. For example, real adapters and fakes represent accepted, declined, and pending consistently per contract.

**Integration testing:** verify the composition root wires adapters, configurations, and dependency lifecycles properly.

Do not only test that an interface exists or a mock was built successfully. Test observable behaviors at the boundary: success, failure, timeouts, retries, idempotency, and effective timing when those belong to the contract.

## 13. Process for Moving from a Plain Interface to DIP

When a business module is found depending on technical details, follow this sequence:

1. **Identify high-level policy:** locate the use case or business rule needing an external capability.
2. **Trace the dependency graph:** inspect imports, package references, data types, and where dependencies are instantiated.
3. **Record consumer needs:** determine the operations, data, outcomes, and errors the policy actually needs.
4. **Define a port at the policy boundary:** use business-language names and data types; keep the contract small and semantic.
5. **Create the adapter:** implement the port using the concrete SDK, database, or protocol; convert data and errors here.
6. **Move instantiation to the composition root:** wire implementations using constructor injection or an appropriate DI mechanism.
7. **Remove reverse dependencies:** application no longer imports adapters, SDKs, or infrastructure-specific types.
8. **Test both sides:** test the use case with fakes, and test adapters against the contract and real infrastructure.
9. **Evaluate substitutability:** try swapping adapters or configurations without modifying business policy.

This can be done incrementally while maintaining compatibility during transition. If multiple consumers use an old interface, identify who owns the new contract, create a transitional adapter if needed, and remove the old path only after consumers have migrated.

## 14. Checklist for Distinguishing DIP from Merely Adding an Interface

When reviewing an interface or refactoring proposal, ask:

- [ ] Which high-level policy uses the abstraction?
- [ ] Does the abstraction express consumer needs or copy the provider's API?
- [ ] Which module owns the contract's definition and semantics?
- [ ] Does application import infrastructure packages, data types, or proprietary exceptions?
- [ ] Does the adapter depend on the abstraction, or does the abstraction depend on the adapter?
- [ ] Can implementation details change without modifying policy?
- [ ] Are dependencies supplied from the composition root rather than looked up in a service locator?
- [ ] Is the port small and clear enough for the consumer?
- [ ] Are use cases tested independently and adapters tested against the contract?
- [ ] Is there a practical reason to create the abstraction, or does the interface merely add another forwarding layer?

If answers regarding import direction, contract ownership, or leaked details remain unclear, do not conclude that the design applies DIP.

## Conclusion

Adding an interface creates an abstract communication shape, whereas Dependency Inversion changes dependency direction between policy and detail. DIP is demonstrated when high-level modules define or use abstractions suited to their needs, while low-level adapters depend on those abstractions to deliver capabilities. Dependency Injection can supply implementations, yet does not automatically ensure DIP; a container is only a wiring mechanism. Examine contract placement, import direction, data-type language, ownership, and substitutability to evaluate design. When abstractions sit at the right boundaries and are tested behaviorally, infrastructure details can change with less impact on business policy.
