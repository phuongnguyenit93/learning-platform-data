# Coupling Through Global Data and Shared Resources

In a system, multiple components often need to read or update the same state: current user information, inventory, configuration, order data, a cache, or a shared file. Sharing data can be convenient, but if components directly access the same data region or depend together on how a resource is organized, a change in one place easily spreads to many others.

This lesson focuses on two common situations:

- **Coupling through global data (common coupling):** multiple components read or modify a globally scoped data region, such as global variables, stateful singletons, or shared in-memory objects.
- **Coupling through shared resources:** multiple components depend on an external resource such as a database, table, file, cache, queue, or protocol. Depending on how they depend on it, this case can exhibit characteristics of common coupling or external coupling.

The goal is not to eliminate all forms of sharing. The goal is to clarify who owns the state, who is allowed to modify it, and what stable contracts components use to collaborate.

## 1. Identifying the Two Coupling Forms

### 1.1. Global Data and Common Coupling

Data is considered global when multiple components can access it without receiving it as an explicit dependency. For example:

- A module-scoped variable exported for many modules to import.
- A singleton storing mutable state across the application lifecycle.
- An `AppState` or `GlobalContext` object containing many kinds of business data.
- A static variable used as a shared data store.

When components share a dependency on the internal structure of that data region, they have **common coupling**. Simply renaming a field, changing a data type, altering an update rule, or changing initialization timing can force many components to change accordingly.

For example, an ordering module and a reporting module both read `globalState.orders` directly. The ordering module writes orders in a particular structure; the reporting module assumes that structure always exists and has certain fields. The relationship between the two modules is not expressed through a business API but hidden in how they share the same variable.

### 1.2. Shared Resources

Shared resources can live outside the application process or be accessed concurrently by multiple processes:

- Multiple services reading and writing directly to the same tables in a database.
- Multiple components writing to the same file or relying on the same file format.
- Multiple services sharing a cache and informally agreeing on key naming rules, expirations, and invalidation strategies.
- Multiple components sending and receiving messages through the same queue or relying on the same message structure.

Sharing a database or message broker does not automatically create a bad design. Risk increases when components depend directly on internal resource details, update the same data without clear ownership rules, or make implicit assumptions about operation order and timing.

For example, the Order service and the Inventory service both update the `products` table. The Order service subtracts `stock_quantity` itself; the Inventory service also subtracts that field when handling reservation requests. Both are enforcing stock rules and can overwrite each other's results.

### 1.3. Distinguishing from Other Coupling Types

| Coupling Type | What Components Depend On | Example |
|---|---|---|
| Data coupling | Required data passed via parameters or explicit contracts | A function receives `orderId` and `quantity` |
| Control coupling | Flags or control codes deciding internal execution branches in another component | Calling a function with `mode = 3` to select a processing branch |
| Common coupling | A shared data area accessible by multiple components | Multiple modules modifying `globalState` |
| External coupling | An external format, protocol, or convention followed by multiple components | Multiple services depending on a CSV structure or message schema |

One situation can carry multiple characteristics at the same time. For instance, multiple services modifying the same database table is sharing state; if they also depend directly on column names and table layout, they are also depending on an external data contract. What needs evaluation is the actual level of coupling and the scope of change it causes.

## 2. Example: Global State Exposing Internal Details

Suppose a retail application uses a global object to store the current user and inventory:

```ts
// global-state.ts
export const globalState = {
  currentUserId: "",
  stockBySku: new Map<string, number>(),
};
```

The ordering module accesses this object directly:

```ts
// place-order.ts
import { globalState } from "./global-state";

export function placeOrder(sku: string, quantity: number) {
  if (!globalState.currentUserId) {
    throw new Error("User is not signed in");
  }

  const available = globalState.stockBySku.get(sku) ?? 0;
  if (available < quantity) {
    throw new Error("Insufficient stock");
  }

  globalState.stockBySku.set(sku, available - quantity);

  return {
    userId: globalState.currentUserId,
    sku,
    quantity,
  };
}
```

The snippet is short, yet the ordering module depends on several details:

1. The application stores the current user in `globalState.currentUserId`.
2. Inventory is represented as `Map<string, number>`.
3. The rule for decrementing stock is executed right inside the ordering logic.
4. State is already initialized and accessible at the moment the function runs.

If user state is later managed per session, inventory moves to a database, or the application processes multiple requests concurrently, the ordering module has to know about those changes. A change in storage can require changes across every place accessing it directly.

Stateful global data also makes test results depend on execution order. One test modifying `stockBySku` can cause the next test to fail if state is not restored. In a concurrent environment, separate read-then-write operations can also cause lost updates: two requests read the same stock count, compute on the stale value, and write back their results, leaving one reservation unreflected.

## 3. Why Shared Resources Spread Changes Widely

### 3.1. Dependency on Storage Structure

When multiple components write their own SQL queries against the same tables, the database schema becomes an implicit contract between them. Renaming a column, splitting a table, or changing the meaning of a field can break multiple services.

Similarly, when multiple components construct and read cache keys such as `product:{id}:stock`, changing the key naming convention or TTL requires all involved parties to change in lockstep.

### 3.2. Update Contention

If multiple components modify the same data, you must determine:

- Which component is responsible for maintaining business rules?
- Which operations must be atomic?
- What happens when two requests update concurrently?
- How long can stale data be read?
- Who handles partial failures or retries?

Failing to answer these questions clearly easily leads to inconsistent data, mutual overwrites, or bugs that only appear under high load.

### 3.3. Lifecycle and Ordering Dependencies

A component might assume a cache is already populated, a configuration file already exists, a connection is open, or another service has already written data beforehand. This is a form of temporal dependency: startup order and call order become part of the contract even though they are not explicitly declared.

### 3.4. Difficulty Testing in Isolation

A module that reads global variables or connects directly to real resources is often hard to test in isolation. Tests may need to boot the entire application, rely on environment data, or clean up state after every run. When multiple tests share a mutable resource, they also risk interfering with one another.

## 4. How to Reduce Coupling While Sharing Resources Appropriately

### 4.1. Encapsulate State Behind an Ownership Boundary

Choose one component responsible for maintaining the data and its associated rules. Other components request operations through an API rather than accessing internal structures.

For example, instead of letting every module mutate `stockBySku`, only the inventory management component exposes operations such as `reserveStock`, `releaseStock`, and `getAvailableStock`. The owning component can change its storage mechanism without forcing callers to know those details.

Encapsulation is meaningful when it protects business invariants. Merely moving global variables into a class while still providing getters and setters for every field does not create a real ownership boundary.

### 4.2. Use Dependency Inversion and Small Contracts

Business modules should depend on an abstraction describing what they need, rather than depending directly on a specific database, singleton, or infrastructure library.

For example:

```ts
export interface Inventory {
  reserve(input: {
    sku: string;
    quantity: number;
  }): Promise<void>;
}

export interface OrderRepository {
  save(order: {
    userId: string;
    sku: string;
    quantity: number;
  }): Promise<void>;
}

export class PlaceOrder {
  constructor(
    private readonly inventory: Inventory,
    private readonly orders: OrderRepository,
  ) {}

  async execute(input: {
    userId: string;
    sku: string;
    quantity: number;
  }): Promise<void> {
    await this.inventory.reserve({
      sku: input.sku,
      quantity: input.quantity,
    });

    await this.orders.save(input);
  }
}
```

`PlaceOrder` knows only the `Inventory` and `OrderRepository` contracts. It does not know whether stock lives in a `Map`, a SQL table, or a remote service. User information is also passed explicitly in the input instead of being read from a global variable.

Adapters implementing the contracts can share a connection pool or infrastructure client:

```ts
const placeOrder = new PlaceOrder(
  new SqlInventory(databasePool),
  new SqlOrderRepository(databasePool),
);
```

The key point is that the dependency assembly site decides how resources are created and shared. The business module does not look up a global singleton or implicitly create connections itself. Sharing `databasePool` can still be reasonable because its lifecycle is centrally managed and data-access details remain inside the adapters.

The example above illustrates dependency direction; the two calls `reserve` and `save` do not automatically form an atomic transaction. If both operations share one database, they can be placed in the same transaction through a unit-of-work abstraction. If they belong to independent services or resources, an appropriate consistency workflow is needed, such as a saga with a compensating action to release reserved stock when saving the order fails, combined with idempotency on retries. A local transaction cannot guarantee atomicity across multiple services by itself.

### 4.3. Define Resource Ownership

For databases, caches, files, or queues, agree on a single place responsible for write rules and lifecycle. Common approaches include:

- A service owns the business data and provides an API for other services.
- A repository or adapter hides queries and schemas from the business layer.
- A dedicated component reads/writes files and validates formats.
- An adapter manages cache keys, expirations, and invalidation rules.
- A publisher/consumer owns the message contract and schema versioning.

If multiple services must access the same database due to operational requirements, restrict which parts of the schema each service is allowed to write to. Shared read access may be acceptable in some architectures; overlapping write access to the same business data must be designed carefully.

### 4.4. Clarify Concurrency and Consistency Rules

Encapsulation and abstractions do not automatically resolve update contention. Resources with concurrent writes need mechanisms matching business requirements, such as:

- Transactions to group changes that must succeed or fail together.
- Atomic updates or appropriate locks when multiple requests modify the same record.
- Optimistic locking with data versions to detect updates based on stale data.
- Idempotency keys so retried operations do not produce duplicate effects.
- Clear cache expiration and invalidation rules.
- Versioned schemas and compatibility procedures when messages or files change.

Avoid adding complex mechanisms mechanically. Choose based on the invariants to protect, concurrency level, and consistency requirements of the system.

### 4.5. Share Immutable Data Whenever Possible

Read-only configuration data, validated and unchanged over an appropriate lifecycle, generally carries lower risk than state mutable by multiple components. If data needs to be shared, prefer immutable snapshots or read-only copies via an API. For mutable data, expose explicit business operations rather than allowing arbitrary updates everywhere.

## 5. Testing at Collaboration Boundaries

A good boundary lets you test module behavior without booting the entire infrastructure.

### 5.1. Unit Tests with Fake Dependencies

You can replace `Inventory` with a small fake to test the ordering module:

```ts
const calls: Array<{ sku: string; quantity: number }> = [];

const fakeInventory: Inventory = {
  async reserve(input) {
    calls.push(input);
  },
};

const savedOrders: Array<{
  userId: string;
  sku: string;
  quantity: number;
}> = [];

const fakeOrders: OrderRepository = {
  async save(order) {
    savedOrders.push(order);
  },
};

const useCase = new PlaceOrder(fakeInventory, fakeOrders);

await useCase.execute({
  userId: "user-17",
  sku: "BOOK-01",
  quantity: 2,
});

if (calls.length !== 1 || savedOrders.length !== 1) {
  throw new Error("Unexpected order workflow");
}
```

This test verifies that the business flow calls the right collaborators. It does not prove that SQL queries or transactions work properly; that is the responsibility of adapter and integration tests.

### 5.2. Contract Tests and Integration Tests

- **Contract tests:** verify that an adapter complies with the contract expected by the business module, e.g., `reserve` rejects when stock is insufficient.
- **Integration tests:** run against a real database, cache, or broker (typically in a test environment) to verify queries, transactions, schemas, and connection configuration.
- **Concurrency tests:** when the business logic has competing writes, verify that concurrent requests do not violate invariants such as non-negative stock.
- **Compatibility tests:** when changing schemas or message formats, verify that consumers can still process data according to the promised version.

Fakes enable fast, isolated testing; integration tests confirm that adapters work with real resources. Both test types complement each other.

## 6. Workflow for Refactoring a Shared Data Area

When encountering a global variable or resource accessed by multiple modules, you can follow this sequence:

1. **Find all consumers:** identify which modules read, which write, which data is business state, and what lifecycle assumptions exist.
2. **Determine the owner:** select the component responsible for protecting invariants and deciding valid operations.
3. **Define a minimal contract:** describe the operations callers actually need. Avoid exposing the entire data structure or infrastructure methods.
4. **Move access into an adapter:** consolidate resource read/write logic into a component with clear responsibility.
5. **Inject dependencies:** create adapters at the composition root and pass abstractions into the business module.
6. **Migrate callers incrementally:** replace direct access with contract calls; remove the old access path once no consumers remain.
7. **Add boundary tests:** test behavior with fakes, then verify adapters against real resources and test concurrency scenarios if needed.

A dependency diagram after separating boundaries might look like this:

```mermaid
flowchart TD
    A[Composition root] --> B[PlaceOrder]
    A --> C[SqlInventory adapter]
    A --> D[SqlOrderRepository adapter]
    B -->|Inventory contract| C
    B -->|OrderRepository contract| D
    C --> E[(Database)]
    D --> E
```

The business module depends only on contracts. Adapters are responsible for communicating with concrete resources. The composition root is responsible for instantiating and wiring the components together.

## 7. When Is Sharing Reasonable?

Sharing does not always need to be eliminated. Some common reasonable cases include:

- Immutable configuration loaded once and provided as read-only.
- Loggers, metrics clients, or connection pools with stable APIs and clearly managed lifecycles.
- Multiple components reading the same data source while update permissions and business rules are controlled.
- A resource shared due to operational constraints, where access is encapsulated behind an adapter or owning service.

Assess risk using these questions: is the data mutable, who has write permission, is the storage structure exposed externally, do changes require simultaneous deployment of multiple components, and can tests substitute a fake dependency for the real resource?

If state is mutable, multiple places can modify it, and there is no clear ownership contract, coupling will typically grow rapidly as the system evolves.

## 8. Design Self-Check

Before accepting a shared data area or shared resource, verify:

- [ ] Have I identified the component that owns the data and its invariants?
- [ ] Do consumers directly access internal structures, global variables, or storage schemas?
- [ ] Are important dependencies passed explicitly through constructors or parameters?
- [ ] Does the contract describe required business operations rather than exposing infrastructure details?
- [ ] Are concurrent write, retry, transaction, and caching rules clear where required by the business?
- [ ] Can I test the module with fakes without starting the entire system?
- [ ] Are there integration or contract tests for adapters and real resources?

**Conclusion:** Global data and shared resources become sources of tight coupling when multiple components depend on the same mutable state, storage structure, or implicit access rules. Encapsulation protects ownership and invariants; Dependency Inversion and dependency injection clarify collaboration contracts; boundary tests verify each part independently. As a result, changing how a resource is implemented is less likely to cause ripple effects on the remaining components.
