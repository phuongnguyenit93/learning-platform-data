# Composition as a Bridge Between High-Level Behavior and Implementation

Bridge is a structural design pattern that uses **composition** to separate the abstraction from the implementation. The two parts are linked via a reference to an interface, allowing each side to develop additional variants without forcing the other side to create corresponding classes.

In this lesson, we use a notification system example. The domain has multiple notification types such as basic and urgent; the system also has multiple delivery channels such as email and SMS. Bridge helps combine these two dimensions of variation without creating a separate class for each pair of notification type and delivery channel.

## 1. The Problem When Using Inheritance for Two Dimensions of Variation

Suppose an application needs to support:

- Two notification types: regular notification and urgent notification.
- Two delivery methods: email and SMS.

If both characteristics are merged into class names and responsibilities, we easily end up creating `BasicEmailNotification`, `BasicSmsNotification`, `UrgentEmailNotification`, and `UrgentSmsNotification`. As scheduled notifications, security notifications, push notifications, or a new delivery channel are added, the number of combined classes continues to grow.

With `m` types of high-level behavior and `n` ways of implementation, a paired design can lead to around `m × n` classes. These classes often duplicate the same business logic or the same sending logic. A change in a delivery channel may also force modifications across multiple notification classes.

The core issue is that two independently changing dimensions are locked into the same inheritance hierarchy. We need to separate them and combine them with a replaceable relationship.

## 2. How Does Composition Create the Bridge?

Bridge divides the design into two hierarchies:

1. **Abstraction** defines the high-level behavior used by the client. The abstraction holds a reference to an implementor and delegates the corresponding work to it.
2. **Implementor** defines the interface for implementation operations. Concrete implementors provide the specific execution, such as sending via email or SMS.

The abstraction can have subclasses to add or modify business behavior. The implementor can also have multiple implementation classes for different platforms or mechanisms. The two hierarchies connect through composition: the abstraction **has an** implementor and calls it when needed.

```mermaid
classDiagram
    class Notification {
        <<Abstraction>>
        -MessageSender sender
        +send(recipient, message)
    }
    class BasicNotification {
        <<Refined Abstraction>>
    }
    class UrgentNotification {
        <<Refined Abstraction>>
    }
    class MessageSender {
        <<Implementor>>
        +send(recipient, subject, body)
    }
    class EmailSender {
        <<Concrete Implementor>>
    }
    class SmsSender {
        <<Concrete Implementor>>
    }
    Notification <|-- BasicNotification
    Notification <|-- UrgentNotification
    MessageSender <|.. EmailSender
    MessageSender <|.. SmsSender
    Notification *--> MessageSender : composition / delegation
```

In the diagram, `Notification` knows nothing about SMTP connection details or SMS providers. It knows only the `MessageSender` contract. Conversely, `EmailSender` and `SmsSender` do not need to know whether a notification is basic or urgent; they simply receive the data to send and carry out delivery.

## 3. Bridge Example in Java

We define the interface for the implementation dimension first:

```java
interface MessageSender {
    void send(String recipient, String subject, String body);
}
```

Two concrete implementors realize the contract in two different ways:

```java
import java.util.Objects;

public class BridgeDemo {
    interface MessageSender {
        void send(String recipient, String subject, String body);
    }

    static final class EmailSender implements MessageSender {
        @Override
        public void send(String recipient, String subject, String body) {
            System.out.printf(
                "[EMAIL] To: %s%nSubject: %s%n%s%n%n",
                recipient, subject, body
            );
        }
    }

    static final class SmsSender implements MessageSender {
        @Override
        public void send(String recipient, String subject, String body) {
            System.out.printf(
                "[SMS] To: %s%n%s: %s%n%n",
                recipient, subject, body
            );
        }
    }

    abstract static class Notification {
        private MessageSender sender;

        protected Notification(MessageSender sender) {
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        public final void send(String recipient, String message) {
            sender.send(recipient, subject(), format(message));
        }

        // Allows changing the implementor when the application needs to switch channels at runtime.
        public final void changeSender(MessageSender sender) {
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        protected abstract String subject();

        protected String format(String message) {
            return message;
        }
    }

    static final class BasicNotification extends Notification {
        BasicNotification(MessageSender sender) {
            super(sender);
        }

        @Override
        protected String subject() {
            return "Notification";
        }
    }

    static final class UrgentNotification extends Notification {
        UrgentNotification(MessageSender sender) {
            super(sender);
        }

        @Override
        protected String subject() {
            return "Urgent Notification";
        }

        @Override
        protected String format(String message) {
            return "[HIGH PRIORITY] " + message;
        }
    }

    public static void main(String[] args) {
        Notification basic = new BasicNotification(new EmailSender());
        basic.send("team@example.com", "Release has been completed.");

        UrgentNotification urgent =
            new UrgentNotification(new EmailSender());
        urgent.send("ops@example.com", "Server CPU exceeded threshold.");

        // Keep the same notification type and swap the delivery implementation.
        urgent.changeSender(new SmsSender());
        urgent.send("+84901234567", "CPU is still exceeding threshold.");
    }
}
```

To run the example, save the code to `BridgeDemo.java`, then compile and run it with the JDK:

```bash
javac BridgeDemo.java
java BridgeDemo
```

The sample output consists of a basic notification sent via email, an urgent notification sent via email, and then that same urgent notification object sent via SMS after the implementor is replaced.

### Identifying Roles in the Example

| Bridge Role | Component | Responsibility |
|---|---|---|
| Abstraction | `Notification` | Holds the `MessageSender` reference and provides the high-level notification sending flow. |
| Refined Abstraction | `BasicNotification`, `UrgentNotification` | Specifies the subject and content formatting according to business rules. |
| Implementor | `MessageSender` | Defines the message sending contract. |
| Concrete Implementor | `EmailSender`, `SmsSender` | Performs sending for each channel. |

The key point lies in the `sender` field inside `Notification`. This is the composition that forms the bridge. The `send` method does not handle email or SMS protocols itself; it prepares business information and then delegates to the implementor. `BasicNotification` and `UrgentNotification` focus solely on how the notification is expressed.

## 4. Extending and Replacing Both Dimensions Independently

With the design above, we can add `PushSender` by implementing `MessageSender`. Existing notification classes do not need to know how the new class works. Likewise, we can add `SecurityNotification` or `ScheduledNotification` by extending `Notification`; these classes can reuse `EmailSender`, `SmsSender`, or `PushSender`.

| Notification Type | Email | SMS | Push |
|---|---|---|---|
| Basic | `BasicNotification` + `EmailSender` | `BasicNotification` + `SmsSender` | `BasicNotification` + `PushSender` |
| Urgent | `UrgentNotification` + `EmailSender` | `UrgentNotification` + `SmsSender` | `UrgentNotification` + `PushSender` |
| Security | `SecurityNotification` + `EmailSender` | `SecurityNotification` + `SmsSender` | `SecurityNotification` + `PushSender` |

We combine objects as needed instead of writing a class for every cell in the table. When adding a notification type, we extend only the abstraction dimension. When adding a delivery channel, we extend only the implementor dimension. This is what it means for two dimensions of variation to evolve independently.

In the example, `changeSender` shows that the implementor can be swapped while the program is running. This approach fits simple, controlled scenarios. If a notification object is used concurrently by multiple threads, changing `sender` mid-delivery can cause sends to use unexpected channels. In that case, keep the configuration immutable after initialization and instantiate a new notification object with the desired implementor, or manage the swap with proper synchronization.

## 5. Refactoring from Inheritance to Bridge

When encountering many classes whose names combine two dimensions of variation, you can refactor with the following steps:

1. **Find the two independent axes of change.** For example: notification business type and delivery channel. Determine which responsibilities belong to each axis.
2. **Extract the implementation contract.** Create an interface like `MessageSender` describing the operation the abstraction needs to invoke. The interface should express the abstraction's needs without exposing provider-specific details.
3. **Move concrete implementations.** Place email, SMS, or push sending code into separate concrete implementors. Each class is responsible only for its corresponding mechanism.
4. **Introduce the implementor reference into the abstraction.** Pass the implementation object via the constructor or a controlled configuration point. The abstraction calls the interface instead of instantiating concrete classes itself.
5. **Keep high-level behavior in the abstraction.** Business variants extend the abstraction and reuse the implementor through composition.
6. **Verify the supported combinations.** Test multiple abstractions with multiple implementors to ensure both sides are truly independent and no longer coupled to a specific class pair.

For new designs, constructor injection usually makes dependencies explicit and easy to test. If the implementation must be changed during an object's lifecycle, clearly define when it may occur, who is permitted to change it, and how concurrent multi-threaded usage is handled.

## 6. Distinguishing Bridge from Adapter and Strategy

These three patterns can all use composition and interfaces, yet they solve different problems.

| Pattern | Main Goal | When to Choose |
|---|---|---|
| **Bridge** | Separate abstraction and implementation so both dimensions can expand independently. | The design has two or more stable axes of variation, such as notification type and delivery channel. |
| **Adapter** | Convert an existing interface into the interface the client needs. | Need to integrate a library or system whose API is incompatible with current code. |
| **Strategy** | Encapsulate a family of interchangeable algorithms for the same task. | A context needs to select or swap algorithms, such as fee calculation or sorting methods. |

For example, if the application already has an SMS library with a `submitText(...)` method, whereas `MessageSender` requires `send(...)`, we can write an **Adapter** to translate calls between the two interfaces. Adapter handles API incompatibility.

If the application has multiple fee policies and wants to choose one at runtime, **Strategy** is the natural choice: the context holds a strategy and delegates the calculation to it. Strategy focuses on replacing an algorithm for a task.

Bridge intentionally structures two hierarchies so each side can evolve separately. In the notification example, the abstraction describes the meaning and business behavior of the notification, while the implementor describes how delivery happens. A real system can still use Adapter inside a concrete implementor, or use Strategy inside an abstraction; the patterns do not exclude one another.

## 7. When Should You Use Bridge?

Bridge is appropriate when:

- A class has multiple independent reasons to change and variants are beginning to multiply combinatorially.
- Multiple platforms, providers, or implementation mechanisms need to be supported for the same abstraction.
- You want to allow swapping the implementor without modifying high-level business code.
- The two dimensions of variation have different lifecycles or paces of change and need to be tested separately.

Bridge can overcomplicate the design if there is only one stable abstraction and one stable implementation. Do not add extra interfaces and hierarchies merely to use a design pattern. Before applying it, confirm that the two dimensions of change are truly independent and that the benefit of separating them outweighs the cost of extra types and structure.

## 8. Key Takeaways

- Bridge uses composition so that the abstraction holds a reference to an implementor and delegates implementation work.
- The abstraction is responsible for high-level behavior; the implementor is responsible for the execution mechanism.
- Each side can be extended separately, avoiding creating classes for every combination of variants.
- Bridge is usually designed to separate two dimensions of change from the start; Adapter primarily makes existing interfaces compatible; Strategy swaps a family of algorithms.
- Apply Bridge only when independence between two dimensions of variation brings clear benefits to the design.
