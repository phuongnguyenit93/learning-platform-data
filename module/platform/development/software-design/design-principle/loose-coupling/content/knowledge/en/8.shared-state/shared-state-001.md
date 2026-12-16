# Identifying Global Variables, Stateful Singletons, and Shared Memory

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Shared State** chapter. The module teaches how to design loosely coupled components to reduce cascading impact when changing implementations, while keeping collaboration contracts clear. Learners identify tight coupling and apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson helps recognize places where multiple components read or mutate the same state, especially global variables, stateful singletons, and shared memory.

## 1. How Does Shared State Create Coupling?

Two components may not call each other directly yet still be tightly coupled if they both read or modify the same region of state. One module updates data and another depends on that data; without a clear contract for ownership, update timing, and consistency, a change in one place can cause another place to behave incorrectly.

**Shared state** is data that can be observed or modified by multiple components within an execution scope or through a common storage infrastructure. State can be configuration, login sessions, counters, caches, shopping carts, inventory, account balances, or an object in memory.

Shared state is not automatically a bad design. Applications often need multiple components to read configuration together, share a connection pool, or update business data in a database. Risk increases when state is mutable while ownership, access rules, synchronization, and lifetime are not clearly defined.

A component that depends on shared state typically has to know:

- Where the state lives and how to access it.
- Which component has the authority to modify the data.
- At what times the data can change.
- Which values are considered valid and which invariants must be preserved.
- Whether locks, transactions, versioning, or synchronization mechanisms are required.
- Whether the state is scoped per request, per user, per process, per host, or system-wide.

If those assumptions exist only in developers' heads or are duplicated across multiple modules, a small change can spread widely. Therefore, identifying shared state is the first step toward reducing hidden dependencies and establishing proper data ownership boundaries.

## 2. Distinguishing Three Common Forms

Global variables, stateful singletons, and shared memory are related, but they are not synonymous. They describe different ways for multiple components to access the same state.

| Form | Characteristics | Typical Scope | Primary Risk |
| --- | --- | --- | --- |
| Global variable | Accessible from many places without explicitly passing a dependency | Module, application, or process | Hidden dependencies, hard to control who modifies it and when |
| Stateful singleton | One instance shared within a scope, holding mutable data | DI container, classloader, process, or runtime | Long lifetime, state leakage across requests, update contention |
| Shared memory | Multiple threads or components accessing the same memory region or data store | Thread, process, or multiple hosts via a store | Race conditions, inconsistent data, ambiguous synchronization and ownership |

A singleton can be stored in a global variable, though it does not have to be. A DI container can create a singleton within the container's scope and provide it to multiple components. A shared database is shared state across multiple processes, even though it is not a region of RAM directly mapped by those processes. When analyzing shared state, identify both the access mechanism and the lifetime scope.

## 3. Identifying Global Variables

A global variable is a variable declared in a broadly accessible scope, such as a module-level export, a static mutable field, a variable in an application-wide namespace, or an object attached to the global runtime. Any code with access can read or modify it without receiving it as a parameter or dependency.

TypeScript example:

```ts
// session-state.ts
export let currentUserId: string | null = null;

export function setCurrentUser(id: string | null): void {
  currentUserId = id;
}

// billing.ts
import { currentUserId } from "./session-state";

export function createInvoice(order: Order): Invoice {
  if (!currentUserId) {
    throw new Error("Unauthenticated");
  }

  return Invoice.create(order, currentUserId);
}
```

`createInvoice` has a critical dependency on the current user's identity, yet the function signature does not reveal that dependency. A reader looking only at `createInvoice(order)` cannot tell that the outcome also depends on another variable updated somewhere else.

Signs to watch for:

- `global` variables, module-level `let`, or exported mutable objects.
- Static fields with setters or mutable collections.
- Functions that read configuration or state from a singleton module without accepting parameters.
- Modules that import the same store and mutate it concurrently or independently.
- Tests that have to reset module variables before or after each test.
- Behavior that changes depending on the order in which functions are called elsewhere.

Not all globally scoped data is dangerous. Immutable constants, lookup tables that never change after initialization, or configuration that has been parsed and frozen generally carry much less risk than mutable state. Distinguish **global immutable data** from **global mutable state**.

## 4. Why Do Global Variables Create Hidden Dependencies?

When data is passed through parameters or constructors, a component's signature states what it needs. When data lives in a global variable, the dependency does not appear in the API.

This causes several consequences:

1. **Hard-to-follow data flow:** to understand what a function returns, a reader must find every place that can write to the global variable.
2. **Hard to test in isolation:** tests may depend on leftover state from a previous test or require resetting the module cache.
3. **Hard to run in parallel:** two requests or two tests can write to the same value and interfere with each other.
4. **Hard to swap implementations:** modules depend directly on how the global store is accessed rather than on a replaceable contract.
5. **Hard to enforce permissions:** many parts of the codebase can modify the data without going through a place that protects invariants.
6. **Hard to scale:** when moving from a single process to multiple workers or multiple instances, each replica may hold a different value.

For example, a `currentUserId` variable might appear to work in an application serving only one user at a time. In a server handling multiple concurrent requests, that value can be overwritten between two requests. Process-wide global scope is not equivalent to the scope of a single request.

## 5. Identifying Stateful Singletons

A singleton is a design pattern that restricts instantiation to one instance within a defined scope and provides a way to access that instance. A stateful singleton is a singleton that stores mutable data across the lifetime of the instance.

Example:

```ts
class ShoppingCartStore {
  private static instance: ShoppingCartStore | undefined;
  private readonly carts = new Map<string, Cart>();

  private constructor() {}

  static getInstance(): ShoppingCartStore {
    if (!ShoppingCartStore.instance) {
      ShoppingCartStore.instance = new ShoppingCartStore();
    }
    return ShoppingCartStore.instance;
  }

  getCart(userId: string): Cart {
    return this.carts.get(userId) ?? Cart.empty();
  }

  saveCart(userId: string, cart: Cart): void {
    this.carts.set(userId, cart);
  }
}
```

Every caller obtains the same instance within this class's runtime scope. The `Map` held inside the instance is mutable, so callers share shopping cart state. The lifetime of the data is tied to the singleton's lifetime; without an eviction or cleanup policy, data can persist longer than intended.

### 5.1. Stateful Singletons vs. Stateless Singletons

One should not conclude that all singletons are harmful. An object with no mutable state, such as a pure unit converter or an immutable serializer, can be safely shared if its internal dependencies are also safe for concurrent use.

| Characteristic | Singleton Without Mutable State | Singleton With Mutable State |
| --- | --- | --- |
| Instance data | Only immutable configuration or no changing data held | Has mutable fields, maps, lists, counters, or sessions |
| Coupling between callers | Lower if methods are pure and dependencies are safe | Callers can observe changes made by other callers |
| Testing | Usually easy to share | May require resetting or isolating state |
| Concurrency | Usually simpler, though dependencies must still be checked | Must identify race conditions and synchronization needs |
| Lifetime | Usually fits the application lifetime | May outlive the request or user that actually needs the data |

Registering a service with singleton scope in a DI container does not automatically make the service wrong. Check whether the service holds per-request or per-user data in mutable fields. A stateless singleton service can usually be shared; a singleton service containing `currentUser`, `currentTenant`, or temporary request data is a warning sign.

### 5.2. Singleton Does Not Mean Globally Unique Across the Entire System

What "one instance" means depends on the deployment model:

- One instance within a DI container.
- One instance within a classloader or runtime.
- One instance within a process.
- One instance within a worker or serverless execution environment.

If an application runs multiple processes or multiple machines, each process may have its own singleton. Thus, an in-memory singleton does not automatically create consistent shared state across the entire cluster. If durable state shared across instances is needed, a data store or a dedicated state-owning service must be used.

## 6. Identifying Shared Memory

Shared memory, in the narrow sense, is a region of memory accessible by multiple threads or processes. In application design, the term shared state is also used more broadly for data accessed by multiple components through a common store such as a cache, database, or key-value service.

### 6.1. Within the Same Process

In a multithreaded application, multiple threads can reference the same object on the heap. If one thread mutates a field while another thread reads or writes it, appropriate synchronization rules are required. Passing a reference across multiple modules can also cause multiple modules to mutate the same object.

```java
public final class InventoryCache {
    private final Map<String, Integer> quantities = new HashMap<>();

    public void add(String sku, int quantity) {
        quantities.merge(sku, quantity, Integer::sum);
    }

    public int quantityOf(String sku) {
        return quantities.getOrDefault(sku, 0);
    }
}
```

If multiple threads call `add` concurrently on the same instance, `HashMap` does not guarantee thread safety. Results can be wrong or internal structures can become corrupted. Depending on requirements, you can use synchronization mechanisms, an appropriate concurrent collection, or a single-owner design that serializes operations.

### 6.2. Across Multiple Processes or Hosts

Separate processes generally do not read the same regular heap directly. However, they can concurrently read and write to an external state source:

- Redis or a key-value store.
- A relational or NoSQL database.
- Shared files or network volumes.
- A distributed cache.
- An object store or a service dedicated to owning state.

These places create shared state at the architectural level. You need to define how updates are coordinated, along with transactions, locking, versioning, consistency, and handling when connections are interrupted.

A message broker typically shares a stream of messages or events between producers and consumers; it is a mechanism for transporting and retaining messages according to broker policy, not implicitly a mutable business data region for every consumer to edit together. When using message passing, each consumer should process messages according to the contract and update only the state it owns.

```mermaid
flowchart LR
    A[API instance A] --> S[(Shared data store)]
    B[Worker instance B] --> S
    C[Background job C] --> S
    S --> D[Shared mutable records]
```

Sharing a single database does not mean every module should have access to every table. Boundaries still need to specify which module owns which data, who is allowed to write, and which contracts allow reading or updating.

## 7. Race Conditions and Lost Updates

A race condition occurs when the outcome depends on the order or timing of interleaved concurrent operations. A common bug is a lost update: two tasks read the same stale value, compute separate results, and write back; one write can overwrite the other's result.

Simulated JavaScript example:

```ts
let balance = 100;

async function debit(amount: number): Promise<void> {
  const observedBalance = balance;
  await simulateNetworkDelay();

  if (observedBalance < amount) {
    throw new Error("Insufficient funds");
  }

  balance = observedBalance - amount;
}
```

If two `debit(70)` operations run nearly concurrently, both can read `100` before either writes its result. Both see sufficient funds and write `30`. The system accepted two debits even though the final balance decreased only once. This is a logic bug caused by a non-atomic read–check–write sequence.

JavaScript executes one callback at a time in a standard event loop, but that does not eliminate race conditions between asynchronous tasks. Two tasks can interleave across an `await`. With multithreading, reads and writes can also execute genuinely in parallel.

### 7.1. How to Protect Updates

The solution must live where the data is owned and match the concurrency scope:

- **Atomic operation:** execute the condition and update in a single atomic operation.
- **Transaction/row lock:** lock the record or data range within a transaction when multi-step invariants must be protected.
- **Optimistic concurrency:** update conditionally based on version; if the version has changed, re-read and handle the conflict.
- **Mutex/lock:** synchronize accesses within the same process when sharing an in-memory object.
- **Single-writer/message queue:** route operations through a single owner that processes them sequentially by business key.

For example, a database can deduct a balance conditionally in a single statement:

```sql
UPDATE account
SET balance = balance - :amount,
    version = version + 1
WHERE account_id = :account_id
  AND balance >= :amount;
```

The application checks the number of updated rows. If zero rows were updated, either the balance was insufficient or the record does not exist; an appropriate response must be determined. This statement illustrates an atomic conditional operation in the database, though a real business workflow may require a transaction spanning multiple records and additional authorization checks.

Do not add locks everywhere by reflex. Locks have overhead, can cause deadlocks, and can reduce throughput. First identify the invariant that must be protected, where it is owned, and the minimum level of synchronization needed.

## 8. Per-Request State Leaking Through a Singleton

A common bug in web servers is storing data for the current request in a field of a shared service.

```ts
class RequestContext {
  currentUserId: string | null = null;
}

const requestContext = new RequestContext();

async function handleRequest(request: Request): Promise<Response> {
  requestContext.currentUserId = request.user.id;
  await loadAccountData();
  return buildResponse(requestContext.currentUserId);
}
```

If two requests run concurrently, the second request can overwrite the first request's `currentUserId` while the first request is waiting on I/O. The subsequent response or query can end up using the wrong identity. This can also become a data isolation vulnerability between users or tenants.

A better solution is to pass context explicitly through the processing flow or use a request-scoped dependency properly managed by the framework:

```ts
type RequestContext = {
  userId: string;
  tenantId: string;
  correlationId: string;
};

async function handleRequest(
  request: Request,
  context: RequestContext,
): Promise<Response> {
  const account = await loadAccountData(context.userId, context.tenantId);
  return buildResponse(account, context.correlationId);
}
```

Per-request dependencies are explicit in the parameters. If using `AsyncLocalStorage`, thread-local storage, or a framework context propagation mechanism, you must understand how context is attached and restored across async callbacks, workers, or message consumers. Never assume a global variable can accurately represent the current request.

## 9. Distinguishing State Scopes

One way to identify risk is to determine how long data needs to live and who is allowed to see it.

| Scope | Examples | Design Questions |
| --- | --- | --- |
| Immutable/shared constant | Currency codes, immutable conversion tables | Is it truly never modified after initialization? |
| Request-scoped | User ID, tenant ID, correlation ID | Is it created separately per request and propagated properly across async flows? |
| Session/user-scoped | Shopping cart, user preferences | Who owns it, when does it expire, and are users isolated? |
| Process-scoped | Connection pool, local cache | Is it thread-safe, bounded in size, and governed by a refresh policy? |
| Shared durable state | Balance, inventory, orders in a database | Who is the owner, and what are the transaction and concurrency controls? |
| Derived/cache state | Recomputable calculation results | How is stale cache handled, and where is the authoritative data source? |

A piece of data may have multiple copies across multiple scopes. For example, the authoritative balance lives in the database while a process-local cache keeps a copy for fast reads. In that case, there must be a refresh or invalidation rule and a clear definition of which copy is the authoritative source.

## 10. Distinguishing Configuration Sharing from Business State Sharing

Not all shared objects carry the same level of risk. Configuration, once loaded, can be converted into an immutable object and safely shared. A connection pool is designed to be shared across many requests via a controlled API. Conversely, an object holding a shopping cart or the current user should not be shared outside its appropriate scope.

| Data Kind | Typically Appropriate Sharing Approach | What Must Be Controlled |
| --- | --- | --- |
| Loaded configuration | An immutable object for the application lifetime | Is reload atomic, and can callers mutate it? |
| Connection pool | Dedicated singleton/process-scoped service | Thread safety, connection limits, shutdown |
| Cache | Cache service with clear API and policies | Eviction, TTL, stale data, key isolation, concurrent fill |
| Request context | Request-scoped object or explicit parameter | No leakage to other requests |
| Authoritative business state | Module/service owning the state and update API | Transactions, authorization, audit, consistency |

A shared connection pool is an example of acceptable internal state if the library guarantees thread safety and callers cannot directly access a connection currently used by another request. Having stateless singletons or resource managers does not mean all application data should be placed in singletons.

## 11. How to Reduce Dependence on Shared Mutable State

### 11.1. Clarify Ownership

Choose one module or service as the owner of the data and its associated invariants. Other modules request behavior through an API or receive a published copy or read model, rather than mutating internal structures directly.

For example, `InventoryService.reserve(sku, quantity)` can own the reservation rules. Callers do not directly increment or decrement `inventoryMap[sku]`. The module owning the data is responsible for checking stock, preventing conflicting updates, and emitting results according to the contract.

### 11.2. Pass Dependencies Explicitly

Replace global variables with parameters or constructor injection. Dependencies appear in signatures, are easy to replace with fakes, and have clear scopes.

```ts
interface Clock {
  now(): Date;
}

class ExpirationPolicy {
  constructor(private readonly clock: Clock) {}

  isExpired(expiresAt: Date): boolean {
    return this.clock.now() >= expiresAt;
  }
}
```

`ExpirationPolicy` does not read a global clock. Tests can supply a fake clock with a fixed time. This is an example of dependency inversion and injection while also reducing hidden dependencies.

### 11.3. Prefer Immutable Data When Possible

If multiple components only need to read the same data, provide an immutable value or snapshot rather than a mutable reference. One component cannot mutate data another component relies on if the object is truly immutable or only read access is exposed.

In TypeScript, `Readonly<T>` and `ReadonlyArray<T>` enforce constraints at the type level, but they do not automatically freeze objects at runtime. If runtime protection is needed, create an immutable copy, use appropriate data structures, or use `Object.freeze` while understanding that shallow freezing does not freeze an entire nested object graph.

### 11.4. Narrow Scope and Lifetime

Place data in the shortest scope that satisfies requirements. Temporary request state should be created per request; user data should be keyed by user/tenant; state shared across processes needs a store with a contract and consistency mechanism.

### 11.5. Communicate via Messages or Atomic Operations

When multiple components need to coordinate, a single owner can process commands, or emit events after changes have committed. Message passing reduces the need for multiple modules to access a single mutable object directly. However, a message broker does not automatically ensure business correctness; rules for duplicates, ordering, idempotency, and eventual consistency are still needed.

## 12. Refactoring a Global Variable into an Explicit Dependency

Suppose an invoice creation function reads a global `currentUserId`. First, determine whether that data truly belongs to the request or user. Then, move it into the use case's input:

```ts
type CreateInvoiceCommand = {
  orderId: string;
  actorId: string;
};

class InvoiceApplicationService {
  constructor(private readonly invoices: InvoiceRepository) {}

  async create(command: CreateInvoiceCommand): Promise<Invoice> {
    const invoice = Invoice.create(command.orderId, command.actorId);
    await this.invoices.save(invoice);
    return invoice;
  }
}
```

The controller or message handler obtains the actor from a trusted authentication source and passes it into the command. The use case does not read global state on its own. This clarifies who the actor is and lets tests supply a specific actor.

Do not trust an `actorId` sent arbitrarily by a client if that identity must be authenticated. Explicit passing clarifies data flow, while the adapter remains responsible for verifying identity and permissions before calling the use case.

## 13. When Is a Stateful Singleton a Reasonable Choice?

Stateful singletons do not always need to be eliminated. Some components are responsible for managing resources or shared state by design:

- Connection pools managing a set of database connections.
- Cache managers controlling TTL, eviction, and cache synchronization.
- Metrics registries collecting process-scoped counters and histograms.
- Feature flag clients holding a configuration snapshot updated in a controlled way.

To accept a stateful singleton, determine:

1. **Instance scope:** one instance per container, process, or cluster? How many replicas exist when scaling?
2. **State kind:** is the state mutable, and does it hold per-user or per-request data?
3. **Ownership:** which methods are allowed to mutate state, and which invariants must be preserved?
4. **Concurrency:** is the implementation thread-safe or safe under async interleaving?
5. **Capacity and lifetime:** how is state evicted, expired, or reloaded?
6. **Testability:** can it be reset, replaced, or instantiated in isolation in tests?
7. **Scalability:** do multiple instances need synchronization through an external store?

If a singleton service holds per-request state, separate that state into request scope or pass it via parameters. If a singleton manages a cache, encapsulate the cache behind a clear API and do not let every module manipulate the internal map directly.

## 14. Testing and Observing Shared State

Shared state needs to be tested both for isolated behavior and for interactions among multiple callers.

### 14.1. Unit Tests with Independent Instances

Each test should create a new instance or reset state through a dedicated API if the object is stateful. Tests must not depend on execution order. One test creating data must not cause a subsequent test to fail just because they share a singleton or module cache.

### 14.2. Concurrency Testing

Test multiple operations updating the same state concurrently to catch lost updates, race conditions, and invariant violations. For example, run two commands reserving the same inventory unit; only one may succeed if the rule prohibits overselling stock.

Tests should cover key interleavings, timeouts, retries, and mid-flight failures. For databases, verify transaction and isolation behavior in an appropriate integration environment.

### 14.3. Request and Tenant Isolation Testing

Send multiple concurrent requests with different users/tenants and verify that data does not leak across them. Specifically check paths across `await`, callbacks, background jobs, and message consumers. A global context variable might pass sequential tests yet fail under real load.

### 14.4. Operational Observability

Track cache hit/miss rates, cache size, lock contention counts, transaction conflicts, retries, deadlocks, and version mismatch errors. Logs should include correlation IDs and appropriate tenant/user context without recording secrets or unnecessary personal data.

## 15. Common Mistakes

**Treating singletons as always bad:** stateless singletons or resource managers with safe contracts can be appropriate. Evaluate mutable state, scope, concurrency, and ownership.

**Assuming a singleton is unique cluster-wide:** each process can have its own instance. Do not use an in-memory singleton as a substitute for a distributed state store.

**Putting everything into a service locator/global container:** hiding the container behind a global API still creates hidden dependencies and obscures scopes. Constructor injection makes needs explicit.

**Sharing mutable references for convenience:** multiple modules mutating the same object scatter invariants. Provide an API with controlled access or immutable snapshots.

**Adding locks without identifying invariants:** locking at the wrong scope may fail to prevent bugs or cause deadlocks. Identify the read–check–write sequence that must be atomic and choose the right mechanism.

**Using a cache as the authoritative data source:** caches can be stale, evicted, or inconsistent across instances. Identify the authoritative source and invalidation policy.

**Storing the current user in a singleton:** per-request data can be overwritten by another request. Use request scope or pass context explicitly.

**Testing only sequentially:** concurrency bugs, races, and data leaks often do not surface when testing functions individually. Test concurrency and isolation at critical boundaries.

## 16. Identification and Assessment Checklist

When reviewing a module, ask yourself:

- Are there global variables, static mutable fields, or module-level objects written from multiple places?
- Are there any singletons holding mutable data? What is the instance scope?
- Does the state belong to a request, user, tenant, process, or the whole system?
- Do any components read and mutate the same data without going through an owner or clear API?
- Is the data immutable, or can read-only snapshots be provided?
- Do read–check–write operations require transactions, atomic operations, or locks?
- When scaling to multiple processes, do copies of the state remain consistent?
- Does the cache have a clear authoritative source, TTL, and invalidation policy?
- Do tests depend on execution order or leftover state from previous tests?
- Could concurrent requests mix up user or tenant context?
- Can global dependencies be replaced with constructor/parameter injection and fakes in tests?

## 17. Conclusion

Global variables, stateful singletons, and shared memory are places to inspect when looking for hidden dependencies. They can allow multiple components to observe or mutate data without making collaboration relationships visible in the API. The risk depends on mutability, scope, lifetime, number of callers, and synchronization approach.

Loosely coupled design requires clearly identifying the data owner, restricting access rights, passing dependencies explicitly, preferring immutable state where appropriate, and protecting concurrent updates with mechanisms suited to the storage scope. When shared state has a clear contract and lifetime, modules can collaborate without knowing every internal detail or relying on implicit execution order.
