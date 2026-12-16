# Breaking Cycles by Moving Responsibilities or Extracting a Coordination Point

A dependency cycle occurs when component A needs B to complete its work while B also needs A. Cycles can be direct, such as A calling B and B calling back to A, or indirect across multiple modules: A depends on B, B depends on C, and C depends back on A.

Cycles blur boundaries between components. A small change can require editing multiple modules at once; initialization and testing become difficult; call order easily creates runtime loops. In loose coupling design, cycles should be broken by placing responsibilities with their rightful owners or moving cross-component coordination into an intentional point.

This lesson focuses on two remediation approaches:

- **Moving responsibility:** relocating a behavior or decision to the component that owns the data, rules, and knowledge needed to execute it.
- **Extracting a coordination point:** creating a use case, process manager, or mediator to coordinate participating components in a workflow so they do not have to call each other back.

The goal is to give the dependency graph a clear direction, keep collaboration contracts stable, and ensure the team can still understand the business flow after the cycle is eliminated.

## 1. Identifying Dependency Cycles

### 1.1. What Is a Cycle?

In a dependency graph, by convention:

**A → B means A depends on B to fulfill its responsibility.**

A cycle exists when you can follow dependency edges from a component and return to that same component.

Direct example:

~~~mermaid
flowchart LR
    A[OrderService] --> B[InventoryService]
    B --> A
~~~

`OrderService` calls `InventoryService` to reserve stock. `InventoryService` calls `OrderService` to inspect or update order status. Both components know too much about each other.

Indirect cycles can be longer:

~~~mermaid
flowchart LR
    A[Order] --> B[Inventory]
    B --> C[Shipping]
    C --> A
~~~

`Order` depends on `Inventory`, `Inventory` depends on `Shipping`, and `Shipping` depends on `Order`. Even though no single pair calls back directly against the other, the graph still contains a cycle.

### 1.2. Distinguishing Types of Cycles

Cycles can appear across multiple layers:

| Cycle Type | Symptom | Common Consequence |
|---|---|---|
| Source code or package | Modules import each other | Hard to compile, package, reuse, or determine build order |
| Dependency injection | A's constructor needs B and B's constructor needs A | Container cannot instantiate or must use workarounds |
| Runtime calls | A calls B; during processing B calls back to A | Unintended recursion, stack growth, or hard-to-trace execution flow |
| Data and schema | Two components jointly own or update each other's state | Overlapping write rules, hard-to-coordinate migrations and data changes |
| Business workflow | Two steps wait on each other or emit events triggering each other | Repeating workflow, non-termination, or hard recovery |

An import cycle does not necessarily create a runtime call loop. Conversely, two modules may not directly import each other yet still form a cycle via events, callbacks, or shared data. Identify the exact type of cycle causing the problem before choosing a fix.

### 1.3. Why Do Cycles Increase Coupling?

When A and B depend on each other bidirectionally:

- Hard to change A without understanding B's details.
- Hard to change B without verifying A's assumptions.
- Testing one component in isolation often requires mocking or instantiating the other component.
- Object instantiation depends on order or requires containers to handle circular references.
- Two teams may have to coordinate and release changes together.
- Business responsibilities can be split in half, making it unclear which component protects invariants.

Cycles also make change impact hard to predict. A change in B can affect A, then spread to every component depending on A. When a cycle connects to many other modules, the blast radius becomes even harder to contain.

## 2. Find the Root Cause Before Breaking a Cycle

### 2.1. Draw the Dependency Graph with a Consistent Convention

Start by listing the involved modules or components. For each relationship, record:

- Which side needs which side?
- Is the dependency at the source-code, runtime-call, data, or workflow level?
- Does it depend on an abstraction or a concrete implementation?
- Who owns the data and rules being invoked?
- Is the relationship mandatory or only for an optional flow?

Do not mix runtime call direction and source-code dependency direction. For example, a use case may call an adapter at runtime through an interface while the adapter has a source dependency on the interface defined by the application core. The two perspectives have different arrow directions and must be annotated clearly.

### 2.2. Look for Both Explicit and Hidden Dependencies

Signs to check:

- Bidirectional imports between packages or modules.
- Constructors of two classes accepting each other as dependencies.
- Service locators, singletons, or registries used for callbacks.
- Callbacks or listeners registered implicitly during initialization.
- An event consumer emitting another event that makes the original producer react again.
- Two components directly accessing the same table, cache key, or global variable.
- One module calling another module's API, and the other calling back to finish the same business operation.

Dependency injection does not automatically break cycles. If A needs B and B needs A, passing both through a container only shifts where the circular reference is constructed. Lazy injection or a service locator may delay the error, yet preserves the bidirectional design dependency.

### 2.3. Identify Which Edge Does Not Belong to a Component's Responsibility

Not every edge in a cycle is wrong. One component may be calling another's proper contract, while the reverse edge exists because orchestration responsibility was placed in the wrong spot.

Ask:

1. Which component owns the data that needs to be modified?
2. Which component has enough knowledge to enforce the business rule?
3. Which behavior is a local decision and which is multi-step coordination?
4. Why does component B need to call back to A? Is B missing data, missing a contract, or taking on orchestration responsibility?
5. Can the result be passed through a contract or emitted as an event without a reverse dependency?

The answers help choose between moving responsibility and extracting a coordination point.

## 3. Approach 1: Move Responsibility to the Rightful Owner

### 3.1. Principle for Choosing Ownership

Behavior should live close to the data and invariants it protects. The component owning the data usually has the information required to determine valid actions.

For example:

- Available quantity and reservation rules belong to Inventory.
- Valid order state transition rules belong to Orders.
- Authorization and refund rules belong to Payments.
- Notification routing rules belong to Notifications.

If one component must call elsewhere to ask that place to decide a rule it owns itself, responsibility may be misplaced.

### 3.2. Example: Moving Stock Checks to Inventory

Suppose `OrderService` initially reads stock counts and updates them directly:

~~~ts
class OrderService {
  constructor(
    private readonly inventoryRepository: InventoryRepository,
    private readonly orderRepository: OrderRepository,
  ) {}

  async placeOrder(input: PlaceOrderInput): Promise<void> {
    const stock = await this.inventoryRepository.find(input.sku);

    if (!stock || stock.available < input.quantity) {
      throw new Error("Insufficient stock");
    }

    await this.inventoryRepository.updateAvailable(
      input.sku,
      stock.available - input.quantity,
    );

    await this.orderRepository.save(input);
  }
}
~~~

`OrderService` knows storage structure and stock rules. An `Inventory` component might in turn need to call `OrderService` to verify orders, creating a reverse dependency.

Move the reservation rule to the Inventory component:

~~~ts
interface Inventory {
  reserve(input: {
    sku: string;
    quantity: number;
    orderId: string;
    requestId: string;
  }): Promise<{ reservationId: string }>;
}

class InventoryService implements Inventory {
  constructor(
    private readonly inventoryRepository: InventoryRepository,
  ) {}

  async reserve(input: {
    sku: string;
    quantity: number;
    orderId: string;
    requestId: string;
  }): Promise<{ reservationId: string }> {
    const reservation = await this.inventoryRepository.transaction(async (tx) => {
      const stock = await tx.findForUpdate(input.sku);

      if (!stock || stock.available < input.quantity) {
        throw new Error("Insufficient stock");
      }

      const reservationId = createReservationId();

      await tx.reserveAtomically({
        sku: input.sku,
        quantity: input.quantity,
        orderId: input.orderId,
        reservationId,
        requestId: input.requestId,
      });

      return { reservationId };
    });

    return reservation;
  }
}
~~~

`OrderService` only requests a reservation through the `Inventory` contract. It does not read or modify stock tables itself:

~~~ts
class OrderService {
  constructor(
    private readonly inventory: Inventory,
    private readonly orderRepository: OrderRepository,
  ) {}

  async placeOrder(input: PlaceOrderInput): Promise<void> {
    const reservation = await this.inventory.reserve({
      sku: input.sku,
      quantity: input.quantity,
      orderId: input.orderId,
      requestId: input.requestId,
    });

    await this.orderRepository.save({
      ...input,
      reservationId: reservation.reservationId,
    });
  }
}
~~~

In this example, `Inventory` does not need to call back to `OrderService` to reserve stock. It accepts `orderId` as reference data and enforces its own stock invariants. If Inventory needs to verify that an order exists, assess whether that verification belongs to the workflow's input contract, an independent lookup service, or a coordinator step. Do not pass the entire `OrderService` into `Inventory` just to check one condition.

Note: the example above illustrates ownership and dependency direction. If reserving stock and saving the order must be consistent across multiple resources, design a suitable transaction or saga; two separate calls do not automatically form an atomic transaction.

### 3.3. Example: Moving Calculations to Where Data Is Available

Suppose `OrderService` and `ShippingService` both need to compute package weight. Initially `OrderService` calls `ShippingService` to calculate it, while `ShippingService` calls `OrderService` to fetch order lines. The two components are circularly dependent.

The calculation can move to the owner of the required data:

- If weight is a product attribute, Product/Catalog owns the standard weight value.
- If package weight depends on packaging method and materials, Shipping owns the packaging rules.
- If the calculation is purely unit conversion, it can reside in a value object or small shared module with a minimal contract.

Do not create a giant `SharedUtils` just to avoid one dependency edge. Moving responsibilities should be based on semantics and ownership, not merely where a function happens to fit.

### 3.4. When Is Moving Responsibility Appropriate?

Moving responsibility is usually appropriate when:

- One component accesses another component's internal data.
- A business rule clearly belongs to a specific domain.
- A service only calls back to ask something the data owner can decide itself.
- A calculation or transformation sits in the wrong layer.
- Placing behavior with the rightful owner makes contracts smaller and easier to understand.

Do not move a rule spanning multiple domains into a single domain just to eliminate a dependency edge. If the behavior genuinely coordinates multiple components, use an explicit coordination point.

## 4. Approach 2: Extract Coordination into a Use Case or Coordinator

### 4.1. When Behavior Belongs to a Workflow, Not a Single Domain

A workflow may require multiple components to carry out their own responsibilities:

- Check order eligibility.
- Reserve stock.
- Authorize payment.
- Confirm the order.
- Emit events upon completion.

No single component should own all of these rules. If `OrderService` and `InventoryService` call each other back to complete the workflow, orchestration may be scattered.

Create an application use case or process manager responsible for sequencing. It depends on the contracts of participating components; domain services do not need to depend on each other.

### 4.2. Before Extracting: Two Services Coordinating Each Other

~~~ts
class OrderService {
  constructor(private readonly inventory: InventoryService) {}

  async confirm(orderId: string): Promise<void> {
    await this.inventory.reserveForOrder(orderId);
    // Update order status.
  }
}

class InventoryService {
  constructor(private readonly orders: OrderService) {}

  async reserveForOrder(orderId: string): Promise<void> {
    const order = await this.orders.getPendingOrder(orderId);
    // Check and reserve order lines.
  }
}
~~~

Both services have constructors depending on each other. Both know each other's details and cannot be instantiated independently in the normal way.

### 4.3. After Extracting: Coordinator Calls Contracts

Define small contracts for each capability:

~~~ts
interface PendingOrderReader {
  getPendingOrder(orderId: string): Promise<PendingOrder>;
}

interface OrderConfirmation {
  confirm(input: {
    orderId: string;
    reservationId: string;
  }): Promise<void>;
}

interface InventoryReservation {
  reserve(input: {
    orderId: string;
    lines: Array<{ sku: string; quantity: number }>;
    requestId: string;
  }): Promise<{ reservationId: string }>;
}
~~~

Services fulfill their own responsibilities:

~~~ts
class OrderApplicationService
  implements PendingOrderReader, OrderConfirmation {
  async getPendingOrder(orderId: string): Promise<PendingOrder> {
    // Read order and verify it is pending.
    return loadPendingOrder(orderId);
  }

  async confirm(input: {
    orderId: string;
    reservationId: string;
  }): Promise<void> {
    // Protect transition of order status to CONFIRMED.
    await saveConfirmedOrder(input);
  }
}

class InventoryApplicationService implements InventoryReservation {
  async reserve(input: {
    orderId: string;
    lines: Array<{ sku: string; quantity: number }>;
    requestId: string;
  }): Promise<{ reservationId: string }> {
    // Check stock and create reservation according to Inventory rules.
    return reserveLinesAtomically(input);
  }
}
~~~

The coordination point invokes each contract in business sequence:

~~~ts
class ConfirmOrderWorkflow {
  constructor(
    private readonly orders: PendingOrderReader & OrderConfirmation,
    private readonly inventory: InventoryReservation,
  ) {}

  async execute(orderId: string, requestId: string): Promise<void> {
    const order = await this.orders.getPendingOrder(orderId);

    const reservation = await this.inventory.reserve({
      orderId,
      lines: order.lines,
      requestId,
    });

    await this.orders.confirm({
      orderId,
      reservationId: reservation.reservationId,
    });
  }
}
~~~

The dependency graph is now:

~~~mermaid
flowchart TD
    W[ConfirmOrderWorkflow] --> O[Order contracts]
    W --> I[Inventory contract]
    OA[Order implementation] -.-> O
    IA[Inventory implementation] -.-> I
~~~

The workflow understands coordination order. Order owns order status. Inventory owns reservations. Neither implementation needs to call back into the other.

In real architectures, interfaces may live in the application layer or the contract-owning module. The composition root wires implementations to interfaces. The diagram above illustrates contract and implementation relationships; specify source-code dependency direction clearly if package layout differs.

### 4.4. Distinguishing a Coordinator from a Central God Service

A coordinator is not the place for all business rules. Its responsibilities typically are:

- Determining step order.
- Passing required data between steps.
- Handling outcomes and choosing the next step.
- Managing workflow state if the workflow is long-running.
- Initiating retries, compensating actions, or manual escalation according to policy.

A coordinator should not:

- Read internal tables of individual domains directly.
- Implement stock reservation or payment rules itself.
- Hold pricing, inventory, order-state, and security logic for every domain.
- Become a place every module must import even for local operations.

If a coordinator becomes a massive class touched by every business change, it may have absorbed too many responsibilities. Keep local rules inside their owning domains and let the coordinator manage only cross-boundary workflows.

## 5. Choosing Between Moving Responsibility and Extracting a Coordination Point

Both approaches can be combined. The following table helps choose:

| Situation | Appropriate Approach | Reason |
|---|---|---|
| A calls B for B to check an invariant on B's data | Keep the rule in B and provide an appropriate contract | B has ownership and the required information |
| A and B call each other to perform a multi-step workflow | Extract a use case / coordinator | Sequencing belongs to the workflow, not a single domain |
| A shared utility function contains knowledge specific to one domain | Move it to the owning domain | Avoids semantically wrong shared abstractions |
| Multiple domains need a pure, stable conversion | Create a small shared value object or abstraction | Does not create dependencies on a concrete domain |
| Two components both modify the same business data | Establish a single owner and write contract | Prevents overlapping write authority |
| Two modules depend on each other only via shared data types | Extract an intentional contract or shared model | Reduces mutual implementation imports |

The deciding question is: **does this behavior belong to a single owner, or is it a sequence coordinating multiple owners?** If it belongs to one owner, move the responsibility. If it is a workflow, extract a coordination point.

## 6. Breaking Source-Code Cycles with Abstractions and Dependency Inversion

### 6.1. Place Abstractions on the Consumer Side

A common cause of package cycles is a high-level module importing a low-level module's implementation while the low-level module imports types or services from the high-level module.

Example:

~~~text
Order module -> Inventory implementation
Inventory module -> Order implementation
~~~

The contract `Order` needs can be placed in the application core or the use-case-owning module:

~~~ts
export interface InventoryPort {
  reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
  }): Promise<{ reservationId: string }>;
}
~~~

The infrastructure adapter implements the contract:

~~~ts
export class SqlInventoryAdapter implements InventoryPort {
  constructor(private readonly database: DatabaseClient) {}

  async reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
  }): Promise<{ reservationId: string }> {
    // Execute stock reservation transaction.
    return this.database.reserveStock(input);
  }
}
~~~

The use case depends only on `InventoryPort`:

~~~ts
export class PlaceOrder {
  constructor(private readonly inventory: InventoryPort) {}

  async execute(input: PlaceOrderInput): Promise<void> {
    await this.inventory.reserve({
      orderId: input.orderId,
      sku: input.sku,
      quantity: input.quantity,
    });
  }
}
~~~

The composition root instantiates and wires the components:

~~~ts
const inventory = new SqlInventoryAdapter(database);
const placeOrder = new PlaceOrder(inventory);
~~~

In terms of source dependencies, the adapter knows the abstraction to implement it; the use case knows the abstraction; the composition root knows both for wiring. The use case does not need to import `SqlInventoryAdapter`.

### 6.2. Do Not Put Interfaces in a Module Just to Dodge Import Errors

An abstraction's location should reflect who defines the need. If an interface contains methods serving only one client, consider placing the interface near that client. If multiple clients genuinely share a stable contract, it can live in a contract module with clear ownership.

Do not create a `Common` or `Shared` package just to hold every interface. An overly large shared package becomes a central dependency hub and can create new conceptual cycles.

### 6.3. Type-Only Imports and Service Locators

Some languages can strip type-only imports from runtime code. This can resolve a specific runtime circular reference, but does not necessarily eliminate the architectural dependency: the module still needs to know the other module's types.

A service locator can also hide dependency edges from constructors, yet components still depend on the registry and service names. If the registry resolves back to the original component, the cycle still exists.

Fix ownership and contracts first; use type-only imports or container mechanisms as implementation details when appropriate.

## 7. Using Events to Decouple Callbacks

### 7.1. When a Component Only Needs to Announce an Outcome

A service may call back to another service solely to report that an action occurred. In that case, events can decouple direct calls.

For example, after confirming an order, `Order` emits `OrderConfirmed`. A notification consumer receives the event and sends a notification. `Order` does not need to depend on `NotificationService`.

~~~mermaid
flowchart LR
    O[Order] --> E[Event Publisher]
    E --> B[(Message Broker)]
    N[Notification Worker] --> B
~~~

The diagram shows components using a broker contract; message data flows from publisher through broker to consumer. The publisher does not need to know the concrete list of consumers.

### 7.2. Events Do Not Replace Every Call

Events fit when the receiver reacts to an event that already occurred and does not need an immediate synchronous result. If the caller needs a decision in order to proceed, a request/response contract may be more suitable.

Avoid:

- Emitting events just to disguise a mandatory synchronous call.
- Creating circular event chains without workflow state.
- Letting multiple consumers write the same data without an owner.
- Missing idempotency, retries, or dead-letter handling.
- Omitting correlation IDs or lacking a way to trace event chains.

Events can reduce direct dependencies, yet if producer and consumer both depend on message schemas and semantics, that is still a contract requiring management.

### 7.3. Transactional Outbox When Event Delivery Must Be Guaranteed

If a data change and event emission must be consistent, a transactional outbox can be used. Within the same database transaction, the component saves the business change and an outbox record. A separate publisher reads the outbox, dispatches the message, and marks it sent.

This reduces the risk of committed data with a lost event if the process stops between the two operations. Consumers still need to handle duplicate messages safely because redelivery can occur.

Do not add a broker and outbox merely to eliminate a simple cycle within the same module. Choose events when asynchronous processing, lifecycle decoupling, or integration needs genuinely call for them.

## 8. Handling Cycles in Distributed Workflows

### 8.1. Orchestration Cycles and Sagas

In multi-service workflows, a cycle can emerge when Service A emits an event causing B to act, B emits an event causing C to act, and C triggers A again. Such a reaction chain can be valid if it has clear termination conditions, or it can form an unbounded loop.

To keep it under control:

- Define workflow state and the current step.
- Specify which events are allowed to trigger which state transitions.
- Use `processId` or `correlationId` to link steps.
- Ensure consumers are idempotent.
- Define stopping conditions and duplicate-message handling.
- Provide compensating actions or manual handling states when a step cannot complete.

A saga typically describes a sequence of local actions along with compensating actions. A process manager can hold saga state and decide the next step. Domain services still own their local data and rules.

### 8.2. Distinguishing Valid Loops from Dependency Cycles

A workflow may loop by business rule—for example, a user supplying additional information and resubmitting. That does not mean the module dependency graph has a cycle.

Conversely, a module graph can have a cycle even if normal execution never loops. Distinguish:

- **Dependency cycle:** architectural relationships between components forming a loop.
- **Control loop:** execution flow returning to an earlier step.
- **Retry:** an operation retried according to policy.
- **Event feedback loop:** a consumer emitting an event that retriggers itself or the producer.

Each case has different controls. Do not remove a valid business loop just to make a flow diagram linear; nor should you keep a bidirectional dependency cycle just because the system currently runs.

## 9. Testing After Breaking a Cycle

### 9.1. Testing Each Component Independently

After moving responsibilities, test the rule-owning component for success and failure cases. For example:

- Inventory rejects stock reservation when quantity is insufficient.
- Inventory handles duplicate requests per its idempotency contract.
- Order refuses confirmation when reservation has not succeeded.
- Notification consumer handles a valid `OrderConfirmed` event.

Each unit test should focus on the component's behavior, using fakes for external contracts where appropriate.

### 9.2. Boundary Contract Tests

Contract tests verify implementations satisfy what consumers expect:

- Inventory adapter returns reservation IDs and errors according to convention.
- Order repository protects valid state transitions.
- Consumers handle expected event schemas and versions properly.
- Adapters for multiple providers satisfy the same interface if they are interchangeable.

Contract tests help confirm breaking a cycle did not alter collaboration semantics.

### 9.3. Integration Tests for Coordination Points

A new coordinator must be tested for key ordering and business branches:

- When stock reservation fails, the order confirmation step is not called.
- When stock reservation succeeds and confirmation succeeds, the workflow completes.
- When a later step fails, compensating actions are initiated per policy.
- Uncertain timeout outcomes are queried before retrying.
- Workflows can resume after process manager restarts if they are long-running.

### 9.4. Verifying the Dependency Graph After Refactoring

After fixes, rebuild the graph and confirm:

- No reverse edges form cycles within the targeted scope.
- Business modules do not import unnecessary infrastructure implementations.
- Interfaces reside where ownership is clear.
- The composition root wires implementations.
- No new service locator or callback hides an equivalent cycle.

An acyclic graph alone does not prove good design. Also inspect responsibilities, semantics, and flow comprehensibility.

## 10. Controlled Refactoring Process

When encountering a dependency cycle, you can follow this sequence:

1. **Isolate the cycle:** list components and edges forming the loop; note the dependency type.
2. **Verify the reason for each edge:** find calls, imports, data, events, or configs creating the relationship.
3. **Identify owners:** determine which component owns the relevant data and invariants.
4. **Classify behavior:** decide whether behavior belongs to one domain or multi-step coordination.
5. **Choose how to break the loop:** move responsibility, define ports/abstractions, extract a coordinator, or use events when appropriate.
6. **Design minimal contracts:** pass only needed data, avoiding leaking internal models.
7. **Migrate edge by edge:** update implementations and clients in small steps.
8. **Test:** run unit, contract, and integration tests for affected boundaries.
9. **Check the graph:** confirm the cycle is eliminated without introducing a new cycle.
10. **Update documentation:** describe new responsibilities, coordination flow, and error handling.

When refactoring a live system, temporary compatibility adapters can be maintained to migrate clients in phases. However, transitional adapters need a removal plan; kept long term, they can become a new circular dependency point.

## 11. Counterproductive Ways to Break Cycles

### 11.1. Creating a God Coordinator

Putting every behavior into one large coordinator may remove direct dependency edges, yet concentrates all rules into a single class. The result is a component hard to change, hard to test, and a bottleneck.

Keep the coordinator at the workflow level. Move local rules back to their owning domains.

### 11.2. Creating an Unowned Shared or Common Module

Putting interfaces, models, and helpers into a shared module can reduce imports between the original two modules. But if the shared module holds concepts from multiple domains, every module depends on it and changes there propagate widely.

Use shared modules only for genuinely shared, stable concepts with independent semantics. Contracts specific to one client should stay near that client or the module owning that need.

### 11.3. Using Events to Hide a Mandatory Call

If A emits an event and waits for B's reply to continue, yet lacks workflow state or tracking, the flow can become harder to investigate than a direct call. Use events when asynchrony makes sense and tracking, retries, and idempotency are in place.

### 11.4. Using Lazy Injection or Service Locators to Defer Errors

Deferred initialization mechanisms can work around a specific technical limitation, but do not change ownership or dependency relationships. If A still needs B and B still needs A, the architectural cycle has not been broken.

### 11.5. Splitting Interfaces Without Moving Responsibilities

Creating two small interfaces whose implementations still call each other back can merely make the cycle harder to see. Inspect both the source-code graph and execution flow plus data ownership.

## 12. Post-Cycle-Breaking Evaluation Checklist

- [ ] Has the original cycle been documented with clear dependency directions?
- [ ] Were source-code, instantiation, runtime, data, and workflow cycles distinguished?
- [ ] Is each business rule placed in the component owning the data and invariants?
- [ ] Do multi-domain coordination behaviors have a clear coordination point?
- [ ] Does the coordinator only orchestrate without absorbing local rules?
- [ ] Do components depend on stable contracts rather than concrete implementations?
- [ ] Does the composition root wire implementations without creating reverse references?
- [ ] Do events have clear semantics, termination conditions, idempotency, and retry mechanisms?
- [ ] Are long-running state and compensating actions persisted durably when the workflow requires them?
- [ ] Do unit, contract, and integration tests cover the changed boundaries?
- [ ] Is the post-refactor graph free of unintended cycles?
- [ ] Do documentation and diagrams explain the new business flow?

**Conclusion:** Breaking dependency cycles should begin with root causes and ownership. If a rule belongs to one component, move that responsibility to its rightful place. If multiple components must coordinate a workflow, extract a use case or coordinator to drive steps through clear contracts. Dependency Inversion, dependency injection, and events can help reorganize dependency direction, but they do not replace defining responsibilities. When the dependency graph no longer contains unintended loops and the business flow remains explainable, testable, and recoverable, the system becomes easier to change and maintain.
