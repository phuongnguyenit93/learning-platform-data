# Identifying Scenarios That Need Adapter Without Bridge's Two Hierarchies

## Problem: Incompatible Interfaces Do Not Automatically Require Bridge

When integrating a legacy library or a vendor service, the client may need a different interface from the one an existing component provides. For example, an application needs to read temperature in Celsius, while a legacy sensor library only returns Fahrenheit. This is an **interface incompatibility** problem. An Adapter class can wrap the legacy library and convert calls and data to the contract the client expects.

In this situation, the **Bridge** pattern is usually not yet needed. Bridge solves a different structural problem: two dimensions of variation need to evolve independently—one on the abstraction side and one on the implementation side. If there is only one stable abstraction and it needs to be connected to an incompatible API, adding two hierarchies can make the design more complex than required.

Distinguish the design questions:

- **Adapter:** "How can we use an existing component through the interface the client expects?"
- **Bridge:** "How can two dimensions of variation—abstraction and implementation—expand independently?"

Adapter can use composition and delegation just like Bridge, yet sharing composition does not give the two patterns the same intent. The decision depends on the problem to be solved and the number of dimensions of variation that actually exist.

After this lesson, you will be able to:

- Recognize signs that a legacy API is incompatible with the interface a client needs.
- Use Adapter to convert interfaces, data units, or calling conventions.
- Explain why a stable client with a single integration point does not need Bridge's two hierarchies.
- Recognize when the number of abstractions and backends grows to the point where Bridge becomes useful.
- Combine Adapter and Bridge when a system needs both legacy API conversion and separation of two dimensions of variation.

## A Scenario Suitable for Adapter

Suppose a weather forecasting application has a `TemperatureReader` interface that returns temperature in Celsius. A legacy sensor library provides a `LegacyThermometer` class with a `readFahrenheit()` method. The client cannot call the legacy library directly because:

- Method name and meaning differ from the contract the application uses.
- Units of measurement differ.
- The library class belongs to a third party, so the application cannot modify its source code.

We need a conversion class:

| Component | Role | Responsibility |
| --- | --- | --- |
| `TemperatureReader` | Target interface | Contract the application expects: read Celsius. |
| `LegacyThermometer` | Adaptee | Existing API: read Fahrenheit. |
| `FahrenheitThermometerAdapter` | Adapter | Calls the legacy API, converts Fahrenheit to Celsius, and returns according to the target contract. |
| `WeatherDashboard` | Client | Uses only `TemperatureReader`. |

There is only one primary need: making an existing API fit the client contract. There are no multiple independent abstraction types needing extension, nor a diverse family of backends managed as a separate dimension of variation. Adapter is sufficient.

## Java: Using an Object Adapter to Wrap a Legacy API

In Java, an object Adapter commonly uses composition: the adapter holds a reference to the adaptee and delegates calls after converting data.

```java
import java.util.Objects;

public class AdapterWithoutBridgeExample {
    // Target: interface the application wants to use.
    interface TemperatureReader {
        double readCelsius();
    }

    // Adaptee: legacy library, cannot or should not be modified.
    static final class LegacyThermometer {
        private final double currentFahrenheit;

        LegacyThermometer(double currentFahrenheit) {
            this.currentFahrenheit = currentFahrenheit;
        }

        public double readFahrenheit() {
            return currentFahrenheit;
        }
    }

    // Adapter: converts the adaptee's API and unit of measurement to Target.
    static final class FahrenheitThermometerAdapter
            implements TemperatureReader {
        private final LegacyThermometer adaptee;

        FahrenheitThermometerAdapter(LegacyThermometer adaptee) {
            this.adaptee = Objects.requireNonNull(adaptee, "adaptee");
        }

        @Override
        public double readCelsius() {
            double fahrenheit = adaptee.readFahrenheit();
            return (fahrenheit - 32.0) * 5.0 / 9.0;
        }
    }

    // Client depends only on Target, unaware of the legacy library.
    static final class WeatherDashboard {
        private final TemperatureReader temperatureReader;

        WeatherDashboard(TemperatureReader temperatureReader) {
            this.temperatureReader = Objects.requireNonNull(temperatureReader);
        }

        public void showCurrentTemperature() {
            System.out.printf(
                    "Current temperature: %.1f C%n",
                    temperatureReader.readCelsius());
        }
    }

    public static void main(String[] args) {
        LegacyThermometer legacySensor = new LegacyThermometer(77.0);
        TemperatureReader adapter =
                new FahrenheitThermometerAdapter(legacySensor);

        WeatherDashboard dashboard = new WeatherDashboard(adapter);
        dashboard.showCurrentTemperature();
    }
}
```

The output is `25.0 C`. `WeatherDashboard` does not know Fahrenheit exists. It only calls `readCelsius()` under the `TemperatureReader` contract. The Adapter retains responsibility for understanding the legacy API and converting units.

This is an Adapter because `FahrenheitThermometerAdapter` converts an existing interface into the interface the client needs. There is no need for `AbstractDashboard`, `RefinedDashboard`, `AbstractSensor`, or parallel hierarchies just to perform this conversion.

## Reading the Call Flow and Responsibilities

```mermaid
sequenceDiagram
    participant C as WeatherDashboard
    participant A as FahrenheitThermometerAdapter
    participant L as LegacyThermometer
    C->>A: readCelsius()
    A->>L: readFahrenheit()
    L-->>A: 77.0 F
    A->>A: Convert to Celsius
    A-->>C: 25.0 C
```

The call flow has only one conversion path:

1. Client calls the method defined by the target interface.
2. Adapter calls the adaptee using its original API.
3. Adapter converts units or data structures.
4. Adapter returns the result according to the target contract.

The client does not need to know which library the adaptee comes from. The Adapter can be replaced with another class implementing `TemperatureReader` if a new sensor later returns Celsius directly.

## Signs That Bridge Is Not Needed Yet

The following signs usually indicate that a standalone Adapter is the right choice:

- There is a relatively stable target interface that the client already uses.
- The problem centers on a legacy API or a group of incompatible APIs that need conversion.
- The Adapter mainly renames methods, reorders parameters, or converts units, data types, or error conventions.
- There are no multiple abstraction types with distinct policies that need independent extension.
- There is no family of implementations that must combine with multiple abstraction types.
- When another legacy API is added, only a corresponding Adapter needs to be added; the client keeps using the same target interface.

Practical examples:

| Need | Adapter Usually Suffices Because |
| --- | --- |
| Wrapping a legacy logging library to implement `ApplicationLogger` | Only methods and log levels need conversion. |
| Converting a date-time API returning timestamps to an interface using `Instant` | The problem is converting time types and units. |
| Integrating a legacy payment SDK into the application's `PaymentGateway` | Adapter translates request/response and error codes to the internal contract. |
| Wrapping a callback-only storage library to provide a synchronous or asynchronous interface as needed | Adapter coordinates the invocation style and translates results to the client contract. |
| Integrating a Fahrenheit sensor into a Celsius-based application | Adapter converts units and interface. |

A system can have multiple Adapters and still not need Bridge. The number of Adapters does not automatically prove there are two independent dimensions of variation. You must examine whether the abstraction types actually change independently from the backends.

## When Does Bridge Start Adding Value?

Bridge becomes useful when requirements move beyond a single interface conversion point. For example, a device application evolves into a control platform:

- Multiple abstraction types: `BasicRemote`, `AdvancedRemote`, `VoiceRemote`.
- Multiple implementation types: TV, Radio, Projector, smart home devices.
- Each side can be extended for its own reasons.
- Each remote type needs to work with multiple compatible devices.

At that point, merely creating an Adapter per device can still leave the problem of pairing remote types with each device type. Bridge separates the two dimensions into two hierarchies and connects them through an implementor reference.

| Question | Adapter | Bridge |
| --- | --- | --- |
| Primary problem | Existing interface does not fit the interface the client needs | Two dimensions of variation need to evolve independently |
| Core structure | Target, Adapter, Adaptee | Abstraction, RefinedAbstraction, Implementor, ConcreteImplementor |
| Needs two independent hierarchies? | No | Usually yes, when both dimensions need extension |
| Who decides how conversion happens? | Adapter | ConcreteImplementor implements the contract; abstraction uses it |
| Example | Converting a Fahrenheit API to Celsius | Multiple control surfaces operating multiple device types |

Do not choose Bridge just because there is one interface and one implementing class. Most interface-oriented applications have that relationship. There must be a clear reason to separate two dimensions of variation and a need to combine independent variants.

## Extended Example: Adapter Can Be a ConcreteImplementor of Bridge

Adapter and Bridge are not mutually exclusive. When a system genuinely needs Bridge but a legacy backend has an incompatible interface, we can use an Adapter as a concrete implementor.

For example, the control platform has `Device` as the implementor. Remotes use this contract. A new TV with a compatible API can implement `Device` directly; a legacy Radio with a different API can be wrapped with `LegacyRadioAdapter`:

```java
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

// Adaptee: legacy API with different names and conventions.
final class LegacyRadio {
    void enableReceiver() { /* call legacy device */ }
    void disableReceiver() { /* call legacy device */ }
    boolean receiverIsRunning() { return false; }
}

// Adapter that also serves as a Bridge ConcreteImplementor.
final class LegacyRadioAdapter implements Device {
    private final LegacyRadio legacyRadio;

    LegacyRadioAdapter(LegacyRadio legacyRadio) {
        this.legacyRadio = java.util.Objects.requireNonNull(legacyRadio);
    }

    @Override
    public void powerOn() {
        legacyRadio.enableReceiver();
    }

    @Override
    public void powerOff() {
        legacyRadio.disableReceiver();
    }

    @Override
    public boolean isPoweredOn() {
        return legacyRadio.receiverIsRunning();
    }
}
```

In this combined structure:

- `RemoteControl` and its refined abstractions form the abstraction dimension of Bridge.
- `Device` is the implementor contract.
- `LegacyRadioAdapter` translates the legacy Radio API to `Device`, while serving as a concrete implementor.
- Remotes do not know the Radio uses a legacy API named `enableReceiver()`.

Add Bridge only when remote types and device types truly need to evolve independently. If the application has only one client calling `Device` and one legacy Radio needing interface conversion, a standalone Adapter remains enough.

## How to Make the Decision

Answer these questions in order:

1. **Does the client already have a desired interface?** If yes, identify which parts of the current API are incompatible with that interface.
2. **Do you need to convert an existing component?** If it mainly involves renaming, reordering parameters, or converting data, units, or error conventions, start with Adapter.
3. **Are there multiple abstraction types with distinct high-level behavior?** If not, there is no clear reason to create an abstraction hierarchy.
4. **Are there multiple implementation types that must combine with multiple abstractions?** If not, Bridge may be redundant structure.
5. **Do the two dimensions have independent reasons to change?** If yes, evaluate Bridge. If there is only an interface mismatch, Adapter is usually better suited.
6. **Can Adapter be used inside Bridge?** If both separating two dimensions and integrating a legacy API are needed, use Adapter as a concrete implementor.

```mermaid
flowchart TD
    A[Client needs to use an API or backend] --> B{Is the existing API compatible?}
    B -->|Yes| C[Use directly via a suitable interface]
    B -->|No| D{Only interface conversion needed?}
    D -->|Yes| E[Use Adapter]
    D -->|No| F{Are there two independent dimensions of variation?}
    F -->|No| G[Design an appropriate abstraction or facade]
    F -->|Yes| H[Use Bridge]
    H --> I{Is the legacy backend still incompatible?}
    I -->|Yes| J[Place Adapter on the ConcreteImplementor side]
    I -->|No| K[ConcreteImplementor implements directly]
```

This diagram is an analytical guide, not a rigid rule. A system may have more than two reasons to change, or constraints that prevent introducing a new class hierarchy. Identify real needs and keep the simplest structure that satisfies them.

## Questions to Check Before Creating a Bridge

| Question | If the Answer Is "No" |
| --- | --- |
| Are there multiple abstraction variants that need independent extension? | One client interface and an Adapter may suffice. |
| Are there multiple implementation variants interchangeable behind the same contract? | One concrete implementation may be enough. |
| Is there a need to combine multiple abstractions with multiple implementations? | There is not yet a clear reason to create two hierarchies. |
| Do the two dimensions have different reasons to change? | Splitting into Bridge may add unnecessary indirection. |
| Does Adapter completely resolve the current incompatibility? | If yes, stop at Adapter until the need for independent extension emerges. |

Do not create a Bridge to anticipate an unproven future. When a new dimension actually emerges, you can refactor from an Adapter or simpler structure to Bridge by extracting the implementor contract and introducing that reference into the abstraction.

## Testing Adapter and the Boundary with Bridge

For the thermometer example, key tests include:

1. Adapter converts 32°F to 0°C.
2. Adapter converts 77°F to 25°C.
3. Adapter rejects a `null` adaptee on construction.
4. Client calls only `TemperatureReader.readCelsius()` and does not depend on `LegacyThermometer`.
5. Replacing Adapter with an implementation that reads Celsius directly requires no changes to `WeatherDashboard`.

With Bridge, additional tests must prove the two dimensions combine independently: the same refined abstraction runs with multiple concrete implementors, and one concrete implementor can serve multiple compatible refined abstractions. If the system does not yet have those variants, do not write combinatoric tests just to justify an unnecessary Bridge.

## Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using Bridge for a legacy API that only needs conversion | Adds base classes and indirection without benefit | Use an Adapter implementing the target interface. |
| Calling the legacy API directly from multiple clients | Conversion logic is duplicated and clients couple to the library | Place one Adapter at the integration boundary. |
| Putting client business policies inside the Adapter | Adapter accumulates unrelated responsibilities | Only convert interface and data representation; keep policies in the client or domain service. |
| Assuming multiple Adapters mean Bridge is required | Number of Adapters is mistaken for number of dimensions of variation | Check whether multiple independent abstractions must combine with multiple implementations. |
| Using Adapter to mask semantic differences that cannot be converted safely | Client gets wrong behavior even though interfaces look aligned | Define limits, throw unsupported errors, or adjust the target contract. |
| Not defining who owns the adaptee | Risk of premature closing or resource leaks | Specify whether Adapter borrows or owns the adaptee and who closes it. |

## Pattern Selection Checklist

- [ ] Client has a clear target interface.
- [ ] Existing component is incompatible in method names, parameters, data, or conventions.
- [ ] Adapter can convert without distorting semantics.
- [ ] Not creating abstraction and implementation hierarchies when there is only one integration point.
- [ ] Verified whether two dimensions of variation truly need to evolve independently.
- [ ] If both patterns are needed, Adapter is placed on the implementor side and Bridge keeps the responsibility of separating the two dimensions.
- [ ] Adaptee lifecycle and ownership are clearly specified.

When the problem is simply that an existing API does not match the interface the client expects, Adapter solves it directly with a conversion class. Bridge is only needed when both abstraction and implementation have variants that must evolve independently. Distinguishing these two needs preserves necessary extensibility without adding hierarchies that serve no real purpose.
