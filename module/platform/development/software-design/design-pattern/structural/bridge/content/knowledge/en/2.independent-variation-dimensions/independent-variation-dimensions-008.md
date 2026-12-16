# Handling Sparse Matrices When Only Some Combinations Make Sense

Bridge separates abstraction and implementation into two dimensions of variation that can extend independently. However, **independence does not mean every abstraction is compatible with every implementation**. In many business domains, only a subset of combinations makes sense or is supported by the system. A good Bridge design must accurately express valid combinations while detecting invalid ones early.

For example, a device power controller may simply turn any device on and off. A dimmer controller works only with lamps capable of adjusting brightness; a thermostat controller works only with thermostats. We still want to evolve controller types and devices separately, yet we should not assume every controller type can connect to every device.

## Complete Matrices and Sparse Matrices

Let `A` be the set of abstraction variants and `I` be the set of implementation variants. Combining every element of both sets yields the Cartesian product `A × I`. This set describes every pair that could structurally be attempted. In practice, the supported set of pairs is usually only a subset:

\[
  C \subseteq A \times I
\]

`C` is the set of compatible pairs. Bridge lets the two dimensions be designed and extended separately; it does not automatically manufacture business, hardware, or protocol compatibility between every pair.

Example with a smart home system:

| Abstraction / Implementation | Smart Lamp | Smart Plug | Thermostat |
|---|:---:|:---:|:---:|
| `PowerController` | Yes | Yes | Yes |
| `DimmerController` | Yes | No | No |
| `ThermostatController` | No | No | Yes |

`PowerController` only needs on/off capability, so it works with all three devices. `DimmerController` needs a brightness adjustment operation, so it pairs only with lamps having that capability. `ThermostatController` needs a temperature-setting operation, which only the thermostat provides.

A sparse matrix can arise for many reasons:

- **Hardware capability:** a device lacks the sensor, motor, or component required for an operation.
- **Protocol differences:** a backend does not support the command or protocol version the abstraction requires.
- **Business rules:** a service tier is only permitted to run on certain providers or product plans.
- **Operational constraints:** a combination may be technically valid yet not deployed in the current environment.

Before writing classes, identify why a cell in the matrix is invalid. If it is the absence of a stable implementation capability, express that capability with an interface. If it is a policy depending on configuration or environment, enforce that policy at the object assembly site.

## Expressing Capabilities with Small Interfaces

A common mistake is creating a single `Device` interface containing every possible operation:

```java
interface Device {
    void turnOn();
    void turnOff();
    void setBrightness(int percent);
    void setTargetTemperature(int celsius);
}
```

This interface forces a smart plug to have `setBrightness()` and a lamp to have `setTargetTemperature()`, even though neither operation makes sense for them. If an unsupported class has to leave empty methods or throw `UnsupportedOperationException`, the contract misrepresents the implementation's real capabilities.

Split the contract into meaningful groups of operations. A base interface captures the shared capability; specialized interfaces extend it when additional capabilities exist:

```java
interface Switchable {
    void turnOn();
    void turnOff();
    boolean isOn();
}

interface Dimmable extends Switchable {
    void setBrightness(int percent);
}

interface TemperatureAdjustable extends Switchable {
    void setTargetTemperature(int celsius);
}
```

Interface inheritance here expresses that a specialized capability includes the base capability. A lamp can be switched on/off and dimmed; a thermostat can be switched on/off and set to a target temperature; a plug only needs on/off switching.

```mermaid
classDiagram
    class Switchable {
        <<interface>>
        +turnOn()
        +turnOff()
        +isOn() boolean
    }
    class Dimmable {
        <<interface>>
        +setBrightness(percent)
    }
    class TemperatureAdjustable {
        <<interface>>
        +setTargetTemperature(celsius)
    }
    class PowerController {
        -Switchable device
        +turnOn()
        +turnOff()
    }
    class DimmerController {
        -Dimmable lamp
        +setBrightness(percent)
    }
    class ThermostatController {
        -TemperatureAdjustable thermostat
        +setTargetTemperature(celsius)
    }
    Dimmable --|> Switchable
    TemperatureAdjustable --|> Switchable
    PowerController --> Switchable : composition
    DimmerController --|> PowerController
    DimmerController --> Dimmable : capability
    ThermostatController --|> PowerController
    ThermostatController --> TemperatureAdjustable : capability
```

In this structure, `PowerController` is the base abstraction and holds a `Switchable` reference. `DimmerController` and `ThermostatController` are extended abstractions, each requiring a specific capability. Device classes implement their corresponding capability interfaces and act as concrete implementors.

## Java Example: Allowing Only Pairs with Matching Capabilities

The following example illustrates three device types. Each abstraction accepts its implementation via constructor and enforces the required contract. Java checks parameter types at compile time, so many invalid combinations are rejected right at object creation.

```java
import java.util.Objects;

interface Switchable {
    void turnOn();
    void turnOff();
    boolean isOn();
}

interface Dimmable extends Switchable {
    void setBrightness(int percent);
}

interface TemperatureAdjustable extends Switchable {
    void setTargetTemperature(int celsius);
}

class SmartLamp implements Dimmable {
    private boolean on;
    private int brightness = 50;

    @Override
    public void turnOn() {
        on = true;
        System.out.println("Lamp: on");
    }

    @Override
    public void turnOff() {
        on = false;
        System.out.println("Lamp: off");
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public void setBrightness(int percent) {
        brightness = Math.max(0, Math.min(100, percent));
        System.out.println("Lamp: brightness = " + brightness + "%");
    }
}

class SmartPlug implements Switchable {
    private boolean on;

    @Override
    public void turnOn() {
        on = true;
        System.out.println("Plug: on");
    }

    @Override
    public void turnOff() {
        on = false;
        System.out.println("Plug: off");
    }

    @Override
    public boolean isOn() {
        return on;
    }
}

class SmartThermostat implements TemperatureAdjustable {
    private boolean on;
    private int targetTemperature = 24;

    @Override
    public void turnOn() {
        on = true;
        System.out.println("Thermostat: on");
    }

    @Override
    public void turnOff() {
        on = false;
        System.out.println("Thermostat: off");
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public void setTargetTemperature(int celsius) {
        targetTemperature = Math.max(16, Math.min(30, celsius));
        System.out.println("Thermostat: target = "
                + targetTemperature + "°C");
    }
}

// Abstraction: requires only the on/off capability.
class PowerController {
    private final Switchable device;

    public PowerController(Switchable device) {
        this.device = Objects.requireNonNull(device, "device");
    }

    public void turnOn() {
        device.turnOn();
    }

    public void turnOff() {
        device.turnOff();
    }
}

// Refined Abstraction: additionally requires brightness adjustment capability.
class DimmerController extends PowerController {
    private final Dimmable lamp;

    public DimmerController(Dimmable lamp) {
        super(lamp);
        this.lamp = lamp;
    }

    public void setBrightness(int percent) {
        lamp.setBrightness(percent);
    }
}

// Refined Abstraction: requires temperature-setting capability.
class ThermostatController extends PowerController {
    private final TemperatureAdjustable thermostat;

    public ThermostatController(TemperatureAdjustable thermostat) {
        super(thermostat);
        this.thermostat = thermostat;
    }

    public void setTargetTemperature(int celsius) {
        thermostat.setTargetTemperature(celsius);
    }
}

public class BridgeCompatibilityDemo {
    public static void main(String[] args) {
        SmartLamp lamp = new SmartLamp();
        SmartPlug plug = new SmartPlug();
        SmartThermostat thermostat = new SmartThermostat();

        DimmerController dimmer = new DimmerController(lamp);
        dimmer.turnOn();
        dimmer.setBrightness(70);

        PowerController plugController = new PowerController(plug);
        plugController.turnOn();

        ThermostatController thermostatController =
                new ThermostatController(thermostat);
        thermostatController.turnOn();
        thermostatController.setTargetTemperature(22);

        // Does not compile: SmartPlug does not implement Dimmable.
        // DimmerController invalidDimmer = new DimmerController(plug);

        // Does not compile: SmartLamp does not implement TemperatureAdjustable.
        // ThermostatController invalidThermostat =
        //         new ThermostatController(lamp);
    }
}
```

Valid combinations in this example:

- `PowerController` with `SmartLamp`, `SmartPlug`, or `SmartThermostat`.
- `DimmerController` with `SmartLamp` or another implementation of `Dimmable`.
- `ThermostatController` with `SmartThermostat` or another implementation of `TemperatureAdjustable`.

The two commented-out calls in `main` show the compiler rejecting pairs that lack the required capability. That is the benefit of expressing constraints with types: errors are caught at assembly time, before operations are ever invoked.

## When Compatibility Must Be Checked at Runtime

Compile-time type checking fits when the application knows all classes and contracts in advance. With plugins, drivers, or externally loaded configuration, the program may only learn the implementation at runtime. In that case, the assembly site must validate the abstraction/implementation pair before putting it into use.

You can build a factory or registry describing the capabilities each implementation provides. The workflow should include:

1. Read the requested abstraction type from configuration and the chosen implementation identifier.
2. Retrieve the capability metadata or contracts advertised by the implementation.
3. Verify whether the implementation satisfies every required capability of the abstraction.
4. If valid, instantiate and wire the objects; if not, return a configuration error naming the missing capability and the requested pair.

A helpful error message is: `Cannot create DimmerController with SmartPlug: missing capability Dimmable`. Such a message tells the person configuring the system to pick another device or another abstraction.

Runtime checks should be centralized in the composition root, factory, or plugin loader. Avoid letting every business method inspect types with scattered `instanceof` branches, as that spreads compatibility logic around and makes it hard to test. If the matrix depends on business rules such as subscription plans, regions, or protocol versions, place those rules in an explicit compatibility policy; capability interfaces alone cannot express every contextual condition.

Do not use dummy implementations with empty methods, default return values, or `UnsupportedOperationException` to fill invalid cells. That approach makes objects appear compatible at wiring time only to fail later when an operation is called.

## Refactoring When the System Already Has Many Combined Classes

Suppose a legacy system has `DimmerForLamp`, `DimmerForPlug`, `ThermostatForLamp`, and `ThermostatForDevice`. Some classes exist solely because the inheritance structure allowed creating combinations, even though those combinations make no sense. You can refactor using these steps:

1. **Build a compatibility matrix from real requirements.** List each abstraction and implementation; mark valid, invalid, and unclear pairs. Confirm the reasons against business rules or technical capabilities.
2. **Identify shared and specialized capabilities.** Put on/off switching into `Switchable`, brightness into `Dimmable`, and temperature into `TemperatureAdjustable`. Keep each interface small and meaningful.
3. **Have concrete implementors implement their exact capabilities.** `SmartPlug` only needs `Switchable`; `SmartLamp` implements `Dimmable`; the thermostat implements `TemperatureAdjustable`.
4. **Pass required contracts into abstraction constructors.** `PowerController` accepts `Switchable`; `DimmerController` accepts `Dimmable`; `ThermostatController` accepts `TemperatureAdjustable`.
5. **Centralize pair selection at the assembly site.** Application configuration or a factory creates supported pairs. For dynamic configuration, verify capabilities before connecting.
6. **Remove obsolete combined classes after migrating callers.** Do not keep a class just to represent a forbidden pair or hide an unsupported operation.

After refactoring, both dimensions can still expand separately. Adding a new device type does not force adding every controller type; adding a new controller does not force creating a version for every device. Only pairs satisfying the contracts and compatibility policy are assembled.

## Extending One Dimension Without Filling the Whole Matrix

Suppose the system later gains a smart fan with speed control. We add the corresponding capability and implementation:

```java
interface SpeedAdjustable extends Switchable {
    void setSpeed(int level);
}

class SmartFan implements SpeedAdjustable {
    private boolean on;
    private int speed;

    @Override
    public void turnOn() {
        on = true;
    }

    @Override
    public void turnOff() {
        on = false;
    }

    @Override
    public boolean isOn() {
        return on;
    }

    @Override
    public void setSpeed(int level) {
        speed = Math.max(0, Math.min(5, level));
    }
}
```

Then add `FanSpeedController extends PowerController`, accepting `SpeedAdjustable` via its constructor. `SmartFan` does not need to implement `Dimmable` or `TemperatureAdjustable`; dimmer and thermostat controllers do not need to know about fans either. This is how both dimensions evolve independently within the bounds of compatible capabilities.

If a new implementation supports multiple capabilities, it can implement multiple interfaces. For example, an environmental controller could adjust both temperature and fan speed. That expands the set of valid pairs explicitly without adding a separate class for each combination.

## Distinguishing from Adapter and Strategy

| Pattern | Problem Solved | Handling a Sparse Matrix |
|---|---|---|
| **Bridge** | Separates two dimensions of variation so they can extend independently. | Identifies the set of compatible pairs; uses capability interfaces and checks at the assembly site. |
| **Adapter** | Makes a class with an existing interface compatible with the interface the client needs. | Wraps the legacy class and translates calls; Adapter does not decide on its own whether all business combinations are valid. |
| **Strategy** | Swaps an algorithm or policy sharing the same contract. | Selects an appropriate strategy for a context; Strategy is not meant to manage two hierarchies of abstraction and implementation. |

If there is a legacy device library with `enablePower()` instead of `turnOn()`, you can create `LegacyPlugAdapter implements Switchable` to translate the calls. Adapter makes the library satisfy the needed contract; Bridge still uses that contract to connect controllers with implementations. If you need to choose a temperature control algorithm such as `EnergySavingPolicy` or `ComfortPolicy`, that is a strategy dimension that can use Strategy inside the controller.

## Reviewing the Design Before Finalizing

When designing Bridge with a sparse matrix, verify these questions:

- Which capabilities does each abstraction require? Are there operations supported by only some implementations?
- Does each concrete implementor advertise exactly the capabilities it actually implements?
- Are invalid pairs rejected at compile time or at the composition root before business execution?
- Are any empty methods, dummy values, or `UnsupportedOperationException`s hiding an incompatible pair?
- Do compatibility rules depend on configuration or business logic, and are they placed in a single testable location?
- When adding a new abstraction or implementation, must a sweep of classes in the other dimension be modified?

A properly designed Bridge does not need to make the matrix complete. It must keep the two dimensions of variation separate, clearly express required capabilities, and permit only the combinations the system genuinely supports.
