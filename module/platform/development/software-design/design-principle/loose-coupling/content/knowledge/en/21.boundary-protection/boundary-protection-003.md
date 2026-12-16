# Detecting Cycles on a Dependency Graph

## Learning Objectives

After this lesson, you will be able to:

- Model dependency relationships among classes, packages, modules, and services as a directed graph.
- Distinguish direct cycles, indirect cycles, and self-loops.
- Explain strongly connected components (SCCs), topological sort, and how they help detect cycles.
- Recognize hidden dependencies through dependency injection, callbacks, shared state, databases, and events.
- Use static analysis, architecture testing, and build graphs to find cycles.
- Assess the risk level of a cycle by change scope and ownership.
- Choose the appropriate refactoring to break a cycle while keeping responsibilities cohesive.

## 1. What Does a Dependency Graph Represent?

A software system has many components: classes, packages, modules, libraries, services, or bounded contexts. One component depends on another when it needs that component to compile, instantiate, invoke behavior, read data, or fulfill a responsibility.

We represent the system as a directed graph:

- **Vertex:** a component included in the analysis scope.
- **Edge:** a dependency relationship between two components.
- **Path:** a sequence of edges connecting one vertex to another.
- **Cycle:** a directed path that starts and ends at the same vertex.

In this lesson, the convention `A → B` means **A depends on B**. For example, `Checkout → Pricing` means Checkout needs a capability or data type provided by Pricing.

~~~mermaid
flowchart LR
    A[Checkout] --> B[Pricing]
    A --> C[Inventory]
    B --> D[Catalog]
    C --> D
~~~

The graph above has no cycles. The components can be arranged in a valid dependency order.

If an edge `Catalog → Checkout` is added, we get:

~~~mermaid
flowchart LR
    A[Checkout] --> B[Pricing]
    B --> C[Catalog]
    C --> A
    A --> D[Inventory]
    D --> C
~~~

The path `Checkout → Pricing → Catalog → Checkout` is a cycle. Every component in the loop needs another component in the same loop. A change at one vertex can propagate along the edges and affect the original vertex.

Cycles are not only a class-diagram problem. They can appear in imports, inter-package dependencies, build modules, bean wiring, runtime calls, event flows, or data ownership.

## 2. Distinguishing Types of Cycles

### 2.1. Self-Loop

A self-loop is a component depending on itself:

~~~mermaid
flowchart LR
    A[ReportModule] --> A
~~~

In code, this can come from a module declaring a dependency on itself, a package re-importing itself through configuration, or a build rule creating a self-referencing loop. At the class level, a method calling itself unconditionally is also a call loop, though not necessarily a module dependency cycle.

### 2.2. Direct Cycle

Two components depend on each other:

~~~mermaid
flowchart LR
    A[OrderService] <--> B[InventoryService]
~~~

For instance, `OrderService` calls `InventoryService` to reserve stock, while `InventoryService` calls `OrderService` to query the full order.

### 2.3. Indirect Cycle

A cycle involving three or more components:

~~~mermaid
flowchart LR
    A[Checkout] --> B[Order]
    B --> C[Promotion]
    C --> D[Customer]
    D --> A
~~~

Indirect cycles are easy to miss because no single pair of classes shows bidirectional dependency within the same file. You must trace the entire path.

### 2.4. Cycles at Different Levels

A system can be acyclic at the module level yet contain cycles at the class level, or vice versa if the way classes are grouped into modules hides edges.

Clearly define the graph scope:

- **Class-level:** relationships among classes, interfaces, and collaborator objects.
- **Package-level:** import or usage relationships between packages.
- **Module-level:** compile/build relationships between modules.
- **Service-level:** API calls, commands, or event relationships between services.
- **Data-level:** shared tables, schemas, caches, or data sources.

Do not conclude the entire system architecture is cycle-free simply because the Maven/Gradle graph has no loops. Build graphs often cannot see runtime callbacks, shared databases, or event flows that form feedback loops.

## 3. When Does a Graph Have a Cycle?

Under the convention `A → B` meaning A depends on B, a cycle exists when there is a directed path from a vertex back to itself.

Example:

~~~mermaid
flowchart TD
    A[Application] --> B[Order]
    B --> C[Inventory]
    C --> D[Catalog]
    D --> B
~~~

In this example, `Order`, `Inventory`, and `Catalog` belong to the same dependency loop. Application only depends on Order, so it is outside the cycle's SCC.

### 3.1. Strongly Connected Component

A strongly connected component (SCC) is a set of vertices where every vertex has a directed path to every other vertex in the set. An SCC with more than one vertex always contains a cycle. A single-vertex SCC also contains a cycle if that vertex has a self-loop.

SCCs are useful because they group the entire set of cyclically bound components into one unit of analysis. Rather than fixing only the first edge discovered, the team can examine the whole strongly connected component and find the underlying unclear ownership or boundary.

### 3.2. Topological Sort

Topological sort orders the vertices of a directed acyclic graph (DAG) such that every edge follows the topological order.

With the convention `A → B` meaning A depends on B, standard topological order places A before B. If you need a dependency-first build or initialization order, reverse the topological order so B is processed before A.

If no topological ordering can cover all vertices, the graph contains at least one cycle.

## 4. Algorithmic Cycle Detection

Several algorithms detect cycles. Choose an algorithm based on graph size, the type of output needed, and whether you need to list all cyclic groups.

### 4.1. Three-State DFS

Depth-first search (DFS) can use three states:

- `WHITE`: vertex not yet visited.
- `GRAY`: currently on the active recursion stack.
- `BLACK`: finished visiting the vertex and its outgoing edges.

When DFS from A reaches a vertex B that is `GRAY`, the edge `A → B` points back to a vertex on the current path. This is proof of a cycle.

~~~text
visit(node):
    mark node GRAY

    for each dependency of node:
        if dependency is GRAY:
            report cycle
        else if dependency is WHITE:
            visit(dependency)

    mark node BLACK

for each node:
    if node is WHITE:
        visit(node)
~~~

With an adjacency list, DFS visits each vertex and edge at most a constant number of times. Time complexity is `O(V + E)`, where V is the number of vertices and E is the number of edges.

DFS fits when you need to find a cycle or report a path leading to one. If you need to group all vertices belonging to the cyclic region, SCCs are usually more helpful.

### 4.2. Kahn's Algorithm

Kahn's algorithm finds a topological order by repeatedly taking vertices with an indegree of 0:

1. Compute the number of incoming edges for each vertex.
2. Put all vertices with indegree 0 into a queue.
3. Pop a vertex from the queue and add it to the result.
4. Decrease the indegree of the vertices it depends on along the chosen edge direction.
5. Enqueue vertices whose new indegree becomes 0.
6. Stop when the queue is empty.

If the number of vertices in the result is less than V, a group of vertices remains trapped in a cycle or blocked by a cycle.

Mind the edge direction. With `A → B` meaning A depends on B, B's indegree increases when A depends on B. Kahn's output under this edge orientation is the topological order of the modeled graph; to obtain a dependency-first order for builds, reverse the edges or reverse the result.

Kahn's complexity is also `O(V + E)` with a suitable adjacency list and queue.

### 4.3. Tarjan or Kosaraju for Finding SCCs

If you need to know the exact groups of modules forming cycles, you can use an SCC algorithm:

- **Tarjan:** uses DFS, discovery indices, and low-link values to find SCCs in a single pass.
- **Kosaraju:** performs a first DFS to get finishing order, reverses edges, and runs a second DFS to find SCCs.

Both have `O(V + E)` complexity. After finding SCCs, report components with more than one vertex or with a self-loop.

There is no need to implement the algorithm yourself if your architecture tool already provides SCC reports. However, understanding the principles helps interpret results and identify the exact dependency scope.

## 5. Modeling Dependency Edges Properly

Cycle detection results are only trustworthy when edges in the graph reflect real relationships.

### 5.1. Compile-Time Edges

Examples:

- A package imports a class from another package.
- A module declares a dependency in a build file.
- A public type in an API requires consumers to reference the module providing that type.
- Annotation processors or generated sources create dependencies.

These edges can usually be extracted by compilers, build tools, or static analyzers.

### 5.2. Runtime Edges

Examples:

- A constructor or setter receives another bean.
- A service calls a collaborator's method.
- A callback holds a reference to the component that registered the callback.
- A Service Locator or `ApplicationContext.getBean()` resolves dependencies at runtime.
- Reflection creates objects from class names or configuration.

Runtime edges may not show up clearly in import graphs. You need to inspect DI configuration, factories, reflection, and actual call flows.

### 5.3. Data and Operational Edges

Examples:

- Two services read/write the same table or schema.
- Service A depends on a cache key produced by Service B.
- A consumer assumes events from another service always arrive first.
- Two modules edit the same configuration file or registry.
- One service needs to know how another service is deployed or started.

These are dependencies that can cause cascading impact even without creating import cycles. When evaluating boundaries, include them in a conceptual graph or separate data-flow diagram.

### 5.4. Explicitly Specifying Edge Types

A useful report should distinguish:

| Edge Type | Source of Evidence | Primary Risk |
|---|---|---|
| Import/type | Source code, compiler graph | API changes ripple to consumers. |
| Build/module | Maven, Gradle, or build metadata | Modules cannot build independently, build order is locked. |
| DI/wiring | Constructors, configuration, bean graph | Circular bean creation or complex lifecycles. |
| Runtime call | Call graph, traces, code paths | Call loops, recursion, or scattered orchestration. |
| Event | Publisher/subscriber and schemas | Feedback loops, hard-to-control ordering and retries. |
| Data/shared state | Databases, caches, files, or schema ownership | Multiple owners, fragmented invariants. |

Do not lump every edge into a single category. An import cycle is fixed differently than an event loop or a runtime call cycle.

## 6. Example: Cycle Between Order and Inventory

Suppose two packages have the following classes:

~~~java
// package com.example.order
class OrderService {
    private final InventoryService inventoryService;

    OrderService(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    void confirm(Order order) {
        inventoryService.reserve(order.id(), order.lines());
        order.markConfirmed();
    }
}
~~~

~~~java
// package com.example.inventory
class InventoryService {
    private final OrderService orderService;

    InventoryService(OrderService orderService) {
        this.orderService = orderService;
    }

    void reserve(OrderId orderId, List<OrderLine> lines) {
        Order order = orderService.find(orderId);
        // Check the order before reserving stock.
    }
}
~~~

Dependency graph:

~~~mermaid
flowchart LR
    O[Order module] --> I[Inventory module]
    I --> O
~~~

Root cause analysis:

- Order orchestrates confirmation and needs stock reservation capability.
- Inventory needs Order information to make the reservation decision.
- Inventory is pulling the entire Order aggregate through the upstream service, even though it may only need order ID, SKU, and quantity.
- Both modules know too much about each other's models and lifecycles.

Switching one constructor to a setter might allow some container configurations to instantiate the beans, but the dependency edge still exists. The architectural cycle remains unresolved.

### 6.1. Passing the Exact Facts Through a Contract

Inventory only needs an explicit command:

~~~java
public record ReserveInventoryCommand(
    String orderId,
    List<ReservationLine> lines
) {}

public record ReservationLine(String sku, int quantity) {}

public interface InventoryReservation {
    ReservationResult reserve(ReserveInventoryCommand command);
}
~~~

Order calls the capability through the contract:

~~~java
class OrderApplicationService {
    private final OrderRepository orders;
    private final InventoryReservation inventory;

    OrderApplicationService(
        OrderRepository orders,
        InventoryReservation inventory
    ) {
        this.orders = orders;
        this.inventory = inventory;
    }

    void confirm(String orderId) {
        Order order = orders.getRequired(orderId);
        var command = new ReserveInventoryCommand(
            order.id(),
            order.lines().stream()
                .map(line -> new ReservationLine(line.sku(), line.quantity()))
                .toList()
        );

        ReservationResult result = inventory.reserve(command);
        if (!result.accepted()) {
            throw new InventoryUnavailableException();
        }

        order.markConfirmed();
        orders.save(order);
    }
}
~~~

The Inventory implementation owns inventory invariants and no longer needs to call back into `OrderService`. The graph becomes:

~~~mermaid
flowchart LR
    A[OrderApplicationService] --> B[OrderRepository]
    A --> C[InventoryReservation port]
    C --> D[InventoryReservation adapter]
    D --> E[InventoryRepository]
~~~

In a real application, the port can be placed in the consumer module or a neutral contract module depending on the architecture. What matters is that the lower module does not depend on the higher-level application service merely to fetch data.

## 7. Breaking Cycles by Root Cause

Do not apply one technique to every cycle. Identify which edge should not exist and why.

### 7.1. Dependency Inversion and Consumer-Owned Ports

If module A needs a capability from module B, A can define a port describing its exact need. An adapter at the composition root or integration module provides the implementation.

This lets A depend on a contract tailored to the consumer rather than B's entire API.

However, creating an interface alone is not enough. If the port's runtime implementation still calls back into A to fetch data or orchestrate, the logical cycle persists. Check both the source graph and runtime wiring.

### 7.2. Moving Orchestration to the Application Layer

If A and B depend on each other because they participate in the same use case, an application service or process manager at the orchestration layer can call each capability sequentially.

Business rules remain with their respective owners. The application service decides the coordination order and should not turn into a `CommonService` holding all logic.

### 7.3. Extracting Stable Abstractions with Clear Owners

If two modules need a genuinely independent concept, you can extract a small contract or value object into a more stable module.

For example, both Order and Inventory might use `ProductReference` containing SKU and unit of measure. The contract module only holds the necessary shared concept, without dragging entire entities or repositories into a `common` package.

Do not move classes into `shared` just to make the loop disappear. If the shared module depends back on both modules, the cycle still exists and ownership becomes even blurrier.

### 7.4. Using Events When Business Semantics Allow Asynchrony

Replacing synchronous calls with events can break a direct runtime edge:

~~~mermaid
sequenceDiagram
    participant O as Order
    participant B as Broker
    participant I as Inventory
    O->>B: OrderSubmitted
    B->>I: OrderSubmitted
    I->>I: Check and reserve stock
    I->>B: InventoryReserved or InventoryRejected
    B->>O: Reservation result
~~~

Events decouple processing time but change semantics. Consumers may receive duplicates, delays, or out-of-order messages. You need event IDs, idempotency, workflow state, timeouts, and recovery mechanisms. If an event must be published within the business transaction, consider the transactional outbox pattern.

Events can also introduce new feedback cycles. For example, A emits X, B receives X and emits Y, A receives Y and emits X again. There is no import cycle, yet there is a feedback loop. Check causation, emission conditions, and state to prevent infinite loops.

### 7.5. Encapsulating Multi-Step Workflows

If consumers have to call `start()`, `prepare()`, `commit()`, and `finish()` in a specific order, the contract is exposing lifecycle details. You can provide a complete use-case operation or a session abstraction with valid state transitions and clear cleanup.

Do not add a reverse dependency just so a collaborator knows which step the workflow is currently in. The component owning the process should manage that state.

### 7.6. Merging When Two Modules Have No Real Boundary

If two modules always change together, share the same invariants, and have no independent consumers, splitting them can create unnecessary cross-module coupling.

In that case, merge them into one cohesive module. The goal is boundaries that reflect actual responsibilities and reasons to change, not maximizing module count.

## 8. Tools and Inspection Techniques in a Project

### 8.1. Finding Dependencies from Source Code

You can start with:

- Imports between packages.
- Constructor parameters and field types.
- Method calls through collaborators.
- `@Autowired`, `@Bean`, `@Import`, and configuration classes.
- Reflection, Service Locators, and `ApplicationContext.getBean()`.
- Callbacks, listeners, and static registries.

IDEs generally support viewing usages, dependency hierarchies, and call hierarchies. For large systems, use static analyzers to export the graph rather than tracing files manually.

### 8.2. Checking Package Cycles in Java with ArchUnit

ArchUnit can check that slices/packages do not form dependency cycles:

~~~java
@AnalyzeClasses(packages = "com.example")
class ArchitectureTest {

    @ArchTest
    static final ArchRule modulesShouldBeFreeOfCycles =
        slices()
            .matching("com.example.(*)..")
            .should()
            .beFreeOfCycles();
}
~~~

Pattern matching must be adjusted to match the actual package layout. If the project has test packages, generated code, or adapters allowed special dependencies, define the rule scope clearly.

Rules can run in CI to prevent new cycles from being introduced. If the system already has historical cycles, start with a baseline to prevent the cycle count from growing, then reduce them according to plan.

### 8.3. Checking the Module/Build Graph

Build tools can detect module dependency cycles before compilation. With Gradle or Maven, examine dependency reports and module layouts to see which module pulls in which.

Build graphs do not detect all runtime or data-level dependencies. Use them together with static code analysis and architecture tests.

### 8.4. Checking the Spring Bean Graph

In Spring applications, startup circular reference errors can reveal bean creation paths. However, an application can start without errors and still have runtime call loops or hidden dependencies via Service Locators.

Inspect constructor injection, setter/field injection, factory methods, `@PostConstruct`, `@Lazy`, `ObjectProvider`, and bean configurations. Do not treat enabling circular references as a way to eliminate architectural cycles.

### 8.5. Observing the Runtime Call Graph

Distributed tracing and application tracing can reveal call chains like `A → B → C → A` or event feedback loops. Check trace IDs, parent spans, causation IDs, and iteration counts.

Runtime traces only record paths executed during the observation window. They do not prove that no cycle exists on rare code paths or untriggered branches.

## 9. Reading and Prioritizing Detection Results

A cycle report should contain enough information for reviewers to understand and resolve it:

| Information | Meaning |
|---|---|
| Components in SCC | The group of packages/modules in a cyclic dependency. |
| Illustrative path | A concrete cycle, e.g. `A → B → C → A`. |
| Edge type | Import, build, DI, runtime call, event, or shared data. |
| Source of evidence | File, configuration, rule, or trace that produced the edge. |
| Owner | Team responsible for each component and data. |
| Reason for dependency | Capability, type, state, or workflow needed by the consumer. |
| Impact scope | Build, test, deploy, runtime, or schema changes. |
| Resolution direction | Remove edge, invert direction, move orchestration, event, or merge modules. |

Prioritize by impact:

1. Cycles between independent services or modules that block separate builds/deployments.
2. Cycles involving data with multiple owners or fragmented invariants.
3. Cycles causing a change in one module to force edits across many others.
4. Bean cycles that prevent application startup or rely on early references.
5. Small internal cycles with narrow change scope whose responsibilities remain cohesive.

Not every SCC has the same severity. A reference loop between two internal classes may be an acceptable implementation detail; a dependency loop among three bounded contexts can lock an entire release. Evaluate based on boundaries, ownership, and cost of change.

## 10. Preventing Cycles with Architectural Rules

Detecting cycles after they appear is usually costlier than maintaining dependency direction rules from the start.

Commonly helpful rules:

- Domain models do not depend on web frameworks, database adapters, or UI.
- Lower-level modules do not import application services of higher-level modules.
- Adapters depend on consumer ports and models; consumers do not depend on specific SDKs.
- Contract modules contain only stable types and semantics, not repository or service implementations.
- Only the owner may write data within its scope.
- The composition root is where implementations are wired; business services do not look up beans via a global context.
- Event contracts describe public events; consumers do not directly access internal producer objects.

Rules can be codified as:

- Architecture tests in the unit/CI test suite.
- Module boundaries in the build tool.
- Static analysis rules.
- Code review checklists.
- Release-by-release dependency graph reports.

### 10.1. Setting Reasonable Thresholds and Baselines

If a system already has cycles, turning on a "zero cycles" rule can block the team from merging small changes. A practical roadmap:

1. Export the current cycle report.
2. Group by owner and risk level.
3. Record a controlled baseline.
4. Block new cycles beyond the baseline.
5. Eliminate high-impact cycle groups one by one.
6. Narrow or remove the baseline once old loops are resolved.

Do not rely on a single total count if increasing/decreasing cycle counts do not accurately reflect risk. Track components, edge types, and concrete paths.

## 11. Common Misconceptions

**Looking only for direct imports.** Cycles can be indirect via intermediate packages, DI, reflection, callbacks, or shared data. Trace full paths and classify edges.

**Looking only for pairs of mutually dependent classes.** Cycles can span many modules. SCCs and topological sort help locate the involved group.

**Adding an interface makes the cycle vanish automatically.** An interface changes the source dependency edge type, but does not automatically remove the runtime loop. Check implementation wiring as well.

**Switching to events means no more cycles.** Events can create feedback loops through subscribers. Check causation, idempotency, and emission conditions.

**Putting everything into Common or Shared.** Shared modules can become dependency hubs with unclear ownership. Extract only stable contracts with unified responsibility.

**Using `@Lazy` or Service Locator to dodge errors.** These techniques may defer resolution and hide dependencies, without fixing dependency direction.

**Forbidding every cycle at every level.** Some internal interactions may not affect boundaries or modifiability. Evaluate at the appropriate module level and reason to change.

**Running analysis only once.** New cycles can be introduced after refactorings. Integrate rules into CI and architecture reviews.

## 12. Practice Scenario: Analyzing a Dependency Graph

Suppose we have the graph:

~~~mermaid
flowchart LR
    A[Checkout] --> B[Order]
    A --> C[Pricing]
    B --> D[Inventory]
    C --> E[Catalog]
    D --> E
    E --> B
    F[Notification] --> B
~~~

Follow these steps:

1. List vertices and edges under the convention A depends on B.
2. Find paths that can return to the starting vertex.
3. Identify the SCC and components outside the cycle.
4. Trace the source of edge `Catalog → Order`: import, direct query, callback, or shared table?
5. Ask why Catalog needs Order. Could it only need `ProductReference` or a published status?
6. Identify the owners of product data and order data.
7. Turn unnecessary dependencies into a small contract or an owned read model.
8. Re-run the analysis and verify the SCC has been broken.
9. Add an architecture test to prevent the old edge from returning.

One resolution could be having Order send requests containing `ProductReference` and finalized order lines; Catalog does not need to import Order to look up aggregates. If Catalog needs to broadcast product changes, it publishes events or a read API with its own schema. Check snapshot data semantics and update timing before choosing the communication style.

## 13. Review Checklist

- Is it clearly defined whether vertices in the graph are classes, packages, modules, or services?
- Is the edge direction convention explicitly documented?
- Have direct cycles, indirect cycles, and self-loops been checked?
- Is there an SCC or concrete path explaining each cycle?
- Have compile-time, runtime, DI, event, and data dependencies been distinguished?
- Are there hidden dependencies via reflection, Service Locator, callbacks, or shared state?
- Who owns the data and invariants inside the cycle?
- Which edges are genuinely unnecessary and removable?
- Can consumer-oriented ports or moving orchestration to the application layer be used?
- Do events introduce feedback loops or alter critical semantics?
- Does extracting shared contracts preserve cohesion and ownership?
- Which architecture test or build rule will prevent the cycle from reappearing?
- Is there a baseline and plan for resolving old cycles?
- Has the result after refactoring been re-analyzed at the right level?

Dependency graphs reveal relationships that reading classes individually easily misses. Cycles indicate a group of components bound together that require analysis by edge type, ownership, and change scope. Model accurately, find SCCs or concrete paths, determine why each edge exists, and remove unnecessary reverse relationships with suitable contracts, application orchestration, or events. Architectural checks in CI keep dependency direction clear as the system continues to evolve.
