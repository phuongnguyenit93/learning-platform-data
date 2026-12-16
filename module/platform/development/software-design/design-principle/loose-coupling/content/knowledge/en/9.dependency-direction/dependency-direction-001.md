# Distinguishing Runtime Call Direction from Source-Code Dependency Direction

## Lesson Objectives

When reading a system, we often see component A calling component B and conclude that A depends on B. That conclusion can hold in a direct-call design, but it is not always true for the concrete implementation being called at runtime. When a call goes through an interface, port, callback, or dependency injection mechanism, the **runtime control flow direction** and the **source-code dependency direction** can differ.

In Loose Coupling design, it is essential to understand both directions clearly to know whether a business module depends on technical details. After this lesson, you will be able to:

- Distinguish call flow / runtime calls from source-code dependencies.
- Draw the runtime call graph and the source-code dependency graph separately.
- Explain why a service can call an adapter at runtime while depending only on an abstraction in source code.
- Apply the Dependency Inversion Principle (DIP), ports/adapters, and Dependency Injection (DI) to control dependency direction.
- Verify architecture using import rules, architecture tests, and composition root configuration.

## 1. Two Different Questions

When two components collaborate, separate two questions:

1. **At runtime, who calls whom?** This question is about control flow: which component initiates an action, invokes a method, sends a request, or emits a message for another component to handle.
2. **At compile time or when analyzing source code, which module needs to know the definition of which module?** This question is about source-code dependencies: imports, type references, package references, API clients, annotations, schemas, or module-wiring configuration.

The two relationships may coincide, but they do not have to. A caller can invoke a concrete object provided through an interface while the caller's source code references only that interface.

### 1.1. Runtime Call Direction

Runtime call direction describes the direction of control at a point during execution. By convention in this lesson:

> **A → B in the runtime graph means A initiates a call or requests B to perform work.**

Example:

```typescript
class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
```

When `checkout()` calls `orders.save()`, control flow goes from `CheckoutService` to the object held in `orders`. If that object is `MySqlOrderRepository`, the runtime call is executed by the MySQL adapter.

The runtime graph is useful when you want to understand:

- which components a business flow passes through;
- which component calls external services or APIs;
- call order, callbacks, event handlers, and responses;
- which execution branches a request can take;
- which control flow errors or latency can propagate along.

### 1.2. Source-Code Dependency Direction

Source-code dependency direction describes which module needs to know the definition, contract, or structure of another module to compile, type-check, package, or run.

By convention in this lesson:

> **A → B in the source dependency graph means A's source code needs to reference definitions or contracts provided by B.**

Common evidence includes:

- `import`, `using`, `require`, or package references;
- references to a class, interface, type, function, or annotation;
- dependencies on a schema, generated client, or SDK;
- build/module configuration declaring a required package;
- framework or DI container configuration binding an implementation name to an abstraction.

This graph is useful for evaluating which modules are affected if an API or data type changes, whether a business module knows infrastructure details, and whether there are dependency cycles at the package level.

## 2. When Both Directions Coincide: Calling a Concrete Class Directly

Consider a service that instantiates and uses a concrete repository itself:

```typescript
import { MySqlOrderRepository } from "./mysql-order-repository";

class CheckoutService {
  private readonly orders = new MySqlOrderRepository();

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
```

Here:

- Runtime: `CheckoutService` calls `MySqlOrderRepository.save()`.
- Source dependency: the `CheckoutService` module imports and instantiates `MySqlOrderRepository`.

Both graphs have a relationship from the service to the concrete adapter. If you switch from MySQL to another storage system, the business module must know the new class or change how it is instantiated. If the adapter's constructor changes due to connection configuration, the service may also have to change.

This is a sign of tight coupling when storage details fluctuate and business logic has to be modified along with them. The problem is not that the service calls a repository; the problem is that the business source code depends directly on a concrete implementation detail.

## 3. When the Two Directions Differ: Calling Through an Abstraction

Let the business module define the capability it needs as a small contract:

```typescript
// application/ports/order-repository.ts
export interface OrderRepository {
  save(order: Order): Promise<void>;
}

// application/checkout-service.ts
import type { OrderRepository } from "./ports/order-repository";

export class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}

// adapters/mysql/mysql-order-repository.ts
import type { OrderRepository } from "../../application/ports/order-repository";

export class MySqlOrderRepository implements OrderRepository {
  async save(order: Order): Promise<void> {
    // Convert Order into statements and write to MySQL.
  }
}
```

`CheckoutService` knows only `OrderRepository`. The MySQL adapter knows the abstraction in order to implement that contract. Another adapter, such as `InMemoryOrderRepository`, can also implement the same contract.

### 3.1. Runtime Call Graph

When the composition root passes `MySqlOrderRepository` into the constructor, the service object holds a reference to the adapter. When `save()` is called, runtime dispatch routes the call to the adapter's method:

```mermaid
sequenceDiagram
    participant C as CheckoutService
    participant M as MySqlOrderRepository
    participant DB as MySQL
    Note over C,M: Service calls via the OrderRepository port; the injected object is MySqlOrderRepository
    C->>M: save(order)
    M->>DB: INSERT order
    DB-->>M: Save result
    M-->>C: Save completed
```

In this model, the **runtime call flow** goes from `CheckoutService` to the `MySqlOrderRepository` implementation, and then the adapter calls MySQL. The port represents the contract that the service uses; it does not necessarily exist as a separate object at runtime. In TypeScript, interfaces are erased from JavaScript after compilation, while method calls execute on the actual adapter object.

### 3.2. Source-Code Dependency Graph

The source-code dependency graph has a different direction:

```mermaid
flowchart TB
    C[CheckoutService] -->|imports / refers to| P[OrderRepository port]
    M[MySqlOrderRepository] -->|implements / refers to| P
    R[Composition Root] -->|creates and wires| C
    R -->|creates and wires| M
```

By the convention that A → B means A has a source dependency on B:

- `CheckoutService` → `OrderRepository` because the service needs the contract to declare its constructor and call the method.
- `MySqlOrderRepository` → `OrderRepository` because the adapter needs to know the contract it implements.
- `CompositionRoot` → `CheckoutService` and `MySqlOrderRepository` because the wiring point needs to instantiate both concrete objects.
- There is no source dependency edge from `CheckoutService` to `MySqlOrderRepository` in this design.

Thus, the adapter is called at runtime, yet the service does not need to import the concrete adapter. This is the key point of dependency inversion.

## 4. What Does the Dependency Inversion Principle Explain?

The Dependency Inversion Principle (DIP) is a SOLID principle. It can be stated in two parts:

1. High-level modules containing policies or business rules should not depend directly on low-level modules containing technical details. Both should depend on appropriate abstractions.
2. Abstractions should not depend on details; implementation details should depend on abstractions.

In the example above:

- `CheckoutService` is a high-level module because it orchestrates the order checkout use case.
- `MySqlOrderRepository` is a low-level detail because it performs storage using a specific technology.
- `OrderRepository` is an abstraction representing the use case's need to persist orders.

The important point is that **the abstraction belongs to the needs of the module that uses it**. The `OrderRepository` port should describe the operations the application needs, without necessarily copying the entire API of a specific ORM or repository library.

### 4.1. What Gets Inverted?

In a direct-call design, the business module references the infrastructure class. In an inverted design, the business module references its own abstraction, while the infrastructure adapter depends on that abstraction to implement it.

```mermaid
flowchart LR
    subgraph Before[Direct Dependency]
      direction LR
      H1[CheckoutService] --> L1[MySqlRepository]
    end
    subgraph After[Dependency on Abstraction]
      direction LR
      H2[CheckoutService] --> P[OrderRepository]
      L2[MySqlRepository] --> P
    end
```

What is inverted is the **source-code dependency relationship**. Business control flow can still go from `CheckoutService` to `MySqlOrderRepository` at runtime. Do not confuse DIP with forcing the program to call backward from the adapter to the service for every operation.

### 4.2. Not Every Interface Creates DIP

If you create an interface in the infrastructure package and have the business module import that interface, the high-level module still depends on the low-level package. Whether the type is named `IOrderRepository` or `OrderRepository` does not by itself determine dependency direction.

Check:

- Who owns the contract and defines the required behavior?
- Which package contains the abstraction?
- Where does the business module import the abstraction from?
- Does the adapter depend on the abstraction, or does the abstraction import adapter types?
- Does the contract contain ORM types, HTTP client types, or vendor-specific details?

A good abstraction keeps the business module's language and data types inside the boundary while allowing the adapter to translate them into its technical details.

## 5. Dependency Injection and Composition Root

DIP specifies the desired dependency direction. Dependency Injection is the technique of supplying a dependent object from the outside to the component that needs it. The composition root is the centralized place where the application's objects are created and wired together.

### 5.1. Constructor Injection

```typescript
class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly receipts: ReceiptSender,
  ) {}
}
```

Required dependencies are made explicit right in the constructor. Readers can see which capabilities the service needs, and tests can provide suitable fakes or stubs.

### 5.2. Wiring at the Composition Root

```typescript
const orderRepository = new MySqlOrderRepository(databasePool);
const receiptSender = new SmtpReceiptSender(smtpClient);

const checkoutService = new CheckoutService(
  orderRepository,
  receiptSender,
);
```

The composition root is the place that knows both the concrete classes and the service that needs the abstractions. It is the appropriate place to import implementations, read configuration, and manage object lifecycles.

In a small application, the composition root may be a bootstrap file. In a large application, a DI container may construct the object graph automatically. Whether using a container or manual wiring, the principle is the same: the service declares its required dependencies, and the initialization point chooses the implementations.

### 5.3. DI Is Not Synonymous with Service Locator

With DI, dependencies are passed into a constructor or method:

```typescript
class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}
}
```

With a Service Locator, the service looks up a hidden dependency internally:

```typescript
class CheckoutService {
  async checkout(order: Order): Promise<void> {
    const orders = ServiceLocator.get<OrderRepository>("orders");
    await orders.save(order);
  }
}
```

A Service Locator hides the dependency list and forces tests to configure global locator state. DI makes dependencies explicit right in the class API. A DI container can still be used at the composition root; what should be avoided is letting every class query the container like a service locator.

## 6. Cases Where Runtime Calls and Source Dependencies Differ

DIP is not the only thing that makes the two directions differ. Some common mechanisms include:

| Mechanism | Runtime / Control Flow Direction | Typical Source-Code Dependencies |
|---|---|---|
| Interface + implementation injection | Service calls the injected adapter object. | Both service and adapter reference the abstraction. |
| Callback | Framework or library calls the callback provided by the application. | Application references framework callback types/APIs; the framework does not necessarily depend on a specific application module. |
| Plugin / hook | Host invokes the plugin when an extension point is triggered. | Plugin depends on the extension contract; host loads plugins via registry or configuration. |
| Event / message | Producer emits an event; consumer receives and processes it later. | Both sides depend on the schema/topic contract; there is not necessarily a direct call between modules. |
| RPC / HTTP | Service A sends a request to Service B. | A typically depends on a client/contract/schema; it does not import B's internal source code. |
| Framework lifecycle | Framework invokes a handler or controller. | Application references framework APIs; framework invokes application code through extension points. |

### 6.1. Callbacks Invert Control

For example, a sorting library accepts a comparison function from the application:

```typescript
items.sort((left, right) => compareByPriority(left, right));
```

The application provides the callback, but during sorting, the library calls that callback. Control flow goes from the library to the application function. Source dependencies may consist solely of the application importing the library's `sort` API and passing a function matching the callback type. The library does not need to import the module containing the specific callback.

### 6.2. Events Are Not Synchronous Calls

When `OrderService` publishes `OrderPaid`, it does not necessarily call `ReportingService` directly. The broker delivers the event to consumers afterward. You can draw a runtime/message flow relationship from producer to broker to consumer, but be clear that this is publish/consume rather than a synchronous call stack.

Both modules typically depend on the event contract. If the consumer needs an additional field, producer and consumer must coordinate schema versioning, even without a direct import between the two services.

## 7. How to Read Both Graphs Without Confusion

When investigating a flow, create two separate diagrams or use two distinct edge styles.

| Aspect | Runtime Graph | Source Dependency Graph |
|---|---|---|
| Question | Who calls/requests whom at runtime? | Which module needs to know the definition/contract of which module? |
| Edges | Call, dispatch, callback, publish, consume | Import, type reference, implements, package/build reference |
| Evidence | Traces, call stacks, sequence diagrams, logs, runtime config | Import graph, package manifests, compiler/build graph, architecture rules |
| Varies with | Requests, execution branches, configuration, and timing | Package structure, types, APIs, and build configuration |
| Used for | Understanding business flow, ordering, errors, and latency | Assessing coupling, module boundaries, cycles, and changeability |

### Analysis Process

1. **Choose a use case:** for example, checkout needs to save an order and send a receipt.
2. **Draw the runtime flow:** trace actual calls, dispatches, callbacks, and messages.
3. **Draw the source dependencies:** inspect imports, type references, packages, and contracts used.
4. **Mark abstractions:** highlight the ports/interfaces used by high-level modules.
5. **Find the wired implementations:** read the composition root or DI configuration to see which objects are supplied at runtime.
6. **Compare both graphs:** look for places where business modules directly import technical details or where configuration creates unexpected implementations.
7. **Evaluate boundaries:** check whether contracts are small, stable, and belong to the right module.

Example record for the checkout use case:

| Relationship | Runtime | Source Dependency |
|---|---|---|
| Checkout calls repository | `CheckoutService` invokes a method on the injected adapter. | `CheckoutService` references the `OrderRepository` port. |
| Adapter persists data | `MySqlOrderRepository` calls the database client. | Adapter references the port while importing the MySQL driver/SDK. |
| Selecting implementation | Composition root creates and passes the adapter into the service. | Composition root imports both the service and the concrete adapter. |
| Switching MySQL to in-memory | Runtime dispatch switches to the in-memory object after rewiring. | Only the composition root/configuration changes implementation; the service keeps depending on the port. |

## 8. Evaluating Dependency Direction in Architecture

When reading a source dependency graph, look for these signs:

- **Business modules importing infrastructure:** for example, domain or application packages importing an ORM, HTTP framework, or vendor SDK.
- **Abstractions placed on the wrong side:** a port declared in an infrastructure package forces business modules to depend on that package.
- **Internal types leaking through contracts:** an interface containing ORM entities, database transactions, or vendor-specific types.
- **Package cycles:** module A imports B and B imports A, making independent extraction, testing, and building harder.
- **Scattered composition roots:** multiple places instantiating adapters on their own, making implementation selection and object lifecycles hard to control.
- **Hidden dependencies:** Service Locator, global singletons, or static factories hiding dependencies from constructors/APIs.

Some indicators need contextual interpretation. An application module might need a logging or clock library through an abstraction; not every external library import violates DIP. Look at whether it is a volatile detail, pulls in many technical types, and makes business policies depend on a framework.

## 9. Checking Dependency Direction with Tools and Tests

### 9.1. Inspecting Import and Package Graphs

Run static import analysis to see which modules reference which packages. For each notable edge, determine:

- whether the import is type-only or runtime;
- which module owns the definition;
- whether the dependency is direct or goes through a barrel/re-export;
- whether the package pulls a framework or SDK into the business layer.

Type-only imports are still source-code dependencies because the module needs the type to type-check/compile, even if it may not produce a runtime import in transpiled JavaScript.

### 9.2. Inspecting the Composition Root and Bindings

Read the application startup, DI container configuration, factories, or plugin registries. Verify which abstraction is bound to which implementation in each environment. Do not infer the runtime implementation solely from interface names or type annotations.

### 9.3. Architecture Tests

You can automatically check rules such as:

- domain does not import infrastructure;
- application references only domain and allowed ports;
- adapters may depend on ports, but ports do not import adapters;
- packages do not form cycles outside approved exceptions;
- business modules do not directly import vendor SDKs.

Conceptual rule example:

```text
ALLOW: application -> domain
ALLOW: application -> application.ports
ALLOW: infrastructure.adapters -> application.ports
FORBID: domain -> infrastructure
FORBID: application -> infrastructure.adapters
```

Specific rules must match the project's package structure. Architecture tests check source dependencies; they do not replace integration tests that confirm adapters are actually wired and work at runtime.

### 9.4. Testing Runtime Behavior

Service unit tests can inject fakes to verify that the service calls the contract properly and handles results/errors. Contract tests verify that an adapter conforms to the port. Integration tests verify the adapter against real infrastructure. These three test types complement architecture tests rather than replacing one another.

## 10. Common Misconceptions

- **Assuming that whatever is called must have its concrete class imported in source code:** with abstractions and DI, the caller may reference only a port.
- **Assuming dependency inversion means reversing business flow:** the service can still call the adapter at runtime; what changes is the source-code reference direction.
- **Assuming it does not matter where an interface is placed:** if the abstraction belongs to an infrastructure package, the business module is still dragged along by low-level details.
- **Assuming a DI container automatically creates DIP:** a container only wires objects; the service can still depend directly on concrete classes.
- **Confusing callbacks/events with synchronous calls:** a framework may invoke a callback later, while event consumers process independently via a broker.
- **Reading only sequence diagrams to judge coupling:** sequence diagrams show runtime flow, not full import/package dependencies.
- **Reading only import graphs to judge runtime behavior:** imports do not prove which method is called in a specific request or which implementation is injected.
- **Ignoring type-only imports:** not creating a runtime import can still create compile-time dependencies and contract coupling.
- **Treating all dependencies as bad:** modules need to depend on contracts to collaborate. The goal is to point dependencies toward stable abstractions and limit how many details need to be known.

## 11. Self-Assessment Checklist

- [ ] Have I clearly identified runtime edges as calls from the initiator to the handler?
- [ ] Have I clearly identified source dependency edges as which module needs to reference which module's definitions/contracts?
- [ ] Are the two graphs separated and using consistent arrow conventions?
- [ ] Do business modules reference appropriate abstractions instead of infrastructure implementations?
- [ ] Does the abstraction reside on the side that owns the usage need, with a small contract?
- [ ] Do adapters depend on the abstraction to implement the contract?
- [ ] Does the composition root centralize selecting and wiring implementations?
- [ ] Are there hidden dependencies via Service Locator, global state, or static factories?
- [ ] Are import/package rules automatically checked where needed?
- [ ] Do unit, contract, and integration tests verify both behavior and runtime adapters?

Distinguishing runtime call direction from source-code dependency direction helps us understand why a service can call an adapter without depending on that adapter's concrete class. Observe the runtime flow to understand how the program collaborates, observe the source dependency graph to understand which definitions constrain a module, and then use DIP and DI to direct source-code dependencies toward stable contracts.
