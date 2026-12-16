# Distinguishing Local Code Smells from Architectural Boundary Problems

A long method, a class with too many responsibilities, or a duplicated block of code can usually be understood by reading a relatively small area of code. However, when a change in **Billing** forces **Orders**, **Checkout**, **Reports**, and **Notifications** to all change together, the root cause may lie at the boundaries between modules: internal data is accessed across modules, dependencies point in the wrong direction, modules call one another in cycles, or no single place owns a business rule.

This is where we need to distinguish **local code smells** from **architectural boundary problems**. The two can be related, yet their diagnosis and refactoring scope differ. Splitting a long method may improve readability without fixing the fact that every module depends on one another's database tables. Conversely, introducing a new interface between two packages will not automatically fix a long method or an uncohesive class.

This lesson belongs to the **Module Boundaries** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them with context, tests, and metrics, and then choose an appropriate refactoring technique. This lesson widens the lens from a single method/class to **ownership boundaries, contracts, and dependencies between modules**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish symptoms residing inside a single method/class from symptoms caused by relationships between modules.
- Explain **module boundaries** in terms of ownership, cohesion, coupling, public contracts, and dependency direction.
- Identify when one module directly accesses internal data or implementation details of another module.
- Distinguish module boundaries, package/folder boundaries, layer boundaries, and service/process boundaries.
- Recognize dependency cycles, shared database coupling, distributed monoliths, and overly wide APIs.
- Design small, use-case-driven public APIs using appropriate DTOs/commands/queries/events while keeping implementations internal.
- Apply Dependency Inversion, facades/adapters, anti-corruption layers, and modular monoliths when backed by evidence.
- Write architecture tests, contract tests, and integration tests to protect boundaries.
- Use change coupling, dependency graphs, fan-in/fan-out, public API size, and change history as supporting signals.
- Avoid turning every boundary issue into microservices or creating excessive interfaces/indirection layers.

## 2. Local Symptoms vs. Architectural Boundary Symptoms

A **local code smell** can usually be observed within a localized area of code:

- **Long Method:** a method contains too many steps, branches, or mixed levels of abstraction to follow easily.
- **Large Class:** a class has too many responsibilities or too many reasons to change.
- **Duplicate Code:** the same logic/knowledge is repeated in multiple locations.
- **Feature Envy:** a method uses another object's data/behavior more than that of its own class.
- **Divergent Change:** one class changes for multiple independent kinds of requirements.
- **Shotgun Surgery:** one change forces edits across many classes/modules in many places.
- **Message Chains:** a caller navigates deeply through multiple intermediate objects.
- **Inappropriate Intimacy:** one component knows or modifies too much of another component's internal details.

An **architectural boundary problem** usually requires examining relationships between modules:

- Module A imports internal classes of B instead of using a published contract.
- A reads tables or ORM entities owned by B directly.
- A schema change in B forces unrelated modules to change.
- A and B depend on each other circularly, making independent build/test/release difficult.
- Every module edits the same table or a shared set of constants.
- A public API exposes too many implementation details, binding consumers tightly.
- A cross-module workflow lacks a clear owner.
- Services separated into distinct processes must be deployed, started, and rolled back together due to tight synchronous calls.

### 2.1. Quick Distinction Table

| Observation | Initial Scope | Diagnostic Question |
| --- | --- | --- |
| Method has 80 lines and many branches | Method/class | Are there multiple distinct steps or responsibilities? |
| One class changes for tax, email, and PDF | Class/module | Which reasons to change are independent? |
| Two modules import each other's internals | Module relationship | Are there stable contracts and a clear dependency direction? |
| Multiple modules query the same Orders table | Data boundary | Who owns the order schema and invariants? |
| Changing a field in Billing breaks 12 modules | Change propagation | Do consumers depend on internal details? |
| Two packages form an import cycle | Dependency graph | Can the contract live with a more stable owner? |
| One module calls 5 others to finish a task | Workflow | Is this valid orchestration or scattered ownership? |

**Do not slap on an architectural label from a single snippet.** A long chain might only be a local issue inside a mapper. A module with many dependencies might be a valid application orchestrator. Read callers, contracts, data, and change history.

## 3. What Is a Module Boundary?

A module is a region of code with **defined responsibilities and contracts**, allowing internals to change without requiring consumers to know every detail. A module boundary is not just a folder or namespace. It is expressed through:

1. **Ownership:** which module owns the rules, data, and state?
2. **Public contract:** what are consumers allowed to request, and what guarantees do they receive?
3. **Encapsulation:** which details are kept internal?
4. **Dependency direction:** who depends on whom, and in which direction?
5. **Change boundary:** to what extent can internal changes remain contained within the module?
6. **Test boundary:** which contracts can be verified without booting the entire system?

For example, the Orders module can own order status and its transitions. Billing owns payments/refunds. Notifications owns how notifications are sent. Checkout orchestrates the user journey but should not update payment columns or order statuses via direct SQL.

### 3.1. Folders Do Not Automatically Create Boundaries

The following layout might only be file grouping:

~~~text
src/
  orders/
  billing/
  notifications/
~~~

If `orders` directly imports `billing/internal/refund-table.ts`, and `notifications` updates `orders/order_entity` via the ORM, the folders have not achieved encapsulation.

A real boundary requires **import rules and usage contracts**. These can be enforced with package exports, dependency rules, code reviews, and architecture tests.

### 3.2. Module Boundaries Do Not Necessarily Mean Microservices

Orders, Billing, and Notifications can run inside the **same process and the same deployment** while maintaining explicit public APIs, one-way dependencies, and separately owned data. This is the modular monolith style.

Splitting into separate processes/services is an additional decision about operations, networking, deployment, consistency, and reliability. You do not need to turn every package with a smell into a microservice.

## 4. Running Scenario: Modules Editing the Same Order

Suppose a commerce system has four modules:

| Module | Responsibilities It Might Own |
| --- | --- |
| **Orders** | Order lifecycle, status, and cancellation/completion conditions |
| **Billing** | Captures, refunds, payment transactions |
| **Notifications** | Email/SMS/push and notification templates |
| **Checkout** | Receiving requests, coordinating order placement, and displaying results |

An initial implementation might let every module import the `OrderEntity` ORM model directly:

~~~typescript
// Billing module: directly accesses Orders' entity.
import { OrderEntity } from "../orders/internal/order.entity";

async function refundOrder(orderId: string): Promise<void> {
  const order = await OrderEntity.findOneBy({ id: orderId });
  if (!order) throw new Error("Order not found");

  if (order.status !== "CANCELLED") {
    throw new Error("Order is not cancelled");
  }

  order.paymentStatus = "REFUNDED";
  await order.save();
}
~~~

~~~typescript
// Notifications module: also reads the persistence model directly.
import { OrderEntity } from "../orders/internal/order.entity";

async function notifyCancelled(orderId: string): Promise<void> {
  const order = await OrderEntity.findOneBy({ id: orderId });
  if (!order) throw new Error("Order not found");

  await sendEmail(order.customerEmail, "Order cancelled");
}
~~~

~~~typescript
// Checkout module: updates status directly via the ORM.
import { OrderEntity } from "../orders/internal/order.entity";

async function cancelFromCheckout(orderId: string): Promise<void> {
  const order = await OrderEntity.findOneBy({ id: orderId });
  if (!order) throw new Error("Order not found");

  order.status = "CANCELLED";
  await order.save();
}
~~~

All three modules know:

- Orders' ORM entity structure.
- Status and payment status field names.
- How to load and save the entity.
- Parts of the cancellation rules.
- The relationship between cancellation and refunds/notifications.

If Orders changes how it stores status, multiple modules can break. If cancellation conditions change, those places can drift out of sync. This is **boundary coupling**, not merely a class with too many lines.

### 4.1. Observable Failure Signals

- Checkout updates status directly without invoking domain transitions.
- Billing both processes refunds and mutates order status.
- Notifications loads the entire entity just to get email and order ID.
- Billing's tests have to initialize Orders' ORM model.
- An Orders table migration breaks Notifications tests.
- One change to cancellation rules requires editing three modules.

These signals point to **unclear ownership** and overly broad inter-module contracts.

## 5. Distinguishing Ownership from Technical Access

One module can read information from another module without owning that information. Distinguish:

- **Read contract:** which data is a consumer allowed to read, in what shape, and with what freshness?
- **Command contract:** what action is the consumer requesting?
- **Ownership:** which module holds decision authority and protects invariants?
- **Persistence access:** who is allowed to read/write tables and schemas directly?

For example, Notifications needs the customer's email and name to build a message. It can receive an `OrderCancelledNotice` DTO or read a published projection. It does not need permission to mutate order status.

Billing needs to know which orders are eligible for refund under payment policy. It does not need permission to write `OrderEntity.status = "CANCELLED"`.

### 5.1. Single Source of Truth Ownership Rule

An important domain state should have one authoritative owner. If both Orders and Billing are allowed to write order status, contradictory states can appear in the system.

This does not mean a database can only have one table or only one module may run queries. Read replicas, projections, or materialized views can exist. However, **write paths and state-transition rules** require clear ownership.

### 5.2. A Shared Database Is Not Inherently Wrong

A modular monolith can share one physical database. Risk arises when every module freely queries/updates each other's tables, depends on internal columns and constraints, or co-defines the same rules.

You can share a physical database/schema at the infrastructure level while preserving ownership through repository/API boundaries, DB permissions, migration ownership, and architecture tests. When splitting into services, a shared database across services usually undermines independent deployability and scaling; evaluate carefully.

## 6. Designing a Module's Public API

A module should expose **use-case-oriented capabilities**, rather than exposing full entities and repositories.

For example, Orders exposes:

~~~typescript
export type CancelOrderCommand = Readonly<{
  orderId: string;
  actorId: string;
  reason: string;
  idempotencyKey: string;
}>;

export type CancelOrderResult =
  | Readonly<{
      accepted: true;
      state: "CANCEL_REQUESTED";
    }>
  | Readonly<{
      accepted: false;
      reason:
        | "NOT_FOUND"
        | "FORBIDDEN"
        | "NOT_CANCELLABLE";
    }>;

export interface OrdersCommands {
  requestCancellation(
    command: CancelOrderCommand
  ): Promise<CancelOrderResult>;
}
~~~

Consumers can request cancellation through the contract. Orders is responsible for:

- Validating the current state.
- Checking actor authorization.
- Checking state-transition preconditions.
- Persisting state/intent consistently.
- Preventing duplicate requests per contract.
- Returning a result the consumer can understand.

Consumers do not need to import `OrderEntity`, know column names, or assign status directly.

### 6.1. Query Contracts for Presentation Data

~~~typescript
export type OrderSummary = Readonly<{
  orderId: string;
  displayStatus: string;
  customerEmail: string;
}>;

export interface OrdersQueries {
  getSummary(
    orderId: string,
    actorId: string
  ): Promise<OrderSummary | null>;
}
~~~

This is a projection tailored to reading needs. It grants no authority to modify the entity. If Notifications needs email and order ID, it can receive a notice event or call an authorized query; choose based on consistency and product requirements.

### 6.2. Do Not Export Internal Entities Just for Convenience

~~~typescript
// Overly broad contract if OrderEntity is an implementation detail.
export { OrderEntity } from "./internal/order.entity";
export { OrderRepository } from "./internal/order.repository";
export { OrderStatusColumn } from "./internal/order.schema";
~~~

Once these are exported, consumers can start relying on constructors, fields, ORM methods, and schemas. Later, replacing persistence with an API/event becomes harder because you inadvertently created a public contract.

## 7. Placing Code on the Right Side of the Boundary

A structure can be organized as:

~~~text
orders/
  public/
    commands.ts
    queries.ts
    events.ts
  internal/
    domain/
      order.ts
      order-policy.ts
    application/
      cancel-order.ts
    infrastructure/
      order-repository.ts
      order-mapper.ts
  index.ts

billing/
  public/
    refund-port.ts
  internal/
    refund-policy.ts
    payment-provider-adapter.ts
  index.ts

notifications/
  public/
    order-events.ts
  internal/
    email-adapter.ts
    templates/
  index.ts
~~~

This is just one example. A codebase might use package exports, namespaces, source sets, or another module system. What matters is that consumers import only the **public entry point**; `internal/` is not an API for arbitrary use.

### 7.1. Public APIs Should Be Small Enough Yet Meaningful

If Orders exports 70 entities, enums, repositories, and helpers, consumers have too many choices and easily depend on details. If it exports only a single `process(data: unknown)` method, the contract is too vague.

A good API makes clear:

- What does the consumer want to accomplish?
- What are the minimal inputs and field meanings?
- What are the possible results and errors?
- Which side effects are guaranteed?
- How do idempotency, versioning, and authorization work?
- Can the returned data be stale or is it committed state?

### 7.2. Internal Does Not Mean Untestable

Modules still need unit tests for internal classes. Encapsulation restricts **consumers depending on implementation**, not internal testing. Architecture tests can ensure other modules do not import `orders/internal/**`.

## 8. Dependency Direction: Who Should Depend on Whom?

Dependency direction should reflect ownership and contract stability. An example:

~~~text
Checkout ───────► Orders public API
    │
    └───────────► Billing public API (if the use case needs it)

Orders internal ─────► domain / repository port
Billing internal ────► payment provider port
Notifications internal ─► email provider port

Orders internal ─────► Notifications event contract
Notifications does not import Orders internal
Billing does not write Orders persistence
~~~

Modules can run in the same process, yet code dependencies maintain a clear direction.

### 8.1. Dependency Inversion Principle

A business module should not depend directly on volatile infrastructure details when it can depend on an appropriate stable contract.

For example, Orders defines the `OrderRepository` port needed by its use cases; an ORM adapter implements that port. Or an application boundary exposes `OrdersCommands` for Checkout to call. Exactly where an interface lives depends on who owns the contract; there is no rule that every interface must sit in an `interfaces` folder.

### 8.2. Do Not Use Interfaces as a Fig Leaf

If Orders exports:

~~~typescript
interface OrderRepository {
  saveRawSql(sql: string): Promise<void>;
}
~~~

the interface still exposes persistence details. A good abstraction must express a **meaningful capability**, rather than merely renaming a concrete dependency.

### 8.3. Avoid Inverted Dependencies Through Shared Utilities

A `CommonUtils` package can gradually import Orders, Billing, and Notifications to provide helpers for all of them. When that happens, the utility package becomes aware of every domain. Keep shared libraries at a low level and free of reverse dependencies into feature modules.

## 9. Dependency Cycles and Their Consequences

A dependency cycle can appear:

~~~text
Orders ─────► Billing
  ▲             │
  │             ▼
Notifications ◄─┘
~~~

For example, Orders imports Billing to issue refunds; Billing imports Orders to update status; Notifications imports both to read entities and check conditions. Building each module separately becomes harder, test fixtures grow complex, and a change in one module propagates around the cycle.

### 9.1. Why Are Cycles Dangerous?

- There is no clear dependency order.
- One module cannot swap its implementation without understanding reverse consumers.
- DI wiring can form object initialization cycles.
- Build graphs and test isolation become harder.
- Internal types tend to get exposed just to break the cycle.
- Ownership of business rules becomes ambiguous.

### 9.2. How to Break a Cycle

Do not merely move imports into dynamic imports or use a service locator. Identify **who owns each action/rule**:

- Orders owns order status and transitions.
- Billing owns the refund workflow.
- Orders can emit `OrderCancellationRequested` or send a command asking Billing to refund via an explicit contract.
- Billing returns a result or emits `RefundCompleted` if consumers need it.
- Notifications receives normalized events instead of reading entities.

You can use an application orchestrator at a higher layer to call ports, or event contracts to reduce direct dependencies. Choose based on consistency and failure semantics, not merely to make the graph cycle-free.

### 9.3. Not Every Runtime Loop Is an Import Cycle

A workflow can call A, then B, then come back to A via events; that is a runtime relationship. A dependency cycle in source code is a separate issue. You can design valid runtime choreography while keeping source dependencies unidirectional through event contracts.

## 10. Distinguishing Layer Boundaries from Module Boundaries

A system can be organized by layers:

~~~text
presentation/
application/
domain/
infrastructure/
~~~

These are layer boundaries. However, if every domain class across all features sits inside `domain/` and imports one another freely, ownership between Orders and Billing remains unclear.

A module-oriented structure:

~~~text
orders/
  presentation/
  application/
  domain/
  infrastructure/

billing/
  presentation/
  application/
  domain/
  infrastructure/
~~~

lets each capability have its own layers. No single layout fits every codebase; what must be protected is that **modules do not arbitrarily access another module's internal layers**.

### 10.1. Layering Does Not Automatically Create Encapsulation

`OrdersController` might import `BillingRepository` even though both sit outside domain or follow layer order. The dependency still crosses module boundaries. Architecture rules need to check both **modules** and **layers**.

### 10.2. Do Not Over-Layer Small Modules

A small module might not need four layers, multiple interfaces, and factories. Use just enough structure to clarify ownership and change. A module with a few pure functions can still be a good module.

## 11. Bounded Contexts and Business Vocabulary

In a large system, the same words—"customer," "status," "payment"—can carry different meanings across domains.

- Orders cares about order lifecycle status.
- Billing cares about capture/refund status.
- Shipping cares about handoff/delivery status.
- Notifications cares about delivery/send status of messages.

If one shared `Status` enum serves everyone, consumers can misinterpret a state. A **Bounded Context** defines the meaning and owner of a model within a domain.

### 11.1. Shared Kernels Have Costs

Truly stable value objects like `CurrencyCode` or `Money` can be shared if semantics match and ownership is clear. However, a `shared-domain` package containing `OrderStatus`, `PaymentStatus`, `ShipmentStatus`, `CustomerStatus`, and every policy can become a **God Module**.

Share a concept only when contexts genuinely share the same semantics. Using the same word does not prove they share the same model.

### 11.2. Anti-Corruption Layer

If Billing integrates with a provider using statuses like `CAPTURED_OK` and `REVERSAL_PENDING`, an adapter can map them to Billing's internal concepts. Orders never needs to import the provider's statuses. An Anti-Corruption Layer prevents external schemas from distorting a module's model.

## 12. Commands, Queries, and Events: Ways Modules Communicate

Not every cross-module call should be an event. Choose the communication style by requirements.

| Communication Style | Fits When | What to Clarify |
| --- | --- | --- |
| **Synchronous command/API** | Caller needs the result to proceed immediately | Timeouts, errors, idempotency, consistency |
| **Query/read API** | Consumer needs authorized data | Freshness, projection, authorization |
| **Domain/integration event** | Consumers react after an event has occurred | Versioning, duplicate delivery, ordering |
| **Shared immutable value** | Same concept with stable semantics | Owner, compatibility |
| **Direct internal import** | Only within module internals | Do not leak to external consumers |

### 12.1. Example Cancellation Flow

~~~mermaid
sequenceDiagram
    participant C as Checkout
    participant O as Orders
    participant B as Billing
    participant N as Notifications

    C->>O: requestCancellation(command)
    O->>O: validate authorization and state
    O-->>C: CANCEL_REQUESTED
    O-->>B: OrderCancellationRequested event
    B->>B: apply refund policy
    B-->>N: RefundCompleted / RefundFailed event
    N->>N: send appropriate notification
~~~

This diagram illustrates an event-driven option. Real systems might use synchronous calls, outbox, sagas, or a workflow orchestrator. Publishing an event must not be treated as proof that Billing has already refunded.

### 12.2. An Event Is Not a Command

`OrderCancellationRequested` announces an occurrence/intent under a defined contract. `RefundPayment` is a command telling Billing to perform an action. The two concepts can differ in authorization, retries, responses, and postconditions. Name them clearly so consumers do not confuse "requested" with "completed."

### 12.3. Consistency and Eventual Consistency

When Billing processes asynchronously via events, refund status may update later. The UI must show `REFUND_PENDING` or an appropriate state rather than claiming `REFUNDED` as soon as Orders accepts cancellation. If the business requires a synchronous outcome, design the API/transaction accordingly.

## 13. Shared Databases and Schema Ownership

A sign of weak boundaries is multiple modules reading/writing the same table directly:

~~~sql
-- Billing updates the Orders table itself.
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :order_id;
~~~

~~~sql
-- Notifications directly queries multiple internal columns.
SELECT id, internal_status_code, customer_email, payment_state
FROM orders
WHERE id = :order_id;
~~~

SQL itself is not wrong. The issue is **which module owns the table, columns, and invariants**. If Billing can alter Orders' status, Orders is no longer the sole owner of transitions.

### 13.1. Reducing Coupling While Sharing a Database

- Designate one module as owner of each schema/table and its migrations.
- Consumers access data via public queries/commands or managed read projections.
- Use DB permissions to restrict write paths if infrastructure supports it.
- Do not let ORM entities become public contracts.
- Create views/read models for consumers needing aggregated data.
- Test migrations and consumer contracts.
- Track cross-schema queries and why they exist.

### 13.2. Read Replicas and Projections

Notifications may need `orderId`, `customerEmail`, `displayStatus`. A projection containing just those fields can fit better than loading the full entity. Projections can be stale; the contract must state freshness expectations and how missing data is handled.

### 13.3. Do Not Duplicate Data Arbitrarily

A module can maintain a snapshot or projection for performance and ownership. However, copying the entire Orders table into Billing and updating it independently can create two sources of truth. Define which data is a snapshot, who updates it, versioning, and reconciliation.

## 14. Modular Monolith vs. Distributed Monolith

A modular monolith can have:

- One deployment/process.
- One physical database.
- Modules with distinct public APIs.
- Unidirectional source dependencies.
- Clear schema/behavior ownership.
- Tests enforcing import rules.

A distributed monolith can have:

- Multiple services/processes.
- Synchronous network calls for every small step.
- Lockstep releases/deployments because contracts change together.
- A shared database or cross-service transactions.
- A minor network blip failing the entire workflow.
- Unclear ownership even though code lives in separate repositories.

**Splitting processes does not automatically create good boundaries.** A modular monolith can have better boundaries than tightly coupled microservices.

### 14.1. When Should You Consider Splitting Services?

Consider it only when supported by needs and evidence such as:

- Substantially different scaling/availability requirements.
- Sufficiently independent ownership, release lifecycle, and operations teams.
- Contracts that are stable and versionable.
- Capability to handle timeouts, retries, duplicate messages, and eventual consistency.
- Clear data ownership and migrations.
- Appropriate observability, tracing, alerting, and operations.

Do not extract a service just to fix an import cycle or a Large Class.

## 15. Overly Wide APIs and Implementation Leakage

A module can expose too much:

~~~typescript
export interface OrdersModule {
  getOrderEntity(id: string): Promise<OrderEntity>;
  getRepository(): OrderRepository;
  getDatabaseConnection(): DatabaseConnection;
  updateStatusDirectly(id: string, status: string): Promise<void>;
  requestCancellation(command: CancelOrderCommand):
    Promise<CancelOrderResult>;
}
~~~

Consumers can take the path of least resistance—grabbing the entity or connection and mutating it directly. The API grants **too much power and internal knowledge**.

A narrower public contract:

~~~typescript
export interface OrdersCommands {
  requestCancellation(
    command: CancelOrderCommand
  ): Promise<CancelOrderResult>;
}

export interface OrdersQueries {
  getSummary(
    orderId: string,
    actorId: string
  ): Promise<OrderSummary | null>;
}
~~~

When a new use case needs an extra capability, add a specific contract. Do not open up all internals just because one current consumer wants access to a field.

### 15.1. DTOs Do Not Automatically Form Good Boundaries

A DTO can still carry an entire object graph, database fields, internal enums, and mutable references. Renaming `OrderEntity` to `OrderDto` does not reduce coupling if the DTO simply mirrors the internal schema. Design DTOs around **consumer needs and stable contracts**.

### 15.2. Versioning and Backward Compatibility

Public APIs/events used by consumers may need to preserve compatibility. When adding fields, changing enums, or changing result semantics, consider older consumers, event replay, and data migrations. Internal refactoring does not automatically permit breaking public contracts.

## 16. Dependency Cycles: Controlled Detection and Resolution

An import graph might look like:

~~~text
checkout ──► orders
orders ────► billing
billing ───► orders
notifications ──► orders
~~~

The Orders ↔ Billing cycle warrants investigation. It can be broken by:

- Moving a **stable contract** to the module that properly owns the behavior.
- Using an event contract if the consumer only needs to react to an occurrence.
- Lifting orchestration to an application layer authorized to call both ports.
- Extracting genuinely stable shared values without moving policies into `common`.
- Using an adapter to map between the two models.

### 16.1. Avoid Creating `Common` Just to Break Every Cycle

Moving `Order`, `Payment`, `RefundPolicy`, and `OrderRepository` into `common` can make the cycle vanish at the import level while leaving ownership tangled. The `common` package becomes a central hub aware of every domain.

Move shared types/values into a lower-level module only when their semantics are independent, stable, and do not depend on feature modules.

### 16.2. Dependency Graphs Should Have Clear Direction

Not every project must be a strict global DAG across every layer, yet **public module boundaries** should avoid cycles that blur ownership. If runtime requires callbacks, events, or reverse ports, source dependencies can still be organized around contracts on a stable side.

## 17. Architecture Tests Protecting Boundaries

Unit tests verify internal behavior. Architecture tests verify **structural rules** such as:

- `orders/internal/**` cannot be imported from `billing/**`.
- `billing/**` cannot write directly to the Orders schema.
- `domain/**` does not import ORMs, web frameworks, or provider SDKs.
- No dependency cycles between feature modules.
- Public exports contain only approved contracts.

An illustrative test using hypothetical import rules:

~~~typescript
// Pseudocode: exact API depends on your architecture testing tool.
describe("module boundaries", () => {
  it("does not allow consumers to import orders internals", () => {
    expectImportRule({
      from: ["src/billing/**", "src/notifications/**"],
      to: ["src/orders/internal/**"],
      allowed: false
    });
  });

  it("keeps domain independent of persistence framework", () => {
    expectImportRule({
      from: ["src/**/domain/**"],
      to: ["typeorm", "prisma", "sequelize"],
      allowed: false
    });
  });
});
~~~

`expectImportRule` is only pseudocode, not a built-in Jest function. Use real tools such as ESLint import restrictions, dependency-cruiser, Nx module boundaries, or ArchUnit for your stack. Configure paths/aliases accurately and verify the rule catches violating imports.

### 17.1. Architecture Tests Do Not Prove Ownership Is Right

An import rule can pass while the public API remains overly wide or multiple modules write to the same table. Combine contract reviews, schema ownership, change history, and integration tests.

### 17.2. Start with High-Value Rules

You do not need to forbid every cross-import immediately. Start with key invariants: internal modules cannot be imported, domain does not depend on infrastructure, no cycles between feature modules, or only one module may write a schema.

## 18. Contract Tests and Integration Tests

When a module publishes an API, contract tests verify:

- Valid and invalid inputs.
- Result/error semantics.
- Authorization and tenant scope.
- Side effects and idempotency.
- Versioning/backward compatibility.
- No implementation details leaking outside the contract.

Integration tests verify adapters, databases, event brokers, or providers working together in an appropriate environment.

### 18.1. Unit Tests Do Not Replace Contract Tests

A fake `OrdersCommands` can always return success. Passing Checkout unit tests does not prove the real Orders implementation checks permissions, state, and idempotency. Write contract tests for the Orders API implementation.

### 18.2. Contract Tests Do Not Always Require Calling Production Providers

You can use provider sandboxes, official fixtures, or mock servers to validate schemas. However, if the contract depends on real behaviors like idempotency or timeout semantics, write suitable integration/reliability tests; mocks do not prove external behavior completely.

### 18.3. Consumer-Driven Contracts

When multiple consumers depend on an API, document the exact fields/results each consumer relies on. The provider module runs those contract checks before making changes. Be careful not to let consumers impose implementation details outside the public API.

## 19. Measuring Risk at Boundaries

| Signal | Interpretation | Limitations |
| --- | --- | --- |
| **Dependency cycles** | Modules depend circularly; ownership may be unclear | Some runtime callbacks do not mean source cycles |
| **Change coupling** | Two modules often change in the same ticket | Public contract changes may legitimately need coordination |
| **Cross-module imports** | Consumers use internal types | Some shared types may be legitimately published |
| **Public API size** | Many exported classes/fields | Broad APIs may be needed for platforms/plugins |
| **Fan-in/fan-out** | Dependency degree of a module | Orchestrators can legitimately have high fan-out |
| **Shared table writes** | Multiple owners updating the same data | Check schema/transaction ownership |
| **Build/test coupling** | Changing one module triggers tests in many modules | Integration tests may naturally span the system |
| **Contract churn** | API changes frequently, forcing consumer edits | Real domain requirements might simply be evolving |
| **Deployment coupling** | Services must always release together | Could reflect release process rather than code alone |
| **Synchronous call depth** | Workflow calls multiple services sequentially | Not every call chain is wrong |
| **Error propagation** | One module's failure fails multiple modules | Distinguish intended failure domains |
| **Data duplication** | Multiple modules store copies of the same data | Snapshots/projections can be intentional design |

There is no universal threshold such as "fan-out above 5 is bad architecture." Metrics surface candidates; verify **impact on change, ownership, and reliability**.

### 19.1. Change-Coupling Table by Ticket

| Ticket | Orders | Billing | Notifications | Checkout |
| --- | --- | --- | --- | --- |
| Change Orders internal ORM column | Yes | Yes | Yes | Yes |
| Add payment provider | No | Yes | No | Possibly via wiring |
| Update email template | No | No | Yes | No |
| Change cancellation condition | Yes | Yes via contract/event | Yes if copy changes | Yes if UI changes |
| Change public `OrderSummary` API | Yes | Possibly | Possibly | Yes |

If changing an internal Orders ORM column forces edits across every module, the boundary may be leaking. If changing a cancellation condition coordinates Orders, Checkout, and Notifications because the contract/result genuinely changed, that can be intentional cross-module change.

## 20. Local Smells Can Exist Inside Good Boundaries

An Orders module with an explicit public API can still contain:

- `OrderCancellationService` with a Long Method.
- `OrderManager` as a Large Class.
- Two copies of the same cancellation policy.
- A Feature Envy method misplaced in an internal presenter.

Those smells should be refactored **inside Orders**. There is no need to alter the public API if contracts and ownership are already right.

Conversely, a small, readable class might directly import Billing's internal entity. Clean local code does not prove good boundaries.

### 20.1. Two-Level Diagnosis

| Level | Evidence | Typical Refactorings to Consider |
| --- | --- | --- |
| Method | Many steps, branches, temp variables | Extract Function, Decompose Conditional |
| Class | Multiple reasons to change | Extract Class, Move Method |
| Module | Multiple consumers depend on internals | Public API, facade, adapter, encapsulation |
| Dependency graph | Cycles, inverted dependencies | Dependency inversion, contract extraction |
| Data ownership | Multiple modules write the same state | Command ownership, repository boundary, events |
| Distributed workflow | Network coupling, cascading failures | Outbox, idempotency, orchestration/choreography |

Do not jump straight from a Long Method to microservices. Choose the smallest level that addresses the proven root cause.

## 21. Step-by-Step Boundary Refactoring

### Step 1 — Pick a Specific Coupling Change

For example: changing the `orders.internal_status_code` column forces edits in Billing and Notifications. Use a real ticket rather than starting with an abstract goal like "clean up modules."

### Step 2 — Identify Data and Behavior Owners

Who owns transition decisions? Who writes state? Who only reads? Who owns the schema? If ownership is unclear, clarify it before building facades.

### Step 3 — Inventory All Consumers

Find internal imports, cross-schema queries, ORM relationships, events, jobs, plugins, and public APIs. Check out-of-repo consumers if the contract is published externally.

### Step 4 — Lock Down Current Contracts with Tests

Characterization tests for behavior, contract tests for public APIs, integration tests for persistence/events. Record errors, side effects, ordering, and versions.

### Step 5 — Create Use-Case-Oriented Public APIs

Instead of exporting entities, build narrow commands/queries/events or projections. Do not replace it with a generic `process(anything)` or `getEntireAggregate()`.

### Step 6 — Migrate One Consumer at a Time

Billing uses a refund command/port; Notifications consumes events/projections; Checkout calls the Orders API. Keep compatibility adapters if needed.

### Step 7 — Block Old Internal Access Paths

After migrating consumers, add architecture rules forbidding internal imports or out-of-owner schema writes. Without rules, old patterns can creep back in.

### Step 8 — Handle Consistency and Failures

If switching synchronous calls to events, define pending states, duplicate delivery, ordering, retries, dead-letter handling, and reconciliation. Do not treat publishing an event as business completion.

### Step 9 — Re-Measure Change Propagation

Test a ticket changing an internal column, swapping a provider, and changing a policy. Which consumers still have to change? Which changes represent genuine coordination?

### Step 10 — Stop at a Sufficiently Clear Modular Boundary

Do not create microservices or extra abstractions once public APIs and ownership solve the problem. Keep the system as simple as possible while meeting change and reliability requirements.

## 22. Common Techniques and Applicability Conditions

| Technique | When Useful | What to Avoid |
| --- | --- | --- |
| **Extract Class / Move Method** | Local class/method bundles multiple responsibilities | Splitting by line count rather than ownership |
| **Facade** | Consumers need a stable API instead of multiple internal calls | Facade exposing entire entities/repositories |
| **Adapter / Anti-Corruption Layer** | External schema/semantics differ from domain | Putting domain business logic in the wrong owner's adapter |
| **Dependency Inversion** | Business module depends on infrastructure details | Meaningless interfaces |
| **Split Interface** | Consumers need only a subset of capabilities | Fragmented interfaces without use cases |
| **Event / Outbox** | Consumers react after changes and tolerate eventual consistency | Using events to dodge contracts or skip error handling |
| **Read Projection** | Consumers need display/aggregated data | Creating an unmanaged second source of truth |
| **Modularization** | Boundaries needed within the same process | Renaming folders without enforcing dependencies |
| **Strangler migration** | Incrementally migrating consumers off legacy APIs | Maintaining two unsynchronized write paths |
| **Microservice extraction** | Ownership, operations, scale, and failure boundaries justify it | Extracting solely to fix an import cycle or local smell |

### 22.1. Facades Are Not a Cure-All

A good facade offers a meaningful contract and hides details. A facade merely forwarding 30 entity getters/setters may be a Middle Man. Design around use cases, not around the full internal structure.

### 22.2. Events Do Not Replace Ownership

If Notifications receives `OrderCancelled`, it should not write back to Orders' status. Events only communicate occurrences/intent per contract. Owners remain responsible for state and invariants.

### 22.3. You Do Not Need Microservices for Dependency Inversion

A TypeScript interface within the same process can create a boundary. Network calls add timeouts, retries, security, and operational overhead; add them only with good reason.

## 23. Common Boundary Design Mistakes

### Mistake 1 — Exporting Entire Domain Entities

Consumers import entities, setters, and repositories; implementations accidentally become contracts. Export needed use-case/query DTOs instead of internals.

### Mistake 2 — Shared Database Allowing Any Module to Write Any Table

Clear ownership disappears; one module can bypass another module's invariants. Restrict write ownership, use APIs/commands and projections.

### Mistake 3 — Creating `common` to Solve Every Dependency Cycle

`Common` becomes a God Module. Push only genuinely shared, stable values/contracts down to lower layers.

### Mistake 4 — Putting Interfaces on the Implementation Side

If domain imports an interface residing in infrastructure and that interface depends on ORM types, dependency inversion exists in name only. Place contracts where consumers/owners need them; do not let implementations dictate domain language.

### Mistake 5 — DTOs Copying the Database Schema Verbatim

DTOs still tie consumers to columns and internal enums. Design projections around consumer needs and public semantics.

### Mistake 6 — One Module Mutating Another Module's State

Billing edits `Order.status`; Notifications edits `Payment.status`. Send commands to the owner rather than writing data across boundaries.

### Mistake 7 — Too Many Synchronous Network Calls

One request chaining 8 services sequentially amplifies latency and cascading failures. Re-evaluate batching, projections, async workflows, or ownership; do not blindly convert everything to events.

### Mistake 8 — Unversioned, Non-Idempotent Events

Consumers receive duplicates or older schemas, causing repeated side effects. Include event IDs, schema versions, idempotency, and a compatibility strategy.

### Mistake 9 — Architecture Tests Checking Only Folders

Folders do not block internal imports if aliases or alternate paths remain allowed. Check the actual import graph and enforce rules in CI.

### Mistake 10 — Using Overly Broad Interfaces

An `OrdersModule` exposing DB connections, repositories, and every entity forces consumers to depend on too much. Split commands/queries/capabilities by need.

### Mistake 11 — Using Overly Tiny Interfaces

Creating an interface for every getter or private function complicates the dependency graph. Expose only contracts meaningful to consumers.

### Mistake 12 — Switching Synchronous Calls to Events Without Updating UX/State

The UI might claim a refund succeeded before Billing has processed it. Model pending/failed states and ways to query status.

### Mistake 13 — Ignoring Historical Data

v1 events or older records can still be replayed. Keep versioned decoders/adapters and migration plans before dropping schemas.

### Mistake 14 — Calling Every Multi-Module Change Shotgun Surgery

Changing a public contract can legitimately require multiple consumers to update. Distinguish real contract changes from coupling caused by internal access.

### Mistake 15 — Extracting Microservices Before Logical Boundaries Exist

If every service still shares a database and calls each other synchronously for every minor operation, the system can become a distributed monolith. Clarify module ownership before splitting processes.

## 24. Practice Exercises

### Case A — Local Long Method or Module Boundary?

A 90-line method in Orders orchestrates state checks, order persistence, and emitting an event through a public port.

**Hint:** Likely a local Long Method. Extract functions/steps if it improves readability; there is no evidence yet for splitting modules or services.

### Case B — Another Module Reads an ORM Entity

Billing imports `orders/internal/order.entity` solely to read `orderId` and `customerId`.

**Hint:** Internal details leaked. Use a query DTO or suitable command/event; keep schema ownership and check authorization.

### Case C — Multiple Modules Update the Same State

Checkout changes `Order.status`, Billing changes `Payment.status`, Notifications changes `Order.notificationStatus`.

**Hint:** Identify the owner of each state. Notifications can own its own delivery status; it should not write Order state directly. Orders owns Order transitions.

### Case D — One `CommonStatus` for Every Domain

Order, Payment, Shipment, and Notification all use the enum `PENDING`, `DONE`, `FAILED`.

**Hint:** Identical labels do not prove identical semantics. Inspect transitions, owners, retries, and lifecycles; separate statuses per bounded context if semantics differ.

### Case E — Dependency Cycle Between Orders and Billing

Orders calls Billing for refunds; Billing calls Orders to change status.

**Hint:** Orders owns order transitions; Billing owns refunds. Consider application orchestration or event/command contracts to break the source cycle while keeping consistency explicit.

### Case F — Shared Database with Clear Schema Ownership

All modules run on one database, yet only Orders migrates/writes Orders tables; consumers read published projections.

**Hint:** This can be a modular monolith with sensible boundaries. There is no need to split physical databases just to achieve encapsulation.

### Case G — Changing One Column Breaks 12 Modules

Every module queries `orders.internal_status_code`.

**Hint:** Change coupling and schema leakage. Create public queries/events with semantic statuses; migrate consumers and add architecture rules.

### Case H — Notifications Receives Events Early/Late

Orders returned `CANCEL_REQUESTED`; Billing has not refunded yet; Notifications wants to send an "order refunded" email.

**Hint:** Event semantics must distinguish cancellation requested from refund completed. Do not infer Billing state merely from Orders changing state.

### Case I — Separate Services Still Deployed Together

Orders and Billing are two services, yet every release requires simultaneous deployment, shared DB transactions, and frequent back-and-forth calls.

**Hint:** Signs of a distributed monolith. Evaluate contracts, ownership, data coupling, and failure boundaries; do not judge solely by process count.

### Case J — Public API Has 80 Exports

Consumers can import entities, repositories, ORM enums, helpers, and raw database connections.

**Hint:** The API is too broad. Classify exports into commands, queries, DTOs/events, and internals; audit consumers before narrowing to avoid breaking contracts.

### Case K — Event Schema Changes

Orders changes v1 event `status` to v2 `orderState`, while older consumers still replay from queues.

**Hint:** Version events and maintain decoders/compatibility. Do not drop v1 merely because the producer now emits v2.

### Case L — A Module with High Fan-Out

Checkout calls Orders, Billing, Inventory, and Shipping to coordinate checkout.

**Hint:** High fan-out can be valid for an application orchestrator. Check whether it accesses internals or holds other modules' policies; review timeouts and compensation.

### Case M — Architecture Tests Pass While API Still Leaks

There are no imports of `internal/**`, yet Orders exports `OrderEntity` and every consumer calls setters.

**Hint:** Import rules alone are insufficient. Check public exports and semantics; narrow the API to commands/queries and protect state transitions.

### Case N — Extracting a Microservice to Fix a Large Class

A 1,200-line `OrderManager` is moved intact into its own service while keeping the database shared.

**Hint:** Process scope changed, responsibilities did not. Analyze local smells and ownership first; separate policies/adapters within the module before considering service extraction.

## 25. Module Boundary Evaluation Checklist

- [ ] I know which module owns the data, rules, and transitions under discussion.
- [ ] I distinguish local code smells from cross-module coupling.
- [ ] I inspect callers, import graphs, schema access, tickets, and tests rather than concluding from folders.
- [ ] Consumers depend only on meaningful public contracts.
- [ ] Internal entities, ORM models, and repositories are not exported arbitrarily.
- [ ] Read models/DTOs contain only the data consumers need and state freshness guarantees.
- [ ] Commands, queries, and events are distinguished by side effects and postconditions.
- [ ] Dependency direction has a clear rationale; no uncontrolled cycles exist.
- [ ] Each module has a clear owner for schemas and write paths.
- [ ] Domain does not depend on frameworks/databases/providers unnecessarily.
- [ ] Shared types share semantics and clear ownership without turning into a God Module.
- [ ] Events have versions, idempotency, and appropriate duplicate/retry handling.
- [ ] Architecture tests verify real import rules.
- [ ] Contract/integration tests protect authorization, errors, side effects, and compatibility.
- [ ] I distinguish modular monoliths from distributed monoliths.
- [ ] I do not extract microservices solely to fix a local smell.
- [ ] I do not create facades/interfaces that merely forward internal details.
- [ ] I treat change coupling, dependency graphs, and API size as signals, not condemnation thresholds.
- [ ] I have migration plans for APIs, events, and historical data.
- [ ] After refactoring, internal changes propagate less to unrelated consumers while behavior remains accurate.

## 26. Conclusion

**Local code smells and architectural boundary issues are related, yet each must be diagnosed at the right scope.** A Long Method may need Extract Function; a class with multiple reasons to change may need Extract Class. However, when multiple modules access internal entities, write the same state, or depend on each other circularly, the problem lies in ownership, public contracts, and dependency direction.

Start with the question: **"Who owns these rules and data, and what contract do consumers actually need?"** Use module APIs, DTOs, commands/queries/events, adapters, and architecture tests to protect boundaries when supported by evidence. Keep a modular monolith when it meets requirements; extract processes only when ownership, consistency, scaling, and operations justify it. Success means **an internal change stays with its owner**, while consumers continue working through clear, verified contracts.
