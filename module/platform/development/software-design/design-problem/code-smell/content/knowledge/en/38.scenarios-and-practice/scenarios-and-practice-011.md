# Evaluating a Refactoring That Added Extra Indirection Layers and Adjusting It

A team sees that `OrderService` has many branches and directly depends on a repository. They refactor by introducing `OrderCoordinator`, `OrderWorkflow`, `OrderProcessor`, `OrderManager`, and interfaces for nearly every method. Each new class merely forwards calls. `OrderService`'s complexity drops, yet to understand a single order operation, a developer now has to trace through six files and multiple constructors. Debugging gets harder; adding a small rule forces updating multiple interfaces and mocks.

The refactoring improved one class's metrics on paper while introducing **indirection and abstraction without commensurate value**. Designs must be evaluated by behavior, ownership, coupling, testability, and reading cost. The goal is making the system easier to understand and change—not increasing class counts or optimizing an isolated metric.

This lesson belongs to the **Scenarios and Practice** chapter of the Code Smell module. We will examine a refactoring that added extra intermediate layers, distinguish useful abstractions from pure forwarding layers, gather evidence from callers/tests/change history, decide what to keep versus merge, and adjust step by step. An intermediate layer remains essential whenever it protects an independent boundary, policy, or contract.

**Having many classes does not automatically make a design bad.** The question is whether each layer owns a meaningful responsibility, invariant, policy, or boundary, or merely forwards data and calls.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize indirection that adds no meaningful semantics or useful boundaries.
2. Distinguish forwarding layers from adapters, policies, facades, and application boundaries.
3. Evaluate refactorings by behavior, readability, cohesion, coupling, and testability.
4. Gather evidence showing new layers make changes harder.
5. Choose between keeping, merging, removing, or redesigning an abstraction.
6. Adjust a refactoring incrementally while keeping contracts protected.
7. Re-measure across the whole module instead of looking only at the original class's metrics.

## 1. Scenario: From One Service to Multiple Forwarding Layers

Suppose the initial use case is simple:

~~~typescript
class OrderService {
  constructor(private readonly orders: OrderRepository) {}

  async findOrder(id: string): Promise<Order | null> {
    return this.orders.findById(id);
  }
}
~~~

Worried that `OrderService` knows the repository directly, the team adds multiple layers:

~~~typescript
interface OrderFinder {
  find(id: string): Promise<Order | null>;
}

class OrderRepositoryAdapter implements OrderFinder {
  constructor(private readonly repository: OrderRepository) {}
  find(id: string): Promise<Order | null> {
    return this.repository.findById(id);
  }
}

class OrderProcessor {
  constructor(private readonly finder: OrderFinder) {}
  findOrder(id: string): Promise<Order | null> {
    return this.finder.find(id);
  }
}

class OrderWorkflow {
  constructor(private readonly processor: OrderProcessor) {}
  load(id: string): Promise<Order | null> {
    return this.processor.findOrder(id);
  }
}

class OrderCoordinator {
  constructor(private readonly workflow: OrderWorkflow) {}
  get(id: string): Promise<Order | null> {
    return this.workflow.load(id);
  }
}
~~~

Each layer has a different name, yet every behavior is pure forwarding. There are no policies, validations, transformations, transaction boundaries, or new orchestration.

### 1.1. Observation and Hypothesis

Direct observations: requests pass through multiple methods just to invoke the next call; classes hold little state or invariants; interfaces have only one implementation; renaming a method or return type requires editing multiple files; stack traces and navigation chains lengthen.

Hypothesis to test:

> Several new layers own no distinct behavior or boundary, increasing navigation and change costs without reducing actual coupling.

Each layer must be checked individually. An adapter might genuinely protect a persistence contract while the three coordinators merely forward.

## 2. Distinguishing Indirection from Valuable Abstraction

Indirection means going through an intermediate component. It helps when it hides volatility, establishes a boundary, or models a stable concept. It becomes overhead when readers traverse multiple layers without gaining clarity or independent changeability.

| Component | Value It Can Provide | Sign of a Redundant Layer |
| --- | --- | --- |
| Adapter | Translates contracts between two systems | Only renames methods without mapping |
| Facade | Simple API over a complex subsystem | Forwards one call with no added policy |
| Application service | Orchestrates use cases and transaction boundaries | Multiple classes all forwarding the same workflow |
| Domain policy | Owns business rules | Class merely calls another policy |
| Repository | Shields persistence and queries | Wrapper repeating identical methods/semantics |
| Port/interface | Stable boundary or multiple real implementations | Interface created for every class without reason |
| Decorator | Adds retry, caching, or metrics | Adds no extra behavior |
| Proxy | Controls access, lifecycle, or lazy loading | Merely lengthens the call stack |

### 2.1. A Single-Implementation Interface Can Still Be Useful

A port can shield domain/application code from SDK, database, or network contracts. Its value lies in the boundary, not in having multiple implementations.

Conversely, adding an interface for a purely internal class solely to ease mocking adds little value if tests can use the real implementation.

### 2.2. A Small Class Can Still Have a Clear Responsibility

A short adapter may translate provider error codes, enums, units, and retry semantics. A small class merely forwarding `find` to `findById` without forming a boundary likely need not exist. Judge by behavior and ownership, not LOC.

## 3. Diagnostic Questions for Each Layer

1. Which rule or invariant does this layer own?
2. Does it transform data or error contracts?
3. Does it isolate an external dependency?
4. Does it orchestrate multiple steps with business ordering?
5. Does it manage transactions, retries, authorization, or observability?
6. Do multiple callers depend on the same abstraction?
7. Can implementations be swapped without changing callers?
8. If this layer is removed, what specifically becomes harder?
9. If this layer is kept, what cost do readers pay?
10. Is there concrete evidence for that benefit or cost?

If the main answer is "it calls the next class," consider merging or deleting it. Before removing, check dependency injection, reflection, framework conventions, and external consumers.

## 4. Reading the Call Flow Before and After

~~~mermaid
flowchart TD
  A["HTTP Handler"] --> B["OrderService"]
  B --> C["OrderRepository"]
  C --> D["Database"]
~~~

After the hypothetical refactoring:

~~~mermaid
flowchart TD
  A["HTTP Handler"] --> B["OrderCoordinator"]
  B --> C["OrderWorkflow"]
  C --> D["OrderProcessor"]
  D --> E["OrderRepositoryAdapter"]
  E --> F["OrderRepository"]
  F --> G["Database"]
~~~

When every node forwards identical inputs and outputs, layer count grows without clarifying boundaries.

A multi-layered design remains sound when each node holds a real role:

~~~mermaid
flowchart TD
  A["HTTP Handler"] --> B["GetOrder use case"]
  B --> C["OrderRepository port"]
  C --> D["SQL adapter"]
  D --> E["Database"]
~~~

The use case owns application behavior; the port is the contract; the adapter owns SQL mapping.

## 5. Measuring Navigation and Change Costs

| Signal | How to Observe | Limitation |
| --- | --- | --- |
| Call depth | Number of forwarding hops in a flow | High call depth can stem from frameworks |
| Navigation hops | Number of files to open to understand behavior | Depends on IDE and familiarity |
| Change amplification | Number of files edited for one simple change | Cross-layer features also touch multiple files |
| Mock count | Number of collaborators mocked in tests | Many mocks is not always wrong |
| Boilerplate | Wrappers/interfaces adding no behavior | Some boilerplate is framework convention |
| Duplicate contract | Multiple interfaces sharing identical semantics | Separate boundary versions may be intentional |
| Debug effort | Time spent tracing failures | Depends on logging and tooling |

Pick a common change from PR history, such as adding a field to the `Order` response or updating a query. Measure files read/edited, interfaces updated, test setups, and boundaries genuinely protected. Do not use artificial tasks to judge an architecture.

If before refactoring you only updated the SQL adapter, and afterward you must edit coordinator, workflow, processor, and interfaces with no added behavior, that is evidence of change amplification.

## 6. When Should You Keep an Intermediate Layer?

Keep an abstraction if it does meaningful, verified work:

- shields callers from changing SDK/ORM/protocols;
- converts types, units, errors, or serialization;
- owns distinct policies or invariants;
- orchestrates multiple collaborators for a use case;
- establishes transaction, retry, or idempotency boundaries;
- manages lifecycles, caching, or authorization;
- enables multiple implementations sharing a real contract;
- provides a seam required for integration testing or deployment.

Example of a valuable adapter:

~~~typescript
interface PaymentPort {
  charge(request: ChargeRequest): Promise<ChargeReceipt>;
}

class ProviderPaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: ProviderSdk) {}

  async charge(request: ChargeRequest): Promise<ChargeReceipt> {
    const response = await this.sdk.charge({
      account_ref: request.accountRef,
      amount_minor: request.amountMinor,
      request_key: request.idempotencyKey
    });

    if (response.status !== "accepted") {
      throw translateProviderError(response);
    }

    return {
      providerReference: response.transaction_id
    };
  }
}
~~~

The adapter translates naming, units, and error contracts. Callers avoid direct SDK coupling.

## 7. When Should You Merge or Remove a Layer?

Consider simplifying when a class only forwards a single method; an interface mirrors an implementation's contract without creating a boundary; there is no distinct policy, transformation, state, or lifecycle; every change traverses all layers; and tests mock a chain of wrappers without verifying any new behavior.

Never delete a layer just because it is small. Verify frameworks, dependency injection, decorators, runtime proxies, reflection, serialization, and external consumers first.

## 8. Adjusting the Design: Keep Boundaries, Drop Redundant Forwarding

You can keep one application service and repository port:

~~~typescript
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
}

class GetOrder {
  constructor(private readonly orders: OrderRepository) {}

  execute(id: string): Promise<Order | null> {
    return this.orders.findById(id);
  }
}
~~~

If `OrderRepository` is already an application-owned abstraction and the SQL implementation lives in infrastructure, there is no need for `OrderProcessor` and `OrderWorkflow` merely forwarding calls.

If the use case genuinely needs authorization and mapping:

~~~typescript
type OrderView = {
  id: string;
  total: number;
};

class GetOrderView {
  constructor(
    private readonly orders: OrderRepository,
    private readonly access: OrderAccessPolicy
  ) {}

  async execute(
    id: string,
    actorId: string
  ): Promise<OrderView | null> {
    const order = await this.orders.findById(id);
    if (!order) return null;

    this.access.assertCanRead(actorId, order);

    return { id: order.id, total: order.total };
  }
}
~~~

Here the use case holds real responsibilities: loading, authorizing, and shaping the view.

## 9. Adjustment Workflow After an Over-Layered Refactoring

~~~mermaid
flowchart TD
  A["Refactoring added many layers"] --> B["Trace behavior from caller to side effects"]
  B --> C["List each node's role"]
  C --> D["Mark policies, boundaries, transformations, and forwarding"]
  D --> E["Inspect callers, tests, framework, and history"]
  E --> F{"Does the layer hold independent value?"}
  F -->|Yes| G["Keep and clarify contract"]
  F -->|No| H["Merge or remove one layer"]
  G --> I["Run contract/integration tests"]
  H --> I
  I --> J["Review diff, re-measure, and inspect"]
~~~

1. Pick a representative flow that is frequently modified or debugged.
2. Trace the call chain, separating real calls from framework dispatch/proxies.
3. Assign responsibilities, invariants, transformations, dependency boundaries, or lifecycles to each node.
4. Inspect callers, tests, DI configuration, framework conventions, and history.
5. Make one small adjustment: collapse one forwarding layer or delete a redundant interface.
6. Run unit/contract/integration tests; check APIs, serialization, and DI registrations.
7. Re-evaluate the call chain, boundaries, and behavior after the change.

## 10. Testing When Collapsing Layers

Tests should protect contracts at meaningful boundaries; you do not need separate tests for every forwarding wrapper.

~~~typescript
it("returns the requested order", async () => {
  const repository: OrderRepository = {
    findById: async id => ({ id, total: 12500 })
  };

  const useCase = new GetOrder(repository);

  await expect(useCase.execute("O-1")).resolves.toEqual({
    id: "O-1",
    total: 12500
  });
});
~~~

If a wrapper merely forwards identical inputs and outputs, testing it separately duplicates the use case's assertions. Yet if a layer performs authorization, retries, mapping, or error translation, keep contract tests for that layer.

Retain integration tests for real wiring. Unit tests do not prove a dependency injection container registers the right implementations when frameworks rely on reflection, decorators, or module scanning.

## 11. Risks When Readjusting

| Risk | Example | Mitigation |
| --- | --- | --- |
| Deleting a real boundary | Adapter handling error mapping | Keep the adapter and contract tests |
| Breaking public APIs | Consumers depend on wrapper | Deprecation/compatibility path |
| Losing decorator behavior | Logging, retries, or auth in proxy | Inspect DI/wiring and integration tests |
| Creating direct coupling | Use case calls ORM after deleting interface | Keep ports at boundaries |
| Duplicating logic | Merging wrapper while another logic copy remains | Find callers and single source of truth |
| Altering behavior | Changing authorization/load ordering | Test contracts and side effects |
| Lowering test confidence | Deleting behavioral tests along with wrapper tests | Preserve tests at real boundaries |
| Hard rollback | Deleting a class used by multiple modules | Migrate callers incrementally |

A port can exist to shield the application from external dependencies even with only one current implementation. Conversely, sunk cost in creating an interface earlier is no reason to keep it forever.

## 12. Checklist for Evaluating an Indirection-Adding Refactoring

- Does each new class hold its own responsibility or contract?
- Which layers merely forward inputs and outputs?
- Does the interface form a boundary callers need to depend on?
- Does the adapter map types, units, errors, or protocols?
- Does the application service perform real orchestration?
- Do decorators/proxies hold runtime behavior that must be preserved?
- Must small changes edit multiple layers?
- Have call stacks and navigation become harder to follow?
- Did test setup and mock counts grow without improving behavior protection?
- Did dependency direction actually improve?
- Can a layer be collapsed without breaking compatibility?
- Have framework, DI, and reflection usages been checked before deletion?
- Are behavior, APIs, and side effects preserved?

## 13. Scenario Exercises

### Exercise A — Five-Layer Forwarding Chain

A GET request passes through `Controller`, `Coordinator`, `Workflow`, `Processor`, and `Manager`. Each method only calls the next method.

**Analysis direction:** Trace responsibilities and callers. If there are no distinct policies or boundaries, collapse forwarding layers into a single use case. Verify framework conventions before removing anything.

### Exercise B — Single-Implementation Adapter

An interface has one implementation, yet the adapter converts `snake_case` to `camelCase` and translates provider errors.

**Analysis direction:** Keep the adapter because it protects an external contract. Implementation count does not decide an abstraction's value.

### Exercise C — Facade Only Renaming a Method

A facade exposes `loadOrder`, which only calls `repository.findById` without adding authorization, mapping, or workflow.

**Analysis direction:** If no consumer needs a separate facade contract, consider removing the facade and using the port directly.

### Exercise D — Decorator with Retries

A wrapper calls a payment adapter and performs retries with a fixed idempotency key.

**Analysis direction:** This is meaningful behavior. Keep the decorator if the retry policy is specified and tested for backoff, retryable errors, and attempt limits.

### Exercise E — Deleting an Interface Couples the Use Case to the ORM

After collapsing wrappers, the application service directly imports a concrete ORM repository.

**Analysis direction:** The architectural boundary was deleted by mistake. Keep the port in the application layer and the adapter in infrastructure; collapse only redundant forwarding in between.

### Exercise F — Test Count Drops from 40 to 10

The team deletes many wrapper tests and reports a simpler suite.

**Analysis direction:** Check which deleted tests merely repeated forwarding versus which protected authorization, mapping, retries, and error contracts. Fewer tests do not automatically prove sufficient behavioral coverage.

### Exercise G — Short Call Stack, Bloated Method

The team merges all layers into one 500-line class to reduce indirection.

**Analysis direction:** Simplifying does not mean dumping everything together. Keep meaningful boundaries and responsibilities; split behavior by ownership rather than layer count.

### Exercise H — Framework Proxy

A class looks forwarding-only, yet the framework applies transaction and authorization interceptors to it.

**Analysis direction:** Inspect runtime configuration and integration tests. A layer can own behavior through framework metadata despite having a short method body.

### Exercise I — Change Amplification

A new response field forces updates to four wrapper interfaces and three mappers that perform no transformations.

**Analysis direction:** This is evidence of duplicate contracts/forwarding. Identify the real boundary and trim redundant layers; keep mappers only if they protect distinct schemas.

### Exercise J — Unclear Who Uses an Abstraction

An interface is wired via dependency injection and reflection; code search finds no constructor callers.

**Analysis direction:** Do not delete based solely on text search. Inspect container registrations, module scanning, configuration, and integration tests.

## Conclusion

A refactoring that adds intermediate layers must be judged by the value each layer delivers. Adapters, policies, facades, decorators, and application boundaries protect contracts or own behavior. Forwarding layers that pass calls along without adding responsibility increase navigation, call depth, mock setup, and change amplification.

Trace a behavior, record each node's role, and verify with callers, tests, DI configs, and change history. Keep valuable boundaries; collapse or remove redundant forwarding layers incrementally; re-run contract/integration tests and inspect diffs. Never optimize class count or an isolated method's complexity in a vacuum.

**Good design is not the fewest layers. It is just enough layers for each boundary to mean something, behavior to have clear owners, and maintainers to follow changes without wading through empty abstractions.**
