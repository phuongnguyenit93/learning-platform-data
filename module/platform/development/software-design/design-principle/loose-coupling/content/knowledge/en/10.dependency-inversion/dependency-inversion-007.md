# Testing Logic with Behaviorally Representative Substitutes

This lesson belongs to module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, in the chapter **Dependency Inversion**. The module teaches loosely coupled component design to reduce cascading impact when implementations change while keeping collaboration contracts explicit. Learners identify tight coupling, apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson explains how to test application logic using substitute implementations with sufficiently representative behavior, allowing business rules to be verified quickly, deterministically, and independently of real infrastructure.

## 1. Why Do We Need Substitutes When Testing?

A use case often coordinates business logic with databases, external APIs, payment systems, clocks, filesystems, or message brokers. If every unit test required connecting to real infrastructure, testing would be slow, environment-dependent, and hard to reproduce failures in.

Dependency Inversion establishes boundaries through abstractions: application logic depends on the contracts it needs, while concrete adapters implement those contracts. In production, the composition root supplies adapters connected to real infrastructure. In tests, we can supply a substitute implementation suited to the scenario under test.

```mermaid
flowchart TD
    A[Application logic] --> P[Port / interface]
    P --> R[Real adapter]
    P --> F[Fake implementation]
    R --> DB[(Production database)]
    F --> M[(In-memory test data)]
```

Application logic is tested through the same contract in both environments. Tests can control data, time, and dependency outcomes without booting the entire system.

However, a substitute implementation is useful only when it models the exact behaviors the logic under test relies on. An overly simplistic fake can make tests pass while the real adapter behaves differently. Therefore, the goal is not merely making dependencies easy to control, but building dependencies whose behavior accurately represents the contract.

## 2. Separating Logic from Implementation Details via Ports

A port is an abstraction describing a capability application logic requires. It should speak the language of the use case rather than copying the entire API of a library or infrastructure provider.

For example, a quoting service needs product prices, customer discounts, and the current time:

```ts
type Money = {
  amountMinor: number;
  currency: string;
};

interface ProductCatalog {
  unitPrice(sku: string): Promise<Money | undefined>;
}

interface DiscountPolicy {
  discountFor(customerId: string, subtotal: Money): Promise<Money>;
}

interface Clock {
  now(): Date;
}
```

`ProductCatalog` reveals nothing about SQL, ORMs, or catalog service URLs. `DiscountPolicy` expresses the business decision the quoting flow needs. `Clock` lets logic receive the current timestamp through a contract instead of calling `new Date()` directly in many places.

In this example, the `ProductCatalog` contract assumes `unitPrice` returns a valid `Money` snapshot (with a non-negative integer minor-unit amount and a defined currency), returns `undefined` when the SKU does not exist, and prevents callers from mutating the returned object to alter internal adapter state. These semantics must be documented on the port and protected by contract tests.

A production adapter may read the catalog from a database, call a pricing service, or use a cache. In tests, a fake catalog can return data from an in-memory map. Both must obey the semantics of the same interface.

## 3. What Makes Behavior Representative?

A behaviorally representative substitute models the observable properties that logic relies on within the scope of the test. It does not need to reproduce the entire architecture or performance profile of the production system, yet it must preserve relevant contract rules.

Representativeness should be evaluated across these dimensions:

| Behavioral Dimension | Questions to Check | Example |
| --- | --- | --- |
| Normal outcomes | Given valid input, what data does the dependency return? | Existing SKU returns accurate unit price and currency |
| Missing data | How is not-found represented? | Nonexistent product returns `undefined` or defined `NotFound` result |
| Boundary values | Do limits and rounding rules match the contract? | Minimum quantities, currencies, maximum discounts |
| Errors | How are transient errors distinguished from business errors? | Timeouts differ from nonexistent products |
| State | Does the operation mutate state or allow repeat calls? | Does saving the same ID update an existing record or create a new one? |
| Timing and async | When do promises resolve, and what about timeouts or ordering? | `save()` resolves only after persistence is confirmed |
| Consistency | Can callers observe stale data or concurrent updates? | Does read-after-write reflect changes per the contract? |

Not every test needs to simulate every dimension. Pick the behaviors the logic under test depends on, and verify the remaining characteristics in contract tests or integration tests.

## 4. Distinguishing Types of Test Doubles

A test double is an object replacing a real dependency during testing. Common types serve distinct purposes:

| Type | Role | When Appropriate |
| --- | --- | --- |
| Dummy | Object passed in to satisfy parameters but never used | Satisfying function signatures in tests unrelated to that dependency |
| Stub | Returns preconfigured canned responses | Controlling a specific outcome branch, e.g., payment gateway returning `declined` |
| Fake | Working lightweight implementation whose behavior closely matches the real contract | In-memory repository, fake clock, in-memory catalog |
| Mock | Records and verifies expected interactions | Confirming a critical command was sent with the right idempotency key |
| Spy | Wraps or observes calls without necessarily defining all behavior | Counting notifications sent or capturing arguments in a specific test |

Stubs and mocks generally focus on specific responses or interactions for a single test. Fakes can maintain state and enforce simple rules, making them well suited when logic interacts with a stateful dependency.

Terminology across testing libraries varies. What matters is understanding what the test double simulates, which behaviors it omits, and what conclusions the test actually proves.

## 5. Example: Testing a Quoting Service Through Ports

Suppose a quote-generation use case needs to fetch unit prices, compute customer discounts, and set an expiration timestamp. `QuoteService` logic is written against interfaces:

```ts
type QuoteItem = {
  sku: string;
  quantity: number;
};

type QuoteInput = {
  customerId: string;
  items: QuoteItem[];
};

type Quote = {
  subtotal: Money;
  discount: Money;
  total: Money;
  expiresAt: Date;
};

class QuoteService {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly discounts: DiscountPolicy,
    private readonly clock: Clock,
  ) {}

  async quote(input: QuoteInput): Promise<Quote> {
    if (input.items.length === 0) {
      throw new Error("EMPTY_ORDER");
    }

    let currency: string | undefined;
    let subtotalMinor = 0;

    for (const item of input.items) {
      if (!Number.isInteger(item.quantity) || item.quantity <= 0) {
        throw new Error("INVALID_QUANTITY");
      }

      const price = await this.catalog.unitPrice(item.sku);
      if (!price) {
        throw new Error("PRODUCT_NOT_FOUND");
      }

      if (currency !== undefined && currency !== price.currency) {
        throw new Error("MIXED_CURRENCIES");
      }

      currency = price.currency;
      subtotalMinor += price.amountMinor * item.quantity;
    }

    const subtotal: Money = {
      amountMinor: subtotalMinor,
      currency: currency!,
    };
    const discount = await this.discounts.discountFor(input.customerId, subtotal);

    if (
      discount.currency !== subtotal.currency ||
      discount.amountMinor < 0 ||
      discount.amountMinor > subtotal.amountMinor
    ) {
      throw new Error("INVALID_DISCOUNT");
    }

    return {
      subtotal,
      discount,
      total: {
        amountMinor: subtotal.amountMinor - discount.amountMinor,
        currency: subtotal.currency,
      },
      expiresAt: new Date(this.clock.now().getTime() + 15 * 60 * 1000),
    };
  }
}
```

In this example, `QuoteService` owns orchestration logic and validates discount results. It knows neither whether the catalog lives in PostgreSQL nor an external service, nor does it read the system clock directly. Using minor units (`amountMinor`) avoids binary floating-point arithmetic in currency calculations in the example.

## 6. Building Behaviorally Representative Fakes

A fake for `ProductCatalog` can use an in-memory map. It must preserve key semantics: known SKUs return their unit price, unknown SKUs return not-found, and returned objects prevent callers from accidentally mutating the fake's underlying data.

```ts
class FakeProductCatalog implements ProductCatalog {
  private readonly prices: Map<string, Money>;

  constructor(prices: Map<string, Money>) {
    this.prices = new Map(
      [...prices.entries()].map(([sku, price]) => [sku, { ...price }]),
    );
  }

  async unitPrice(sku: string): Promise<Money | undefined> {
    const price = this.prices.get(sku);
    return price ? { ...price } : undefined;
  }
}
```

A fake for `DiscountPolicy` lets tests configure discounts per customer:

```ts
class FakeDiscountPolicy implements DiscountPolicy {
  private readonly discounts: Map<string, Money>;

  constructor(discounts: Map<string, Money> = new Map()) {
    this.discounts = new Map(
      [...discounts.entries()].map(([customerId, discount]) => [customerId, { ...discount }]),
    );
  }

  async discountFor(customerId: string, subtotal: Money): Promise<Money> {
    const discount = this.discounts.get(customerId) ?? {
      amountMinor: 0,
      currency: subtotal.currency,
    };

    return { ...discount };
  }
}
```

A fake clock always returns a fixed timestamp:

```ts
class FixedClock implements Clock {
  constructor(private readonly instant: Date) {}

  now(): Date {
    return new Date(this.instant.getTime());
  }
}
```

Returning a cloned `Date` prevents tests from accidentally mutating the timestamp held by the fake. A fake clock makes time in tests predictable and eliminates reliance on wall-clock execution time.

These fakes are intentionally simple. They simulate the contract slice required for quoting logic rather than pretending to be a full database, pricing engine, or distributed clock.

## 7. Testing Business Outcomes Using Fakes

A test for quoting can configure input data and assert observable outcomes:

```ts
import { strict as assert } from "node:assert";

const catalog = new FakeProductCatalog(new Map([
  ["BOOK", { amountMinor: 1000, currency: "VND" }],
  ["PEN", { amountMinor: 500, currency: "VND" }],
]));

const discounts = new FakeDiscountPolicy(new Map([
  ["customer-42", { amountMinor: 200, currency: "VND" }],
]));

const clock = new FixedClock(new Date("2026-12-11T09:00:00.000Z"));
const service = new QuoteService(catalog, discounts, clock);

const quote = await service.quote({
  customerId: "customer-42",
  items: [
    { sku: "BOOK", quantity: 2 },
    { sku: "PEN", quantity: 1 },
  ],
});

assert.deepEqual(quote.subtotal, { amountMinor: 2500, currency: "VND" });
assert.deepEqual(quote.discount, { amountMinor: 200, currency: "VND" });
assert.deepEqual(quote.total, { amountMinor: 2300, currency: "VND" });
assert.equal(quote.expiresAt.toISOString(), "2026-12-11T09:15:00.000Z");
```

The test verifies business outcomes: subtotal, discount, and expiration time. It does not need to know which SQL query `QuoteService` runs or which server the production clock reads from.

Other cases should be tested separately:

- Empty item lists are rejected.
- Zero, negative, or non-integer quantities are rejected.
- Nonexistent SKUs throw `PRODUCT_NOT_FOUND`.
- Items with mixed currencies are rejected.
- Negative discounts, mismatched currencies, or discounts exceeding the subtotal are rejected.
- Missing customer discounts yield zero discount per the contract.

Each test should set up its required state locally and instantiate fresh fakes to avoid state leaking across tests.

## 8. Fakes Must Model the Contract, Not Every Production Detail

A behaviorally representative fake is not a miniature clone of the production adapter. It only needs to simulate the characteristics consumers are permitted to rely on.

For instance, if `ProductCatalog.unitPrice()` specifies returning `undefined` for missing SKUs, the fake must return `undefined` rather than throwing an arbitrary error. If the production adapter converts timeouts into `CatalogUnavailable`, the fake should support configuring that scenario when application logic handles that error.

A fake repository can use an in-memory `Map`, yet still must preserve relevant semantics:

- `findById` represents not-found identically to the real adapter.
- `save` updates records sharing an ID rather than always appending duplicates if the contract specifies upsert behavior.
- Read results prevent callers from directly mutating internal state if production returns snapshots or detached entities.
- Uniqueness or optimistic versioning rules are simulated if application logic relies on them.
- Promises and errors conform to the asynchronous contract.

If production supports transactions while the fake persists each operation individually, tests may miss bugs when a use case expects multi-update rollback. In that case, run contract/integration tests against the real adapter for transaction semantics, or adjust the port so transaction boundaries are explicitly represented.

## 9. Using Contract Tests to Verify Both Fakes and Real Adapters

A contract test is a suite verifying that an implementation obeys a port's contract. You can run the exact same behavioral suite against both the fake and the production adapter configured in a test environment.

For example, the `ProductCatalog` contract might specify:

1. Seeded SKUs return accurate unit price and currency.
2. Nonexistent SKUs return `undefined`.
3. Mutating returned objects does not alter stored data.
4. Connection errors map to the published error type.

A test suite using a factory to instantiate implementations:

```ts
type CatalogFactory = () => Promise<ProductCatalog>;

async function productCatalogContract(createCatalog: CatalogFactory) {
  // Factory must seed SKU BOOK at 1000 VND before returning the adapter.
  const catalog = await createCatalog();

  const known = await catalog.unitPrice("BOOK");
  assert.deepEqual(known, { amountMinor: 1000, currency: "VND" });

  if (known) {
    known.amountMinor = 1;
    const reread = await catalog.unitPrice("BOOK");
    assert.deepEqual(reread, { amountMinor: 1000, currency: "VND" });
  }

  const missing = await catalog.unitPrice("UNKNOWN");
  assert.equal(missing, undefined);
}
```

Fake tests can build the catalog from a map; production adapter tests can seed a test database and construct the real adapter. Both implementations run through the shared expectations. Specific details like SQL queries, connection pools, or serialization can have dedicated tests at the adapter layer.

Contract tests detect drift between fakes and contracts over time. When a contract changes, the shared test suite forces both fakes and real adapters to be updated deliberately.

## 10. What Can Fakes Not Prove?

In-memory fakes cannot prove properties inherent to real infrastructure. Examples include:

| Production Characteristic | Why a Simple Fake Falls Short | Supplementary Testing |
| --- | --- | --- |
| Transactions and rollbacks | An in-memory `Map` does not replicate database transactions | Integration tests with a test database |
| Isolation and locking | Lacks database-level concurrency control | Concurrency tests against the real adapter |
| SQL, indexes, and query plans | Fakes do not execute SQL statements | Appropriate integration/performance tests |
| Serialization and protocols | Fakes bypass HTTP, brokers, or drivers | Contract tests and adapter integration tests |
| Timeouts, retries, and connection failures | Fakes often resolve instantaneously | Adapter tests with simulated faults or test environments |
| Consistency across instances | An in-process fake does not model distributed state | Multi-client/multi-instance integration tests or specialized infra tests |
| Load limits and latency | Fakes are artificially fast with no real resource contention | Load/performance tests |

Never use unit test results backed by fakes to conclude that database transactions, concurrency, or provider reliability are proven. Every test type supports only a specific scope of conclusions.

## 11. When to Use Stubs, Fakes, or Mocks?

Choose the test double according to the question the test needs to answer:

- Use a **stub** when you need to force a dependency to return a specific answer to exercise one logic branch.
- Use a **fake** when you need multiple operations or consistent stateful behavior, such as an in-memory repository.
- Use a **mock** when an interaction itself is a vital part of the contract and you must verify a command was dispatched properly.
- Use a **spy** when you need to observe a call or its arguments without rewriting the whole dependency.
- Use a **dummy** when a signature demands an object that the test never uses.

Avoid mocking every dependency merely to assert internal method calls. Tests overly focused on call ordering break during refactoring even when business outcomes are unchanged. Prefer asserting observable outcomes and side effects; verify interactions only when the interaction itself carries business significance, such as passing an idempotency key or ensuring a payment call is never issued on invalid input.

## 12. Keeping Tests Deterministic and Isolated

Tests using fakes should produce identical results whether run individually, as a full suite, or in parallel. Guidelines:

1. Create fresh fakes for each test or provide controlled resets.
2. Never share mutable global variables across tests.
3. Use a fake clock instead of real time when verifying expirations, schedules, or business timeouts.
4. Never make real network calls or wait long durations inside unit tests.
5. Control promises, callbacks, and completion order to avoid tests depending on accidental timing.
6. Use clear, meaningful test data instead of bloated, unrelated fixtures.
7. When fakes hold state, define how data is cloned and how mutations are handled.

For logic relying on random numbers, ID generators, or environment settings, create corresponding ports when those values affect tested outcomes. Do not abstract every utility helper; extract only dependencies requiring control or substitution to test behavior.

## 13. Testing Logic and Adapters Across Different Layers

A balanced testing strategy can be layered as follows:

| Layer | Primary Component | Typical Dependencies | Goal |
| --- | --- | --- | --- |
| Unit/domain test | Pure business rules and objects | Direct values or tiny fakes | Verify invariants and logic outcomes |
| Application logic test | Orchestrating use case | Fakes/stubs for ports, fake clock | Verify business flows and error handling |
| Contract test | Port implementation | Fakes and production adapters | Verify implementations preserve shared semantics |
| Adapter integration test | Repository, HTTP client, broker adapter | Real test infra or compatible environment | Verify mapping, protocols, transactions, and errors |
| End-to-end test | Major user or business flow | Integrated components | Verify system collaboration at an overall level |

Unit tests with fakes are fast and focused. Contract tests protect boundaries. Integration tests verify properties that cannot be simulated reliably with fakes. End-to-end tests confirm assembled components work together across critical flows.

Avoid pushing every combination into end-to-end tests. Place tests at the lowest layer capable of proving a behavior, and add higher-layer tests for integration risks.

## 14. Anti-Patterns When Creating Substitutes

**Overly simplistic fakes:** the fake always returns valid data with no not-found cases, errors, or state. Tests fail to cover branches the real adapter can produce.

**Fakes with semantics differing from production:** production returns `undefined` when missing while the fake throws; production upserts by ID while the fake always appends. Tests pass or fail for unrelated discrepancies.

**Rebuilding the entire database inside a fake:** the fake becomes complex, unreliable, and duplicates adapter logic. Simulate only rules the consumer needs; test real database behavior with integration tests.

**Over-mocking:** tests assert numerous internal calls and detailed ordering. Refactoring implementations breaks tests even though contracts and outcomes are unchanged.

**Sharing state across tests in fakes:** execution order alters results, creating flaky tests. Isolate instances and data.

**Skipping tests for production adapters:** unit tests with fakes cannot catch broken SQL mappings, HTTP status handling, serialization, or transactions. Add contract and integration tests.

**Letting fakes drift from contracts:** the interface evolves while fakes are excluded from contract tests. Maintain a shared suite for critical implementations.

**Leaking test flags into production logic:** never add `if (isTest)` branches inside business code. Swap dependencies at the composition root via DI.

## 15. Process for Designing and Using Fakes

When testing logic without real infrastructure, follow this sequence:

1. Identify the business behavior to verify and its observable outcomes.
2. List the dependencies the logic requires, distinguishing use case rules from infrastructure details.
3. Define ports with clear names and semantics; avoid copying SDK APIs unnecessarily.
4. Pick the right test double: stubs for single responses, fakes for state/behavior, mocks for meaningful interactions.
5. Build fakes with deterministic data, handling both normal outcomes and relevant edge cases.
6. Write tests asserting business outcomes, errors, and observable side effects.
7. Run shared contract tests against both fakes and production adapters.
8. Add integration tests for transactions, protocols, concurrency, and infrastructure traits fakes cannot prove.
9. Update fakes and contract tests whenever the contract changes.

In code reviews, ask test authors to state which slice of the contract a fake represents and which parts require real adapter testing. This helps readers understand the boundaries of test evidence.

## 16. Self-Assessment Checklist

Before relying on tests backed by substitutes, verify:

- [ ] Does the logic under test depend on a meaningful port or abstraction?
- [ ] Is the production adapter supplied via the composition root or dependency injection?
- [ ] Is the test double chosen for a clear purpose: dummy, stub, fake, mock, or spy?
- [ ] Does the fake accurately simulate the outcomes, errors, state, and semantics the logic uses?
- [ ] Do tests cover normal outcomes as well as important edge cases?
- [ ] Are time, data, and asynchrony controlled so tests are deterministic?
- [ ] Is fake state isolated between tests?
- [ ] Do tests verify business behavior and outcomes rather than over-specifying internal calls?
- [ ] Are both fakes and real adapters checked against shared contracts where appropriate?
- [ ] Are transactions, concurrency, protocols, serialization, and performance tested at appropriate layers?
- [ ] Are the limitations of fakes documented so conclusions are not extrapolated beyond test scope?

## 17. Conclusion

Substitutes allow fast, independent logic testing when supplied through clear abstractions. Behaviorally representative fakes must faithfully model the outcomes, errors, state, and semantics consumers rely on; they do not need to replicate all production infrastructure. Stubs, mocks, spies, and dummies each serve specific purposes and should be chosen based on the test question.

To preserve reliability, verify both fakes and real adapters with contract tests, and rely on integration tests for traits only real infrastructure can prove. Done well, testing with substitutes protects business logic while keeping components loosely coupled through stable collaboration contracts.
