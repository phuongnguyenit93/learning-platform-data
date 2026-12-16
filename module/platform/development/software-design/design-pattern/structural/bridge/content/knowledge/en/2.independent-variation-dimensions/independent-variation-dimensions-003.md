# Distinguishing Two Dimensions of Variation from Ordinary Configuration Properties

In the **Bridge** design pattern, two dimensions of variation are two groups of concepts that can be extended and replaced independently. One dimension describes the **abstraction** (the concept or business capability that application code wants to use); the other describes the **implementation** (how the underlying operations of that concept are carried out). Bridge connects the two dimensions with composition: the abstraction holds a reference to an implementation interface and delegates appropriate operations to that interface.

The key distinction is that **not every changeable property is a dimension of variation**. A configuration value such as timeout duration, color, or retry count usually just adjusts data or parameters of a single execution approach. A dimension of variation exists when there are multiple ways to fulfill the same role, each following a stable behavioral contract and capable of evolving independently of the other dimension.

## 1. What Are Two Dimensions of Variation in Bridge?

Consider a notification system. The application has multiple notification types: basic notifications, urgent alerts, and reminders. At the same time, the system has multiple delivery channels: email, SMS, and push notifications.

These two groups answer two different questions:

- **Abstraction:** Which type of notification does the application want to send, and how does the business logic of that type work?
- **Implementation:** Through which mechanism is the notification delivered to the recipient?

The notification type does not dictate whether email or SMS must be used. Conversely, the delivery channel does not determine whether the notification is an urgent alert or a reminder. Therefore, the two groups can be combined in many ways.

```mermaid
flowchart TB
    subgraph A[Abstraction dimension]
        N[Notification]
        N --> B[BasicNotification]
        N --> U[UrgentNotification]
        N --> R[ReminderNotification]
    end
    subgraph I[Implementation dimension]
        C[MessageChannel]
        C --> E[EmailChannel]
        C --> S[SmsChannel]
        C --> P[PushChannel]
    end
    B -. holds reference .-> C
    U -. holds reference .-> C
    R -. holds reference .-> C
```

In the diagram, notification classes do not inherit from individual channel classes. Each notification holds a `MessageChannel` object through an interface. When adding a new notification type, we extend the abstraction dimension. When adding a new delivery channel, we extend the implementation dimension. As long as the contract between the two dimensions remains stable, there is no need to create a separate class for each pair.

## 2. How Does a Dimension of Variation Differ from a Configuration Property?

A configuration property is usually a value read from a configuration file, environment variable, database, or admin UI. That value can influence behavior, but by itself it does not necessarily represent a role with multiple implementations.

Examples in the notification system:

| Element | Typical Nature | Reason |
|---|---|---|
| `timeoutSeconds = 5` | Configuration property | A timing parameter for the send operation. |
| `retryCount = 3` | Configuration property | Adjusts the retry limit of a mechanism. |
| `language = "vi"` | Configuration property | Selects language data when differences are limited to text content. |
| Email, SMS, Push | Implementation dimension | Each channel has its own delivery mechanism while fulfilling the message delivery contract. |
| Basic, urgent, reminder notifications | Abstraction dimension | Each type has its own business meaning and rules, independent of the delivery channel. |

The difference does not lie in whether a value is configured externally. A setting `channel = "SMS"` may be used to select `SmsChannel`, yet the string `"SMS"` is only a **selection value**; the family of `MessageChannel` classes is the dimension of variation. Configuration helps choose one member within that dimension.

### Signs of a True Dimension of Variation

A group of choices is likely a dimension of variation when several of the following signs hold:

1. **Shared role or contract:** The choices can all be used at the same point in the program. For instance, every `MessageChannel` provides the `deliver` operation.
2. **Distinct behavior:** Each choice fulfills the role differently, rather than merely substituting a number or text string.
3. **Independent reason to change:** The email channel can change providers or protocols without altering urgent alert rules.
4. **Combinable with the other dimension:** One notification type can use multiple channels; one channel can serve multiple notification types.
5. **Independently testable and extensible:** A delivery channel can be tested against its contract, and notification business logic can be tested with a mock channel.

Not every sign needs to appear at maximum intensity. However, if a group consists only of simple data values without distinct behavior or a contract, splitting it into an implementation hierarchy usually adds structure without commensurate benefit.

### Can a Property Become a Dimension of Variation?

Yes, depending on the responsibility it represents. For instance, `language = "vi"` is just configuration if the system looks up a Vietnamese message bundle. But if the application needs multiple document formatting engines—each handling layout, fonts, and publishing rules under a shared contract—those engines can form an implementation dimension.

Therefore, classify by **role and behavior in the design**, not solely by property name or where the value is stored. A configuration property can select an implementation; that does not turn every configuration property into a dimension of variation.

## 3. Java Example: Separating Notification Types from Delivery Channels

First, define the implementation contract. This interface describes only the operation of delivering content to a recipient; it contains no business rules for specific notification types.

```java
import java.util.Objects;

interface MessageChannel {
    void deliver(String recipient, String title, String body);
}
```

Concrete implementations handle the details of each channel:

```java
class EmailChannel implements MessageChannel {
    @Override
    public void deliver(String recipient, String title, String body) {
        System.out.printf("Email to %s | %s: %s%n", recipient, title, body);
    }
}

class SmsChannel implements MessageChannel {
    @Override
    public void deliver(String recipient, String title, String body) {
        System.out.printf("SMS to %s | %s: %s%n", recipient, title, body);
    }
}

class PushChannel implements MessageChannel {
    @Override
    public void deliver(String recipient, String title, String body) {
        System.out.printf("Push to %s | %s: %s%n", recipient, title, body);
    }
}
```

Next, the abstraction holds a `MessageChannel`. Subclasses define the meaning and content preparation for each notification type.

```java
abstract class Notification {
    private final MessageChannel channel;

    protected Notification(MessageChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    protected final void deliver(String recipient, String title, String body) {
        channel.deliver(recipient, title, body);
    }

    public abstract void sendTo(String recipient, String message);
}

class BasicNotification extends Notification {
    BasicNotification(MessageChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String message) {
        deliver(recipient, "Notification", message);
    }
}

class UrgentNotification extends Notification {
    UrgentNotification(MessageChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String message) {
        deliver(recipient, "[URGENT]", message);
    }
}

class ReminderNotification extends Notification {
    ReminderNotification(MessageChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String message) {
        deliver(recipient, "Reminder", message);
    }
}
```

We can combine the two dimensions at object instantiation time:

```java
public class NotificationExample {
    public static void main(String[] args) {
        Notification urgentByEmail =
            new UrgentNotification(new EmailChannel());

        Notification reminderBySms =
            new ReminderNotification(new SmsChannel());

        Notification urgentByPush =
            new UrgentNotification(new PushChannel());

        urgentByEmail.sendTo("ops@example.com", "Server requires inspection.");
        reminderBySms.sendTo("0900000000", "Meeting starts in 10 minutes.");
        urgentByPush.sendTo("device-42", "Service is experiencing an outage.");
    }
}
```

`UrgentNotification` does not need to know how email, SMS, or push works. `SmsChannel` likewise does not need to know whether the content being sent is a reminder or an alert. Each side depends only on the other's shared contract.

In the example, changing the delivery channel for the same notification type simply requires passing a different implementation when creating the object:

```java
Notification urgentBySms = new UrgentNotification(new SmsChannel());
Notification urgentByEmail = new UrgentNotification(new EmailChannel());
```

If the application needs to swap channels within the lifecycle of the same object, a controlled implementation-replacement mechanism can be designed. However, constructor injection as shown above is generally easier to understand and safer: each object has an explicit dependency that remains immutable after construction.

## 4. Why Not Create a Class for Every Pair?

Suppose there are `m` notification types and `n` delivery channels. If inheritance is used to represent every combination, the number of concrete classes can grow according to the product `m × n`: `UrgentEmailNotification`, `UrgentSmsNotification`, `UrgentPushNotification`, `ReminderEmailNotification`, and so on.

When adding a notification type, we may have to create classes for every channel. When adding a channel, we may have to create classes for every notification type. Two independent reasons to change become coupled in the same inheritance tree.

With Bridge, we organize classes along each dimension: `m` abstraction types and `n` implementations. The number of combinations may still be `m × n`, yet there is no need to define a new class for every combination. Objects are paired via composition when the application needs them.

This does not mean Bridge always reduces total complexity. Separate interfaces and classes must be maintained for both dimensions. Bridge pays off when both dimensions are expected to expand independently and there are many useful combinations. If a system has only one notification type and one fixed delivery channel, the extra abstraction and implementation layers may be over-engineering.

## 5. Placing Configuration in the Right Spot

Configuration remains useful in a Bridge design. For example, an application can read `notification.channel` from configuration to choose the appropriate implementation. Reading configuration and instantiating objects should reside in the application's composition root, a factory, or a dependency injection container.

```java
// Illustrates the object assembly site; channelName is read from configuration.
MessageChannel channel = switch (channelName) {
    case "email" -> new EmailChannel();
    case "sms"   -> new SmsChannel();
    case "push"  -> new PushChannel();
    default -> throw new IllegalArgumentException(
        "Unsupported delivery channel: " + channelName
    );
};

Notification notification = new UrgentNotification(channel);
```

In this snippet:

- `channelName` is configuration data used to select an implementation.
- `MessageChannel` is the contract of the implementation dimension.
- `EmailChannel`, `SmsChannel`, and `PushChannel` are concrete variants of that dimension.
- `UrgentNotification` is a variant of the abstraction dimension.

Putting `switch` branches inside every notification class would force each class to know the list of channels and their instantiation details. Whenever a new channel is added, multiple classes would have to be modified. Centralizing assembly in one place helps both dimensions stay independent.

## 6. Distinguishing Bridge from Strategy and Adapter

All three patterns can use composition and delegation, yet they solve different design problems.

| Pattern | Primary Design Question | Focus |
|---|---|---|
| **Bridge** | Which two conceptual dimensions need to change independently? | Separates abstraction from implementation so both hierarchies can extend separately. |
| **Strategy** | Are there multiple interchangeable algorithms for the same behavior? | Encapsulates each algorithm behind an interface and lets a context use one strategy. |
| **Adapter** | How do we use a class whose interface is incompatible with the interface the client expects? | Converts an interface so two existing components can work together. |

Examples:

- If a system only needs to swap shipping fee calculation algorithms among `StandardPricing`, `ExpressPricing`, and `MemberPricing`, Strategy is usually the direct choice: the context uses one algorithm at a time.
- If an application has multiple notification types and multiple delivery channels, and both groups need to evolve independently, Bridge models those two dimensions.
- If a legacy SMS provider exposes `sendText(number, text)` while the system requires `MessageChannel.deliver(recipient, title, body)`, an Adapter can translate calls from the new interface to the legacy API.

Bridge and Strategy can look similar in that the abstraction delegates to an interface. Look at the variation structure: Strategy usually focuses on replacing an algorithm or policy for a single responsibility; Bridge proactively separates two hierarchies with distinct reasons to change. Adapter focuses on interface compatibility. These patterns can be combined: a `LegacySmsAdapter` can still serve as an implementation behind Bridge.

## 7. Decision Process for Whether to Use Bridge

When designing software with multiple choices, proceed step by step:

1. **List reasons to change.** Note which parts change due to business rules and which change due to technology or execution mechanisms.
2. **Group by role.** Identify choices that can substitute for one another at the same point and define a shared behavioral contract.
3. **Check independence.** Ask whether one group can be added, modified, or replaced without forcing the other group to change.
4. **Distinguish data from behavior.** Numbers, strings, and on/off flags should usually be configuration parameters. Introduce interfaces and hierarchies only when there is genuinely a role with multiple implementations.
5. **Estimate the number of combinations.** If many variants across two groups must be combined, Bridge can avoid creating a class for each pair.
6. **Assemble at the application boundary.** Use constructor injection, factories, or dependency injection to pick the implementation. Avoid letting the abstraction instantiate concrete implementations itself.
7. **Test each dimension separately.** Test abstraction rules with a fake implementation; test each implementation against the shared contract.

A practical check is to try adding a new variant. If adding `PushChannel` forces edits to `UrgentNotification`, `ReminderNotification`, and `BasicNotification`, the two dimensions are still tightly coupled. If you only need to add a class implementing `MessageChannel` and wire it up in the composition root, the Bridge boundary is clear.

## 8. Common Design Mistakes

- **Treating every configuration property as a hierarchy:** Creating `TimeoutProvider`, `RetryCountProvider`, or similar interfaces for simple values makes the system harder to read and configure.
- **Putting conditional branches inside the abstraction:** When a business class checks `if (channel == "sms")` or calls an email API directly, the abstraction knows too much about the implementation.
- **Creating a class per combination:** Classes such as `UrgentEmailNotification` and `UrgentSmsNotification` bundle two reasons to change into the same class.
- **Introducing Bridge when only one dimension needs to vary:** If you only need to swap an algorithm for one responsibility, Strategy can be simpler. If there is only one fixed implementation with no need to extend, a separate abstraction may be unnecessary.
- **Putting business logic into the implementation:** `SmsChannel` should not decide which notifications are urgent. That rule belongs to the abstraction or business domain.
- **Letting the abstraction depend on concrete classes:** If `UrgentNotification` instantiates `new SmsChannel()` itself, changing channels will force modifying the notification class. Depend on an interface and pass the implementation from the outside.

## 9. Self-Check

**Scenario A:** An email service has settings `host`, `port`, `timeoutSeconds`, and `retryCount`. Do these values themselves form a Bridge dimension of variation?

**Suggested Answer:** Usually no. They are configuration parameters of a single email implementation. Only when the system has multiple distinct delivery mechanisms sharing a common contract—such as email, SMS, and push—is there a basis for identifying an implementation dimension.

**Scenario B:** A reporting system has multiple report types (financial, operational) and multiple export formats (PDF, HTML, CSV). Can this be viewed as two dimensions?

**Suggested Answer:** Possibly, if report types contain distinct business rules and each format exporter can evolve independently, while a single report type can be exported in multiple formats. In that case, the abstraction can be `Report` and the implementation `ReportExporter`. If formats are merely a simple option inside a fixed library without independent extension needs, a setting or export function may suffice.

**Scenario C:** An application must call a legacy library whose interface is incompatible with the internal interface. Should Bridge be used?

**Suggested Answer:** The immediate problem is interface conversion, so Adapter is typically more appropriate. An Adapter can sit behind a Bridge if the system also needs multiple interchangeable implementations.

Before choosing Bridge, make sure you can clearly answer three questions: **what are the two groups of variants, what contract does each group have, and why do they need to vary independently?** If the answers are not clear, you may only be looking at multiple configuration properties or data values rather than two dimensions of variation.
