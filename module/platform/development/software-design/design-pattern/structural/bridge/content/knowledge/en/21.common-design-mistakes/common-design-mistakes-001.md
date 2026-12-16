# Applying Bridge Just Because There Is an Interface and Multiple Implementation Classes

An interface with multiple implementation classes is not enough to conclude that a design uses the Bridge pattern. It may simply be polymorphism, Dependency Injection, Strategy, or a plugin extension point. Bridge solves a more specific problem: separating **two dimensions of variation with independent reasons to change** into two hierarchies and connecting them through composition.

If there is only one dimension of variation, adding an Abstraction class, an Implementor interface, and multiple concrete classes can make the design verbose without reducing coupling. This lesson shows how to distinguish a replaceable dependency from a true Bridge structure, how to identify two axes of variation, and how to decide when not to apply the pattern.

## 1. What Do an Interface and Multiple Implementations Prove?

Consider an order persistence contract:

```java
interface OrderStore {
    void save(Order order);
    Order findById(String id);
}

final class SqlOrderStore implements OrderStore {
    // Stores and queries orders via a SQL database.
}

final class InMemoryOrderStore implements OrderStore {
    // Stores orders in memory, typically used for testing.
}
```

`OrderStore` and its two implementation classes show that the client can depend on a contract rather than a concrete class. The application can inject `SqlOrderStore` in production and `InMemoryOrderStore` in tests. This is useful polymorphism and Dependency Injection, but it is not automatically Bridge.

In this example, we only see one dimension of variation: how orders are stored. If the order model and business behavior do not form a hierarchy that needs to evolve independently across multiple storage dimensions, there is no clear reason to add a separate Abstraction hierarchy just to invoke `OrderStore`.

An interface can have one, two, or dozens of implementations. The number of implementations is not the criterion for Bridge. What matters is **whether there are two independent axes of variation that need to be combined**.

## 2. What Problem Does Bridge Solve?

Bridge fits when a high-level concept has multiple variants while its execution mechanism also has multiple variants. Both dimensions can evolve separately and need to be combined flexibly.

For example, a notification system has two dimensions:

- **Notification type (Abstraction):** transaction notification, marketing notification, security notification.
- **Delivery channel (Implementor):** email, SMS, push notification.

If inheritance is used to encode every pair, the system might create `TransactionEmail`, `TransactionSms`, `MarketingEmail`, `MarketingSms`, and continue multiplying as new notification types or channels arrive. With `m` notification types and `n` channels, the number of combined classes can grow by `m × n`.

Bridge separates the two dimensions into two hierarchies:

```mermaid
classDiagram
    class Notification {
        <<Abstraction>>
        -NotificationSender sender
        +send()
    }
    class TransactionNotification {
        <<Refined Abstraction>>
    }
    class MarketingNotification {
        <<Refined Abstraction>>
    }
    class SecurityNotification {
        <<Refined Abstraction>>
    }
    class NotificationSender {
        <<Implementor>>
        +deliver(recipient, subject, body)
    }
    class EmailSender {
        <<Concrete Implementor>>
    }
    class SmsSender {
        <<Concrete Implementor>>
    }
    class PushSender {
        <<Concrete Implementor>>
    }
    Notification <|-- TransactionNotification
    Notification <|-- MarketingNotification
    Notification <|-- SecurityNotification
    NotificationSender <|.. EmailSender
    NotificationSender <|.. SmsSender
    NotificationSender <|.. PushSender
    Notification o--> NotificationSender : composition
```

The client selects a notification type and passes in a compatible sender. `Notification` manages the content and high-level behavior; `NotificationSender` defines the delivery contract. A notification type does not need to know details about SMTP, SMS providers, or push APIs.

## 3. Five Signs Needed Before Calling a Design Bridge

Not every sign must appear as a fixed number of classes, but you should be able to answer these questions:

1. **Are there two distinct varying concepts?** One dimension describes the high-level behavior the client uses; the other describes the mechanism that carries out that behavior.
2. **Does each dimension have its own reason to change?** For instance, adding a notification type is driven by business requirements, whereas adding a delivery channel is driven by platform or provider changes.
3. **Do the two dimensions need cross-combination?** One notification type can use multiple channels, and one channel can serve multiple notification types.
4. **Can a stable Implementor contract be defined?** The Abstraction knows the primitive operations it needs to delegate without knowing concrete classes.
5. **Does separating the two dimensions reduce cascading edits?** Adding a variant on one dimension can avoid modifying classes on the other dimension.

If there is only a family of interchangeable algorithms for a single task, Strategy may be a more direct fit. If you only need to make a legacy API compatible with a client API, Adapter may be more suitable. If you only need to inject a dependency that has multiple implementations, an interface and DI may already be sufficient.

## 4. Complete Bridge Example in Java

The following code illustrates two genuine dimensions of variation: notification type and delivery channel. Notification types extend `Notification`; delivery channels implement `NotificationSender`. The Abstraction holds the sender via constructor injection and delegates the sending operation.

```java
import java.util.Objects;

public class BridgeWhenNeededDemo {
    // Implementor: delivery contract required by Notification.
    interface NotificationSender {
        void deliver(String recipient, String subject, String body);
    }

    // Concrete Implementor: email channel.
    static final class EmailSender implements NotificationSender {
        @Override
        public void deliver(String recipient, String subject, String body) {
            System.out.println("[EMAIL] To: " + recipient);
            System.out.println("Subject: " + subject);
            System.out.println(body);
        }
    }

    // Concrete Implementor: SMS channel.
    static final class SmsSender implements NotificationSender {
        @Override
        public void deliver(String recipient, String subject, String body) {
            System.out.println("[SMS] To: " + recipient);
            System.out.println(subject + ": " + body);
        }
    }

    // Abstraction: holds the sender and coordinates high-level behavior.
    abstract static class Notification {
        private final NotificationSender sender;
        private final String recipient;

        protected Notification(NotificationSender sender, String recipient) {
            this.sender = Objects.requireNonNull(sender, "sender");
            this.recipient = Objects.requireNonNull(recipient, "recipient");
        }

        public final void send() {
            sender.deliver(recipient, subject(), message());
        }

        protected abstract String subject();
        protected abstract String message();
    }

    // Refined Abstraction: transaction notification content.
    static final class TransactionNotification extends Notification {
        private final String transactionId;

        TransactionNotification(
            NotificationSender sender, String recipient, String transactionId
        ) {
            super(sender, recipient);
            this.transactionId = Objects.requireNonNull(transactionId, "transactionId");
        }

        @Override
        protected String subject() {
            return "Transaction confirmation";
        }

        @Override
        protected String message() {
            return "Transaction " + transactionId + " has been completed.";
        }
    }

    // Refined Abstraction: marketing notification content.
    static final class MarketingNotification extends Notification {
        private final String campaignName;

        MarketingNotification(
            NotificationSender sender, String recipient, String campaignName
        ) {
            super(sender, recipient);
            this.campaignName = Objects.requireNonNull(campaignName, "campaignName");
        }

        @Override
        protected String subject() {
            return "New promotion";
        }

        @Override
        protected String message() {
            return "Explore the " + campaignName + " campaign.";
        }
    }

    // Client uses the Abstraction API without depending on a concrete sender.
    static void notifyCustomer(Notification notification) {
        notification.send();
    }

    public static void main(String[] args) {
        Notification transactionByEmail = new TransactionNotification(
            new EmailSender(), "customer@example.com", "TX-1042"
        );

        Notification transactionBySms = new TransactionNotification(
            new SmsSender(), "+84901234567", "TX-1043"
        );

        Notification marketingByEmail = new MarketingNotification(
            new EmailSender(), "member@example.com", "Summer"
        );

        notifyCustomer(transactionByEmail);
        notifyCustomer(transactionBySms);
        notifyCustomer(marketingByEmail);
    }
}
```

Save the code to `BridgeWhenNeededDemo.java`, then compile and run with JDK 8 or later:

```bash
javac BridgeWhenNeededDemo.java
java BridgeWhenNeededDemo
```

The example creates three different combinations without needing classes such as `TransactionEmailNotification`, `TransactionSmsNotification`, or `MarketingEmailNotification`. If `PushSender` is added, existing notification types can reuse it. If `SecurityNotification` is added, it can accept any sender implementing `NotificationSender`.

### Role Mapping

| Role | Component | Responsibility |
|---|---|---|
| Abstraction | `Notification` | `send()` API, holds the sender and coordinates high-level behavior. |
| Refined Abstraction | `TransactionNotification`, `MarketingNotification` | Provides content according to the notification type. |
| Implementor | `NotificationSender` | Delivery contract. |
| Concrete Implementor | `EmailSender`, `SmsSender` | Performs delivery over each channel. |
| Client | `notifyCustomer(...)`, `main(...)` | Invokes the high-level API and configures combinations. |

## 5. Cases Commonly Mistaken for Bridge

### Case A: One Context and Multiple Algorithms — Usually Strategy

```java
interface DiscountStrategy {
    double apply(double subtotal);
}

final class RegularDiscount implements DiscountStrategy {
    public double apply(double subtotal) {
        return subtotal;
    }
}

final class SeasonalDiscount implements DiscountStrategy {
    public double apply(double subtotal) {
        return subtotal * 0.9;
    }
}

final class Checkout {
    private final DiscountStrategy discount;

    Checkout(DiscountStrategy discount) {
        this.discount = discount;
    }

    double total(double subtotal) {
        return discount.apply(subtotal);
    }
}
```

`Checkout` can swap discount algorithms, but the example has only one dimension of variation: the discount calculation policy. Without a second abstraction hierarchy that needs to evolve independently, Strategy already expresses the goal accurately.

### Case B: A Repository Interface and Multiple Infrastructure Adapters — Not Necessarily Bridge

`OrderStore` with `SqlOrderStore` and `InMemoryOrderStore` may be a domain-layer abstraction that decouples the domain from persistence. That is good design, but not necessarily Bridge. Without two hierarchies of variation that need to be cross-combined, calling it Bridge does not clarify the design.

### Case C: Wrapping a Legacy API — Usually Adapter

If `SmsGatewayAdapter` implements the messaging interface expected by the application and forwards calls to `OldVendorClient.sendTextMessage(...)`, its primary responsibility is adapting an existing API. It is an Adapter, even though the class also uses composition and an interface.

### Case D: Only One Stable Implementation

If `ReportExporter` always uses a single `LocalFileDestination`, has no requirement to switch platforms, has no plan to support other destinations, and gains no clear testing benefit from an abstraction, adding an Implementor interface just to have a Bridge diagram can be unnecessary overhead.

## 6. Decision Table: Does an Existing Interface Need Bridge?

| Observed Situation | Suitable Design | Why |
|---|---|---|
| One context needs to swap algorithms for the same task | Strategy | There is a single algorithm variation point. |
| Client needs to use an incompatible legacy API | Adapter | Conversion between Target and Adaptee is needed. |
| Only need to select one implementation via DI | Interface + Dependency Injection | One replaceable dependency is enough. |
| Two dimensions of variation can evolve and combine independently | Bridge | Need to separate two hierarchies and link them via composition. |
| No real variation or separate reason to change | Current simple design | Avoids adding indirection that brings no benefit. |

A useful test question is: **If a variant is added on the first dimension tomorrow, do classes on the second dimension need to change? And what if a variant is added on the second dimension?** If both dimensions can expand independently through the same contract, Bridge may fit. If only one answer is meaningful, consider a simpler pattern.

## 7. Mistakes When Applying Bridge Just Because an Interface Exists

- **Renaming an interface to Implementor and concluding you have Bridge:** roles are defined by intent and relationships, not type names.
- **Creating a fake Abstraction with no high-level behavior:** the class only forwards every method one-to-one and does not represent a real dimension of variation.
- **Creating multiple concrete implementations solely for testing:** test doubles can justify an interface, but they do not by themselves create two dimensions of variation.
- **Only one dimension changes:** if there are only multiple algorithms for one task, Strategy is usually more direct.
- **Bringing back per-pair classes:** classes such as `TransactionEmail`, `TransactionSms`, and `MarketingEmail` show that the two dimensions are still coupled in names and inheritance.
- **Abstraction inspects concrete classes:** `instanceof EmailSender` or `instanceof SmsSender` branches leak implementor details.
- **Overly broad Implementor contract:** an interface bundles unrelated operations, forcing every concrete class to support capabilities it does not have.
- **Abstracting before there is a reason:** an unclear future possibility may not justify adding another hierarchy today.

## 8. Evaluating Bridge with Change Scenarios

Do not look only at the class diagram. Test at least two independent changes:

| Scenario | With Bridge | Sign of Poorly Separated Design |
|---|---|---|
| Add `PushSender` | Add one Concrete Implementor; notification types need no edits. | Every notification type must add a separate branch for push. |
| Add `SecurityNotification` | Add one Refined Abstraction; senders need no edits if the contract suffices. | Every sender must add a custom method just to recognize the notification type. |
| Change SMTP connection method | Edit `EmailSender` internally or swap the email implementation. | `TransactionNotification` and `MarketingNotification` must change with the SMTP library. |
| Change marketing content policy | Edit `MarketingNotification` or a high-level policy collaborator. | Senders must know campaign rules. |

If every change forces edits to multiple classes on both sides, look for concrete class dependencies, bloated interfaces, or misplaced logic. Bridge does not guarantee every change touches only a single file, but it should make clear why each component changes.

## 9. Cost Is Also Part of the Decision

Bridge adds interfaces, composition, wiring, and sometimes factories or configuration. That is a real cost. Before applying it, weigh the expected benefit against this cost:

- How many variants exist in each dimension, and are they likely to grow?
- Is cross-combination required, or do variants always come in fixed pairs?
- Do the two dimensions have different teams, platforms, or release cadences?
- Does separating them reduce cascading edits or duplicate classes?
- Can the Implementor API stay stable without accumulating too many responsibilities?
- Is the code easier for readers to understand after adding a layer of indirection?

If two dimensions always change together and have no need for cross-combination, a single simple hierarchy may be easier to read. There is no need to force every design with an interface into Bridge.

## 10. Pre-Application Checklist

1. Clearly list the Abstraction dimension and the Implementor dimension using concrete domain terms.
2. Write down an independent reason to change for each dimension.
3. List the cross-combinations the product needs to support.
4. Identify the high-level API clients need and the primitive operations the Abstraction must delegate.
5. Check that the Implementor contract is stable, minimal enough, and free of business policy.
6. Test scenarios for adding a variant on each dimension; record which classes require modification.
7. Compare against Strategy, Adapter, or simple interface + DI.
8. Keep Bridge only if the two-dimensional structure clearly reduces coupling or extension cost.

## 11. Key Takeaways

- An interface and multiple implementations only prove polymorphism or a replaceable dependency; they do not by themselves prove Bridge.
- Bridge requires two dimensions of variation with separate reasons to change: Abstraction and Implementor.
- The two dimensions must be able to cross-combine via composition instead of creating a class per pair.
- Use Strategy for a family of interchangeable algorithms; use Adapter to convert incompatible APIs; use interface + DI when only swapping a dependency is needed.
- Do not create a fake Abstraction or Implementor just to match a pattern diagram.
- Evaluate with scenarios that add variants on both dimensions and weigh the cost of indirection before applying.
