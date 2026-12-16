# Strategy for Separating Interchangeable Algorithms or Policies

In a system, the same business goal can often be achieved through multiple different algorithms or policies. For example, shipping fees may be calculated by distance, by weight, or by customer contract; result sorting may change according to user criteria; discount policies may vary by membership tier or campaign. If all variants are embedded inside a single service using many `if/else` or `switch` branches, adding a new policy can force edits to existing orchestration logic.

The **Strategy pattern** separates each algorithm or policy into a component sharing the same contract so the consuming component can collaborate with a chosen strategy without knowing its implementation details. This organization supports loose coupling when variants are genuinely interchangeable and have independent reasons to change.

Strategy is not a reason to turn every piece of logic into an interface. Split only when there is a meaningful point of variation: multiple ways of performing the same task, a policy chosen by context, or an algorithm that needs to be tested and replaced independently. After this lesson, you can:

- Identify an algorithm or policy causing a service to accumulate too many conditional branches.
- Define a shared contract that strategies can uniformly satisfy.
- Extract algorithms into Strategies and let the Context coordinate via composition.
- Select a strategy based on configuration, data, or business context.
- Evaluate the cost of Strategy and avoid creating abstractions when there is only one stable rule.
- Test individual strategies and the shared contract to ensure substitutability.

## 1. Identifying the Point of Variation

Suppose an e-commerce application needs to calculate shipping fees. Initially, there is only one simple calculation. Later, the business adds standard shipping, express shipping, and free shipping for qualifying orders.

An early implementation often places all policies inside the same service:

```java
final class ShippingService {
    Money calculateFee(Order order, String shippingType) {
        if ("STANDARD".equals(shippingType)) {
            return order.weight().multiply(ratePerKg());
        }
        if ("EXPRESS".equals(shippingType)) {
            return order.weight().multiply(expressRatePerKg())
                .add(expressSurcharge());
        }
        if ("FREE".equals(shippingType)) {
            if (order.total().isGreaterThanOrEqualTo(freeShippingThreshold())) {
                return Money.zero(order.currency());
            }
            return order.weight().multiply(ratePerKg());
        }
        throw new IllegalArgumentException("Unsupported shipping type");
    }
}
```

Whenever a new shipping type is added, the service must be modified and may grow more branches. Selection conditions, fee algorithms, and configuration data are mixed in one place. If policies change frequently or are owned by different teams, this class becomes hard to test and error-prone to extend.

The part to extract is **how the fee is calculated**. The business workflow still needs to know when to calculate the fee and how to use the result, but it does not need to implement every algorithm itself.

## 2. The Idea Behind the Strategy Pattern

The Strategy pattern places algorithms sharing the same purpose into separate implementations adhering to a common contract. The Context uses that contract and receives a strategy from the outside.

```mermaid
classDiagram
    class ShippingService {
        -ShippingFeeStrategy strategy
        +calculateFee(input) Money
    }
    class ShippingFeeStrategy {
        <<interface>>
        +calculate(input) Money
    }
    class StandardShippingStrategy {
        +calculate(input) Money
    }
    class ExpressShippingStrategy {
        +calculate(input) Money
    }
    class FreeShippingStrategy {
        +calculate(input) Money
    }
    ShippingService --> ShippingFeeStrategy
    StandardShippingStrategy ..|> ShippingFeeStrategy
    ExpressShippingStrategy ..|> ShippingFeeStrategy
    FreeShippingStrategy ..|> ShippingFeeStrategy
```

Key roles:

- **Strategy:** the contract describing the common operation every algorithm must provide.
- **Concrete Strategy:** the specific implementation of each algorithm or policy.
- **Context:** the component using the Strategy to complete a business workflow; it does not need to know each algorithm's details.
- **Composition root or policy selector:** where the appropriate Strategy is chosen and supplied based on configuration or context.

The key point is that strategies represent the same business meaning. If two algorithms have completely different inputs, outputs, or guarantees, forcing them into a single shared interface can produce an ambiguous contract.

## 3. Designing the Strategy Contract Around Needs

First, identify the data all fee policies actually need and the result callers need back. Do not put entire entities or algorithm-specific types into the contract unnecessarily.

```java
record ShippingInput(
    Money orderTotal,
    Weight parcelWeight,
    Distance distance,
    CustomerTier customerTier
) {}

interface ShippingFeeStrategy {
    Money calculate(ShippingInput input);
}
```

The contract can specify:

- `input` is non-null and contains valid values according to the business domain.
- The result is a shipping fee in the same currency as the order total.
- The fee is non-negative.
- The strategy does not mutate the input data.
- If data required by a policy is missing, errors are represented according to the agreed contract.

This contract describes what the Context needs. It does not dictate which rate tables, formulas, or data structures a strategy must use.

## 4. Separating Algorithms into Strategies

Each implementation focuses on one policy:

```java
final class StandardShippingStrategy implements ShippingFeeStrategy {
    private final Money ratePerKg;

    StandardShippingStrategy(Money ratePerKg) {
        this.ratePerKg = Objects.requireNonNull(ratePerKg);
    }

    @Override
    public Money calculate(ShippingInput input) {
        return ratePerKg.multiply(input.parcelWeight().inKilograms());
    }
}

final class ExpressShippingStrategy implements ShippingFeeStrategy {
    private final Money ratePerKg;
    private final Money surcharge;

    ExpressShippingStrategy(Money ratePerKg, Money surcharge) {
        this.ratePerKg = Objects.requireNonNull(ratePerKg);
        this.surcharge = Objects.requireNonNull(surcharge);
    }

    @Override
    public Money calculate(ShippingInput input) {
        return ratePerKg.multiply(input.parcelWeight().inKilograms())
            .add(surcharge);
    }
}

final class FreeShippingStrategy implements ShippingFeeStrategy {
    private final Money threshold;
    private final ShippingFeeStrategy fallback;

    FreeShippingStrategy(Money threshold, ShippingFeeStrategy fallback) {
        this.threshold = Objects.requireNonNull(threshold);
        this.fallback = Objects.requireNonNull(fallback);
    }

    @Override
    public Money calculate(ShippingInput input) {
        if (input.orderTotal().isGreaterThanOrEqualTo(threshold)) {
            return Money.zero(input.orderTotal().currency());
        }
        return fallback.calculate(input);
    }
}
```

Each strategy owns its own formula and configuration. `FreeShippingStrategy` can compose another strategy as a fallback when an order has not reached the threshold. This composition allows reusing the base policy without inheritance or duplicating formulas.

In production code, ensure monetary values share matching currencies, round according to published rules, and handle edge cases such as zero weight or out-of-service distances. The example above illustrates structure; concrete business rules must be defined in the module's contract.

## 5. Context Coordinates Without Containing the Algorithm

`ShippingService` receives a Strategy via constructor and uses the contract:

```java
final class ShippingService {
    private final ShippingFeeStrategy strategy;

    ShippingService(ShippingFeeStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy, "strategy");
    }

    Money calculateFee(ShippingInput input) {
        return strategy.calculate(input);
    }
}
```

The Context needs no `if/else` branches for individual calculations. It performs coordination and relies on the `ShippingFeeStrategy` contract. Adding `RegionalShippingStrategy` requires no edits to the Context as long as the new strategy obeys the contract and selection is configured in the proper place.

Do not move all logic into the Strategy and leave the Context as an empty pass-through class with no responsibilities. The Context can still check permissions, decide when to calculate fees, coordinate with the order, and persist results. Only the interchangeable algorithm/policy is extracted.

## 6. Selecting a Strategy by Configuration or Context

There are multiple ways to select a strategy. The simplest is for the composition root to supply a fixed implementation:

```java
ShippingFeeStrategy strategy = new StandardShippingStrategy(ratePerKg);
ShippingService shipping = new ShippingService(strategy);
```

If the policy is selected based on a user request or order, a selector/factory can be used:

```java
final class ShippingStrategySelector {
    private final Map<ShippingType, ShippingFeeStrategy> strategies;

    ShippingStrategySelector(Map<ShippingType, ShippingFeeStrategy> strategies) {
        this.strategies = Map.copyOf(strategies);
    }

    ShippingFeeStrategy select(ShippingType type) {
        ShippingFeeStrategy strategy = strategies.get(type);
        if (strategy == null) {
            throw new UnsupportedShippingTypeException(type);
        }
        return strategy;
    }
}
```

The use case obtains the appropriate Strategy and uses it:

```java
final class CreateShipmentQuote {
    private final ShippingStrategySelector selector;

    CreateShipmentQuote(ShippingStrategySelector selector) {
        this.selector = selector;
    }

    Money quote(ShippingType type, ShippingInput input) {
        return selector.select(type).calculate(input);
    }
}
```

The selector is responsible for mapping policy types to implementations. If the list of strategies changes, selection logic can be updated without mixing individual strategy algorithms together.

For sensitive policies such as access permissions or contract pricing, do not directly trust a client-supplied string to choose a Strategy. Validate the selection against permissions, state, and allowed policies on the server side.

## 7. How Does Strategy Differ from an If/Else Chain?

A conditional chain is not always a problem. If there are only two small, stable cases unlikely to expand, `if/else` can be easier to read. Strategy becomes useful when variants have sufficiently independent logic or may be added/changed separately.

| Criterion | If/else in a Service | Strategy Pattern |
|---|---|---|
| Algorithm location | Concentrated in one method or class | Each variant has its own implementation |
| Extending variants | Usually requires modifying conditional branches | Can add a new Strategy and configure selection |
| Testing | Tests may need to cover many branches in one service | Each Strategy can be tested independently and Context via contract |
| Runtime selection | Conditions live directly in the service | Selector or composition root chooses implementation |
| Structural cost | Fewer classes and abstractions | Additional interface, implementations, and configuration |
| Best fit | Few variants, small and stable logic | Many independent policies, changing frequently or needing substitution |

Do not turn a simple `if` into five classes just to shorten line count in a service. Weigh the number of variants, rate of change, testability, and contract clarity.

## 8. Strategy and Dependency Injection

Strategy describes how to encapsulate interchangeable algorithms; Dependency Injection supplies implementations to the Context. The two techniques are commonly combined:

- Strategy defines the shared contract and its variants.
- DI passes an appropriate variant into the Context.
- The composition root or selector decides which implementation is used.

You can use a DI container to register multiple Strategies by key, or build a map at bootstrap. A framework is not mandatory; manual constructor injection is sufficient when the object graph is simple.

Avoid letting the Context instantiate concrete classes itself or query a global container. Doing so makes the Context aware of concrete implementations, and changing strategies may still force edits to it.

## 9. Strategy and the Open/Closed Principle

Strategy can support the Open/Closed Principle (OCP): a module consuming a contract can be extended with new implementations without modifying stable Context logic. However, OCP does not mean the system never touches existing code.

When adding a new policy, you may still need to:

- Register the new Strategy at the composition root.
- Add a value to an enum or selection configuration if the selection model requires it.
- Update validation or authorization rules allowing use of the new policy.
- Change the contract if the new requirement genuinely alters old semantics.

The goal is to limit modifications to places that do not own the variant. The Context does not need to know the new formula; the selector may need updating to allow selection. If selection is configured via a registry/plugin, registration can happen more independently, though the system must still enforce validity and compatibility.

## 10. When Not to Use Strategy

Strategy can be overengineering if:

- There is only one stable algorithm with no practical reason to substitute it.
- Conditional branches are tiny, with no independent logic or distinct configuration data.
- Variants do not genuinely share a contract; the common interface must take unrelated parameters or return vague results.
- Creating classes and registering strategies makes control flow harder to follow.
- Differences are merely simple configuration values that can be represented as data rather than separate classes.

For example, if there is only a free-shipping threshold that varies by environment, a `freeShippingThreshold` configuration value may suffice. There is no need to create a separate Strategy just to read a number. If the free-shipping policy later gains regional exceptions, multiple conditions, and customer priority rules, extracting a Strategy may become reasonable.

## 11. Managing Strategy State and Lifecycle

Strategies are often a good fit when stateless: each call takes input and returns output without holding per-request state. In that case, a single implementation instance can be safely shared if it is truly thread-safe.

If a Strategy holds state, determine:

- Is that state immutable configuration or mutable per-request data?
- Can one instance be safely shared across multiple threads?
- Who initializes, resets, and disposes resources?
- Is state retained across calls or across different customers?
- When switching Strategies, is current state transferred or reinitialized?

Do not store order-specific data in fields of a singleton Strategy. That can cause concurrent requests to interfere with one another. Pass request data via parameters or use an appropriately scoped instance if state is necessary.

## 12. Shared Contract and Substitutability

Strategies must satisfy the same contract, not merely share a method signature. For `ShippingFeeStrategy`, specify:

- Preconditions: valid input data, defined measurement units and currency.
- Postconditions: returns a non-negative fee in the right currency according to the chosen policy.
- Invariants: does not mutate `ShippingInput` or order state.
- Errors: unsupported shipping zones, missing data, or misconfiguration are explicitly represented.
- Side effects: calculating a quote does not book a shipment or create a transaction if the contract only asks for calculation.

If one Strategy returns a fee in a different currency, mutates the order, or sends a booking request while other Strategies only compute numbers, they no longer share semantics. Separate the capabilities or clarify the contract rather than hiding differences behind one interface.

## 13. Testing Strategies and Contracts

Combine testing across levels:

| Test Type | Goal | Example |
|---|---|---|
| Unit test per Strategy | Verify specific algorithm/policy | Express fee includes weight-based fee and surcharge |
| Contract test | Every Strategy satisfies shared guarantees | Fee is non-negative, currency matches, input is unchanged |
| Context unit test | Context calls the provided Strategy and uses the result properly | `ShippingService` returns the result from the injected strategy |
| Selector test | Policy types map properly and unsupported cases are handled | `EXPRESS` selects `ExpressShippingStrategy` |
| Integration test | Configuration and assembly work as expected | Application context registers all required Strategies |

Example test for a strategy:

```java
@Test
void expressStrategyAddsSurcharge() {
    ShippingFeeStrategy strategy = new ExpressShippingStrategy(
        money("2.00", "USD"),
        money("5.00", "USD")
    );
    ShippingInput input = shippingInput(weight("3.0", "kg"));

    Money fee = strategy.calculate(input);

    assertEquals(money("11.00", "USD"), fee);
}
```

Contract tests can run the same assertion suite against every implementation. Beyond arithmetic results, test boundaries, currencies, missing data, errors, and input immutability. Selector tests verify policy selection; they do not replace algorithm tests.

## 14. Refactoring from Conditionals to Strategy

When a service has many policy branches, refactor step by step:

1. **Document current behavior.** List branches, inputs, outputs, errors, and edge cases.
2. **Identify the varying part.** Pinpoint the algorithm logic that changes independently of orchestration flow.
3. **Define a small contract.** Choose shared parameters and return types matching the semantics callers need.
4. **Extract each implementation.** Move each branch's logic into its corresponding Strategy while preserving existing outcomes.
5. **Inject the Strategy into the Context.** Replace conditional branches with calls through the contract.
6. **Create a selector if needed.** Separate policy selection from algorithm execution.
7. **Test equivalence.** Run identical test cases before and after refactoring to catch unintended behavioral changes.
8. **Evaluate cost.** If class count or indirection increases without isolating change, consider keeping a simpler solution.

Do not change business formulas at the same time you are restructuring. Preserving equivalent outputs first helps distinguish refactoring mistakes from policy changes.

## 15. Another Example: Notification Routing Policies

A system may send notifications via email, SMS, or push notifications. If `NotificationService` puts all sending details inside a switch statement, it depends on the SDKs and configuration of every channel.

You can define `NotificationChannel` with an operation to send a `NotificationMessage`. Adapters `EmailChannel`, `SmsChannel`, and `PushChannel` implement the contract. The Context is responsible for deciding which notification to send and calling the appropriate channel; each adapter handles provider communication.

However, do not force all three channels into one contract if their semantics differ significantly. For example, SMS has length limits and per-segment pricing, push requires device tokens, and email has subjects and HTML bodies. You can use a common business-level message model alongside channel-specific capabilities or adapters for specialized data. A contract must reflect real commonality rather than hiding important differences.

## Key Takeaways

Strategy separates algorithms or policies sharing the same purpose into implementations adhering to a common contract. The Context uses the contract via composition, while the composition root or selector picks the strategy based on configuration or context. This pattern makes it possible to add or swap variants without embedding every branch in one service and supports independent testing. Only use Strategy when there is a genuine point of variation; for small, stable rules or differences that are only a single configuration value, a direct solution can be simpler. Strategies must uphold the same semantics, preconditions, postconditions, and invariants, and state, lifecycle, and implementation selection must be managed explicitly.
