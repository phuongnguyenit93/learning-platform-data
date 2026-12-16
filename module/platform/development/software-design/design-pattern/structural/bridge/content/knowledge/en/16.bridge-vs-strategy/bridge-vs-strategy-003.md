# Analyzing Design Intent When Both Patterns Use Interfaces and Delegation

Bridge and Strategy often look alike in Java code: both declare an interface, hold a reference to that interface, and delegate calls to the injected object. Simply seeing an interface field or a delegation call is not enough to conclude which design pattern is in use. You need to inspect **what is varying**, **who owns the business flow**, and **why the delegated object exists**.

In module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, Bridge separates a high-level abstraction from its low-level execution mechanism so that both dimensions can evolve independently. Strategy encapsulates interchangeable algorithms for the same task. Both can use composition and delegation, yet their design intents differ.

## Structural similarity is not enough to classify

Both patterns often share a minimal code structure like the following:

~~~java
interface SomeBehavior {
    void execute();
}

final class Context {
    private final SomeBehavior behavior;

    Context(SomeBehavior behavior) {
        this.behavior = behavior;
    }

    void run() {
        behavior.execute();
    }
}
~~~

The snippet above only shows that **Context** delegates to a dependency. It does not indicate whether that dependency represents:

- An independent implementation dimension of a larger abstraction, such as the device a remote control can operate.
- An alternative algorithm for a specific step, such as how shipping cost is calculated.

To tell them apart, read the domain, the contract, and the reasons each class must change. Interfaces and delegation are structural techniques; Bridge and Strategy are ways of organizing responsibilities to serve different intents.

## Bridge: separating two independent dimensions of variation

Consider a device control system. The application has multiple remote types and multiple device types:

- Remote types: basic, advanced.
- Devices: TV, radio.

The remote type determines which business operations the user can request. The device determines how those operations are executed on specific hardware. Both dimensions can evolve independently.

~~~mermaid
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
        +enable()
        +disable()
        +getVolume() int
        +setVolume(level)
    }
    class Television
    class Radio
    RemoteControl <|-- BasicRemote
    RemoteControl <|-- AdvancedRemote
    RemoteControl o--> Device : composition
    Device <|.. Television
    Device <|.. Radio
~~~

**RemoteControl** is the abstraction. It coordinates control operations and holds **Device** via composition. **BasicRemote** and **AdvancedRemote** are refined abstractions. **Device** is the implementor; **Television** and **Radio** are concrete implementors.

Condensed Java code:

~~~java
interface Device {
    void enable();
    void disable();
    int getVolume();
    void setVolume(int level);
}

abstract class RemoteControl {
    private final Device device;

    protected RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    protected final Device device() {
        return device;
    }

    public final void powerOn() {
        device.enable();
    }

    public final void powerOff() {
        device.disable();
    }

    public final void volumeUp() {
        device.setVolume(device.getVolume() + 5);
    }
}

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
        device().setVolume(0);
    }
}

final class Television implements Device {
    private int volume = 20;

    public void enable() { System.out.println("TV on"); }
    public void disable() { System.out.println("TV off"); }
    public int getVolume() { return volume; }
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}

final class Radio implements Device {
    private int volume = 30;

    public void enable() { System.out.println("Radio on"); }
    public void disable() { System.out.println("Radio off"); }
    public int getVolume() { return volume; }
    public void setVolume(int level) {
        volume = Math.max(0, Math.min(100, level));
    }
}
~~~

At the composition root, variants can be wired together:

~~~java
Device tv = new Television();
Device radio = new Radio();

RemoteControl basicTvRemote = new BasicRemote(tv);
RemoteControl basicRadioRemote = new BasicRemote(radio);
AdvancedRemote advancedTvRemote = new AdvancedRemote(tv);
~~~

These combinations do not require classes like **BasicTvRemote**, **BasicRadioRemote**, or **AdvancedTvRemote**. Adding a new device only requires a concrete implementor compatible with **Device**; adding a new remote type only requires a refined abstraction. This is the primary reason to use Bridge: avoiding coupling two dimensions of variation into the same inheritance tree and avoiding creating classes for each combination.

## Strategy: swapping algorithms for the same task

Consider an order checkout service that needs to calculate shipping cost. The context's task is always calculating the fee, but the algorithm can vary based on the customer's choice or active policy:

- Standard shipping calculates by weight and distance.
- Express shipping applies a multiplier and a surcharge.
- Free shipping returns zero when the order qualifies.

Here we do not have two business hierarchies that need to evolve independently. We have a stable context and a family of interchangeable algorithms.

~~~mermaid
classDiagram
    class CheckoutService {
        -ShippingCostStrategy strategy
        +shippingCost(shipment) BigDecimal
    }
    class ShippingCostStrategy {
        <<interface>>
        +calculate(shipment) BigDecimal
    }
    class StandardShipping
    class ExpressShipping
    class FreeShipping
    CheckoutService o--> ShippingCostStrategy : delegates
    ShippingCostStrategy <|.. StandardShipping
    ShippingCostStrategy <|.. ExpressShipping
    ShippingCostStrategy <|.. FreeShipping
~~~

Java example:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record Shipment(BigDecimal weightKg, BigDecimal distanceKm) {
    Shipment {
        Objects.requireNonNull(weightKg);
        Objects.requireNonNull(distanceKm);
        if (weightKg.signum() < 0 || distanceKm.signum() < 0) {
            throw new IllegalArgumentException(
                    "Weight and distance cannot be negative.");
        }
    }
}

interface ShippingCostStrategy {
    BigDecimal calculate(Shipment shipment);
}

final class StandardShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(Shipment shipment) {
        return shipment.weightKg()
                .multiply(new BigDecimal("2.00"))
                .add(shipment.distanceKm()
                        .multiply(new BigDecimal("0.50")));
    }
}

final class ExpressShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(Shipment shipment) {
        BigDecimal base = shipment.weightKg()
                .multiply(new BigDecimal("2.00"))
                .add(shipment.distanceKm()
                        .multiply(new BigDecimal("0.50")));
        return base.multiply(new BigDecimal("1.75"))
                .add(new BigDecimal("15.00"));
    }
}

final class FreeShipping implements ShippingCostStrategy {
    @Override
    public BigDecimal calculate(Shipment shipment) {
        return BigDecimal.ZERO;
    }
}

final class CheckoutService {
    private final ShippingCostStrategy strategy;

    CheckoutService(ShippingCostStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy);
    }

    BigDecimal shippingCost(Shipment shipment) {
        return strategy.calculate(shipment);
    }
}
~~~

The client selects the appropriate strategy and passes it into the context:

~~~java
Shipment shipment = new Shipment(
        new BigDecimal("3.0"),
        new BigDecimal("20.0"));

CheckoutService checkout =
        new CheckoutService(new ExpressShipping());

BigDecimal cost = checkout.shippingCost(shipment);
~~~

**CheckoutService** only needs to know the **ShippingCostStrategy** contract. The strategies are alternative calculations for the same outcome. When adding a new algorithm, we add a strategy class and select it at wiring time or according to the order policy; there is no need to create **ExpressCheckoutService**, **StandardCheckoutService**, or **FreeCheckoutService**.

The example is simplified to focus on Strategy's intent. In a real system, weight/distance validation, currency definition, and rounding rules must be specified in the business contract.

## Comparing design intent

| Question | Bridge | Strategy |
|---|---|---|
| Primary problem | Two dimensions of variation need to evolve independently. | One task has multiple interchangeable algorithms. |
| What is decoupled | High-level abstraction and low-level execution mechanism. | Context and the algorithm performing a task. |
| Role of the interface | Implementor describes capabilities the abstraction needs to use. | Strategy describes the contract of an interchangeable algorithm. |
| Typical inheritance relationships | Can have its own refined abstraction hierarchy and separate concrete implementors. | Typically has one context and multiple concrete strategies; no second abstraction tree needed. |
| Reason for adding a new class | Adding a business variant or a new execution/platform mechanism. | Adding an algorithm or policy for the same task. |
| How the client thinks | Choose an abstraction type and pair it with an appropriate implementor. | Choose an appropriate algorithm for the context. |
| Design signal | Combinatorial product between two dimensions could arise if inheritance were used. | Algorithms are interchangeable options at the same extension point. |

A Bridge can have multiple concrete implementors that replace one another, and a Strategy can also be swapped at runtime. Therefore, merely asking “can the implementation be replaced?” is not enough. Ask “is that implementation an independent architectural dimension or merely an algorithm for one operation?”.

## An interface can be a Strategy in one system and an Implementor in another

The interface name does not determine the design pattern. For example, **Renderer** can be a Strategy if a context simply needs to pick a formatting algorithm for a fixed task. However, in a geometric model, if **Shape** and its refined abstractions have their own lifecycles, data, and behaviors, while the renderer is an independent display platform dimension, that relationship may be Bridge.

Compare these two descriptions:

- **Strategy:** **ReportService** receives a **SortingStrategy** to sort report rows using a selected algorithm. The strategy's job is to vary the sorting method.
- **Bridge:** **SalesReport** and **InventoryReport** are business abstractions; **CsvExporter**, **HtmlExporter**, and **JsonExporter** are output implementations. Report types and formats can evolve independently.

In the second example, if inheritance were used for every combination, the number of classes would grow as the number of report types times the number of formats. Bridge separates the two dimensions so formats can be added without adding classes for each report type.

## When do Bridge and Strategy appear together?

The two patterns are not mutually exclusive. A Bridge abstraction can use a Strategy for a specific policy inside its business flow. For example, **RemoteControl** can use **Device** as an implementor to send commands to the device, while also using **VolumePolicy** as a Strategy to determine the next volume level:

~~~java
interface VolumePolicy {
    int nextLevel(int currentLevel);
}

final class StepByFive implements VolumePolicy {
    @Override
    public int nextLevel(int currentLevel) {
        return Math.min(100, currentLevel + 5);
    }
}

final class StepByTen implements VolumePolicy {
    @Override
    public int nextLevel(int currentLevel) {
        return Math.min(100, currentLevel + 10);
    }
}
~~~

In that case:

- **Device** remains Bridge's implementor: it represents device-control capabilities.
- **VolumePolicy** is a Strategy: it determines the volume-change algorithm.
- **RemoteControl** coordinates the business flow and calls each dependency according to its responsibility.

Only add a Strategy if the volume policy genuinely needs to vary independently. If all remotes increase volume by a fixed rule, adding an interface and strategy classes only complicates the design.

## Process for choosing the right pattern

When encountering an interface and a delegation call, walk through these questions:

1. **Identify the reason for change.** Does the delegated class change because an algorithm needs to be swapped, or because the platform/execution mechanism is a separate axis of evolution?
2. **Look for a high-level abstraction.** Is there a business hierarchy with distinct variants? If so, do they need to share a family of execution capabilities?
3. **Count the dimensions of variation.** Are there two axes that can expand independently and risk creating classes for every combination? That is a strong indicator of Bridge.
4. **Examine the interface semantics.** Does the interface describe a complete algorithm for the same task, or primitive operations the abstraction needs to execute its workflow?
5. **Check who selects the object.** Strategy selection often follows a policy or per-request requirement. Bridge's implementor is typically paired with the abstraction at the composition root or during object configuration.
6. **Test describing future changes.** If adding a new business type, do we need to add a new strategy? If adding a new backend, do we have to modify every business class? The answers show whether the current boundaries are right.

There is no rigid rule that Bridge is always configured at startup or that Strategy is always swapped at runtime. Both can be constructor-injected, created by a factory, or replaced while the application is running. Use intent and dimensions of variation as the primary criteria.

## Signs of misselection

| Sign | What problem might exist? | What to examine |
|---|---|---|
| A **Context** has many **if/else** branches to instantiate each algorithm | Strategy has not been extracted or selection is scattered. | Move algorithms into concrete strategies and select them in an appropriate place. |
| Each abstraction type instantiates its own concrete backend | The two Bridge dimensions are still hard-coupled. | Inject the implementor via an interface and move selection to the composition root. |
| Creating a Strategy for every tiny operation, even with no real variants | Design is overly fragmented. | Keep logic simple inside the context until there is a clear need for replacement. |
| Classes exist like **BasicRemoteForTv**, **BasicRemoteForRadio** | Two dimensions may be combined via inheritance. | Separate the remote abstraction from the device implementor using Bridge. |
| A strategy interface contains multiple primitive operations unrelated to an algorithm | The contract may represent a Bridge implementor. | Review the high-level abstraction and independent responsibilities. |
| Classifying solely by the names **Strategy**, **Bridge**, or field names | Names do not prove design intent. | Inspect the call graph, constructors, implementing classes, and reasons to change. |

## Classification exercise

For each scenario, identify the primary intent and explain why:

**Scenario A:** An application has **VectorDocument** and **RasterDocument**. Each document type can be displayed using a desktop renderer or a web renderer. When adding a document type, the business team wants to avoid modifying renderers; when adding a platform, the platform team wants to avoid modifying document classes.

**Scenario B:** A routing service can choose the shortest path, toll-free path, or congestion-avoiding path. Each request selects a routing policy for the same **findRoute** operation.

**Scenario C:** A report export system has multiple report types and multiple output compression algorithms. Report types generate the content; the compression mechanism can vary independently via configuration.

Analysis hints:

- A has two dimensions—document type and rendering platform—evolving independently: the intent matches Bridge.
- B has one routing task with interchangeable algorithms: the intent matches Strategy.
- C requires checking the boundary: if output format/destination is an independent implementor dimension, Bridge can separate reports from backends; if it is solely selecting a compression algorithm for the same data, compression can be a Strategy. A system can also use Bridge for output and Strategy for the compression policy if the two responsibilities are genuinely independent.

## Design review checklist

Before concluding whether a design is Bridge or Strategy, confirm:

- The reason for change of each interface is described in one clear sentence.
- The context/abstraction that owns the business flow has been identified.
- You know whether the delegated dependency represents an implementation dimension or an algorithm.
- If it is Bridge, the two dimensions of variation have practical reasons to evolve independently.
- If it is Strategy, the implementations are alternative ways to perform the same task.
- The client and composition root select objects at the proper layer.
- No pairwise combination classes exist where Bridge can eliminate that explosion.
- No extra abstraction or strategy is introduced without a real reason to change.

Bridge and Strategy can both use interfaces, composition, and delegation. The difference lies in intent: Bridge organizes two independent dimensions of variation around an abstraction; Strategy encapsulates interchangeable algorithms for a task. When you identify what needs to change independently, you will choose the right boundary rather than classifying patterns based solely on Java code shape.
