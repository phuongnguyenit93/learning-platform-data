# Comparing a Java Bridge Example with an Adapter API Conversion Example

Bridge and Adapter can both use composition and delegation, but they solve two different design problems. **Bridge separates two dimensions of variation so abstraction and implementation can evolve independently. Adapter converts an existing interface so a client can use a component it is not yet compatible with.**

When reading Java code, do not just spot an interface field and a delegating call and jump to a design pattern conclusion. Ask why the object holds that reference: do two hierarchies need to change independently, or does a legacy API need to be converted into an interface the client expects? This lesson places two examples side by side to make their goals, structures, and selection criteria clear.

## 1. Two Different Design Problems

Suppose an application needs to send multiple types of notifications across multiple channels. Both notification types and delivery channels can be added separately. This is a Bridge problem: separate the `Notification` abstraction from the `MessageChannel` implementor, then pair variants via composition.

In another part of the application, a dashboard was written to read temperature in Celsius through a `TemperatureSource` interface. A legacy device library only provides temperature in Fahrenheit and uses a different method name. This is an Adapter problem: keep the existing library unchanged, and create a conversion class so it satisfies the interface the dashboard needs.

| Aspect | Bridge | Adapter |
|---|---|---|
| Primary problem | Two dimensions of variation are merged or need to evolve independently | Two incompatible interfaces need to work together |
| Goal | Structure the design so abstraction and implementation change separately | Convert the interface or representation of an existing component |
| Implementor / target interface | Designed as a contract for the abstraction to use | Target reflects the interface the client expects; Adaptee has an existing API |
| Wrapped object | Concrete implementor is part of a two-axis design | Adaptee is usually an existing class or library that must be integrated |
| How it extends | Add a refined abstraction or concrete implementor along either axis | Add an adapter or adjust translation to integrate another API |
| Identifying question | "Which two dimensions need to change independently?" | "How can we use this API through the interface the client is requesting?" |

## 2. Bridge Example in Java: Notification Types and Delivery Channels

The application has two dimensions of variation. The first dimension is notification type: alert and digest. The second dimension is delivery channel: email and SMS. An alert can be sent via email or SMS; a digest can also be sent via either channel.

Bridge diagram:

```mermaid
classDiagram
    class Notification {
        <<Abstraction>>
        -MessageChannel channel
        +deliver(recipient)
        #subject() String
        #body() String
    }
    class AlertNotification {
        <<Refined Abstraction>>
    }
    class DigestNotification {
        <<Refined Abstraction>>
    }
    class MessageChannel {
        <<Implementor>>
        +send(recipient, subject, body)
    }
    class EmailChannel {
        <<Concrete Implementor>>
    }
    class SmsChannel {
        <<Concrete Implementor>>
    }
    Notification <|-- AlertNotification
    Notification <|-- DigestNotification
    Notification --> MessageChannel : delegates
    MessageChannel <|.. EmailChannel
    MessageChannel <|.. SmsChannel
```

`Notification` holds a reference to the `MessageChannel` contract. `AlertNotification` and `DigestNotification` describe business content. `EmailChannel` and `SmsChannel` decide how to send over each channel. Both sides are designed to pair together.

Complete Java example:

```java
import java.util.Objects;

public class BridgeVsAdapterDemo {

    // Implementor: shared contract needed by the abstraction.
    interface MessageChannel {
        void send(String recipient, String subject, String body);
    }

    // First Concrete Implementor.
    static final class EmailChannel implements MessageChannel {
        @Override
        public void send(String recipient, String subject, String body) {
            System.out.println("EMAIL to=" + recipient
                    + " | subject=" + subject + " | body=" + body);
        }
    }

    // Second Concrete Implementor.
    static final class SmsChannel implements MessageChannel {
        @Override
        public void send(String recipient, String subject, String body) {
            System.out.println("SMS to=" + recipient + " | " + subject + ": " + body);
        }
    }

    // Abstraction: holds the implementor and coordinates delivery.
    static abstract class Notification {
        private final MessageChannel channel;

        protected Notification(MessageChannel channel) {
            this.channel = Objects.requireNonNull(channel);
        }

        protected abstract String subject();

        protected abstract String body();

        public final void deliver(String recipient) {
            channel.send(recipient, subject(), body());
        }
    }

    // Refined Abstraction: alert rules.
    static final class AlertNotification extends Notification {
        private final String message;

        AlertNotification(MessageChannel channel, String message) {
            super(channel);
            this.message = Objects.requireNonNull(message);
        }

        @Override
        protected String subject() {
            return "System Alert";
        }

        @Override
        protected String body() {
            return "[URGENT] " + message;
        }
    }

    // Refined Abstraction: digest rules.
    static final class DigestNotification extends Notification {
        private final int eventCount;

        DigestNotification(MessageChannel channel, int eventCount) {
            super(channel);
            this.eventCount = eventCount;
        }

        @Override
        protected String subject() {
            return "Activity Digest";
        }

        @Override
        protected String body() {
            return "There were " + eventCount + " events in the last period.";
        }
    }

    // Client and Target interface for the Adapter example.
    interface TemperatureSource {
        double readCelsius();
    }

    // Adaptee: legacy API that cannot or should not be modified.
    static final class LegacyWeatherStation {
        int readTemperatureFahrenheit() {
            return 77;
        }
    }

    // Adapter: translates the API and unit of measurement to the Target the client needs.
    static final class FahrenheitSensorAdapter implements TemperatureSource {
        private final LegacyWeatherStation station;

        FahrenheitSensorAdapter(LegacyWeatherStation station) {
            this.station = Objects.requireNonNull(station);
        }

        @Override
        public double readCelsius() {
            int fahrenheit = station.readTemperatureFahrenheit();
            return (fahrenheit - 32) * 5.0 / 9.0;
        }
    }

    static final class TemperatureDashboard {
        void display(TemperatureSource source) {
            System.out.printf("Temperature: %.1f °C%n", source.readCelsius());
        }
    }

    public static void main(String[] args) {
        // Bridge: combine variants along two independent axes.
        MessageChannel email = new EmailChannel();
        MessageChannel sms = new SmsChannel();

        Notification alertByEmail = new AlertNotification(email, "CPU overloaded");
        Notification alertBySms = new AlertNotification(sms, "CPU overloaded");
        Notification digestByEmail = new DigestNotification(email, 42);

        alertByEmail.deliver("ops@example.com");
        alertBySms.deliver("0901234567");
        digestByEmail.deliver("team@example.com");

        // Adapter: turn the legacy API into the Target expected by the dashboard.
        LegacyWeatherStation legacyStation = new LegacyWeatherStation();
        TemperatureSource source = new FahrenheitSensorAdapter(legacyStation);
        new TemperatureDashboard().display(source);
    }
}
```

In the Bridge part, `AlertNotification` can be paired with `EmailChannel` or `SmsChannel`. When adding `PushChannel`, we add a concrete implementor. When adding `ReminderNotification`, we add a refined abstraction. Neither change requires creating a class for every pair.

## 3. Adapter Example: Converting a Fahrenheit API to Celsius

In the Adapter part of the example, `TemperatureDashboard` only knows `TemperatureSource`. It cannot call `LegacyWeatherStation` directly because the legacy API returns an `int` Fahrenheit value via `readTemperatureFahrenheit()`.

Adapter diagram:

```mermaid
classDiagram
    class TemperatureDashboard {
        +display(source)
    }
    class TemperatureSource {
        <<Target>>
        +readCelsius() double
    }
    class FahrenheitSensorAdapter {
        <<Adapter>>
        -LegacyWeatherStation station
        +readCelsius() double
    }
    class LegacyWeatherStation {
        <<Adaptee>>
        +readTemperatureFahrenheit() int
    }
    TemperatureDashboard --> TemperatureSource : expects
    TemperatureSource <|.. FahrenheitSensorAdapter
    FahrenheitSensorAdapter --> LegacyWeatherStation : wraps
```

Roles in the example:

- `TemperatureSource` is **Target**: the interface the client needs.
- `TemperatureDashboard` is **Client**: calls only `readCelsius()`.
- `LegacyWeatherStation` is **Adaptee**: an existing component with a different API.
- `FahrenheitSensorAdapter` is **Adapter**: implements Target, holds a reference to Adaptee, and translates both the call and the unit of measurement.

The conversion is performed using the formula:

\[
C = (F - 32) \times \frac{5}{9}
\]

With a Fahrenheit value of 77, the adapter returns 25 degrees Celsius. The dashboard does not need to know this conversion formula, nor does it need to know the legacy library class.

Key point: `LegacyWeatherStation` already existed with an API we do not want to modify. The Adapter is written to make that component conform to Target. We are not creating two axes of variation (`TemperatureDashboard` and `LegacyWeatherStation`) to evolve independently; we are resolving a specific incompatibility.

## 4. Comparing Call Flows in the Two Examples

Both patterns can use a reference field and delegation, yet their call flows reflect different intents:

**Bridge:**

1. Client creates `AlertNotification` and passes in a `MessageChannel`.
2. Client calls `deliver(...)` on the abstraction.
3. Abstraction builds the content according to business rules.
4. Abstraction calls `channel.send(...)` through the implementor contract.
5. Concrete implementor sends the content using the email or SMS API.

**Adapter:**

1. Client receives a `TemperatureSource`.
2. The legacy component `LegacyWeatherStation` does not satisfy Target.
3. Client is given `FahrenheitSensorAdapter` as a `TemperatureSource`.
4. Client calls `readCelsius()`.
5. Adapter calls `readTemperatureFahrenheit()` on Adaptee and converts the result.

| Question When Reading Code | Bridge Signal | Adapter Signal |
|---|---|---|
| Why is the reference passed in? | To select an implementation variant for the abstraction | To hold the object whose API needs conversion |
| Why is the interface defined? | As a stable contract between two axes designed together | As the Target already requested by the client |
| What does the delegated method do? | Performs the underlying work for the abstraction | Translates calls, data, units, or results |
| How are variants added? | Add a class on the corresponding axis and pair with the other axis | Add or adjust an adapter for the API being integrated |
| Who does the concrete class depend on? | Concrete implementor implements the implementor contract | Adapter depends on a specific Adaptee or its API |

## 5. Do Not Confuse the Two Patterns Just Because Both Use Composition

Composition is not a sufficient signal to distinguish Bridge and Adapter. Both can hold another object in a `private final` field and invoke methods on it. The difference lies in the roles of the two objects and the reason the link was created.

In Bridge, `Notification` is designed to work with any suitable `MessageChannel`. `EmailChannel` and `SmsChannel` are not legacy APIs being patched for compatibility; they are variants designed to fulfill the implementor contract.

In Adapter, `FahrenheitSensorAdapter` must know `LegacyWeatherStation`'s API in order to translate calls. Adaptee does not need to know Target and does not need to change to serve the dashboard. Adapter sits between two interfaces that originally do not match.

A useful test is to check whether the wrapped object can be replaced with another implementation without API conversion. If all concrete implementors conform to a contract designed for the abstraction, you are looking at a Bridge structure. If each object requires a translation layer to match Target, that is Adapter.

## 6. When to Use Both Bridge and Adapter?

The two patterns are not mutually exclusive. A system can use Bridge at its primary design level and use Adapter inside a concrete implementor to integrate a legacy SDK.

For example, `Notification` depends on `MessageChannel` in a Bridge structure. If an SMS provider has an SDK with a `sendLegacyText(...)` method and its own parameter format, `SmsChannel` can use an adapter around that SDK:

```java
interface LegacySmsSdk {
    void sendLegacyText(String phone, String text, int priorityCode);
}

final class LegacySmsAdapter {
    private final LegacySmsSdk sdk;

    LegacySmsAdapter(LegacySmsSdk sdk) {
        this.sdk = Objects.requireNonNull(sdk);
    }

    void send(String recipient, String message) {
        sdk.sendLegacyText(recipient, message, 1);
    }
}

final class SmsChannelUsingLegacySdk implements MessageChannel {
    private final LegacySmsAdapter adapter;

    SmsChannelUsingLegacySdk(LegacySmsAdapter adapter) {
        this.adapter = Objects.requireNonNull(adapter);
    }

    @Override
    public void send(String recipient, String subject, String body) {
        adapter.send(recipient, subject + ": " + body);
    }
}
```

`SmsChannelUsingLegacySdk` remains a concrete implementor in Bridge because it fulfills the `MessageChannel` contract. `LegacySmsAdapter` is the Adapter class because it converts the legacy SDK's calling convention. Both appear together because they address two different boundaries.

Do not create an Adapter if the SDK already satisfies the `MessageChannel` contract directly. Likewise, do not create a Bridge just because you are wrapping a legacy SDK; if only one client needs an API conversion, an Adapter alone may suffice.

## 7. Common Wrong Choices

**Calling an Adapter a Bridge because it holds an interface.** Determine whether that interface is an Implementor designed for an abstraction or a Target already expected by the client. Having an interface field alone does not determine the pattern.

**Using Bridge merely to rename a legacy library's methods.** If the only goal is converting `readTemperatureFahrenheit()` to `readCelsius()`, Adapter describes the problem more accurately. There are no two independent axes of variation for Bridge to organize.

**Using Adapter to solve a combinatoric class explosion.** If an application has multiple notification types and multiple delivery channels changing independently, creating adapters for every pair does not address the root cause. Bridge separates the two dimensions and pairs them via composition.

**Letting the abstraction know Adaptee's concrete API.** If `TemperatureDashboard` directly calls `readTemperatureFahrenheit()`, the client class becomes coupled to the legacy library and the Adapter no longer protects the boundary.

**Putting abstraction business logic into a Bridge implementor.** `EmailChannel` should not decide whether a notification is urgent or a digest. Those rules belong to refined abstractions; the implementor only performs delivery over the channel.

**Creating an intermediate class with no clear conversion or responsibility.** An Adapter must genuinely make two APIs compatible; a Bridge must genuinely separate two dimensions of variation. A class that merely forwards calls without establishing a meaningful boundary may be unnecessary indirection.

## 8. Pattern Selection Process When Designing or Refactoring

Answer these questions in order:

1. Are there two independent dimensions of variation that need to evolve and be replaced separately? If yes, consider Bridge.
2. Is there an existing API that does not match the interface the client needs? If yes, consider Adapter.
3. Is the interface a contract designed for an abstraction, or a Target requested by a client?
4. Is the wrapped component a concrete implementor in a new structure, or an Adaptee with a legacy API requiring conversion?
5. When adding a variant, will you add a class along one axis, or have to write a new conversion class for a different API?
6. Can both patterns be used at two separate boundaries?

A quick decision guide:

| Scenario | Choice to Consider |
|---|---|
| Multiple notification types need to work with multiple delivery channels | Bridge |
| Dashboard needs to read data from a legacy sensor returning Fahrenheit | Adapter |
| Multiple report types need to be saved via multiple independent backends | Bridge |
| Third-party library API differs in method names and data types from internal interface | Adapter |
| A Bridge concrete implementor must call an incompatible SDK | Bridge at the main structure, Adapter inside the implementor |

Bridge organizes two dimensions of variation already identified in the design; Adapter converts an existing component to match the required interface. When examining a Java example, distinguish them by the goal of the link and the direction of dependencies rather than relying solely on composition or delegation syntax.
