# Using Composition and Delegation to Limit What Needs to Be Known

When a component inherits from a large class or directly accesses many internal objects, it often knows more than necessary to fulfill its responsibility. Changes in a parent class, object structure, or how a collaborator operates can propagate to places that do not own those changes.

**Composition** builds a component's behavior by assembling collaborators with distinct responsibilities. **Delegation** lets a component hand off a specific operation to an appropriate collaborator rather than implementing it itself or inheriting all of its behavior. Combining these two techniques keeps boundaries clear: a component knows the contract it needs, while internal details remain encapsulated where they are owned.

In loose coupling design, composition and delegation support encapsulation, Dependency Inversion, and dependency injection. They allow changing an implementation with minimal impact on the rest of the system, while keeping collaboration flows understandable and testable.

## 1. Understanding Composition and Delegation

### 1.1. Composition: Building Behavior from Collaborating Components

Composition is how an object uses other objects to accomplish its responsibility. Each collaborator owns a portion of behavior with its own boundary.

For example, an order placement flow can be composed of:

- OrderValidator checks input conditions.
- InventoryReservation reserves stock.
- PaymentGateway processes payment.
- OrderRepository persists the order.
- EventPublisher emits events after the order is confirmed.

OrderCheckout coordinates those capabilities to fulfill the use case. It does not need to know how InventoryReservation locks records, how PaymentGateway makes HTTP calls, or how OrderRepository builds SQL statements.

Composition can be represented with a diagram:

~~~mermaid
flowchart TD
    CHECKOUT[OrderCheckout]
    VALIDATOR[OrderValidator]
    INVENTORY[InventoryReservation]
    PAYMENT[PaymentGateway]
    ORDERS[OrderRepository]
    EVENTS[EventPublisher]

    CHECKOUT --> VALIDATOR
    CHECKOUT --> INVENTORY
    CHECKOUT --> PAYMENT
    CHECKOUT --> ORDERS
    CHECKOUT --> EVENTS
~~~

The arrows represent usage relationships: OrderCheckout knows the collaboration contracts it needs. Each collaborator keeps the implementation details of its own responsibility.

### 1.2. Delegation: Handing an Operation Off to a Collaborator

Delegation occurs when a component receives a request and forwards the appropriate portion of work to a collaborator.

~~~ts
interface StockHoldPort {
  reserve(orderId: string, sku: string, quantity: number): Promise<string>;
}

class OrderCheckout {
  constructor(
    private readonly inventory: StockHoldPort,
  ) {}

  async reserveItems(
    orderId: string,
    sku: string,
    quantity: number,
  ): Promise<string> {
    return this.inventory.reserve(orderId, sku, quantity);
  }
}
~~~

OrderCheckout does not query inventory tables itself or decide how stock is held. It delegates the operation to InventoryReservation. The contract specifies what can be requested; the adapter or service executes the details.

Delegation can return results to the caller, forward errors according to the contract, or coordinate multiple steps. The key point is that the responsibility is performed by the collaborator that owns that capability.

### 1.3. Composition and Delegation Complement Each Other

Composition determines which collaborators a component is built from. Delegation describes how the component hands off part of its behavior to a collaborator.

| Concept | Core Question | Example |
|---|---|---|
| Composition | Which collaborators make up the component? | OrderCheckout holds validator, inventory port, and repository |
| Delegation | Who performs the specific operation? | OrderCheckout asks InventoryReservation to reserve stock |
| Encapsulation | Which details do outsiders need to know? | Callers only see the checkout method |
| Dependency Injection | Who supplies the implementation? | Composition root passes adapters into constructor |

A design can use composition without delegation if it merely holds data from other objects. Conversely, delegation usually requires a collaborator supplied via composition or another assembly mechanism.

## 2. Limiting What Needs to Be Known with Small Contracts

### 2.1. Depend Only on Needed Capabilities

Suppose a class receives a large service object that has read, write, delete, refund, and notification methods. If the class only needs to reserve stock, it should not depend on that entire API.

Define a narrow port:

~~~ts
interface StockReservation {
  reserve(input: {
    orderId: string;
    sku: string;
    quantity: number;
    requestId: string;
  }): Promise<{ reservationId: string }>;
}
~~~

The client only knows the reservation operation and required result. It does not know inventory administration operations or the internal structure of InventoryService.

This applies the Interface Segregation Principle: the client depends on the group of methods matching its needs. Dependency Inversion adds the principle that the client depends on an abstraction, while a concrete adapter implements that abstraction.

### 2.2. Do Not Pass Entire Internal Objects Across Boundaries

A collaborator should not receive an entire Order aggregate if it only needs an order ID, SKU, and quantity. Passing minimal data has several benefits:

- Reduces how much the collaborator needs to know about the caller.
- Avoids depending on unrelated properties.
- Limits sensitive data passed across boundaries.
- Keeps contracts stable when internal structures change.
- Makes tests easier to focus on the inputs actually required.

For example, InventoryReservation accepts ReservationRequest instead of the entire Order:

~~~ts
type ReservationRequest = {
  orderId: string;
  lines: Array<{
    sku: string;
    quantity: number;
  }>;
  requestId: string;
};

interface InventoryReservation {
  reserve(input: ReservationRequest): Promise<Reservation>;
}

type Reservation = {
  id: string;
  status: "Reserved" | "Rejected";
};
~~~

This contract states what data is needed for the reservation operation. If Order adds a shipping address, notes, or promotional info, InventoryReservation does not need to change if that data is unrelated to reserving stock.

### 2.3. Name by Responsibility

Collaborator names should describe capabilities or roles, such as StockReservation, PaymentAuthorization, OrderRepository, or Clock. Avoid generic names like Helper, Manager, or CommonService when they do not convey responsibility.

Clear names immediately tell readers what a component is allowed to know and do. They also reduce the tendency to add unrelated methods to an existing abstraction.

## 3. Using Composition Instead of Unnecessary Inheritance

### 3.1. Inheritance Can Expose Too Many Details

Inheritance creates a relationship between subclass and parent class. Subclasses typically depend on:

- Public and protected methods of the parent class.
- State and initialization order of the parent class.
- Assumptions the parent class makes about overriding.
- Behavioral changes in new versions of the parent class.

For example, an order processing class inherits from a large service class just to reuse a save operation:

~~~ts
class BaseService {
  protected database: DatabaseClient;

  async saveRecord(record: unknown): Promise<void> {
    await this.database.save(record);
  }

  async deleteRecord(id: string): Promise<void> {
    await this.database.delete(id);
  }
}

class OrderService extends BaseService {
  async saveOrder(order: Order): Promise<void> {
    await this.saveRecord(order);
  }
}
~~~

OrderService inherits the ability to delete records as well and directly depends on database details even though it only needs to save orders. If BaseService changes its constructor or persistence approach, the subclass may be affected.

### 3.2. Replace with Composition via a Repository Port

Create a contract containing only the needed capability:

~~~ts
interface OrderWriter {
  save(order: Order): Promise<void>;
}

class OrderService {
  constructor(
    private readonly orders: OrderWriter,
  ) {}

  async saveOrder(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
~~~

A persistence adapter implements the contract:

~~~ts
class SqlOrderWriter implements OrderWriter {
  constructor(private readonly database: DatabaseClient) {}

  async save(order: Order): Promise<void> {
    await this.database.orders.upsert({
      id: order.id,
      customer_id: order.customerId,
      status: order.status,
    });
  }
}
~~~

The composition root wires the objects together:

~~~ts
const orderWriter = new SqlOrderWriter(database);
const orderService = new OrderService(orderWriter);
~~~

OrderService no longer inherits from BaseService and does not know DatabaseClient. It knows only the OrderWriter contract.

### 3.3. When Is Inheritance Still Appropriate?

Inheritance can be appropriate when there is a genuine subtype relationship: subclass objects can substitute for the parent class while upholding the parent's contract and invariants.

For example, a geometric Circle can be a Shape if all operations exposed by Shape make sense for Circle. However, inheritance should not be used merely to reuse a few utility methods or gain access to protected state.

Before inheriting, ask:

- Can the subclass substitute for the parent without callers needing to know?
- Does the parent class have a stable and reasonably small contract?
- Must the subclass override methods just to disable inappropriate behavior?
- Will internal changes to the parent force the subclass to change?
- Would composition express the collaboration relationship more clearly?

If the relationship is simply "needs to use a capability" or "wants to reuse an operation," composition is usually the more flexible option.

## 4. Delegating Responsibility Without Creating Empty Forwarding Classes

### 4.1. Delegation Should Hand Off a Meaningful Responsibility

A wrapper that merely forwards every method without establishing a boundary, policy, or new meaning can make code longer without reducing coupling.

Example:

~~~ts
class OrderRepositoryForwarder implements OrderRepository {
  constructor(private readonly inner: OrderRepository) {}

  findById(id: string): Promise<Order | null> {
    return this.inner.findById(id);
  }

  save(order: Order): Promise<void> {
    return this.inner.save(order);
  }
}
~~~

If this class adds no validation, transformation, logging, caching, authorization, or intentional architectural boundary, it simply adds one more step to trace through.

### 4.2. Delegation Adds Value When Protecting a Policy

For example, a decorator can add auditing when saving orders:

~~~ts
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

interface AuditLog {
  record(event: {
    type: string;
    entityId: string;
  }): Promise<void>;
}

class AuditedOrderRepository implements OrderRepository {
  constructor(
    private readonly inner: OrderRepository,
    private readonly audit: AuditLog,
  ) {}

  findById(id: string): Promise<Order | null> {
    return this.inner.findById(id);
  }

  async save(order: Order): Promise<void> {
    await this.inner.save(order);

    await this.audit.record({
      type: "OrderSaved",
      entityId: order.id,
    });
  }
}
~~~

AuditedOrderRepository has a clear responsibility: adding auditing to save operations while delegating actual persistence to the inner repository. Callers still depend on OrderRepository.

In systems that must ensure audit logs and business data remain consistent, consider transactions or an outbox. The example above only illustrates delegation; if auditing fails after saving succeeds, the system must have a handling policy matching business commitments.

### 4.3. Keeping Decorator Contracts Consistent

A decorator implementing the same interface as the wrapped object should preserve contract semantics. If it alters ordering, swallows errors, or drops results, callers may observe unexpected behavior.

Test decorators as implementations of the port. When stacking multiple decorators such as caching, logging, and metrics, define the wrapping order and the error impact at each layer.

## 5. Hiding Internal Structure with Facades and Delegation

### 5.1. Avoid Having Callers Coordinate Multiple Sub-Objects

A caller may end up knowing too much when reaching deeply into an object graph:

~~~ts
const city = order.customer.profile.address.city;
const countryCode = order.customer.profile.address.countryCode;
~~~

The caller must know Order contains Customer, Customer contains Profile, and Profile contains Address. If this structure changes, many call sites may have to be edited.

Instead, provide the needed behavior or value through an appropriate contract:

~~~ts
class Order {
  constructor(
    private readonly customer: Customer,
  ) {}

  shippingDestination(): ShippingDestination {
    return this.customer.shippingDestination();
  }
}

class Customer {
  constructor(
    private readonly profile: CustomerProfile,
  ) {}

  shippingDestination(): ShippingDestination {
    return this.profile.shippingDestination();
  }
}
~~~

The caller simply asks Order for the shipping destination. It does not need to know the internal object chain.

### 5.2. A Facade for a Use Case

A facade provides a simplified entry point for a workflow involving multiple collaborators. For example, CheckoutFacade can hide how inventory, payment, and orders are coordinated:

~~~ts
type CheckoutRequest = {
  orderId: string;
  customerId: string;
  lines: Array<{ sku: string; quantity: number }>;
  amountMinorUnits: number;
  currency: string;
};

type CheckoutResult =
  | { kind: "Confirmed"; orderId: string }
  | { kind: "Rejected"; reason: string };

class CheckoutFacade {
  constructor(
    private readonly workflow: CheckoutWorkflow,
  ) {}

  execute(input: CheckoutRequest): Promise<CheckoutResult> {
    return this.workflow.execute(input);
  }
}
~~~

The client calls a contract tailored to the checkout need. CheckoutWorkflow can coordinate steps across small ports. The facade does not need to expose all collaborators or internal call ordering.

A facade is useful when it represents a meaningful capability to clients. Do not create a facade for every class if it merely renames methods without reducing what callers must know or manage.

### 5.3. Applying the Law of Demeter Practically

The Law of Demeter is often stated as: an object should communicate with nearby objects through appropriate contracts, avoiding traversing multiple internal structures to call methods deep inside.

This rule does not forbid every dot or property access. It prompts designers to examine whether callers are depending on structures they do not own.

Signs worth investigating:

- A method traverses long object chains.
- Multiple callers repeat the same traversal through internal structures.
- Callers assemble data from multiple sub-objects to execute a rule belonging to the parent object.
- Changing an object structure forces multiple modules to update.

The fix is to provide appropriate behavior or views at the boundary that owns the data. Avoid adding excessive getters solely to shorten access chains; new methods should express a meaning callers actually need.

## 6. Composition with Replaceable Strategies

Composition is particularly helpful when a component needs behavior that can vary by configuration or policy.

For example, shipping fee calculation can vary by zone or service level:

~~~ts
interface ShippingFeePolicy {
  calculate(input: {
    destinationZone: string;
    weightGrams: number;
  }): number;
}

class StandardShippingFee implements ShippingFeePolicy {
  calculate(input: {
    destinationZone: string;
    weightGrams: number;
  }): number {
    return 20000 + input.weightGrams * 5;
  }
}

class RemoteAreaShippingFee implements ShippingFeePolicy {
  calculate(input: {
    destinationZone: string;
    weightGrams: number;
  }): number {
    return 40000 + input.weightGrams * 8;
  }
}

class ShippingQuote {
  constructor(
    private readonly feePolicy: ShippingFeePolicy,
  ) {}

  calculate(input: {
    destinationZone: string;
    weightGrams: number;
  }): number {
    return this.feePolicy.calculate(input);
  }
}
~~~

ShippingQuote is composed with a ShippingFeePolicy. When policy changes, the composition root can pass a different implementation. ShippingQuote does not need to inherit from a specific class or contain conditional branches for every policy type.

In real systems, fees should use monetary types with explicit units, and policies need to handle rounding, taxes, weight limits, or zone configuration. This example focuses solely on the collaboration structure.

## 7. Assembling Collaborators with Dependency Injection

Composition only reduces coupling when collaborators are supplied via appropriate contracts. If a class instantiates concrete implementations inside itself, it still knows infrastructure details.

### 7.1. Constructor Injection

~~~ts
interface PaymentAuthorization {
  authorize(input: {
    orderId: string;
    amountMinorUnits: number;
    currency: string;
  }): Promise<{ transactionId: string }>;
}

interface OrderConfirmation {
  confirm(input: {
    orderId: string;
    reservationId: string;
    transactionId: string;
  }): Promise<void>;
}

class CheckoutWorkflow {
  constructor(
    private readonly inventory: InventoryReservation,
    private readonly payment: PaymentAuthorization,
    private readonly orders: OrderConfirmation,
  ) {}

  async execute(input: CheckoutRequest): Promise<CheckoutResult> {
    const reservation = await this.inventory.reserve({
      orderId: input.orderId,
      lines: input.lines,
      requestId: input.orderId + ":reserve",
    });

    const payment = await this.payment.authorize({
      orderId: input.orderId,
      amountMinorUnits: input.amountMinorUnits,
      currency: input.currency,
    });

    await this.orders.confirm({
      orderId: input.orderId,
      reservationId: reservation.id,
      transactionId: payment.transactionId,
    });

    return { kind: "Confirmed", orderId: input.orderId };
  }
}
~~~

The constructor expresses the collaborators required by the workflow. The workflow orchestrates sequence, while each collaborator performs its local responsibility. In a real system, add handling for stock hold or payment failures, idempotency, persistent state, and compensating actions if steps can complete independently.

### 7.2. Composition Root Selects Implementations

~~~ts
const inventory = new SqlInventoryAdapter(database);
const payments = new HttpPaymentAdapter(paymentHttpClient);
const orders = new SqlOrderRepository(database);

const workflow = new CheckoutWorkflow(
  inventory,
  payments,
  orders,
);

const checkout = new CheckoutFacade(workflow);
~~~

Concrete implementations are wired in one place. Callers receive only CheckoutFacade; the workflow knows only the ports. Switching from SQL to another adapter or changing payment providers does not require callers to know the new technology, provided contracts and behavior remain compatible.

### 7.3. Avoid Service Locators and Global Container Access

If a class queries a container by name to fetch collaborators, actual dependencies are hidden:

~~~ts
class CheckoutWorkflow {
  async execute(input: CheckoutRequest): Promise<CheckoutResult> {
    const inventory = GlobalContainer.resolve<InventoryReservation>("inventory");
    // ...
    return { kind: "Rejected", reason: "Example only" };
  }
}
~~~

This prevents the constructor from revealing the workflow's operating requirements, makes unit testing harder, and can create hard-to-spot circular dependencies. Pass collaborators via constructors or strongly typed factories.

## 8. Testing Composition and Delegation

### 8.1. Unit Testing the Orchestrator with Fakes

A workflow can be tested using fakes for each port. Tests should verify call ordering and data passed across boundaries:

~~~ts
const calls: string[] = [];

const inventory: InventoryReservation = {
  async reserve(input) {
    calls.push("reserve:" + input.orderId);
    return { id: "reservation-1" };
  },
};

const payment: PaymentAuthorization = {
  async authorize(input) {
    calls.push("authorize:" + input.orderId);
    return { transactionId: "payment-1" };
  },
};

const orders: OrderConfirmation = {
  async confirm(input) {
    calls.push("confirm:" + input.orderId);
  },
};

const workflow = new CheckoutWorkflow(
  inventory,
  payment,
  orders,
);

const result = await workflow.execute({
  orderId: "order-1",
  customerId: "customer-1",
  lines: [{ sku: "BOOK-01", quantity: 1 }],
  amountMinorUnits: 12500,
  currency: "USD",
});

if (result.kind !== "Confirmed") {
  throw new Error("Checkout should be confirmed");
}

if (calls.join(",") !== "reserve:order-1,authorize:order-1,confirm:order-1") {
  throw new Error("Unexpected collaborator order");
}
~~~

This test focuses on the workflow's orchestration responsibility. It does not need to start a database or call a real provider.

### 8.2. Contract Tests for Collaborators

Each adapter must satisfy the port it implements. The same contract test suite can be run against multiple implementations of InventoryReservation or PaymentAuthorization to verify compatible semantics.

Verify cases including:

- Successful results and returned data.
- Business errors such as insufficient stock or declined payment.
- Timeouts and infrastructure errors.
- Idempotency when requests are retried.
- Data and status code mapping.

### 8.3. Testing Decorators and Facades

For decorators, test the added behavior and ensure the original operation is still properly delegated. For facades, test that they invoke the use case or workflow according to contract and return results per the published API.

There is no need to test every trivial forwarding call if it has no logic or risk of its own. Focus on boundaries where policies, transformations, orchestration, or errors occur.

### 8.4. Architecture Testing

In large modules, dependency analysis tools or build rules can detect inverted imports and circular references. Verify that:

- Domain does not import infrastructure adapters.
- Modules do not directly access internal structures of other modules.
- The composition root is where implementations are wired.
- Ports have clear ownership.
- No new cycles appear through shared modules or service locators.

## 9. Signs of Overusing Composition and Delegation

Composition is not automatically beneficial in every situation. It can introduce excessive classes and forwarding steps when meaningful boundaries are lacking.

### 9.1. Too Many Tiny Collaborators

A class taking ten collaborators just to execute a simple action may be over-fragmented. Group operations sharing the same responsibility into a cohesive collaborator, or create a meaningful sub-use-case.

### 9.2. Pointless Pass-Through Delegation

A class that only calls the same-named method on another object without adding a policy, boundary, or substitutability may not need to exist. Keep wrappers only when they provide a useful abstraction or protect a boundary.

### 9.3. Orchestrator Absorbing All Business Logic

A workflow may know the step sequence, but should not know inventory calculation details, pricing rules, or payment validation logic. Move those rules to the domain services that own them.

### 9.4. Composition That Still Depends on Concrete Implementations

A class might hold multiple collaborators yet still accept concrete SqlOrderRepository and StripeClient in its constructor. In that case, composition exists, but Dependency Inversion has not been fully applied. Use ports matching consumer needs and let adapters implement them.

### 9.5. Creating Overly Broad Facades

A facade with dozens of unrelated methods merely shifts the problem from an old class to a new one. Split it by the use case groups or capabilities callers actually need.

## 10. Refactoring Process to Limit What Needs to Be Known

When a component inherits from a large class or reaches deeply into internal structures, you can follow these steps:

1. **Identify the caller and responsibility:** state clearly what the component needs to accomplish.
2. **List what it currently knows:** parent classes, sub-objects, properties, methods, and technologies it accesses.
3. **Find unnecessary knowledge:** identify details that do not belong to the caller's responsibility.
4. **Define small ports:** describe the capabilities the caller needs using meaningful contracts.
5. **Extract collaborators:** move behavior and data to their proper owners.
6. **Use composition:** inject collaborators via constructors or factories.
7. **Use delegation:** hand off operations to collaborators instead of deep traversal or inheritance for reuse.
8. **Create a facade if needed:** provide a suitable entry point for workflow callers.
9. **Test:** unit test orchestration, contract test adapters, and run architecture checks.
10. **Remove old dependency paths:** delete inheritance or internal access once callers have migrated.

Do not mechanically convert every inheritance relationship into composition. Prioritize cases where subclasses know too much about the parent, override to disable behavior, or inherit solely to use a few methods.

## 11. Design Evaluation Checklist

- [ ] Does the component know only the collaborators needed for its responsibility?
- [ ] Are collaborators defined by meaningful and reasonably small contracts?
- [ ] Is behavior belonging to another component delegated to the right place?
- [ ] Does the composition root supply implementations via dependency injection?
- [ ] Do callers avoid reaching deeply into internal object structures?
- [ ] Is a facade used when callers need an entry point for a multi-step flow?
- [ ] Does inheritance reflect genuine substitutability rather than mere code reuse?
- [ ] Does delegation add a meaningful boundary or responsibility?
- [ ] Does the workflow orchestrate without absorbing collaborators' local rules?
- [ ] Do unit tests verify required interactions and call order?
- [ ] Do adapters have contract tests and modules have architecture dependency checks?
- [ ] Does splitting classes reduce required knowledge without creating too many pass-through layers?

**Conclusion:** Composition builds a component from collaborators with distinct responsibilities; delegation hands an operation off to the collaborator owning that capability. Combined with small contracts, encapsulation, and dependency injection, callers need to know only what they can request and what results they receive. Use composition when parts can be replaced or changed independently, delegation to keep responsibilities in the right place, and facades when a complex workflow needs to be hidden. Good design reduces knowledge leakage across components while keeping collaboration flows clear and testable.
