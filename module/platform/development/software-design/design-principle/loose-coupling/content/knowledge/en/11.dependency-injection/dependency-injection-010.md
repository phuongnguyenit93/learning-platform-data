# Injecting Functions, Strategies, or Data Sources for Small Variation Points

Not every variation point in software needs a large interface or a plugin system. Sometimes a component only needs to swap how a fee is calculated, choose a sorting rule, read a rule set, or fetch configuration data. Hardcoding that choice inside the class can force modifying and re-testing core logic on every change. Creating too many classes and abstractions also makes code harder to read.

A balanced approach is **injecting dependencies right at the variation point**. For a small behavior, a function can be injected. For a structured group of behaviors or algorithm, a strategy object can be injected. When what changes is data or the source supplying data, a data source can be injected through an appropriate contract.

All three approaches apply Dependency Injection: the consuming component declares what it needs, and the outside provides the concrete choice. The difference lies in the nature of the variation point. Choosing the right form keeps contracts small, limits coupling, and avoids building abstractions larger than needed.

## 1. Identify the variation point before choosing an injection form

A **variation point** is a spot where behavior, an algorithm, a policy, or data may vary across environments, customers, requests, or points in time.

Examples in a retail application:

- Delivery fees are calculated by distance or by zone.
- Discount levels depend on membership tier.
- Featured product lists come from configuration or an admin service.
- Search result sorting varies by screen.
- The system clock is replaced by a fake clock in tests.

Before injecting a dependency, ask:

1. What can change?
2. Who owns that rule or data?
3. Does the consuming component need one action, a group of behaviors, or only to read data?
4. Does the variation happen at application startup, per request, or at runtime?
5. Which guarantees must the consumer know to use the dependency safely?

The answers dictate the shape of the contract. If only a single calculation is needed, a function usually suffices. If a multi-step algorithm with its own state is needed, a strategy may fit. If reading data from a replaceable source is needed, a data source or repository may fit better.

Do not start with the question "should I create an interface?" Start with the consumer's needs and the boundary of what can vary.

## 2. Injecting a function for a small behavior

When the variation point is just a calculation or simple decision, a function can be passed directly. The function acts as a dependency: the consumer invokes it without knowing how the function was created or implemented.

For example, an invoicing service needs to calculate delivery fees:

~~~ts
type DeliveryInput = {
  distanceKm: number;
  orderTotalMinor: number;
};

type DeliveryFeeCalculator = (
  input: DeliveryInput
) => number;

class CheckoutService {
  constructor(
    private readonly calculateDeliveryFee: DeliveryFeeCalculator
  ) {}

  calculateTotal(
    itemsTotalMinor: number,
    delivery: DeliveryInput
  ): number {
    return itemsTotalMinor + this.calculateDeliveryFee(delivery);
  }
}
~~~

A default fee policy can be supplied:

~~~ts
const standardDeliveryFee: DeliveryFeeCalculator = input => {
  if (input.orderTotalMinor >= 500_000) {
    return 0;
  }

  if (input.distanceKm <= 5) {
    return 20_000;
  }

  return 20_000 + Math.ceil(input.distanceKm - 5) * 3_000;
};

const checkout = new CheckoutService(standardDeliveryFee);
~~~

When a regional free-delivery campaign runs, a different function can be provided:

~~~ts
const campaignDeliveryFee: DeliveryFeeCalculator = input => {
  if (input.distanceKm <= 10) {
    return 0;
  }

  return Math.ceil(input.distanceKm - 10) * 4_000;
};

const campaignCheckout = new CheckoutService(campaignDeliveryFee);
~~~

`CheckoutService` does not have to change. It simply invokes the supplied function. The variation point is isolated inside the fee-calculation dependency.

### When is function injection appropriate?

Function injection usually fits when:

- Only a single action or calculation needs to be swapped.
- The behavior does not need to maintain its own state across calls.
- Inputs and outputs can be described with simple types.
- The consumer does not need to invoke multiple related operations on the same dependency.
- A pure function or callback is sufficient to express the commitment.

Other examples include comparators used in sorting, single-value transformers, expiration rules, or ID generator functions.

A small function can be easier to read than a single-method interface. However, if the function needs extensive configuration, lifecycle management, or multiple collaborating operations, a single function type may no longer express the full contract.

## 3. Injecting a strategy for a group of related behaviors

When a variation point involves multiple operations or a structured algorithm, the **Strategy pattern** can be used. The consumer depends on a strategy contract; each implementation provides a replaceable way of performing it.

For example, a shipping quote system has multiple calculation methods:

~~~ts
type Shipment = {
  weightKg: number;
  distanceKm: number;
  destinationZone: string;
};

type ShippingQuote = {
  feeMinor: number;
  estimatedDays: number;
};

interface ShippingStrategy {
  quote(shipment: Shipment): ShippingQuote;
}
~~~

A standard shipping strategy:

~~~ts
class StandardShippingStrategy implements ShippingStrategy {
  quote(shipment: Shipment): ShippingQuote {
    const zoneSurcharge =
      shipment.destinationZone === "remote" ? 30_000 : 0;

    return {
      feeMinor:
        25_000 +
        Math.ceil(shipment.weightKg) * 5_000 +
        Math.ceil(shipment.distanceKm / 10) * 2_000 +
        zoneSurcharge,
      estimatedDays: 3
    };
  }
}
~~~

An express shipping strategy:

~~~ts
class ExpressShippingStrategy implements ShippingStrategy {
  quote(shipment: Shipment): ShippingQuote {
    return {
      feeMinor:
        60_000 +
        Math.ceil(shipment.weightKg) * 8_000,
      estimatedDays: 1
    };
  }
}
~~~

The service using the strategy:

~~~ts
class ShippingService {
  constructor(
    private readonly strategy: ShippingStrategy
  ) {}

  quote(shipment: Shipment): ShippingQuote {
    return this.strategy.quote(shipment);
  }
}
~~~

The wiring point selects the appropriate strategy:

~~~ts
const shipping = new ShippingService(
  new ExpressShippingStrategy()
);
~~~

`ShippingService` does not have to know the formula of each strategy. If the algorithm needs to change, another implementation can be supplied as long as it preserves the `ShippingStrategy` contract.

### When does a strategy fit better than a function?

A strategy is useful when:

- Multiple implementations share the same goal with different execution logic.
- The behavior has multiple steps or coordinates related rules.
- Individual algorithms need their own configuration or dependencies.
- You want to test each algorithm independently.
- Multiple options need to be extensible without adding conditional branches to the consumer.

If there is only a small calculation, creating multiple strategy classes can introduce unnecessary concepts. You can start with function injection and evolve to a Strategy when the behavior grows into a structured unit.

## 4. Injecting a data source when what varies is data

Not every variation point is an algorithm. Sometimes consumer logic is stable, while the data it uses varies by environment, customer, or time.

For example, a featured products display service needs a list of product IDs. This list might come from a config file, database, remote configuration, or an admin API.

A read-only contract can be defined:

~~~ts
type FeaturedProducts = Readonly<{
  productIds: readonly string[];
  validUntil: string;
}>;

interface FeaturedProductSource {
  getCurrent(): Promise<FeaturedProducts>;
}

class FeaturedProductService {
  constructor(
    private readonly source: FeaturedProductSource
  ) {}

  async getFeaturedProductIds(): Promise<readonly string[]> {
    const data = await this.source.getCurrent();
    return data.productIds;
  }
}
~~~

An implementation reading data from static config:

~~~ts
class StaticFeaturedProductSource implements FeaturedProductSource {
  async getCurrent(): Promise<FeaturedProducts> {
    return {
      productIds: ["P-100", "P-205"],
      validUntil: "2026-12-31T23:59:59Z"
    };
  }
}
~~~

Another implementation can read from an API:

~~~ts
class ApiFeaturedProductSource implements FeaturedProductSource {
  constructor(private readonly client: FeaturedConfigClient) {}

  async getCurrent(): Promise<FeaturedProducts> {
    const response = await this.client.fetchFeaturedProducts();

    return {
      productIds: response.items.map(item => item.productId),
      validUntil: response.expiresAt
    };
  }
}
~~~

`FeaturedProductService` does not need to know whether data comes from a file or an API. It relies solely on the contract providing the product list and validity window.

### What to specify in a data source contract

A data source needs more than just a `get` method. Specify the guarantees the consumer needs to know:

- Can data be absent, or is there always a default value?
- Is the result a snapshot at call time, or can it change after being returned?
- Does the data have an expiration or version?
- Can the source return stale data when the external system is unavailable?
- How are read errors represented and can they be retried?
- Is data validated before being returned to the consumer?
- Who is responsible for caching, refreshing, and cache invalidation?

If the consumer must decide based on the latest configuration, caching can alter semantics. If only a consistent snapshot within a request is needed, caching or startup-loaded data may fit. Those differences must be reflected in the contract.

## 5. Comparing the three injection forms

| Form | What does the consumer need? | Common contract | Examples |
|---|---|---|---|
| Function | A small action or calculation | Function type | Fee calculation, comparator, condition check |
| Strategy | A structured or multi-step way of executing | Interface or protocol | Policy-based pricing, shipping, classification |
| Data source | A meaningful dataset or snapshot | Query interface, repository, or data source | Configuration, featured list, exchange rates, catalog |

A quick rule of thumb:

- If the dependency can be expressed naturally as "perform this calculation," consider injecting a function.
- If the dependency can be expressed as "apply one processing approach among strategies," consider Strategy.
- If the dependency can be expressed as "supply data according to this contract," consider a data source.

These are selection guidelines, not rigid rules. A data source can be represented as a function if only a simple query is needed. A strategy can be represented as an object literal instead of a class. The form should follow actual complexity and how the consumer uses it.

## 6. Choosing the smallest abstraction that meets the need

A small variation point does not need a heavyweight generic interface just for formality. For example, if a service only needs a function determining the next business day, function injection can suffice:

~~~ts
type NextBusinessDay = (date: Date) => Date;

class ReminderService {
  constructor(
    private readonly nextBusinessDay: NextBusinessDay
  ) {}

  scheduleFrom(date: Date): Date {
    return this.nextBusinessDay(date);
  }
}
~~~

If business-day rules need holiday calendars, time zones, countries, and multiple checks, a structured abstraction may fit better:

~~~ts
interface BusinessCalendar {
  isBusinessDay(date: Date): boolean;
  nextBusinessDay(date: Date): Date;
}
~~~

Do not choose an abstraction solely by line count. Consider how many concepts the consumer must understand, how many commitments must be upheld, and future changeability.

A good abstraction can be small yet clear. An overly general abstraction can create awkward APIs, many optional parameters, or unrelated methods. Prefer contracts focused on a specific need.

## 7. Combining functions, strategies, and data sources

A single use case can have several different variation points. There is no need to force all of them into one kind of dependency.

For example, an order quoting service needs:
- A discount calculation strategy.
- A money rounding function.
- An exchange rate data source.

~~~ts
type DiscountPolicy = {
  calculateDiscount(itemsTotalMinor: number): number;
};

type MoneyRounder = (amount: number) => number;

type ExchangeRates = Readonly<{
  baseCurrency: string;
  rates: Readonly<Record<string, number>>;
  observedAt: string;
}>;

interface ExchangeRateSource {
  getLatest(): Promise<ExchangeRates>;
}

class QuoteService {
  constructor(
    private readonly discount: DiscountPolicy,
    private readonly roundMoney: MoneyRounder,
    private readonly exchangeRates: ExchangeRateSource
  ) {}

  async quote(itemsTotalMinor: number, targetCurrency: string) {
    const discountMinor =
      this.discount.calculateDiscount(itemsTotalMinor);

    const discounted = itemsTotalMinor - discountMinor;
    const rates = await this.exchangeRates.getLatest();

    const rate = rates.rates[targetCurrency];
    if (rate === undefined) {
      throw new Error("Unsupported currency");
    }

    return this.roundMoney(discounted * rate);
  }
}
~~~

Each dependency represents a distinct variation point. `QuoteService` coordinates their use; it does not decide discount policy, rounding rules, or how exchange rates are loaded itself.

In a real system, clarify the units of `itemsTotalMinor`, when exchange rates apply, how conversion between minor currency units works, and how expired rate data is handled. The example illustrates dependency boundaries; financial rules must be defined and tested against specific business requirements.

## 8. Injecting by configuration or per request?

A dependency can be chosen at startup or per request. The two cases have different wiring patterns.

### Selecting at startup

Appropriate when the implementation depends on environment or deployment configuration:

~~~ts
const feeCalculator =
  config.deliveryMode === "campaign"
    ? campaignDeliveryFee
    : standardDeliveryFee;

const checkout = new CheckoutService(feeCalculator);
~~~

The application picks one policy at startup. All requests use the same implementation until the application is reconfigured or redeployed.

### Selecting per request

Appropriate when the user or business context is allowed to pick a valid method:

~~~ts
class ShippingStrategyRegistry {
  constructor(
    private readonly strategies: Readonly<
      Record<string, ShippingStrategy>
    >
  ) {}

  get(method: string): ShippingStrategy {
    const strategy = this.strategies[method];

    if (!strategy) {
      throw new Error("Unsupported shipping method");
    }

    return strategy;
  }
}
~~~

The application layer validates the requested method, then selects the strategy from the registry. Never allow arbitrary input data to instantiate an arbitrary class or module. The list of allowed implementations must be registered and controlled at the assembly point.

When selecting per request, consider access permissions, tenants, usage limits, and whether the implementation holds state across requests. An unsafe shared mutable strategy can cause data from one request to affect another.

## 9. Default values and handling missing dependencies

Some variation points have a default option. Defaults can be configured at the composition root:

~~~ts
const calculator =
  config.deliveryMode === "campaign"
    ? campaignDeliveryFee
    : standardDeliveryFee;

const checkout = new CheckoutService(calculator);
~~~

If the consumer is permitted to run with an explicit default, that default can live in the factory or assembly point. That keeps default policy managed in one place.

Distinguish:
- **Missing configuration:** should the application use a default, refuse to start, or report an error?
- **Data source temporarily unavailable:** can the latest snapshot be used, or must the operation halt?
- **No matching strategy:** can a fallback option be used, or is this an input error?
- **Function not provided:** is the dependency optional or required?

Do not silently fall back to a default behavior when it could alter business outcomes or introduce risk. If a dependency is required, the constructor or factory should guarantee it is always validly supplied.

## 10. Testing each kind of dependency

One benefit of injecting right at the variation point is testing the consumer without initializing every real implementation.

### Testing functions

A deterministic function can be passed to verify how the consumer uses its output:

~~~ts
it("uses the injected delivery fee", () => {
  const fixedFee: DeliveryFeeCalculator = () => 15_000;
  const checkout = new CheckoutService(fixedFee);

  const total = checkout.calculateTotal(100_000, {
    distanceKm: 20,
    orderTotalMinor: 100_000
  });

  expect(total).toBe(115_000);
});
~~~

This test focuses on how `CheckoutService` combines the fee result with the order total. The formula of each policy needs its own tests.

### Testing strategies

Each strategy can be tested independently with representative inputs and edge cases. Then verify that the consumer uses the contract properly:

~~~ts
const fixedStrategy: ShippingStrategy = {
  quote: () => ({
    feeMinor: 12_000,
    estimatedDays: 2
  })
};

const shipping = new ShippingService(fixedStrategy);
~~~

Consumer tests do not need to know internal algorithms. Separate tests for `StandardShippingStrategy` and `ExpressShippingStrategy` verify each implementation honors published rules.

### Testing data sources

A fake data source can be provided to test the consumer with stable data:

~~~ts
const fakeSource: FeaturedProductSource = {
  async getCurrent() {
    return {
      productIds: ["P-1", "P-2"],
      validUntil: "2026-12-31T23:59:59Z"
    };
  }
};
~~~

Beyond consumer tests, real data source implementations must be tested for schema, network errors, timeouts, caching, and expired data. A fake source does not prove the external API returns valid data.

## 11. Managing errors, state, and determinism

Functions, strategies, and data sources can have different characteristics:

- Pure functions are usually predictable; functions accessing time, randomness, or external state may be impure.
- Strategies may hold configuration or state; clarify whether instances can be shared across requests.
- Data sources typically involve I/O, latency, and errors; specify timeouts, retries, caching, and consistency.

Consumers need to know what belongs to the contract. For example, if a function can throw errors, a TypeScript function type does not document the error list itself. If a data source can return stale snapshots, the contract should carry a timestamp or version. If a strategy needs configuration, that configuration should be immutable within its usage scope or have safe update rules.

For operations with side effects, avoid arbitrary retries. A function that sends emails or charges money is not like a summation function. If a call may be executed multiple times, define idempotency, request IDs, or appropriate deduplication mechanisms.

## 12. Avoiding overengineering at small variation points

Dependency injection can be overused if every tiny calculation is wrapped in interfaces, factories, and containers. Recognize the cost a new abstraction introduces.

An abstraction may be unnecessary if:
- There is only one simple, stable behavior with no need for substitution.
- A pure function fully expresses the requirement.
- There is no boundary to protect or the dependency produces no side effects.
- Adding new classes forces readers to navigate multiple files just to understand one calculation.

Conversely, an abstraction adds value when:
- Behavior varies by policy or environment.
- Data sources can be swapped or need fakes in tests.
- I/O needs to be separated from business logic.
- Multiple implementations must honor the same contract.
- Lifecycle, state, or access control needs to be managed.

You can start with a small function or object literal. When needs grow, evolve to a Strategy or data source interface without changing the consumer's responsibilities if the initial contract already expressed the need accurately.

## 13. Process for selecting and injecting at variation points

When a component has a behavior or data source likely to vary, follow this sequence:

1. **Identify the variation point:** describe what can vary and why it changes.
2. **Find the consumer:** identify which component needs that behavior or data.
3. **Choose the smallest form:** function for a small action, Strategy for a group of behaviors, data source for data.
4. **Design the contract from consumer needs:** name and type data in the consumer's language; specify outcomes and errors.
5. **Determine selection timing:** select at startup, per request, or within a controlled business context.
6. **Wire from the outside:** construct the implementation and pass it via constructor, parameter, or factory.
7. **Specify lifecycle and state:** determine whether instances can be shared or need isolation; define who refreshes or releases resources.
8. **Test consumer and provider:** use fakes to test the consumer, and test implementations and contracts separately.
9. **Monitor complexity:** if the abstraction no longer reflects needs or adds needless layers, simplify it.

## 14. Review checklist

- [ ] Are the variation point and its reason for change clearly identified?
- [ ] Does the consumer actually need a function, a group of behaviors, or data?
- [ ] Is the contract small and accurately expressing the need?
- [ ] Does it avoid leaking implementation data types or details?
- [ ] Is the implementation selected at the appropriate wiring point?
- [ ] Does selection happen by config or per request, and is it controlled?
- [ ] Do defaults, errors, timeouts, and stale data have clear semantics?
- [ ] Does the dependency hold state, and is it safe to share across requests?
- [ ] Can the consumer be tested with fakes without spinning up real infrastructure?
- [ ] Are there separate tests for each function, strategy, or data source?
- [ ] Does the abstraction solve a real need rather than just adding a forwarding layer?

## Conclusion

Injecting functions, strategies, or data sources are three ways to supply dependencies right at variation points. Functions fit small behaviors; Strategies fit replaceable algorithms or groups of behaviors; data sources fit when consumers need data from varying origins. All three should be designed around consumer needs, wired externally, and carry clear commitments on outcomes, errors, state, and lifecycles. Choosing the smallest abstraction that satisfies the need allows swapping a policy or data source without pulling core logic into implementation details, while keeping code readable and easy to test.
