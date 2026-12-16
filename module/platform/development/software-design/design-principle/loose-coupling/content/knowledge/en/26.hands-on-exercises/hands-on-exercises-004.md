# Decoupling Dependencies via Constructor Injection and Explicit Wiring

A use case often needs to collaborate with a database, a payment gateway, a notification system, a clock, or an ID generator. If the use case creates these dependencies directly inside a method, it must know both how to use them and how to instantiate them. When the team wants to swap the database, fake the payment gateway in tests, or control time, they must edit business code or spin up real infrastructure.

**Constructor injection** supplies required dependencies to an object upon creation. The **composition root** is where concrete implementations are selected and objects are wired into an application. In this hands-on exercise, you will refactor a `CheckoutService` that directly creates its database client and payment SDK into a use case that depends on small contracts. Afterward, you will write fake-based tests to verify success, rejection, and unknown-outcome branches.

This exercise aligns with the goals of module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`: reducing ripple effects when implementations change while keeping collaboration contracts clear. The focus is on making dependencies visible, giving them owners, and making them replaceable at sensible boundaries. Not every class needs its own interface; each seam should solve a concrete collaboration or testing need.

## 1. Learning Outcomes

Upon completion, you will be able to:

- Identify dependencies instantiated directly inside a use case and explain why they cause coupling.
- Turn required dependencies into constructor parameters.
- Define small ports tailored to the capabilities a use case needs.
- Move adapter and SDK instantiation to the composition root.
- Replace real implementations with fakes in unit tests.
- Test success, rejection, and unknown-outcome branches.
- Contrast constructor injection with service locator, setter injection, and passing dependencies per method.
- Evaluate when to introduce a seam and when a concrete class is sufficient.

## 2. Exercise Context

An e-commerce application has a Checkout use case. When a customer places an order, the application needs to:

1. Generate an order ID and creation timestamp.
2. Compute the total amount from the line items.
3. Save the order in a pending-payment status.
4. Send a payment request through a provider.
5. Update the order to paid or rejected.
6. If the payment outcome is unknown, keep the order pending for reconciliation.

This is a real collaboration boundary: Checkout owns the use-case sequence; `OrderStore` owns persisting order state; `PaymentGateway` is the contract for invoking payment capability. Checkout does not need to know which driver the database uses or what method names the payment SDK exposes.

## 3. Initial Tightly Coupled Code

Read the simplified implementation below:

~~~ts
type CheckoutCommand = {
  customerId: string;
  currency: string;
  items: Array<{
    productId: string;
    quantity: number;
    unitPriceMinor: number;
  }>;
};

class CheckoutService {
  async checkout(command: CheckoutCommand) {
    const database = new SqlDatabaseConnection();
    const paymentClient = new CardProcessorSdk();

    const orderId = crypto.randomUUID();
    const totalMinor = command.items.reduce(
      (total, item) => total + item.quantity * item.unitPriceMinor,
      0
    );

    await database.execute(
      "INSERT INTO orders (id, customer_id, total_minor, status) VALUES (?, ?, ?, ?)",
      [orderId, command.customerId, totalMinor, "pending"]
    );

    const payment = await paymentClient.charge({
      amount: totalMinor,
      currency: command.currency,
      metadata: { orderId }
    });

    if (payment.status === "succeeded") {
      await database.execute(
        "UPDATE orders SET status = ?, payment_ref = ? WHERE id = ?",
        ["paid", payment.id, orderId]
      );

      return { status: "paid", orderId };
    }

    await database.execute(
      "UPDATE orders SET status = ? WHERE id = ?",
      ["rejected", orderId]
    );

    return { status: "rejected", orderId };
  }
}
~~~

The names `SqlDatabaseConnection` and `CardProcessorSdk` represent infrastructure dependencies in the example. The snippet illustrates the design problem, not a standalone runnable program without the corresponding SDK and database driver.

### Dependencies Hidden Inside the Use Case

| Dependency | Where Is It Created? | Why Does It Cause Difficulty? |
|---|---|---|
| Database connection | Inside `checkout` | Tests require a database or modifying business code |
| Payment SDK | Inside `checkout` | Hard to simulate timeouts, declines, and unknown outcomes |
| ID generator | Direct call to `crypto.randomUUID` | Tests cannot predict IDs or verify idempotency easily |
| System clock | Direct call if `createdAt` is needed | Tests depend on real execution time |
| SQL schema | Directly inside use case | Application logic knows persistence details |

Checkout knows too much about how data is stored and how the provider is called. If the SDK changes its response type or the database changes its schema, the use case may need edits even when checkout rules have not changed.

### Self-Check Questions

1. If you want to test the payment-declined branch, how can you control the payment client's result?
2. If the provider times out after receiving the request, how does the current code represent the outcome?
3. If order storage changes from SQL to another store, which parts of Checkout must change?
4. Which dependencies are required for Checkout to work?
5. Where should the decision to use a specific SQL implementation and SDK reside?

Write down your answers before refactoring. They will help you identify the right seams to create.

## 4. Step 1 — Identify Dependencies and Responsibilities

Distinguish **which capabilities the use case needs** from **how infrastructure provides those capabilities**.

Checkout needs to:
- Save a pending-payment order.
- Mark an order as paid.
- Mark an order as rejected.
- Send a payment request and receive an outcome per contract.
- Generate stable IDs for the order and idempotency key.
- Read the current timestamp to record the order.

Checkout does not need to:
- Know SQL statements.
- Know SDK class names or response types.
- Know how a specific UUID is generated.
- Know the operating system or machine clock.

Create an ownership table:

| Responsibility | Owning Component |
|---|---|
| Checkout sequence and use-case state decisions | `CheckoutService` |
| Saving orders and durable state updates | `OrderStore` implementation |
| Communicating with payment provider and mapping responses | `PaymentGateway` implementation |
| Generating IDs | `IdGenerator` implementation |
| Providing current time | `Clock` implementation |
| Selecting implementations and wiring object graph | Composition root |

Separating responsibilities like this avoids creating a single catch-all interface for all infrastructure. Each port expresses the exact capability Checkout needs.

## 5. Step 2 — Define Small Contracts

Start with the use case's data types. Do not put SQL rows, ORM entities, or SDK responses into the contract.

~~~ts
type CheckoutItem = Readonly<{
  productId: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type CheckoutCommand = Readonly<{
  customerId: string;
  currency: string;
  items: readonly CheckoutItem[];
}>;

type PendingOrder = Readonly<{
  id: string;
  customerId: string;
  currency: string;
  items: readonly CheckoutItem[];
  totalMinor: number;
  createdAt: string;
}>;

type PaymentRequest = Readonly<{
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
}>;

type PaymentOutcome =
  | Readonly<{
      status: "approved";
      providerReference: string;
    }>
  | Readonly<{
      status: "declined";
      reason: string;
    }>
  | Readonly<{
      status: "unknown";
      operationReference: string;
    }>;

type CheckoutOutcome =
  | Readonly<{ status: "paid"; orderId: string }>
  | Readonly<{ status: "rejected"; orderId: string; reason: string }>
  | Readonly<{ status: "pending"; orderId: string }>;
~~~

`PaymentOutcome` has three statuses with distinct meanings:
- **approved:** provider confirmed the payment was accepted.
- **declined:** provider confirmed rejection.
- **unknown:** caller does not yet know the final outcome; the operation may already have been accepted by the provider.

Timeout is not synonymous with declined. If the system sends a payment command, the provider executes it, and the response is lost, sending a new command with a different idempotency key can create a duplicate charge. Therefore, the contract must allow representing an unknown outcome.

Next, define the ports:

~~~ts
interface OrderStore {
  savePending(order: PendingOrder): Promise<void>;
  markPaid(orderId: string, providerReference: string): Promise<void>;
  markRejected(orderId: string, reason: string): Promise<void>;
  markPaymentPending(orderId: string, operationReference: string): Promise<void>;
}

interface PaymentGateway {
  charge(request: PaymentRequest): Promise<PaymentOutcome>;
}

interface IdGenerator {
  next(): string;
}

interface Clock {
  now(): Date;
}
~~~

These ports are small because they contain only the behaviors Checkout needs. `OrderStore` does not expose `findAll`, `delete`, or arbitrary SQL access. `PaymentGateway` does not expose SDK client or exception types. `Clock` and `IdGenerator` are seams for two sources of non-determinism in tests.

You do not need a port for every class. A pure total-calculation function or an internal value object needs no interface if there is no reason to swap implementations or form a collaboration boundary.

## 6. Step 3 — Inject Dependencies via Constructor

Refactor `CheckoutService` so all required dependencies are declared in the constructor:

~~~ts
class CheckoutService {
  constructor(
    private readonly orders: OrderStore,
    private readonly payments: PaymentGateway,
    private readonly ids: IdGenerator,
    private readonly clock: Clock
  ) {}

  async checkout(command: CheckoutCommand): Promise<CheckoutOutcome> {
    if (command.items.length === 0) {
      throw new InvalidCheckoutError("At least one item is required");
    }

    for (const item of command.items) {
      if (
        !Number.isInteger(item.quantity) ||
        item.quantity <= 0 ||
        !Number.isSafeInteger(item.unitPriceMinor) ||
        item.unitPriceMinor < 0
      ) {
        throw new InvalidCheckoutError("Invalid item quantity or price");
      }
    }

    const totalMinor = command.items.reduce(
      (total, item) => total + item.quantity * item.unitPriceMinor,
      0
    );

    if (!Number.isSafeInteger(totalMinor) || totalMinor <= 0) {
      throw new InvalidCheckoutError("Invalid order total");
    }

    const orderId = this.ids.next();

    const order: PendingOrder = {
      id: orderId,
      customerId: command.customerId,
      currency: command.currency,
      items: command.items.map(item => ({ ...item })),
      totalMinor,
      createdAt: this.clock.now().toISOString()
    };

    await this.orders.savePending(order);

    const payment = await this.payments.charge({
      orderId,
      amountMinor: totalMinor,
      currency: command.currency,
      idempotencyKey: "checkout:" + orderId
    });

    if (payment.status === "approved") {
      await this.orders.markPaid(orderId, payment.providerReference);
      return { status: "paid", orderId };
    }

    if (payment.status === "declined") {
      await this.orders.markRejected(orderId, payment.reason);
      return {
        status: "rejected",
        orderId,
        reason: payment.reason
      };
    }

    await this.orders.markPaymentPending(
      orderId,
      payment.operationReference
    );
    return { status: "pending", orderId };
  }
}
~~~

The constructor explicitly declares four required dependencies. `readonly` prevents code inside the class from reassigning dependency references after construction. The use case no longer selects a SQL driver, payment SDK, UUID implementation, or system clock.

The execution sequence also expresses semantics:
1. Validate command.
2. Generate ID and build order snapshot.
3. Save pending order.
4. Send payment command with a stable idempotency key.
5. Update to paid or rejected when a definite outcome arrives.
6. Keep pending if the outcome is unknown.

This is an exercise example. A real system needs a payment lookup workflow by idempotency key, reconciliation, and error handling when updating order status fails. If the provider already approved the charge but `markPaid` fails, a new charge must not be sent; recovery must use the existing operation/reference.

### Why does constructor injection fit?

- Required dependencies are supplied as soon as the object is created.
- The object never exists in an uninitialized/missing-dependency state.
- Readers can inspect the constructor to see required collaborators.
- Tests can pass fakes without needing a container.
- The composition root decides concrete implementations.
- No hidden dependency lookups occur inside methods.

If a dependency is only needed for a single operation and is not a long-lived collaborator, a method parameter may be more appropriate. Constructor injection is for dependencies that are part of the object's responsibility and lifecycle.

## 7. Step 4 — Create Adapters for the Database and Payment SDK

Ports describe the application's needs. Adapters translate those needs into concrete infrastructure calls.

### Order storage adapter

Define a narrow SQL interface needed by the adapter:

~~~ts
interface SqlExecutor {
  execute(sql: string, parameters: readonly unknown[]): Promise<void>;
}

class SqlOrderStore implements OrderStore {
  constructor(private readonly database: SqlExecutor) {}

  async savePending(order: PendingOrder): Promise<void> {
    await this.database.execute(
      "INSERT INTO orders (id, customer_id, currency, total_minor, items_json, created_at, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
      [
        order.id,
        order.customerId,
        order.currency,
        order.totalMinor,
        JSON.stringify(order.items),
        order.createdAt,
        "pending"
      ]
    );
  }

  async markPaid(
    orderId: string,
    providerReference: string
  ): Promise<void> {
    await this.database.execute(
      "UPDATE orders SET status = ?, payment_reference = ? WHERE id = ?",
      ["paid", providerReference, orderId]
    );
  }

  async markRejected(orderId: string, reason: string): Promise<void> {
    await this.database.execute(
      "UPDATE orders SET status = ?, rejection_reason = ? WHERE id = ?",
      ["rejected", reason, orderId]
    );
  }

  async markPaymentPending(
    orderId: string,
    operationReference: string
  ): Promise<void> {
    await this.database.execute(
      "UPDATE orders SET status = ?, payment_operation_reference = ? WHERE id = ?",
      ["pending", operationReference, orderId]
    );
  }
}
~~~

The adapter is responsible for knowing table names, columns, and how items are serialized. When the schema changes, edits are concentrated in the adapter and related migrations. `CheckoutService` continues working with `PendingOrder` and `OrderStore`.

### Payment SDK adapter

Do not let SDK types leak into `PaymentGateway`. Create an infrastructure port just large enough for the adapter to call the SDK:

~~~ts
interface CardProcessorSdkPort {
  charge(input: {
    amount: number;
    currency: string;
    metadata: { orderId: string };
    idempotencyKey: string;
  }): Promise<{
    id: string;
    status: "succeeded" | "declined" | "processing";
    declineReason?: string;
  }>;
}

class CardProcessorPaymentGateway implements PaymentGateway {
  constructor(private readonly client: CardProcessorSdkPort) {}

  async charge(request: PaymentRequest): Promise<PaymentOutcome> {
    const response = await this.client.charge({
      amount: request.amountMinor,
      currency: request.currency,
      metadata: { orderId: request.orderId },
      idempotencyKey: request.idempotencyKey
    });

    if (response.status === "succeeded") {
      return {
        status: "approved",
        providerReference: response.id
      };
    }

    if (response.status === "declined") {
      return {
        status: "declined",
        reason: response.declineReason ?? "payment-declined"
      };
    }

    return {
      status: "unknown",
      operationReference: response.id
    };
  }
}
~~~

In a real adapter, timeouts or connection drops after sending the request must be mapped to the `unknown` status unless it can be confirmed that the provider never processed the transaction. Configuration errors or invalid requests may be mapped to other integration errors. Classification must rely on SDK/provider semantics rather than catching all exceptions and treating them as `declined`.

## 8. Step 5 — Create Implementations for Clock and ID

These dependencies are small, yet they make tests deterministic and avoid environment coupling.

~~~ts
class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

class UuidGenerator implements IdGenerator {
  next(): string {
    return crypto.randomUUID();
  }
}
~~~

In production, `SystemClock` and `UuidGenerator` are used at the composition root. In tests, they can be replaced with fixed implementations.

You do not need to inject a clock into every class. Create a seam only when time is an input affecting behavior under test, such as expiry, deadlines, timestamps, or retry schedules.

## 9. Step 6 — Wire Dependencies at the Composition Root

The composition root is the place that knows concrete implementations and connects them together. It typically lives at application startup, in a bootstrap module, or in container configuration.

~~~ts
const database: SqlExecutor = createSqlConnection(databaseConfig);
const cardProcessor: CardProcessorSdkPort = createCardProcessorClient(paymentConfig);

const orderStore = new SqlOrderStore(database);
const paymentGateway = new CardProcessorPaymentGateway(cardProcessor);

const checkoutService = new CheckoutService(
  orderStore,
  paymentGateway,
  new UuidGenerator(),
  new SystemClock()
);
~~~

The dependency flow is now:

~~~text
                 Composition Root
                  /      |      \
                 v       v       v
          SqlOrderStore  PaymentAdapter  Clock / ID
                 |       |
                 v       v
              SQL DB   Payment SDK
                  \      /
                   \    /
                CheckoutService
                 ^          ^
                 |          |
              OrderStore  PaymentGateway
                 ports owned by application
~~~

The diagram depicts the object graph at initialization. `CheckoutService` knows only the ports; the composition root knows both ports and implementations to wire them together.

If the project uses a dependency injection container, the container can perform this wiring. However, the use case should not call `container.resolve()` inside a method. When a service looks up its own dependencies, collaboration relationships become hidden again and tests become harder to control.

## 10. Step 7 — Write Fakes to Test the Use Case

A fake is a simple implementation of a port that records calls and returns test-controlled outcomes.

~~~ts
class FakeOrderStore implements OrderStore {
  saved: PendingOrder[] = [];
  paid: Array<{ orderId: string; providerReference: string }> = [];
  rejected: Array<{ orderId: string; reason: string }> = [];
  pending: Array<{ orderId: string; operationReference: string }> = [];

  async savePending(order: PendingOrder): Promise<void> {
    this.saved.push(order);
  }

  async markPaid(
    orderId: string,
    providerReference: string
  ): Promise<void> {
    this.paid.push({ orderId, providerReference });
  }

  async markRejected(orderId: string, reason: string): Promise<void> {
    this.rejected.push({ orderId, reason });
  }

  async markPaymentPending(
    orderId: string,
    operationReference: string
  ): Promise<void> {
    this.pending.push({ orderId, operationReference });
  }
}

class FakePaymentGateway implements PaymentGateway {
  requests: PaymentRequest[] = [];

  constructor(private readonly outcome: PaymentOutcome) {}

  async charge(request: PaymentRequest): Promise<PaymentOutcome> {
    this.requests.push(request);
    return this.outcome;
  }
}

class FixedIdGenerator implements IdGenerator {
  constructor(private readonly value: string) {}

  next(): string {
    return this.value;
  }
}

class FixedClock implements Clock {
  constructor(private readonly value: Date) {}

  now(): Date {
    return new Date(this.value.getTime());
  }
}
~~~

These fakes allow tests to observe:
- The order is saved with the expected ID, total amount, and timestamp.
- `PaymentGateway` receives the right amount, currency, and idempotency key.
- The `approved` branch calls `markPaid`.
- The `declined` branch calls `markRejected`.
- The `unknown` branch keeps the status pending.
- Invalid input produces no side effects.

Fakes should simulate the required contract, not the entire SQL engine or payment SDK. To verify that an adapter translates SQL or SDK responses accurately, write separate adapter tests.

## 11. Step 8 — Test Business Branches

Example tests with Vitest or Jest:

~~~ts
const validCommand: CheckoutCommand = {
  customerId: "customer-17",
  currency: "VND",
  items: [
    { productId: "product-1", quantity: 2, unitPriceMinor: 5000 },
    { productId: "product-2", quantity: 1, unitPriceMinor: 3000 }
  ]
};

function createCheckout(
  outcome: PaymentOutcome,
  store = new FakeOrderStore()
) {
  const gateway = new FakePaymentGateway(outcome);

  const service = new CheckoutService(
    store,
    gateway,
    new FixedIdGenerator("order-42"),
    new FixedClock(new Date("2030-05-01T10:00:00.000Z"))
  );

  return { service, store, gateway };
}

describe("CheckoutService", () => {
  it("marks the order paid when payment is approved", async () => {
    const { service, store, gateway } = createCheckout({
      status: "approved",
      providerReference: "pay-91"
    });

    const result = await service.checkout(validCommand);

    expect(result).toEqual({ status: "paid", orderId: "order-42" });
    expect(store.saved).toHaveLength(1);
    expect(store.saved[0].totalMinor).toBe(13000);
    expect(store.paid).toEqual([
      { orderId: "order-42", providerReference: "pay-91" }
    ]);
    expect(gateway.requests[0].idempotencyKey).toBe("checkout:order-42");
  });

  it("marks the order rejected when payment is declined", async () => {
    const { service, store } = createCheckout({
      status: "declined",
      reason: "insufficient-funds"
    });

    const result = await service.checkout(validCommand);

    expect(result).toEqual({
      status: "rejected",
      orderId: "order-42",
      reason: "insufficient-funds"
    });
    expect(store.rejected).toEqual([
      { orderId: "order-42", reason: "insufficient-funds" }
    ]);
    expect(store.paid).toHaveLength(0);
  });

  it("keeps the order pending when payment outcome is unknown", async () => {
    const { service, store } = createCheckout({
      status: "unknown",
      operationReference: "operation-88"
    });

    const result = await service.checkout(validCommand);

    expect(result).toEqual({ status: "pending", orderId: "order-42" });
    expect(store.saved).toHaveLength(1);
    expect(store.paid).toHaveLength(0);
    expect(store.rejected).toHaveLength(0);
    expect(store.pending).toEqual([
      { orderId: "order-42", operationReference: "operation-88" }
    ]);
  });

  it("rejects invalid quantity before saving or charging", async () => {
    const { service, store, gateway } = createCheckout({
      status: "approved",
      providerReference: "pay-91"
    });

    const invalidCommand: CheckoutCommand = {
      ...validCommand,
      items: [
        { productId: "product-1", quantity: 0, unitPriceMinor: 5000 }
      ]
    };

    await expect(service.checkout(invalidCommand))
      .rejects.toThrow("Invalid item quantity or price");

    expect(store.saved).toHaveLength(0);
    expect(gateway.requests).toHaveLength(0);
  });
});
~~~

The test suite focuses on Checkout's public behavior. It does not need to know which SQL class Checkout uses or which methods the SDK exposes. If `SqlOrderStore` is replaced with `InMemoryOrderStore`, the use case tests remain unchanged.

Note that `createCheckout` in the example creates the service with fakes for each test. In a real project, this helper can live in a dedicated test factory. Never put test helpers into the production composition root.

## 12. Your Hands-On Tasks

Apply the steps above to a small module or code sample. If you do not have a suitable codebase, use the initial `CheckoutService` as a starter.

### Task A — Map Dependencies

Record every dependency that the use case currently instantiates or accesses directly.

For each dependency, note:
- Capability needed by the use case.
- Current implementation.
- Implementation details leaking into the use case.
- Whether the dependency needs to be controlled in tests.
- Whether it is a required dependency throughout the service's lifecycle.

The expected output is a short table like this:

| Current Dependency | Needed Capability | Proposed Port |
|---|---|---|
| `SqlDatabaseConnection` | Save and update order state | `OrderStore` |
| `CardProcessorSdk` | Send request and receive payment outcome | `PaymentGateway` |
| `crypto.randomUUID` | Generate order identifier | `IdGenerator` |
| `new Date` | Obtain order creation timestamp | `Clock` |

### Task B — Refactor Constructor

- Define ports shaped around Checkout's needed behaviors.
- Move dependency instantiation out of `CheckoutService`.
- Declare required dependencies via constructor.
- Use `private readonly` or an equivalent mechanism.
- Keep business sequence and semantics clear.
- Do not put SQL rows or SDK responses into the use case's data types.

### Task C — Create Composition Root

- Instantiate the database connection and SDK client at startup.
- Create adapters implementing the ports.
- Inject adapters into `CheckoutService`.
- Ensure `CheckoutService` does not access a container or service locator.
- Keep a single place responsible for selecting implementations for the current environment.

### Task D — Write Tests with Fakes

Write at least these tests:
1. Approved payment transitions the order to `paid`.
2. Declined payment transitions the order to `rejected`.
3. Unknown outcome keeps the order `pending`.
4. Invalid input neither saves the order nor calls payment.
5. `PaymentGateway` receives a stable idempotency key.
6. `Clock` and `IdGenerator` produce deterministic values in tests.

If time permits, add tests for order persistence failures, timeouts, and adapter mapping. For a timeout after the provider may have processed the request, verify the use case does not automatically issue a new payment command with a different key.

### Task E — Verify Seam Quality

- Temporarily swap the SQL adapter for a fake or in-memory adapter.
- Confirm that Checkout unit tests require no changes.
- Search for SDK/ORM imports in `application`/`domain` and remove any not belonging to contracts.
- Check whether the constructor has any unnecessary dependencies.
- Confirm there is no `new ConcreteAdapter()` inside the use case.
- Verify the composition root contains no business rules.

## 13. Step-by-Step Hints If You Get Stuck

**If you do not know which interface to create:** start from the line creating `ConcreteDependency` inside the use case. Ask which behaviors the use case needs to call, then create a port containing only those behaviors. Do not copy the entire public API of the concrete class.

**If a port has too many methods:** check which methods consumers actually call. You may be able to split it into two capabilities or keep a concrete implementation internal if there is no boundary.

**If tests still need a real database:** check whether Checkout still imports SQL types, creates connections, or receives ORM entities. The adapter may be injected while the contract still leaks infrastructure types.

**If the constructor has too many parameters:** do not automatically bundle everything into an `ApplicationDependencies` object. Check whether the service holds too many responsibilities. Only group dependencies that share true configuration/lifecycle relationships; if many dependencies belong to different use cases, splitting responsibilities may be better.

**If a dependency is only needed in one method:** consider passing it as a method parameter when it is an operation input rather than a long-lived collaborator of the object.

**If you want to use a DI container:** let the container assemble the object graph at startup. The constructor still declares concrete dependencies; business methods do not resolve dependencies themselves.

## 14. Ways to Inject Dependencies and When to Use Them

| Approach | Characteristics | When Appropriate |
|---|---|---|
| Constructor injection | Dependencies supplied at object creation | Required collaborators living with the object |
| Method injection | Dependency passed for a single operation | Needed only for one call or is a use-case input |
| Setter/property injection | Can be swapped after object creation | Optional dependencies or special framework lifecycles; avoid uninitialized states |
| Service locator | Object looks up dependencies from a registry/container | Usually hides dependencies; use only intentionally at composition/infrastructure boundaries |

For use cases with required collaborators, constructor injection is usually the easiest to read and test. Setter injection allows objects to exist in invalid states. Service locator makes methods depend on a global source not visible in the signature.

Do not use constructor injection to pass per-request data such as `customerId`, `amount`, or `orderId`. Those are inputs to the `checkout` method, not dependencies of the service.

## 15. Design Mistakes to Avoid

| Mistake | Why It Causes Coupling | Fix |
|---|---|---|
| Creating `SqlRepository` inside use case | Use case picks concrete implementation | Inject `OrderStore` |
| Injecting the whole SDK into domain | Vendor types and errors cross the boundary | Adapter maps SDK to internal contract |
| One `IService` with dozens of methods | Consumer depends on a wider API than needed | Small ports per capability |
| Optional dependency with silent fallback | Object can run in a misconfigured state | Declare required dependencies in constructor |
| Service locator inside method | Dependencies become hidden and hard to swap in tests | Constructor injection at application boundary |
| Injecting every tiny helper | Creates unnecessary interfaces and wiring | Keep pure functions/internal classes without seams |
| Container holds business logic | Composition root becomes where behavior is decided | Keep logic in use case/domain owner |
| Fake simulates the entire SDK | Tests depend on implementation details | Fake only the port the use case needs |
| Treating timeout as decline | May cause duplicate charges or wrong status | Represent `unknown` and reconciliation |

## 16. Completion Criteria

The exercise meets expectations when:

- [ ] `CheckoutService` does not create database connections or payment SDKs directly.
- [ ] Required dependencies are explicitly declared via constructor.
- [ ] Ports contain only capabilities Checkout needs.
- [ ] Use case data types do not depend on SQL/ORM/SDK.
- [ ] Composition root selects and wires concrete implementations.
- [ ] Fakes exist for `OrderStore`, `PaymentGateway`, `Clock`, and `IdGenerator`.
- [ ] Fakes and adapters persist the operation reference when the payment outcome is unknown.
- [ ] Tests cover `paid`, `rejected`, `pending`, and invalid input.
- [ ] Tests do not require a real database or payment provider.
- [ ] Payment command uses a stable idempotency key.
- [ ] Timeouts/unknown outcomes are not interpreted as declines.
- [ ] No service locator or hidden adapter instantiation exists in the use case.
- [ ] Adapters can be tested independently against their contracts.

## 17. Post-Practice Self-Review Questions

1. Which dependencies did you move to the constructor and why?
2. Which ports reflect Checkout's needs, and which are infrastructure abstractions?
3. If SQL is replaced with another implementation, which files must change?
4. If the payment SDK changes, must Checkout's contract change?
5. When adding a new dependency, how do you decide if it should be a constructor parameter or a method input?
6. Why is `unknown` different from `declined` in payment outcomes?
7. If `markPaid` fails after the provider already approved, how should the system recover?
8. Did you create any abstraction with no clear consumer or boundary justification?
9. Does the current constructor accurately reflect the class's responsibilities?
10. Which tests prove dependencies are replaceable while use case behavior stays preserved?

## Conclusion

Constructor injection makes required dependencies visible right when an object is created, while the composition root holds responsibility for selecting implementations and assembling the object graph. This exercise decoupled Checkout from SQL, the payment SDK, the clock, and the ID generator via small capability-focused ports. Fakes allow testing the use case without real infrastructure, while adapters translate internal contracts to external details. A good seam clarifies ownership and semantics and reduces change scope when implementations change, without creating an interface for every class. Use constructors for required collaborators, method parameters for per-operation inputs, and add abstractions only when they protect a real boundary or testing need.
