# Signs to Consider Bridge and Cases Where a Simpler Design Suffices

Bridge is a structural design pattern used when a concept has **two independent dimensions of variation**. This pattern separates the abstraction (the interface and behavior that callers work with) from the implementation (how that behavior is carried out), then joins the two parts through composition. As a result, each dimension can evolve without forcing the other dimension to generate corresponding subclasses.

However, merely having an interface and a class that uses it is not enough to conclude that Bridge is needed. Bridge's value emerges when both sides genuinely need to vary independently and combining variants is making the design hard to extend. If a system has only one dimension of change with few stable cases, a straightforward design is usually easier to understand and maintain.

## 1. Identifying Two Dimensions of Variation

Start by finding two distinct questions within the same business domain:

- **What is the object or abstraction?** For example: urgent notification, reminder; report; basic remote control, advanced remote control.
- **How is that object realized?** For example: sent via email, SMS, or push notification; stored on disk or stored on a cloud service.

If the two answers can change independently, you have two candidate dimensions for Bridge. For instance, an urgent notification remains an urgent notification whether sent via email or SMS; an email channel can also deliver many different kinds of notifications.

When inheritance is used to represent both dimensions simultaneously, the number of combined classes can grow as the product of the variants. With three notification types and three delivery channels, the design can be pushed toward nine classes such as `EmailUrgentNotification`, `SmsUrgentNotification`, `EmailReminderNotification`, `SmsReminderNotification`, and similar ones. Adding a new notification type requires creating classes for every channel; adding a new channel requires creating classes for every notification type.

Bridge separates those two axes:

```mermaid
classDiagram
    class Notification {
        <<Abstraction>>
        -MessageChannel channel
        +deliver()*
    }
    class UrgentNotification {
        <<Refined Abstraction>>
        +deliver()
    }
    class ReminderNotification {
        <<Refined Abstraction>>
        +deliver()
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
    Notification <|-- UrgentNotification
    Notification <|-- ReminderNotification
    Notification *--> MessageChannel
    MessageChannel <|.. EmailChannel
    MessageChannel <|.. SmsChannel
```

`Notification` is the abstraction; `UrgentNotification` and `ReminderNotification` are refined abstractions. `MessageChannel` is the implementor; `EmailChannel` and `SmsChannel` are concrete implementations. The abstraction holds a reference to the implementor and delegates notification delivery to it.

## 2. Signs That Bridge Is Worth Considering

### Two Dimensions of Change Have Separate Reasons to Exist

This is the most important sign. For instance, the business team can add new notification types without the integration team changing how messages are sent; at the same time, the integration team can add new delivery channels without editing the logic of each notification type. These two groups of requirements have different cadences of change and different responsibilities.

If every variant always appears as a fixed pair—for example, a notification type only ever has a single delivery channel and the two parts are always released together—splitting into two axes may not yield significant benefit.

### Combined Classes Multiply Quickly or Contain Much Duplicated Code

Inspect the inheritance tree and class names. Names combining two attributes such as `EmailUrgentNotification`, `SmsUrgentNotification`, `EmailReminderNotification`, `SmsReminderNotification` can indicate that two dimensions are being merged into one hierarchy. If adding a value in one dimension requires creating multiple classes in the other, the design is suffering from combinatorial explosion.

Simply having many classes does not automatically mean Bridge is required. What to watch for is whether classes duplicate structure or force two independent kinds of change to be edited together.

### Adding One Variant Often Triggers Editing Many Unrelated Classes

Another sign is that every time a new implementation is added, developers must update all abstraction classes; or every new abstraction must copy wiring logic for each implementation. This widens the blast radius of changes and increases the risk of missing a combination.

Bridge helps confine changes along the right axis: adding a new `MessageChannel` affects mainly the implementor side; adding a new `Notification` type affects mainly the abstraction side. Both sides still adhere to a shared contract, without creating a class for every pair.

### Need to Select the Implementation via Configuration or at Object Creation

If the application needs to choose how work is executed based on environment, configuration, device, or user request, composition provides a clear connection point. For example, the same urgent notification can be sent via `EmailChannel` when long content is needed or `SmsChannel` when quick alerting is needed.

Bridge allows swapping the implementation by passing a different implementor when creating the object. Hot-swapping the implementation on a live object only exists if the design adds an appropriate replacement mechanism; it is not an automatic capability Bridge always provides.

### Both Sides Need to Be Tested and Reused Separately

When an abstraction can be tested with a fake implementor, or one implementor can serve multiple abstractions, separating the two sides makes testing more focused. For example, `UrgentNotification` can be tested using a fake `MessageChannel` to verify outgoing content without connecting to real email or SMS services. This is an added benefit; it is meaningful only when the abstraction/implementation boundary reflects real responsibilities in the system.

## 3. Java Example: Separating Notification Type from Delivery Channel

Suppose an application has two notification types and two delivery channels. If one class is created per pair, every change increases the number of combined classes. We can use Bridge to keep notification types and delivery channels in two separate hierarchies. The `MessageChannel` contract accepts a recipient, subject, and generic body; each channel decides how to forward that data to its corresponding service.

```java
import java.util.Objects;

interface MessageChannel {
    void send(String recipient, String subject, String body);
}

final class EmailChannel implements MessageChannel {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.println("EMAIL to " + recipient + " | " + subject + ": " + body);
    }
}

final class SmsChannel implements MessageChannel {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.println("SMS to " + recipient + ": " + subject + " - " + body);
    }
}

abstract class Notification {
    private final MessageChannel channel;
    private final String recipient;

    protected Notification(MessageChannel channel, String recipient) {
        this.channel = Objects.requireNonNull(channel);
        this.recipient = Objects.requireNonNull(recipient);
    }

    protected final void send(String subject, String body) {
        channel.send(recipient, subject, body);
    }

    public abstract void deliver();
}

final class UrgentNotification extends Notification {
    private final String message;

    UrgentNotification(MessageChannel channel, String recipient, String message) {
        super(channel, recipient);
        this.message = message;
    }

    @Override
    public void deliver() {
        send("Urgent Notification", message);
    }
}

final class ReminderNotification extends Notification {
    private final String task;

    ReminderNotification(MessageChannel channel, String recipient, String task) {
        super(channel, recipient);
        this.task = task;
    }

    @Override
    public void deliver() {
        send("Task Reminder", "You need to complete: " + task);
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        Notification urgentByEmail = new UrgentNotification(
                new EmailChannel(), "an@example.com", "Server needs inspection");
        Notification urgentBySms = new UrgentNotification(
                new SmsChannel(), "+84901234567", "Server is experiencing an issue");
        Notification reminderByEmail = new ReminderNotification(
                new EmailChannel(), "binh@example.com", "submit weekly report");

        urgentByEmail.deliver();
        urgentBySms.deliver();
        reminderByEmail.deliver();
    }
}
```

`UrgentNotification` only describes the content and delivery rules of an urgent notification. It does not need to know whether the channel calls an email or SMS API. Likewise, `EmailChannel` does not need to know whether its caller is an urgent notification or a reminder; it simply implements the `MessageChannel` contract.

We can pair `UrgentNotification` or `ReminderNotification` with `EmailChannel` or `SmsChannel`. With two notification types and two channels, we get four combinations without four combined subclasses. When adding `DigestNotification`, we add one abstraction; when adding `PushChannel`, we add one implementor. Because the sending contract accepts generic data, existing channels do not have to be edited simply because a new notification type is added.

In this example, `channel` is `final`, so the implementation is chosen when creating the notification. If business requirements call for changing the channel after the object exists, a replacement method or separate configuration mechanism can be designed; add that capability when a real need arises.

## 4. When a Simpler Design Suffices

Bridge introduces extra interfaces, classes, references, and a delegation step. Those parts carry comprehension and maintenance costs. If the problem has not materialized yet, introducing Bridge early can make the design harder to follow.

| Situation | Design Usually Sufficient | Reason |
|---|---|---|
| Only one dimension of variation | One interface with a few implementations, or simple inheritance | There are not two independent axes needing separation |
| Only one implementation and no extension pressure | One class directly performing the behavior | Adding an implementor interface may just create an extra middle layer |
| Very few combinations and they are stable | A few concrete classes or simple conditionals | Bridge's cost may exceed the problem being solved |
| Variants always travel together | One unified abstraction | No independent change need to benefit from splitting axes |
| Difference is just a small configuration value | Parameters or configuration | Does not necessarily warrant a separate implementation hierarchy |
| Need to wrap a legacy API with an unsuitable interface | Adapter | Primary goal is making two incompatible interfaces work together |

For example, an application has only one way of sending notifications yet has three notification types with different content. If each type only varies data and a few rules, simple notification classes may already suffice. There is no need to create `MessageImplementor` solely to hedge against a hypothetical future delivery channel.

Similarly, if the system has only one delivery channel and only one notification type, a single notification class calling the delivery service directly may be a reasonable choice. When additional notification types or channels appear and the dimensions begin changing separately, you can re-evaluate the design based on actual pressure.

## 5. Distinguishing Bridge from Strategy and Adapter

These three patterns can all use composition and delegation, yet they solve different problems:

| Pattern | Core Design Question | When to Think of It |
|---|---|---|
| Bridge | How can abstraction and implementation vary independently? | There are two dimensions of change and you want to separate two hierarchies |
| Strategy | How can an algorithm or policy for a task be swapped? | One behavior has multiple interchangeable algorithms |
| Adapter | How can a component whose current interface does not match the caller be used? | Need to translate an interface or calling style to integrate an existing component |

Strategy can be the way a delegated behavior is implemented inside Bridge, yet the design goals differ. Bridge organizes two dimensions of variation of a structure; Strategy focuses on selecting one algorithm for a behavior. Adapter usually appears when integrating or reusing an existing API; Bridge is designed so both sides can evolve independently within the system's structure.

## 6. How to Decide and Refactor Safely

Before choosing Bridge, answer in turn:

1. Can the two dimensions of variation be named clearly? For example: notification type and delivery channel.
2. Does each dimension have business or technical reasons to change separately?
3. Is merging the two dimensions currently causing many combined classes, duplicated code, or sprawling edits?
4. Can a small, stable implementation contract be defined for the abstraction to delegate to?

If the answers to the first two questions are "no," Bridge is usually not needed yet. If the first two are "yes" yet there is no significant cost in the third, consider keeping the design simple and monitoring as requirements evolve. Bridge is more worth the investment once two independent dimensions have already created concrete maintenance costs.

When refactoring, you can follow these steps:

1. List existing classes and mark which belong to the abstraction dimension and which belong to the implementation dimension.
2. Identify code responsible solely for the implementation, then move that part into an implementor interface.
3. Create concrete implementations for this interface and move the corresponding execution code into each class.
4. Have the abstraction accept the implementor via its constructor; abstraction classes call that contract instead of directly calling libraries or concrete classes.
5. Separate concrete abstraction classes from concrete implementation classes, then remove combined classes that have become redundant.
6. Test key combinations, including adding a new abstraction or implementor without having to edit numerous classes along the other axis.

Keep the implementor contract just enough for the abstraction's needs. If the interface contains too many unrelated operations, or the abstraction has to inspect concrete types and branch per implementor, the separation boundary is not clean. Also check where objects are instantiated: a factory or dependency injection can help select the right abstraction/implementation pair without leaking that selection into business code.

## 7. Self-Assessing a Scenario

Consider the following three scenarios:

- **One report type, multiple export formats:** if PDF, HTML, and CSV formats can change independently of report structure, a report abstraction combined with an export implementation is a candidate for Bridge. If there is only one report and a few small data conversions, a simple export function may suffice.
- **One fee calculation algorithm with three policies:** if you only need to swap fee policies, Strategy usually expresses the goal more directly than Bridge.
- **Integrating a payment library whose API differs from the current system:** if calls and data must be converted for compatibility, Adapter is usually a better fit than Bridge.

Choose a pattern based on the cause of change. If the cause is two dimensions needing to evolve independently, Bridge is worth considering. If there is only one behavior that needs swapping, Strategy may be simpler. If two incompatible interfaces need to be connected, Adapter is usually more on point.

## Conclusion

Bridge is suitable when abstraction and implementation have two independent dimensions of variation, and merging them into one hierarchy is producing combined classes or cascading changes. When a system has only one dimension of variation, few stable cases, or no real extension pressure yet, keep the design direct. The goal is to establish the right boundary so changes on one side do not force changes on the other, while keeping class counts and indirection proportional to the benefits gained.
