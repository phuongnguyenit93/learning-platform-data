# Breaking Cycles by Changing Responsibilities or Coordination Points

A dependency cycle occurs when components depend on one another in a closed loop. The `Order` module calls `Customer` to check credit limits; `Customer` calls `Order` to retrieve open orders. At the package level, two modules import each other. At runtime, two services call back and forth. At the data level, each side reads or writes the other's tables. Regardless of form, a small change can force multiple components to understand and change together.

**Breaking cycles by changing responsibilities or coordination points** is the process of determining why a dependency loop exists, then reassigning ownership or moving coordination to a point with clear responsibility. You can move a decision to the right domain owner, define a consumer-side port, extract a stable capability, or use an application orchestrator/mediator when a use case genuinely needs to coordinate multiple components.

Do not break a cycle merely by adding an interface or moving imports into an intermediate package. If two components still need to know each other's internal details, the coupling loop is merely masked. A useful refactor must clarify who owns decisions, who provides capabilities, who coordinates flows, and which contracts may cross boundaries.

## 1. What problems do dependency cycles cause?

A clean dependency graph has an understandable direction: consumers depend on provider contracts, while providers do not need to know specific consumers. When A depends on B and B also depends on A, the two components can no longer evolve independently.

~~~text
+---------+       +----------+
|  Order  |------>| Customer |
|         |<------|          |
+---------+       +----------+
      A                B
       \______________/
          dependency cycle
~~~

Common consequences:

- **Cascading changes:** editing one API or model can force the other module to change along with it.
- **Hard initialization and testing:** creating A requires B, and creating B requires A; tests must spin up both or rely on complex mocks.
- **Unruly builds and packaging:** modules cannot be built, packaged, or released independently.
- **Ambiguous ownership:** unclear who governs the semantics of shared data or behavior.
- **Hard-to-localize failures:** back-and-forth calls produce long traces or runtime loops.
- **Poor reusability:** a single module cannot be reused alone because it drags in the entire cycle.
- **Locked organizational changes:** two teams must coordinate even when only one side wants to change its implementation.

Not every cycle carries equal risk. An import cycle confined to test helpers is less risky than a runtime cycle between two critical services. Identify the cycle's form, scope, and consequences before choosing how to break it.

## 2. Distinguish types of cycles

Cycles can appear across multiple layers and require corresponding remedies.

| Cycle type | Example | Primary impact | Investigation direction |
|---|---|---|---|
| Source/package | `Order` imports `Customer`; `Customer` imports `Order` | Builds, tests, packaging, and source edits | Dependency graph, import rules |
| Runtime call | `Order` calls `Customer`, `Customer` calls back `Order` in the same request | Latency, recursion, cascading failures | Traces, call graphs, timeouts |
| Data ownership | `Order` writes `Customer` table; `Customer` writes `Order` table | Shared invariants and migrations | Write paths, schema access, owner |
| Domain responsibility | Both modules decide credit status | Duplicated or conflicting business rules | Domain model, decision ownership |
| Event/workflow | `Order` emits event, `Customer` emits event re-triggering `Order` unguarded | Message processing loops | Event flow, idempotency, correlation |
| Build/release | Two packages only build at matching versions | Locked deployment and versioning | Build graph, release history |
| Organizational | Two teams must co-approve every change | Wait times and coordination cost | Ownership, change records |

Import graphs reveal only static dependencies. They do not fully uncover runtime cycles, shared database writes, or event loops. A thorough investigation combines static analysis with traces, data-access paths, and change history.

## 3. Find the root cause before choosing how to break the cycle

Start from a concrete path rather than looking at package names and guessing responsibilities.

For each edge A -> B, ask:

1. Which data, decision, or action does A need from B?
2. Does A truly need B, or only a small slice of a capability?
3. Does B call back to A because it needs data owned by A, or because B is making a decision on A's behalf?
4. Which data has a single clear owner?
5. Can direct calls be replaced by a contract, event, or read model?
6. Who must change when the semantics of that behavior change?

Mapping edges clarifies the reasons:

| Edge | Current reason | Needed data/behavior | Expected owner |
|---|---|---|---|
| `Order -> Customer` | Check credit limit | Credit availability | Customer/Credit domain |
| `Customer -> Order` | Count unpaid orders | Open order exposure | Possibly `Order`, or a coordinated policy |
| `Order -> Customer` | Update profile status | Customer profile update | `Customer` |
| `Customer -> Order` | Trigger order confirmation | Order confirmation | `Order` |

If an edge exists solely to grab an internal field, the consumer may be coupling too deeply. If one module calls back solely to complete the other module's use case, the coordination point may be misplaced.

## 4. Example: Order and Customer depending on each other

Suppose we start with two services:

~~~ts
class OrderService {
  constructor(private readonly customers: CustomerService) {}

  async placeOrder(command: PlaceOrder): Promise<void> {
    const customer = await this.customers.getCustomer(command.customerId);
    await this.customers.ensureCreditAvailable(
      customer.id,
      command.totalMinor
    );

    await this.saveOrder(command);
  }
}

class CustomerService {
  constructor(private readonly orders: OrderService) {}

  async ensureCreditAvailable(
    customerId: string,
    amountMinor: number
  ): Promise<void> {
    const exposure = await this.orders.getUnpaidTotal(customerId);

    if (exposure + amountMinor > await this.getCreditLimit(customerId)) {
      throw new CreditLimitExceededError();
    }
  }
}
~~~

This cycle may arise because each service knows too much about the other:
- `Order` fetches a `Customer` entity instead of simply asking for a credit decision.
- `Customer` calls `OrderService` to query data required for the decision.
- Credit rules and exposure data lack clear ownership.
- One use case is split across two application services.

You cannot pick a solution solely from the two module names. Determine which business area owns credit limit decisions and which data source is authoritative. If Credit is a distinct capability, extract it as an explicit owner. If credit checking is a `Customer` policy needing exposure from `Order`, move orchestration up to an application use case and pass required data via contracts.

## 5. Approach 1: move decisions to the right domain owner

A key principle is that whoever owns the data or rules should retain decision authority over them.

For example:
- `Order` owns order status, totals, and order payment status.
- `Customer` owns customer profiles and customer limit policies.
- The `Credit` domain can own limits, exposure, and credit availability decisions if that is an independent business capability.

If `Customer` only needs a `canAcceptExposure` decision, expose that capability rather than letting `Customer` call `Order`'s internal repository or service. If the `Credit` domain needs total exposure, define the authoritative data source and how exposure updates; never let two modules compute it separately from private data.

A contract could look like:

~~~ts
type CreditAssessment = Readonly<{
  customerId: string;
  requestedAmountMinor: number;
  orderExposureMinor: number;
}>;

type CreditDecision =
  | Readonly<{ allowed: true; availableMinor: number }>
  | Readonly<{ allowed: false; reason: "limit-exceeded" | "account-blocked" }>;

interface CreditPolicy {
  assess(input: CreditAssessment): Promise<CreditDecision>;
}
~~~

An application use case can gather required inputs from owners and call the policy. However, if assessment is a decision owned by the `Customer`/`Credit` domain, the contract must sit at the proper boundary and the implementation must enforce invariants inside that owner.

Do not shift logic merely to make the dependency graph acyclic if doing so forces the new module to own data it has no authority to decide on.

## 6. Approach 2: place ports on the consumer side via Dependency Inversion

A package cycle often appears when a provider module imports a consumer to call back into a behavior. You can break the cycle by having the consumer define a port describing the capability it needs, while the implementation sits outside and is injected.

For instance, `Order` needs to know whether a customer can place an order. `Order` defines its own port:

~~~ts
// order/application/CustomerEligibilityPort.ts
export interface CustomerEligibilityPort {
  canPlaceOrder(customerId: string): Promise<boolean>;
}
~~~

The `Order` use case depends only on the port:

~~~ts
// order/application/PlaceOrderHandler.ts
class PlaceOrderHandler {
  constructor(
    private readonly eligibility: CustomerEligibilityPort,
    private readonly orders: OrderRepository
  ) {}

  async execute(command: PlaceOrder): Promise<void> {
    const allowed = await this.eligibility.canPlaceOrder(command.customerId);

    if (!allowed) {
      throw new CustomerNotEligibleError();
    }

    await this.orders.save(Order.create(command));
  }
}
~~~

An infrastructure adapter calls `Customer`'s public contract:

~~~ts
// order/infrastructure/CustomerEligibilityAdapter.ts
class CustomerEligibilityAdapter implements CustomerEligibilityPort {
  constructor(private readonly customers: CustomerQueries) {}

  async canPlaceOrder(customerId: string): Promise<boolean> {
    const customer = await this.customers.getEligibility(customerId);
    return customer.status === "active" && !customer.orderBlocked;
  }
}
~~~

The source-code graph becomes:

~~~text
Order Application ---> CustomerEligibilityPort
                              ^
                              |
Order Infrastructure --------+
       |
       +--------------------> Customer Public Contract
~~~

`Customer` no longer needs to import `Order`. `Order` application depends on an abstraction it owns; the adapter handles communication details. This is Dependency Inversion, not merely adding an interface on the provider side.

If `Customer` needs to call back into `Order` for another action, check whether that is an independent use case or misplaced coordination. A port resolves one edge, not automatically every edge in a cycle.

## 7. Approach 3: move coordination to an application use case

When a business flow genuinely requires coordinating multiple owners, an application orchestrator can sequence calls without domain services calling each other back and forth.

For example, placing an order requires:
1. Reading customer eligibility status.
2. Assessing credit.
3. Reserving inventory.
4. Creating the order.
5. Recording the outcome.

The application use case owns the sequence:

~~~ts
interface CustomerQueries {
  getEligibility(customerId: string): Promise<CustomerEligibility>;
}

interface CreditAssessmentPort {
  assess(command: CreditAssessment): Promise<CreditDecision>;
}

interface InventoryPort {
  reserve(command: ReserveItems): Promise<ReservationResult>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

class PlaceOrderHandler {
  constructor(
    private readonly customers: CustomerQueries,
    private readonly credit: CreditAssessmentPort,
    private readonly inventory: InventoryPort,
    private readonly orders: OrderRepository
  ) {}

  async execute(command: PlaceOrder): Promise<void> {
    const customer = await this.customers.getEligibility(command.customerId);
    if (!customer.canOrder) {
      throw new CustomerNotEligibleError();
    }

    const decision = await this.credit.assess({
      customerId: command.customerId,
      requestedAmountMinor: command.totalMinor,
      orderExposureMinor: command.currentExposureMinor
    });

    if (!decision.allowed) {
      throw new CreditLimitExceededError(decision.reason);
    }

    const reservation = await this.inventory.reserve(command.items);
    if (!reservation.reserved) {
      throw new InventoryUnavailableError();
    }

    await this.orders.save(Order.create(command, reservation.id));
  }
}
~~~

This example illustrates the coordination point, not a complete distributed transaction. In practice, if reservation succeeds yet saving `Order` fails, compensating actions or a durable workflow are required. Contracts must clarify pending states, timeouts, idempotency, and compensation.

Key point: `Customer`, `Credit`, and `Inventory` do not need to call back into `Order`. They expose capabilities; the application handler orchestrates the use case. Orchestrating at the application layer does not grant the handler permission to access internal tables or absorb all domain rules.

## 8. When to use a Mediator or coordinator?

A Mediator fits when multiple components need to send messages or collaborate without knowing each other directly. A Coordinator fits when a use case has an explicit orchestration sequence or workflow state.

Example of UI components emitting events to a mediator:

~~~text
Component A ----+
                |
Component B ----+----> Mediator ----> Handler
                |
Component C ----+
~~~

On the backend, a coordinator can manage a workflow:

~~~text
PlaceOrder Workflow
   |
   +--> Assess Credit
   |
   +--> Reserve Inventory
   |
   +--> Persist Order
   |
   +--> Publish OrderPlaced
~~~

Choose a mediator/coordinator when:
- A use case must coordinate multiple participants.
- Sequence, conditions, and error handling belong to one workflow.
- Participants do not need to know each other's identities or internal APIs.
- The coordinator can be tested using fake ports.
- Workflow state and ownership are clearly defined.

Avoid using a mediator as a global event bus for every call. A mediator knowing all modules and orchestrating every action can become a god object or service locator, making dependencies harder to see.

A good coordinator has a focused use case scope, explicitly declared dependencies, and observable state. If it holds rules belonging to a domain owner, move those rules back to the owner.

## 9. Approach 4: use events to remove callbacks when immediate replies are unnecessary

Some dependency cycles arise because module A notifies of a change, module B reacts, and then B calls A back to finish the process. When consumers do not need a synchronous reply, events can replace direct calls.

For example:
- `Order` emits `OrderPlaced`.
- `Inventory` consumes the event to create a reservation or sync a projection.
- `Inventory` emits `InventoryReserved` or `ReservationRejected`.
- The `Order` workflow receives the outcome and updates status.

~~~text
Order
  |
  | OrderPlaced
  v
Event Broker
  |
  v
Inventory
  |
  | InventoryReserved / ReservationRejected
  v
Event Broker
  |
  v
Order Workflow
~~~

Events free publishers from knowing specific consumers. Yet they do not eliminate coordination responsibilities. The system must still manage:
- Event schemas and versions.
- Correlation IDs and causation IDs.
- Idempotency on duplicate message delivery.
- Ordering or versioning when events arrive late.
- Retries, dead-letter queues, and poison messages.
- Workflow pending states and timeouts.
- Transactional outbox/inbox when reliability is required.
- Compensation when an earlier step completes yet a later step fails.

Avoid event ping-pong: A emits an event, B emits an event re-triggering the exact same action on A, and the loop continues. Events must express facts that occurred, not renamed RPC calls. Identify the owner of each transition and use correlation/versions to prevent duplicate processing.

## 10. Approach 5: extract a stable capability or abstraction

A cycle can indicate two modules are carrying a third capability. For example, `Order` and `Customer` both depend on `CreditLimit`, `Exposure`, and `CreditDecision`. If these concepts have distinct lifecycles, data, and rules, extract them into a `Credit` capability.

~~~text
       Order ----+
                 |
                 v
             Credit
                 ^
                 |
      Customer --+
~~~

This can make the graph unidirectional, yet only helps if `Credit` has genuine ownership:
- Who owns limits and exposure?
- Who updates the data?
- Who makes credit decisions?
- What may consumers query or command?
- Which invariants are enforced inside `Credit`?
- When `Credit` changes, which consumers must know?

Do not create a `Common`, `Shared`, `Core`, or `Utils` package solely to dump shared interfaces and have every module depend on it. If an abstraction lacks clear ownership and stable semantics, it becomes a new coupling hotspot.

Extracting a capability can start as an internal module before becoming a separate service if runtime needs justify it. You do not need separate processes merely to break a compile-time cycle.

## 11. Break cycles caused by data and ownership

When a cycle exists because two modules write to each other's data, shifting interfaces alone is insufficient.

For example:
- `Order` updates `customer.credit_used`.
- `Customer` updates `order.credit_status`.
- Both jointly determine part of credit status.

Define write authority:
- The `Credit`/`Customer` owner manages limits and exposure balances if that is their capability.
- The `Order` owner manages order statuses.
- Changes on one side are requested via command/event contracts.
- Consumers may maintain their own read models without writing to the owner's data store.

Read models or projections can avoid frequent reverse queries, yet freshness and consistency semantics must be published. If data must be strictly up to date before accepting a decision, an eventually consistent projection may be insufficient; use an authoritative query or appropriate transaction/locking within the right owner.

A clean data boundary clarifies who holds write authority, who has read-only access, and how consumers know which version of data they observe.

## 12. Distinguish real dependency cycles from valid coordination loops

A workflow can contain a step returning feedback to the initiating component without creating a source-code dependency cycle. For example, `Order` emits an event and later receives results from `Inventory`. This is a business lifecycle loop, while modules may still depend on unidirectional contracts.

Distinguish:

- **Dependency cycle:** A needs B and B needs A to compile or call directly.
- **Workflow loop:** a multi-step process whose outcome returns to the initiating point.
- **Feedback loop:** one component's output feeds into subsequent processing as input.
- **Retry loop:** an operation retried per policy.
- **Event cycle:** events triggering one another without a stopping condition.

Workflow loops can be valid if they have explicit states, completion criteria, and owners. Dependency cycles are usually structural problems when they stop modules from changing independently. Event cycles or retry loops can cause load and side effects without idempotency or guards.

Do not break a valid business workflow merely because a diagram has an arrow pointing back. Break direct dependencies and protect the workflow with contracts, state machines, and tests.

## 13. Safe step-by-step refactoring workflow

Breaking a cycle can impact many consumers. Follow a sequence to reduce risk:

1. **Capture current state:** record the dependency graph, runtime paths, data access, and existing tests.
2. **Select one concrete cycle:** document nodes, edges, and why each edge exists.
3. **Determine ownership:** decide who owns data, invariants, and behavior.
4. **Pick a strategy:** move responsibility, consumer-side port, coordinator, events, or dedicated capability.
5. **Design contracts:** include only needed data and operations in public APIs.
6. **Write protective tests:** test behavior, contracts, ownership, and dependency rules.
7. **Add the new path in parallel:** adapters/facades can forward to the legacy implementation during migration.
8. **Migrate consumers incrementally:** monitor actual call paths and data.
9. **Remove legacy paths:** delete imports, direct repository access, or reverse calls no longer needed.
10. **Enable architecture rules:** block cycles from reappearing.
11. **Measure post-refactor:** check cycle count, touched modules, test scope, and change time.
12. **Monitor operations:** confirm latency, error rate, workflow state, and data consistency do not degrade.

When an all-at-once cutover is infeasible, use a strangler approach: keep a compatible facade, migrate each consumer to the new contract, and remove the legacy path only after confirming zero remaining traffic.

## 14. Testing after breaking cycles

Checking that the dependency graph is acyclic is not enough. Prove semantics remain intact and each component can be tested independently.

| Test type | What to verify |
|---|---|
| Domain owner unit tests | Owner invariants and decisions remain correct |
| Application tests | Coordinator invokes ports under proper conditions and ordering |
| Contract tests | Consumers and providers agree on requests, results, and errors |
| Architecture tests | No forbidden reverse imports or cycles exist |
| Integration tests | Adapters, persistence, and message flows work properly |
| Failure-path tests | Timeouts, partial failures, retries, and compensation behave properly |
| Regression tests | Existing use cases preserve committed behavior |
| Observability checks | Correlation IDs, traces, and ownership suffice for diagnostics |

Architecture test example:

~~~ts
it("does not allow Customer to import Order internals", async () => {
  const dependencies = await analyzeDependencies("src/modules/customer");

  expect(
    dependencies.filter(path =>
      path.startsWith("src/modules/order/internal/")
    )
  ).toEqual([]);
});
~~~

This is pseudo-code; `analyzeDependencies` represents the project's dependency analysis helper or tool. Include violation fixtures confirming the rule catches reverse imports and valid fixtures ensuring public contracts remain allowed.

Application tests for coordinators should verify observable outcomes rather than locking onto internal helper call counts. When ordering is a business rule, assert ordering via fake ports or workflow states.

## 15. Cycle-breaking approaches and trade-offs

| Approach | Fits when | Risks to control |
|---|---|---|
| Move responsibility to domain owner | One module decides or writes data it does not own | New owner may bloat if scope is too wide |
| Consumer-side port (DIP) | Consumer needs a capability yet source imports point backward | Port may become too broad or copy provider API |
| Application orchestrator | One use case must coordinate multiple owners | God handlers and domain logic leaking into application layer |
| Mediator | Many participants collaborate without knowing each other | Global service locator/event bus; hard-to-trace flows |
| Event-driven | Immediate reply unnecessary and eventual consistency acceptable | Duplicates, ordering, retries, and workflow state |
| Extract capability | Independent domain concept, data, and invariants exist | Intermediate module lacking real ownership |
| Read model/projection | Consumers need aggregated read data | Staleness and data synchronization |
| Callback/strategy | Only a small behavior needs inversion at a variation point | Callbacks can hide dependencies or runtime call cycles |

Pick the simplest approach protecting ownership and contracts. A small port may suffice for one edge. A workflow coordinator may be needed for multi-step use cases. Events are not inherently better than direct calls; choose based on synchronicity and consistency requirements.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding an interface solely to clear import cycles | Runtime and ownership cycles remain | Inspect call graphs, data access, and semantics |
| Putting all interfaces into Shared/Core | Creates a new unowned coupling point | Place ports with consumers or capability owners |
| Building a global mediator | Control flow hidden and hard to trace | Per-use-case coordinators with explicit dependencies |
| Moving all domain logic into orchestrators | Application layer becomes a god object | Keep invariants in domain owners |
| Using events for operations needing immediate results | Consumers do not know decision state | Use synchronous commands/queries where appropriate |
| Sharing databases to skip APIs | Ownership and migrations remain coupled | Move write authority back to owners |
| Breaking valid workflow loops | Loses necessary business feedback processes | Distinguish workflows from dependency cycles |
| Neglecting partial failure | One step succeeds, another fails leaving half-done state | Workflow state, compensation, and idempotency |
| Keeping legacy paths after migration | Two collaboration styles linger permanently | Monitor traffic and delete compatibility paths |
| Lacking architecture tests | Cycles reappear in future pull requests | Add CI rules for dependency direction |

## 17. Strategy selection example

Suppose `Customer` calls `Order` solely to get the total of unpaid orders, while `Order` calls `Customer` to check customer status.

First ask who owns which data:
- `Order` owns individual orders and payment status.
- `Customer` owns account status.
- A credit policy may need total exposure updated from `Order` changes.

If `Customer` only needs to display order history, use an `Order` query contract or projection; `Customer` does not need to import `OrderRepository`. If credit decisions need up-to-date total exposure, define an authoritative contract or a `Credit` owner managing exposure. If placing an order coordinates checking `Customer`, `Credit`, and `Inventory`, an application coordinator can orchestrate it.

Three solutions are not interchangeable:
- Query contracts solve read needs.
- Credit capabilities solve ownership of credit decisions.
- Coordinators solve use case sequencing.

You may need to combine them, keeping clear which problem each abstraction solves. Do not invent a new `CustomerOrderManager` merely to house all back-and-forth operations if it lacks genuine capability or ownership.

## 18. Measure effectiveness after refactoring

After breaking the cycle, compare against the prior baseline:

- Number of dependency cycles in the source graph.
- Number of back-and-forth runtime calls per request.
- Number of modules accessing data outside their owner.
- Number of modules/consumers touched by an equivalent change.
- Number of tests needed and feedback time.
- Number of dependencies needing mocks to test a module.
- Initialization time and composition root complexity.
- Incident diagnosis time and number of teams needing coordination.
- Latency, error rate, and data consistency.
- Frequency of required simultaneous deployments.

Do not measure only cycle count reaching zero. A refactor can eliminate import cycles yet create a massive orchestrator forcing every change through one central point. Inspect change amplification and ownership after refactoring.

Example positive outcomes:
- `Customer` no longer imports `Order` internals.
- `Order` application depends only on `CustomerEligibilityPort`.
- Adapter maps `Customer` public contract.
- Credit policy has its own owner and contract.
- Use case tests do not need to instantiate both services.
- Internal `Customer` schema changes do not force `Order` edits.
- Workflows still handle timeouts and partial failures properly.

## 19. Review checklist

Before approving a cycle-breaking refactor, ask:

- [ ] Has the exact cycle type been identified: source, runtime, data, domain, event, or release?
- [ ] Does every edge in the cycle have a clear reason and needed data/behavior?
- [ ] Have owners of data, invariants, and decisions been identified?
- [ ] Can responsibility move to the right owner rather than adding an extra layer?
- [ ] Is the port placed on the consumer side when applying Dependency Inversion?
- [ ] Does the coordinator only orchestrate use cases without taking over owner domain logic?
- [ ] Do events genuinely fit async and consistency requirements?
- [ ] Do public contracts avoid exposing internal entities, repositories, and SDK types?
- [ ] Have shared database write paths been removed or controlled?
- [ ] Are timeouts, retries, idempotency, and compensation defined?
- [ ] Do unit, contract, architecture, and integration tests protect the new behavior?
- [ ] Were legacy paths removed after consumers migrated?
- [ ] Does CI enforce rules preventing dependency cycles from returning?
- [ ] Have change amplification, test scope, diagnosis time, and runtime guardrails been measured?

## Conclusion

Effectively breaking dependency cycles starts by uncovering why each edge exists and identifying who owns data, invariants, and decisions. Move responsibilities to domain owners when behavior is misplaced; place ports on the consumer side when source dependencies must be inverted; use application coordinators when a use case genuinely coordinates multiple owners; and use events when business requirements allow asynchrony. An interface or mediator alone cannot eliminate coupling if semantics and ownership keep looping back. Protect refactors with contract tests, architecture rules, and failure-path tests, then re-measure change scope, testing, and diagnostics. The desired result is that each component can evolve within its own responsibility, while collaboration crosses contracts with clear owners and semantics.
