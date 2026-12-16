# Evaluating Tests That Require Constructing Too Many Objects to Invoke One Small Behavior

A developer wants to verify a 10% loyalty discount rule for returning customers. However, just to call the discount calculation method, the test must instantiate a `CheckoutService`, `OrderRepository`, `CustomerRepository`, `CouponRepository`, `InventoryGateway`, `PaymentGateway`, `TaxPolicy`, `ShippingPolicy`, `Clock`, `EventPublisher`, and `Logger`. Most of those objects are created solely to satisfy the constructor; the final assertion checks a single number.

This is a sign of **excessive test setup (fixture setup friction)**: the cost of building the test context far outweighs the behavior being verified. This situation can arise because a test is exercising too many layers, a class has too many dependencies, a small behavior is tangled into a large orchestration, or fixtures lack a clean way to build valid data.

However, the number of objects in a test does not automatically prove production code is poorly designed. A genuine integration test may require a database, message broker, and several adapters. The right question is: **what does this test intend to verify, and which objects are genuinely needed to verify it?**

This lesson belongs to the **Testing and Diagnosis** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery using context, tests, and metrics, and then select appropriate refactorings rather than applying mechanical fixes. In this lesson, we use setup cost as a signal to uncover mixed responsibilities, unnecessary dependencies, and misplaced test boundaries; we then reduce setup by extracting pure behavior, using purposeful fakes/fixtures, and keeping integration tests at the proper layer.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize tests that must build too many objects just to invoke a small behavior.
2. Distinguish heavy setup caused by a production class having too many dependencies from heavy setup caused by testing a broad integration flow.
3. Identify which behaviors can be tested independently via functions, value objects, or domain policies.
4. Use test data builders, fixtures, and object mothers without hiding important facts.
5. Select stubs, fakes, mocks, or integration fixtures according to the test's goal.
6. Refactor a multi-responsibility service into policies/use cases with explicit dependencies.
7. Avoid artificial fixes such as making every dependency optional, using null objects with wrong semantics, or mocking every class.
8. Evaluate effectiveness by test readability, number of required dependencies, isolation level, and defect-detection capability.

## 2. What Is Test Setup?

**Test setup** is the preparation of data and collaborators prior to executing the behavior under test. It may include:

- Creating objects or aggregates in a valid state.
- Initializing fake repositories or stub dependencies.
- Configuring clocks, feature flags, or policies.
- Seeding data in a test database.
- Starting servers, brokers, or containers for integration tests.
- Registering handlers and configuring dependency injection.

Setup is a normal part of testing. It becomes a problem only when it contains many components unrelated to the behavior under test, when readers must parse a long object graph before seeing what the assertion means, or when changing a production constructor breaks dozens of unrelated tests.

### 2.1. Example of Setup and Behavior

~~~ts
const order = makeOrder();
const customer = makeLoyalCustomer();
const coupon = makeActiveCoupon();
const policy = new DiscountPolicy();

const result = policy.discountCents({
  subtotalCents: order.subtotalCents,
  customerTier: customer.tier,
  coupon
});

assert.equal(result, 1_000);
~~~

Here, the setup creates the exact input data for the discount rule. It does not construct a payment gateway, shipment provider, or event broker because this behavior does not depend on them.

### 2.2. A Test with Long Setup Is Not Necessarily Wrong

A test that places an order over HTTP, writes to the database, emits an event, and checks that a consumer receives the event may require many objects. That is integration or end-to-end scope. If the goal is to verify the entire flow, constructing multiple components can be completely reasonable.

Conversely, if the goal is only to verify a 10% calculation yet the test must boot the entire application, the setup is likely at the wrong layer.

## 3. Signs of Excessive Test Setup

| Symptom | Diagnostic question |
| --- | --- |
| One assertion yet constructing very many objects | Could the test be calling too high a layer? |
| Many mocks returning default data only | Do these dependencies participate in the behavior? |
| Constructor change breaks many tests | Are tests coupled to internal structure rather than behavior? |
| Fixtures have dozens of unrelated fields | Is test data overly broad? |
| Must configure many feature flags to call one method | Is the method mixing multiple use cases? |
| Test needs DB/network even for a pure calculation | Can pure logic be extracted or a fake used? |
| Complex test helper needed to create one valid object | Does the domain model lack clear factories or test builders? |
| Setup obscures key conditions | Can readers spot which facts make the test pass or fail? |

### 3.1. Signals from the Constructor

A class needing many dependencies may be doing too much, though not always. An application service orchestrating a workflow may legitimately need several ports. Worth investigating when:

- One method uses only one or two dependencies, yet the class must accept many others.
- A group of dependencies is always initialized together for a distinct responsibility.
- Tests for method A must mock dependencies used only by method B.
- Every constructor change forces updating fixtures across unrelated behaviors.

### 3.2. Signals from Fixtures

A fixture may be too broad if a discount test has to supply:

- A valid shipping address.
- A payment token.
- A shipment method.
- Invoice settings.
- Retry configuration.
- A logger and event bus.

If those facts do not affect the discount, they hurt readability without increasing test confidence.

## 4. Diagnose Before Refactoring

Do not rush to reduce object count by deleting dependencies or adding defaults. First, answer:

1. **What behavior needs verification?** A calculation, a business decision, an orchestration, or an end-to-end flow?
2. **What is the minimal input?** Which data actually changes the outcome?
3. **Which dependencies are actually called?** Which ones exist only because the class constructor is overly broad?
4. **Are there side effects to verify?** Database writes, event emission, payment provider calls?
5. **What layer is the test at?** Unit, component, integration, or end-to-end?
6. **Where is setup duplicated?** Are multiple tests building the same object graph?
7. **Why do tests fail?** Broken assertions or fixtures failing due to an unrelated field?

Setup is a symptom to investigate. Any refactoring decision must rest on the actual responsibilities and dependencies of production code.

## 5. Before Refactoring: CheckoutService with Too Many Responsibilities

Suppose a quoting service reads order/customer/coupon data, computes discounts, calls tax and shipping, writes logs, publishes events, and checks feature flags.

### 5.1. Dependency Contracts

~~~ts
type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  lines: readonly OrderLine[];
  couponCode: string | null;
}>;

type Customer = Readonly<{
  id: string;
  tier: "regular" | "loyal";
}>;

type Coupon = Readonly<{
  code: string;
  percentageOff: number;
  active: boolean;
}>;

interface OrderRepository {
  findById(id: string): Promise<Order | null>;
}

interface CustomerRepository {
  findById(id: string): Promise<Customer | null>;
}

interface CouponRepository {
  findByCode(code: string): Promise<Coupon | null>;
}

interface TaxPolicy {
  taxCents(taxableCents: number): number;
}

interface ShippingPolicy {
  shippingCents(order: Order): number;
}

interface InventoryGateway {
  isAvailable(order: Order): Promise<boolean>;
}

interface PaymentGateway {
  authorize(orderId: string, amountCents: number): Promise<void>;
}

interface EventPublisher {
  publish(event: unknown): Promise<void>;
}

interface Logger {
  info(message: string, context?: unknown): void;
}

interface Clock {
  now(): Date;
}
~~~

### 5.2. A Service That Both Calculates and Orchestrates

~~~ts
class CheckoutServiceBefore {
  constructor(
    private readonly orders: OrderRepository,
    private readonly customers: CustomerRepository,
    private readonly coupons: CouponRepository,
    private readonly taxes: TaxPolicy,
    private readonly shipping: ShippingPolicy,
    private readonly inventory: InventoryGateway,
    private readonly payment: PaymentGateway,
    private readonly events: EventPublisher,
    private readonly logger: Logger,
    private readonly clock: Clock
  ) {}

  async preview(orderId: string): Promise<number> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    const customer = await this.customers.findById(order.customerId);
    if (!customer) throw new Error("CUSTOMER_NOT_FOUND");

    const subtotalCents = order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );

    let discountCents = 0;
    if (order.couponCode) {
      const coupon = await this.coupons.findByCode(order.couponCode);
      if (coupon?.active && customer.tier === "loyal") {
        discountCents = Math.floor(
          subtotalCents * coupon.percentageOff / 100
        );
      }
    }

    const taxableCents = subtotalCents - discountCents;
    const taxCents = this.taxes.taxCents(taxableCents);
    const shippingCents = this.shipping.shippingCents(order);
    this.logger.info("Order preview calculated", {
      orderId,
      at: this.clock.now()
    });

    return taxableCents + taxCents + shippingCents;
  }
}
~~~

In this example, the constructor has ten dependencies. The `preview` method does not use `InventoryGateway`, `PaymentGateway`, or `EventPublisher`, yet tests still must supply them to instantiate the class. `Clock` and `Logger` only serve telemetry and do not affect the calculation. Coupon and customer are used to decide the discount; `TaxPolicy` and `ShippingPolicy` contribute to the total price.

Beyond heavy setup, the service may also bear multiple reasons to change: pricing, data querying, customer checks, logging, and orchestration. This is a sign to investigate **Large Class or Divergent Change**, though you must inspect the remaining methods and change history.

### 5.3. Before Test: Constructing the Entire Object Graph

~~~ts
import assert from "node:assert/strict";

const before = new CheckoutServiceBefore(
  { async findById() {
    return {
      id: "ORD-1",
      customerId: "CUSTOMER-1",
      couponCode: "LOYAL10",
      lines: [{ unitPriceCents: 10_000, quantity: 1 }]
    };
  } },
  { async findById() {
    return { id: "CUSTOMER-1", tier: "loyal" };
  } },
  { async findByCode() {
    return { code: "LOYAL10", percentageOff: 10, active: true };
  } },
  { taxCents: () => 900 },
  { shippingCents: () => 2_000 },
  { async isAvailable() { return true; } },
  { async authorize() {} },
  { async publish() {} },
  { info() {} },
  { now: () => new Date("2026-01-01T00:00:00Z") }
);

assert.equal(await before.preview("ORD-1"), 11_900);
~~~

The test only wants to confirm the preview total, yet it must build payment and inventory dependencies. They do not contribute to verifying the asserted behavior. This is clear setup friction.

## 6. Distinguishing Wrong-Layer Heavy Setup from Design-Driven Heavy Setup

There are at least three distinct causes:

| Cause | Symptom | Direction |
| --- | --- | --- |
| Test at too high a layer | Wants to test a formula yet calls an endpoint or boots the app | Test formulas at domain/unit level; keep some integration tests for flows |
| Class has overly broad responsibilities/dependencies | Small method drags along unrelated dependencies | Extract policies/use cases, narrow constructors |
| Domain object requires many invariants | Building a valid aggregate requires supplying extensive business data | Use clear factories/builders while preserving invariants |

Do not solve all three with one generic test helper. If a test needs to build a valid `Order` with many business invariants, a builder can help; if the behavior does not need a complete `Order`, pass smaller inputs or test a pure policy.

## 7. Refactoring Pure Behavior into DiscountPolicy

The discount calculation in the example does not need repositories, a clock, an event bus, or gateways. It only needs the subtotal, tier, and verified coupon. Move this decision into a policy with explicit inputs and outputs.

### 7.1. Minimal Data Types

~~~ts
type DiscountInput = Readonly<{
  subtotalCents: number;
  customerTier: "regular" | "loyal";
  coupon: Coupon | null;
}>;

function calculateDiscountCents(input: DiscountInput): number {
  if (input.subtotalCents < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
  if (!input.coupon || !input.coupon.active) return 0;
  if (input.customerTier !== "loyal") return 0;

  return Math.floor(
    input.subtotalCents * input.coupon.percentageOff / 100
  );
}
~~~

The pure function does not read the database, system time, or global state. Identical inputs produce identical outputs, so tests require no mocks.

### 7.2. Testing Behavior Directly

~~~ts
const activeCoupon: Coupon = {
  code: "LOYAL10",
  percentageOff: 10,
  active: true
};

assert.equal(
  calculateDiscountCents({
    subtotalCents: 10_000,
    customerTier: "loyal",
    coupon: activeCoupon
  }),
  1_000
);

assert.equal(
  calculateDiscountCents({
    subtotalCents: 10_000,
    customerTier: "regular",
    coupon: activeCoupon
  }),
  0
);

assert.equal(
  calculateDiscountCents({
    subtotalCents: 10_000,
    customerTier: "loyal",
    coupon: null
  }),
  0
);
~~~

Now the test only needs an input object and a coupon fixture. It does not instantiate services, repositories, gateways, or event publishers. The test focuses directly on the business decision.

### 7.3. Adding Validation at the Right Boundary

In a real system, `percentageOff` must fall within a valid domain (e.g., 0 to 100); `subtotal` must be a safe integer; the coupon must already be checked for tenant, expiration, and eligibility. Validation can happen when reading the coupon or via a domain value object. Avoid letting a pure function accept untrusted data while assuming every field is already valid.

## 8. Narrowing the Application Use Case by Responsibility

After extracting the calculation, the preview use case only needs collaborators serving the preview flow. `PaymentGateway`, `InventoryGateway`, and `EventPublisher` should not be dependencies of the class if preview does not use them.

### 8.1. Use Case Contract

~~~ts
type Quote = Readonly<{
  subtotalCents: number;
  discountCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
}>;

interface QuoteRepository {
  findInput(orderId: string): Promise<{
    order: Order;
    customer: Customer;
    coupon: Coupon | null;
  } | null>;
}

class PreviewOrderUseCase {
  constructor(
    private readonly quotes: QuoteRepository,
    private readonly taxes: TaxPolicy,
    private readonly shipping: ShippingPolicy
  ) {}

  async execute(orderId: string): Promise<Quote> {
    const input = await this.quotes.findInput(orderId);
    if (!input) throw new Error("ORDER_NOT_FOUND");

    const subtotalCents = input.order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
    const discountCents = calculateDiscountCents({
      subtotalCents,
      customerTier: input.customer.tier,
      coupon: input.coupon
    });
    const taxableCents = subtotalCents - discountCents;
    const taxCents = this.taxes.taxCents(taxableCents);
    const shippingCents = this.shipping.shippingCents(input.order);

    return {
      subtotalCents,
      discountCents,
      taxCents,
      shippingCents,
      totalCents: taxableCents + taxCents + shippingCents
    };
  }
}
~~~

`PreviewOrderUseCase` still needs three meaningful dependencies: the data required for quoting, the tax policy, and the shipping policy. These are not redundant dependencies merely because tests must construct them. If a use case genuinely needs several collaborators to orchestrate a workflow, do not split it just to shorten the constructor.

### 8.2. Separating Query Data from Multiple Repositories When Appropriate

`QuoteRepository` in the example returns a projection containing the order, customer, and coupon. That can be appropriate if preview always needs these data together and the query is optimized. If each part has different consistency or ownership, keep separate ports. Do not merge repositories just to reduce one object in tests.

## 9. Testing Use Cases with Fakes Instead of Mocking Every Class

A fake is a simple implementation with enough behavior for testing. It usually keeps data in memory and fulfills the basic contract.

### 9.1. Fake QuoteRepository

~~~ts
class InMemoryQuoteRepository implements QuoteRepository {
  constructor(
    private readonly value: Awaited<ReturnType<QuoteRepository["findInput"]>>
  ) {}

  async findInput() {
    return this.value;
  }
}

const quoteInput = {
  order: {
    id: "ORD-1",
    couponCode: "LOYAL10",
    lines: [{ unitPriceCents: 10_000, quantity: 1 }]
  },
  customer: { id: "CUSTOMER-1", tier: "loyal" as const },
  coupon: activeCoupon
};

const useCase = new PreviewOrderUseCase(
  new InMemoryQuoteRepository(quoteInput),
  { taxCents: taxable => Math.floor(taxable * 0.1) },
  { shippingCents: () => 2_000 }
);

const quote = await useCase.execute("ORD-1");
assert.equal(quote.totalCents, 11_900);
~~~

Fakes enable testing the use case without starting a database or network. They still verify orchestration through the contract. For tests that must verify SQL, transactions, or ORM mapping, fakes are insufficient; integration tests against a real repository are required.

### 9.2. When to Use Stubs?

A stub returns a predefined value so a test can traverse a branch. For instance, a `TaxPolicy` stub always returns 900 when testing how the use case sums the total. Stubs do not simulate full real logic.

### 9.3. When to Use Mocks?

Mocks are useful when verifying a meaningful interaction, such as `PaymentGateway` not being called when an order is ineligible. Do not mock every class just to assert that method A calls method B; such tests lock down implementation and break easily during refactoring.

### 9.4. When to Use Spies?

A spy records calls or arguments without replacing the entire behavior. It is useful for checking that an event is published once or a logger receives an error code, though you should not assert every internal call outside the contract.

## 10. Test Data Builders and Fixtures

When a domain object has many required fields, builders help create valid data faster. A good builder must make clear which fields are defaulted and which fields the test is actively changing.

### 10.1. Builder with Valid Defaults

~~~ts
type OrderBuilderInput = Partial<Order> & {
  lines?: readonly OrderLine[];
};

function buildOrder(overrides: OrderBuilderInput = {}): Order {
  return {
    id: "ORD-TEST",
    customerId: "CUSTOMER-1",
    couponCode: null,
    lines: [{ unitPriceCents: 10_000, quantity: 1 }],
    ...overrides
  };
}

const regularOrder = buildOrder();
const orderWithCoupon = buildOrder({
  couponCode: "LOYAL10"
});
const highValueOrder = buildOrder({
  lines: [{ unitPriceCents: 100_000, quantity: 3 }]
});
~~~

Builders help tests highlight what differs. However, if `Order` has complex invariants, `buildOrder` must construct a valid object or call domain factories; do not bypass invariants using type casts.

### 10.2. Builders Should Not Hide Important Facts

A test verifying remote delivery fees should explicitly write `zone = remote`. If the builder silently defaults `zone` to `remote`, the test becomes misleading. Defaults are only for fields that do not affect the test's goal or have genuine domain defaults.

### 10.3. Object Mother and Test Data Builder

- **Object Mother:** provides named sample fixtures by scenario, such as `loyalCustomer`, `expiredCoupon`, or `orderReadyForShipment`.
- **Test Data Builder:** allows customizing individual fields when variants are needed.

Both approaches can be combined. Avoid creating a giant Object Mother with hundreds of interdependent methods.

### 10.4. Shared Fixtures Must Avoid Mutable State

If multiple tests share an object and mutate its fields, execution order can alter outcomes. Prefer factories that create a fresh object per test or deep-freeze immutable data. Never let one test mutate a fixture and cause another test to fail randomly.

## 11. Do Not Make Dependencies Optional Just to Simplify Tests

A dangerous fix is changing the constructor:

~~~ts
// Avoid: mandatory production dependencies become optional
// just so tests can omit them.
class CheckoutServiceRisky {
  constructor(
    private readonly payment?: PaymentGateway,
    private readonly events?: EventPublisher
  ) {}

  async charge(orderId: string, amount: number): Promise<void> {
    await this.payment?.authorize(orderId, amount);
    await this.events?.publish({ type: "charged", orderId });
  }
}
~~~

If `PaymentGateway` is mandatory for collecting payment, optional chaining can let a charge command silently succeed even without a payment provider. Test setup shrinks, yet production invariants are weakened.

Instead:

- Split use cases so each only requires the dependencies it genuinely needs.
- Use fake implementations adhering to the contract.
- If a behavior is truly optional in the domain, express it via a named policy or capability.
- Validate required configuration at the composition root.

## 12. Do Not Mock Every Dependency

Mocking every class can make test setup longer because many unrelated methods must be stubbed out. It also couples tests to implementation details.

| Test double style | Purpose | Example |
| --- | --- | --- |
| Stub | Return fixed data | TaxPolicy returns 900 cents |
| Fake | Simple behavior usable as real in tests | InMemoryQuoteRepository |
| Mock | Verify critical interactions | PaymentGateway is not called |
| Spy | Observe calls and arguments | EventPublisher receives one event |
| Real collaborator | Use real implementation when lightweight and deterministic | Pure DiscountPolicy |

Prefer pure functions or simple real objects whenever possible. Test doubles should focus on boundaries with side effects such as databases, networks, clocks, or brokers.

## 13. Layering Tests for Appropriate Setup

| Test layer | Goal | Typical setup |
| --- | --- | --- |
| Unit | A function/policy/value object | Small input, no container needed |
| Component | A use case/module with substituted adapters | Fake repository, stub policy, explicit dependencies |
| Integration | Multiple real components collaborating | Real database, queue, or adapter in test environment |
| End-to-end | User flow across the system | Server, auth, storage, browser/client |

### 13.1. Do Not Force Integration Tests into Unit Tests

An integration test verifying transaction rollback must use a real database or an equivalent environment. Replacing the database with a fake will not prove transactions work.

### 13.2. Do Not Turn Unit Tests into End-to-End Tests

A unit test for a discount calculation does not need to boot an HTTP server, DI container, and database. If the setup demands those, re-examine the test scope.

### 13.3. The Test Pyramid Is Not a Rigid Formula

A system may need many integration tests for contracts and databases and fewer end-to-end tests due to high cost. What matters is that each test has a clear goal, fast enough feedback, and detects the right class of bugs.

## 14. Which Smells Can Excessive Setup Indicate?

### 14.1. Large Class or Divergent Change

A class with many dependencies and methods belonging to different reasons to change forces testing a single method to construct the entire constructor. Splitting responsibilities can reduce setup and clarify ownership.

### 14.2. Long Method

A method that processes data, calls services, computes prices, sends events, and maps responses forces tests to supply many collaborators to traverse the method. Extract Function or extracting policies lets each decision be tested independently.

### 14.3. Feature Envy

A service needs many objects solely to read another aggregate's fields and compute on its own. The behavior may belong on the owner or as a domain policy with explicit inputs.

### 14.4. Shotgun Surgery and Duplicate Code

Multiple test fixtures duplicating logic to construct the same state, or multiple modules preparing objects differently, can indicate inconsistent data contracts. Distinguish legitimate fixture reuse from duplicated business rules.

### 14.5. Inappropriate Intimacy

Tests having to access private fields, mutate internal state, or deeply mock many objects to invoke a behavior may reveal that the class API cannot express the use case naturally. Do not make everything public just for tests; find the right contract.

## 15. Refactoring Test Setup Step by Step

1. **State the target assertion clearly:** which small behavior is being verified?
2. **List the object graph:** which dependencies are directly needed, and which are merely dragged along?
3. **Trace the call path:** is the test calling a policy, use case, controller, or entire application?
4. **Extract pure logic:** calculations/decisions needing no I/O can become functions or value objects.
5. **Narrow the constructor:** classes should accept only dependencies serving their responsibilities.
6. **Preserve orchestration:** do not split a workflow into hollow objects just to lower constructor counts.
7. **Build small fakes/fixtures:** use builders with valid defaults, making critical fields explicit.
8. **Move tests to the right layer:** unit for policies, component for use cases, integration for persistence/transactions.
9. **Keep behavioral tests:** do not delete assertions just because setup is hard.
10. **Re-measure:** is setup easier to read, are failures easier to pinpoint, and do tests have fewer internal dependencies?

## 16. Evaluating with Evidence Rather Than Raw Object Counts

| Observation | What it may indicate | Limitations |
| --- | --- | --- |
| Number of objects created in test | Setup scale | A valid aggregate may require multiple objects |
| Number of constructor dependencies | Degree of class coupling | An orchestrating application service may need several ports |
| Number of mocks/stubs | Test dependence on collaborators | Many mocks are not necessarily bad for orchestration tests |
| Setup lines vs assertion lines | Whether setup overshadows test intent | No universal ratio applies to every test |
| Tests broken by constructor change | Whether tests lock implementation | The constructor may be a public composition contract |
| Time to understand fixture | Whether the test expresses the scenario | Depends on experience and tooling |
| Failures from shared fixtures | Whether mutable test data causes flakiness | Requires root-cause analysis |
| Share of tests needing DB/network | Whether test layering fits | Many integration tests may be a real requirement |
| Runtime and stability | Suite feedback cost | Does not fully reflect test quality |
| Dependencies unused in behavior | Class may have overly broad responsibilities | Static analysis is not always accurate |

There is no universal threshold such as "more than five objects is a smell" or "setup longer than assertion is wrong". Use metrics to select tests worth inspecting, then examine their goal and object graph.

## 17. Pitfalls When Reducing Setup

### 17.1. Shrinking Setup by Deleting Assertions

If a test struggles to construct `PaymentGateway`, do not delete the assertion checking that it does not double-charge. Use targeted fakes/mocks or move the test to an appropriate integration suite.

### 17.2. Building One Universal Test Builder

A builder with hundreds of options and hidden defaults can become a confusing API. Prefer small per-aggregate builders and named scenario fixtures.

### 17.3. Mocking Everything to Avoid Real Objects

Mocking value objects or pure domain policies forces tests to declare fake behaviors that easily drift from real implementations. Use simple real objects when they have no I/O or hard-to-control side effects.

### 17.4. Using Null Objects Without Business Semantics

A `NoopPaymentGateway` can make tests run, yet if production code accidentally receives it, the system might skip charging. Null objects are only valid when "do nothing" is a legitimate, explicitly configured capability.

### 17.5. Splitting Classes Only to Shorten Constructors

Creating a `DiscountService` that merely forwards to `DiscountPolicy` does not improve design on its own. Every abstraction must have its own contract or reason to change; otherwise, inline it.

### 17.6. Using Fakes That Violate Real Contracts

Fake repositories may not simulate transaction isolation, unique constraints, or query ordering. Use fakes for unit/component tests, while keeping integration tests to verify real adapter behavior.

## 18. A Complete Example: Small Tests and Flow Tests

### 18.1. Unit Test for Discount

~~~ts
describe("calculateDiscountCents", () => {
  it("applies coupon for loyal customers", () => {
    assert.equal(
      calculateDiscountCents({
        subtotalCents: 20_000,
        customerTier: "loyal",
        coupon: {
          code: "LOYAL10",
          percentageOff: 10,
          active: true
        }
      }),
      2_000
    );
  });
});
~~~

This test builds only the required data. It does not check whether the repository queries coupons properly or whether the use case emits events.

### 18.2. Component Test for Use Case

~~~ts
describe("PreviewOrderUseCase", () => {
  it("combines subtotal, discount, tax, and shipping", async () => {
    const repository = new InMemoryQuoteRepository({
      order: buildOrder(),
      customer: { id: "C-1", tier: "loyal" },
      coupon: activeCoupon
    });
    const useCase = new PreviewOrderUseCase(
      repository,
      { taxCents: value => Math.floor(value * 0.1) },
      { shippingCents: () => 2_000 }
    );

    const result = await useCase.execute("ORD-TEST");
    assert.equal(result.totalCents, 11_900);
  });
});
~~~

The component test builds a fake repository and policy stubs because the goal is verifying coordination. If SQL queries must be verified, test the repository adapter separately with database tests.

### 18.3. Integration Test for Persistence

An integration test can spin up a temporary database, migrate the schema, seed an `Order`, and read it via the real repository. Long setup is justified if the test needs to prove:

- Correct entity mapping.
- Transaction rollback.
- Unique constraints.
- Tenant-scoped query filtering.
- Isolation or optimistic concurrency.

Do not replace integration tests with fakes merely to cut setup time; instead, keep an appropriate number of integration tests and increase fast unit/component tests.

## 19. Connecting Testability and Production Design

Testability is not the sole goal of design, yet it is a lens for observing coupling. If a small decision can only be verified by booting the entire application, the decision may sit too deep inside I/O or be tangled with orchestration.

### 19.1. Pure Functions Create Natural Seams

A function free of database, clock, or global state dependencies is easy to test and reuse. Not all logic can be made pure; conditions depending on time or external state require passing explicit dependencies.

### 19.2. Dependency Injection Does Not Automatically Make Code Testable

Injecting ten interfaces into one class is still ten dependencies. DI helps swap implementations, but it does not solve a class carrying too many responsibilities. Split by use case/policy before adding abstractions.

### 19.3. Small Public APIs Make Testing Easier

An API expressing clear business behavior like `calculateDiscount(input)` or `confirmOrder(command)` is typically easier to test than an API requiring callers to mutate many internal fields and then call `save()`. Good APIs reduce the need for tests to manipulate representation.

### 19.4. Do Not Design Production Solely to Satisfy One Unit Test

Do not expose private state, drop invariants, or add optional dependencies just so a test can call something. If behavior cannot be verified through a meaningful API, assess whether production abstractions place responsibilities poorly. Testability is evidence, not a license to break encapsulation.

## 20. Practice Scenarios and Solution Hints

### Exercise 1. One Assertion, Ten Dependencies

A test only verifies a total-calculation function yet must instantiate `CheckoutService` with ten dependencies.

**Hint:** Identify which inputs the calculation needs. If it is pure logic, extract a function/policy and test it directly. Keep separate use case tests for orchestration.

### Exercise 2. Aggregate with Many Invariants

An `Order` requires customer, line items, currency, address, and valid status to construct. State-transition tests must supply full data.

**Hint:** Setup may be justified because invariants are part of the behavior. Use factories or builders that construct valid aggregates; do not drop mandatory fields just to shorten tests.

### Exercise 3. Constructor Change Breaks 40 Tests

A class adds `Logger` to its constructor, forcing dozens of tests to update even though they do not test logging.

**Hint:** Consider a centralized test factory or inject logging via a decorator/adapter depending on the design. First, check whether the class is accumulating multiple responsibilities. Do not make `Logger` optional if logging is a mandatory dependency of production behavior.

### Exercise 4. Mocking Every Domain Object

A test mocks `Order`, `Customer`, `Coupon`, and `TaxPolicy`; each mock must declare numerous getters and methods.

**Hint:** Use real value objects/domain objects when they are simple and have no I/O. Mock/fake at external boundaries; do not mock the entire object graph.

### Exercise 5. Fake Repository Misses Transaction Bug

Component tests use `InMemoryOrderRepository` and all pass, yet production fails to roll back when writing the invoice fails.

**Hint:** Fakes do not prove database transactions. Add integration tests using a real database or equivalent environment to verify rollback and constraints.

### Exercise 6. Builder Hides Important Facts

A remote delivery fee test uses `buildOrder()`, yet the builder defaults `zone = remote`. Readers cannot tell why the fee is high.

**Hint:** Make `zone` explicit in the test or use a named fixture like `orderForRemoteDelivery`. Builders should only default fields that do not affect the goal or have clear domain defaults.

### Exercise 7. Null Object Lets Tests Pass

`PaymentGateway` defaults to `NoopPaymentGateway` in the constructor so tests avoid creating mocks; a production configuration missing the gateway also fails to report an error.

**Hint:** A noop gateway should not be the default for a mandatory payment capability. Validate the composition root and require the gateway; use fakes in tests and fail fast when production configuration is missing.

### Exercise 8. Very Long Integration Test Setup

A test places an order via HTTP, writes to the DB, emits a message, and verifies a fake email provider receives the notification.

**Hint:** This may be a valid integration test. Reduce duplicated setup via shared fixtures/containers, while keeping cross-boundary verification scope. Do not force it into a unit test if the goal is proving the full flow.

### Exercise 9. One Method Needs Many Dependencies

`OrderApplicationService` has 12 dependencies, yet each method uses only 2 or 3 different dependencies.

**Hint:** The class may be merging multiple use cases. Consider splitting use cases by responsibility; avoid stuffing dependencies into a `ServiceLocator` because it hides coupling instead of reducing it.

### Exercise 10. Short Setup Yet Meaningless Test

A test creates an object, calls a method, and only asserts that it does not throw; it verifies neither outputs nor side effects.

**Hint:** Short setup does not prove a good test. Identify observable behavior, and assert the outcomes, errors, and side effects that need protection. Test quality is measured by bug-detection power, not setup line count.

## 21. Test Setup Diagnostic Checklist

Before refactoring, ask:

1. Is this test verifying a policy, a use case, or the entire system?
2. Which objects directly affect the result or side effects?
3. Are there dependencies that exist only because the class constructor is broad?
4. Can the behavior be expressed as a function/value object with smaller inputs?
5. Is the test needlessly going through controllers, DI containers, or databases?
6. Do domain aggregates have invariants that genuinely require large fixtures?
7. Do fakes/stubs match contracts or over-simplify behavior?
8. Are mocks verifying critical interactions or locking implementation details?
9. Do builders clarify important facts or hide them behind defaults?
10. Does an integration test genuinely need a database/network to verify something specific?
11. Are dependencies being made optional or invariants dropped just to make tests easier?
12. After refactoring, are tests easier to read, easier to pinpoint failures in, and still preserving critical assertions?

## 22. Summary

A test that must construct too many objects to invoke a small behavior is a signal worth investigating. It can indicate a test at the wrong layer, a class with too many dependencies, business behavior mixed with I/O, or fixtures lacking clear data construction. However, large setup can also be justified for integration tests or aggregates with complex invariants; do not use object count as a mechanical rule.

Start from the **test goal and minimal data**, extract pure logic when appropriate, narrow constructors by responsibility, use fakes/stubs/mocks according to their roles, and build test data builders with transparent defaults. Reserve integration tests for what only a real environment can prove, such as transactions, schemas, and network communication. Never make dependencies optional, delete assertions, or expose private state merely to shrink setup.

A testable design lets readers see **which inputs produce which decisions**, which dependencies have impact, and at which layer failures are verified. Concise setup has value when it clarifies behavior and lowers coupling; longer setup still has its place when testing a genuine integration flow.
