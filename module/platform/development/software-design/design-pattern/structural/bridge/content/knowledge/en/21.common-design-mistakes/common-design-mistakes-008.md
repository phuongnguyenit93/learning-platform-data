# Creating Too Many Intermediate Layers When Simple Composition Already Solves the Requirement

Bridge helps separate two independent dimensions of variation, yet not every replaceable dependency needs a Bridge hierarchy. If an application has only one high-level behavior and needs to use a collaborator through an interface, simple composition is usually enough. Adding multiple facades, factories, adapters, or abstractions that merely forward calls can make code harder to trace without adding valuable extensibility.

Choose the smallest structure that accurately reflects the system's reasons to change. Use Bridge when both the abstraction side and the implementation side have variants that need to evolve independently. If you only need to swap a single collaborator, inject that collaborator into the consuming class and keep the contract clear.

## Signs You Are Creating Too Many Intermediate Layers

A design may be over-engineered when a call path passes through several classes where each class:

- Receives a call and forwards it to a single method with the exact same arguments.
- Adds no business rules, data transformation, resource protection, or meaningful policy.
- Exists only to hide the name of the next object, while the client has no need for a different API.
- Forces readers to open multiple files just to find where the work actually happens.
- Has its own factory despite instantiating a single fixed concrete class with no configuration options.
- Creates an interface for every class without a real change boundary or replacement need.

For example, a reminder-sending flow might be split into:

```mermaid
flowchart TD
    C[ReminderController] --> F[ReminderFacade]
    F --> A[ReminderApplicationService]
    A --> P[ReminderSenderProxy]
    P --> D[ReminderSenderAdapter]
    D --> S[EmailSender]
```

If four intermediate layers only pass along the same `sendReminder(...)` call, they do not establish four separate responsibilities. They only multiply the places to read, debug, and test.

Do not judge solely by class count. An intermediate layer still provides value if it actually checks permissions, converts protocols, executes retries, records telemetry, manages transactions, or isolates an external dependency. Evaluate the responsibility each layer adds, not class names or line counts.

## When Simple Composition Is Enough

Suppose the application has only one kind of behavior: sending reminders. Delivery can switch between email and SMS, yet there are no multiple abstraction types with distinct rules that must combine across multiple channels. One collaborator interface and constructor injection suffice:

```java
interface MessageSender {
    void send(String recipient, String subject, String body);
}

class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.println("Email to " + recipient + ": " + subject);
    }
}

class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.println("SMS to " + recipient + ": " + body);
    }
}

class ReminderService {
    private final MessageSender sender;

    ReminderService(MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    public void sendReminder(String recipient, String message) {
        String subject = "Reminder";
        sender.send(recipient, subject, message);
    }
}
```

The composition root chooses the collaborator and injects it into the service:

```java
MessageSender sender = new EmailSender();
ReminderService reminders = new ReminderService(sender);
reminders.sendReminder("user@example.test", "Meeting starts at 9 AM.");
```

When SMS is needed, the composition root can instantiate `SmsSender` instead of `EmailSender`. `ReminderService` keeps a single stable responsibility: constructing and sending reminders. It needs no `ReminderAbstraction`, `ReminderImplementationBridge`, `SenderFactoryFacade`, or per-pair combination classes.

This design still uses interfaces and composition. It simply does not need Bridge yet because there are not two independent hierarchies of variation. If later the product introduces multiple reminder types with distinct high-level behaviors and each needs to work across multiple independent channels, re-evaluate then.

## Distinguishing Simple Composition from Bridge

| Criterion | Simple Composition | Bridge |
|---|---|---|
| Goal | Inject a dependency so a class can perform its work. | Separate two dimensions of variation that can expand independently. |
| Abstraction side | Typically one service or one stable API. | Can have an Abstraction and multiple Refined Abstractions. |
| Implementation side | An interface with one or a few interchangeable implementations. | Implementor contract and Concrete Implementors form their own axis of variation. |
| Number of combinations | No two-dimensional matrix to manage. | Avoids creating a class per abstraction/implementation pair. |
| Adding a variant | Usually add one collaborator or configuration. | Can add a class on one side without editing the hierarchy on the other side. |
| Example | `ReminderService` using `MessageSender`. | `Alert`/`SecurityAlert` combined with `EmailChannel`/`SmsChannel`/`PushChannel`. |

The difference does not lie in having an interface or swapping objects at runtime. Both structures can use interfaces, composition, and constructor injection. The difference is whether two axes of variation must be separated and evolved independently.

## When Does Bridge Actually Help?

Suppose the product expands from a single reminder type into multiple alert types:

- `SecurityAlert` has its own priority rules, content, and acknowledgment handling.
- `BillingAlert` has its own content rules and payment links.
- Each of these alerts can be sent over email, SMS, or push notification.

Now two dimensions of variation are independent: alert type and delivery channel. Creating combined classes such as `SecurityEmailAlert`, `SecuritySmsAlert`, `BillingEmailAlert`, `BillingSmsAlert`, and multiplying further when adding push causes the class count to grow across every combination.

Bridge models both sides cleanly:

```mermaid
classDiagram
    class Alert {
        <<abstract>>
        -AlertChannel channel
        +send()
        #createMessage()
    }
    class SecurityAlert {
        #createMessage()
    }
    class BillingAlert {
        #createMessage()
    }
    class AlertChannel {
        <<interface>>
        +deliver(message)
    }
    class EmailChannel
    class SmsChannel
    class PushChannel
    Alert <|-- SecurityAlert
    Alert <|-- BillingAlert
    Alert --> AlertChannel : composition
    AlertChannel <|.. EmailChannel
    AlertChannel <|.. SmsChannel
    AlertChannel <|.. PushChannel
```

Each alert type is responsible for building content and high-level rules. Each channel is responsible for delivering the message over a specific technology. Sending a message requires no knowledge of the concrete alert class, and composing alert content requires no knowledge of the concrete channel.

Abbreviated Java example:

```java
interface AlertChannel {
    void deliver(String recipient, String message);
}

class EmailChannel implements AlertChannel {
    public void deliver(String recipient, String message) {
        System.out.println("Email -> " + recipient + ": " + message);
    }
}

class SmsChannel implements AlertChannel {
    public void deliver(String recipient, String message) {
        System.out.println("SMS -> " + recipient + ": " + message);
    }
}

abstract class Alert {
    private final AlertChannel channel;
    private final String recipient;

    protected Alert(AlertChannel channel, String recipient) {
        this.channel = java.util.Objects.requireNonNull(channel);
        this.recipient = java.util.Objects.requireNonNull(recipient);
    }

    public final void send() {
        channel.deliver(recipient, createMessage());
    }

    protected abstract String createMessage();
}

class SecurityAlert extends Alert {
    private final String event;

    SecurityAlert(AlertChannel channel, String recipient, String event) {
        super(channel, recipient);
        this.event = event;
    }

    protected String createMessage() {
        return "Security alert: " + event;
    }
}

class BillingAlert extends Alert {
    private final long overdueAmount;

    BillingAlert(AlertChannel channel, String recipient, long overdueAmount) {
        super(channel, recipient);
        this.overdueAmount = overdueAmount;
    }

    protected String createMessage() {
        return "Overdue payment: " + overdueAmount;
    }
}
```

The composition root pairs valid combinations:

```java
Alert securityByEmail = new SecurityAlert(
        new EmailChannel(), "security@example.test", "Unusual login");

Alert billingBySms = new BillingAlert(
        new SmsChannel(), "+84000000000", 250000);

securityByEmail.send();
billingBySms.send();
```

When `PushChannel` is added, `SecurityAlert` and `BillingAlert` require no changes as long as they depend only on `AlertChannel`. When `InventoryAlert` is added, existing channels do not need to know the new class either. This is a case where two dimensions of variation are genuinely separated.

## Do Not Create Intermediate Layers Just to Forward Calls

An intermediate layer should exist when it creates a meaningful boundary or policy. Compare the two cases:

| Intermediate Layer | Valuable When | Removable When |
|---|---|---|
| Facade | Provides a simplified API for a complex subsystem. | Merely renames a method and calls one underlying method. |
| Adapter | Converts incompatible interfaces, data, or protocols. | Both interfaces already share a contract with no conversion needed. |
| Decorator | Adds responsibilities such as logging, retry, or caching without editing the original object. | Only forwards calls with no added behavior. |
| Proxy | Controls access, lazy loading, remote calls, or lifecycle. | Performs no control or extra behavior. |
| Factory | Encapsulates creation choices or workflows with branches, configuration, or rules. | Only constructs one fixed concrete class with a single `new`. |
| Bridge Abstraction | High-level behavior hierarchy needs to combine independently with an implementor hierarchy. | There is only one service and one simple dependency. |

Do not remove a class just because it has few lines of code. A protocol-converting adapter or latency-measuring decorator can be tiny yet carry a clear responsibility. Conversely, a chain of several classes passing identical arguments and results untouched usually adds no value.

## How to Simplify a Design with Too Many Layers

When encountering too many intermediate layers, trace a real use case and record what each layer contributes:

1. **Trace a call from client to execution.** Record the classes traversed and methods called at each step.
2. **Locate where real work happens.** Find the class executing business rules, data conversion, I/O, or policy. Remaining classes may be pure pass-throughs.
3. **Check why each boundary exists.** Ask whether it protects a dependency, clarifies ownership, creates an extension point, or isolates a technology.
4. **Keep valuable interfaces.** If a service needs interchangeable implementations, testing with fakes, or depends on an external port, an interface can still be justified even with only one implementation today.
5. **Collapse pass-through layers.** When two classes share the same responsibility without distinct contracts, route calls directly through the needed dependency.
6. **Keep object creation at the composition root.** Avoid having each intermediate layer instantiate the next layer if that obscures dependencies.
7. **Re-run behavioral tests.** Verify results, exceptions, logging, authorization, retries, and side effects remain intact.

Do not merge classes with different responsibilities solely to reduce file count. The goal is cutting unnecessary indirection while preserving meaningful boundaries.

## Testing a Simple Structure

With simple composition, a service can be tested using a fake collaborator without setting up multiple factories or facades:

```java
class RecordingSender implements MessageSender {
    String recipient;
    String subject;
    String body;

    @Override
    public void send(String recipient, String subject, String body) {
        this.recipient = recipient;
        this.subject = subject;
        this.body = body;
    }
}

// In test:
RecordingSender sender = new RecordingSender();
ReminderService service = new ReminderService(sender);

service.sendReminder("person@example.test", "Submit today's report");

// Assert that sender received the expected recipient, subject, and body.
```

With a true Bridge, also test cross-combination dimensions: one abstraction with multiple suitable implementors, and one implementor with multiple refined abstractions. Use contract tests to verify all concrete implementors follow identical semantics. You do not need intermediate test helper layers per pair when fake implementors and factory tests suffice.

## Questions to Ask Before Adding a New Layer

- Does this class have a distinct rule or responsibility describable in a single sentence?
- Does it transform data, protect a boundary, manage resources, or enforce a policy?
- If this class were removed and the dependency called directly, would behavior or contract change?
- Are there two independent dimensions of variation that must evolve separately, or just one replaceable dependency?
- Does this interface help testing or isolate technology, or does it merely mirror a single concrete class with no real need?
- Does a factory handle enough choices or creation rules to justify existing?
- Does each layer make control flow easier to understand, or force readers to jump across more files?

If the answers show that only one replaceable collaborator is needed, use simple composition. If two dimensions of variation can expand independently and failing to separate them produces combined classes or cross-cutting coupling, Bridge is the reasonable choice.

## Distinguishing from Strategy and Other Patterns

A `MessageSender` may resemble Strategy because the service delegates sending work to a selected implementation. If the task is merely picking a sending method, that is composition with a simple policy/strategy. Only when multiple notification types have distinct high-level behaviors and multiple delivery channels must combine independently does the Bridge structure bring real benefit.

Adapter resolves incompatibility between two interfaces; Decorator wraps an object with extra behavior; Proxy controls access; Facade simplifies a subsystem. These patterns can live inside Bridge's implementation or be used on their own. There is no reason to add them just to stack another layer of abstraction.

A good design is not measured by the number of interfaces or intermediate classes. It is judged by whether each abstraction protects a real reason to change, dependencies stay clear, and readers can follow calls without wading through meaningless forwarding layers. Simple composition is the right choice whenever it satisfies the requirement; Bridge should appear only when two independent dimensions of variation truly need separation.
