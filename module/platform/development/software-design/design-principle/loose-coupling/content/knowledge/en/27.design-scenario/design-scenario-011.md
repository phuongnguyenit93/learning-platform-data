# Simplifying a Design Overusing Interfaces and Intermediary Layers

A development team is tasked with adding an order summary screen. Tracing a request, they find the controller calls `OrderFacade`, the facade calls `OrderApplicationService`, the service calls `IOrderReader`, the `IOrderReader` implementation calls `OrderReadAdapter`, the adapter calls `SqlOrderGateway`, and only then does the gateway query the database. Most classes merely forward arguments and results. Every class has its own interface, yet most interfaces have a single implementation and guard no meaningful contract.

The original architecture was built with good intentions: separating responsibilities, easing mocking, and preparing to swap databases in the future. Over time, the team noticed that adding a single order field requires touching many files, newcomers struggle to trace flows, tests require heavy mock setups, and schema changes still ripple up into application classes because persistence types leaked through interfaces.

**Simplifying a design overusing interfaces and intermediary layers** is a scenario requiring evaluation of every abstraction by its actual value, then removing pass-through indirection while preserving boundaries with clear responsibilities. The goal is not minimizing class count at all costs. The goal is making collaboration flows readable, pointing dependencies in the right direction, aligning contracts with real capabilities, and isolating implementation changes where they belong.

This lesson uses a design scenario to practice reading dependency graphs, spotting empty intermediary layers, deciding whether to keep or merge interfaces, refactoring safely, and measuring outcomes. It is part of loosely coupled design: reducing ripple effects when implementations change while maintaining clear collaboration contracts.

## 1. Scenario: one request traverses too many layers

A product features an order summary view. The request must retrieve order ID, customer, total amount, status, and creation timestamp. The system currently has this structure:

~~~text
HTTP Controller
      |
      v
OrderSummaryFacade
      |
      v
OrderApplicationService
      |
      v
IOrderReader
      |
      v
SqlOrderReadAdapter
      |
      v
SqlOrderGateway
      |
      v
Database
~~~

Inspecting the code, the team observes:
- The controller only calls the facade and converts the result into an HTTP response.
- The facade only calls the application service with identical arguments.
- The application service only calls `IOrderReader`.
- `SqlOrderReadAdapter` only calls `SqlOrderGateway` and renames the method.
- `SqlOrderGateway` executes a single query.
- Every class has its own interface, yet most interfaces have a single implementation.
- Types like `OrderRow`, `SqlResult`, and `DatabaseRecord` appear in interfaces consumed by the application layer.

The chain has many layers without corresponding division of responsibility. An intermediary layer adds only navigation hops if it protects no policy, ownership, protocol, transaction, or real axis of change.

### An example of pass-through classes

~~~ts
interface IOrderReader {
  getSummary(orderId: string): Promise<OrderSummary>;
}

class SqlOrderReadAdapter implements IOrderReader {
  constructor(private readonly gateway: SqlOrderGateway) {}

  getSummary(orderId: string): Promise<OrderSummary> {
    return this.gateway.getSummary(orderId);
  }
}

class OrderApplicationService {
  constructor(private readonly reader: IOrderReader) {}

  getSummary(orderId: string): Promise<OrderSummary> {
    return this.reader.getSummary(orderId);
  }
}

class OrderSummaryFacade {
  constructor(private readonly service: OrderApplicationService) {}

  getSummary(orderId: string): Promise<OrderSummary> {
    return this.service.getSummary(orderId);
  }
}
~~~

These classes add no new decisions or semantics. They take one parameter, call a single downstream method with the same parameter, and return the result unchanged. Absent framework constraints or specific boundaries, pass-through classes can be removed so the controller invokes the appropriate use case directly.

However, do not conclude that every facade, adapter, or single-implementation interface is redundant. A controller may still translate HTTP requests into use case inputs. An SQL adapter may still be a necessary boundary isolating persistence. What needs evaluation is what each layer protects.

## 2. Why does over-abstraction increase costs?

A useful abstraction reduces what consumers must know. An abstraction with no distinct responsibility forces readers to follow extra names without reducing actual coupling.

Typical costs that emerge:

| Cost | Symptom in this scenario |
|---|---|
| Navigation | Opening many files to trace a simple call |
| Change amplification | Renaming a method forces edits across interface, facade, service, and adapter |
| Test setup | Constructing multiple mocks for pass-through layers |
| False contracts | Interfaces mirror implementation APIs rather than consumer needs |
| Leaked data types | Application layer knows `SqlResult` or `DatabaseRecord` |
| Blurred ownership | Unclear which class owns rules or decisions |
| Harder debugging | Long stack traces carrying no extra context |
| Harder evolution | Every abstraction becomes another point requiring compatibility |

Adding an interface can make source dependencies look more abstract without altering data or semantic coupling. If the application still depends on SQL rows, schema changes still ripple into the application despite the interface between them.

A design with fewer layers can also be tightly coupled if use cases touch SDKs, databases, or shared mutable state directly. Therefore, evaluate boundary quality, not just file counts.

## 3. Signs of an intermediary layer adding no value

Evaluate a class against these signs:

- Methods simply call one collaborator method and return its result unchanged.
- No validation, policy, meaningful mapping, transaction, or error translation exists.
- The interface name nearly duplicates the implementation name and reflects class structure rather than capability.
- The interface exists solely so a container can inject a class.
- No consumer needs a contract independent of the implementation.
- Every change touches both interface and implementation even when behavior is unchanged.
- The class owns no state, invariants, or lifecycle.
- The class merely renames parameters or wraps one call into another method.
- Tests for the class only assert the collaborator was called with the same arguments, guarding no independent behavior.

A one-line method is not automatically redundant. For example, a one-line adapter can be a vital seam shielding the domain from an SDK. A forwarding facade can serve as a compatibility bridge during migration. What warrants scrutiny is a layer with no long-term rationale or whose transitional reason has ended.

### Review questions for each layer

1. If this class is removed, which details must a consumer learn that it currently does not know?
2. Does this class own any decision, invariant, policy, or mapping?
3. Does it guard an external dependency or an ownership boundary?
4. Do multiple consumers need this exact contract?
5. Do framework or protocol constraints require keeping this class?
6. If the implementation changes, where does this class isolate impact?
7. If kept, do tangible benefits outweigh navigation and test-setup costs?

Without concrete answers, the class may just be pure indirection.

## 4. Distinguish valuable interfaces from habitual interfaces

An interface is worth keeping when it expresses a meaningful contract for consumers. It does not need multiple implementations today.

### Valuable interface

~~~ts
type OrderSummary = Readonly<{
  orderId: string;
  customerName: string;
  totalMinor: number;
  currency: string;
  status: "pending" | "paid" | "cancelled";
}>;

interface OrderSummaryQuery {
  get(orderId: string): Promise<OrderSummary | null>;
}
~~~

This contract describes the consumer's need: fetching an `OrderSummary` by ID. It reveals no SQL tables, ORM entities, or join logic. An SQL implementation can run the query; an in-memory implementation can power tests; another implementation can read from a read model. Consumers do not need to know how data is retrieved.

### Interface merely mirroring an implementation

~~~ts
interface IOrderSummaryService {
  getSummary(orderId: string): Promise<OrderSummary>;
}

class OrderSummaryService implements IOrderSummaryService {
  getSummary(orderId: string): Promise<OrderSummary> {
    return this.repository.getSummary(orderId);
  }
}
~~~

If an interface is created out of habit for every class, guards no dependency direction, establishes no distinct contract, and serves no independent consumers, it may provide zero benefit. DI containers can bind concrete classes directly when no abstraction is needed.

### Do not use implementation count as the sole criterion

A port with a single implementation can still be essential if:
- It isolates an SDK or database from application/domain code.
- It serves as the contract between two modules with different owners.
- It provides a test seam for an uncontrollable dependency.
- It preserves proper dependency direction per Dependency Inversion.
- It guards stable semantics while the implementation has its own lifecycle.

Conversely, having three implementations does not prove an interface is good. If all three must share the same internal model or change in lockstep, the abstraction may be placed poorly.

## 5. Classify the layers in the scenario

Before refactoring, tabulate the responsibilities of each layer:

| Component | Question | Initial decision |
|---|---|---|
| HTTP Controller | Does it translate protocols and validate boundary input? | Keep if HTTP mapping is clear |
| `OrderSummaryFacade` | Does it coordinate multiple use cases or policies? | Remove if purely forwarding |
| `OrderApplicationService` | Does it orchestrate use cases or apply policies? | Keep if it has behavior; merge if purely forwarding |
| `IOrderReader` | Does the contract reflect consumer needs and hide SQL? | Keep, rename/narrow if needed |
| `SqlOrderReadAdapter` | Does it isolate SQL/ORM and map to application models? | Keep if it is the persistence boundary |
| `SqlOrderGateway` | Simply wraps one call with no distinct responsibility? | Merge into adapter if it has no separate reuse or lifecycle |
| Database driver | External dependency and concrete implementation | Keep in infrastructure |

This table is a hypothesis to verify against code and callers. Never delete a class solely because its name contains `Facade`, `Service`, `Adapter`, or `Gateway`. Names do not determine value; actual responsibilities do.

## 6. Target design: keep boundaries, drop empty forwarding

For a simple use case, the architecture can streamline to:

~~~text
HTTP Controller
      |
      v
GetOrderSummary
      |
      v
OrderSummaryQuery (port)
      ^
      |
SqlOrderSummaryQuery (adapter)
      |
      v
Database
~~~

The controller turns requests into inputs and results into HTTP responses. `GetOrderSummary` holds the use case when policies or access checks exist. The port describes the summary-reading capability. The adapter runs the query and maps records to application types.

If the use case is a single query with no policies, the controller can invoke a lean application query handler. Do not add a separate facade solely to forward calls. If a framework requires controllers to call a service class, that class itself can be the use case—no duplicate interface needed.

The goal is not cramming everything into the controller. Controllers should not write SQL, enforce domain rules, or instantiate SDKs. Persistence and external boundaries still need protection.

## 7. Refactoring code: before and after

### Before: multiple layers forwarding together

~~~ts
interface IOrderReader {
  getSummary(orderId: string): Promise<OrderSummary | null>;
}

class SqlOrderGateway {
  constructor(private readonly db: SqlClient) {}

  getSummary(orderId: string): Promise<OrderSummary | null> {
    return this.db.queryOne(
      "SELECT order_id, customer_name, total_minor, currency, status FROM order_summary WHERE order_id = ?",
      [orderId]
    );
  }
}

class SqlOrderReadAdapter implements IOrderReader {
  constructor(private readonly gateway: SqlOrderGateway) {}

  getSummary(orderId: string): Promise<OrderSummary | null> {
    return this.gateway.getSummary(orderId);
  }
}

class OrderApplicationService {
  constructor(private readonly reader: IOrderReader) {}

  getSummary(orderId: string): Promise<OrderSummary | null> {
    return this.reader.getSummary(orderId);
  }
}

class OrderSummaryFacade {
  constructor(private readonly service: OrderApplicationService) {}

  getSummary(orderId: string): Promise<OrderSummary | null> {
    return this.service.getSummary(orderId);
  }
}
~~~

Here `SqlOrderGateway` and `SqlOrderReadAdapter` can be merged if the gateway has no separate lifecycle, transaction scope, reuse, or responsibility. `OrderSummaryFacade` can be removed if it only forwards. `OrderApplicationService` can stay if it performs use case logic—such as access control, audit logging, or combining multiple data sources.

### After: small port and adapter owning persistence

~~~ts
type OrderSummary = Readonly<{
  orderId: string;
  customerName: string;
  totalMinor: number;
  currency: string;
  status: "pending" | "paid" | "cancelled";
}>;

interface OrderSummaryQuery {
  get(orderId: string): Promise<OrderSummary | null>;
}

interface SqlClient {
  queryOne<T>(
    sql: string,
    parameters: readonly unknown[]
  ): Promise<T | null>;
}

type OrderSummaryRow = {
  order_id: string;
  customer_name: string;
  total_minor: number;
  currency: string;
  status: string;
};

class SqlOrderSummaryQuery implements OrderSummaryQuery {
  constructor(private readonly db: SqlClient) {}

  async get(orderId: string): Promise<OrderSummary | null> {
    const row = await this.db.queryOne<OrderSummaryRow>(
      "SELECT order_id, customer_name, total_minor, currency, status FROM order_summary WHERE order_id = ?",
      [orderId]
    );

    if (!row) {
      return null;
    }

    return {
      orderId: row.order_id,
      customerName: row.customer_name,
      totalMinor: row.total_minor,
      currency: row.currency,
      status: mapOrderStatus(row.status)
    };
  }
}
~~~

The port contains neither `OrderSummaryRow` nor `SqlClient`. The adapter knows SQL and maps persistence types to the application contract. When database columns change, edits are concentrated in the adapter and related migrations.

The use case can stay lean:

~~~ts
class GetOrderSummary {
  constructor(private readonly summaries: OrderSummaryQuery) {}

  execute(orderId: string): Promise<OrderSummary | null> {
    return this.summaries.get(orderId);
  }
}
~~~

If `GetOrderSummary` has no dedicated policies, mappings, or orchestration and exists purely to forward, you can remove this class and let the controller depend directly on `OrderSummaryQuery`. This decision depends on frameworks, application-layer conventions, and actual responsibilities. Never keep a class solely because textbook diagrams show Controller, Service, and Repository.

## 8. Controller boundary is not an empty intermediary

A controller has genuine responsibility when it:
- Parses route parameters and request bodies.
- Validates protocol formatting.
- Authenticates identity and passes required context.
- Invokes the use case.
- Translates outcomes into status codes, headers, and response bodies.
- Maps application errors to HTTP errors per conventions.

A controller should not:
- Write SQL.
- Decide domain policies.
- Know ORM entities.
- Arbitrarily select payment providers.
- Instantiate infrastructure dependencies per request.

For example:

~~~ts
class OrderSummaryController {
  constructor(private readonly getSummary: GetOrderSummary) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const orderId = parseOrderId(request.params.orderId);
    const summary = await this.getSummary.execute(orderId);

    if (!summary) {
      return { statusCode: 404, body: { error: "order-not-found" } };
    }

    return { statusCode: 200, body: summary };
  }
}
~~~

A controller is not useless indirection because it translates HTTP semantics into application use cases. If a framework already provides route handlers carrying that exact responsibility, do not add another controller wrapper just to invoke a controller.

## 9. Keep an intermediary layer when it truly orchestrates

An orchestration layer is justified when a use case combines multiple actions or policies. For example, the Order Summary screen needs to:
- Read order data from the Order owner.
- Check view permission from `AccessPolicy`.
- Read delivery status from Fulfillment.
- Mask certain fields based on user role.

Then a query handler carries genuine responsibility:

~~~ts
interface AccessPolicy {
  canViewOrder(userId: string, orderId: string): Promise<boolean>;
}

interface FulfillmentQuery {
  getStatus(orderId: string): Promise<string | null>;
}

class GetOrderDetails {
  constructor(
    private readonly orders: OrderSummaryQuery,
    private readonly access: AccessPolicy,
    private readonly fulfillment: FulfillmentQuery
  ) {}

  async execute(
    userId: string,
    orderId: string
  ): Promise<OrderDetails | null> {
    if (!(await this.access.canViewOrder(userId, orderId))) {
      throw new AccessDeniedError();
    }

    const order = await this.orders.get(orderId);
    if (!order) {
      return null;
    }

    const fulfillmentStatus = await this.fulfillment.getStatus(orderId);

    return {
      ...order,
      fulfillmentStatus
    };
  }
}
~~~

`GetOrderDetails` is not a pass-through class. It coordinates three collaborators, enforces policy, and builds a use-case-specific read model. Removing it would force the controller to know access rules, data sources, and composition logic—pushing coupling to an inappropriate boundary.

An intermediary layer is worth keeping when it owns decisions, orchestration, or mapping—not merely because it sits between two classes.

## 10. Place interfaces on the consumer side and preserve dependency direction

When the application needs a capability from persistence, the port should reflect application needs. Infrastructure adapters implement that port.

~~~text
Application
    |
    v
OrderSummaryQuery (port)
    ^
    |
Infrastructure adapter
    |
    v
SQL client / ORM
~~~

No interface is needed for `SqlOrderSummaryQuery` if no consumer needs a different contract. The useful interface is `OrderSummaryQuery` because the application depends on it and it hides persistence details.

This applies Dependency Inversion: high-level policies do not depend on database details; database details depend on contracts owned by the application. If an interface is simply generated alongside every class to mirror that class, Dependency Inversion is likely misapplied.

A practical rule:
- Define ports from consumer needs.
- Place ports in the layer/owner controlling the semantics the consumer requires.
- Let adapters depend on ports and concrete implementations.
- Keep vendor, ORM, and SQL result types out of ports.
- Never create interfaces solely so a dependency injection container can bind them.

## 11. The composition root still knows concrete implementations

After merging pass-through layers, dependency wiring should be simple and clear:

~~~ts
const db = createSqlClient(config.database);
const orderSummaryQuery = new SqlOrderSummaryQuery(db);
const getOrderSummary = new GetOrderSummary(orderSummaryQuery);
const controller = new OrderSummaryController(getOrderSummary);
~~~

If you chose to drop `GetOrderSummary` because it only forwarded:

~~~ts
const db = createSqlClient(config.database);
const orderSummaryQuery = new SqlOrderSummaryQuery(db);
const controller = new OrderSummaryController(orderSummaryQuery);
~~~

Both options can make sense depending on the use case and framework. What matters is not inventing a registry, factory, or container abstraction just to wire a straightforward dependency when the composition root can do it directly.

A DI container is a wiring tool, not a reason every class must have an interface. Containers can bind concrete classes directly whenever no abstraction is required. Contracts exist for boundaries and semantics, not container configuration.

## 12. Testing after simplification

A good refactoring preserves behavior while making tests easier to understand.

### Unit tests for use cases with policies

When `GetOrderDetails` checks permissions and coordinates data sources, use fakes for those exact ports:

~~~ts
class FakeOrderSummaryQuery implements OrderSummaryQuery {
  constructor(private readonly value: OrderSummary | null) {}

  async get(): Promise<OrderSummary | null> {
    return this.value;
  }
}

class FakeAccessPolicy implements AccessPolicy {
  constructor(private readonly allowed: boolean) {}

  async canViewOrder(): Promise<boolean> {
    return this.allowed;
  }
}

class FakeFulfillmentQuery implements FulfillmentQuery {
  constructor(private readonly value: string | null) {}

  async getStatus(): Promise<string | null> {
    return this.value;
  }
}
~~~

Tests should guard:
- Unauthorized users never read sensitive data when policy is checked upfront.
- Missing orders return not-found results.
- Valid orders combine fulfillment status accurately.
- Provider errors map according to contract.

If a class merely forwards calls, do not write a dedicated unit test solely asserting it called its collaborator with identical arguments. Test behavior at meaningful boundaries and test adapters with appropriate integration/contract tests.

### Integration tests for adapters

`SqlOrderSummaryQuery` must be tested against a test database or test adapter to verify:
- SQL queries are valid.
- Rows map cleanly to `OrderSummary`.
- Missing fields or invalid statuses are handled per contract.
- Queries never leak SQL rows into the application.
- New migrations/schemas remain compatible.

### Architecture tests

Enforce rules preventing the application from importing SQL clients or ORM models:

~~~ts
it("keeps SQL implementation details outside application", async () => {
  const imports = await analyzeImports("src/application");

  expect(imports).not.toContain("src/infrastructure/sql/SqlClient");
  expect(imports).not.toContain("src/infrastructure/sql/OrderSummaryRow");
});
~~~

This is pseudocode; `analyzeImports` represents your project's dependency analysis tool. Test rules against a violating fixture to confirm they actually catch illegal imports.

## 13. Safe refactoring workflow

Do not delete multiple layers simultaneously before knowing all consumers and compatibility needs. Proceed step by step:

1. **Map the call graph:** trace a request's path from controller to database or external provider.
2. **Find callers:** identify every consumer of each interface and class.
3. **Read method bodies:** tag pass-through classes, mapping classes, validating classes, and orchestrating classes.
4. **Identify owners:** locate who owns policies, data, transactions, and contracts.
5. **Classify boundaries:** framework, module, persistence, SDK, messaging, or test seams.
6. **Propose target graph:** sketch the shorter flow and justify remaining responsibilities.
7. **Write characterization tests:** lock down current behavior before moving code.
8. **Collapse empty forwarding layers:** inline pass-through methods into consumers or appropriate use cases.
9. **Keep/narrow valuable ports:** change data types if contracts leak implementation details.
10. **Migrate callers:** update each consumer to the new contract.
11. **Delete legacy paths:** remove old interfaces/adapters only when zero callers remain.
12. **Add architecture rules:** prevent misdirected dependencies from returning.
13. **Re-measure:** navigation hops, touched file count, test setup, and change blast radius.
14. **Observe post-release:** monitor errors, latency, and integration behavior.

If an interface is already a public API or used by other modules, plan a migration. You can retain a compatibility facade temporarily, deprecate the old API, and remove it once consumers transition. Never delete a public contract solely because internal code finds it redundant.

## 14. Examples of keeping, merging, or removing decisions

| Component | Keep when | Merge/remove when |
|---|---|---|
| Controller | Translates protocols, auth context, and HTTP responses | Merely calls another controller adding no behavior |
| Facade | Shields multiple subsystems or orchestrates use cases | Merely forwards a single method |
| Application service | Enforces policies, transactions, or orchestration | Merely renames a method and calls a repository |
| Port/interface | Protects dependency direction, ownership, or contracts | Merely mirrors public methods of a concrete class |
| Adapter | Maps protocols/SDKs/ORMs to internal contracts | Merely forwards without isolating any dependency |
| Repository | Preserves persistence boundary and aggregate semantics | Acts as a generic CRUD wrapper exposing the ORM |
| Factory | Encapsulates policy- or lifecycle-driven creation | Merely calls one fixed constructor |
| Manager | Enforces lifecycle/state rules | Serves as a dumping ground for unrelated methods |
| DTO mapper | Converts schemas across semantically distinct boundaries | Performs meaningless field renames or pointless duplication |
| DI container | Complex wiring with real scopes/lifecycles | Used to resolve every dependency inside domain logic |

This table is a guide for evaluation, not an automated rule. Base decisions on actual responsibilities and callers.

## 15. Cases where seemingly simple indirection must stay

Some one-method adapters or classes still hold genuine value:

**Wrapping third-party SDKs:** adapters map vendor errors, retry semantics, timeouts, and data types into internal contracts. Removing them leaks SDKs into the application.

**Module boundaries:** public contracts let consumers use capabilities without importing internal classes. Adapters or facades can preserve compatibility while modules refactor.

**Transaction boundaries:** an application service coordinating multiple repositories in one transaction holds a real responsibility even if its method looks brief.

**Authorization policies:** a handler checking permissions before returning data guards an invariant and should not be stripped down into the controller.

**Test seams:** ports for clocks, filesystems, or uncontrollable providers enable testing time, failures, and side effects. Create seams only when behavior genuinely requires test control.

**Compatibility facades:** during API changes, a temporary forwarding layer lowers risk for consumers. Ensure it has an owner and clear removal criteria.

Simplification does not mean flattening every layer. Keep seams with real responsibilities and remove indirection that has lost its reason to exist.

## 16. Mistakes from over-simplifying

| Over-simplification | Risk | Control |
|---|---|---|
| Letting controllers query databases directly | Protocol layer learns persistence and SQL | Keep adapters and ports at boundaries |
| Deleting every single-implementation interface | Application couples to concrete adapters or SDKs | Evaluate ownership and dependency direction |
| Merging domain services into controllers | Business policies tie to HTTP | Preserve use case/domain responsibilities |
| Deleting a facade acting as a public contract | Breaks external consumers | Plan migration and compatibility windows |
| Merging services with different reasons to change | Cohesion drops, coupling rises | Group by capability and ownership |
| Dropping tests because there are fewer classes | Regressions slip through | Keep behavior/contract/integration tests |
| Building one giant class out of many small ones | God object with unrelated dependencies | Check cohesion and reasons to change |
| Letting adapters map semantics wrongly | Consumers get data or errors breaking contracts | Contract tests and mapping tests |
| Deleting real orchestration | Business sequences and ordering scatter | Keep coordinators with clear responsibilities |

When simplifying, fewer classes alone do not prove a better design. If controllers learn SQL, or one service orchestrates every domain, coupling has merely moved.

## 17. Measure outcomes before and after

Record a baseline prior to refactoring to evaluate impact. Practical metrics include:

| Metric | Before refactoring | Expected after refactoring |
|---|---|---|
| Navigation hops from controller to query | Count forwarding classes and methods | Fewer hops while boundaries stay clear |
| Files edited per query/schema change | Count files actually touched | Edits localized to adapter/migration |
| Interfaces lacking independent contracts | List callers and implementations | Only ports with owners/capabilities remain |
| Use case test setup | Mocks/fakes and wiring required | Only real collaborators need fakes |
| Time to understand a request path | Observe onboarding/debugging | Shorter, clearer call graph |
| Dependency leakage | SQL/ORM/SDK imports in application | Infrastructure types stay out of ports |
| Test feedback | Test scope and execution time | Tests target right boundaries without dropping protection |
| Regressions | Bugs from schema/implementation changes | No rise in defects or runtime errors |

Do not set an arbitrary target like cutting class count by 50% without knowing which classes cause overhead. A necessary adapter stays even if file counts do not drop. Success shows up as smaller change blast radii, easier-to-drive tests, and clear ownership for readers.

## 18. Extension scenario: when a second consumer appears

After streamlining the architecture, a new Reporting screen also needs `OrderSummary`. Now a genuine second consumer exists.

Do not reflexively add a `Facade` or `Manager`. Check:
- Do both consumers need identical semantics or different data?
- Is the current contract small and stable enough?
- Are there fields needed by only one consumer?
- Do access policies differ?
- Is a separate read model needed for reporting?

If both consumers need the exact same capability, `OrderSummaryQuery` can remain a shared port. If Reporting needs large aggregated datasets with different freshness requirements, create a separate `OrderReportingQuery` rather than bloating the existing contract.

Multiple consumers are evidence for evaluating a contract, not an automatic reason to insert an intermediary layer.

## 19. Scenario review checklist

Before merging the refactoring, confirm:

- [ ] Has the call graph from entry point to external dependency been mapped?
- [ ] Have all callers of interfaces/classes being merged been located?
- [ ] Does every remaining class own a concrete policy, mapping, ownership, lifecycle, or boundary?
- [ ] Have pure pass-through classes been evaluated for inlining or removal?
- [ ] Do remaining ports describe consumer capabilities rather than implementation APIs?
- [ ] Are SQL, ORM, and SDK types kept outside application/domain contracts?
- [ ] Do controllers remain strictly protocol-focused without persistence/domain logic?
- [ ] Are necessary orchestration and transaction boundaries preserved?
- [ ] Do public APIs and external consumers have a migration plan?
- [ ] Do characterization, unit, contract, and integration tests protect behavior?
- [ ] Do architecture rules block misdirected dependencies from returning?
- [ ] Have change amplification, test setup, and dependency leakage been re-measured?
- [ ] Have you avoided creating a new class or interface merely to rename a deleted one?

## Conclusion

Simplifying an architecture that overuses interfaces and intermediary layers begins by tracing a request and asking which responsibility each class protects. Pass-through facades, services, or gateways can be removed; technical adapters with no separate lifecycle can be merged; yet ports protecting dependency direction, adapters isolating SDKs/ORMs, controllers handling protocols, and application handlers enforcing policies or orchestration must stay. A single-implementation interface still holds value when it serves as a consumer's contract; a multi-implementation interface can still be wrong if semantics are not shared. Safe refactoring requires finding callers, testing behavior, migrating incrementally, and re-measuring change scope. Good design is not the design with the most abstractions or the fewest classes—it is the design with the exact boundaries needed so each component changes strictly within its own scope of responsibility.
