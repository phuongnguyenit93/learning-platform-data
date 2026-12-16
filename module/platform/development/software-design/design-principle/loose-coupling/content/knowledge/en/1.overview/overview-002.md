# How coupling expresses dependencies between parts

When a small change in one class forces many other classes to be modified as well, the system is showing signs of tight coupling. For example, changing how orders are stored causes the payment flow, notification sending, and reporting to all change even though their business logic has not changed. To design maintainable components, you first need to understand where parts depend on each other, what they depend on, and how far that dependency propagates change impact.

In software design, **coupling** describes the degree to which one component needs to know about or rely on another component to complete its work. A component can be a function, class, module, service, or external system. Software needs components to collaborate, so not every dependency can be eliminated. The goal of loosely coupled design is to restrict dependencies to necessary, stable, and well-scoped contracts.

## 1. Identifying a dependency relationship

Suppose **CheckoutService** processes payments and saves orders. It may depend on an order storage repository (**OrderRepository**). This relationship becomes problematic when **CheckoutService** has to know which database the repository uses, what the table is named, how the insert statement is constructed, or how to initialize the connection itself.

A dependency typically has several dimensions:

- **Direction of dependency:** which component calls, instantiates, or reads data from which component? Unidirectional dependencies are generally easier to trace than mutual call relationships.
- **Scope of dependency:** does a component only know one public operation, or does it have to know many classes, data structures, and implementation details?
- **Stability:** does the component depend on a rarely changing contract or on frequently changing details?
- **Degree of constraint:** do both sides only need to agree on the result, or must they also follow a specific call order, hidden state, timing, or concrete format?
- **Replaceability and testability:** can one component be replaced with another implementation or a fake object without modifying the consuming component?

The number of calls alone is not enough to conclude whether coupling is high or low. A module can call a stable API many times while still depending very little on how that API is implemented. Conversely, even a single direct access to another module's internal state can create a very fragile dependency.

## 2. Common forms of coupling

The forms below are a practical way to analyze coupling, not a single taxonomy that applies universally to every language or architecture.

| Form of dependency | Manifestation | Impact when changing |
|---|---|---|
| Implementation dependency | Directly instantiating concrete classes, calling library-specific or database-specific methods | Changing technology or implementation can force consumers to change as well |
| Data structure dependency | Directly reading internal fields, sharing mutable objects, or relying on table schemas | Changes to data representation spread to many places |
| Control and ordering dependency | Having to call initialize() before save(), or passing flags to control hidden behavior | Wrong ordering or state makes behavior unpredictable |
| Shared state dependency | Multiple components reading and writing global variables or mutable singletons | Hard to tell which component caused invalid state; tests easily interfere with each other |
| Contract dependency | Both sides agree on operation names, data types, result semantics, and errors | This is a necessary dependency; risk is bounded if the contract is small and stable |

Distinguish **dependency on a contract** from **dependency on implementation details**. An ordering service needs to know that saving an order can succeed or fail. It typically does not need to know whether that operation uses SQL, writes to a file, or sends a request to a remote storage service.

Contracts can also contain implicit assumptions. For example, a `save()` method might return immediately before data is durably persisted, or only finish after the transaction is committed. If the caller relies on the wrong assumption, the two components are still tightly coupled semantically even if the method signature is very small. Therefore, a contract must describe semantics and execution preconditions, not just function names and parameter types.

## 3. Comparing tight coupling and loose coupling

The example below uses TypeScript. In the initial version, **CheckoutService** creates a concrete SQL repository itself and calls an operation tied to the storage mechanism:

~~~ts
class CheckoutService {
  private readonly orders = new SqlOrderRepository();

  async checkout(order: Order): Promise<void> {
    await this.orders.insertIntoOrdersTable(order);
  }
}
~~~

This class is taking responsibility for payment processing, choosing the storage implementation, and instantiating the dependency. If you switch to another repository, change how connections are initialized, or rename the operation based on SQL details, the code of **CheckoutService** also has to change. Testing payment logic in isolation is even harder because the class creates the real dependency itself.

A small contract can be placed at the boundary between business logic and storage:

~~~ts
interface OrderRepository {
  save(order: Order): Promise<void>;
}

class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async checkout(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
~~~

A SQL implementation satisfying that contract:

~~~ts
class SqlOrderRepository implements OrderRepository {
  constructor(private readonly database: SqlDatabase) {}

  async save(order: Order): Promise<void> {
    // Convert Order into a statement suitable for the database.
    await this.database.insertOrder(order);
  }
}

const checkout = new CheckoutService(
  new SqlOrderRepository(database)
);
~~~

**CheckoutService** relies solely on the capability to save an order. Initialization in the application's composition root selects the concrete implementation and passes it in. When the database needs to change, another class implementing **OrderRepository** can be supplied; payment logic does not need to know about that replacement, provided the new implementation preserves the contract semantics.

In unit tests, a fake object can be passed in:

~~~ts
const savedOrders: Order[] = [];

const fakeRepository: OrderRepository = {
  async save(order) {
    savedOrders.push(order);
  }
};

const checkout = new CheckoutService(fakeRepository);
await checkout.checkout(sampleOrder);

// Verify savedOrders contains sampleOrder.
~~~

The fake object lets you verify **CheckoutService**'s behavior without a database connection. This test verifies how the class uses the contract; it does not prove that the SQL implementation stores data properly. The SQL implementation still needs separate integration or contract tests.

## 4. Principles that help reduce unnecessary dependencies

### Encapsulating internal details (encapsulation)

Encapsulation keeps state and execution details inside a boundary while exposing meaningful public operations. Consuming components should request an action such as `save(order)` rather than reading table schemas, mutating individual internal fields, or orchestrating multiple implementation steps.

A well-encapsulated boundary has the following characteristics:

- Internal state is protected against arbitrary modification.
- The public API contains only the operations and data needed for collaboration.
- Changing the internal representation does not force callers to change.
- Invariants are maintained where that data or business rule is owned.

Encapsulation does not automatically produce loose coupling. If the public API exposes too many details, callers remain tightly coupled even if fields are declared `public` or `private` according to language syntax.

### Dependency Inversion

Dependency Inversion encourages high-level business policies and low-level technical details to both depend on an appropriate abstraction. The abstraction expresses what the business needs, while the adapter or concrete implementation fulfills that contract.

In the example above, **CheckoutService** is the high-level business logic; **SqlOrderRepository** is the storage detail. The **OrderRepository** contract defines the capability the business needs. Consequently, database changes have little reason to leak into the checkout flow.

Dependency Inversion does not mean creating an interface for every class. An abstraction is useful when it protects a boundary likely to change, separates policy from infrastructure, or establishes a collaboration point that needs testing. A small, stable class with a single rarely changing implementation may not need an extra layer of abstraction.

### Dependency Injection

Dependency Injection is the practice of supplying collaborators from outside rather than letting a component locate or create them itself. Constructor injection is often easy to read because the parameter list clearly shows what a class requires:

~~~ts
class NotificationService {
  constructor(
    private readonly sender: MessageSender,
    private readonly clock: Clock
  ) {}
}
~~~

At initialization, the application passes the appropriate **MessageSender** and **Clock**. In tests, fake objects can be passed; in production, a messaging adapter and the system clock can be provided.

A DI container can assist with object creation and lifecycle management, but it should be configured at the application's composition root. If every class accesses a global service locator or mutable singleton to obtain its dependencies, collaboration requirements become obscured and harder to test.

### Designing clear contracts

A collaboration contract should clarify:

- **Capabilities:** which operations does the provider commit to perform?
- **Data:** which fields are required, and how are formats and units interpreted?
- **Results and errors:** what are the success conditions, what errors may occur, and how should the caller handle them?
- **Timing:** is the operation synchronous or asynchronous, and is there a timeout?
- **Transactions and idempotency:** when is data committed, and does retrying cause duplicate side effects?
- **Compatibility:** which changes preserve compatibility with current consumers?

An abstraction with too many methods, optional parameters, and control flags may simply move complexity into an interface. A good contract focuses on the consumer's real needs and avoids exposing provider-specific details.

## 5. Coupling across services and via messaging

In multi-service architectures, HTTP calls or messaging can create clearer deployment boundaries. However, network communication still creates dependencies: both sides must agree on schemas, field meanings, authentication, errors, versioning, and behavior when the other party is unavailable.

Event messages can reduce the event publisher's direct knowledge of subscribers. For example, the order service emits **OrderPlaced**; the notification service subscribes to that event to send emails. The publisher does not need to call the notification service directly. Even so, event schemas, delivery guarantees, processing order, retries, and duplicate handling remain part of the contract. Asynchronous communication can also cause data across services to update at different points in time.

Therefore, choosing direct calls or events should be based on business and operational requirements. Adding queues or splitting services solely to reduce call counts can make the system harder to trace if there is no actual need for independence, load scaling, or processing-time decoupling.

## 6. Evaluating and testing boundaries

You can evaluate a dependency relationship by asking questions about a concrete change:

1. If the database, library, or provider changes, which modules must be edited?
2. If the internal data structure changes, are any external components relying on that structure?
3. Must the consumer know a specific call order or hidden state to use the API correctly?
4. Can the implementation be replaced with a fake object in tests without modifying business code?
5. If the contract changes, can affected parties and migration steps be clearly identified?

Testing should cover both sides of the boundary:

- **Unit tests:** use fakes or stubs to verify the consumer's business logic independently of infrastructure.
- **Contract tests:** verify that the adapter implements the interface and semantics expected by the consumer.
- **Integration tests:** verify that real components connect properly and handle errors and data accurately in a realistic environment.

Testing with overly detailed mocks can inadvertently lock down internal implementation details. Prefer testing the outcomes and behavior promised by the contract. For inter-service contracts, schema and version-compatibility tests help detect breaking changes for consumers early.

## 7. Practical workflow when a module is tightly coupled

When you notice a change propagating across multiple parts, follow this sequence:

1. **Trace the change:** identify the originating component, affected components, and shared assumptions.
2. **Locate volatile parts:** such as databases, external providers, file formats, or communication protocols.
3. **Choose a boundary:** keep responsibilities and data within one component; have other parts collaborate via a meaningful API.
4. **Minimize the contract:** expose only the necessary operations, data, and guarantees.
5. **Supply dependencies from outside:** use constructors or the application's DI mechanism to select implementations.
6. **Test both sides:** test business logic through fakes, then test the adapter against the contract and real infrastructure.
7. **Monitor the cost:** if the abstraction makes reading code, coordination, or error handling more complex than the benefit it provides, revisit the boundary.

A loosely coupled design usually goes hand in hand with high cohesion: each component focuses on a related set of responsibilities, while components collaborate through a right-sized contract. Splitting a module into too many tiny parts can increase the number of boundaries to manage without reducing change impact.

## Conclusion

Coupling shows how much parts of a system depend on each other and on what assumptions. Coupling becomes hard to manage when one component has to know another component's implementation details, internal structures, shared state, or hidden sequences. Encapsulation, small and clear contracts, Dependency Inversion, Dependency Injection, and boundary testing help constrain those assumptions. The desired outcome is that when a detail changes, the impact stays contained within the part that owns that detail, while collaborators continue operating under the agreed contract.
