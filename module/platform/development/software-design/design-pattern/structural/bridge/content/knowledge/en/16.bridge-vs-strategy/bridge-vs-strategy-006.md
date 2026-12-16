# Identifying When a Single Algorithm Dimension Only Needs Strategy

## When is one interface and a group of algorithms enough?

Not every design with composition and an interface needs Bridge. If a system only has **one context** that needs to choose among multiple ways of performing the same task, and those ways are interchangeable algorithms, **Strategy** is usually the right pattern.

For example, a retail application needs to calculate shipping fees. The fee calculation rules can vary based on the customer's choice:

- Standard shipping calculates the fee by zone and weight.
- Express shipping adds a fixed surcharge.
- Free shipping applies when the order meets promotional eligibility.

The `ShippingCostCalculator` Context needs a shipping fee result. It does not need a separate abstraction hierarchy for each order type and a separate implementation hierarchy for each fee calculation method. It only needs a selected algorithm to compute the same result.

That is the hallmark of Strategy: encapsulating each algorithm behind a common interface, then letting the context use a strategy supplied or chosen at runtime.

## Identifying the number of dimensions of variation

List what can change independently in the problem. Do not count the number of interfaces or classes; count the actual dimensions of change in the business domain.

| Sign | One algorithm dimension – Strategy | Two independent dimensions – consider Bridge |
|---|---|---|
| Stable component | One context with a relatively stable purpose. | An abstraction with its own business API. |
| What varies | How a task is performed, e.g., fee calculation algorithm. | Both abstraction variants and the underlying ways to execute them. |
| Relationship between variants | Strategies replace one another at the same extension point. | Multiple variants on both sides can be combined in valid pairings. |
| What the client selects | One strategy for the context. | A concrete abstraction and a compatible implementor. |
| Typical extension | Add a new algorithm without modifying the context. | Add an abstraction type or implementation approach without duplicating combination classes. |

A practical question helps decide: *If I add a new algorithm, do I only need to add a Strategy and configure it for the existing context, or do I also have to extend a family of abstractions with their own API and lifecycle?* If the answer is simply adding an algorithm, Strategy is usually enough.

Bridge can also contain an interface and use composition, yet its goal is keeping two hierarchies able to evolve independently. Strategy focuses on swapping a behavior or algorithm inside one context. The code structure can look identical; the design rationale is what distinguishes the two patterns.

## Java example: choosing a shipping fee calculation algorithm

Suppose every fee calculation method takes the same input data and returns an amount in the same currency. The Strategy contract can be written as follows:

```java
import java.math.BigDecimal;

final class ShippingOrder {
    private final BigDecimal subtotal;
    private final BigDecimal weightKg;
    private final String zone;

    ShippingOrder(BigDecimal subtotal, BigDecimal weightKg, String zone) {
        if (subtotal == null || weightKg == null || zone == null) {
            throw new NullPointerException("Order fields must not be null");
        }
        if (subtotal.signum() < 0 || weightKg.signum() < 0) {
            throw new IllegalArgumentException("Amounts and weight must be non-negative");
        }
        this.subtotal = subtotal;
        this.weightKg = weightKg;
        this.zone = zone;
    }

    BigDecimal subtotal() { return subtotal; }
    BigDecimal weightKg() { return weightKg; }
    String zone() { return zone; }
}

// Strategy: a contract for interchangeable fee calculation algorithms.
interface ShippingCostStrategy {
    BigDecimal calculate(ShippingOrder order);
}

final class StandardShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(ShippingOrder order) {
        BigDecimal base = order.zone().equals("REMOTE")
                ? new BigDecimal("5.00")
                : new BigDecimal("2.00");
        return base.add(order.weightKg().multiply(new BigDecimal("0.50")));
    }
}

final class ExpressShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(ShippingOrder order) {
        BigDecimal base = order.zone().equals("REMOTE")
                ? new BigDecimal("12.00")
                : new BigDecimal("8.00");
        return base.add(order.weightKg().multiply(new BigDecimal("1.20")));
    }
}

final class FreeShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(ShippingOrder order) {
        if (order.subtotal().compareTo(new BigDecimal("500.00")) >= 0) {
            return BigDecimal.ZERO;
        }
        // If ineligible for promotion, apply the standard rate.
        return new StandardShipping().calculate(order);
    }
}

// Context: coordinates a task and delegates the algorithm part.
final class ShippingCostCalculator {
    private final ShippingCostStrategy strategy;

    ShippingCostCalculator(ShippingCostStrategy strategy) {
        if (strategy == null) {
            throw new NullPointerException("strategy");
        }
        this.strategy = strategy;
    }

    BigDecimal calculate(ShippingOrder order) {
        if (order == null) {
            throw new NullPointerException("order");
        }
        return strategy.calculate(order);
    }
}

public class StrategyShippingDemo {
    public static void main(String[] args) {
        ShippingOrder order = new ShippingOrder(
                new BigDecimal("650.00"),
                new BigDecimal("3.5"),
                "CITY");

        ShippingCostCalculator standard =
                new ShippingCostCalculator(new StandardShipping());
        ShippingCostCalculator express =
                new ShippingCostCalculator(new ExpressShipping());
        ShippingCostCalculator free =
                new ShippingCostCalculator(new FreeShipping());

        System.out.println("Standard: " + standard.calculate(order));
        System.out.println("Express: " + express.calculate(order));
        System.out.println("Free: " + free.calculate(order));
    }
}
```

In this example:

- `ShippingCostStrategy` is the Strategy interface.
- `StandardShipping`, `ExpressShipping`, and `FreeShipping` are Concrete Strategies.
- `ShippingCostCalculator` is the Context.
- `ShippingOrder` is the shared input data for the algorithms.

The Context does not need to know detailed formulas. It simply performs high-level input validation and calls `strategy.calculate(order)`. Each algorithm implements its own rules and obeys the same contract: given a valid order, return the shipping fee; `FreeShipping` applies 0 when eligible for promotion and uses the standard rate otherwise.

The numbers are only meant to illustrate structure. In a real application, fee rates, currency, rounding, and promotion eligibility must be defined according to specific business rules.

## Replacing Strategy at runtime

If the user chooses a shipping method at checkout, the application can select the corresponding strategy and pass it to the context. The Context does not need to change when a new strategy is added.

```java
enum ShippingMode {
    STANDARD,
    EXPRESS,
    FREE
}

final class ShippingStrategyFactory {
    private ShippingStrategyFactory() {}

    static ShippingCostStrategy create(ShippingMode mode) {
        switch (mode) {
            case STANDARD:
                return new StandardShipping();
            case EXPRESS:
                return new ExpressShipping();
            case FREE:
                return new FreeShipping();
            default:
                throw new IllegalArgumentException("Unsupported shipping mode: " + mode);
        }
    }
}
```

The factory is where a configuration choice maps to a concrete strategy. If the list of algorithms is loaded via dependency injection or a registry, the factory can be replaced with that mechanism. Either way, `ShippingCostCalculator` still depends only on the Strategy interface.

The strategy can be swapped on the same context if business requirements allow:

```java
final class ConfigurableShippingCalculator {
    private ShippingCostStrategy strategy;

    ConfigurableShippingCalculator(ShippingCostStrategy initialStrategy) {
        setStrategy(initialStrategy);
    }

    void setStrategy(ShippingCostStrategy strategy) {
        if (strategy == null) {
            throw new NullPointerException("strategy");
        }
        this.strategy = strategy;
    }

    BigDecimal calculate(ShippingOrder order) {
        if (order == null) {
            throw new NullPointerException("order");
        }
        return strategy.calculate(order);
    }
}
```

Changing the strategy at runtime is useful when the user can switch shipping methods before confirming an order. If a context is shared across multiple threads, define a synchronization policy and avoid swapping the strategy mid-way through a calculation that requires consistency.

## When is Strategy enough?

The following signs indicate that a single algorithm dimension may only need Strategy:

1. **One stable task, many ways to do it:** the context always needs to calculate a fee, sort, compress, authenticate, or route; what changes is the algorithm.
2. **Options share the same contract:** every algorithm accepts data with the same semantics and returns a result with the same semantics.
3. **Algorithms are interchangeable:** the client can pick a strategy without changing the context's structure or business API.
4. **No second abstraction family to manage:** there is no need to create multiple context types with separate APIs and lifecycles, each needing to combine with multiple implementation families.
5. **Adding an algorithm does not explode combination classes:** you only need to add a Concrete Strategy and register or configure it.

Other typical examples include list sorting strategies, data compression methods, credential authentication methods, tax calculation rules, or delivery route selection. If the options are simply alternative algorithms for one task, Strategy usually expresses the intent more clearly than Bridge.

## When does the problem have two dimensions and warrant considering Bridge?

Modify the example: besides fee calculation, the system also has multiple delivery workflow types with distinct business APIs:

- `DomesticDelivery` manages postal codes, domestic zones, and delivery confirmation.
- `InternationalDelivery` manages countries, customs declarations, and shipping documents.
- Each workflow can use multiple routing methods or carriers: `EconomyCarrier`, `PriorityCarrier`, `GreenCarrier`.

Here, both the delivery workflow type and the shipping execution approach have their own variants. If they need to evolve independently and combine in multiple pairings, Bridge may be appropriate: the delivery abstraction holds a reference to a carrier implementor through an interface. `DomesticDelivery` and `InternationalDelivery` extend the abstraction; `EconomyCarrier`, `PriorityCarrier`, and `GreenCarrier` implement the implementor.

Strategy can still be used inside Bridge for an algorithmic decision point. The two patterns are not mutually exclusive. However, if there is only a single `ShippingCostCalculator` choosing between `StandardShipping`, `ExpressShipping`, and `FreeShipping`, adding an abstraction hierarchy and an implementation hierarchy increases complexity without addressing an extra dimension of change.

| Question | If only Strategy | If Bridge is needed |
|---|---|---|
| How many business contexts need modeling? | One context or one stable API. | Multiple abstraction variants with distinct responsibilities. |
| What part varies? | The algorithm selected by the context. | Abstraction and implementation mechanism vary independently. |
| Wiring | Context holds one Strategy. | Abstraction holds one Implementor; both sides can expand separately. |
| Adding a variant | Add a Concrete Strategy. | Add a Refined Abstraction or Concrete Implementor on the corresponding side. |
| Risk of using Bridge prematurely | Unnecessary classes and interfaces. | Not applicable if there is no second dimension of variation. |

## Strategy can be part of Bridge

A Bridge can delegate to an Implementor, and that Implementor can use an algorithm selected from a Strategy family. For example, `Report` is the Abstraction; `ReportRenderer` is the Implementor; `HtmlRenderer` is a Concrete Implementor. Inside `HtmlRenderer`, `TableLayoutStrategy` can be used to pick how tables are laid out.

```mermaid
classDiagram
    class Report {
        -ReportRenderer renderer
        +render()
    }
    class ReportRenderer {
        <<interface>>
        +render(data)
    }
    class HtmlRenderer {
        -TableLayoutStrategy layout
        +render(data)
    }
    class PdfRenderer
    class TableLayoutStrategy {
        <<interface>>
        +layout(rows)
    }
    class CompactLayout
    class AccessibleLayout

    Report --> ReportRenderer : Bridge
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. PdfRenderer
    HtmlRenderer --> TableLayoutStrategy : Strategy
    TableLayoutStrategy <|.. CompactLayout
    TableLayoutStrategy <|.. AccessibleLayout
```

Bridge answers the question: *which backend family renders the report?* Strategy inside `HtmlRenderer` answers the question: *which algorithm lays out tables in HTML?* The two decisions sit at different levels.

## Common design mistakes

- **Using Bridge for a single algorithmic variation point:** creating extra abstraction and implementor structures when only one context and one Strategy are needed.
- **Calling Strategy a Bridge just because it uses composition:** composition is a technique; intent and the number of variation dimensions determine the pattern.
- **Making Strategy depend on a concrete context:** the algorithm becomes hard to reuse and is no longer an independent interchangeable choice.
- **Strategies having different contracts:** the context has to check concrete types or cast, breaking substitutability.
- **Stuffing every branch into one large Strategy:** a class with many mode-based `if` statements may indicate the algorithms have not been separated.
- **Selecting Strategy with scattered conditionals:** selection rules should be centralized in configuration, a factory, or a clear coordinator.
- **Creating Bridge just in case for the future:** if there is not yet a second abstraction dimension and no practical reason to decouple, extra structure can make code harder to understand.

## Decision workflow

1. Describe the task the client needs to perform in one sentence.
2. List the alternative algorithms for that task.
3. Verify whether all algorithms can follow the same interface and semantics.
4. Determine whether there is another dimension of variation with its own business API and lifecycle.
5. If there is only one algorithm dimension, create a minimal Strategy and Context.
6. If there are two independent dimensions, evaluate Bridge; if both patterns solve two different decisions, combine them.
7. Write tests confirming that Context uses the right Strategy and that strategies can be swapped without changing the client's contract.

## Key takeaways

When a context simply needs to select among multiple algorithms performing the same task, Strategy is usually enough: encapsulate each algorithm behind an interface and delegate from the context. Bridge fits when there is an additional abstraction dimension that needs to evolve independently from a family of implementations. Do not decide based on the number of interfaces or whether the code uses composition; look at the real dimensions of change and why they need to be separated.
