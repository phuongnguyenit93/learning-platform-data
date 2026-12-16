# Drawing Dependency Graphs From Imports, Calls, and Data Access

## Lesson Objectives

In Loose Coupling design, to reduce cascading impacts when changing a component, you first need to know which components depend on it. Dependency graphs turn relationships scattered across source code and data into a model that can be observed, discussed, and used for impact analysis.

After this lesson, you will be able to:

- Identify nodes and edges of a dependency graph at the module, component, or service level.
- Gather edges from three sources of evidence: `import` statements, calls, and data access.
- Distinguish source-code dependencies from runtime collaboration relationships.
- Trace components that may be affected when a module, contract, or data structure changes.
- Inspect the graph to find dependency concentration points, indirect dependency paths, and cycles.

## 1. What Does a Dependency Graph Represent?

A dependency graph is a model consisting of **nodes** and **directed edges**:

- **Node:** a unit in the system, such as a package, module, class, service, database, table, message topic, or external API.
- **Edge:** a relationship indicating that one node needs to know, call, or use another node.

In this lesson, we standardize the edge direction convention as follows:

> **A → B means A depends on B.**

For example, if `CheckoutService` calls `OrderRepository`, we draw `CheckoutService → OrderRepository`. If `ReportingService` reads the `orders` table, we draw `ReportingService → orders`. Maintaining a single consistent convention keeps reverse impact tracing from getting inverted.

The graph should distinguish edge types. Two modules might import each other's types, call each other, or access the same table. If you only draw an unlabeled line, readers will not know which relationship is being described. A practical graph is usually a **typed directed graph**; the same pair of nodes can have multiple edges backed by different evidence.

| Edge type | Meaning | Example |
|---|---|---|
| `import` | A references a package, module, type, or API exported by B. | `CheckoutService` imports `OrderRepository`. |
| `call` | A invokes a function, method, or API of B. | `CheckoutService.checkout()` calls `OrderRepository.save()`. |
| `read` | A reads data provided or owned by B. | `ReportingService` reads the `orders` table. |
| `write` | A writes or updates data in B. | `MySqlOrderRepository` writes to the `orders` table. |
| `publish` / `consume` | A publishes messages and B receives messages via a shared channel. | `OrderService` publishes `order.created`; `AnalyticsWorker` consumes that topic. |
| `implements` | An adapter provides an implementation for contract B. | `MySqlOrderRepository` implements `OrderRepository`. |
| `runtime-wiring` | Runtime configuration connects an abstraction to a concrete object. | Composition root passes `MySqlOrderRepository` into `CheckoutService`. |

Not all edge types carry the same meaning. `import` typically reflects source-code dependencies; `call` may be a direct call or a call resolved at runtime; `read` and `write` reveal data dependencies. Labeling edges separately enables more accurate analysis.

### Choosing Node Granularity

Pick a level matching the question under investigation:

- **Package/module level:** suitable for viewing architectural boundaries and dependencies between major areas.
- **Class/component level:** suitable for finding components with many callers or knowing too many details.
- **Function/method level:** suitable when needing to trace a specific call flow.
- **Data level:** use separate nodes for tables, schemas, files, caches, topics, or data APIs used by multiple components.

Do not mix levels arbitrarily. If a diagram contains packages, methods, databases, and fields without grouping, it quickly becomes unreadable. You can start with a module diagram and then expand specific high-dependency areas separately.

## 2. First Evidence Source: Imports

`import`, `using`, `require`, or equivalent dependency declarations show which components a module references in source code.

Example:

```typescript
// checkout-service.ts
import type { OrderRepository } from "../ports/order-repository";
import { Order } from "../domain/order";
```

From this snippet, we record:

- `checkout-service` → `order-repository` with edge type `import`.
- `checkout-service` → `order` with edge type `import`.

This is evidence of a source-code-level dependency. It does not prove every function in the module calls the imported types. A module may import a type solely to declare a signature, or import a utility used only in a rarely executed branch.

When reviewing imports, pay attention to:

- **Direct imports:** module A explicitly names module B.
- **Re-exports or barrel files:** A imports from a shared entry point, while the actual type or function may originate from a deeper module. Record both the direct import point and the owning source if tracing requires it.
- **Type-only imports:** some languages or compilers strip type imports from runtime code. They still express compile-time/contract dependencies, though not necessarily runtime dependencies.
- **Dynamic imports or plugins:** modules loaded by name or configuration may not appear in static import lists.
- **Third-party library imports:** record the library and version when it forms a significant part of a technical boundary.

An import list can be generated by static analysis tools, but results must be read in context. Having an import does not prove two components call each other directly; conversely, having no import does not guarantee there is no dependency.

## 3. Second Evidence Source: Calls

Calls show that one component asks another component to perform behavior. Record edges from caller to callee using the A → B convention.

Example:

```typescript
class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
```

We have the edge `CheckoutService` → `OrderRepository` with type `call`. If the graph already has an `import` edge between the two nodes, keep both forms of evidence or merge the display while preserving edge type metadata.

### Distinguishing Static Calls from Runtime Calls

Direct calls are usually easy to find, such as `repository.save(order)`. However, in object-oriented or framework-driven systems, the execution target may be decided at runtime:

- An interface-typed variable assigned a concrete class by a DI container.
- A method overridden in a subclass (dynamic dispatch).
- Callbacks, handlers, or listeners registered and invoked later.
- Frameworks invoking lifecycle hooks or functions marked with annotations.
- One service calling another over HTTP, RPC, or a message broker.

Therefore, record two separate relationships when needed:

1. **Contract dependency:** `CheckoutService` → `OrderRepository`.
2. **Runtime execution target:** `CheckoutService` → `MySqlOrderRepository` via DI configuration.

The two edges answer different questions. The first shows which capability the business logic needs; the second shows which component currently provides that capability in the running application. When swapping adapters, the runtime-wiring edge can change while the contract used by business logic remains intact.

For network calls, represent the target service or API as a separate node. For example, `OrderService` → `Payment API` with type `call` or `remote-call`. Do not draw request/response as two mutually dependent modules if only one side initiates the call; edge direction still runs from dependent to provider.

## 4. Third Evidence Source: Data Access

Many dependencies cannot be fully seen through imports or calls. Two modules might never call each other directly yet depend on the same table, schema, file, cache, or message topic.

Example:

```typescript
// reporting-service.ts
async function monthlySales(db: DatabaseClient) {
  return db.query("SELECT month, total FROM orders_summary");
}
```

`ReportingService` depends on the structure and semantics of `orders_summary` data. If the schema renames a column or changes how `total` is calculated, the service can break even though no business module calls it directly.

Create separate data nodes and record edges by action:

- `ReportingService` → `orders_summary` (`read`).
- `OrderSummaryJob` → `orders_summary` (`write`).

Data sources to inspect include:

- Database tables, views, schemas, and stored procedures.
- ORM entities, repository queries, query builders, and raw SQL.
- Shared files, object storage, and exchange file formats.
- Cache keys, value structures, and expiration rules.
- Message topics, event schemas, and queues.
- Global variables, singletons, or shared mutable state areas.
- APIs returning data whose structure or semantics multiple components rely on.

### Distinguishing Reading, Writing, and Data Ownership

Record `read` and `write` separately because change risks differ. A read-only component can still be affected by column renames, type changes, or field meaning changes. A writing component can affect every reader of that data if it alters formatting or write rules.

When the owning component is known, you can add `owns` or `publishes-contract` relationships. For example, `OrderService` owns order update rules and publishes an order read API; `ReportingService` consumes the published data. If `ReportingService` directly accesses `OrderService`'s internal table, show the direct edge to the table and note the boundary-crossing ownership violation.

Not all shared access is wrong. A shared data store can be a deliberate architectural choice. What is needed is to represent schema dependencies, read/write permissions, synchronization rules, and change responsibilities so blast radius can be assessed.

## 5. Process for Building a Graph From Source Code and Data

Build the graph around a business flow or a planned change. The following process helps avoid collecting excessive unrelated relationships.

### Step 1: Define the Question and Scope

Pick a concrete question, for example:

- If the order persistence contract changes, which modules must be reviewed?
- If the `orders` table schema changes, which components read or write that table?
- If changing payment providers, which calls go through the payment adapter?

Choose a starting point and a scope small enough to verify. Document the systems, directories, services, or business flows under investigation.

### Step 2: List Nodes and Boundaries

Create a list of relevant modules, classes, services, and data resources. Name nodes after identifiers found in source code or configuration. If two different names refer to the same component, record aliases to avoid counting it as two nodes.

At this step, identify ownership boundaries: which modules manage business logic, which provide infrastructure, which data belongs to which service, and which external systems are called.

### Step 3: Collect Import Edges

Find imports and dependency declarations from each module in scope. For each result, record the source module, target module, dependency kind (runtime vs type-only if known), and evidence location such as file and line number.

If imports pass through barrel files or intermediate packages, trace back to the defining source when necessary to understand boundaries accurately.

### Step 4: Collect Call Edges

Trace key methods from the entry point of the business flow. Record the caller, callee, and how the target is resolved:

- direct call to a concrete function/class;
- call through an interface or abstraction;
- call to an implementation supplied by DI;
- call via events, callbacks, frameworks, or network.

If the runtime target cannot be determined with certainty, record the edge to the abstraction and mark the concrete target as unverified. Do not guess implementations solely from interface names.

### Step 5: Collect Data Access Edges

Locate SQL queries, ORM mappings, repository methods, cache keys, file operations, and message schemas. Specify the resource, readers/writers, and corresponding operations. For critical data, inspect schemas or data contracts to verify exact field names and meanings.

### Step 6: Consolidate and Attach Evidence Sources

Each edge should have at least:

| Attribute | Content to record |
|---|---|
| `source` | Dependent component. |
| `target` | Component or resource depended upon. |
| `kind` | `import`, `call`, `read`, `write`, `consume`, `publish`, `implements`, or another appropriate type. |
| `evidence` | File/line number, configuration, query, schema, trace, or contract documentation. |
| `confidence` | Verified, inferred from static code, or needs runtime check. |
| `scope` | Applicable scope or environment, if the relationship exists only under one configuration. |

Attaching evidence lets others verify why an edge exists. It also distinguishes active relationships from ones inferred solely from code or rarely used configurations.

### Step 7: Draw, Review, and Verify

Draw the collected nodes and edges. Check edge directions against the A → B convention, look for duplicate edges, unusual orphan nodes, and unsupported relationships. Then cross-check the diagram against runtime flows, deployment configurations, or traces in an appropriate environment.

A graph is a scoped, point-in-time model. Record the source code version, environment, and collection timestamp so readers know its limits.

## 6. Consolidated Example: Order Checkout Flow

Suppose an application has these components:

- `CheckoutController` receives payment requests.
- `CheckoutService` orchestrates business logic.
- `OrderRepository` is the order persistence contract.
- `MySqlOrderRepository` implements the contract using MySQL.
- `ReportingService` reads the orders summary table.
- `orders` is the table storing order data.

Abbreviated code:

```typescript
// checkout-service.ts
import type { OrderRepository } from "../ports/order-repository";

export class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}

// mysql-order-repository.ts
import { pool } from "./database-pool";

export class MySqlOrderRepository implements OrderRepository {
  async save(order: Order): Promise<void> {
    await pool.query("INSERT INTO orders (id, total) VALUES (?, ?)", [
      order.id,
      order.total,
    ]);
  }
}

// reporting-service.ts
export async function orderTotals(db: DatabaseClient) {
  return db.query("SELECT total FROM orders");
}
```

From imports and calls, we see `CheckoutService` depends on the `OrderRepository` contract and calls `save`. The MySQL adapter implements the contract, uses the database client, and writes to the `orders` table. `ReportingService` directly reads the same table.

```mermaid
flowchart LR
    C[CheckoutController] -->|call| S[CheckoutService]
    S -->|import / call| P[OrderRepository port]
    A[MySqlOrderRepository] -->|implements| P
    S -.->|runtime wiring / dispatch| A
    A -->|import / call| D[Database client]
    A -->|write| T[(orders table)]
    R[ReportingService] -->|read| T
```

All arrows follow the convention **source node depends on target node**. The dashed line indicates the implementation target is wired at runtime; it does not mean `CheckoutService` directly imports the MySQL class.

A sample edge table:

| Source | Target | Edge type | Evidence |
|---|---|---|---|
| `CheckoutController` | `CheckoutService` | `call` | Handler calls `checkout()`. |
| `CheckoutService` | `OrderRepository` | `import`, `call` | Imports type and calls `save()`. |
| `MySqlOrderRepository` | `OrderRepository` | `implements` | Declares contract implementation. |
| `CheckoutService` | `MySqlOrderRepository` | `runtime-wiring` | Composition root passes adapter into constructor. |
| `MySqlOrderRepository` | `DatabaseClient` | `import`, `call` | Imports pool and calls `query()`. |
| `MySqlOrderRepository` | `orders` | `write` | `INSERT` statement. |
| `ReportingService` | `orders` | `read` | `SELECT` statement. |

If the `orders` schema changes, the graph points out at least two components to inspect: the writing adapter and the reading reporting service. Looking only at imports or call graphs among business modules would miss this shared data relationship.

The example also raises an architectural question: should `ReportingService` read an internal table directly, or use a published read model/API? The graph does not decide the answer on its own; it provides evidence for the team to evaluate schema coupling and data ownership.

## 7. Using the Graph to Trace Change Impact

With the convention A → B meaning A depends on B, when B changes we must find nodes with edges pointing **into B**. Those are direct dependents. Continue tracing backward from those nodes to find indirect dependents.

For example, if `OrderRepository` changes its contract:

1. Find nodes with `import`, `call`, or `implements` edges pointing to `OrderRepository`.
2. Check contract implementers, callers, and tests using the contract.
3. Continue checking which components depend on the newly found nodes.
4. Highlight edges directly tied to the changed part of the contract; do not assume every edge is affected equally.

If the `orders` table changes, find `read` and `write` edges pointing to the `orders` node. That set shows data consumers or updaters that need evaluation. Then trace modules depending on them to understand the propagation scope.

### Useful Indicators

Under the chosen edge convention:

- **Fan-in / number of direct dependents:** number of edges entering a node. High fan-in nodes usually have many callers; changing their contracts may require broad coordination.
- **Fan-out / number of direct dependencies:** number of edges leaving a node. High fan-out nodes must coordinate with many components and can be hard to test in isolation.
- **Transitive dependencies:** relationships through one or more intermediate nodes. A change can propagate to callers that do not directly invoke the original component.
- **Cycles:** a group of nodes with dependency paths returning to the starting node. Cycles make module separation, testing, and independent change difficult.
- **Shared data hotspots:** tables, schemas, caches, or topics with many read/write edges. These can be places where data changes cause wide impact even if services never call each other directly.

High fan-in is not automatically a flaw. A stable, well-documented, well-tested contract can be safely used by many components. Similarly, high fan-out sometimes accurately reflects an orchestration role. Consider edge types, stability, behavioral criticality, and testability before drawing conclusions.

### Finding Dependency Cycles

For example, `OrderService → CustomerService → PricingService → OrderService` shows three modules in a circular dependency. A contract change in one module may force the entire group to be reviewed simultaneously. When encountering a cycle:

1. Identify which responsibilities are mixed or calling back into each other.
2. Find a smaller contract needed by both sides.
3. Consider separating business policy from infrastructure details or routing events across a clear boundary.
4. Refactor only when there is concrete benefit; do not break cycles by adding intermediate layers without clear responsibilities.

## 8. Tools and Verification Methods

Multiple sources can be combined to build the graph:

| Source | Useful for finding | Limits to remember |
|---|---|---|
| Static code analysis | Imports, type references, direct calls, some cycles. | May miss dynamic dispatch, reflection, configuration, and plugins. |
| Code search | SQL, table names, cache keys, file paths, endpoints, event topics. | Name collisions or matches inside tests/migrations must be classified. |
| DI and bootstrap config | Bindings connecting abstractions to implementations. | May vary by environment or feature flag. |
| Runtime traces and logs | Actual calls between processes/services, ordering, and selected targets. | Reflects only flows executed during the collection window. |
| Schemas and data contracts | Tables, columns, event schemas, read/write permissions, and versions. | Must be paired with source code to know which components use them. |
| Tests | Used contracts and verified interactions. | Uncovered tests do not prove no dependency exists. |

Do not treat any single tool as the complete source of truth. Combine static analysis with configuration inspection and runtime verification at critical boundaries. If multiple environments exist, specify which environment was used to gather runtime edges.

## 9. Common Mistakes When Building Graphs

- **Reversing arrow direction:** if A calls B but you draw B → A, finding affected parties will be wrong. Always repeat the convention A → B means A depends on B.
- **Looking only at imports:** imports do not fully capture runtime calls, DI configuration, data access, or message broker communication.
- **Looking only at call graphs:** modules can depend on the same schema or shared state without calling each other directly.
- **Treating imports as proof of calls:** type-only imports or unused imports do not prove runtime calls exist.
- **Merging all relationships into unlabeled edges:** loses read/write, contract, deployment, and configuration information.
- **Choosing inconsistent node granularity:** diagrams become confusing or obscure important dependencies.
- **Ignoring configuration and frameworks:** DI, reflection, callbacks, and events can create relationships visible only at runtime.
- **Concluding no dependency from finding nothing:** indirect access, ORM-generated SQL, dynamic loading, or configured resource names may not show up in simple searches.
- **Equating all edges with the same risk level:** importing a stable type differs from writing directly to a shared table; examine semantics and change scope.

## 10. Dependency Graph Completion Checklist

- [ ] Analysis question and system scope have been defined.
- [ ] Node granularity is chosen consistently.
- [ ] Edge direction is consistent: A → B means A depends on B.
- [ ] Direct imports, re-exports, and type-only imports are distinguished when needed.
- [ ] Direct calls, calls via abstractions, and runtime targets are recorded.
- [ ] Related data reads/writes, schemas, caches, files, and message topics have been checked.
- [ ] Each critical edge has a type, evidence, and verification level.
- [ ] Direct dependents, transitive dependencies, and cycles have been identified.
- [ ] The graph has been cross-checked with configuration or traces at key boundaries.
- [ ] Source code version, environment, and timestamp of the graph are recorded.

A dependency graph is useful when it helps answer a concrete change question: which components depend on the contract being changed, who reads or writes related data, and which boundaries need verification. Starting from imports, tracing calls, adding data access, and verifying against configuration and runtime activity produces a more reliable picture for improving coupling between components.
