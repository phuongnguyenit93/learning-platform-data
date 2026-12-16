# Recognizing Excessive Mocking in Tests as a Signal of Scattered Dependencies

Mocks are a useful tool for replacing a collaborator in tests, producing controlled results, or verifying an important interaction. However, when a test must set up many mocks just to invoke a simple method, it can signal that a component knows too many collaborators, responsibilities are fragmented without cohesion, or implementation details have leaked into the client's contract.

For example, an order-placement use case might need to mock a repository, customer service, pricing service, inventory client, payment SDK, email sender, logger, metrics, clock, and feature flags. Tests have to configure long lists of return values, check call order, and verify numerous internal interactions. A small change in code organization breaks many tests even when user-facing behavior has not changed.

This is not automatic proof that the design is flawed. A workflow might genuinely coordinate several independent systems, and mocks at external boundaries are necessary for testing errors or timeouts. What needs to be recognized is **whether mocks are isolating a meaningful boundary or compensating for a component with too many scattered dependencies**.

This lesson helps read signals from test structure, distinguish mock overload from legitimate testing needs, diagnose design root causes, and refactor to keep collaboration contracts clear and reduce ripple effects when implementations change.

## 1. What Is a Mock and What Is It For?

### 1.1. A Mock Is a Test Double That Can Verify Interactions

A test double is a substitute object used in testing. A mock typically lets you configure behavior and check that an interaction occurred—for example, that a gateway received the right request or a repository was called to save data.

Example with Vitest:

~~~ts
const payment = {
  authorize: vi.fn().mockResolvedValue({
    transactionId: "txn-42",
  }),
};

await checkout.execute(input);

expect(payment.authorize).toHaveBeenCalledWith({
  orderId: "order-42",
  amountMinorUnits: 12500,
});
~~~

Mocks are useful when that interaction is part of the contract under test. For example, the system must send the right amount and idempotency key to the payment provider.

### 1.2. Mocks Are Not the Only Way to Isolate Tests

Common test doubles:

| Type | Purpose | Example |
|---|---|---|
| Stub | Returns predefined results | Repository returns a sample Order |
| Fake | Simple but working implementation | In-memory repository storing data in a Map |
| Mock | Configures behavior and verifies interactions | Payment gateway checked for outgoing requests |
| Spy | Observes calls or interaction state | Recording that a handler was called |
| Dummy | Value passed only to satisfy a signature | Context unused in the test |

Terminology varies across frameworks. Choose the test double type based on what needs verification, not just because the framework makes mocking convenient.

### 1.3. When Is a Mock the Right Choice?

Mocks are typically appropriate at boundaries with external systems or hard-to-reproduce behavior:

- HTTP APIs, payment providers, or email gateways.
- Message brokers and event publishers.
- Clocks, random sources, or non-deterministic data sources.
- A side effect that must be verified to occur exactly once.
- Timeouts, rate limits, or abnormal responses that must be simulated.
- A contract where the test needs to verify specific requests/responses.

Mocks are also helpful when verifying that an operation does not occur in rejection cases—for instance, not calling the payment gateway when an order is invalid.

### 1.4. When Might Mocks Be Hiding a Problem?

Mock overload becomes a signal worth examining when:

- Tests must mock most constructor parameters.
- Setup is repeated across many different test files.
- Tests must know many internal steps and detailed call ordering.
- A refactoring that does not affect business outcomes breaks many tests.
- Tests mock internal classes rather than external boundaries.
- Mocks return nested objects matching the exact implementation structure.
- A method only works after mocking multiple collaborators in a long chain.

In such cases, tests may be describing the current code structure rather than the behavior the component commits to provide.

## 2. Why Is Excessive Mocking a Signal of Scattered Dependencies?

### 2.1. The Component Has Too Many Reasons to Change

A class accepting many collaborators may be combining multiple responsibilities:

- Reading data.
- Checking business rules.
- Performing calculations.
- Calling multiple services.
- Transforming data.
- Writing logs and metrics.
- Sending notifications.
- Managing retries or state.

Each collaborator brings its own contract, error handling, and lifecycle. When one class knows all of those, a change in one system can force both the class and its tests to change.

Mock overload exposes this issue because tests must recreate the entire collaboration network the class depends on.

### 2.2. Knowledge of Call Ordering Leaks into Tests

A test might have to verify a chain:

1. Read customer.
2. Read cart.
3. Call pricing.
4. Check inventory.
5. Authorize payment.
6. Save order.
7. Send email.
8. Record metrics.

If a test verifies every internal call and order, it becomes fragile. Simply moving pricing into a domain object or moving email to an event consumer breaks the test even though external behavior remains right.

Some ordering is genuinely a business rule, such as reserving stock before confirming an order. Those sequences must be tested. Calls that merely reflect how code happens to be internally decomposed do not necessarily need assertions in every test.

### 2.3. Mocking Many Collaborators Can Indicate Weak Encapsulation

If a class must traverse multiple sub-objects to assemble a result, it may know the internal structure of another module.

For example:

~~~ts
const city = customer.profile.address.city;
const region = customer.profile.address.region;
const postalCode = customer.profile.address.postalCode;
~~~

If multiple tests have to mock `customer`, `profile`, and `address` just to supply shipping details, the client may depend on object structure rather than a meaningful contract such as **shippingAddress()**.

Encapsulation keeps structural details with the data owner. When callers receive an already-encapsulated value or behavior, tests do not need to construct an entire internal object graph either.

### 2.4. Tests May Be Tightly Coupled to Implementation

A good test typically protects what matters to callers:

- Return values.
- Persisted state.
- Committed side effects.
- Business rules.
- Behavior when errors occur.

Tests overly coupled to implementation instead verify:

- That a specific private helper was called.
- That an internal collaborator was called an exact number of times even when not part of the contract.
- A chain of intermediate methods.
- An unpublished internal object structure.

When the implementation is reorganized, tightly coupled tests create refactoring cost without increasing protection of behavior.

## 3. Reading Signals Through Tests and Class Structure

There is no fixed mock-count threshold that proves bad design. A test with six mocks can still be reasonable if it verifies a workflow coordinating six truly independent systems. Conversely, a single mock can hide tight coupling if it is a catch-all service locator.

Look for combined signals:

| Signal | What to examine |
|---|---|
| Constructor has many dependencies | Does the class have multiple responsibilities or need a more cohesive collaborator? |
| Test setup is longer than the tested behavior | Is the test forced to simulate too many details? |
| Multiple mocks return nested objects | Does the caller depend on internal structure? |
| Many assertions about call order | Is that order a business contract or an implementation detail? |
| Tests break after small refactorings | Are tests verifying implementation rather than behavior? |
| Repeated mocks across many test files | Can a shared fake or stable port be used in tests? |
| Need to mock logger, metrics, mapper in every test | Are observability or translation concerns intruding on core logic? |
| Cannot instantiate objects without a global container | Is dependency injection obscured by a service locator? |
| Tests mock one collaborator only to return another collaborator | Is there a navigation chain or overly broad abstraction? |

### 3.1. Use Mock Count as a Question, Not a Quota

Counting mocks helps spot unusual tests, but do not set a rule like "at most three mocks per test" across all modules.

Ask:

- Which independent boundary does each mock represent?
- Does the test need to verify that interaction?
- Can a simple real implementation or fake be used instead?
- Can the final outcome be verified instead of every intermediate step?
- If implementation changes while preserving the contract, should the test keep passing?

If you cannot explain the role of a mock, that mock may be unnecessary.

## 4. Example: A Use Case Forced to Mock Too Many Collaborators

### 4.1. A Design Combining Many Responsibilities in One Class

Suppose `CheckoutService` coordinates business flow, calculates pricing, reads customers, checks feature flags, calls payment, sends emails, and records metrics:

~~~ts
class CheckoutService {
  constructor(
    private readonly carts: CartRepository,
    private readonly customers: CustomerRepository,
    private readonly pricing: PricingClient,
    private readonly inventory: InventoryClient,
    private readonly payments: PaymentSdk,
    private readonly email: EmailClient,
    private readonly logger: Logger,
    private readonly metrics: Metrics,
    private readonly clock: Clock,
    private readonly flags: FeatureFlags,
  ) {}

  async execute(cartId: string): Promise<void> {
    // Read cart and customer.
    // Check feature flag.
    // Call pricing and inventory.
    // Authorize payment.
    // Save order.
    // Send email and record metrics.
  }
}
~~~

Tests for this class must construct every collaborator and configure behavior for multiple branches:

~~~ts
const carts = { find: vi.fn().mockResolvedValue(cart) };
const customers = { find: vi.fn().mockResolvedValue(customer) };
const pricing = { quote: vi.fn().mockResolvedValue(quote) };
const inventory = { reserve: vi.fn().mockResolvedValue(reservation) };
const payments = { authorize: vi.fn().mockResolvedValue(authorization) };
const email = { send: vi.fn().mockResolvedValue(undefined) };
const logger = { info: vi.fn(), error: vi.fn() };
const metrics = { increment: vi.fn(), timing: vi.fn() };
const clock = { now: vi.fn().mockReturnValue(fixedDate) };
const flags = { enabled: vi.fn().mockReturnValue(true) };

const service = new CheckoutService(
  carts,
  customers,
  pricing,
  inventory,
  payments,
  email,
  logger,
  metrics,
  clock,
  flags,
);
~~~

Tests not only have to understand checkout, they also have to know how `logger`, `metrics`, `clock`, and `flags` are called. If email moves to an event consumer, or pricing moves into a domain policy, many tests may have to change even though checkout outcomes remain unchanged.

### 4.2. Finding the True Responsibility of Each Collaborator

They can be grouped:

| Group | Collaborators | Responsibility |
|---|---|---|
| Data retrieval | CartRepository, CustomerRepository | Fetching input data |
| Business rules | Pricing, eligibility, discount | Calculation and decisions |
| External effects | Inventory, Payment | Holding stock and payment |
| Persistence | OrderRepository | Saving business outcomes |
| Post-completion side effects | Email | Notifications |
| Observability infrastructure | Logger, Metrics | Operational recording |
| Configuration | FeatureFlags | Capability selection |
| Time | Clock | Providing points in time |

Grouping reveals that one class is coordinating responsibilities with different lifecycles and reasons to change. Not every group needs to become a new service; examine behavior and ownership before splitting.

## 5. Refactoring So Tests Focus on Contracts

### 5.1. Move Pure Rules to the Domain

Calculating order totals, validating quantities, applying discounts, or determining statuses can be pure logic. If no network, database, or clock is needed, test directly with inputs/outputs instead of mocking a service to return results.

~~~ts
type OrderLine = {
  sku: string;
  quantity: number;
  unitPriceMinorUnits: number;
};

function calculateTotal(lines: OrderLine[]): number {
  return lines.reduce(
    (total, line) =>
      total + line.quantity * line.unitPriceMinorUnits,
    0,
  );
}
~~~

Tests for this function need no mocks:

~~~ts
expect(
  calculateTotal([
    { sku: "BOOK-01", quantity: 2, unitPriceMinorUnits: 5000 },
    { sku: "PEN-01", quantity: 1, unitPriceMinorUnits: 2500 },
  ]),
).toBe(12500);
~~~

If logic depends on time, pass the instant as an input value or use a `Clock` at the right boundary. Do not mock an entire service just to control a single timestamp.

### 5.2. Keep Use Cases Coordinating Necessary Ports

A use case can coordinate the steps genuinely belonging to a workflow:

~~~ts
type OrderDraft = {
  id: string;
  lines: OrderLine[];
};

type Order = {
  id: string;
  totalMinorUnits: number;
  reservationId: string;
  transactionId: string;
  status: "CONFIRMED";
};

interface InventoryReservation {
  reserve(
    orderId: string,
    lines: OrderLine[],
  ): Promise<{ reservationId: string }>;
}

interface PaymentAuthorization {
  authorize(input: {
    orderId: string;
    amountMinorUnits: number;
  }): Promise<{ transactionId: string }>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
}

class PlaceOrder {
  constructor(
    private readonly inventory: InventoryReservation,
    private readonly payment: PaymentAuthorization,
    private readonly orders: OrderRepository,
  ) {}

  async execute(draft: OrderDraft): Promise<Order> {
    const totalMinorUnits = calculateTotal(draft.lines);

    const reservation = await this.inventory.reserve(
      draft.id,
      draft.lines,
    );

    const authorization = await this.payment.authorize({
      orderId: draft.id,
      amountMinorUnits: totalMinorUnits,
    });

    const order: Order = {
      id: draft.id,
      totalMinorUnits,
      reservationId: reservation.reservationId,
      transactionId: authorization.transactionId,
      status: "CONFIRMED",
    };

    await this.orders.save(order);
    return order;
  }
}
~~~

`PlaceOrder` still has three collaborators because it genuinely coordinates reserving stock, authorizing payment, and saving the order. This is a meaningful boundary. `calculateTotal` needs no mock because it is pure logic.

In production systems, steps spanning multiple systems require idempotency, timeout, and compensation/Saga policies if a later step fails. The example above focuses on dependency structure and does not show full distributed recovery mechanics.

### 5.3. Decouple Notifications from Use Cases with Events

Confirmation emails are typically post-confirmation work. If email does not determine order validity, `OrderConfirmed` can be emitted via an outbox and handled by a separate consumer.

~~~ts
type OrderConfirmed = {
  eventId: string;
  orderId: string;
};

interface NotificationGateway {
  sendOrderConfirmed(orderId: string): Promise<void>;
}

class OrderConfirmedHandler {
  constructor(
    private readonly notifications: NotificationGateway,
  ) {}

  async handle(event: OrderConfirmed): Promise<void> {
    await this.notifications.sendOrderConfirmed(event.orderId);
  }
}
~~~

`PlaceOrder` tests no longer need to mock `EmailClient`. The notification handler has its own tests for the notification-sending contract. An outbox or durable event delivery mechanism is needed if the system requires not losing events after the order transaction commits.

### 5.4. Place Logging and Metrics at Appropriate Boundaries

Loggers and metrics generally do not need to appear in the constructor of every business class. They can be handled via:

- Middleware or interceptors.
- Port decorators.
- Instrumentation in adapters.
- Logging at the application boundary.
- Framework telemetry hooks.

If a business rule mandates audit recording, auditing is a capability with its own contract and should be modeled accordingly. Do not lump business-meaningful auditing together with routine diagnostic logging.

## 6. Using Fakes for Internal Collaborators and Mocks at External Boundaries

### 6.1. In-Memory Fakes for Repositories

A fake can store real data in memory and provide behavior close enough to the contract:

~~~ts
class InMemoryOrderRepository implements OrderRepository {
  private readonly saved = new Map<string, Order>();

  async save(order: Order): Promise<void> {
    this.saved.set(order.id, order);
  }

  async findById(id: string): Promise<Order | null> {
    return this.saved.get(id) ?? null;
  }
}
~~~

Tests can verify state after the use case runs instead of verifying `save` was called with an internal object:

~~~ts
class FakeInventoryReservation implements InventoryReservation {
  async reserve(
    orderId: string,
    _lines: OrderLine[],
  ): Promise<{ reservationId: string }> {
    return { reservationId: "reservation-" + orderId };
  }
}

class FakePaymentAuthorization implements PaymentAuthorization {
  async authorize(input: {
    orderId: string;
    amountMinorUnits: number;
  }): Promise<{ transactionId: string }> {
    return { transactionId: "transaction-" + input.orderId };
  }
}

const orders = new InMemoryOrderRepository();
const inventory = new FakeInventoryReservation();
const payment = new FakePaymentAuthorization();

const placeOrder = new PlaceOrder(inventory, payment, orders);

await placeOrder.execute({
  id: "order-42",
  lines: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinorUnits: 12500 },
  ],
});

const saved = await orders.findById("order-42");

expect(saved?.status).toBe("CONFIRMED");
expect(saved?.totalMinorUnits).toBe(12500);
~~~

Fakes must uphold the semantics tests rely on. When transactions, uniqueness, or concurrency are important parts of the contract, simple fakes do not replace integration tests against a real database.

### 6.2. Mocks for Meaningful External Interactions

`PaymentAuthorization` can be mocked to verify the amount and provider errors:

~~~ts
const authorize = vi.fn().mockResolvedValue({
  transactionId: "txn-42",
});

const payment: PaymentAuthorization = { authorize };

const placeOrder = new PlaceOrder(
  new FakeInventoryReservation(),
  payment,
  new InMemoryOrderRepository(),
);

await placeOrder.execute({
  id: "order-42",
  lines: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinorUnits: 12500 },
  ],
});

expect(authorize).toHaveBeenCalledWith({
  orderId: "order-42",
  amountMinorUnits: 12500,
});
~~~

Here the mock verifies the outbound contract. There is no need to mock the repository and inventory if their fakes suffice for the test's goal.

### 6.3. Choosing Test Doubles by Goal

| Testing goal | Often suitable choice |
|---|---|
| Pure calculation or validation rules | No test double needed |
| Querying and saving state in a use case | In-memory fake |
| Verifying requests sent to a provider | Mock at the outbound port |
| Simulating controlled timeouts or errors | Stub/mock |
| Verifying an adapter satisfies a port | Contract test |
| Testing SQL, transactions, or HTTP serialization | Integration test |
| Observing an important event without controlling behavior | Spy, if needed |

Do not replace every dependency with mocks or every mock with fakes. Keep test boundaries aligned with risk.

## 7. Distinguishing Interaction Tests from Outcome Tests

### 7.1. State-Based Tests

State-based tests check observable state or outcomes after an action:

- The order is saved with the right status.
- The total is calculated accurately.
- The reservation ID is attached to the order.
- An invalid request does not create an order.

This approach generally depends less on internal implementation.

### 7.2. Interaction-Based Tests

Interaction-based tests check an important interaction:

- The payment gateway receives the right idempotency key.
- Payment is not called if validation fails.
- The event publisher only emits after the transaction commits.
- The provider is not called again when the request has already been deduplicated.

These are meaningful contracts worth testing.

### 7.3. Avoid Verifying Every Call

A test might assert that the logger was called three times, metrics once, and mapper in a specific order. If those details are not commitments of the component, they make the test brittle.

Prefer verifying outcomes and side effects observable by callers or external systems. Verify interactions only when they affect correctness, security, performance, or an explicit contract.

### 7.4. Do Not Use Mocks to Replicate the Implementation

If a test mocks a repository and then mocks the query builder, mapper, database client, and connection pool, the test is simulating almost the entire implementation. Such a test can pass even though the real adapter fails to work.

Test adapters against an appropriate database or test container; test use cases via ports; test domain logic directly with data. Each test layer has its own scope.

## 8. When Many Mocks Are Still a Reasonable Design

### 8.1. Workflows Coordinating Multiple Independent Systems

A saga may coordinate inventory, payment, shipping, and identity. Each system is an independent boundary with its own errors and timeouts. Tests simulating different outcomes are reasonable because the goal is testing workflow branches.

In this case, many mocks are not necessarily a design smell. Check whether:

- Each dependency represents an independent capability.
- The workflow has a clear coordination responsibility.
- Local rules reside in the domains or services that own them.
- Tests focus on workflow state and compensation rather than every auxiliary call.
- Dedicated integration/contract tests exist for adapters.

### 8.2. Testing Boundary Errors and Timeouts

To test payment timeouts, rate limits, or malformed provider data, mocks are fast and reliable. A single test may need multiple stubs to simulate concurrent failure scenarios.

This is intentional testing, as long as mocks simulate external contracts and tests verify how the system reacts.

### 8.3. Orchestration Tests and Component Tests Are Not the Same

A workflow-level test may use fakes or mocks for multiple ports. A unit test of a domain policy should not need to set up the entire workflow. Separating test levels keeps each test's dependency count matched to the responsibility under test.

### 8.4. A Single Mock Can Still Hide Coupling

If a class takes only a giant `ApplicationContext` and calls `resolve` to pull orders, payments, emails, and other services, tests may mock only one object while actual dependencies remain scattered and hidden.

A low mock count does not prove low coupling. Look at the contracts and knowledge the component must possess.

## 9. Refactoring from Mock Overload to Cohesive Boundaries

### 9.1. Step 1: Map the Mocks

For a test with too many mocks, list:

- Which mocks represent external infrastructure?
- Which mocks are internal collaborators in the same module?
- Which mocks only return pure data?
- Which mocks exist to check logging or metrics?
- Which mocks return another object so the test can traverse deeper?

Group by responsibility and reason to change. This helps identify which mocks belong at boundaries and which reflect scatter in the design.

### 9.2. Step 2: Identify the Behaviors to Protect

Rewrite tests in behavioral terms:

- When the order is valid and required steps succeed, the order is confirmed.
- When inventory rejects reservation, payment is not called.
- When payment is declined, the order is not saved as confirmed.
- When notification fails, confirmed order status is preserved and notification can retry if asynchronous.

These behaviors are more meaningful than listing every internal method called.

### 9.3. Step 3: Extract Pure Logic

Move calculations, validation, and decisions requiring no I/O into domain functions or value objects. Test these rules directly with inputs/outputs.

Do not inject a service solely to call a pure function if doing so creates no meaningful abstraction.

### 9.4. Step 4: Define Ports by Capability

Each port should represent a clear need of the consumer side:

- `PaymentAuthorization`.
- `InventoryReservation`.
- `OrderRepository`.
- `NotificationGateway`.

Avoid giant interfaces with many methods where clients use only a subset. Also avoid creating an interface for every function if they do not have separate reasons to change or ownership.

### 9.5. Step 5: Group Cohesive Behavior and Separate Independent Side Effects

If a group of operations always changes together and shares an owner, group them into a meaningful collaborator. If email, analytics, or metrics do not decide core business outcomes, consider moving them to event handlers or decorators.

Do not merge dependencies solely to reduce constructor parameter count. A `CheckoutEverythingService` with ten responsibilities is still a broad abstraction even if tests mock only one object.

### 9.6. Step 6: Replace Internal Mocks with Fakes or Real Tests at the Right Layer

Use fakes for repositories or simple collaborators when fakes express the contract under test. Use integration tests for databases, brokers, or adapters when infrastructure semantics must be verified.

Keep mocks for outbound boundaries and controlled failure scenarios.

### 9.7. Step 7: Remove Assertions Tied to Non-Contract Details

After refactoring, remove assertions that only check private helpers or meaningless internal call order. Keep assertions for side effects, business ordering, idempotency, and security boundaries.

## 10. Test Structure After Refactoring

A balanced test suite can be divided into:

| Test level | Scope | Typical test doubles |
|---|---|---|
| Domain unit tests | Pure business rules | No mocks needed |
| Application use-case tests | Coordination via ports | Fakes for repositories; mocks/stubs for outbound boundaries |
| Adapter contract tests | Implementation contracts | Contract fixtures |
| Integration tests | Databases, brokers, HTTP adapters | Real infrastructure or test containers |
| End-to-end tests | Key user flows | Few mocks, controlled integrated system |

You do not need many end-to-end tests to cover every error branch. Use unit and contract tests for detailed coverage; keep a few critical integrated flows to verify boundaries wire properly.

## 11. Common Mistakes When Reducing Mock Counts

### 11.1. Merging All Dependencies into One Large Service

Reducing a constructor from ten parameters to one does not automatically reduce coupling. If the new service merely bundles unrelated methods, it hides dependencies deeper.

Only group behaviors that share responsibility, ownership, and reason to change.

### 11.2. Using Fakes That Do Not Reflect the Real Contract

A fake repository might skip transactions or unique constraints enforced by the real database. Tests pass while production fails.

Fakes should be simple yet faithful to the semantics tests rely on. Remaining semantics need integration tests.

### 11.3. Dropping All Interaction Assertions

Some interactions are contracts, such as not charging twice or emitting events only after commit. Dropping those assertions weakens tests.

Keep meaningful interaction checks; remove checks on meaningless internal details.

### 11.4. Turning Everything into Events

Events decouple consumers, but also increase asynchrony, eventual consistency, and difficulty tracing failures. Do not use events to replace calls needing immediate results or mandatory workflow steps.

### 11.5. Mocking Internal Classes Instead of Ports

Mocking concrete classes ties tests to implementation names and methods. Prefer testing through stable contracts at module boundaries; use real objects for value objects and domain entities when possible.

### 11.6. Creating Interfaces Just for Mocking

Do not create architecturally meaningless abstractions solely because tests need a substitution point. Interfaces should express capabilities clients need and allow implementations to evolve independently.

## 12. Checklist for Evaluating Excessive Mocking in Tests

- [ ] Does each mock represent a clear boundary or behavior needing verification?
- [ ] Can the test be described in business outcomes rather than internal call chains?
- [ ] Does the class constructor have too many collaborators with different responsibilities?
- [ ] Are any mocks only returning pure data or value objects?
- [ ] Can fakes be used for repositories or internal collaborators?
- [ ] Is pure logic wrapped in a service solely to be mocked?
- [ ] Do multiple tests repeat the same mock setup?
- [ ] Do tests break during refactorings that do not change public behavior?
- [ ] Is verified call order a genuine business rule?
- [ ] Can independent side effects move to separate consumers while preserving semantics?
- [ ] Do adapters have contract/integration tests verifying real implementations?
- [ ] Are dependencies kept out of overly broad catch-all services?
- [ ] Are mocks retained for timeouts, provider errors, and important outbound interactions?

**Conclusion:** Excessive mocking is a signal to investigate, not a mechanical counting quota. Examine which boundary each mock represents, whether the test protects behavior or implementation details, and whether the class under test has too many reasons to change. Move pure logic to the domain, define ports by capability, use fakes for suitable internal collaborators, and keep mocks at meaningful external boundaries. The goal is tests that stay stable across refactorings while still catching failures in genuinely critical contracts and side effects.
