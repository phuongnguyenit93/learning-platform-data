# Terminology and learning sequence from identifying dependencies to improving design

## Lesson objectives

In the **Loose Coupling** principle, the goal is to reduce ripple effects when one component changes while keeping collaboration contracts between components clear. A system still needs components to depend on and call each other; good design keeps those dependencies small in scope, explicitly expressed, and passing across stable boundaries.

After this lesson, you can:

- Distinguish dependency, degree of coupling, and cohesion of a component.
- Recognize signs that a component depends too deeply on another component's implementation details.
- Explain the role of encapsulation, abstraction, Dependency Inversion Principle (DIP), and Dependency Injection (DI).
- Choose an improvement sequence from dependency mapping to boundary testing.

## 1. Foundational terminology

| Term | Meaning | Guiding question |
|---|---|---|
| Component | A unit with a relatively clear responsibility, such as a class, module, package, or service. | What is this component responsible for? |
| Dependency | A relationship in which one component needs another component to compile, run, or complete its work. | What does A need to know or use from B? |
| Coupling | The degree to which components are bound to each other. Tighter coupling makes changes in one place more likely to force changes elsewhere. | If B changes, must A change or be re-tested? |
| Cohesion | The degree to which responsibilities inside a component serve a single purpose together. | Do the functions inside A belong to the same responsibility? |
| Contract | The commitment a provider makes to consumers: operations, input/output data, possible errors, and behavioral semantics. | What must the consumer know to use this component properly? |
| Implementation detail | How a component performs its work that consumers do not need to know. | Is any internal information leaking across the boundary? |
| Abstraction | A description of required behavior without forcing consumers to know how it is implemented. An interface or port is often a way to express an abstraction. | Can the need be described with a smaller contract? |
| Encapsulation | Keeping state and implementation inside a boundary, exposing only what outsiders need to use. | Can the component change its internal structure without breaking callers? |

**Dependency is not synonymous with tight coupling.** A `CheckoutService` needs to save orders, so it must depend on persistence capability. If it knows only the `OrderRepository` contract, it is far less constrained than if it had to know MySQL classes, SQL statements, table schemas, and how to create connections.

**Coupling and cohesion are also two different concepts.** Coupling concerns relationships between components; cohesion concerns the unity of responsibilities inside a component. A module can have few external dependencies yet still be hard to maintain if it lumps unrelated responsibilities together. Good design typically aims for just-enough coupling between components and high cohesion inside each component.

## 2. Identifying dependencies before modifying the design

Do not start by creating interfaces or adding a DI framework. First, pick a concrete business flow and find where components need each other.

Example with an order checkout flow:

```mermaid
flowchart LR
    UI[CheckoutController] --> S[CheckoutService]
    S --> R[MySqlOrderRepository]
    S --> N[SmtpReceiptSender]
    R --> DB[(Database)]
    N --> SMTP[Mail server]
```

This diagram makes dependency edges visible. For each edge A → B, ask:

1. Which behavior of B does A need?
2. Is A calling a stable contract or accessing B's details?
3. Does A create B, configure B, or manage B's lifecycle itself?
4. When B changes, which components must be edited, recompiled, or re-tested?

Distinguish two perspectives when mapping:

- **Source-code dependencies:** a module needs to import a type, package, or API of another module.
- **Runtime dependencies:** an object calls another object, needs an external service, or requires a certain operation sequence.

These two perspectives are related yet do not always coincide. For example, `CheckoutService` may reference only the `OrderRepository` interface in source code, while at runtime a `MySqlOrderRepository` instance is passed in to perform data storage.

### Common forms of tight coupling

The forms below are practical review lenses, not an exhaustive or mutually exclusive taxonomy.

| Sign | Example | Why it makes maintenance hard |
|---|---|---|
| Direct dependency on concrete classes | `CheckoutService` calls `new MySqlOrderRepository()` itself. | Switching databases can force editing business logic. |
| Knowing internal structures | Caller directly mutates fields or relies on internal tables or ORM entities of the provider. | Changing storage mechanisms can break many places. |
| Sharing mutable state | Multiple modules write to global variables or a shared object. | Hard to determine who mutated data and which order caused bugs. |
| Control coupling | Caller passes multiple flags like `mode`, `step`, `skipValidation` to drive internal steps of the callee. | Caller must understand internal workflows and breaks easily when workflows change. |
| Ordering or timing dependencies | Must call `initialize()` before `save()`, or must wait for another service to be ready in an undocumented way. | Execution flow becomes fragile and hard to test independently. |
| Leaked data contracts | Multiple modules depend together on an ORM model or storage schema. | Internal data changes propagate to other layers. |

A single dependency alone is not enough to declare a design poor. Consider the volatility of the depended-upon component, the number of affected places, testing cost, and contract clarity. A stable, clear, and narrowly scoped dependency can be completely reasonable.

## 3. Learning and design-improvement sequence

The sequence below moves from observation to change. Each step produces information needed for the next step.

### Step 1: Pick a likely change

Pick a concrete scenario, such as replacing MySQL with another storage backend, switching email providers, or changing fee calculation rules. Identify what is expected to change and what should remain intact.

Choosing a scenario grounds design evaluation in a realistic reason. There is no need to optimize every dependency at once.

### Step 2: Map and trace dependencies

Sketch the components participating in the flow, then mark source-code dependency direction and runtime call direction. Inspect object instantiation sites, imports, shared-state accesses, and external API calls.

The expected output is a short list of notable edges, for example: `CheckoutService` creates a concrete repository itself; the controller knows storage data structures; business tests require starting a real database.

### Step 3: Evaluate change impact

For each edge, estimate:

- **Blast radius:** how many components A could changes in B spread to?
- **Knowledge depth:** how many details of B must A know?
- **Replaceability:** can B be replaced with another implementation without editing A?
- **Testability:** can A be tested independently with a simple substitute object?

Prioritize edges that propagate changes, leak internal details, or force tests to depend on infrastructure. This is how you locate the right improvement points instead of adding abstraction layers everywhere.

### Step 4: Encapsulate details and define the contract

Keep data and implementation decisions inside the component that owns them. Outsiders should see only the operations needed for their work.

For example, instead of having business logic write SQL itself or receive an ORM entity with many internal fields, provide operations in the business language such as `save(order)` or `findById(id)`. The contract should clearly state:

- which operations are supported and which data is accepted;
- what a successful result means;
- which errors can occur and how the caller should handle them;
- whether there are guarantees regarding ordering, consistency, or idempotency, if the business needs them.

A good contract is small enough that callers do not need to understand the implementation, yet clear enough for both sides to collaborate properly. Avoid exposing a concrete class's entire API in an interface when callers need only a few behaviors.

### Step 5: Apply Dependency Inversion Principle (DIP)

DIP is one of the SOLID principles. It can be stated briefly as follows:

1. High-level modules containing business policies or rules should not depend directly on low-level modules containing technical details.
2. Both should depend on an appropriate abstraction.
3. Abstractions should not depend on details; implementation details depend on abstractions.

For example, `CheckoutService` is a high-level module. MySQL and SMTP are infrastructure details. Have the business logic define the capabilities it needs, such as `OrderRepository` and `ReceiptSender`. The MySQL and SMTP adapters implement those contracts.

```mermaid
flowchart TB
    S[CheckoutService - business logic] --> R[OrderRepository - contract]
    S --> N[ReceiptSender - contract]
    MR[MySqlOrderRepository - adapter] --> R
    SN[SmtpReceiptSender - adapter] --> N
```

The diagram shows **source-code dependencies**: both the business module and adapters know the abstraction. At runtime, `CheckoutService` still calls the adapter instance supplied to it. DIP alters source-code dependency direction so technical details can change without dragging business logic along.

You do not need an abstraction for every class. Create one at boundaries with volatility, details needing hiding, or genuine testing/replacement needs. An interface reflecting the consumer's needs is usually more useful than an interface copying every method of an implementation class verbatim.

### Step 6: Use Dependency Injection (DI) to supply dependencies

DI is the technique of passing a dependency from outside into the component that needs it. DIP is a design principle; DI is an implementation technique that helps realize that principle.

Common approaches:

- **Constructor injection:** pass dependencies via the constructor. This is usually the default choice because required dependencies are explicit when creating the object.
- **Method injection:** pass a dependency into a method when it is needed only for one specific operation.
- **Setter/property injection:** assign after object creation. Use only when a dependency is genuinely optional or the lifecycle requires this approach; if overused, the object can exist in an unready state.

TypeScript example:

```typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface ReceiptSender {
  sendFor(order: Order): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly receipts: ReceiptSender,
  ) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
    await this.receipts.sendFor(order);
  }
}
```

`CheckoutService` knows only the two contracts it needs. It does not create database connections or SMTP clients itself. Concrete objects are wired at the **composition root**—the point in the application responsible for instantiating and connecting components:

```typescript
const checkoutService = new CheckoutService(
  new MySqlOrderRepository(databasePool),
  new SmtpReceiptSender(smtpClient),
);
```

For small applications, the composition root can simply be a startup file. Larger applications may use a DI container to manage lifecycles and configuration. A container is an optional tool; it does not replace designing clear contracts.

**Inversion of Control (IoC)** is a broader concept: control over creation, invocation, or orchestration is transferred to a mechanism outside the component. DI is one way to achieve IoC. Avoid using a service locator as a hidden dependency lookup inside a class, because doing so makes the dependency list hard to see and hard to test.

### Step 7: Test at the boundary

After establishing contracts and DI, verify whether components collaborate properly across the published boundary. Each test type answers a different question:

| Test type | What does it test? | Example |
|---|---|---|
| Consumer unit test | Does business logic use the contract properly and handle results/errors as expected? | Supply a fake repository and fake sender to `CheckoutService`. |
| Adapter contract test | Does the adapter implement the behavior required by the contract? | Run the same repository contract test suite against both in-memory and MySQL adapters. |
| Integration test | Do real components and infrastructure connect properly? | Test the MySQL adapter against a test database. |
| Inter-service contract test | Does the API published by the provider meet consumer expectations? | Verify request/response structure and error code meanings of the API. |

Example unit test using fakes to verify a business flow:

```typescript
const savedOrders: Order[] = [];
const sentReceipts: Order[] = [];

const service = new CheckoutService(
  { save: async (order) => { savedOrders.push(order); } },
  { sendFor: async (order) => { sentReceipts.push(order); } },
);

await service.checkout(order);

expect(savedOrders).toEqual([order]);
expect(sentReceipts).toEqual([order]);
```

This test checks observable behavior across both contracts. It does not need to know which SQL the repository uses or how the sender connects to SMTP. Add important error cases—for example, if saving the order fails, no receipt is sent. If the business requires transactional guarantees between saving data and sending notifications, the contract and design must state clearly how that guarantee is achieved; DI alone does not solve distributed consistency.

Fakes help test consumers independently, yet do not prove real adapters follow the contract. Therefore, when there are multiple adapters, run the same contract test suite for each adapter and use integration tests where real infrastructure is genuinely needed.

### Step 8: Improve incrementally and re-evaluate

Make changes in small slices:

1. Pick a dependency edge causing high impact.
2. Identify the behavior the consumer truly needs.
3. Introduce a small contract at the right boundary and hide implementation details.
4. Supply dependencies from the composition root using DI.
5. Add appropriate unit tests, contract tests, or integration tests.
6. Try swapping an adapter or changing an implementation detail to verify business logic does not require edits.

After each slice, re-evaluate how many components are affected, how much they must know about each other, and testing cost. If the number of indirection layers increases while components still must know each other's details, the design has not actually improved.

## 4. Comprehensive example: from concrete dependencies to clear contracts

In the initial version, the service instantiates infrastructure classes itself:

```typescript
class CheckoutService {
  async checkout(order: Order): Promise<void> {
    const repository = new MySqlOrderRepository(databasePool);
    const sender = new SmtpReceiptSender(smtpClient);

    await repository.save(order);
    await sender.sendFor(order);
  }
}
```

The issue is that `CheckoutService` must know the names and instantiation details of concrete classes. If MySQL, connection configuration, or the email provider changes, business logic may also require editing. Unit tests for the service also have to deal with infrastructure dependencies instantiated right inside it.

After improvement, the service receives only the capabilities it needs:

```typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface ReceiptSender {
  sendFor(order: Order): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly repository: OrderRepository,
    private readonly sender: ReceiptSender,
  ) {}

  async checkout(order: Order): Promise<void> {
    await this.repository.save(order);
    await this.sender.sendFor(order);
  }
}
```

Key changes:

- Contracts express the exact two business needs: saving orders and sending receipts.
- The MySQL and SMTP classes are adapters, replaceable as long as they satisfy the contracts.
- The composition root is responsible for selecting adapters and passing them into the service.
- Unit tests can supply fakes; adapters are verified separately via contract tests and integration tests.

The new design still has dependencies: `CheckoutService` needs `OrderRepository` and `ReceiptSender`. However, dependencies are explicit and directed toward stable contracts. That is the practical goal of loose coupling.

## 5. Misconceptions to avoid

- **Assuming loose coupling means no dependencies:** systems need collaboration. The goal is managing dependencies across clear boundaries.
- **Creating an interface for every class:** abstractions without a concrete reason increase class counts and make flows harder to read. Start where volatility, boundaries, or clear replacement needs exist.
- **Equating DIP with DI:** DIP is a principle about dependency direction; DI is a technique for supplying dependency objects.
- **Assuming having a DI container means having a good design:** a container only assists wiring. An overly broad or detail-leaking contract still creates tight coupling.
- **Testing only with mocks/fakes:** fakes test consumers, while real adapters still need appropriate contract tests or integration tests.
- **Putting infrastructure details into the business model:** if business logic must know ORM entities, SQL, HTTP clients, or provider-specific error codes, the boundary is not hiding enough details.
- **Over-splitting components:** too many forwarding classes and interfaces do not make a design better if they do not reduce required knowledge or change impact.

## 6. Self-assessment checklist

When reviewing a business flow, ask yourself:

- [ ] Have I identified the components and source/runtime dependencies of the flow?
- [ ] Do I know which component is directly instantiating or configuring infrastructure details?
- [ ] Does the consumer see only required behavior through a small, clear contract?
- [ ] Are implementation details encapsulated inside the adapter or owning module?
- [ ] Do business rules depend on appropriate abstractions according to DIP?
- [ ] Are required dependencies explicitly expressed, typically through constructor injection?
- [ ] Have I verified consumer logic, adapter contract conformance, and infrastructure integration at the right levels?
- [ ] Can an implementation detail be changed without forcing unrelated components to be modified?

The sequence to remember is: **identify dependencies → evaluate impact → encapsulate details → define contracts → apply DIP → supply dependencies via DI → test boundaries → improve incrementally**. Following this sequence ensures every design decision stems from an observable problem and has a concrete way to be verified.
