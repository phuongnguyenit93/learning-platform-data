# Detecting Circular Dependencies Across Classes, Packages, and Modules

## Lesson Objectives

In the **Module Boundaries** chapter, one design signal worth watching for is a **circular dependency**: component A needs B, while B also needs A, directly or through a chain of other components. For example, `EnrollmentService` calls `PaymentService` to capture fees, while `PaymentService` calls back into `EnrollmentService` to read or update the enrollment status. When two packages import each other, changing, testing, initializing, and deploying them can become unpredictable.

Circular dependencies can appear at multiple levels:

- **Class:** two classes reference or call each other in a dependency direction.
- **Package:** packages import each other's APIs or data types.
- **Module:** two features/modules both require each other's internals, causing architectural boundaries to lose independence.

Not every bidirectional relationship in data is a bad architectural dependency. Two entities can reference each other in a domain model; one module can emit an event to which another module reacts. What needs investigation is **dependency direction, ownership, lifecycle, and reasons to change**. A cyclic import graph, a recursive call stack, and a reactive event loop are three related phenomena, but they are not identical.

This lesson belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to evaluate responsibility and maintainability using context, tests, and metrics. For circular dependencies, we will learn how to build a dependency graph, find strongly connected components, identify risky cycles, and choose an appropriate refactoring technique.

After this lesson, you will be able to:

- Distinguish circular dependencies at the class, package, and module levels from bidirectional data relationships and intentional recursion.
- Turn imports, API calls, and runtime dependencies into a **directed graph** to find cycles.
- Read SCC (Strongly Connected Components) results and identify groups of components that cannot be separated into a DAG-shaped dependency order.
- Distinguish type-only dependencies from runtime dependencies while recognizing the limitations of static analysis tools.
- Verify impact across builds, module initialization, test setup, change propagation, deployment, and business ownership.
- Choose among **Move Method, Extract Interface/Port, Dependency Inversion, Mediator/Application Service, Domain Event, Composition**, or keeping a bidirectional relationship when it makes sense.
- Design architecture tests to prevent new cycles and contract/integration tests to protect behavior after refactoring.
- Present decisions based on evidence rather than relying solely on import counts or a single tool warning.

## 1. What Is a Circular Dependency?

A dependency is represented by a directed arrow: A depends on B if A needs B to compile, initialize, or fulfill its responsibility.

Example:

```text
EnrollmentService ───────► PaymentService
PaymentService    ───────► EnrollmentService
```

We have a cycle:

\[
EnrollmentService \rightarrow PaymentService \rightarrow EnrollmentService
\]

If another component sits in between:

```text
CourseModule → EnrollmentModule → BillingModule → CourseModule
```

this is still a circular dependency, even though no pair of files directly imports each other in both directions.

### A Cycle Is Not Necessarily an Execution Loop

It is necessary to distinguish:

| Phenomenon | What Happens | Primary Risk |
| --- | --- | --- |
| **Dependency cycle** | A needs B, B needs A via imports, types, APIs, or runtime references | Coupling, build order, initialization, change propagation |
| **Call cycle / recursion** | A calls B, B calls back into A at runtime | Unbounded recursion, stack overflow, hard-to-follow control flow |
| **Object reference cycle** | Object A holds a reference to B, B holds a reference to A | Lifecycle, serialization, ownership; does not automatically cause a memory leak |
| **Event feedback cycle** | An event from A causes B to emit another event that triggers A again | Repeated processing, duplicate side effects, unsafe retries |
| **Data relationship cycle** | Two entities have a bidirectional relationship in the domain | State synchronization, persistence mapping, aggregate boundaries |

A package can have circular imports without creating call recursion. Conversely, two services that do not import each other directly can still create a feedback loop through a message broker. **Name the problem accurately before choosing a fix.**

## 2. Three Dependency Levels to Inspect

### 2.1. Class-Level

Two classes can depend on each other via:

- A constructor accepting the other class.
- A field holding a reference to the other class.
- A method calling a method on the other class.
- A callback, listener, or function passed back.
- A static method or singleton called from both sides.
- A subclass and base class referencing each other back through protected APIs or helpers.

Example:

```ts
class Enrollment {
  constructor(
    readonly id: string,
    private readonly payment: Payment
  ) {}

  confirm(): void {
    this.payment.capture(this);
  }

  markPaid(): void {
    // Simplified example: update the enrollment's payment status.
  }
}

class Payment {
  capture(enrollment: Enrollment): void {
    // Payment knows the Enrollment class directly.
    enrollment.markPaid();
  }
}
```

`Enrollment` holds `Payment`, while `Payment` accepts `Enrollment` and calls back into it. Both classes are sharing responsibility for confirming and recording payment.

### 2.2. Package-Level

A package may consist of multiple files, and the cycle only appears when all imports are aggregated:

```text
packages/enrollment/
  EnrollmentService.ts ─────► packages/payment/

packages/payment/
  PaymentService.ts ────────► packages/enrollment/
```

Reading file by file, the imports might look small and reasonable. But looking at the package level, the two packages can no longer be changed independently.

### 2.3. Module-Level

At the architectural level, features/modules can form cycles:

```mermaid
flowchart LR
    C["CourseModule"] --> E["EnrollmentModule"]
    E --> B["BillingModule"]
    B --> C
```

A module can contain multiple packages and classes. Module cycles are usually more severe because they affect:

- Business ownership.
- Build and release boundaries.
- Team organization.
- Dependency injection and runtime configuration.
- The ability to replace a module with an adapter or deploy it independently.

**Do not judge severity solely by the number of nodes.** A two-class cycle might just be a valid relationship within an aggregate; a two-module cycle can break deployment boundaries or data ownership.

## 3. Modeling Dependencies as a Directed Graph

To detect cycles, turn components into **nodes** and dependency relationships into **edges**.

- A node can be a class, file, package, module, or service.
- Edge `A → B` means A needs B.
- A cycle exists if there is a path from A back to A.
- A self-loop is a node depending on itself through a relationship recorded by the tool.

Example:

```mermaid
flowchart LR
    A["Enrollment"] --> B["Payment"]
    B --> C["BillingPolicy"]
    C --> A
```

Here, no pair A/B has a direct bidirectional import, yet the three nodes form a cycle.

### A Dependency Graph Is Not a Call Graph

An edge can appear because of:

- Importing a type or value.
- Declaring an interface that extends another interface.
- Constructor injection.
- Using a public API.
- Reading configuration or using a service locator.
- Registering a handler by string name.
- Publishing/subscribing to events.
- Calling over HTTP, RPC, or a message broker.

Import analysis tools often see only a subset of these relationships. When building a graph, record the **edge type** explicitly so every dependency is not lumped into a single category.

### Example Edge Table

| Source | Target | Dependency Type | Evidence |
| --- | --- | --- | --- |
| EnrollmentApplication | PaymentPort | Compile-time interface | Type/interface import |
| PaymentAdapter | PaymentProviderSDK | Runtime implementation | Value import |
| CompositionRoot | EnrollmentApplication | Construction | Object instantiation |
| PaymentAdapter | EnrollmentApplication | Should not exist in target design | Reverse import needing investigation |
| EnrollmentHandler | EnrollmentConfirmed event | Event contract | Event publish |

This table helps separate **intended dependencies** from **misdirected dependencies**.

## 4. Finding Cycles and Strongly Connected Components

A group of nodes is a **strongly connected component (SCC)** if every node in the group has a path to every other node in the group. An SCC with two or more nodes represents a circular dependency group; a single node also forms a cycle if it has a self-loop.

Example:

```mermaid
flowchart LR
    subgraph SCC["One SCC: cannot be ordered into a DAG internally"]
      A["Enrollment"] --> B["Payment"]
      B --> C["Billing"]
      C --> A
    end
    D["Reporting"] --> A
```

`Reporting` depends on the SCC but has no path back to `Reporting`, so it does not belong to that SCC.

### Why Are SCCs Useful?

A "cycle detected" report usually lists a single path. An SCC reveals the **actual circularly linked component group**, helping define the scope that needs examination. One SCC can contain multiple different cycles; fixing a single edge can break multiple cycles at once.

### Algorithms

Tarjan's or Kosaraju's algorithms can find SCCs in time:

\[
O(V + E)
\]

where:

- `V`: number of nodes.
- `E`: number of edges.

This complexity works well for large dependency graphs. However, **algorithm output is only as accurate as the input graph**. If the graph is missing dynamic imports, runtime registries, or event dependencies, SCC analysis cannot detect those cycles.

## 5. Running Example: Enrollment and Payment

An online learning platform has a use case for confirming an enrollment after capturing payment. Illustrative rules:

1. Only an enrollment in `PENDING` status can be confirmed.
2. The system needs to check the amount and currency according to the contract.
3. A payment transaction must have an idempotency key so retries do not charge twice.
4. Only after confirming a valid payment result does the enrollment transition to `CONFIRMED`.
5. Payment failures must not be treated as successes.
6. Payment status and enrollment status must stay synchronized according to the chosen consistency mechanism.
7. Data writes can fail partially; a transaction or compensating process must be defined.

This is an architectural example for learning, not a real-world payment policy.

### 5.1. Design with a Circular Dependency

```ts
// enrollment/enrollment-service.ts
import { PaymentService } from "../payment/payment-service";

export class EnrollmentService {
  constructor(
    private readonly paymentService: PaymentService
  ) {}

  async confirm(enrollmentId: string): Promise<void> {
    const enrollment = await this.load(enrollmentId);

    await this.paymentService.capture(enrollment);

    await this.markConfirmed(enrollmentId);
  }

  async markPaid(enrollmentId: string): Promise<void> {
    await this.markConfirmed(enrollmentId);
  }

  private async load(id: string) {
    // Load enrollment data.
    return { id, amountVnd: 250_000 };
  }

  private async markConfirmed(id: string): Promise<void> {
    // Update enrollment status.
  }
}
```

```ts
// payment/payment-service.ts
import { EnrollmentService } from "../enrollment/enrollment-service";

export class PaymentService {
  constructor(
    private readonly enrollmentService: EnrollmentService
  ) {}

  async capture(
    enrollment: { id: string; amountVnd: number }
  ): Promise<void> {
    // Call payment gateway, omitted.
    await this.enrollmentService.markPaid(enrollment.id);
  }
}
```

`EnrollmentService` imports `PaymentService`; `PaymentService` imports `EnrollmentService` back. Moreover, both are capable of changing enrollment state:

- `EnrollmentService.confirm()` calls capture and then marks confirmed itself.
- `PaymentService.capture()` also calls `markPaid()` to change the status.

There is a risk of **two places co-owning the same state transition**, along with an unclear execution order: `markPaid()` may run before `confirm()` proceeds to run `markConfirmed()` again.

This code snippet only illustrates the cycle and overlapping responsibilities. It is not a safe way to process payments.

### 5.2. What Makes This Cycle Concerning?

- Changing Enrollment status may force changes to PaymentService.
- Changing payment rules may force changes to EnrollmentService.
- Unit tests for each service must mock or instantiate the other service.
- The dependency injection container may hit an initialization cycle.
- It is hard to determine where responsibility lies for retries, idempotency, and partial failures.
- A small change can force both modules to be released together.

**Import count is not the only root cause.** The core issue is that Payment needs to understand and drive Enrollment's internals, while Enrollment also depends on Payment's concrete implementation.

## 6. Clarify Ownership Before Breaking the Cycle

Before refactoring, answer:

- Who owns the **enrollment lifecycle**?
- Who owns the **payment transaction**?
- Who decides when a payment transaction qualifies an enrollment for confirmation?
- Who owns the idempotency key and retry state?
- If payment succeeds but updating the enrollment fails, who handles it?
- If the enrollment is cancelled while payment is in flight, what does the contract require?
- Can both operations live inside the same database transaction?

An illustrative responsibility table:

| Capability | Appropriate Owner | Should Not Be Split |
| --- | --- | --- |
| `PENDING`/`CONFIRMED`/`CANCELLED` status | Enrollment domain | Payment does not mutate internal fields directly |
| Capture/refund and transaction status | Payment domain | Enrollment does not know vendor SDKs/protocols |
| Decision for the confirm-enrollment use case | Application workflow | Do not let two services both complete the transition |
| Data storage and transactions | Persistence/unit of work | Do not assume two databases are atomic together |
| Capture retry/idempotency | Payment boundary | Do not retry by unconditionally creating a new transaction |

A cycle can be broken by **placing the workflow at an orchestration layer**, so each domain only exposes meaningful behavior of its own.

## 7. Refactoring with an Application Service as Coordinator

One option is to let an application service coordinate both modules. The two modules do not call each other; they only provide the required capabilities.

### 7.1. Port Defined by Caller Needs

```ts
// application/ports/payment-gateway.ts
export type CapturePayment = Readonly<{
  enrollmentId: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

export type PaymentResult =
  | Readonly<{
      status: "CAPTURED";
      paymentId: string;
    }>
  | Readonly<{
      status: "DECLINED";
      reason: string;
    }>;

export interface PaymentGateway {
  capture(command: CapturePayment): Promise<PaymentResult>;
}
```

The port describes what the use case needs: send a capture request with explicit data and receive a typed result. It does not expose the provider's SDK.

### 7.2. Enrollment Domain Retains Control Over Its Own State Transitions

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

class Enrollment {
  constructor(
    readonly id: string,
    readonly amountVnd: number,
    private status: EnrollmentStatus
  ) {}

  getStatus(): EnrollmentStatus {
    return this.status;
  }

  confirmAfterPayment(): void {
    if (this.status !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }
    this.status = "CONFIRMED";
  }
}
```

The `confirmAfterPayment()` method protects internal transitions. Callers are not allowed to mutate `status` via a public setter.

### 7.3. Application Workflow Coordinates

```ts
interface EnrollmentRepository {
  findById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

class ConfirmEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly payments: PaymentGateway
  ) {}

  async execute(
    enrollmentId: string,
    idempotencyKey: string
  ): Promise<void> {
    const enrollment = await this.enrollments.findById(
      enrollmentId
    );

    if (enrollment === null) {
      throw new Error("ENROLLMENT_NOT_FOUND");
    }

    if (enrollment.getStatus() !== "PENDING") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    const payment = await this.payments.capture({
      enrollmentId: enrollment.id,
      amountVnd: enrollment.amountVnd,
      idempotencyKey
    });

    if (payment.status !== "CAPTURED") {
      throw new Error("PAYMENT_DECLINED");
    }

    enrollment.confirmAfterPayment();
    await this.enrollments.save(enrollment);
  }
}
```

Here:

- The application workflow knows both capabilities because it owns the **coordinating use case**.
- Enrollment does not import PaymentService.
- The payment adapter does not import EnrollmentService.
- Payment receives a command containing the required data, not the entire Enrollment object.
- Only one place coordinates the step sequence.

**Important limitation:** this snippet still does not solve the case where capture succeeds but `save(enrollment)` fails. The idempotency key makes capture retries safe under the gateway's contract, but does not make two systems atomic by itself. Production requires an appropriate transaction, intermediate state, outbox/saga, or reconciliation/compensation process depending on the architecture.

## 8. Composition Root: Where Implementations Are Wired

Dependency direction after refactoring:

```mermaid
flowchart TD
    APP["ConfirmEnrollment<br/>Application use case"] --> REPO["EnrollmentRepository<br/>Port"]
    APP --> PORT["PaymentGateway<br/>Port"]
    SQL["SqlEnrollmentRepository<br/>Adapter"] -.implements.-> REPO
    VENDOR["VendorPaymentAdapter<br/>Adapter"] -.implements.-> PORT
    ROOT["Composition Root"] --> APP
    ROOT --> SQL
    ROOT --> VENDOR
```

The Composition Root may import concrete implementations and wire dependencies. This is an **intentional convergence point**; business modules should not import the Composition Root back.

Example:

```ts
const enrollmentRepository = new SqlEnrollmentRepository(db);
const paymentGateway = new VendorPaymentAdapter(paymentSdk);

const confirmEnrollment = new ConfirmEnrollment(
  enrollmentRepository,
  paymentGateway
);
```

If using a dependency injection container, the container still needs to be checked to avoid circular configurations. Turning an import cycle into a service locator cycle does not solve the ownership problem.

## 9. Dependency Inversion: Depending on the Right Abstraction

The **Dependency Inversion Principle (DIP)** helps invert dependency direction when a high-level business module needs a capability from infrastructure or another module.

Before:

```text
EnrollmentModule ─────► PaymentImplementation
PaymentModule    ─────► EnrollmentImplementation
```

After:

```text
EnrollmentApplication ─────► PaymentPort
PaymentAdapter         ─────► PaymentPort
CompositionRoot        ─────► EnrollmentApplication
CompositionRoot        ─────► PaymentAdapter
```

Both sides depend on a stable contract needed by the use case. Concrete implementations can change without forcing Enrollment to know the vendor.

### Where Should the Interface Live?

You do not always need a `common` package holding all interfaces. A port should live near the **consumer that owns the need** or in a clearly governed, stable contract module.

If `PaymentPort` is placed in PaymentModule while Enrollment must import PaymentModule to use it, the dependency graph may still reflect an unwanted direction. If both import a `shared` package containing every type, that package can turn into a **God Module**.

Ask:

- Who needs this capability?
- Who defines the meaning of the request/result?
- Who is responsible for versioning and compatibility?
- Does the port contain domain types not owned by the consumer?
- Does it create a reverse dependency via types or helpers?

## 10. Splitting Interfaces Is Not Enough If Runtime Still Calls Back

A cycle can disappear from the import graph while still existing at runtime:

```ts
interface EnrollmentLookup {
  findStatus(id: string): Promise<string>;
}

class PaymentService {
  constructor(private readonly lookup: EnrollmentLookup) {}

  async capture(id: string): Promise<void> {
    const status = await this.lookup.findStatus(id);
    // ...
  }
}
```

If `EnrollmentLookup` is implemented by an adapter that calls back into `EnrollmentService`, then **the runtime dependency may still loop back to Enrollment**. This is not necessarily wrong if the contract and ownership are clear, but it is no longer a completely decoupled system.

Distinguish:

- **Compile-time cycle:** circular import/interface dependencies.
- **Runtime object graph cycle:** injected objects forming a cycle.
- **Call-flow cycle:** within a use case, calls return to the originating component.
- **Business workflow cycle:** state/events loop back to trigger an earlier step.

A port can eliminate a compile-time cycle while leaving a runtime call path that needs review. **Do not claim all dependencies are broken just because imports are no longer circular.**

## 11. Domain Events: Decoupling Modules with Meaningful Messages

Another option is to emit an event when payment completes:

```ts
type PaymentCaptured = Readonly<{
  eventId: string;
  paymentId: string;
  enrollmentId: string;
  occurredAtUtcMs: number;
}>;

interface EventPublisher {
  publish(event: PaymentCaptured): Promise<void>;
}
```

The Payment module emits `PaymentCaptured`; the Enrollment module registers a handler to update status. Payment does not need to import Enrollment.

Conceptual flow:

```mermaid
sequenceDiagram
    participant P as Payment Module
    participant B as Event Bus
    participant E as Enrollment Module
    P->>B: PaymentCaptured
    B->>E: Deliver event
    E->>E: Validate transition and update enrollment
```

### Conditions So Events Do Not Become a New Cycle

- Event names express **something that already happened**, not vague commands.
- Consumers handle events idempotently using `eventId` or an appropriate business key.
- Retry and dead-letter strategies are in place.
- A correlation ID exists to trace the workflow.
- Handlers do not re-emit the same event causing themselves to process indefinitely.
- There is a consistent way to persist events and state changes, such as a transactional outbox when appropriate.
- It is clear whether eventual consistency is acceptable.

Domain events reduce direct coupling but **increase latency and observability complexity**. If a use case needs an immediate synchronous result, an application service calling a port may fit better.

## 12. Do Not Confuse an Event Cycle with a Dependency Cycle

Example:

```text
EnrollmentConfirmed
   ↓
NotificationRequested
   ↓
DeliveryFailed
   ↓
NotificationRetryRequested
   ↓
NotificationRequested
```

This can be a valid retry workflow if it has bounds, idempotency, and clear states. But if `DeliveryFailed` keeps producing `NotificationRequested` without a stopping condition, it becomes a **feedback loop**.

Check:

- Which events are facts and which are commands?
- Does any consumer emit a new event semantically identical to an earlier event?
- Are correlation/causation IDs present?
- Are there retry limits and backoff?
- Can an event be delivered multiple times?
- Do handlers have duplicate side effects?
- Can loops be detected through metrics and traces?

The import graph may contain no cycles, yet the system can still loop at runtime. **Static graph tools do not replace workflow testing.**

## 13. Package-Level: Finding Cycles Hidden by Barrel Exports

In TypeScript, barrel files (`index.ts`) often re-export many items. This is convenient for callers, but it can hide circular dependencies.

Example:

```ts
// enrollment/index.ts
export { EnrollmentService } from "./enrollment-service";
export type { Enrollment } from "./enrollment";
export { PaymentSummary } from "../payment";
```

```ts
// payment/index.ts
export { PaymentService } from "./payment-service";
export type { PaymentReceipt } from "./payment";
export { EnrollmentStatus } from "../enrollment";
```

Callers importing from a barrel assume they are using a public API. But if Enrollment's barrel re-exports Payment and Payment's barrel re-exports Enrollment, the package graph can form a cycle that is hard to spot.

### How to Investigate

- Search both direct imports and imports via `index.ts`.
- Check whether `export *` pulls in reverse dependencies.
- Separate type contracts into files/packages with clear ownership.
- Avoid having package A import package B's barrel when it only needs one small type.
- Check module initialization if barrels re-export runtime values.
- Do not replace every barrel with arbitrary deep imports if doing so breaks public APIs.

**Barrel exports do not cause cycles by themselves**; the problem is the actual dependency graph formed by the underlying re-exports and imports.

## 14. Type-Only Imports vs. Runtime Imports in TypeScript

TypeScript allows:

```ts
import type { EnrollmentSummary } from "./enrollment-types";
```

`import type` is erased from JavaScript output, so it usually avoids a runtime import edge. However, it still creates a **dependency at the type/build/tooling level** and can reflect that two modules know each other's internal structure.

Compare:

```ts
import type { Enrollment } from "../enrollment/enrollment";
import { PaymentStatus } from "../payment/payment-status";
```

- Type imports serve only type checking.
- Value imports can create runtime dependencies.
- Re-exports, decorator metadata, reflection, and compiler configuration can make runtime dependencies more complex.
- A type-only cycle may carry lower initialization risk, but still causes coupling, package organization issues, or boundary build problems.

Do not convert every import into `import type` to "delete a cycle" without checking the architecture. If Payment needs to know the entire `Enrollment` just to read two fields, the contract may be too wide; a small command DTO might fit better.

## 15. Module-Level: Checking Layer Dependency Direction

A layered architecture usually establishes dependency rules, for example:

```mermaid
flowchart TD
    UI["Presentation"] --> APP["Application"]
    APP --> DOMAIN["Domain"]
    INFRA["Infrastructure"] --> APPPORT["Application Ports"]
    INFRA --> DOMAIN
```

This diagram illustrates just one way to organize layers. The key point is that **dependency direction is explicitly defined**. For instance, domain should not import a controller or database SDK just to use a helper.

If the dependency graph has:

```text
Domain → Infrastructure → Application → Domain
```

then a cycle exists at the module/layer level. Even if every import compiles cleanly, the architecture may already be inverted.

### Questions When Reviewing Layers

- Does Domain import UI, frameworks, or infrastructure?
- Does Application depend on concrete adapters instead of ports?
- Does Infrastructure contain business rules because Domain calls back into it?
- Does one module directly call private helpers of another module?
- Is there a `shared` package that both domain and infrastructure depend on too broadly?
- Does the composition root live in the outermost layer and only wire dependencies?

A DAG-shaped dependency graph allows build ordering and clear understanding of dependency direction. **Not every architecture requires a single global DAG**; define which boundaries must remain acyclic according to the system's conventions.

## 16. Detection by Reading Code and Searching

Start from concrete signals:

- An `import` from a package/module that imports back.
- A constructor accepting a service from a module that calls back.
- An interface placed in the implementation package instead of on the consumer side.
- Cross re-exports in `index.ts`.
- Service locators or DI tokens referencing both modules.
- A handler/event listener calling back into the module that emitted the event.
- Callbacks passed across multiple layers to access internals.
- `instanceof`/type guards in multiple callers to handle circular mapping.

Illustrative search commands in a TypeScript repository:

```bash
rg -n "from ['\"]\.\./(enrollment|payment)" src
rg -n "import\(['\"]" src
rg -n "export \* from" src
rg -n "new (EnrollmentService|PaymentService)" src
```

These commands are only examples; adjust paths and syntax for the actual repository. **String search alone does not construct a dependency graph**: aliases, path mappings, package exports, generated code, and dynamic resolution may not show up completely.

## 17. Using Dependency Analysis Tools

Use tools appropriate for your language and build system to:

- List dependencies across files/packages.
- Find cycles and SCCs.
- Check dependency rules by layer.
- Export graphs for review.
- Set CI rules preventing new cycles.
- Distinguish runtime imports from type-only imports if the tool supports it.

For example, in the JavaScript/TypeScript ecosystem you might consider tools like dependency-cruiser or Madge; monorepos can use build-system module boundary rules. Choose based on accuracy, alias configuration, and repository integration.

### Read Tool Reports Carefully

A warning may come from:

- A type-only import.
- A barrel re-export.
- A test helper that only exists in the test environment.
- A generated file.
- A dynamic import.
- A package entry point.
- Code that runs only in build scripts.

Classify the edge before fixing it. Do not delete an import just to turn a report green if it is a necessary, clearly governed contract.

## 18. A Manual Procedure to Verify a Cycle

1. Pick the node to investigate, e.g., `EnrollmentModule`.
2. List the modules it imports or calls.
3. For each target module, trace dependencies leading back to the starting node.
4. Record the shortest path and the involved edges.
5. Classify each edge as type, runtime, construction, call, or event.
6. Find the actual consumers/callers of the APIs creating those edges.
7. Record the owner, reasons to change, and shared data.
8. Verify whether the cycle causes build, initialization, test, or change-propagation problems.
9. Choose an edge that can be inverted or removed while preserving the contract.
10. Re-run analysis and tests after refactoring.

### Recording Template

```text
Starting node:
  EnrollmentModule

Cycle:
  EnrollmentModule -> PaymentModule
  PaymentModule -> BillingModule
  BillingModule -> EnrollmentModule

Edge types:
  [compile-time / runtime / constructor / event]

APIs creating edges:
  [...]

Behavior owner:
  [...]

Verified impact:
  [build, test, initialization, co-change, deploy, runtime]

Planned edge to change:
  [...]

Contract to preserve:
  [...]

Tests:
  [...]

Unverified items:
  [...]
```

This template helps avoid generic conclusions like "two modules import each other so they must be split immediately."

## 19. Indicators of Dependency Cycle Impact

| Signal | What Can Happen | Needs Verification |
| --- | --- | --- |
| Hard-to-determine build order | Packages must compile together | Build graph and compiler config |
| Module initialization errors | Value imports read uninitialized bindings or unready exports | Actual runtime/module system |
| Hard-to-isolate unit tests | Instantiating a service pulls in an entire group of modules | Test setup and constructor graph |
| Change propagation | Changing a type/helper in A forces edits in B and C | Meaningful commit history |
| Leaked public API | Callers must import another module's internals | Public exports and consumers |
| Lockstep release/deploy | Modules cannot be versioned independently | Actual build/deploy pipeline |
| DI container fails to start | Service graph contains a cycle | Container diagnostics |
| Runtime recursion | Call flow loops back without a stopping condition | Stack traces/tracing |
| Event feedback loop | Handler re-triggers the prior flow | Event traces, retries, correlation |
| Hard to swap implementations | Consumers know each other's concrete classes | Ports, adapters, and dependency direction |

**A cycle does not automatically prove all of these consequences are happening.** Report only impacts that have been observed or have a clear technical path.

## 20. Distinguishing Harmful Cycles from Valid Bidirectional Relationships

### 20.1. Bidirectional Entities Within the Same Aggregate

An `Order` has `OrderLine` items, and each line might reference `Order` to read the order code. Bidirectional object relationships can be valid if lifecycle and persistence are managed properly. However, check:

- Who owns the lifecycle?
- Can a half-initialized state be created?
- Does serialization loop infinitely?
- Does the ORM require keeping both sides in sync?
- Is the aggregate boundary clear?

In many models, holding only an ID or one navigation direction is sufficient. Still, do not assume every object reference cycle must be eliminated.

### 20.2. Interface and Implementation

An infrastructure adapter implements a port in Application. The adapter imports the port, while Application only knows the port. That is dependency inversion, not a cycle, even though both participate in the same capability.

### 20.3. Event Publisher and Subscriber

A publisher does not need to import a subscriber if it only emits a contract event. The subscriber depends on the event schema. If the publisher imports the subscriber directly to call methods, the boundary is different.

### 20.4. Intentional Mutual Collaboration

Two classes may collaborate bidirectionally within an aggregate or state machine. Check whether they share the **same owner and lifecycle**, or if two independent modules are being forced together.

## 21. Breaking a Cycle with Move Method or Extract Class

If a method sits in the wrong place and creates a reverse edge, it can be moved to the owner of the data/behavior.

For instance, `PaymentService` calls `EnrollmentService.markPaid()` because Payment updates enrollment status itself. That decision can be moved to the application workflow, which already coordinates both.

If a single class contains both payment logic and enrollment logic, **Extract Class/Service** can separate responsibilities. Only split when business boundaries and ownership are clear; if the two new classes still import each other, you have only relocated the cycle.

### Checks After Move Method

- Does the method still need private fields of the old class?
- Did you have to add many getters just to move the method?
- Must callers now know the new concrete class?
- Did you create an all-knowing `Manager` or `Coordinator`?
- Do tests preserve results, errors, and side effects?

**Moving a method toward the data it uses most** can help, but you must consider business responsibility rather than just counting fields read.

## 22. Breaking a Cycle with Port/Adapter and Dependency Inversion

Use this when one module needs a capability from another module without depending on its implementation.

Process:

1. Identify which operation the consumer actually needs.
2. Define a small port in the consumer's language.
3. Put request/result types into a stable contract.
4. Make the adapter implementation depend on the port.
5. Wire the adapter into the consumer at the composition root.
6. Remove the reverse import between the two implementations.
7. Run contract and integration tests against the real adapter.

Do not create an interface just to rename a class. A port has value when it **protects a boundary of change** and limits what callers need to know.

## 23. Breaking a Cycle with Mediator or Application Service

If two modules must coordinate a workflow without controlling each other, an application service/mediator can serve as the coordinator.

```mermaid
flowchart TD
    CLIENT["Controller / Job"] --> USECASE["ConfirmEnrollment"]
    USECASE --> ENR["Enrollment Port"]
    USECASE --> PAY["Payment Port"]
    ENR -.implements.-> ENRADAPTER["Enrollment Adapter"]
    PAY -.implements.-> PAYADAPTER["Payment Adapter"]
```

A mediator fits when:

- A use case coordinates multiple domain capabilities.
- Step ordering and partial failures must be managed in one place.
- Modules should not import each other's implementations.
- Callers should not orchestrate multi-step workflows themselves.

Risks:

- The mediator bloats into a **God Object**.
- All business logic gets pushed into the application layer.
- Modules lose the ability to protect their own invariants.
- Dependencies remain circular if modules import the mediator back.

A mediator should **coordinate**, not replace domain ownership.

## 24. Breaking a Cycle with Domain Events or Messages

Events fit when consumers can process asynchronously or eventual consistency is acceptable.

Example:

- The Payment module emits `PaymentCaptured`.
- The Enrollment module receives it and confirms the enrollment.
- The Notification module receives the event and sends notifications.

Benefits:

- The producer does not need to import consumers.
- Consumers can be added without editing the producer if the event contract is stable.
- Deployment boundaries can be separated.

Trade-offs:

- Duplicate processing and idempotency.
- Event ordering.
- Event schema/versioning.
- Retries, dead-letter queues, and poison messages.
- Eventual consistency.
- Harder debugging without tracing/correlation.
- Requires outbox/inbox or reliable event storage where appropriate.

Do not use events just to replace a simple synchronous call. Event-driven architecture is not free and can introduce new **feedback cycles**.

## 25. Extracting a Shared Contract Module: When Is It Useful?

Sometimes two modules share a genuinely common schema or type. A small contract package can be extracted:

```text
enrollment-contract/
  EnrollmentId
  EnrollmentStatusSnapshot
  EnrollmentConfirmedEvent

enrollment/
  Domain
  Application
  Infrastructure

payment/
  Domain
  Application
  Infrastructure
```

Both Enrollment and Payment can depend on the contract if it belongs to a stable boundary with an owner. However, if `shared-kernel` gradually accumulates repositories, services, domain entities, helpers, and every enum, it can turn into a **God Package**.

Before creating a contract module, ask:

- Are the types genuinely shared by both consumers?
- Who owns the schema and decides versioning?
- Does the contract contain behavior or persistence details?
- Can a narrower request DTO be used instead of importing the full domain entity?
- Does changing the contract force all consumers to release together?
- Are you creating a package solely to make the dependency graph look cycle-free?

**A third package is only useful if it establishes a real boundary.**

## 26. Architecture Tests to Prevent Cycles from Returning

After breaking a cycle, add automated tests to enforce the architecture.

Tests can verify rules such as:

- Domain does not import Infrastructure.
- Application does not import Controllers.
- Enrollment does not import Payment implementations.
- Payment adapters depend only on Payment ports and vendor SDKs.
- Composition root is allowed to import implementations for wiring.
- Contract packages do not import feature modules back.

Dependency analysis tools in CI or build-system rules can be used. What matters is that rules **describe the desired boundaries**, rather than blindly banning all imports between two folders.

### Example Rules in Table Form

| Source | Allowed Dependencies | Forbidden Dependencies |
| --- | --- | --- |
| Domain | Domain contracts/values | Controllers, DB adapters, vendor SDKs |
| Application | Domain, application ports | UI frameworks, concrete infrastructure |
| Infrastructure | Ports, domain contracts, SDKs | Specific application implementations |
| Composition root | Application, infrastructure | Should not contain domain rules |
| Payment module | Payment domain/ports | Enrollment implementation |
| Enrollment module | Enrollment domain/ports | Payment implementation |

A good architecture test should report the **violating dependency path**, rather than just printing "cycle detected".

## 27. Testing After Refactoring: Behavior and Boundaries

### 27.1. Unit Test for the Use Case

```ts
test("confirms enrollment after payment capture succeeds", async () => {
  const enrollment = new Enrollment(
    "E-1",
    250_000,
    "PENDING"
  );

  const repository = {
    findById: async () => enrollment,
    save: async () => {}
  };

  const paymentGateway = {
    capture: async () => ({
      status: "CAPTURED" as const,
      paymentId: "PAY-1"
    })
  };

  const useCase = new ConfirmEnrollment(
    repository,
    paymentGateway
  );

  await useCase.execute("E-1", "IDEMPOTENCY-1");

  expect(enrollment.getStatus()).toBe("CONFIRMED");
});
```

This is Jest/Vitest-style pseudocode. Real tests should use fakes properly typed against the interfaces and verify save calls, idempotency keys, and errors.

### 27.2. Test When Payment Is Declined

```ts
test("does not confirm enrollment when payment is declined", async () => {
  const enrollment = new Enrollment(
    "E-2",
    250_000,
    "PENDING"
  );

  const repository = {
    findById: async () => enrollment,
    save: async () => {}
  };

  const paymentGateway = {
    capture: async () => ({
      status: "DECLINED" as const,
      reason: "INSUFFICIENT_FUNDS"
    })
  };

  const useCase = new ConfirmEnrollment(
    repository,
    paymentGateway
  );

  await expect(
    useCase.execute("E-2", "IDEMPOTENCY-2")
  ).rejects.toThrow("PAYMENT_DECLINED");

  expect(enrollment.getStatus()).toBe("PENDING");
});
```

### 27.3. Architecture Tests

Besides behavior tests, check the graph:

- No remaining import cycles between Enrollment and Payment.
- Adapters do not import Application implementations back.
- Composition root is where implementations are wired.
- No `index.ts` cross re-exports recreating the cycle.
- Any remaining type-only cycles are explicitly accepted and documented.

### 27.4. Integration Tests for Partial Failures

Unit tests do not prove two storage systems are atomic. Integration tests need to check:

- Capture succeeds, saving enrollment fails.
- Request retried after timeout.
- Two concurrent requests confirming the same enrollment.
- Event delivered twice.
- Consumer error handling and retries.
- Outbox written in the same transaction as business state if the architecture uses outbox.

**Do not claim refactoring guarantees transactionality solely because the import cycle disappeared.**

## 28. Other Code Smells That Often Co-Occur with Dependency Cycles

| Code Smell | Relationship | Signs to Investigate |
| --- | --- | --- |
| **Large Class** | One service holds responsibilities of two modules to avoid an import cycle | Too many reasons to change, fields, and collaborators |
| **Feature Envy** | Class in A deeply reads B's data and makes decisions itself | Should the method move to the owner or does it need its own policy? |
| **Shotgun Surgery** | Changing one domain forces edits across multiple packages in the SCC | Meaningful co-change, excluding formatting/migrations |
| **Duplicate Code** | Both sides duplicate validation to avoid calling each other | Same rule or only syntactic similarity? |
| **Long Method** | Multi-step workflow crammed into one method to dodge dependencies | Separate orchestration and domain behavior |
| **Inappropriate Intimacy** | Two modules know each other's fields and invariants | Using meaningful APIs or internal access? |
| **Middle Man** | Creating many wrappers just to break imports | Do wrappers protect real contracts? |
| **Premature Generalization** | Creating `common` or overly generic interfaces too early | Are there real consumers and capabilities? |

A cycle can be a **symptom** of unclear responsibilities. Removing an edge without addressing ownership may just add another indirection layer or duplicate logic.

## 29. Metrics and Evidence for Evaluation

| Metric | What It May Help Reveal | Limitations |
| --- | --- | --- |
| Number of SCCs with two or more nodes | Circular dependency groups | Depends on graph scope and edge types |
| Size of largest SCC | Scope of tightly coupled group | A large SCC may include low-impact edges |
| Number of cycles passing through a module | Module sitting on many circular paths | Cycle count can grow exponentially |
| In-degree / out-degree | Dependency level and consumer count | Does not prove misplaced responsibility by itself |
| Cross-importing packages count | Unclear package boundaries | Barrel/type-only imports can add noise |
| Concrete dependency count | Implementation coupling | A concrete type may be an intentional choice |
| Callers forced to mock both sides | Poor test isolation | Valid integration tests still involve multiple modules |
| Co-changed file count | Change propagation | Formatting/migration commits must be excluded |
| Build/test time | Impact on feedback loop | Must compare under the same environment |
| Initialization/DI errors | Runtime cycle risk | Not every cycle triggers this error |
| Fallback/`instanceof` count | Callers know too many variants | Could be valid exhaustive dispatch |
| Repeated event error count | Feedback cycles | Needs correlation and tracing to find root cause |

There is no universal threshold such as "an SCC over 5 nodes is a bug" or "two cross imports must be refactored immediately." Evaluate **edge type, responsibility, impact, and cost of change**.

## 30. Verified Refactoring Workflow

1. **Choose scope:** class, package, or module; do not mix import graphs with event graphs.
2. **Build the graph:** nodes, edges, and dependency types.
3. **Find SCCs/cycles:** record specific paths, self-loops, and intermediate nodes.
4. **Identify owners:** which module owns data, invariants, behavior, and lifecycle?
5. **Find callers and consumers:** public APIs, frameworks, plugins, dynamic imports, event handlers.
6. **Record impacts:** build, initialization, tests, co-change, deployment, runtime, or security.
7. **Pick an edge to break:** move method, narrow contract, add port, lift workflow to application service, event, or composition.
8. **Preserve contracts:** errors, results, ordering, side effects, transactions, retries, and idempotency.
9. **Refactor in small steps:** avoid changing API, persistence, and event schema simultaneously unless required.
10. **Run tests:** unit, contract, integration, architecture, and migration tests.
11. **Re-analyze the graph:** confirm the target cycle is gone, not merely moved into a barrel or runtime.
12. **Evaluate trade-offs:** are the new wrappers, shared packages, abstractions, and complexity worth it?
13. **Document unknowns:** dynamic dependencies, out-of-repo consumers, or unverified consistency.

### Pull Request Decision Template

```text
Scope:
  [class / package / module]

Cycle:
  A -> B -> C -> A

Edge types:
  [import value / type / constructor / call / event]

Evidence:
  [files, APIs, callers, tests, traces, co-change]

Ownership issue:
  A owns [...]
  B owns [...]
  Coordinating workflow [...]

Edge to change:
  [...]

Post-refactor design:
  [port / application service / event / composition /
   move method / keep intentional relationship]

Preserved contracts:
  [results, errors, ordering, side effects, consistency]

Tests:
  [unit / contract / integration / architecture]

Risks and limitations:
  [...]
```

## 31. Practice Exercise: Course and Notification

An online learning platform has two packages:

```ts
// course/course-service.ts
import { NotificationService } from "../notification/notification-service";

export class CourseService {
  constructor(
    private readonly notifications: NotificationService
  ) {}

  async publish(courseId: string): Promise<void> {
    const course = await this.load(courseId);
    await this.savePublished(courseId);
    await this.notifications.coursePublished(course);
  }

  async getCourseTitle(courseId: string): Promise<string> {
    // Fetch title, omitted.
    return "Software Design";
  }

  private async load(courseId: string) {
    return { id: courseId, title: "Software Design" };
  }

  private async savePublished(courseId: string): Promise<void> {
    // Save status.
  }
}
```

```ts
// notification/notification-service.ts
import { CourseService } from "../course/course-service";

export class NotificationService {
  constructor(private readonly courses: CourseService) {}

  async coursePublished(
    course: { id: string; title: string }
  ): Promise<void> {
    const title = await this.courses.getCourseTitle(course.id);
    // Send notification, omitted.
    void title;
  }
}
```

### Questions

1. Draw the dependency graph of the two packages and identify the cycle.
2. Distinguish the import cycle from the call cycle in the `publish` flow.
3. Why does `NotificationService` need `CourseService.getCourseTitle()` when the event/command already carries `title`?
4. Should `CourseService.publish()` call the notification service directly, or should it emit an event / let an application workflow coordinate?
5. If Notification only needs `CoursePublished` with `courseId`, `title`, and timestamp, where should the contract live?
6. If using events, how do you prevent sending duplicate notifications when an event is redelivered?
7. If keeping synchronous calls, can a `NotificationPort` be created around Course/Application's needs?
8. When Course saves successfully but Notification fails to send, how should business state be handled?
9. Write an architecture test forbidding `notification` from importing `course` implementation.
10. Give a valid reason why Notification might need to query Course after receiving an event, and how to place the boundary without creating a reverse dependency.
11. If a `shared` package contains all `CourseService` and `NotificationService` interfaces, why might that simply move the cycle into another module?
12. Write a step-by-step refactoring plan, listing tests and remaining risks.

### Reference Guidance

- The initial graph is `CourseService → NotificationService → CourseService`.
- In the `publish` flow, Course calls Notification; Notification calls back into Course to fetch the title. There is a risk of redundant queries and unnecessary coupling because the payload already contains `title`.
- If the event payload already has enough data, Notification does not need to import Course to re-query. Event contracts should carry only the data consumers need, without exposing the entire domain entity.
- If fresher data or post-event authorization checks are needed, Notification can use a query port defined around its own needs; permissions and freshness must be checked.
- Orchestration can live in a `PublishCourse` application use case or use events/outbox depending on consistency requirements.
- Consumers should be idempotent by event ID or business key; retries/dead-lettering and observability are needed.
- If Course is already published but the email fails, do not automatically roll back publishing just because of email failure; apply an appropriate retry/notification-status policy.
- Architecture tests should verify dependencies at the package/module level, not only a single file.
- Do not create `shared` just to dump every interface; contracts need clear owners, versions, and scope.

## 32. Takeaways

**A circular dependency is a directed relationship forming a path back to the originating component.** It can occur across classes, packages, or modules; it can also exist at runtime via calls, DI, or events even when the import graph does not show it completely.

Before refactoring, ask:

1. **At what level is the cycle, and what dependency types are its edges?**
2. **Are both sides sharing a valid contract, or do they know too much about each other's implementations?**
3. **Who owns the state, invariants, and workflow?**
4. **Can we invert direction with a port, lift orchestration to an application service, use events, or use composition?**
5. **Does the refactoring preserve errors, side effects, transactions, retries, and consistency?**
6. **Do architecture tests and integration tests prevent the cycle from returning?**

The goal is not to eliminate every bidirectional relationship or create one `common` package for everything. The goal is **clear dependency direction, proper ownership, verified elimination of risky cycles, and expressing necessary collaborations through meaningful contracts**.
