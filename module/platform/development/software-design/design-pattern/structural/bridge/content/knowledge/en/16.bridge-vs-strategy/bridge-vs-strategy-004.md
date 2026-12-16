# Explaining Why Runtime Object Replacement Is Not a Criterion Specific to Bridge or Strategy

Both Bridge and Strategy commonly use composition, interfaces, and delegation. Both can replace the internally held object while the program is running. Therefore, the question “can the implementation or strategy be replaced at runtime?” is not enough to distinguish the two patterns.

The distinction lies in **the intent and the dimensions of variation the design needs to separate**:

- **Bridge** separates two independent dimensions of variation: high-level abstraction and platform-level implementation. Each side can have its own hierarchy and evolve without creating classes for every combination.
- **Strategy** encapsulates multiple interchangeable algorithms or policies for the same task. The Context delegates that calculation or decision to a selected strategy.

When an object is selected is an implementation decision. Bridge can be wired statically at initialization or have its implementor replaced at runtime. Strategy can be chosen when creating the context or swapped during processing. Identify a pattern by the design problem it solves, not by whether there is a setter or a `switch` method.

## Both patterns share a mechanism but differ in intent

Both typically have an object holding an interface reference and calling methods through that interface:

```mermaid
flowchart LR
    subgraph Bridge
        A[Abstraction] -->|delegates| I[Implementor interface]
        RA[Refined Abstraction] -. inherits .-> A
        I -. implements .-> CI1[Concrete Implementor A]
        I -. implements .-> CI2[Concrete Implementor B]
    end
    subgraph Strategy
        C[Context] -->|delegates| S[Strategy interface]
        S -. implements .-> S1[Concrete Strategy A]
        S -. implements .-> S2[Concrete Strategy B]
    end
```

The diagram shows that both rely on polymorphism, yet Bridge's structure has two varying sides: the abstraction hierarchy and the implementor hierarchy. Strategy focuses on a group of interchangeable algorithms used by a context for one behavior.

## Bridge: separating two dimensions of variation

Consider a device control system. One dimension of change is the remote type: basic or advanced. The other dimension is the device: TV, radio, or projector. The remote type describes high-level features; the device type determines how primitive operations are performed.

```mermaid
classDiagram
    class RemoteControl {
        -Device device
        +togglePower()
        +volumeUp()
        +connectTo(device)
    }
    class AdvancedRemoteControl {
        +mute()
    }
    class Device {
        <<interface>>
        +powerOn()
        +powerOff()
        +isEnabled()
        +getVolume()
        +setVolume(value)
    }
    class Tv
    class Radio
    RemoteControl <|-- AdvancedRemoteControl
    RemoteControl --> Device : composition
    Device <|.. Tv
    Device <|.. Radio
```

`RemoteControl` is the Abstraction, `AdvancedRemoteControl` is the Refined Abstraction, `Device` is the Implementor, and `Tv`/`Radio` are Concrete Implementors. Both hierarchies can expand separately: add a remote type without creating a version for each device; add a device without creating a version for each remote type.

Condensed Java example:

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isEnabled();
    int getVolume();
    void setVolume(int volume);
}

class Tv implements Device {
    private boolean enabled;
    private int volume = 20;

    public void powerOn() { enabled = true; }
    public void powerOff() { enabled = false; }
    public boolean isEnabled() { return enabled; }
    public int getVolume() { return volume; }
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

class Radio implements Device {
    private boolean enabled;
    private int volume = 10;

    public void powerOn() { enabled = true; }
    public void powerOff() { enabled = false; }
    public boolean isEnabled() { return enabled; }
    public int getVolume() { return volume; }
    public void setVolume(int value) {
        volume = Math.max(0, Math.min(100, value));
    }
}

class RemoteControl {
    private Device device;

    RemoteControl(Device device) {
        connectTo(device);
    }

    public void connectTo(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    public void togglePower() {
        if (device.isEnabled()) {
            device.powerOff();
        } else {
            device.powerOn();
        }
    }

    public void volumeUp() {
        device.setVolume(device.getVolume() + 10);
    }

    protected Device device() {
        return device;
    }
}

class AdvancedRemoteControl extends RemoteControl {
    AdvancedRemoteControl(Device device) {
        super(device);
    }

    public void mute() {
        device().setVolume(0);
    }
}
```

Here, swapping the connected device is possible:

```java
RemoteControl remote = new AdvancedRemoteControl(new Tv());
remote.togglePower();

remote.connectTo(new Radio());
remote.togglePower();
```

The `connectTo` call shows that the implementor can be changed at runtime. However, the design is still Bridge because its primary goal is to separate remote types from device types. If `connectTo` were removed and a fixed `Device` were passed via the constructor, the structure would still be Bridge: the two dimensions of variation remain separate even if the pairing is chosen once.

## Strategy: swapping an algorithm or policy

Suppose a checkout system needs to apply different discount policies: no discount, percentage discount, or fixed-amount discount. These policies are alternative ways of performing the same task: calculating the amount the customer must pay.

```mermaid
classDiagram
    class Checkout {
        -DiscountStrategy strategy
        +totalFor(subtotal)
        +setStrategy(strategy)
    }
    class DiscountStrategy {
        <<interface>>
        +finalPrice(subtotal) Money
    }
    class NoDiscount
    class PercentageDiscount
    class FixedDiscount
    Checkout --> DiscountStrategy : delegates
    DiscountStrategy <|.. NoDiscount
    DiscountStrategy <|.. PercentageDiscount
    DiscountStrategy <|.. FixedDiscount
```

Java example:

```java
import java.math.BigDecimal;
import java.util.Objects;

interface DiscountStrategy {
    BigDecimal finalPrice(BigDecimal subtotal);
}

class NoDiscount implements DiscountStrategy {
    public BigDecimal finalPrice(BigDecimal subtotal) {
        return subtotal;
    }
}

class PercentageDiscount implements DiscountStrategy {
    private final BigDecimal rate;

    PercentageDiscount(BigDecimal rate) {
        this.rate = rate;
    }

    public BigDecimal finalPrice(BigDecimal subtotal) {
        return subtotal.multiply(BigDecimal.ONE.subtract(rate));
    }
}

class FixedDiscount implements DiscountStrategy {
    private final BigDecimal amount;

    FixedDiscount(BigDecimal amount) {
        this.amount = amount;
    }

    public BigDecimal finalPrice(BigDecimal subtotal) {
        BigDecimal result = subtotal.subtract(amount);
        return result.max(BigDecimal.ZERO);
    }
}

class Checkout {
    private DiscountStrategy strategy;

    Checkout(DiscountStrategy strategy) {
        setStrategy(strategy);
    }

    public void setStrategy(DiscountStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy);
    }

    public BigDecimal totalFor(BigDecimal subtotal) {
        return strategy.finalPrice(subtotal);
    }
}
```

The `Checkout` Context only knows the `DiscountStrategy` interface. It does not need to know how percentage or fixed-amount discounts are computed. The strategy can be swapped at runtime:

```java
Checkout checkout = new Checkout(new NoDiscount());
BigDecimal subtotal = new BigDecimal("100.00");

BigDecimal normalTotal = checkout.totalFor(subtotal);

checkout.setStrategy(
        new PercentageDiscount(new BigDecimal("0.10")));
BigDecimal discountedTotal = checkout.totalFor(subtotal);
```

The first call uses `NoDiscount`; the subsequent call uses `PercentageDiscount`. This is Strategy because the interchangeable objects are different algorithms/policies for the same final-price calculation behavior. There are no two independent abstraction and implementation hierarchies to connect as in Bridge.

## Both patterns can replace objects at runtime

The following table separates core characteristics from object selection timing:

| Question | Bridge | Strategy |
|---|---|---|
| Primary problem | Two dimensions of variation need to evolve independently. | Multiple interchangeable algorithms/policies for the same task. |
| Decoupled sides | Abstraction and Implementor, often each able to have its own hierarchy. | Context and the algorithm encapsulated in Strategy. |
| Role of the held interface | Implementor contract represents primitive operations needed by the abstraction. | Strategy contract represents an interchangeable algorithm or policy. |
| Can the object be replaced at runtime? | Yes, e.g., changing the `Device` controlled by the remote. | Yes, e.g., changing `DiscountStrategy` before the next calculation. |
| Can it be chosen once at initialization? | Yes. Bridge still exists if the implementor is passed via constructor and kept fixed. | Yes. Context can receive the strategy via constructor and provide no setter. |
| Extension signal | Add an abstraction type or implementor type without creating every combination class. | Add a new algorithm without writing new conditional branches in the context. |

Therefore, “can replace the object at runtime” is a capability of designs based on composition and polymorphism. It is neither the defining trait of Strategy nor a requirement of Bridge.

## Comparing two easily confused scenarios

### Scenario A: replacing a TV with a radio

A `RemoteControl` controls a TV and then switches to a radio. If the devices implement the same `Device` interface, the abstraction continues to use the same high-level operations. What is replaced is the implementor in one of two independent dimensions. This is a use of Bridge.

### Scenario B: changing how discounts are calculated

A `Checkout` calculates prices using a member policy, then switches to a seasonal promotion policy. The Context still performs the task of calculating the total; only the delegated algorithm changes. This is Strategy.

Both scenarios replace the held reference, yet the design question differs: Scenario A connects two dimensions of variation; Scenario B chooses a way to perform one behavior.

## A system can use both Bridge and Strategy

The two patterns are not mutually exclusive. For instance, a device control application can use Bridge to separate remote types from device types, while also using Strategy to change the volume adjustment policy.

- `RemoteControl` and `Device` form the Bridge.
- `VolumePolicy` with implementations like `LinearVolumePolicy` and `QuietHoursVolumePolicy` form the Strategy.
- `RemoteControl.volumeUp()` can delegate computing the new volume level to `VolumePolicy`, then send the result to `Device.setVolume()`.

Do not add Strategy just because another interface can be placed into the system. Only extract a policy into Strategy when there genuinely are alternative algorithms that need to be selected or evolved independently.

## How to identify the right pattern before writing code

Answer these questions in order:

1. **Are there two independent dimensions of variation?** For example, remote types and device types can both grow without a one-to-one dependency. If yes, Bridge may be appropriate.
2. **Or are there simply multiple ways to do one thing?** For example, multiple shipping fee algorithms all satisfying `calculate()`. If so, Strategy is usually a better fit.
3. **What does the interface describe?** If it is a primitive contract needed by an abstraction hierarchy, that is Bridge's Implementor role. If it describes an interchangeable algorithm or policy, that is the Strategy role.
4. **What changes when adding a variant?** If adding a backend requires no changes to the abstraction and adding an abstraction requires no changes to the backend, the structure expresses Bridge's goal. If adding an algorithm leaves the context untouched, the structure expresses Strategy's goal.
5. **Is the timing of replacement truly a requirement?** If so, the design can provide a setter or reference-switching method. If not, constructor injection with a `final` field usually makes dependencies clearer.

Do not use method names such as `setStrategy`, `connectTo`, or `switchImplementation` as the sole evidence. Naming can vary; intent and responsibility structure are the classification criteria.

## Common classification mistakes

- **Calling every runtime-swappable dependency a Strategy.** A Bridge backend can also be replaced at runtime; check whether the system has two independent dimensions of variation.
- **Assuming Bridge requires a setter.** Bridge is still valid when the implementor is fixed in the constructor. A setter is only needed when business logic requires changing the connection after creation.
- **Assuming Strategy must be changed mid-flight.** A Strategy can be chosen once from configuration and kept fixed throughout the context's lifecycle.
- **Putting an entire abstraction hierarchy into Strategy.** If each strategy only exists to pair with a specific abstraction type and must be duplicated per abstraction type, you may need Bridge or a different boundary.
- **Using Bridge for a single algorithm.** If you only need to swap a sorting or pricing method, a simple Strategy may suffice; there is no need to add an abstraction hierarchy.
- **Creating two differently named interfaces with the same responsibility.** Do not classify by the names `Implementor` or `Strategy`; inspect which behavior the contract actually represents.

## Testing swappability and pattern intent

Runtime substitution tests are useful for both patterns, but they do not by themselves prove which pattern is being used.

- For Bridge, verify that the same refined abstraction works with multiple compatible concrete implementors; also verify that an implementor can combine with multiple abstraction variants if the compatibility matrix allows it.
- For Strategy, verify that the context produces the right result for each algorithm and that swapping the strategy changes the expected calculation without altering the context's remaining responsibilities.
- For both, test `null` references, errors from the delegated object, and lifecycle rules when replacing the dependency.

A design is classified properly when its structure reflects the reasons for change in the business domain. Bridge keeps the two abstraction/implementation axes independent. Strategy encapsulates interchangeable ways of performing a single task. Runtime object replacement is merely a usage option enabled by composition and polymorphism that both patterns can support.
