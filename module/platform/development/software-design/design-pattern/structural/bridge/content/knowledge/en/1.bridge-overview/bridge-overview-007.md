# Costs in Component Count, Indirection, and Design Complexity

Bridge is a structural design pattern that separates **abstraction** from **implementation** so that both sides can vary independently. The abstraction holds the conceptual interface and behavior that the client uses; the implementation provides the primitive operations to carry out that behavior. The two sides connect via composition: the abstraction keeps a reference to the implementation and delegates the appropriate work.

Bridge is useful when a concept has multiple dimensions of variation. However, this separation carries costs: the number of interfaces and classes grows, the call flow gains an extra level of indirection, and readers must understand two hierarchies along with how they are wired together. This lesson analyzes those costs, illustrates them in Java, and provides criteria to decide when Bridge is worth using.

## 1. Why Can the Number of Classes Grow Rapidly?

Suppose a notification delivery system has two dimensions of change:

- **Notification type:** reminder, urgent alert, acknowledgment notification.
- **Delivery channel:** email, SMS, mobile push notification, or a future service.

If inheritance is used to represent each combined pair, we might create classes such as `EmailReminder`, `SmsReminder`, `EmailUrgentAlert`, `SmsUrgentAlert`, `PushUrgentAlert`, etc. Every time a notification type or delivery channel is added, we must review the affected combinations. When every notification type can use every channel, the number of potential combinations is the product of variants across the two dimensions.

With `N` notification types and `M` delivery channels, creating one class per pair can require up to `N × M` concrete classes. This is combinatorial explosion. It also duplicates behavior: email classes may duplicate email sending logic, while alert classes duplicate alert formatting logic.

Bridge splits the two dimensions into two groups:

- The abstraction group describes the notification types and behavior needed by clients.
- The implementation group describes how to send via each channel.

Each variant then needs to be described only once on the appropriate side. The number of variant classes typically grows near `N + M` rather than `N × M`, plus fixed foundational types such as the base abstraction and implementation interface. This is an estimate for observing the trend, not a guarantee that Bridge always yields fewer classes. If the system only has one or two stable combinations, the extra structural cost may outweigh the benefit.

## 2. What Costs Does Bridge Pay?

### 2.1. Component Count and Configuration Code

A Bridge design typically has at least one abstraction, one implementor interface, and one or more concrete implementors. When multiple variants are needed on the abstraction side, there are also refined abstractions. Therefore, the number of files, types, constructors, and configuration points increases.

This increase pays off when the variants are truly independent. For instance, adding `PushSender` may require no changes to `UrgentNotification` or `ReminderNotification`; adding `DigestNotification` can reuse existing senders. Conversely, if every notification type has only one fixed delivery method and is unlikely to change, creating two hierarchies may simply make the codebase longer.

Bridge also requires an object-instantiation site to choose the abstraction–implementation pair. This selection can live in a composition root, factory, or dependency injection container. That is part of the design cost: the system must have clear rules for knowing which object gets paired with which implementation.

### 2.2. One Layer of Indirection in the Call Flow

When a client calls the abstraction, the abstraction typically forwards the operation to the implementor. The call flow therefore gains an extra step:

```text
Client
  -> Abstraction
       -> Implementor interface
            -> Concrete Implementor
```

For example, `UrgentNotification.sendTo()` formats the content and calls `MessageSender.send()`. Then `EmailSender` or `SmsSender` performs the corresponding send operation. When debugging, readers must trace through these layers to locate where the final result is produced.

In Java, calling through an interface uses polymorphic dispatch. Dispatch overhead is usually small compared to I/O work such as network calls or sending emails, yet it still carries structural and traceability costs. For extremely performance-sensitive paths, measure with a profiler in a real context rather than assuming adding an interface causes significant slowdown.

### 2.3. Cognitive and Maintenance Complexity

Maintainers must be able to answer: which behavior belongs to the abstraction, which operations belong to the implementation, where the implementation is chosen, and whether the interface contract is stable enough for both sides. If boundaries are unclear, logic may be split arbitrarily or the abstraction may start depending on details specific to a single backend.

An overly broad implementor interface forces every concrete implementor to provide many unnecessary operations. An overly narrow or overly specialized interface forces the abstraction to know too many details. A good Bridge needs a just-right contract: expressing the primitive operations the abstraction actually needs without exposing the entire API of the underlying library or platform.

### 2.4. Cost of Testing Combinations

Two independent hierarchies increase possible combinations. That is good for extensibility, but also raises testing questions: does each implementor obey the contract, does each refined abstraction work with the appropriate implementors, and does configuration select the right pair?

Testing can be structured in two layers. First, run contract tests for each concrete implementor to confirm they satisfy the interface consistently. Next, integration-test key pairs at the abstraction–implementation level. It is not necessary to test every mathematical combination if some pairs are unsupported or make no business sense; document valid combinations explicitly.

## 3. Java Illustration of Bridge

The example below separates notification type from delivery channel. `Notification` is the abstraction, and `UrgentNotification` and `ReminderNotification` are refined abstractions. `MessageSender` is the implementor; `EmailSender` and `SmsSender` are concrete implementors.

```java
import java.util.Objects;

interface MessageSender {
    void send(String recipient, String content);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        System.out.printf("EMAIL -> %s: %s%n", recipient, content);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        System.out.printf("SMS -> %s: %s%n", recipient, content);
    }
}

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    protected abstract String format(String message);

    public final void sendTo(String recipient, String message) {
        sender.send(recipient, format(message));
    }
}

final class UrgentNotification extends Notification {
    UrgentNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[URGENT] " + message;
    }
}

final class ReminderNotification extends Notification {
    ReminderNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[REMINDER] " + message;
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        Notification emailAlert =
                new UrgentNotification(new EmailSender());
        Notification smsAlert =
                new UrgentNotification(new SmsSender());
        Notification smsReminder =
                new ReminderNotification(new SmsSender());

        emailAlert.sendTo("team@example.com", "Server needs inspection");
        smsAlert.sendTo("0900000000", "Server needs inspection");
        smsReminder.sendTo("0900000000", "Meeting starts at 14:00");
    }
}
```

The key point is in `Notification`'s constructor: it receives `MessageSender` through the interface. `UrgentNotification` does not need to know whether the content is sent by email or SMS. Likewise, `SmsSender` does not need to know whether that content is an alert or a reminder; it is responsible only for sending the content prepared by the abstraction.

Relationship diagram:

```mermaid
classDiagram
    class Notification {
        -MessageSender sender
        +sendTo(recipient, message)
        #format(message) String
    }
    class UrgentNotification
    class ReminderNotification
    class MessageSender {
        <<interface>>
        +send(recipient, content)
    }
    class EmailSender
    class SmsSender

    Notification <|-- UrgentNotification
    Notification <|-- ReminderNotification
    MessageSender <|.. EmailSender
    MessageSender <|.. SmsSender
    Notification --> MessageSender : delegation
```

### Replacing the Implementation

The two objects `emailAlert` and `smsAlert` use the same `UrgentNotification` but are paired with two different senders. The sender can be selected at the application configuration site:

```java
MessageSender sender = useSms
        ? new SmsSender()
        : new EmailSender();

Notification alert = new UrgentNotification(sender);
alert.sendTo(recipient, message);
```

When configuration changes and an object is created with a different sender, the abstraction remains unchanged. The example above uses constructor injection, and the object keeps its sender fixed throughout its lifetime. If business requirements demand changing the sender on a live object, design an explicit replacement operation, define synchronization rules, and establish when changes may occur; Bridge itself does not mandate setters or hot-swap support on the implementor.

## 4. Reading the Costs and Benefits Accurately

| Aspect | Cost Created by Bridge | Potential Benefit |
|---|---|---|
| Component count | Adds interfaces, abstractions, concrete implementors, and wiring code | Avoids a separate class per pair of variants when two dimensions grow independently |
| Call flow | Adds a delegation step through the implementor | Abstraction does not need to contain platform-specific details |
| Design | Requires defining boundaries and contracts between the two sides | Two hierarchies can be developed and tested separately |
| Instantiation | Requires choosing the implementation when assembling objects | Can select backend based on environment, configuration, or demand |
| Testing | Requires testing implementors and key combinations | Easy to swap in fake implementors to test the abstraction |

Bridge does not eliminate domain complexity. It shifts complexity from combined classes into two hierarchies and assembly rules. This trade-off is beneficial when dimensions of variation are independent and likely to keep growing. If the dimensions always change together, or there are only a few fixed combinations, the added structure can become a burden.

## 5. Distinguishing Bridge from Adapter and Strategy

These three patterns may all use composition and interfaces, yet they solve different problems.

| Pattern | Core Problem | Design Intent |
|---|---|---|
| Bridge | Abstraction and implementation have dimensions of variation that need to evolve independently | Create two hierarchies and connect them with composition |
| Adapter | Client needs to use a component with an incompatible interface | Convert an existing interface into the interface the client expects |
| Strategy | A context needs to swap among algorithms or processing approaches | Encapsulate each algorithm behind a shared interface for the context to choose |

For example, `SmsSender` in this lesson is an implementation designed for the abstraction to use as a Bridge dimension of variation. If the system already has a messaging library whose API differs from `MessageSender`, an `SmsSenderAdapter` can convert that library's API to the implementor interface. Adapter resolves incompatibility; Bridge organizes two dimensions of variation.

A `RetryStrategy` can allow the client to swap retry algorithms. That is Strategy's typical intent. Meanwhile, Bridge focuses on keeping the notification abstraction independent from how sending is executed. A concrete implementor in Bridge can look like a strategy, so examine the overall structure and goal to name the pattern accurately.

## 6. When Are Bridge's Costs Worth Accepting?

Bridge is usually suitable when the following signs are all present:

1. There are at least two dimensions of variation with independent reasons to change, such as business type and execution platform.
2. Adding a variant in one dimension should not force editing or duplicating every variant in the other.
3. Paired combinations are chosen at runtime or configuration time, rather than fixed as a list of dedicated classes.
4. The contract between abstraction and implementation can be stably described with a small, meaningful interface.

Consider a simpler design if there is only one dimension of change, few and stable combinations, or the two sides are so tightly coupled that they cannot evolve independently. Nor should you create a generic implementor merely to have another interface; the interface must represent a meaningful boundary in the design domain.

A practical check is to answer two change questions:

- If a new abstraction type is added, can existing implementations be reused without modifying them?
- If a new implementation is added, can it be used with existing abstractions without creating a series of combined classes?

If both answers are yes, Bridge can lower long-term cost of change. If every change still forces edits on both sides, revisit the boundary or confirm that the two dimensions are not actually independent.

## 7. Step-by-Step Refactoring from Inheritance to Bridge

When existing code has many combined classes, you can refactor in the following order:

1. **List the dimensions of variation.** Group differences belonging to the abstraction, such as notification type; group differences belonging to the implementation, such as delivery channel or platform.
2. **Identify shared primitive operations.** Determine which operations the abstraction needs to call on the implementation side. Place those operations in a just-enough implementor interface.
3. **Separate concrete implementations.** Move email-, SMS-, or library-specific code into classes implementing the interface. Prevent platform details from leaking back into the abstraction.
4. **Inject the implementor into the abstraction via composition.** The abstraction receives the interface through its constructor or an equivalent dependency-injection mechanism, then delegates necessary operations.
5. **Keep business variants on the abstraction side.** Move differences such as alert and reminder formatting into refined abstractions. Remove duplicated sending code from these classes.
6. **Assemble at a controlled point.** Use configuration, a factory, or a composition root to select the implementation. Do not scatter backend selection conditionals across business classes.
7. **Test contracts and valid combinations.** Verify each implementor, each key abstraction, and supported configurations. Then remove legacy combined classes once no callers use them.

During refactoring, keep observable system behavior stable at each step. You can start by introducing an interface first, migrating one implementation, and then migrating groups of abstractions. This helps catch differences in formatting, delivery errors, or configuration early.

## 8. Design Evaluation Checklist

Before keeping Bridge in the codebase, check:

- [ ] Both dimensions of variation are clearly described and have reasons to change independently.
- [ ] The implementor interface contains only operations the abstraction actually needs.
- [ ] The abstraction does not inspect concrete types or contain per-implementation conditionals.
- [ ] Implementation selection is centralized at instantiation or configuration time.
- [ ] A new implementation can be added without creating new combined classes for each abstraction.
- [ ] Implementors conform to the same contract and have appropriate tests.
- [ ] The benefits of reduced coupling and fewer combinations outweigh the costs of extra types, delegation, and configuration.

When evaluating Bridge, do not merely count classes after refactoring. Look at how many components a new change touches, whether logic must be duplicated, and whether maintainers can clearly identify each side's responsibilities. A good design makes independent changes genuinely independent while keeping indirection and configuration overhead understandable.
