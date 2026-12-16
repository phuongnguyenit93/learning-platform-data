# Distinguishing Dependency Injection, Inversion of Control, and Service Locator

## Lesson Objectives

When designing loosely coupled components, a service needs collaborators such as a repository, payment gateway, or notification sender. How these objects are created and obtained affects the level of coupling, testability, and the ability to swap implementations.

The three terms **Dependency Injection (DI)**, **Inversion of Control (IoC)**, and **Service Locator** often appear together, yet describe different ideas:

- IoC is the broad principle of transferring control over part of an operation to a mechanism outside the component.
- DI is a technique for supplying dependencies from outside into the component that needs them.
- Service Locator is a pattern for looking up dependencies through a registry or locator that the calling component actively queries.

After this lesson, you will be able to:

- Distinguish IoC, DI, and Service Locator by purpose and dependency flow.
- Identify constructor, setter/property, and method injection.
- Explain the role of the composition root and DI container.
- Evaluate why hidden dependency lookup reduces transparency and testability.
- Choose a way to supply dependencies matching the component's lifecycle and responsibility.

## 1. What is a dependency and why does how it is supplied matter?

A dependency is a component, service, or resource that an object needs to perform its responsibility. For example, `CheckoutService` needs the ability to save orders and process payments:

```typescript
class CheckoutService {
  async checkout(order: Order): Promise<void> {
    const repository = new MySqlOrderRepository();
    const payments = new StripePaymentGateway();

    await repository.save(order);
    await payments.authorize(order.paymentRequest());
  }
}
```

Because the service creates concrete classes itself, it knows the storage technology, the payment provider, and how to initialize them. If MySQL changes, the payment gateway changes, or a fake is needed in testing, `CheckoutService` must change as well.

We can move creation and implementation selection outside:

```typescript
class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentGateway,
  ) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.payments.authorize(order.paymentRequest());
  }
}
```

Now the service only knows the two contracts it needs. An external component provides objects implementing those contracts. This is Dependency Injection.

## 2. Inversion of Control (IoC): the principle of transferring control

**Inversion of Control** can be understood as transferring part of the control over creation, selection, invocation, or orchestration from a component to an external mechanism. Instead of deciding every step itself, the component participates in a flow managed by a framework, runtime, container, or coordinating component.

IoC is a broad concept, not the name of a single library or a single way of injecting dependencies.

### 2.1. Example of IoC in a framework

In a directly controlled program, application code calls handler functions itself:

```typescript
const request = readRequest();
const response = await handleRequest(request);
writeResponse(response);
```

In a web application using a framework, the framework receives the request, selects the route, builds context, and calls the handler registered by the application:

```typescript
router.get("/orders/:id", async (request, response) => {
  const order = await orderController.getById(request.params.id);
  response.json(order);
});
```

The application supplies the handler, while the framework decides when to invoke the handler and manages the request lifecycle. Control over request flow has been partly transferred to the framework.

### 2.2. IoC does not equate to DI

DI is one way of realizing IoC for supplying dependencies. Beyond DI, IoC can also appear through:

- frameworks calling controllers, callbacks, or lifecycle hooks;
- an event loop invoking callbacks when I/O completes;
- a plugin host invoking registered extensions;
- a scheduler invoking jobs on a schedule;
- a message broker delivering messages to consumers.

These examples show invocation or orchestration control resting with an external mechanism. They are not necessarily DI. Conversely, an object can be injected manually without any framework or DI container.

## 3. Dependency Injection (DI): supplying dependencies from the outside

DI is a technique in which an object needing a dependency does not look up or create the implementation itself; dependencies are passed in from outside through an explicit provision point.

With `CheckoutService`, the constructor signature immediately reveals required collaborators:

```typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentGateway,
  ) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.payments.authorize(order.paymentRequest());
  }
}
```

`CheckoutService` does not need to know whether dependencies were created with `new`, a factory, or a DI container. It only requests capabilities through contracts.

### 3.1. Three common injection forms

| Form | How it is supplied | Appropriate when | Points to watch |
|---|---|---|---|
| Constructor injection | Passing dependencies through the constructor. | Dependencies are required for the object to work properly. | Usually the default choice because dependencies are visible and the object can be complete immediately upon creation. |
| Setter/property injection | Assigning dependencies after the object is created. | Dependencies are genuinely optional or set by a framework with a special lifecycle. | Can leave the object in an unready state if setting before use is forgotten. |
| Method/parameter injection | Passing a dependency into a specific method. | Only one operation needs the dependency, or the dependency varies per call. | The method signature explicitly shows the operation's requirements. |

#### Constructor injection

```typescript
class InvoiceService {
  constructor(private readonly invoices: InvoiceRepository) {}

  create(invoice: Invoice): Promise<void> {
    return this.invoices.save(invoice);
  }
}
```

Without an `InvoiceRepository`, a valid `InvoiceService` cannot be constructed. This requirement is enforced right at initialization.

#### Setter/property injection

```typescript
class ReportExporter {
  private formatter?: ReportFormatter;

  setFormatter(formatter: ReportFormatter): void {
    this.formatter = formatter;
  }

  export(report: Report): string {
    if (!this.formatter) {
      throw new Error("ReportFormatter has not been configured");
    }
    return this.formatter.format(report);
  }
}
```

This example shows the risk: the object can be created and used before the setter is called. If the formatter is a required dependency, constructor injection is usually safer.

#### Method injection

```typescript
class NotificationService {
  async send(
    message: Message,
    sender: MessageSender,
  ): Promise<void> {
    await sender.send(message);
  }
}
```

`MessageSender` is needed only for the `send` operation and can be chosen per send. If every operation of the service needed the same sender, constructor injection would express that more clearly.

### 3.2. DI does not require using a container

You can inject manually:

```typescript
const repository = new MySqlOrderRepository(databasePool);
const gateway = new StripePaymentGateway(stripeClient);
const checkout = new CheckoutService(repository, gateway);
```

This code is already DI: dependencies are created outside and passed into the constructor. No framework, decorator, or container is required for this technique to work.

## 4. Composition root: where the object graph is wired

The **composition root** is the application's initialization point, where concrete implementations are created, configured, and wired together. This is the natural place to know both business modules and infrastructure modules.

Example structure:

```text
application/
  checkout-service.ts
  ports/
    order-repository.ts
    payment-gateway.ts
infrastructure/
  mysql-order-repository.ts
  stripe-payment-gateway.ts
bootstrap/
  main.ts
```

The bootstrap file can wire them together:

```typescript
const orderRepository = new MySqlOrderRepository(databasePool);
const paymentGateway = new StripePaymentGateway(stripeClient);

const checkoutService = new CheckoutService(
  orderRepository,
  paymentGateway,
);

startHttpServer(checkoutController(checkoutService));
```

`CheckoutService` depends on ports. Adapters depend on ports to implement them. The composition root depends on concrete classes to build the object graph. As a result, implementation selection details are concentrated at an intentional boundary.

```mermaid
flowchart TB
    B[Composition Root] --> C[CheckoutService]
    B --> M[MySqlOrderRepository]
    B --> S[StripePaymentGateway]
    C --> P1[OrderRepository port]
    C --> P2[PaymentGateway port]
    M --> P1
    S --> P2
```

The diagram shows source code dependency and wiring relationships. At runtime, `CheckoutService` calls the concrete objects passed in. It does not need to know which adapters the composition root selected.

## 5. What does a DI container do?

A DI container is a tool that supports registering, creating, and supplying dependencies based on configuration. It usually manages the object graph and object lifetimes.

A conceptual configuration:

```typescript
container.register<OrderRepository>(
  "OrderRepository",
  () => new MySqlOrderRepository(databasePool),
);

container.register<PaymentGateway>(
  "PaymentGateway",
  () => new StripePaymentGateway(stripeClient),
);

container.register(CheckoutService, (resolve) =>
  new CheckoutService(
    resolve<OrderRepository>("OrderRepository"),
    resolve<PaymentGateway>("PaymentGateway"),
  ),
);
```

This is an illustrative container API example, not tied to any specific library. A container may resolve dependencies by type, token, decorator, or configuration. Regardless of mechanism, what matters is that registration and wiring are controlled at the composition root.

### 5.1. Dependency lifetimes

Containers typically support several scopes:

| Scope | General meaning | Usage example |
|---|---|---|
| Transient | Creates a new instance each time resolved. | Lightweight objects holding no shared state. |
| Singleton | Uses one instance within the container/process scope. | Thread-safe clients, configuration, or services holding no per-request state. |
| Scoped | One instance within a scope, usually a request or transaction. | Request context, unit of work, or transaction context. |

Exact names and semantics depend on the framework. Check how your specific container defines scopes.

Do not assume a singleton is always safe. A singleton service with mutable per-request state can leak one request's data into another or create race conditions. A scoped dependency injected into a singleton can also cause lifetime bugs if the container does not support proxies or proper scoping.

### 5.2. When should a container be used?

A container is useful when the object graph is large, there are many environment configurations, multiple scopes, or many implementations selected conditionally. For small applications, manual wiring is often easier to read and sufficient. Either way, a class's dependencies should remain clear through its constructor or API.

## 6. Service Locator: looking up dependencies on demand

A Service Locator is a central registry or object that provides services upon request. The calling component holds the locator and queries it for dependencies when needed.

Example:

```typescript
class CheckoutService {
  async checkout(order: Order): Promise<void> {
    const repository = ServiceLocator.get<OrderRepository>("orders");
    const gateway = ServiceLocator.get<PaymentGateway>("payments");

    await repository.save(order);
    await gateway.authorize(order.paymentRequest());
  }
}
```

Dependencies do not appear in the constructor. To learn what `CheckoutService` needs, a reader must open the method body and search for locator lookups. Unit tests also need to configure the registry or replace shared state.

### 6.1. Comparing dependency flows

With DI:

```mermaid
flowchart LR
    R[Composition Root] -->|provides| C[CheckoutService]
    R -->|creates| D[OrderRepository implementation]
    C -->|uses injected contract| P[OrderRepository port]
```

With Service Locator:

```mermaid
flowchart LR
    C[CheckoutService] -->|looks up| L[Service Locator]
    L -->|returns| D[OrderRepository implementation]
    C -->|uses returned object| D
```

In both cases, the service ultimately uses a repository. The difference lies in how it obtains the repository:

- DI: the dependency is supplied from outside and visible in the constructor or method.
- Service Locator: the service asks the locator to find the dependency at runtime.

### 6.2. Why does Service Locator often make dependencies harder to see?

- **Hidden dependencies:** the constructor does not indicate that the class needs a repository, gateway, or clock.
- **Late failures:** a missing registration is only discovered when the code branch executing the lookup runs.
- **Hard to test in isolation:** tests must set up or reset a global registry.
- **Coupling to names/tokens:** changing a token or registration can break consumers without the compiler catching it.
- **Unclear lifetimes:** the resolution site may not make clear whether the instance is newly created, shared, or request-bound.
- **Easy to abuse:** the locator can become a place to fetch any service, blurring module boundaries.

Service Locator is not necessarily always wrong. It can fit at a boundary needing dynamic plugin lookup or when the set of services cannot be known upfront. However, for required, stable dependencies of a class, DI is usually far more transparent.

## 7. Comparing IoC, DI, and Service Locator

| Criterion | Inversion of Control | Dependency Injection | Service Locator |
|---|---|---|---|
| Nature | Principle of transferring control | Technique for supplying dependencies from outside | Pattern for looking up dependencies via a registry |
| Scope | Broad, covering orchestration, lifecycles, callbacks, and object creation | Focused on how dependencies reach the consumer | Focused on how the consumer finds services |
| Who actively fetches the dependency? | Does not prescribe a single mechanism | The outside supplies it to the consumer | The consumer calls the locator to fetch it |
| Are dependencies exposed in the constructor? | Depends on how it is implemented | Usually yes with constructor injection | Usually no |
| Replaceability | Depends on mechanism | High when depending on abstractions and injected | Implementations can be swapped via the registry, though lookup stays tied to the locator/token |
| Testability | Depends on mechanism | Easy to pass fakes via constructor/method | Requires configuring the locator or replacing the registry |
| Example | Framework invoking a controller | Constructor taking `PaymentGateway` | `ServiceLocator.get("payments")` |

A quick way to remember:

- **IoC** answers: where is control placed?
- **DI** answers: how are dependencies supplied to an object?
- **Service Locator** answers: where does an object look up dependencies itself?

Both DI and Service Locator can be implemented within an IoC system. They are two ways of organizing dependency provision/lookup with different transparency properties.

## 8. Choosing DI or Service Locator in practice

### 8.1. Prefer DI for explicit dependencies of a class

Constructor injection usually fits when:

- dependencies are required for the class to function;
- the list of collaborators is relatively stable;
- you want to test the class independently using fakes;
- you want the compiler or static analysis tools to catch missing dependencies;
- you want reading the constructor to reveal the class's collaboration responsibilities.

### 8.2. Consider a locator at dynamic boundaries

Some cases require selecting a service by a name or type only known at runtime, such as installed plugins:

```typescript
interface Exporter {
  export(document: Document): Promise<Blob>;
}

class PluginHost {
  constructor(private readonly exporters: ExporterRegistry) {}

  async exportAs(format: string, document: Document): Promise<Blob> {
    const exporter = this.exporters.find(format);
    if (!exporter) throw new Error(`Unsupported format: ${format}`);
    return exporter.export(document);
  }
}
```

Here, `ExporterRegistry` is a specialized abstraction for selecting plugins by format. This is a meaningful dynamic need in the plugin host's domain. It differs from every service arbitrarily calling a global locator to grab any dependency.

If the set of plugins is already known at startup, an immutable map `format -> Exporter` can be injected instead of a global registry. Choose the simplest mechanism that accurately expresses the need.

### 8.3. Avoid turning the container into a Service Locator

A common anti-pattern is injecting the DI container itself into every class:

```typescript
class CheckoutService {
  constructor(private readonly container: Container) {}

  async checkout(order: Order): Promise<void> {
    const payments = this.container.resolve<PaymentGateway>("payments");
    await payments.authorize(order.paymentRequest());
  }
}
```

Even though the container is passed through the constructor, the service still looks up dependencies inside itself. This can hide real dependencies and couple the class to the DI mechanism. Inject `PaymentGateway` directly if it is a required collaborator.

## 9. How does DI support Loose Coupling?

DI helps when combined with abstractions and the Dependency Inversion Principle (DIP):

1. The business module defines or references a port describing the behavior it needs.
2. The infrastructure adapter implements the port and encapsulates provider details.
3. The composition root creates the adapter and passes it into the business module.
4. Unit tests provide fakes or stubs in place of the real adapter.

```mermaid
flowchart TB
    subgraph Application
      C[CheckoutService]
      P[PaymentGateway port]
      C --> P
    end
    subgraph Infrastructure
      A[StripePaymentAdapter]
      A --> P
    end
    R[Composition Root] --> C
    R --> A
```

DI by itself does not guarantee loose coupling. If the constructor takes `StripePaymentAdapter` directly, the dependency still points toward concrete details. If the interface contains Stripe-specific types, details still leak through the contract. DI must be combined with abstractions on the right side and well-designed contracts.

## 10. Testing and verifying dependency provision

### 10.1. Unit tests with constructor injection

```typescript
const savedOrders: Order[] = [];
const fakeRepository: OrderRepository = {
  save: async (order) => {
    savedOrders.push(order);
  },
};

const fakePayments: PaymentGateway = {
  authorize: async () => ({
    reference: "test-payment",
    status: "AUTHORIZED",
  }),
};

const service = new CheckoutService(fakeRepository, fakePayments);
await service.checkout(order);

expect(savedOrders).toEqual([order]);
```

The test instantiates the service with fake collaborators without needing a global registry or real provider connection. It focuses on use case behavior.

### 10.2. Testing container configuration

If using a DI container, have tests confirming:

- required tokens are registered;
- the right implementation is selected per environment;
- scopes and lifetimes are appropriate;
- no circular dependencies are created;
- production configuration does not accidentally use fake/test adapters.

You do not need to test every internal detail of the container. Test key bindings and application initialization behavior.

### 10.3. Testing Service Locator if forced to use it

If a dynamic boundary uses a locator/registry, verify:

- missing lookups return clear errors;
- tokens have defined types or contracts;
- the registry has managed scope and lifecycle;
- tests can supply isolated registries without leaking state between tests;
- components do not use the locator to fetch ordinary dependencies that could be injected directly.

## 11. Common mistakes

- **Equating IoC with DI:** DI is one specific technique; IoC covers many forms of transferring control.
- **Assuming a DI container is required to use DI:** passing dependencies manually through a constructor is also DI.
- **Calling any registry DI:** if a consumer calls `get()` itself to find dependencies, that usage exhibits Service Locator characteristics.
- **Injecting concrete classes instead of abstractions:** dependencies remain tied to implementations despite using constructor injection.
- **Injecting the container into every class:** the container becomes a hidden locator, obscuring dependencies.
- **Using setters for required dependencies:** objects can exist in an insufficiently configured state.
- **Choosing the wrong scope:** mutable singletons holding request data or scoped dependencies retained inside singletons can cause lifetime bugs.
- **Creating too many small dependencies without clear responsibilities:** long constructors may signal that a class has too many responsibilities; revisit cohesion and boundaries.
- **Ignoring initialization failures:** misconfigured DI may only surface when resolving a rarely used branch; verify critical bindings at startup or in configuration tests.
- **Assuming DI automatically solves coupling:** dependency direction, abstraction quality, and boundary data types still need to be designed.

## 12. Self-assessment checklist

- [ ] Can I distinguish IoC as a broad principle, DI as a technique, and Service Locator as a lookup pattern?
- [ ] Are required dependencies clearly exposed through constructors?
- [ ] Are dependencies needed only for one operation passed via suitable method parameters?
- [ ] Are setters/properties used only for truly optional dependencies or where lifecycle requires them?
- [ ] Does the class depend on appropriate abstractions rather than concrete implementations?
- [ ] Does the composition root centralize creating and wiring the object graph?
- [ ] Is the DI container kept at the assembly boundary instead of being injected into every class?
- [ ] Is any Service Locator or global registry hiding dependencies?
- [ ] Are scopes/lifecycles of transient, singleton, and scoped dependencies appropriate?
- [ ] Can unit tests pass fakes directly without configuring a global registry?
- [ ] Are critical container bindings and configurations tested?

IoC describes transferring control to an external mechanism; DI supplies dependencies explicitly; Service Locator lets the consumer actively look up services. For required and stable dependencies, constructor injection typically makes a class's contract easier to read, test, and replace. Place wiring at the composition root, use appropriate abstractions, and use registries/locators only at boundaries that genuinely need dynamic lookup.
