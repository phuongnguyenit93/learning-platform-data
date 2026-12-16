# Extracting the Implementor from Implementation Operations Embedded in Subclasses

When a system has many subclasses that both describe a type of business behavior and directly perform technical operations, two dimensions of change are mixed inside the same hierarchy. To add a new execution mechanism, the development team has to add a subclass for every behavior; to add a new behavior, they have to add a class for every execution mechanism. Refactor toward Bridge by **extracting the technical operation into an Implementor interface**, moving backend-dependent code into `ConcreteImplementor` classes, and having the Abstraction hold that interface via composition.

This lesson walks through refactoring a notification system. Before refactoring, classes like `UrgentEmailNotification` and `UrgentSmsNotification` both format urgent messages and call the corresponding delivery service. After refactoring, `UrgentNotification` holds the formatting rule, while `EmailSender` and `SmsSender` handle transport. The abstraction's constructor receives `MessageSender`, so the two dimensions are wired together at instantiation time.

## 1. Identifying the Two Mixed Dimensions

Suppose an application sends two types of notifications: urgent alerts and reminders. Notifications can be delivered via email or SMS. The two dimensions of variation are:

- **Notification type:** determines content, labels, and business rules.
- **Delivery channel:** determines how to call the email or SMS service, validate recipient addresses, and handle provider-specific details.

In the legacy design, each subclass contains both responsibilities. An illustrative snippet:

```java
interface EmailClient {
    void send(String recipient, String content);
}

interface SmsClient {
    void send(String recipient, String content);
}

abstract class LegacyNotification {
    protected final String recipient;
    protected final String message;

    protected LegacyNotification(String recipient, String message) {
        this.recipient = recipient;
        this.message = message;
    }

    public abstract void send();
}

final class UrgentEmailNotification extends LegacyNotification {
    private final EmailClient emailClient;

    UrgentEmailNotification(
            String recipient, String message, EmailClient emailClient) {
        super(recipient, message);
        this.emailClient = emailClient;
    }

    @Override
    public void send() {
        emailClient.send(recipient, "[URGENT] " + message);
    }
}

final class UrgentSmsNotification extends LegacyNotification {
    private final SmsClient smsClient;

    UrgentSmsNotification(
            String recipient, String message, SmsClient smsClient) {
        super(recipient, message);
        this.smsClient = smsClient;
    }

    @Override
    public void send() {
        smsClient.send(recipient, "[URGENT] " + message);
    }
}
```

`EmailClient` and `SmsClient` are illustrative APIs for the two delivery services. Both subclasses share the `[URGENT]` formatting rule, but their service calls and technical dependencies differ. If `ReminderEmailNotification`, `ReminderSmsNotification`, and additional notification types are added, the formatting snippet can end up duplicated in many places.

With `N` notification types and `M` delivery channels, a one-class-per-pair model can produce `N × M` concrete classes. That is a sign to consider separating the two dimensions with Bridge. Having many subclasses alone is not enough to require refactoring; you need to confirm that notification types and delivery channels genuinely have independent reasons to change.

## 2. Determining What Belongs to Abstraction vs. Implementor

Before moving code, classify each operation by its reason to change:

| Code or Responsibility | Location After Refactoring | Reason |
|---|---|---|
| Adding `[URGENT]` or `[REMINDER]` prefix | RefinedAbstraction | Changes with the meaning of the notification type |
| Validating email addresses | `EmailSender` | Rule specific to the email channel |
| Validating phone numbers | `SmsSender` | Rule specific to the SMS channel |
| Calling the email sending API | `EmailSender` | Depends on the email service |
| Calling the SMS sending API | `SmsSender` | Depends on the SMS service |
| Orchestrating formatting then sending | `Notification` | Shared workflow of the abstraction |
| Choosing a sender for a notification | Client or composition root | Responsibility for wiring the object graph |

A helpful test is to ask: if a business rule changes, which code needs to change? If the delivery provider changes, which code needs to change? Pieces of code with different reasons to change should live on opposite sides of the Bridge.

## 3. Step 1: Extract the Implementor Interface

Create `MessageSender` to describe the primitive operation the abstraction needs. The interface takes the recipient and the formatted content. It does not accept `UrgentNotification`, `ReminderNotification`, or any concrete subclass.

```java
interface MessageSender {
    void send(String recipient, String content);
}
```

Keep the contract small and neutral. If the interface accepted an `UrgentNotification` object, implementations would have to know the abstraction's structure. If the interface returned an email-SDK-specific response, the abstraction would depend on the provider. Pass only the data the send operation actually needs.

## 4. Step 2: Move Channel-Specific Code into ConcreteImplementor

Create one class per execution mechanism. Channel-specific validations and service calls move into their respective classes.

```java
final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        if (recipient == null || !recipient.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }

        // Replace with a call to the application's EmailClient or email SDK.
        System.out.println("EMAIL -> " + recipient + ": " + content);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        if (recipient == null || !recipient.matches("\\+?[0-9]{8,15}")) {
            throw new IllegalArgumentException("Invalid phone number");
        }

        // Replace with a call to the application's SmsClient or SMS SDK.
        System.out.println("SMS -> " + recipient + ": " + content);
    }
}
```

Both classes implement `MessageSender`, while each retains the details of the channel it owns. In a real system, `EmailSender` may take an `EmailClient` via its constructor; `SmsSender` may take an `SmsClient` and its corresponding configuration. Provider-specific exceptions should be translated into application-level errors at the implementation boundary if the abstraction needs to handle them.

Do not move the `[URGENT]` rule into `EmailSender` or `SmsSender`. Doing so would force every sender to be modified whenever a new notification type is added. A ConcreteImplementor only receives content ready for transport.

## 5. Step 3: Turn the Superclass into a Composition-Based Abstraction

The new `Notification` class holds a `MessageSender`. The constructor receives the dependency via the interface and stores it in a `final` field. The `sendTo()` method orchestrates the common workflow: validate inputs, format the content according to the subclass, then call the Implementor.

```java
import java.util.Objects;

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    protected abstract String format(String message);

    public final void sendTo(String recipient, String message) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("Recipient is required");
        }
        if (message == null || message.isBlank()) {
            throw new IllegalArgumentException("Message is required");
        }

        sender.send(recipient, format(message));
    }
}
```

The `sender` field has type `MessageSender`, not `EmailSender` or `SmsSender`. Therefore, `Notification` needs no `if/else` checks to detect the backend. The call `sender.send()` is resolved polymorphically to whichever ConcreteImplementor was passed to the constructor.

## 6. Step 4: Keep Business Variants in RefinedAbstraction

Subclasses now only describe the notification type. They do not call delivery services and do not need to know what the delivery channel is.

```java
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
```

`UrgentNotification` and `ReminderNotification` are RefinedAbstractions. They inherit the `sendTo()` workflow and supply how formatting works. When adding `DigestNotification`, you only add a new abstraction class; existing senders can be reused as long as they satisfy the contract.

## 7. Step 5: Wire at the Composition Root

The client selects a sender and passes it into the constructor of the desired notification type. For example:

```java
public class BridgeRefactorDemo {
    public static void main(String[] args) {
        MessageSender email = new EmailSender();
        MessageSender sms = new SmsSender();

        Notification urgentEmail = new UrgentNotification(email);
        Notification urgentSms = new UrgentNotification(sms);
        Notification reminderSms = new ReminderNotification(sms);

        urgentEmail.sendTo(
                "ops@example.com", "Payment service is not responding");
        urgentSms.sendTo(
                "+84901234567", "Payment service is not responding");
        reminderSms.sendTo(
                "+84901234567", "Meeting starts at 14:00");
    }
}
```

Illustrative output:

```text
EMAIL -> ops@example.com: [URGENT] Payment service is not responding
SMS -> +84901234567: [URGENT] Payment service is not responding
SMS -> +84901234567: [REMINDER] Meeting starts at 14:00
```

Two notification types can share the same sender. One notification type can also use different senders. If you need an email reminder, create `new ReminderNotification(email)`; there is no need to add `EmailReminderNotification`.

## 8. Complete Java Version After Refactoring

Place all the code below in `BridgeRefactorDemo.java`. The auxiliary classes are not declared `public`, so they can reside in the same file as the class containing `main()`.

```java
import java.util.Objects;

interface MessageSender {
    void send(String recipient, String content);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        if (recipient == null || !recipient.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
        System.out.println("EMAIL -> " + recipient + ": " + content);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        if (recipient == null || !recipient.matches("\\+?[0-9]{8,15}")) {
            throw new IllegalArgumentException("Invalid phone number");
        }
        System.out.println("SMS -> " + recipient + ": " + content);
    }
}

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    protected abstract String format(String message);

    public final void sendTo(String recipient, String message) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("Recipient is required");
        }
        if (message == null || message.isBlank()) {
            throw new IllegalArgumentException("Message is required");
        }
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

public class BridgeRefactorDemo {
    public static void main(String[] args) {
        MessageSender email = new EmailSender();
        MessageSender sms = new SmsSender();

        Notification urgentEmail = new UrgentNotification(email);
        Notification urgentSms = new UrgentNotification(sms);
        Notification reminderSms = new ReminderNotification(sms);

        urgentEmail.sendTo(
                "ops@example.com", "Payment service is not responding");
        urgentSms.sendTo(
                "+84901234567", "Payment service is not responding");
        reminderSms.sendTo(
                "+84901234567", "Meeting starts at 14:00");
    }
}
```

Compile and run with the JDK:

```bash
javac -encoding UTF-8 BridgeRefactorDemo.java
java BridgeRefactorDemo
```

The example uses standard Java APIs and compiles on Java 11 or later because it uses `String.isBlank()`. For Java 8, replace `isBlank()` checks with `trim().isEmpty()`.

## 9. Comparing Structure Before and After Refactoring

| Before Refactoring | After Refactoring |
|---|---|
| `UrgentEmailNotification` | `UrgentNotification` + `EmailSender` |
| `UrgentSmsNotification` | `UrgentNotification` + `SmsSender` |
| `ReminderEmailNotification` | `ReminderNotification` + `EmailSender` |
| `ReminderSmsNotification` | `ReminderNotification` + `SmsSender` |
| Each subclass holds both formatting and backend calls | Formatting in RefinedAbstraction, transport in ConcreteImplementor |
| Adding a channel typically requires adding a class per notification type | Add a ConcreteImplementor implementing `MessageSender` |
| Adding a notification type typically requires adding a class per channel | Add a RefinedAbstraction reusing existing senders |

If there are `N` notification types and `M` channels, the old design can require up to `N × M` combined classes. After refactoring, the main number of variant classes is typically close to `N + M`, plus the fixed foundational types. That figure describes only the scaling trend; if the actual number of combinations is small and stable, keeping the simpler initial design may make more sense.

Structure diagram after refactoring:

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
    Notification --> MessageSender : composition
```

## 10. Testing Behavior Before and After Refactoring

Before changing structure, capture existing behavior with tests: urgent content has the right prefix, reminders have the right prefix, recipients are forwarded to the right channel, and input errors are handled consistently. After refactoring, re-run those tests to verify that splitting classes did not change business outcomes.

You can test the Abstraction using a fake Implementor:

```java
final class RecordingSender implements MessageSender {
    private String lastRecipient;
    private String lastContent;

    @Override
    public void send(String recipient, String content) {
        lastRecipient = recipient;
        lastContent = content;
    }

    String lastRecipient() {
        return lastRecipient;
    }

    String lastContent() {
        return lastContent;
    }
}

// In a unit test:
RecordingSender fake = new RecordingSender();
Notification notification = new UrgentNotification(fake);
notification.sendTo("ops@example.com", "Node is down");

if (!"ops@example.com".equals(fake.lastRecipient())) {
    throw new AssertionError("Recipient was not forwarded");
}
if (!"[URGENT] Node is down".equals(fake.lastContent())) {
    throw new AssertionError("Urgent format was not applied");
}
```

This test verifies two things: RefinedAbstraction formats the content and Abstraction forwards the exact data through the Implementor. Testing `EmailSender` and `SmsSender` separately focuses on each channel's rules. That prevents formatting bugs from getting mixed up with delivery service integration bugs.

## 11. Safe Refactoring Sequence in a Live Codebase

When a system already has callers and live data, avoid replacing every class at once if you can break the change into smaller steps. You can follow this order:

1. **Capture existing behavior.** Create or run tests for formatting, recipients, errors, and send results for each subclass.
2. **Map the dimensions of variation.** List abstraction types, execution channels, and the pairs currently in use.
3. **Extract the Implementor.** Create an interface around the primitive operation the abstraction actually needs.
4. **Move backend code.** Move SDK calls, channel-specific checks, and error mapping into ConcreteImplementor classes.
5. **Inject the Implementor into the Abstraction.** Add a constructor accepting the interface and move the shared workflow to the abstraction class.
6. **Split refined abstractions.** Keep formatting and business rules in the new subclasses; remove backend call code from them.
7. **Wire at the composition root.** Update factories, DI configuration, or instantiation sites to pass the right sender.
8. **Migrate callers in batches.** Each time you replace a group of combined classes, re-run tests and inspect configuration.
9. **Remove legacy paths.** Only delete the old combined classes once no callers and no instantiation paths use them.

If rollout must happen in multiple phases, you can keep a temporary adapter with the old API that forwards to the new abstraction. That compatibility adapter is only a bridge during migration; plan to remove it once callers have migrated to avoid maintaining two models long-term.

## 12. Common Pitfalls When Extracting the Implementor

| Pitfall | Consequence | Fix |
|---|---|---|
| Moving all of `send()` into Implementor, including business formatting | Sender must know every notification type | Keep formatting inside RefinedAbstraction |
| Interface accepts a `Notification` object | Implementor depends back on Abstraction | Pass recipient and content using neutral types |
| Abstraction holds a concrete `EmailSender` | Cannot swap in SMS or a fake | Use the `MessageSender` interface type |
| Putting `if (sender instanceof EmailSender)` inside the notification class | Abstraction still knows each backend | Dispatch polymorphically through the interface |
| Extracting an overly broad interface | ConcreteImplementor must stub unsupported operations | Keep the contract small based on actual needs |
| Moving code without verifying behavior | Can alter formatting, errors, or call order | Add characterization tests before refactoring |
| Deleting old classes before migrating all callers | Legacy callers no longer compile or run | Migrate callers and verify before deleting |

## 13. Refactoring Completion Checklist

- [ ] Both dimensions of variation and each dimension's reason to change are identified.
- [ ] The Implementor interface describes only the primitive operations the Abstraction needs.
- [ ] Backend calls and SDK details reside inside ConcreteImplementor classes.
- [ ] Business rules and formatting reside inside the Abstraction or RefinedAbstraction classes.
- [ ] The Abstraction holds the Implementor via composition and receives the dependency via its constructor.
- [ ] There are no concrete type checks or reverse dependencies from Implementor to Abstraction.
- [ ] The composition root selects and wires implementations.
- [ ] Tests confirm behavior before and after refactoring is equivalent.
- [ ] Callers were migrated to the new structure before deleting old combined classes.

Refactoring to Bridge succeeds when a change to a delivery channel affects only ConcreteImplementors and wiring configuration, while a change to a notification type affects only the abstraction side. Extracting the Implementor establishes a clear boundary so both dimensions can evolve independently without losing existing system behavior.
