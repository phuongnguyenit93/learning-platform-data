# Contrasting the Abstraction and Implementor Roles with Context and Strategy

Both Bridge and Strategy commonly use composition: an object holds a reference to an interface and delegates work to the connected object. Because their structures look similar at first glance, the two patterns are easily confused when reading Java code. The distinction lies in the design intent and the number of variation dimensions the design aims to separate.

In **Bridge**, `Abstraction` and `Implementor` are two roles belonging to two hierarchies that can evolve independently. The Abstraction provides a high-level API; the Implementor defines the primitive operations that the API requires. In **Strategy**, `Context` uses a `Strategy` to vary the algorithm or policy that carries out a task. Strategy focuses on a family of interchangeable algorithms.

Therefore, while we can see the similarity in delegation mechanics, `Abstraction` should not be treated as just another name for `Context`, nor `Implementor` as another name for `Strategy`. Identify the pattern by the design problem the classes solve.

## 1. The commonality: composition and delegation

Both patterns typically feature an object holding a reference to an interface:

- Abstraction holds an Implementor and invokes its operations.
- Context holds a Strategy and invokes the selected algorithm.

The client can supply a concrete implementation when constructing the object. As a result, the class using the interface does not need to depend directly on individual concrete classes.

This is a structural similarity. An interface field and a delegation call are not enough to conclude whether the code uses Bridge or Strategy. You need to examine what the interface represents, which variants are being separated, and how independently they can evolve.

## 2. Roles in Bridge

Bridge separates two dimensions of change:

| Role | Responsibility |
|---|---|
| **Abstraction** | Provides the high-level API used by clients; holds a reference to Implementor and coordinates operations |
| **RefinedAbstraction** | Extends or specializes the high-level API of Abstraction |
| **Implementor** | Declares the contract for the primitive operations that Abstraction needs |
| **ConcreteImplementor** | Implements the primitive operations for a specific device, platform, or technology |

Relationship diagram:

~~~mermaid
classDiagram
    class Abstraction {
        -Implementor implementor
        +operation()
    }
    class RefinedAbstraction
    class Implementor {
        <<interface>>
        +operationImpl()
    }
    class ConcreteImplementorA
    class ConcreteImplementorB
    Abstraction *--> Implementor : composition
    RefinedAbstraction --|> Abstraction
    ConcreteImplementorA ..|> Implementor
    ConcreteImplementorB ..|> Implementor
~~~

The two hierarchies have separate reasons to exist:

- The Abstraction side changes when the high-level API or functional variants change.
- The Implementor side changes when there is a new device, platform, or underlying implementation approach.

The client can combine a RefinedAbstraction with any ConcreteImplementor compatible with the contract. That two-dimensional composability is what Bridge is meant to protect.

## 3. Roles in Strategy

Strategy encapsulates a family of algorithms that share the same goal but differ in how they perform it:

| Role | Responsibility |
|---|---|
| **Context** | Holds a Strategy and invokes the algorithm when needed; provides data or state to the algorithm |
| **Strategy** | Declares a common contract for an algorithm or policy |
| **ConcreteStrategy** | Provides a specific calculation or decision logic |

Relationship diagram:

~~~mermaid
classDiagram
    class Context {
        -Strategy strategy
        +execute()
    }
    class Strategy {
        <<interface>>
        +algorithm()
    }
    class ConcreteStrategyA
    class ConcreteStrategyB
    Context *--> Strategy : composition
    ConcreteStrategyA ..|> Strategy
    ConcreteStrategyB ..|> Strategy
~~~

The Context is typically where data is held or where the workflow using the algorithm is coordinated. When the calculation method needs to change, the client selects a different ConcreteStrategy. This pattern does not require a Context hierarchy parallel to the algorithms.

For example, a `CheckoutContext` can use `NoDiscountStrategy`, `PercentageDiscountStrategy`, or `ThresholdDiscountStrategy`. The strategies all answer the same question: how is the discount amount calculated?

## 4. Comparing corresponding roles and differences

| Question | Bridge | Strategy |
|---|---|---|
| Object holding the reference | Abstraction | Context |
| Referenced interface | Implementor | Strategy |
| Classes implementing the interface | ConcreteImplementor | ConcreteStrategy |
| Separate high-level hierarchy? | Typically has Abstraction and RefinedAbstraction | Not a core structure of the pattern |
| What changes? | Both the high-level API and the underlying implementation | The algorithm or policy for a single task |
| Primary goal | Separate two dimensions of variation so they evolve independently | Encapsulate and swap a family of algorithms |
| What the client typically chooses | An Abstraction variant and a matching ConcreteImplementor | A Context and an appropriate ConcreteStrategy |

You can use the following comparison to remember the distinction:

- `Abstraction` is similar to `Context` in that both are objects using an interface via composition.
- `Implementor` is similar to `Strategy` in that both are contracts implemented by one or more concrete classes.
- However, **Implementor describes the primitive operations the abstraction needs**, whereas **Strategy describes an interchangeable algorithm or policy**.
- Bridge proactively separates two hierarchies; Strategy primarily separates a family of algorithms from the Context.

Do not treat the role table as a one-to-one renaming exercise. An interface may resemble a Strategy, but if it represents an independent implementation dimension of a high-level API, its role in the overall design is Implementor.

## 5. Bridge example: a remote controlling multiple devices

Suppose an application has two types of remotes and two types of devices. A basic remote provides power on/off and volume up; an advanced remote adds mute. TV and radio both implement the device contract.

~~~java
interface Device {
    void powerOn();
    void powerOff();
    boolean isOn();
    int getVolume();
    void setVolume(int volume);
}

final class Tv implements Device {
    private boolean on;
    private int volume = 20;

    public void powerOn() { on = true; }
    public void powerOff() { on = false; }
    public boolean isOn() { return on; }
    public int getVolume() { return volume; }

    public void setVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException("volume out of range");
        }
        this.volume = volume;
    }
}

final class Radio implements Device {
    private boolean on;
    private int volume = 10;

    public void powerOn() { on = true; }
    public void powerOff() { on = false; }
    public boolean isOn() { return on; }
    public int getVolume() { return volume; }

    public void setVolume(int volume) {
        if (volume < 0 || volume > 100) {
            throw new IllegalArgumentException("volume out of range");
        }
        this.volume = volume;
    }
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device, "device");
    }

    public final void pressPower() {
        if (device.isOn()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    protected final void changeVolume(int delta) {
        int next = Math.max(0, Math.min(100, device.getVolume() + delta));
        device.setVolume(next);
    }

    protected final void muteDevice() {
        device.setVolume(0);
    }
}

final class BasicRemote extends RemoteControl {
    BasicRemote(Device device) { super(device); }

    public void volumeUp() {
        changeVolume(10);
    }
}

final class AdvancedRemote extends RemoteControl {
    AdvancedRemote(Device device) { super(device); }

    public void volumeUp() {
        changeVolume(5);
    }

    public void mute() {
        muteDevice();
    }
}

class BridgeExample {
    public static void main(String[] args) {
        RemoteControl basicForTv = new BasicRemote(new Tv());
        RemoteControl advancedForRadio = new AdvancedRemote(new Radio());

        basicForTv.pressPower();
        basicForTv.volumeUp();
        advancedForRadio.mute();
    }
}
~~~

In this example:

- `RemoteControl` is the Abstraction because it provides high-level control behavior and holds a `Device` reference.
- `BasicRemote` and `AdvancedRemote` are RefinedAbstractions because they extend the ways of controlling a device.
- `Device` is the Implementor because it declares the primitive operations the remote needs.
- `Tv` and `Radio` are ConcreteImplementors because they implement the device contract.

The two dimensions can expand separately. We can add `VoiceRemote` without modifying `Tv` or `Radio`; we can also add `Projector` implementing `Device` without creating `BasicRemoteForProjector` or `AdvancedRemoteForProjector`.

Combination matrix:

| | TV | Radio |
|---|---|---|
| BasicRemote | BasicRemote + Tv | BasicRemote + Radio |
| AdvancedRemote | AdvancedRemote + Tv | AdvancedRemote + Radio |

Bridge avoids having to create a separate class for each cell in the matrix.

## 6. Strategy example: swapping discount algorithms

Now consider a different problem. A checkout workflow needs to calculate the discount amount. Discount rules may change per sales promotion, but the Context still performs the same duty: calculating the total amount payable.

~~~java
interface DiscountStrategy {
    double discountFor(double subtotal);
}

final class NoDiscountStrategy implements DiscountStrategy {
    @Override
    public double discountFor(double subtotal) {
        return 0;
    }
}

final class PercentageDiscountStrategy implements DiscountStrategy {
    private final double percentage;

    PercentageDiscountStrategy(double percentage) {
        if (percentage < 0 || percentage > 100) {
            throw new IllegalArgumentException("percentage out of range");
        }
        this.percentage = percentage;
    }

    @Override
    public double discountFor(double subtotal) {
        return subtotal * percentage / 100.0;
    }
}

final class ThresholdDiscountStrategy implements DiscountStrategy {
    private final double threshold;
    private final double discount;

    ThresholdDiscountStrategy(double threshold, double discount) {
        if (threshold < 0 || discount < 0) {
            throw new IllegalArgumentException("values must not be negative");
        }
        this.threshold = threshold;
        this.discount = discount;
    }

    @Override
    public double discountFor(double subtotal) {
        return subtotal >= threshold ? discount : 0;
    }
}

final class CheckoutContext {
    private final DiscountStrategy strategy;

    CheckoutContext(DiscountStrategy strategy) {
        this.strategy = java.util.Objects.requireNonNull(
                strategy, "strategy"
        );
    }

    public double totalAfterDiscount(double subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        double discount = strategy.discountFor(subtotal);
        if (discount < 0 || discount > subtotal) {
            throw new IllegalStateException("strategy returned invalid discount");
        }
        return subtotal - discount;
    }
}

class StrategyExample {
    public static void main(String[] args) {
        CheckoutContext regular =
                new CheckoutContext(new NoDiscountStrategy());
        CheckoutContext member =
                new CheckoutContext(new PercentageDiscountStrategy(10));
        CheckoutContext promotion =
                new CheckoutContext(new ThresholdDiscountStrategy(500, 50));

        System.out.println(regular.totalAfterDiscount(600));
        System.out.println(member.totalAfterDiscount(600));
        System.out.println(promotion.totalAfterDiscount(600));
    }
}
~~~

In this example:

- `CheckoutContext` is the Context because it coordinates the total calculation and invokes the discount strategy.
- `DiscountStrategy` is the Strategy because it declares the discount calculation algorithm.
- `NoDiscountStrategy`, `PercentageDiscountStrategy`, and `ThresholdDiscountStrategy` are ConcreteStrategies.

The strategies all answer the same question using different algorithms. There is no `CheckoutContext` hierarchy running in parallel with the algorithms. Adding a new discount algorithm only requires adding a compatible ConcreteStrategy.

## 7. When to choose Bridge, and when to choose Strategy?

Base the choice on the reasons to change:

**Choose Bridge when there are two independent dimensions of variation.** For example, remote types may grow while the device list also grows. If paired via inheritance, each new dimension forces the creation of many combination classes. Bridge creates two separate hierarchies and connects them via composition.

**Choose Strategy when a behavior has multiple interchangeable algorithms.** For example, discount rules, sorting methods, routing policies, or compression algorithms can change while the Context keeps the same API and responsibility.

A few questions to help decide:

| Question | If yes, consider |
|---|---|
| Are there multiple variants of the high-level API and multiple underlying implementations, both needing to expand separately? | Bridge |
| Do you only need to swap an algorithm or policy within the same Context? | Strategy |
| Are you creating classes for every combination of two dimensions? | Bridge |
| Does the client only need to pick one calculation method from a family of algorithms? | Strategy |
| Does the delegated interface represent primitive operations of an abstraction? | Bridge |
| Does the delegated interface represent an interchangeable algorithm? | Strategy |

Do not choose a pattern merely because you see an interface field. Describe the two or more reasons the system changes, then determine whether they form two independent dimensions or a single family of algorithms.

## 8. Can Bridge and Strategy be combined?

Yes. The two patterns are not mutually exclusive because they solve problems at different levels.

For instance, a device system can use Bridge to separate remote types from device types. Inside `AdvancedRemote`, the application can use a Strategy to decide the volume adjustment step:

- Bridge allows `AdvancedRemote` to work with a TV, radio, or other device through `Device`.
- Strategy allows choosing how to adjust volume: fixed step, night mode, or accessibility policy.

When combining them, keep each interface aligned with its own responsibility. `Device` still describes device operations; `VolumeAdjustmentStrategy` only describes the algorithm for computing the new volume level. Do not merge both interfaces into one large contract just because both are called from the remote.

One sign that the two patterns are combined properly is that you can swap the device without changing the volume algorithm, and you can swap the volume algorithm without modifying the TV or radio class.

## 9. Common misconceptions

**Calling every delegated interface a Strategy.** The interface might just be Bridge's underlying contract. Check whether it represents an algorithm or a separate implementation dimension.

**Assuming Abstraction and Context are identical.** Both may hold a reference and delegate, but Bridge also has RefinedAbstraction and an Implementor dimension designed to evolve independently.

**Assuming an Implementor is always an algorithm.** An Implementor can represent a device, graphics platform, storage system, or low-level API. It is not necessarily an algorithm selected to vary a policy.

**Assuming Strategy must always be swapped at runtime.** A Strategy can be chosen when constructing the Context and kept fixed throughout its lifecycle. Runtime swappability is an implementation choice, not a mandatory condition of the pattern.

**Using Bridge when there is only a family of algorithms.** If you only need to vary a calculation and there is no second abstraction dimension that needs to evolve independently, Strategy usually expresses the problem more directly.

**Using Strategy to mask two independent hierarchies.** If high-level variants are tightly coupled to each backend, merely extracting a Strategy may not solve the combinatorial class explosion. Consider Bridge.

## 10. Checklist for identifying the pattern from Java code

When reviewing a design that uses composition and interfaces, check:

1. Is the object holding the reference a high-level API that needs primitive operations, or a Context that needs an algorithm?
2. Does the delegated interface describe operations of a platform/device, or a family of algorithms sharing the same goal?
3. Is there an Abstraction hierarchy with RefinedAbstractions that need to evolve independently?
4. Are there multiple ConcreteImplementors that can be combined with each RefinedAbstraction?
5. If a new implementation is added, do all high-level classes have to be recreated?
6. If a new high-level variant is added, do the implementations have to be modified?
7. If only the algorithm is changed, can the Context remain unchanged?
8. Do the interfaces have distinct responsibilities without being merged into an overly broad contract?

If the answers show two dimensions of variation that need independent combination, Bridge fits. If the problem is simply encapsulating and swapping an algorithm in a Context, Strategy fits. If both needs appear together, Strategy can be used inside one side of a Bridge while keeping separate responsibility boundaries for each pattern.
