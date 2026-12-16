# Evaluating Dependency Direction When Adding an Abstraction

## Lesson Objectives

Adding an interface, port, or abstract class does not automatically make a design more loosely coupled. If a business module still must import an infrastructure package, the contract still contains vendor types, or the abstraction merely forwards an implementation's API verbatim, the old coupling remains. An abstraction is only useful when it establishes a sound boundary and directs source-code dependencies toward a more stable side.

In the Loose Coupling module, learners need to know how to evaluate dependencies before and after adding an abstraction, determine contract ownership, and weigh the cost of the new layer. After this lesson, you will be able to:

- Identify the specific problem an abstraction needs to solve.
- Read source-code dependency direction and recognize when high-level modules depend on low-level details.
- Choose an appropriate location for an interface/port based on consumer needs and contract ownership.
- Evaluate contract smallness, stability, and degree of leaked implementation detail.
- Weigh the benefits of substitutability, testability, and change isolation against the maintenance cost of the abstraction.
- Verify dependency direction using graphs, architecture tests, and a real change scenario.

## 1. What Problem Does an Abstraction Solve?

An abstraction describes required behavior or a contract without forcing consumers to know how that behavior is carried out. An interface, abstract class, port, function type, or data protocol can all serve as abstractions.

For example, a payment use case needs the ability to request processing a payment. It does not necessarily need to know whether the provider is Stripe, Adyen, or an internal system. The contract can describe the business need:

```typescript
import type { PaymentRequest, PaymentResult } from "../payment-types";

export interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}
```

`PaymentGateway` states what consumers can request and what results they receive. It does not describe how to create an SDK client, sign HTTP requests, or interpret vendor-specific response codes.

**The goal is not increasing interface counts.** The goal is reducing how many details a module must know, bounding where edits happen when changes occur, and keeping collaboration contracts clear.

### 1.1. Three Kinds of Changes Abstractions Can Isolate

An abstraction is valuable when it helps isolate one or more kinds of change:

- **Implementation changes:** switching MySQL to PostgreSQL, changing an email SDK, or swapping a PDF generation library.
- **Policy changes:** changing payment rules, fee calculations, or regional provider selection.
- **Environment changes:** using fake/in-memory in unit tests, sandbox adapters in staging, and real adapters in production.

If a change in a detail still forces many unrelated modules to change, the abstraction may not sit at the right boundary.

## 2. Start with a Problem and a Change Scenario

Before creating an interface, state clearly what is causing friction. For example:

> `CheckoutService` instantiates `StripePaymentClient` directly. When switching providers or testing the checkout flow, the business module must know Stripe's specific configuration and data types.

Then pick a scenario to evaluate the desired outcome:

- Replace Stripe with another payment gateway.
- Test `CheckoutService` without making network calls.
- Change SDK configuration or authentication without modifying checkout rules.

Scenarios must be concrete enough to verify. "Wanting cleaner code" is not enough to decide whether to add an abstraction.

### 2.1. Assessing Volatility

Examine how likely the depended-upon component is to change:

| Question | Sign an Abstraction May Help |
|---|---|
| Is the technology likely to change? | Vendors, frameworks, or libraries have multiple options or a history of change. |
| Are there multiple consumers? | One implementation change currently impacts multiple modules. |
| Must consumers know many details? | Callers must know configuration, errors, object models, or lifecycle of the implementation. |
| Is independent testing needed? | Unit tests must initialize a real database, network, or SDK just to check business rules. |
| Can the contract stay independently stable? | Consumer business needs are more stable than how the provider implements them. |

Do not judge solely from the number of consumers. A shared library can be very stable and cheap to change; an adapter with only one consumer is still worth extracting if it sits on a critical infrastructure boundary or must be substituted in tests.

## 3. Read Dependency Direction Before Adding an Abstraction

In this lesson, use this convention for the source-code dependency graph:

> **A → B means A's source code needs to reference definitions or contracts provided by B.**

Suppose a service instantiates and calls a concrete SDK:

```typescript
import { StripeClient } from "stripe-sdk";

export class CheckoutService {
  private readonly stripe = new StripeClient(process.env.STRIPE_KEY!);

  async checkout(command: CheckoutCommand): Promise<void> {
    await this.stripe.paymentIntents.create({
      amount: command.amount,
      currency: command.currency,
    });
  }
}
```

Current graph:

```mermaid
flowchart LR
    C[CheckoutService] -->|imports / creates| S[Stripe SDK]
```

`CheckoutService` both holds use-case policy and knows how to instantiate the client and format Stripe requests. If the SDK changes or another adapter is needed, business code may have to change.

Before adding an abstraction, record:

- which modules import the implementation;
- which module instantiates objects and manages lifecycles;
- which behaviors consumers need;
- which data types cross the boundary;
- which tests depend on infrastructure.

This serves as a baseline for comparison after refactoring. Without knowing existing dependency edges, it is hard to confirm whether the abstraction improved the design or merely added a forwarding layer.

## 4. Choose Where the Abstraction Is Owned

An abstraction's location directly affects dependency direction. A commonly useful principle is placing ports on the side of the module needing the behavior so the contract expresses consumer needs. However, not every contract must live in the consumer module; public APIs or independently governed schemas may belong in a neutral contract package. What matters is preventing high-level policy from depending on low-level details.

### 4.1. Port Owned by the Consuming Application

For an internal use case, `CheckoutService` can define the port in the application layer:

```text
application/
  checkout-service.ts
  ports/
    payment-gateway.ts
infrastructure/
  stripe/
    stripe-payment-adapter.ts
```

The contract is written around checkout's needs. The Stripe adapter depends on the port to implement it.

```typescript
// application/ports/payment-gateway.ts
import type { PaymentRequest, PaymentResult } from "../payment-types";

export interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}

// application/checkout-service.ts
import type { PaymentGateway } from "./ports/payment-gateway";
import type { CheckoutCommand, PaymentResult } from "./payment-types";

export class CheckoutService {
  constructor(private readonly payments: PaymentGateway) {}

  async checkout(command: CheckoutCommand): Promise<PaymentResult> {
    return this.payments.authorize({
      orderId: command.orderId,
      amount: command.amount,
      currency: command.currency,
    });
  }
}

// infrastructure/stripe/stripe-payment-adapter.ts
import { StripeClient } from "stripe-sdk";
import type { PaymentGateway } from "../../application/ports/payment-gateway";
import type { PaymentRequest, PaymentResult } from "../../application/payment-types";

export class StripePaymentAdapter implements PaymentGateway {
  constructor(private readonly client: StripeClient) {}

  async authorize(request: PaymentRequest): Promise<PaymentResult> {
    const response = await this.client.paymentIntents.create({
      amount: request.amount,
      currency: request.currency,
      metadata: { orderId: request.orderId },
    });

    return {
      reference: response.id,
      status: mapStripeStatus(response.status),
    };
  }
}
```

Dependency graph after inversion:

```mermaid
flowchart TB
    C[CheckoutService] --> P[PaymentGateway port]
    S[StripePaymentAdapter] --> P
    R[Composition Root] --> C
    R --> S
```

`CheckoutService` depends on `PaymentGateway`; the Stripe adapter also depends on that port to implement it. The composition root knows both the service and the concrete adapter to wire them. There is no source-code edge from `CheckoutService` to `StripePaymentAdapter`.

### 4.2. When Should a Contract Live in a Separate Package?

A separate contract package may fit when:

- multiple independent services consume an API or event schema;
- the contract is governed and versioned as a separate product;
- producers and consumers deploy and release on different schedules;
- clients or schemas must be generated for multiple languages.

A shared package should hold exchange types and published semantics, rather than becoming a dumping ground for internal entities or shared utilities. If a contract package imports the producer's ORM models or SDKs, it can propagate low-level dependencies to every consumer.

### 4.3. Signs an Abstraction Is on the Wrong Side

Example of an interface residing in an infrastructure package:

```text
infrastructure/
  repositories/
    IOrderRepository.ts
    MySqlOrderRepository.ts
application/
  checkout-service.ts
```

If `CheckoutService` imports `IOrderRepository` from `infrastructure`, source dependencies remain:

```mermaid
flowchart LR
    A[CheckoutService] --> I[IOrderRepository in infrastructure]
    M[MySqlOrderRepository] --> I
```

There is an interface, yet the business module still knows the infrastructure package. Changes to package layout or infrastructure technology can spread to application. Move the contract to the application side or a neutral contract package matching actual ownership.

## 5. Evaluating Contract Quality

A good abstraction must describe required behavior in language fitting the consumer. Simply turning a concrete class name into an interface is not enough.

### 5.1. Small, Role-Focused Contracts

If a consumer only needs to authorize payments, do not force it to depend on an SDK's entire API for refunds, disputes, customers, subscriptions, and webhooks.

```typescript
export interface PaymentAuthorizer {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}
```

If another use case needs refunds, a role-focused port can be defined:

```typescript
export interface PaymentRefunder {
  refund(request: RefundRequest): Promise<RefundResult>;
}
```

One implementation can implement both interfaces if appropriate. Splitting by need prevents consumers from being dragged along by unrelated methods or changes, aligning with the Interface Segregation Principle.

### 5.2. Contracts Do Not Leak Implementation Details

Contracts should avoid:

- vendor SDK-specific request/response types;
- ORM entities or database transaction objects;
- framework-specific exception classes;
- connection configs, credentials, or internal clients;
- field names reflecting storage schemas instead of business meaning.

Example of a leaky contract:

```typescript
interface PaymentGateway {
  createPayment(
    request: Stripe.PaymentIntentCreateParams,
  ): Promise<Stripe.Response<Stripe.PaymentIntent>>;
}
```

Consumers still have to know the Stripe SDK even though the interface is named `PaymentGateway`. An adapter can translate between internal types and provider types:

```typescript
type PaymentRequest = Readonly<{
  orderId: string;
  amount: number;
  currency: string;
}>;

type PaymentResult = Readonly<{
  reference: string;
  status: "AUTHORIZED" | "DECLINED";
}>;
```

### 5.3. Contracts Must State Semantics Clearly

Data types alone do not fully express behavior. Specify:

- what a successful operation means;
- how business errors and technical errors are represented;
- whether the operation can be retried;
- whether requests are idempotent;
- how timeouts and cancellations are handled if relevant;
- what state is guaranteed after the method returns.

For example, `authorize()` returning `AUTHORIZED` does not necessarily mean funds were captured or settled. If the contract fails to distinguish payment states, consumers can make wrong decisions.

### 5.4. Avoid Overly Generic Abstractions

An interface like `GenericRepository<T, ID>` may help in some cases, yet if every use case must go through a generic abstraction loaded with options, query specifications, and framework types, it can obscure more than it clarifies.

Prefer contracts reflecting real needs:

```typescript
interface OrderRepository {
  findPendingById(id: OrderId): Promise<PendingOrder | null>;
  save(order: Order): Promise<void>;
}
```

Operations in business language help consumers understand what is supported and help adapters know what they are responsible for implementing.

## 6. Checking Whether the Abstraction Truly Inverts Dependencies

After designing the contract, redraw the source dependency graph. Use these questions:

1. Which packages does the high-level module import?
2. Do any infrastructure packages, SDKs, or frameworks enter `domain`/`application`?
3. Where does the abstraction live, and which module owns it?
4. Do implementations depend on the abstraction to implement it?
5. Does the contract import types from implementations?
6. Is the composition root the only place knowing concrete classes, or are dependencies instantiated in scattered places?

### 6.1. Before and After Comparison

| Criterion | Before Abstraction | After a Quality Abstraction |
|---|---|---|
| Business module references | Specific SDK or infrastructure class | Application-owned port/contract or neutral contract package |
| Object creation | Service uses `new` on implementation itself | Composition root chooses and injects implementation |
| Data types | Provider/ORM types may leak into use cases | Business types or separately published DTOs |
| Swapping implementations | May require editing the service | Mainly swaps bindings/adapters if contract stays unchanged |
| Testing use cases | May require real infrastructure | Can inject fakes for unit tests |
| Cost | Fewer initial classes, yet high coupling | Extra ports, adapters, and wiring to maintain |

### 6.2. Verifying with a Substitution Scenario

Try answering with a concrete change:

- Can `StripePaymentAdapter` be replaced by `InMemoryPaymentGateway` without editing `CheckoutService`?
- Can the Stripe SDK be replaced without changing types in the application layer?
- Can unit tests provide a fake accurately implementing `PaymentGateway`?
- If the contract changes, can you clearly identify which consumers must change?

If the answers are yes, the abstraction creates a useful substitution point. If swapping implementations still forces edits in the service, check for provider details leaking through signatures, return types, exceptions, or conditional logic.

## 7. Weighing Benefits and Costs of Abstractions

Abstractions also carry costs. They add types, files, adapters, wiring, documentation, and a contract that must be maintained. Do not add abstractions merely because a class might have multiple implementations in the future.

### 7.1. When Abstractions Are Usually Worth It

- There is a boundary between business policy and volatile infrastructure.
- Multiple implementations already exist or there is a clear substitution need.
- Unit tests need to swap out a slow, flaky, or hard-to-initialize dependency.
- One module depends on many details of a provider.
- The contract can be expressed in a small, stable form around consumer needs.
- Provider changes currently propagate into many modules.

### 7.2. When to Defer

- There is only a simple, stable operation without a clear volatility boundary.
- The abstraction merely duplicates a concrete class's API verbatim.
- Consumer needs are not yet clear; the interface is designed by guesswork.
- Every implementation change still forces editing the abstraction and all consumers together.
- The intermediate layer merely forwards arguments and results without hiding any decision.

You can start with a simple class, keep its API concise, and extract an abstraction when a real need emerges. This is a reasonable choice when current change costs are low and there is not yet a clear benefit from a new boundary.

### 7.3. Reference Decision Matrix

| Factor | Low Level | High Level |
|---|---|---|
| Implementation volatility | One stable implementation, rarely changes | Multiple providers or frequently changing technology |
| Blast radius | One small consumer | Multiple consumers or multiple business modules |
| Detail leakage | Consumer uses only a simple type | Consumer knows SDK, ORM, config, and provider errors |
| Testing need | Easily testable without substitution | Slow/hard-to-initialize dependency needing clear fakes |
| Abstraction cost | Small, easy-to-maintain contract | Requires many adapters, mappings, and versioning rules |

Prioritize abstractions when volatility, blast radius, and detail leakage are high while a small contract can be designed. If maintenance cost outweighs expected benefits, pick a simpler solution or defer.

## 8. Complete Evaluation Example: Choosing Where to Place PaymentGateway

Suppose the checkout module needs to authorize payment. There are two proposals:

**Proposal A:** place `IPaymentGateway` in `infrastructure/stripe` and have `CheckoutService` import from there.

```typescript
// infrastructure/stripe/payment-gateway.ts
export interface IPaymentGateway {
  authorize(request: Stripe.PaymentIntentCreateParams): Promise<Stripe.Response>;
}
```

This proposal does not resolve dependency direction well:

- application must import from infrastructure;
- the contract contains Stripe types;
- changing the SDK can change service signatures;
- the interface is shaped by the provider rather than use-case needs.

**Proposal B:** place `PaymentGateway` in application ports and use business types:

```typescript
// application/ports/payment-gateway.ts
export interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}

// application/payment-types.ts
export type CheckoutCommand = Readonly<{
  orderId: string;
  amount: number;
  currency: string;
}>;

export type PaymentRequest = Readonly<{
  orderId: string;
  amount: number;
  currency: string;
}>;

export type PaymentResult = Readonly<{
  reference: string;
  status: "AUTHORIZED" | "DECLINED";
}>;
```

The adapter implements the contract and handles mapping:

```typescript
import { StripeClient } from "stripe-sdk";
import type { PaymentGateway } from "../../application/ports/payment-gateway";
import type { PaymentRequest, PaymentResult } from "../../application/payment-types";

export class StripePaymentAdapter implements PaymentGateway {
  constructor(private readonly stripe: StripeClient) {}

  async authorize(request: PaymentRequest): Promise<PaymentResult> {
    try {
      const response = await this.stripe.paymentIntents.create({
        amount: request.amount,
        currency: request.currency,
        metadata: { orderId: request.orderId },
      });

      return {
        reference: response.id,
        status: mapStripeStatus(response.status),
      };
    } catch (error) {
      throw mapStripeError(error);
    }
  }
}
```

Proposal B is better if `PaymentGateway` genuinely describes checkout's needs. It keeps provider types in the adapter, allows swapping adapters, and lets the service be tested independently. Still, the contract must be evaluated semantically: does `DECLINED` cover enough business outcomes, how are technical errors represented, and are retries safe?

### 8.1. Wiring and Testing

The composition root selects the implementation:

```typescript
const paymentGateway = new StripePaymentAdapter(stripeClient);
const checkout = new CheckoutService(paymentGateway);
```

Unit tests can use fakes:

```typescript
const fakePayments: PaymentGateway = {
  authorize: async (request) => ({
    reference: `test-${request.orderId}`,
    status: "AUTHORIZED",
  }),
};

const checkout = new CheckoutService(fakePayments);
```

Checks to include:

- unit tests verifying the use case invokes the port and handles outcomes/errors properly;
- contract tests verifying the Stripe adapter translates requests/responses according to the contract;
- integration tests verifying the adapter connects to a sandbox or test environment;
- architecture tests verifying application does not import Stripe/infrastructure packages.

If Stripe is replaced with another adapter, the service and its unit tests should remain unchanged while the contract stays unchanged. The new adapter still needs its own contract and integration tests.

## 9. Common Design Mistakes When Adding Abstractions

- **Interfaces that merely rename classes:** `IMySqlOrderRepository` still reflects a concrete technology rather than a business need.
- **Placing ports in low-level packages:** high-level modules must import abstractions from infrastructure, so dependency direction is not inverted.
- **Contracts leaking provider types:** consumers must know SDK, ORM, or implementation-specific exceptions.
- **Overly wide interfaces:** consumers are forced to depend on methods they do not use.
- **Overly generic abstractions:** a generic repository or service framework forces every use case into a hard-to-understand common model.
- **Forwarding layers with no responsibility:** an adapter merely renames methods and passes raw objects back and forth without isolating any details.
- **DI containers used as a Service Locator:** dependencies are hidden inside class bodies instead of appearing in constructors or APIs.
- **No verification scenario:** the team does not know which changes the abstraction isolates and cannot demonstrate its benefit.
- **Creating abstractions for imaginary possibilities:** interfaces added because multiple implementations might someday be needed, without a current need or clear boundary.
- **Ignoring contract costs:** changing an interface can affect every implementation and consumer; abstractions also require versioning, documentation, and testing.

## 10. Evaluation Process Before Accepting an Abstraction

1. **Describe the problem:** state clearly how changes propagate or how dependencies hinder testing.
2. **Choose a scenario:** identify a concrete change the abstraction must isolate.
3. **Draw the current graph:** identify high-level modules, low-level details, and import/reference edges.
4. **Identify consumers:** record behaviors the consuming module actually needs.
5. **Choose contract ownership:** prefer the consumer side for internal ports; use a neutral contract package when contracts are governed independently.
6. **Design a small API:** use business-domain types and semantics, stripping unnecessary provider details.
7. **Draw the post-change graph:** confirm high-level modules reference the abstraction, implementations depend on the abstraction, and the composition root connects them.
8. **Test swapping implementations:** verify whether the service needs edits when changing adapters.
9. **Test boundaries:** add appropriate unit, contract, integration, and architecture tests.
10. **Assess costs:** evaluate whether added classes, mappings, config, and maintenance duties are justified by the benefits.

## 11. Self-Assessment Checklist

- [ ] Have I stated the specific problem the abstraction solves?
- [ ] Is there a realistic change scenario to verify its benefit?
- [ ] Have I identified high-level modules and low-level details?
- [ ] Does the abstraction live where the usage need is owned or in an appropriate contract package?
- [ ] Do high-level modules still import implementations or infrastructure packages?
- [ ] Do adapters depend on the abstraction to implement it?
- [ ] Is the contract small, role-focused, and expressed in business language?
- [ ] Do provider, ORM, SDK types and internal exceptions leak outside?
- [ ] Is the composition root responsible for instantiating and wiring implementations?
- [ ] Can implementations be swapped without modifying business modules?
- [ ] Do unit, contract, integration, and architecture tests verify the necessary boundaries?
- [ ] Does the benefit of isolating change outweigh the cost of maintaining the abstraction?

An abstraction improves coupling only when it creates a contract on the right side, hides volatile details, and clarifies source-code dependency direction. Start from a real change scenario, identify consumer needs, place the contract appropriately, and verify with graphs and implementation substitutability. If the new layer does not reduce what consumers must know or fails to isolate changes, simplify the design.
