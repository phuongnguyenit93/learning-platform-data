# Identifying Direct Cycles and Multi-Component Cycles

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Dependency Direction** chapter. The module guides loosely coupled component design to reduce cascading impact when implementations change while preserving clear collaboration contracts. Learners identify tight coupling and use encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on reading dependency graphs to detect direct cycles and cycles formed across multiple components, understanding their consequences, and selecting appropriate ways to break them.

## 1. Directed Dependencies and Cycles

One component depends on another when it needs that component to compile, instantiate, invoke behavior, access data, or fulfill a responsibility. We can model this relationship as a directed graph:

- Each **node** represents a module, package, class, service, or architectural component.
- Each **edge** represents a directed dependency relationship.
- If `A` depends on `B`, we draw edge `A → B`.

A dependency cycle occurs when following directed edges from one component eventually leads back to that same component. In other words, component A depends directly or indirectly on a component in a chain that A itself requires to operate.

```mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
    C --> A
```

In the graph above, A depends on B, B depends on C, and C depends back on A. There is no independent starting point along the dependency direction: each module needs the rest of the cycle.

Cycles are not solely an `import` issue. They can appear at multiple levels: module/package, class, service, schema, database, message contract, or deployment relationships. When analyzing, clearly identify the type of edge being examined to avoid mixing source-code dependencies with runtime call relationships.

## 2. What Is a Direct Cycle?

A direct cycle is a case where two components depend on each other, forming a closed loop with just two nodes:

```mermaid
flowchart LR
    A[Order Module] --> B[Customer Module]
    B --> A
```

For example, the `orders` module imports `Customer` from the `customers` module to display buyer information. At the same time, the `customers` module imports `Order` from `orders` to compute a customer's order count. Both modules need each other at the source-code level.

```ts
// orders/order.ts
import type { Customer } from "../customers/customer";

export class Order {
  constructor(readonly customer: Customer) {}
}
```

```ts
// customers/customer.ts
import type { Order } from "../orders/order";

export class Customer {
  constructor(readonly orders: Order[]) {}

  orderCount(): number {
    return this.orders.length;
  }
}
```

In this example, each module needs the other module's type. This is a source-code / compile-time dependency cycle; `import type` is erased by TypeScript from output JavaScript, so these two lines alone do not generate runtime import calls. When one type changes, both sides may still have to update or recompile. Testing one module in isolation also becomes harder because you need to instantiate or mock objects belonging to the other module.

Direct cycles are often easy to spot when two files import each other, two packages declare mutual dependencies, or two services make bidirectional synchronous calls. However, a cycle can be obscured by barrel files, aliases, dependency injection registrations, or an abstraction placed in the wrong module.

## 3. What Is a Multi-Component Cycle?

An indirect cycle forms when a chain of three or more components loops back to the starting component. Not every pair in the cycle necessarily depends directly on one another.

```mermaid
flowchart LR
    A[Checkout] --> B[Pricing]
    B --> C[Promotions]
    C --> D[Customer Profile]
    D --> A
```

In this example, `Checkout` depends on `Pricing`; `Pricing` depends on `Promotions`; `Promotions` depends on `Customer Profile`; and `Customer Profile` depends back on `Checkout`. Looking at individual pairs of modules may not show two modules importing each other. The cycle appears only when tracing the full path.

Simple source-code example. The `CheckoutInput` type is declared in the `checkout` module; the snippets below are separate files in the same codebase:

```ts
// checkout/checkout-types.ts
export type CheckoutInput = {
  customerId: string;
  subtotal: number;
};
```

```ts
// checkout/checkout-service.ts
import type { CheckoutInput } from "./checkout-types";
import { quotePrice } from "../pricing/pricing-service";

export function startCheckout(input: CheckoutInput) {
  return quotePrice(input);
}
```

```ts
// pricing/pricing-service.ts
import { calculatePromotion } from "../promotions/promotion-service";

export function quotePrice(input: { customerId: string; subtotal: number }) {
  return calculatePromotion(input);
}
```

```ts
// promotions/promotion-service.ts
import { isEligibleForCheckout } from "../customers/customer-profile";

export function calculatePromotion(input: { customerId: string; subtotal: number }): number {
  return isEligibleForCheckout(input) ? input.subtotal * 0.1 : 0;
}
```

```ts
// customers/customer-profile.ts
import type { CheckoutInput } from "../checkout/checkout-types";

export function isEligibleForCheckout(input: CheckoutInput): boolean {
  // Simple example: the customer module accepts a type owned by checkout.
  return input.customerId.length > 0;
}
```

The dependency path is `checkout → pricing → promotions → customers → checkout`. Here, `customers` only imports the `CheckoutInput` type, yet a type-only import is still a source-code/compile-time dependency. It usually does not create a runtime import after TypeScript compilation, but it still makes the customer module aware of a type owned by checkout. In practice, cycles can be longer and pass through many intermediate layers; one module merely depending on a data type or callback from the next module is enough to create a path back to the origin.

## 4. Distinguishing Source-Code Cycles from Runtime Collaboration Cycles

Not every cycle has the same meaning. Distinguish at least these relationship types:

| Relationship Type | Example | Questions to Ask |
| --- | --- | --- |
| Source-code / compile-time dependency | Package A imports a type from B; B imports a class from A | Does the build graph have a cycle? Can modules compile independently? |
| Instantiation dependency | Service A needs B in its constructor; B needs A | Can the DI container build the object graph? Could an initialization loop occur? |
| Runtime behavior call | A calls B, B calls back to A in a business flow | Could infinite recursion, deep nesting, or hard-to-control transactions happen? |
| Data / contract dependency | Schema A references schema B and B references A | Can contracts be versioned, validated, and deployed independently? |
| Deployment dependency | Service A needs Service B ready; B needs A to start | Are startup and recovery orders circularly locked? |

A system can have valid bidirectional runtime interactions without a source-code import cycle. For example, two services exchanging requests and responses over a public protocol can be an intentional design. Conversely, two packages can import each other without calling each other at runtime, yet the build graph and reusability remain constrained.

Therefore, when detecting a cycle, specify which layer the cycle is at. Do not conclude that all bidirectional interactions must be eliminated; evaluate whether the cycle reverses dependency direction, breaks ownership, or causes changes to propagate widely.

## 5. Why Do Cycles Make Designs Hard to Maintain?

Cycles reduce independent changeability because components in the dependency loop form a technically coupled cluster, even when their business responsibilities differ.

### 5.1. Hard to Understand and Locate Responsibilities

When A needs B, B needs C, and C needs A, readers must understand the entire loop to know where a behavior starts, where data is decided, and which module truly owns a rule. Responsibilities can become scattered across multiple modules.

### 5.2. Hard to Test Independently

Testing A may require instantiating B and C. If constructors are also circularly dependent, tests require complex mocks or containers. An internal change in C can break A's tests even when A's API has not changed.

### 5.3. Hard to Compile, Package, and Reuse

Cycles between packages can prevent build tools from determining compilation order or force building the whole cluster together. One package becomes hard to reuse separately because it drags along packages that depend back on it.

### 5.4. Prone to Initialization Loops

If A needs B during initialization and B needs A to finish its constructor, the system may produce partially initialized objects, throw errors, or rely on framework-specific behavior. Some DI containers detect and report circular dependency errors; some lazy provider mechanisms may defer the failure until runtime use.

### 5.5. Increased Cascading Impact of Changes

A change in a module inside a cycle can force other modules to adjust types, APIs, or instantiation. The dependency cluster becomes a single hard-to-split unit of change, reducing the benefits of encapsulation and clear contracts.

## 6. How to Read Graphs to Detect Cycles

To detect cycles, trace edges using one consistent convention. If `A → B` means A depends on B, keep that direction throughout diagrams and reports. Do not mix it with a "B is called by A" convention without explicit notes, because reversed edge directions can lead to wrong conclusions.

A useful manual approach:

1. Pick a module or component as the starting point.
2. List the modules it imports, calls, instantiates, or reads data from.
3. Follow the dependencies of each listed module.
4. Mark visited nodes.
5. If a path returns to a node under examination, record the cycle and exact path.
6. Repeat from other modules so you do not miss cycles in other clusters.

For example, with edges `A → B`, `B → C`, `C → D`, `D → B`, we have the cycle `B → C → D → B`. A enters the cycle cluster but is not part of the cycle itself. This distinction matters: a component outside the cycle may only need to change how it uses the cluster, whereas nodes inside the cycle need their dependency directions addressed.

```mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
    C --> D[Module D]
    D --> B
```

In this graph, the cycle is B–C–D–B. A depends on the cycle, but there is no path from B, C, or D back to A.

## 7. Detecting Cycles with Tools and Source Code

In systems with many packages, do not rely solely on manual reviews. Combine these sources:

- **Import graph:** static import/require, static dependency, or module graph analyzers.
- **Build graph:** Gradle, Maven, Nx, Bazel, or build tools can display project/package dependencies.
- **Architecture tests:** rules verifying which modules are allowed to depend on which modules.
- **DI container diagnostics:** startup logs or errors showing circular dependency chains.
- **Code search:** searching for bidirectional imports, service locators, constructor injections, and cross-module type references.
- **Runtime traces:** following call chains across services to spot call loops or implementation dependencies.

A few simple exploration commands in a repository:

```bash
# Find imports from a specific module
rg "from ['\"]\.\./(orders|customers)" src

# Find where package dependencies are declared
rg '"(dependencies|devDependencies)"|project\(' -g 'package.json' -g '*.gradle' -g 'pom.xml'

# Inspect references inside a directory
rg "Order|Customer|Checkout" src
```

Search commands only gather clues. They do not replace dependency graphs parsed by syntax-aware tools, because aliases, barrel exports, dynamic imports, generated code, and dependency injection can make real relationships differ from plain text search results.

### 7.1. Using Dependency Graphs and SCCs

In a directed graph, a **strongly connected component (SCC)** is a set of nodes where every node can reach every other node in the set. An SCC with two or more nodes indicates a cycle; a single node also forms a cycle if it has a self-loop.

Algorithms such as Tarjan's or Kosaraju's find SCCs in linear time relative to the total number of nodes and edges. For large repositories, analysis tools can group modules in the same SCC to prioritize remediation. Afterward, inspect specific paths to understand the cause and choose how to break the loop.

Not every cycle has the same severity. A self-import or a loop between two foundational packages can block builds and reuse; a conditional runtime cycle might occur only in one business flow. Evaluate impact on changeability, testability, initialization, and operations.

## 8. Cycles via Data Types and Barrel Exports

A cycle can form simply because two modules need each other's data types. For example, `Order` holds `CustomerId`, while `Customer` imports `Order` to declare an order list. If two modules need each other's concrete types, type ownership and data models may need review.

Sometimes, cycles are hidden by barrel files:

```ts
// orders/index.ts
export * from "./order";
export * from "./order-service";
```

```ts
// customers/customer.ts
import { Order } from "../orders";
```

```ts
// orders/order.ts
import { Customer } from "../customers";
```

Barrel exports shorten import paths, but can cause a module to accidentally import a package entry point that exports the module itself. Inspect the dependency graph after resolving barrels rather than looking only at surface import paths.

Some languages or runtimes handle circular imports with live bindings, lazy resolution, or partial initialization. That does not make cycles harmless. Reading an export before a module finishes initializing can cause runtime errors or yield uninitialized values. Exact behavior depends on language, module system, and bundler; do not rely on those mechanics as an architectural solution.

## 9. Breaking Cycles by Identifying the Right Owner

Before changing imports, ask: why does A need B, and why does B need A? Two modules may be sharing ownership of the same concept, or one module may know too much about another's internals.

Several approaches:

### 9.1. Move Abstractions to the Consumer Side

If a high-level module needs a capability from another module, define a port/interface around the consumer's needs. The implementation at the detail layer depends on that abstraction. This applies the Dependency Inversion Principle.

For example, instead of `Pricing` directly importing `CustomerProfile` to read membership structure, `Pricing` can define `DiscountEligibility`:

```ts
// pricing/discount-eligibility.ts
export interface DiscountEligibility {
  discountRateFor(customerId: string): Promise<number>;
}
```

```ts
// pricing/pricing-service.ts
import type { DiscountEligibility } from "./discount-eligibility";

export class PricingService {
  constructor(private readonly eligibility: DiscountEligibility) {}

  async quote(customerId: string, subtotal: number): Promise<number> {
    const rate = await this.eligibility.discountRateFor(customerId);
    return subtotal * (1 - rate);
  }
}
```

An adapter in the application or infrastructure layer implements the interface by calling the customer module. `Pricing` knows only the contract it needs, without depending directly on `CustomerProfile`'s structure.

### 9.2. Extract Shared Types into a Stable Contract

If two modules only need a small data type, place that type in a neutral contract module with clear responsibility. For example, `CustomerId` or `Money` can be value objects in a shared kernel if they genuinely have stable semantics and multiple consumers.

Do not create a `common` package and move everything into it. If the new package depends back on the old modules or holds business logic from multiple domains, the cycle only shifts position and creates an extra dependency hub.

### 9.3. Use Events to Decouple Bidirectional Dependencies

If B only needs to know that something happened in A, A can emit an event according to a contract; B subscribes to handle the event without A needing to import B. For example, `Orders` emits `OrderPlaced`; `Notifications` and `Inventory` consume the event.

Events fit when the receiver reacts to a business occurrence and does not need a synchronous result within the same call. If the caller needs an immediate decision based on the result, use a suitable port/request-response contract instead of turning every interaction into an event.

### 9.4. Move Orchestration to the Application Layer

Sometimes A and B call each other because both are orchestrating a larger use case. You can create an application service as the orchestrator, while A and B each perform their own responsibilities through contracts. The application service knows high-level collaborators; business modules do not need to import each other.

## 10. Example: Breaking a Direct Cycle Between Order and Customer

Suppose `Order` needs a customer's shipping information, while `Customer` needs a list of orders to calculate total spending. An initial structure can cause the two modules to import each other.

One design approach clarifies ownership:

- The `customers` module owns customer profiles and addresses.
- The `orders` module owns orders and order statuses.
- The application layer orchestrates use cases needing both pieces of information.
- Both modules exchange IDs and appropriate read contracts instead of holding each other's object graphs.

```ts
// customers/customer-query.ts
export interface CustomerAddressQuery {
  primaryAddressFor(customerId: string): Promise<AddressSnapshot>;
}
```

```ts
// orders/order-application-service.ts
export class OrderApplicationService {
  constructor(
    private readonly addresses: CustomerAddressQuery,
    private readonly orders: OrderRepository,
  ) {}

  async create(command: CreateOrderCommand): Promise<Order> {
    const address = await this.addresses.primaryAddressFor(command.customerId);
    const order = Order.create(command, address);
    await this.orders.save(order);
    return order;
  }
}
```

In this example, the application service orchestrates reading the address and creating the order. `Order` does not need to import `Customer`; the customer module does not need to import `Order` just to provide an address. If total-spending logic needs order data, the customer module can receive a read model or query via a contract managed by the application/reporting layer, depending on chosen data boundaries.

The key point is not passing the entire `Customer` object into `Order` when the order only needs an address snapshot at placement time. A snapshot clarifies that the order address is historical data and does not automatically mutate when the customer profile updates.

## 11. Multi-Service Cycles at the Architectural Level

Cycles do not appear only in packages. A system can have Service A calling B, B calling C, and C calling back to A. For example:

```mermaid
flowchart LR
    A[Order Service] --> B[Payment Service]
    B --> C[Risk Service]
    C --> A
```

If `Order Service` calls `Payment`, `Payment` calls `Risk`, and `Risk` calls back to `Order` to update status or request more data, one processing flow can depend on all three services. When one service goes down, the call chain can fail or trigger retry loops.

Service-level risks include:

- Long synchronous call chains, cumulative latency, and cascading timeouts.
- Multi-layer retries creating load amplification or loops.
- Unclear ownership of final state.
- Distributed transactions or multi-point updates leaving partial states.
- Hard deployment and recovery because services need each other to start or process requests.

One approach is letting `Order` orchestrate workflow state via a clear stateful workflow/saga, or having a dedicated orchestrator coordinate steps. The risk service can return evaluation results via contract; it does not need to call back into the order service to drive flow if the workflow owner can handle the result.

With event-driven architecture, services can emit events and process asynchronously. You must accept and design for eventual consistency, idempotency, ordering, timeouts, and compensation workflows. Message passing reduces temporal and location coupling, but does not automatically eliminate all business dependencies.

## 12. Distinguishing Real Cycles from Intentional Bidirectional Relationships

Two components exchanging information bidirectionally do not necessarily form a harmful dependency cycle. Consider the relationship type and ownership:

- **Two modules importing each other:** usually a source-code cycle needing review because builds and changes are bound together.
- **An interface defined in module A, implemented in B:** can be a sound dependency direction if B depends on A's abstraction and A does not depend on B's implementation.
- **Request and response in a protocol:** a two-way interaction, not necessarily a package cycle; evaluate timeouts, ownership, and runtime coupling.
- **Event producer and consumer:** producer publishes events, consumer depends on schema; producer does not need to import consumer. This is typically a one-way dependency through a contract.
- **Two services calling each other synchronously:** can create a runtime cycle and should be reviewed if there is no orchestration boundary or clear limit.

Do not judge solely by communication arrows. Draw separate import graphs, instantiation graphs, runtime call graphs, and data ownership graphs when needed. A single diagram mixing all relationships easily leads to false conclusions.

## 13. Process for Resolving a Dependency Cycle

When a cycle is detected, follow this sequence:

1. **Record the cycle path:** list the exact nodes and edges forming the loop, e.g., `A → B → C → A`.
2. **Classify each edge:** identify whether the edge is import/type, constructor, runtime call, data access, or deployment dependency.
3. **Find the business cause:** why does each component need the next one? Is a rule or piece of data placed with the wrong owner?
4. **Determine desired dependency direction:** which module is high-level policy and which is detail; which contracts belong on the consumer side?
5. **Select edges to remove or invert:** use ports, events, snapshots, shared contracts, or an application orchestrator where appropriate.
6. **Move responsibilities and data types:** keep logic in the owning module and reduce imports into internal details.
7. **Update dependency injection and composition root:** wire implementations at application startup.
8. **Run tests and re-analyze the graph:** confirm the target cycle is gone, behavior has not changed unintentionally, and no new cycle was introduced.
9. **Add architectural rules:** if the cycle could return, add dependency-direction checks in CI or architecture tests.

Not every cycle has to be broken by splitting more modules. Sometimes two components have truly inseparable responsibilities and should be merged into a single highly cohesive module. What to avoid is a cycle crossing boundaries expected to remain independent.

## 14. Testing and Preventing Cycles from Returning

After refactoring, verify both dependency structure and behavior.

### 14.1. Structural Tests

Run import/build graph analyzers to confirm no SCCs remain outside an approved exception list. If the system allows certain intentional cycles, document the reason and exception scope clearly.

### 14.2. Contract Tests

Test ports or boundary APIs to confirm implementations satisfy published data, errors, and behaviors. Consumers should not need to know concrete implementations.

### 14.3. Behavioral Tests

Run tests for affected business flows: order creation, pricing, payment, cancellation, or state updates. For asynchronous flows, check duplicates, retries, and ordering if they are part of the contract.

### 14.4. Architecture Rules in CI

You can define rules such as:

- Domain does not import infrastructure.
- Business modules do not import internal packages of other modules.
- Modules communicate only through published public APIs.
- No cycles are permitted between packages belonging to different bounded contexts.
- Adapters depend on ports; ports do not depend on adapters.

Rules should reflect real architecture. An overly broad blocklist can block valid dependencies or spawn hard-to-maintain exceptions.

## 15. Counterproductive Approaches

**Only changing import paths:** moving imports to a barrel or alias does not eliminate a cycle if the resolved graph still contains a loop.

**Moving every type into `common`:** a shared package can become a dumping ground that depends back on business modules. Extract only genuinely stable types with shared semantics and clear ownership.

**Using a service locator to hide a cycle:** replacing constructor injection with global service lookups may make initialization errors disappear temporarily while keeping hidden dependencies and runtime loops.

**Using lazy injection without changing responsibilities:** lazy providers can defer resolving circular dependencies, but they do not make modules more independent. Use only when deferred lifecycles are an intentional design choice.

**Turning every interaction into events:** asynchronous events change completion timing and consistency. If a use case needs an immediate result, switching to events can complicate business logic.

**Splitting into microservices to break an import cycle:** network boundaries add timeouts, retries, operational overhead, and consistency challenges. Review in-process module boundaries first; split services only when there is a real need for independence.

**Breaking only one edge without checking the whole graph:** removing one cycle can expose or create another cycle. After refactoring, re-analyze the entire relevant dependency region.

## 16. Cycle Detection Checklist

When reviewing a module or architecture, ask:

- If A depends on B, is there a dependency path from B back to A?
- Is the cycle direct between two components, or does it pass through three or more components?
- Are edges imports, data types, instantiations, runtime calls, data access, or deployments?
- Are barrel exports, aliases, or DI registrations hiding a dependency path?
- Which component owns the business rules and related data?
- Can direction be inverted using a consumer-defined abstraction?
- Can events or an application orchestrator be used while preserving business semantics?
- Does the cycle hinder builds, tests, initialization, deployment, or recovery?
- After refactoring, do the dependency graph and contract tests confirm the desired dependency direction?
- Can architecture tests be added to prevent the cycle from reappearing?

## 17. Conclusion

Direct cycles occur when two components depend on each other; multi-component cycles form when a multi-step dependency path returns to its starting point. They can exist at the source-code, instantiation, runtime, data, or deployment level and hinder testing, builds, ownership, and independent change.

To address them properly, build a graph with a clear direction convention, classify dependency types, identify business causes, and establish the desired dependency direction. Abstractions via Dependency Inversion, events, data snapshots, or application orchestrators can break loops where appropriate. Afterward, test contracts and inspect the dependency graph to ensure components collaborate across stable boundaries without unintentionally re-creating cycles.
