# Separating Orchestration and Execution Responsibilities in a Use Case

In Bridge, a client request typically flows through two collaborating branches: the **abstraction** branch orchestrates high-level behavior, and the **implementation** branch executes the underlying operations. The Abstraction holds a reference to `Implementor`, invokes the contract exposed by this interface, and receives the returned result or error. The Concrete Implementor handles the details of a specific platform, protocol, or service.

What matters when reading the collaboration flow is understanding which part of the use case each object is responsible for. The client instantiates or receives a matching abstraction/implementation pair and calls the abstraction API. The abstraction decides the business sequence and delegates the appropriate operation. The implementor does not need to know which type of abstraction called it; it only needs to fulfill its own contract.

## Roles in a Single Call

A Bridge structure has four primary roles. They collaborate on the same request but have distinct responsibility boundaries.

| Role | Responsibility in the Call Flow | What to Avoid |
|---|---|---|
| **Client** | Calls the high-level API and uses the result. At the assembly point, chooses an abstraction and a compatible implementor. | Handling platform details itself or calling the concrete implementor directly to bypass the abstraction. |
| **Abstraction** | Provides the API to the client, holds the `Implementor` reference, orchestrates common steps, and delegates underlying operations. | Creating concrete implementors internally or containing conditional branches per platform. |
| **Refined Abstraction** | Extends high-level behavior, adding rules or representations for an abstraction variant. It can inherit the common flow and supply its varying part. | Knowing specific concrete implementor classes or implementing platform sending, drawing, or storage details itself. |
| **Implementor / Concrete Implementor** | The `Implementor` interface defines underlying operations. The Concrete Implementor executes those operations for a specific technology or environment. | Orchestrating the abstraction's business workflow or depending on Refined Abstraction classes. |

The client typically does not need to know the concrete class names on either side. In an application, the composition root (the object assembly point such as startup configuration or a factory) can create `new UrgentNotification(new EmailTransport())` and pass the `Notification` object to the business layer. The business layer only calls `send()`.

## Step-by-Step Collaboration Flow

Consider a notification service. The system has two dimensions of variation: notification type (`BasicNotification`, `UrgentNotification`) and delivery channel (`EmailTransport`, `SmsTransport`). When the client sends an urgent notification via email, the call flow proceeds as follows:

1. **Object assembly.** The composition root creates an `EmailTransport` and passes it into `UrgentNotification`. The field in the abstraction is declared with the `MessageTransport` interface, so the abstraction does not depend on the concrete email class.
2. **Client starts the use case.** The client calls `send(recipient, message)` on an object with the `Notification` API type.
3. **Abstraction orchestrates.** The `send` method validates the input and calls `formatMessage`. This call is resolved according to the actual type of the abstraction, so `UrgentNotification` can add an urgency marker.
4. **Delegating the underlying operation.** After obtaining the content, `Notification` calls `transport.send(recipient, content)` through the `MessageTransport` interface.
5. **Concrete Implementor executes.** The actual object is `EmailTransport`, so Java's dispatch mechanism routes the call to `EmailTransport.send`. This class executes the concrete email sending logic.
6. **Returning the result or error.** When the operation completes, control returns to the abstraction and then back to the client. If the concrete implementor raises an error, the error travels back up the call stack unless a class at the boundary is explicitly designed to translate or handle it.

```mermaid
sequenceDiagram
    actor Client
    participant N as urgent: UrgentNotification
    participant T as channel: MessageTransport
    Client->>N: send(recipient, message)
    N->>N: formatMessage(message)
    Note over N: Dynamic dispatch to UrgentNotification
    N->>T: send(recipient, formattedMessage)
    Note over T: Runtime object is EmailTransport; its send() method executes
    T-->>N: return
    N-->>Client: return or propagate error
```

In the diagram, `T` is a runtime object with reference type `MessageTransport` and actual class `EmailTransport`. The interface does not execute an intermediate block of code; it is the contract Java uses to select the implementing class's method at runtime.

There are two behavior resolution points in a Bridge request:

- The `formatMessage` call is resolved according to the actual abstraction class (`BasicNotification` or `UrgentNotification`). This is variation on the abstraction side.
- The `transport.send` call is resolved according to the actual implementation class (`EmailTransport` or `SmsTransport`). This is variation on the implementation side.

Two independent dispatch points make it possible to replace one side without duplicating classes on the other side.

## Java Example: A Notification Sending Use Case

The following example clearly illustrates the common orchestration part and the channel-specific execution part. `Notification` is the `Abstraction`; `UrgentNotification` is a `Refined Abstraction`; `MessageTransport` is the `Implementor`; `EmailTransport` and `SmsTransport` are `Concrete Implementor`s.

```java
import java.util.Objects;

// Implementor: contract for sending content over a channel.
interface MessageTransport {
    void send(String recipient, String content);
}

// Concrete Implementor A: performs sending via email.
class EmailTransport implements MessageTransport {
    @Override
    public void send(String recipient, String content) {
        System.out.println("Sending email to " + recipient + ": " + content);
    }
}

// Concrete Implementor B: performs sending via SMS.
class SmsTransport implements MessageTransport {
    @Override
    public void send(String recipient, String content) {
        System.out.println("Sending SMS to " + recipient + ": " + content);
    }
}

// Abstraction: owns the common sending flow and delegates the send operation.
abstract class Notification {
    private final MessageTransport transport;

    protected Notification(MessageTransport transport) {
        this.transport = Objects.requireNonNull(transport, "transport");
    }

    public final void send(String recipient, String message) {
        Objects.requireNonNull(recipient, "recipient");
        Objects.requireNonNull(message, "message");

        String content = formatMessage(message);
        transport.send(recipient, content);
    }

    // Extension point on the abstraction side.
    protected abstract String formatMessage(String message);
}

// Refined Abstraction A: standard notification.
class BasicNotification extends Notification {
    public BasicNotification(MessageTransport transport) {
        super(transport);
    }

    @Override
    protected String formatMessage(String message) {
        return message;
    }
}

// Refined Abstraction B: adds an urgency marker to the content.
class UrgentNotification extends Notification {
    public UrgentNotification(MessageTransport transport) {
        super(transport);
    }

    @Override
    protected String formatMessage(String message) {
        return "[URGENT] " + message;
    }
}

public class BridgeCollaborationDemo {
    public static void main(String[] args) {
        // Composition root selects the two variants to combine.
        Notification urgentEmail =
                new UrgentNotification(new EmailTransport());
        Notification basicSms =
                new BasicNotification(new SmsTransport());

        // Client only calls the Abstraction API.
        urgentEmail.send("ops@example.com", "Server needs inspection");
        basicSms.send("0900000000", "Your verification code is 4821");
    }
}
```

Sample output:

```text
Sending email to ops@example.com: [URGENT] Server needs inspection
Sending SMS to 0900000000: Your verification code is 4821
```

Here, `Notification.send` preserves the common sequence: validate data, format the message, then invoke the transport. `UrgentNotification` only decides how to format the content. `EmailTransport` and `SmsTransport` only decide how to send it. If `ScheduledNotification` is added, the abstraction side can introduce a send-time variant; if `PushTransport` is added, the implementation side can introduce a new delivery channel. There is no need to create `UrgentNotificationForPush` or `BasicNotificationForEmail` just to pair the two dimensions.

## What Happens When One Side Changes?

Suppose the client is currently using:

```java
Notification notification =
        new UrgentNotification(new EmailTransport());
notification.send("ops@example.com", "Service disrupted");
```

If you want to send the same notification type over SMS, the assembly point swaps the implementation:

```java
Notification notification =
        new UrgentNotification(new SmsTransport());
```

`UrgentNotification` still formats the message according to the urgency rule. What changes is the object passed into the constructor. Conversely, if you want to change the notification type while still sending via email, simply create `BasicNotification(new EmailTransport())`. The API that the client calls remains `Notification.send`.

Bridge does not require replacing the implementation after the object is created. In the example, the `transport` field is `final`, meaning each notification keeps its chosen channel throughout its lifetime. This is usually the easiest and safest option to understand. If the business genuinely requires changing the channel at runtime, a method to replace the reference can be provided, but you must clearly define when the swap occurs and its effect on in-flight calls.

## Responsibility Boundaries When Errors Occur

The collaboration flow also defines where errors are handled. `Notification` can validate input data and apply common business rules. `EmailTransport` is responsible for errors specific to the email provider; `SmsTransport` is responsible for errors from the SMS gateway. Concrete Implementors should not decide on their own to alter business content or notification type.

Some helpful guidelines:

- **Do not swallow send errors.** If the delivery channel fails, propagate a meaningful error back to the client or convert it into a failure result according to the defined contract.
- **Only translate errors at the appropriate boundary.** Provider-specific exceptions can be translated into `TransportException` so the abstraction or application layer does not depend on external SDKs.
- **Place retries and timeouts in the right spot.** Connection timeouts or retries due to network errors usually belong to the transport. Business-level notification resend policies may belong to an application service. Avoid retrying at multiple layers, which can cause duplicate sends for a single request.
- **Keep necessary data in the contract.** If every channel needs a correlation ID or priority level, represent it in the parameters or a shared request object. Do not force the abstraction to let the concrete implementor reach back into its internal state.

The abstraction can decide the next step after the implementor returns a result, without needing to know SDK, socket, or provider API details. The concrete implementor knows how to send, without needing to know why the business decided to send an urgent notification.

## Testing Along Each Collaboration Boundary

Because the two sides communicate through an interface, each side's responsibilities can be tested separately.

**Testing the Abstraction with a fake implementor.** Create a `FakeMessageTransport` that records the recipient and content received. Pass the fake into `UrgentNotification`, call `send`, and verify that the content has the `[URGENT]` prefix and the transport received the expected recipient. This test verifies orchestration and abstraction variants without sending real emails or SMS.

**Testing the Concrete Implementor against the contract.** For `EmailTransport`, use a fake mail gateway to verify that the address and content are passed correctly. For `SmsTransport`, use a fake SMS client to verify that data is mapped properly to the SMS API. These tests focus on how the concrete class fulfills the `MessageTransport` contract.

**Integration testing at the assembly point.** Verify that configuration selects the right pair, credentials, and appropriate endpoints. You only need to test the supported pairs according to the application's compatibility matrix; there is no need to construct every combination if some pairs are invalid.

Do not write a single test that simultaneously verifies message formatting, calls external services, and checks configuration logic. When a test fails, clear collaboration boundaries help pinpoint the responsible part.

## Common Mistakes When Organizing Collaboration Flow

- **Client calls the concrete implementor directly.** When business code calls `new EmailTransport().send(...)`, the abstraction is no longer a stable entry point and the client must know channel details.
- **Abstraction creates the implementation itself.** If `Notification`'s constructor chooses `new EmailTransport()` itself, changing channels may force changes to the abstraction. Inject the dependency from the assembly point.
- **Concrete Implementor orchestrates business logic.** `EmailTransport` should not decide which notification is urgent or pick `UrgentNotification` itself. It only fulfills the send contract.
- **Implementor depends back on the abstraction.** If `MessageTransport` has to receive the entire `Notification` object and call back into its internal methods, the two dimensions become tightly coupled and the flow becomes hard to follow.
- **Duplicating orchestration across subclasses.** If every refined abstraction independently validates input, logs, sends, and handles errors in its own way, the common workflow should be moved back to the abstraction or an appropriate application service.
- **Putting all business logic into Concrete Implementors.** Concrete classes may need to transform data for the platform, but they should not own rules such as priority, sending conditions, or business content.

## Distinguishing Bridge Flow from Adapter and Strategy

Adapter also forwards calls, but its primary goal is to convert an existing interface into an interface the client expects. In a Bridge flow, `MessageTransport` is a contract intentionally designed for the abstraction; if a legacy email SDK has an incompatible API, you can use an Adapter to wrap that SDK into `MessageTransport`.

Strategy can also be invoked through an interface that a context holds via composition. However, Strategy focuses on swapping an algorithm or policy for the same behavior. Bridge organizes two independent dimensions of variation: the abstraction type orchestrates the use case, and the implementation type performs the underlying operation. An application can use Strategy inside `Notification` to choose a formatting policy while simultaneously using Bridge to decouple delivery channels.

When tracing a Bridge request, ask: which API does the client call, which common steps does the abstraction execute, what is delegated through the implementor, which concrete class executes the call, and along which path does the result or error return? If every answer points to a clear responsibility, the collaboration flow is easy to extend, test, and maintain.
