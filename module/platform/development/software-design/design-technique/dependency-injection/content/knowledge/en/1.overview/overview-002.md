# Dependency, Consumer, and Provider in a Single Walkthrough Example

## Learning Objectives

After this lesson, you will be able to:

- Point out the **dependency**, **consumer**, and **provider** in a Java program.
- Distinguish the **object executing functionality** from **the place that creates and wires objects**.
- Recognize the difference between a class instantiating a dependency with `new` itself and receiving the dependency through its constructor.
- Explain why **Dependency Injection (DI)** separates *using* a dependency from *creating and selecting* a dependency, thereby demonstrating the **Inversion of Control (IoC)** principle.
- Replace a real dependency with a fake object when testing in plain Java, without needing a DI container.

## 1. Context: Confirming a Customer Order

Suppose a retail application has a simple processing step: once an order is received, the system confirms the order and sends a notification to the customer. We will temporarily skip database persistence, payment, and shipping to focus solely on **relationships between objects**.

We need two responsibilities:

1. `OrderService` coordinates the order confirmation step.
2. `EmailNotificationSender` performs the action of sending an email notification.

`OrderService` **needs** the ability to send notifications to complete the processing step. That capability is a *dependency* of `OrderService`. `OrderService` itself does not necessarily need to know how to send email or create the email-sending object.

In this example, sending email will be **simulated by printing to the console**. The code does not connect to a real email service, so it can be run and experimented with using only the JDK.

## 2. Three Roles and One Easily Confused Role

| Concept | Component in the example | Responsibility |
| --- | --- | --- |
| **Consumer** | An instance of `OrderService` | Calls the notification capability to complete order confirmation. |
| **Dependency** | An object fulfilling the `NotificationSender` contract | Provides the `sendOrderConfirmation(...)` capability that `OrderService` needs. |
| **Provider / implementation** | An instance of `EmailNotificationSender` | Performs the specific way of sending notifications: via email. |
| **Composition root** | `Main.main(...)` | Selects the implementation, creates the instance, and passes it into `OrderService`. |

Here, **`NotificationSender` is an interface describing a contract**; the interface itself is not a runnable object. `EmailNotificationSender` is the class implementing the contract; `new EmailNotificationSender()` creates the concrete object passed into the consumer.

The word **"provide"** easily carries two meanings that should be distinguished:

- `EmailNotificationSender` **provides the behavior** of sending notifications that `OrderService` uses.
- `Main` **provides the dependency reference** to `OrderService` by creating the object and passing it into the constructor. `Main` does not perform email-sending behavior itself.

Role diagram:

```mermaid
flowchart LR
    M["Main<br/>(composition root)"] -->|"creates"| E["EmailNotificationSender<br/>(provider)"]
    M -->|"passes dependency into constructor"| O["OrderService<br/>(consumer)"]
    O -->|"calls sendOrderConfirmation"| I["NotificationSender<br/>(interface)"]
    E -.->|"implements"| I
```

The arrow from `OrderService` to `NotificationSender` represents the **usage relationship in source code**. At runtime, the `NotificationSender` reference inside `OrderService` points to a concrete `EmailNotificationSender` instance.

## 3. When the Consumer Creates Its Own Dependency

Initially, we might write `OrderService` as follows (abbreviated snippet, assuming `EmailNotificationSender` has the corresponding method):

```java
class OrderService {
    private final EmailNotificationSender sender = new EmailNotificationSender();

    void confirmOrder(String orderId, String customerEmail) {
        System.out.println("Confirmed order " + orderId);
        sender.sendOrderConfirmation(customerEmail, orderId);
    }
}
```

This code can work, but `OrderService` is doing **two jobs**: using the notification functionality **and** deciding to create `EmailNotificationSender`.

Consequences:

- Wanting to change how notifications are sent usually requires modifying `OrderService`, even though the order confirmation business rule has not changed.
- It is hard to pass an object that records calls in a test because `OrderService` already created the sender itself.
- Instantiation, configuration, and the sender's lifecycle are tied to the class that uses it.

Depending on a concrete class is not always wrong. The key point to notice is that **the decision of object creation lives inside the consumer**. DI allows moving that decision outside.

## 4. Moving the Dependency to the Constructor: A Complete Java Example

We define an interface representing what `OrderService` needs, have the email-sending class implement the interface, and then pass the implementation from `Main` into `OrderService`'s constructor.

Save the entire snippet below to **`Main.java`**:

```java
import java.util.Objects;

// Contract that OrderService needs, without specifying the concrete delivery mechanism.
interface NotificationSender {
    void sendOrderConfirmation(String recipient, String orderId);
}

// Provider of email-sending behavior (simulated via console).
final class EmailNotificationSender implements NotificationSender {
    @Override
    public void sendOrderConfirmation(String recipient, String orderId) {
        System.out.printf(
            "[DEMO] Send confirmation email for order %s to %s%n",
            orderId, recipient
        );
    }
}

// Consumer: uses the dependency, does not create the implementation itself.
final class OrderService {
    private final NotificationSender sender;

    OrderService(NotificationSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void confirmOrder(String orderId, String customerEmail) {
        System.out.println("Confirmed order " + orderId);
        sender.sendOrderConfirmation(customerEmail, orderId);
    }
}

// Composition root: where objects are chosen, created, and wired.
public class Main {
    public static void main(String[] args) {
        NotificationSender sender = new EmailNotificationSender();
        OrderService orderService = new OrderService(sender);

        orderService.confirmOrder("DH-001", "khach@example.com");
    }
}
```

Run with the JDK:

```bash
javac Main.java
java Main
```

Expected output:

```text
Confirmed order DH-001
[DEMO] Send confirmation email for order DH-001 to khach@example.com
```

### Tracing Objects Step by Step

1. `Main` runs `new EmailNotificationSender()` to create the **actual provider**.
2. `Main` calls `new OrderService(sender)` to **inject** the sender reference into the consumer's constructor.
3. `OrderService` holds that reference in the `private final NotificationSender sender` field; `Objects.requireNonNull` immediately catches passing `null`.
4. When `confirmOrder(...)` is called, `OrderService` only knows that `sender` has the `sendOrderConfirmation(...)` method.
5. Java dispatches to the implementation of the actual `EmailNotificationSender` object through the `NotificationSender` interface.

**Key takeaway:** `OrderService` knows *what it needs a sender to do*, while `Main` decides *which sender to use and how to create it*.

Constructor injection is the right fit here because notification capability is a **required dependency** of `OrderService`: creating a valid `OrderService` requires supplying a sender from the start.

## 5. Where Do DI and IoC Live?

**Dependency Injection** is the technique of supplying a dependent object from outside into the consumer, instead of letting the consumer instantiate it itself. In the example, the DI operation is:

```java
NotificationSender sender = new EmailNotificationSender();
OrderService orderService = new OrderService(sender);
```

**Inversion of Control** is a broader idea: control over part of the component creation and wiring process is transferred outside the component that uses them. Previously, `OrderService` chose `EmailNotificationSender` itself; after applying DI, that decision resides in `Main`.

DI is **one way of expressing IoC**, not two synonymous concepts. The example above uses **plain Java**; you do not need Spring, CDI, `@Inject` annotations, or a DI container for it to be called dependency injection.

The `NotificationSender` interface is **not a mandatory requirement** for DI either: a constructor can accept a concrete class. However, depending on an interface keeps `OrderService` less coupled to a specific delivery mechanism and makes swapping implementations easier.

## 6. Using the Same Example for Testing in Plain Java

To verify whether `OrderService` requests the right notification, we do not need to send real emails. Instead, create a sender that records the parameters it receives.

Place **`OrderServiceCheck.java`** next to `Main.java`:

```java
public class OrderServiceCheck {
    static final class RecordingSender implements NotificationSender {
        String recipient;
        String orderId;
        int callCount;

        @Override
        public void sendOrderConfirmation(String recipient, String orderId) {
            this.recipient = recipient;
            this.orderId = orderId;
            callCount++;
        }
    }

    public static void main(String[] args) {
        RecordingSender fake = new RecordingSender();
        OrderService service = new OrderService(fake);

        service.confirmOrder("DH-TEST", "test@example.com");

        if (fake.callCount != 1
                || !"DH-TEST".equals(fake.orderId)
                || !"test@example.com".equals(fake.recipient)) {
            throw new AssertionError("Notification was not sent with the expected arguments");
        }

        System.out.println("PASS: OrderService called sender exactly once");
    }
}
```

Run:

```bash
javac Main.java OrderServiceCheck.java
java OrderServiceCheck
```

In this check, **the consumer is still `OrderService`**, **the dependency still has type `NotificationSender`**, but **the actual provider changed** from `EmailNotificationSender` to `RecordingSender`. No changes to `OrderService` source code, no real emails sent, and no testing library required. This is a direct benefit of separating dependency usage from dependency creation.

## 7. Who Manages Scope and Lifecycle?

In the example, `Main` creates one sender and passes it to one `OrderService`. If we create another `OrderService` using the same `sender` variable, both services will reference **the same instance**:

```java
NotificationSender sender = new EmailNotificationSender();
OrderService first = new OrderService(sender);
OrderService second = new OrderService(sender);
```

If we replace that with `new EmailNotificationSender()` for each service, each service receives **a separate instance**. This is a choice about managing the **scope and lifecycle** of the dependency, decided by the wiring code. The current example does not demand complex lifecycle management; as the system grows, a DI container can help create, share, and destroy objects according to configured scopes.

## 8. Common Misconceptions

| Statement | Correct understanding |
| --- | --- |
| "`NotificationSender` is an object created with `new`." | `NotificationSender` is an **interface**; the actual object is an instance of an implementing class like `EmailNotificationSender`. |
| "`Main` is the email-sending class because it provides the sender." | `Main` only **selects, instantiates, and wires**; `EmailNotificationSender` is what provides the sending behavior. |
| "Having an interface means DI is already applied." | You need to check **where the dependency object is passed in from outside**; merely declaring an interface is not enough. |
| "You need a DI container to use DI." | `new OrderService(sender)` is **constructor injection in plain Java**. |
| "Using DI means `new` disappears everywhere." | Instantiation still happens, but it is **centralized at the wiring site** instead of scattered inside consumers. |

## 9. Self-Check

Answer before reading the hints:

1. In `new OrderService(new EmailNotificationSender())`, which object is the consumer and which object provides the behavior? Is this DI?
2. If we want to test without sending emails, which class do we need to replace? Why do we not have to edit `OrderService`?
3. When two `OrderService` instances share one `sender` variable, what are they sharing?

**Hints:** (1) `OrderService` is the consumer, `EmailNotificationSender` is the provider; it is still DI because the dependency is passed via constructor even though written on a single line. (2) Pass `RecordingSender` or an alternative implementation of `NotificationSender`; the consumer only relies on the contract. (3) They share **the same sender instance**, not merely the same data type.

Through this example, always ask three questions when reading code: **Who needs the capability? Who implements the capability? Who creates and delivers the implementing object to where it is needed?** Being able to answer these three questions will help you recognize DI structures, analyze coupling levels, and prepare for upcoming lessons on constructor injection, composition roots, and lifecycle management.
