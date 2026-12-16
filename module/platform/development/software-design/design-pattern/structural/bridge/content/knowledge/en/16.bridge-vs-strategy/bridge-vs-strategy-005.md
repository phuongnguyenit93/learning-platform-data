# Comparing a Java Backend-Decoupling Example with an Algorithm-Swapping Example

## Learning objectives

After this lesson, you can:

- Explain how Bridge separates abstraction and implementation into two independent dimensions of variation.
- Explain how Strategy encapsulates a family of interchangeable algorithms within the same context.
- Read and distinguish two Java examples: controlling devices through a backend and calculating shipping fees using a strategy.
- Recognize similarities in composition, interfaces, and delegation without confusing design intent.
- Choose Bridge, Strategy, or a combination of both based on the actual structure of variation.

## Both patterns use composition but answer two different questions

Bridge and Strategy often have similar code shapes: a class holds a reference to an interface, then delegates work to the injected object. Both can use constructor injection, can swap the held object, and both help reduce coupling to concrete classes.

The difference lies in the design question:

- **Bridge asks:** How do we separate two dimensions of variation—the abstraction used by the client and the implementation performing the work—so each dimension can expand independently?
- **Strategy asks:** How do we encapsulate an interchangeable algorithm or policy so the same context can use different processing approaches?

Bridge typically produces two hierarchies or two groups of types with distinct roles. Strategy typically produces a strategy interface along with multiple concrete algorithms; a Context uses one strategy at a time. Strategy does not automatically introduce a second abstraction dimension.

## Bridge: separating remote types from device types

Consider a device control application. Users can use a basic or advanced remote; the device can be a TV or a Radio. Two dimensions change independently:

- **Abstraction:** the remote type and the features the user invokes.
- **Implementation:** the concrete device and how the device carries out operations.

If a class were created for each pair, we would have `BasicRemoteTV`, `BasicRemoteRadio`, `AdvancedRemoteTV`, and `AdvancedRemoteRadio`. When adding more remote types or devices, the number of combination classes continues to grow.

Bridge introduces a `Device` contract. `RemoteControl` holds a `Device` via composition; subclasses of `RemoteControl` add control features. TV and Radio implement the `Device` contract separately.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +powerOn()
        +powerOff()
        +volumeUp()
    }
    class BasicRemote
    class AdvancedRemote {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +volume()
        +setVolume(level)
    }
    class Television
    class Radio
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device
    Device <|.. Television
    Device <|.. Radio
```

In this structure, adding `VoiceRemote` only extends the Abstraction side. Adding a compatible `Projector` only extends the Implementor side. There is no need to create a separate class for every pair.

## Java example: Bridge decoupling device backends

```java
import java.util.Objects;

// Implementor: common contract for devices.
interface Device {
    void powerOn();
    void powerOff();
    int volume();
    void setVolume(int level);
}

// Concrete Implementor A.
final class Television implements Device {
    private int volume = 20;

    @Override
    public void powerOn() {
        System.out.println("TV on");
    }

    @Override
    public void powerOff() {
        System.out.println("TV off");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        checkVolume(level);
        volume = level;
        System.out.println("TV volume: " + volume);
    }

    private void checkVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be between 0 and 100");
        }
    }
}

// Concrete Implementor B.
final class Radio implements Device {
    private int volume = 15;

    @Override
    public void powerOn() {
        System.out.println("Radio on");
    }

    @Override
    public void powerOff() {
        System.out.println("Radio off");
    }

    @Override
    public int volume() {
        return volume;
    }

    @Override
    public void setVolume(int level) {
        if (level < 0 || level > 100) {
            throw new IllegalArgumentException("Volume must be between 0 and 100");
        }
        volume = level;
        System.out.println("Radio volume: " + volume);
    }
}

// Abstraction: control API holding a reference to the Implementor.
abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = Objects.requireNonNull(device);
    }

    public void powerOn() {
        device.powerOn();
    }

    public void powerOff() {
        device.powerOff();
    }

    public void volumeUp() {
        device.setVolume(Math.min(100, device.volume() + 10));
    }

    protected void setVolume(int level) {
        device.setVolume(level);
    }
}

// Refined Abstraction: control feature variants.
final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) {
        super(device);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) {
        super(device);
    }

    public void mute() {
        setVolume(0);
    }
}

public class BridgeBackendDemo {
    public static void main(String[] args) {
        RemoteControl basicForTv = new BasicRemote(new Television());
        RemoteControl basicForRadio = new BasicRemote(new Radio());
        AdvancedRemote advancedForTv = new AdvancedRemote(new Television());
        AdvancedRemote advancedForRadio = new AdvancedRemote(new Radio());

        basicForTv.powerOn();
        basicForRadio.volumeUp();
        advancedForTv.mute();
        advancedForRadio.powerOn();
    }
}
```

Reading the code by role:

- `RemoteControl` is the Abstraction; `BasicRemote` and `AdvancedRemote` are Refined Abstractions.
- `Device` is the Implementor; `Television` and `Radio` are Concrete Implementors.
- `RemoteControl` contains no `if (device instanceof Television)` branch to handle individual devices separately.
- Each remote type can be paired with each compatible device via the constructor.

The goal here is to keep the two dimensions of variation independent. If a new device adhering to `Device` is added, existing remote classes continue working. If a new remote type is added, devices do not need to change.

## Strategy: swapping algorithms within the same context

Now consider a different problem: a shipping fee calculation service. An order can be priced using economy, express, or pickup-point shipping. These calculation methods are interchangeable algorithms for the same purpose: calculating the shipping fee.

The `ShippingQuoteService` Context needs a fee result. It does not need to know the formula of each policy. The `ShippingCostStrategy` interface declares the algorithm; each Concrete Strategy implements a specific formula.

```mermaid
classDiagram
    class ShippingQuoteService {
        -ShippingCostStrategy strategy
        +quote(weight, distance) BigDecimal
        +changeStrategy(strategy)
    }
    class ShippingCostStrategy {
        <<interface>>
        +calculate(weight, distance) BigDecimal
    }
    class EconomyShipping
    class ExpressShipping
    class PickupShipping
    ShippingQuoteService o--> ShippingCostStrategy
    ShippingCostStrategy <|.. EconomyShipping
    ShippingCostStrategy <|.. ExpressShipping
    ShippingCostStrategy <|.. PickupShipping
```

Here, the three strategies are three ways of performing the same calculation. We can swap the strategy when creating the Context or change it when the order's policy changes. There are no two independent hierarchies like Bridge in this example.

## Java example: Strategy swapping fee calculation algorithms

```java
import java.math.BigDecimal;
import java.util.Objects;

// Strategy: contract for shipping fee calculation algorithms.
interface ShippingCostStrategy {
    BigDecimal calculate(BigDecimal weightKg, BigDecimal distanceKm);
}

// Concrete Strategy A.
final class EconomyShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(BigDecimal weightKg, BigDecimal distanceKm) {
        return weightKg.multiply(new BigDecimal("1200"))
                .add(distanceKm.multiply(new BigDecimal("80")));
    }
}

// Concrete Strategy B.
final class ExpressShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(BigDecimal weightKg, BigDecimal distanceKm) {
        return weightKg.multiply(new BigDecimal("2500"))
                .add(distanceKm.multiply(new BigDecimal("150")))
                .add(new BigDecimal("20000"));
    }
}

// Concrete Strategy C.
final class PickupShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(BigDecimal weightKg, BigDecimal distanceKm) {
        return BigDecimal.ZERO;
    }
}

// Context: uses the injected algorithm without holding specific formulas.
final class ShippingQuoteService {
    private ShippingCostStrategy strategy;

    ShippingQuoteService(ShippingCostStrategy strategy) {
        changeStrategy(strategy);
    }

    public void changeStrategy(ShippingCostStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy);
    }

    public BigDecimal quote(BigDecimal weightKg, BigDecimal distanceKm) {
        if (weightKg == null || distanceKm == null
                || weightKg.signum() < 0 || distanceKm.signum() < 0) {
            throw new IllegalArgumentException(
                    "Weight and distance must be non-negative");
        }
        return strategy.calculate(weightKg, distanceKm);
    }
}

public class StrategyAlgorithmDemo {
    public static void main(String[] args) {
        BigDecimal weight = new BigDecimal("2.5");
        BigDecimal distance = new BigDecimal("12");

        ShippingQuoteService quoteService =
                new ShippingQuoteService(new EconomyShipping());
        System.out.println("Economy: " + quoteService.quote(weight, distance));

        // Same Context, swap algorithm per customer choice.
        quoteService.changeStrategy(new ExpressShipping());
        System.out.println("Express: " + quoteService.quote(weight, distance));

        quoteService.changeStrategy(new PickupShipping());
        System.out.println("Pickup: " + quoteService.quote(weight, distance));
    }
}
```

In this example:

- `ShippingQuoteService` is the Context.
- `ShippingCostStrategy` is the Strategy interface.
- `EconomyShipping`, `ExpressShipping`, and `PickupShipping` are Concrete Strategies.
- Each strategy provides a different algorithm for the same `calculate` operation.

When the customer switches from economy to express shipping, the Context uses a different strategy. The input data and business goal remain calculating the shipping fee; only the selected algorithm changes.

## Comparing Bridge and Strategy

| Criterion | Bridge | Strategy |
|---|---|---|
| Goal | Separate abstraction from implementation so two dimensions of variation evolve independently | Encapsulate interchangeable algorithms or policies |
| Design question | What kinds of abstractions exist and which implementations can each use? | What ways exist to handle the same task? |
| Typical structure | Two groups of types: Abstraction/Refined Abstraction and Implementor/Concrete Implementor | Context, Strategy, and Concrete Strategies |
| Component holding dependency | Abstraction holds Implementor | Context holds Strategy |
| Explicitly separated variation dimensions | Two dimensions | One group of algorithm variants; Context may have no hierarchy |
| Example | Basic/Advanced Remote combined with TV/Radio | Quote service choosing Economy/Express/Pickup |
| Main benefit | Add a variant in one dimension without multiplying classes in the other | Add or swap an algorithm without modifying the Context |

The two patterns do not differ in whether they use interfaces or composition. The distinction is the structure of variation we want to manage. Bridge deliberately creates two independent sides. Strategy focuses on encapsulating swappable algorithms within one context.

## When is Strategy enough, and when is Bridge needed?

**Strategy is usually enough** when an object needs to choose one of several algorithms to perform the same task. For example:

- Choosing a sorting or filtering algorithm.
- Choosing a fee, discount, or tax calculation policy.
- Choosing a data compression or encryption method.
- Choosing a validation rule for a workflow.

In these cases, the Context simply holds a Strategy. There is no need to create a separate abstraction hierarchy solely to swap algorithms.

**Bridge fits** when there are two independent dimensions of variation that need to be modeled explicitly. For example:

- Multiple report types needing to be exported across multiple formats.
- Multiple remote types needing to operate across multiple devices.
- Multiple shape types needing to be drawn by multiple renderers.
- Multiple business abstractions needing to use multiple storage backends.

If only one algorithm dimension changes and there is no second abstraction needing to expand independently, using Bridge can make the design unnecessarily complex.

## Can Bridge and Strategy be combined?

Yes. A system can use Bridge to separate two architectural dimensions while using Strategy inside one side to vary an algorithm.

For example, a reporting application has different report types and multiple storage backends. Bridge separates `Report` from `ReportStore`. Inside `Report`, the application can pick a `FormattingStrategy` to format data according to different rules. The two decisions have separate scopes:

- Bridge determines which report works with which storage backend.
- Strategy determines which algorithm formats the report's data.

Do not use Strategy to replace Bridge if the actual problem is that two class dimensions are coupled together. Conversely, do not create a Bridge just because there are multiple algorithmic strategies. Identify the number of independent variation dimensions and each dimension's reason to change.

## How to choose using diagnostic questions

Answer in order:

1. **Are classes combining two independent groups of change?** If yes, consider Bridge.
2. **Does one piece of code merely need to choose a different algorithm to achieve the same goal?** If yes, consider Strategy.
3. **When adding a variant, do you have to create classes for every combination with the other group?** This is a strong sign that Bridge can help separate the two dimensions.
4. **When swapping an algorithm, can the Context remain unchanged and simply receive a different Strategy?** This is the typical structure of Strategy.
5. **Do both needs exist in the same system?** You can use Bridge at the architectural boundary and Strategy inside one side, provided each pattern addresses a clear responsibility.

| Scenario | Pattern to consider |
|---|---|
| A fee service with multiple formulas | Strategy |
| A RemoteControl with multiple feature tiers and multiple device types | Bridge |
| A renderer needing to choose between two rasterization algorithms while remaining within a Shape/Renderer system | Strategy inside the Concrete Implementor, if the two algorithms are merely processing variants of the same backend |
| Multiple report types and multiple storage backends | Bridge |
| Multiple report types, multiple backends, and multiple formatting policies | Bridge combined with Strategy when formatting policies genuinely need to be swapped |

## Common misconceptions

- **Calling every injected dependency a Bridge:** a Context holding a Strategy via constructor can still simply be Strategy; having two dimensions of variation is the main reason to use Bridge.
- **Treating Strategy as a second abstraction hierarchy:** a Strategy interface usually represents a group of algorithms rather than creating an independent business hierarchy on its own.
- **Using Bridge for a single swappable algorithm:** if you only need to pick a calculation or processing method, Strategy is simpler and more direct.
- **Assuming Bridge cannot swap implementations at runtime:** Bridge can be assembled with another implementation or support controlled replacement; lifecycle and state must be specified separately.
- **Assuming Strategy must always be swapped at runtime:** a strategy can be selected at initialization or changed when needed; hot-swapping is not a mandatory condition of the pattern.
- **Merging two intents into an overly broad interface:** if an interface both describes a backend and contains unrelated algorithms, revisit responsibility boundaries.

## Testing by responsibility

For Bridge, test that:

1. Refined Abstractions call the right Implementor operations.
2. Each Concrete Implementor obeys the same contract and produces accurate results.
3. Supported Abstraction–Implementor pairs work properly when combined.

For Strategy, test that:

1. Each Concrete Strategy yields accurate results for representative and boundary input datasets.
2. Context forwards input to the Strategy and returns the proper result.
3. Swapping the Strategy changes the algorithm used without corrupting the Context's state or shared rules.

In the shipping example, you can test the same weight and distance across all three strategies to verify that results differ by policy. In the remote example, use a fake `Device` to verify `AdvancedRemote.mute()` calls `setVolume(0)` and run separate contract tests for TV and Radio.

## Key takeaways

Bridge separates two dimensions of variation: the Abstraction hierarchy and the Implementor hierarchy, connected via composition. Strategy encapsulates multiple interchangeable algorithms for the same task inside a Context. Both can use interfaces and delegation, but Bridge organizes two independent hierarchies while Strategy focuses on behavior selection. Use Bridge when separating backends from abstractions; use Strategy when swapping algorithms; combine them when the system genuinely has both needs.
