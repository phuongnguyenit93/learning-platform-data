# Combining Bridge and Decorator: Separating the Implementation Dimension and Adding Behavior via Wrappers

Bridge and Decorator can appear together in the same design because they address two different needs. Bridge decouples an abstraction from its implementation so that the two dimensions can evolve independently. Decorator wraps an object sharing the same contract to add behavior before or after a call without modifying the wrapped class.

In Java, both patterns commonly use interfaces, composition, and delegation. The key point is placing the wrapper at the right boundary: a Decorator can wrap the Bridge implementor to add logging, retry, or metrics for every abstraction using that implementor. When composed properly, business types do not have to reimplement these infrastructure behaviors themselves.

## Problem: Multiple Notification Types and Multiple Delivery Channels

Suppose a system needs to send standard notifications and security alerts over email or SMS. The two main dimensions of variation are:

- **Notification type:** standard notification, security alert. Each type has its own business rules.
- **Delivery channel:** email, SMS. Each channel has its own way of communicating with a provider.

This structure fits Bridge well. If inheritance were used for every combination, the number of classes would grow as the product of the two dimensions: **ThongBaoThuongEmail**, **ThongBaoThuongSms**, **CanhBaoBaoMatEmail**, **CanhBaoBaoMatSms**.

In addition to those two dimensions, the system also needs logging and retries when the delivery service is temporarily unavailable. This is additional behavior around the delivery operation. We can use Decorator to wrap **DeliveryChannel**:

| Component | Role |
|---|---|
| **Notification** | Abstraction of Bridge |
| **StandardNotification**, **SecurityAlert** | Refined abstraction |
| **DeliveryChannel** | Implementor of Bridge; also Component of Decorator |
| **EmailChannel**, **SmsChannel** | Concrete implementor |
| **LoggingChannel**, **RetryChannel** | Concrete Decorator wrapping **DeliveryChannel** |

## Looking at the Combined Structure

~~~mermaid
classDiagram
    class Notification {
        -DeliveryChannel channel
        +send(message)
    }
    class StandardNotification
    class SecurityAlert
    class DeliveryChannel {
        <<interface>>
        +deliver(message)
    }
    class EmailChannel
    class SmsChannel
    class DeliveryChannelDecorator {
        -DeliveryChannel delegate
        +deliver(message)
    }
    class LoggingChannel
    class RetryChannel
    Notification <|-- StandardNotification
    Notification <|-- SecurityAlert
    Notification o--> DeliveryChannel : Bridge composition
    DeliveryChannel <|.. EmailChannel
    DeliveryChannel <|.. SmsChannel
    DeliveryChannel <|.. DeliveryChannelDecorator
    DeliveryChannelDecorator <|-- LoggingChannel
    DeliveryChannelDecorator <|-- RetryChannel
    DeliveryChannelDecorator o--> DeliveryChannel : wraps
~~~

The two composition relationships serve different purposes:

- **Notification** holds **DeliveryChannel** to decouple the notification type from the delivery channel. This is Bridge.
- **DeliveryChannelDecorator** holds another **DeliveryChannel** and forwards the call after adding behavior. This is Decorator.

Both the decorator and the implementor use the same **DeliveryChannel** interface, so the abstraction can use either a raw channel or a decorated channel without knowing its concrete class.

## Defining the Delivery Channel Contract

First, create an immutable message model. The message ID can be used as an idempotency key when the provider supports deduplication:

~~~java
import java.util.Objects;

enum Priority {
    NORMAL,
    HIGH,
    CRITICAL
}

record NotificationMessage(
        String id,
        String recipient,
        String content,
        Priority priority) {

    NotificationMessage {
        id = requireText(id, "Message id");
        recipient = requireText(recipient, "Recipient");
        content = requireText(content, "Content");
        Objects.requireNonNull(priority, "Priority");
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field + " cannot be null");
        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " cannot be blank");
        }
        return normalized;
    }
}
~~~

The **DeliveryChannel** interface describes the send operation. **DeliveryException** provides information so the retry decorator can distinguish transient failures from non-recoverable errors:

~~~java
final class DeliveryException extends Exception {
    private final boolean transientFailure;

    DeliveryException(
            String message,
            boolean transientFailure,
            Throwable cause) {
        super(message, cause);
        this.transientFailure = transientFailure;
    }

    boolean isTransientFailure() {
        return transientFailure;
    }
}

interface DeliveryChannel {
    void deliver(NotificationMessage message) throws DeliveryException;
}
~~~

The contract should clearly state that implementations must preserve the recipient, content, and priority. Errors from an SDK or provider should be translated into **DeliveryException** with shared semantics so decorators and abstractions do not depend on platform-specific exceptions.

## Creating Concrete Implementors for Email and SMS

Both channels implement the same contract but have their own delivery mechanisms:

~~~java
final class EmailChannel implements DeliveryChannel {
    @Override
    public void deliver(NotificationMessage message)
            throws DeliveryException {
        // Replace this illustration with an actual email provider call.
        System.out.println(
                "EMAIL to=" + message.recipient()
                + ", priority=" + message.priority()
                + ", content=" + message.content());
    }
}

final class SmsChannel implements DeliveryChannel {
    @Override
    public void deliver(NotificationMessage message)
            throws DeliveryException {
        // Replace this illustration with an actual SMS provider call.
        System.out.println(
                "SMS to=" + message.recipient()
                + ", priority=" + message.priority()
                + ", content=" + message.content());
    }
}
~~~

These classes only care about how to send over their channel. They do not decide which notification is a security alert, nor do they add shared logging or retry policies themselves.

## Building the Bridge Abstraction and Refined Abstractions

**Notification** holds the implementor via constructor injection. The **send** method constructs the message according to the refined abstraction's policy and delegates to the channel:

~~~java
import java.util.Objects;

abstract class Notification {
    private final DeliveryChannel channel;

    protected Notification(DeliveryChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    public final void send(
            String id,
            String recipient,
            String content) throws DeliveryException {
        NotificationMessage message = new NotificationMessage(
                id, recipient, content, priority());
        channel.deliver(message);
    }

    protected abstract Priority priority();
}

final class StandardNotification extends Notification {
    StandardNotification(DeliveryChannel channel) {
        super(channel);
    }

    @Override
    protected Priority priority() {
        return Priority.NORMAL;
    }
}

final class SecurityAlert extends Notification {
    SecurityAlert(DeliveryChannel channel) {
        super(channel);
    }

    @Override
    protected Priority priority() {
        return Priority.CRITICAL;
    }
}
~~~

The abstraction does not know whether the concrete channel is email, SMS, or a decorated object. The refined abstractions only define business differences—in this case, the priority level. If a new notification type is needed, we add a refined abstraction without creating a separate class per channel.

## Building the Base Decorator Class

A decorator must implement the same interface as the object it wraps. The base class holds another **DeliveryChannel** and forwards calls:

~~~java
import java.util.Objects;

abstract class DeliveryChannelDecorator implements DeliveryChannel {
    protected final DeliveryChannel delegate;

    protected DeliveryChannelDecorator(DeliveryChannel delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }
}
~~~

Wrappers can be nested in multiple layers. Each layer only needs to know the **DeliveryChannel** contract; it does not need to know whether the inner object is **EmailChannel**, **SmsChannel**, or another decorator.

## Adding Logging with a Decorator

**LoggingChannel** records the start, successful outcome, and failure, then preserves the delegate's result or exception:

~~~java
final class LoggingChannel extends DeliveryChannelDecorator {
    LoggingChannel(DeliveryChannel delegate) {
        super(delegate);
    }

    @Override
    public void deliver(NotificationMessage message)
            throws DeliveryException {
        System.out.println("Delivering message id=" + message.id());
        try {
            delegate.deliver(message);
            System.out.println("Delivered message id=" + message.id());
        } catch (DeliveryException ex) {
            System.err.println(
                    "Delivery failed for id=" + message.id()
                    + ": " + ex.getMessage());
            throw ex;
        }
    }
}
~~~

Logging does not modify the content, recipient, or priority. It adds observability to the delivery operation and rethrows errors so the caller can still handle them according to the contract.

## Adding Retry with a Decorator

**RetryChannel** retries when an error is marked as transient and the maximum number of attempts has not been exceeded:

~~~java
final class RetryChannel extends DeliveryChannelDecorator {
    private final int maxAttempts;

    RetryChannel(DeliveryChannel delegate, int maxAttempts) {
        super(delegate);
        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                    "maxAttempts must be at least 1");
        }
        this.maxAttempts = maxAttempts;
    }

    @Override
    public void deliver(NotificationMessage message)
            throws DeliveryException {
        for (int attempt = 1; ; attempt++) {
            try {
                delegate.deliver(message);
                return;
            } catch (DeliveryException ex) {
                if (!ex.isTransientFailure() || attempt >= maxAttempts) {
                    throw ex;
                }
                System.out.println(
                        "Retry " + (attempt + 1)
                        + "/" + maxAttempts
                        + " for message id=" + message.id());
            }
        }
    }
}
~~~

This is an example illustrating a simple retry policy. In a real system, you should add backoff, jitter, deadlines, a total time limit, and metrics. In particular, a timeout does not prove that the provider has not processed the message. Retrying is only safe when the operation is idempotent or the provider supports an idempotency key such as **NotificationMessage.id()**. Otherwise, retries can send duplicate notifications.

## Wiring Bridge Together with Decorators

The composition root selects a concrete channel, wraps it with the required decorators, and passes the result into the abstraction:

~~~java
public class BridgeDecoratorDemo {
    public static void main(String[] args) throws DeliveryException {
        DeliveryChannel emailWithPolicies =
                new RetryChannel(
                        new LoggingChannel(new EmailChannel()),
                        3);

        Notification standard = new StandardNotification(emailWithPolicies);
        Notification security = new SecurityAlert(emailWithPolicies);

        standard.send(
                "MSG-100",
                "customer@example.com",
                "Your order has been confirmed.");

        security.send(
                "MSG-101",
                "security@example.com",
                "Unusual sign-in detected.");

        DeliveryChannel smsWithLogging =
                new LoggingChannel(new SmsChannel());
        Notification smsAlert = new SecurityAlert(smsWithLogging);
        smsAlert.send(
                "MSG-102",
                "+84000000000",
                "Please review your account activity.");
    }
}
~~~

In the wiring above:

- **SecurityAlert** can send via email or SMS because both implement **DeliveryChannel**.
- Logging and retry can be added to a channel without modifying the underlying channel.
- **Notification** only calls **deliver**; it does not inspect decorator or concrete channel classes.
- Multiple abstractions can share a single decorated channel if the implementor's lifecycle and thread safety allow it.

## Wrapping Order Changes Behavioral Scope

Decorators are nested in order, so the position of each wrapper affects what is observed:

~~~java
DeliveryChannel logEachAttempt =
        new RetryChannel(
                new LoggingChannel(new EmailChannel()),
                3);

DeliveryChannel logWholeOperation =
        new LoggingChannel(
                new RetryChannel(new EmailChannel(), 3));
~~~

With **logEachAttempt**, **RetryChannel** calls **LoggingChannel** on every attempt, so each attempt is logged. With **logWholeOperation**, **LoggingChannel** wraps **RetryChannel**, so it logs once for the entire logical operation while retries happen inside.

There is no single right order for every system. Choose based on operational needs and document the order explicitly in the composition root. If you add metrics, tracing, caching, or rate limiting, you also need to decide whether each decorator measures one logical call or each backend call.

## Collaboration Flow When Sending a Notification

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as SecurityAlert
    participant R as RetryChannel
    participant L as LoggingChannel
    participant E as EmailChannel
    C->>N: send(id, recipient, content)
    activate N
    N->>N: create NotificationMessage(CRITICAL)
    N->>R: deliver(message)
    activate R
    R->>L: deliver(message)
    activate L
    L->>E: deliver(message)
    E-->>L: success or DeliveryException
    L-->>R: result or DeliveryException
    R-->>N: result after retry if needed
    deactivate L
    deactivate R
    N-->>C: completed or exception
    deactivate N
~~~

**SecurityAlert** only knows the **DeliveryChannel** interface. The decorators receive the same message and forward it according to the assembled order. **EmailChannel** performs the final operation. When switching to SMS or changing decorators, the refined abstraction does not need modification.

## Testing Both Bridge Dimensions and Decorator Behavior

A fake channel can record received messages to test the abstraction without sending real emails or SMS messages:

~~~java
import java.util.ArrayList;
import java.util.List;

final class RecordingChannel implements DeliveryChannel {
    private final List<NotificationMessage> received = new ArrayList<>();

    @Override
    public void deliver(NotificationMessage message) {
        received.add(message);
    }

    List<NotificationMessage> received() {
        return List.copyOf(received);
    }
}
~~~

JUnit can verify that notification types preserve their semantics when using a fake channel:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BridgeDecoratorTest {
    @Test
    void refinedAbstractionGuiDungMucUuTienQuaImplementor() throws Exception {
        RecordingChannel channel = new RecordingChannel();
        Notification alert = new SecurityAlert(channel);

        alert.send("MSG-1", "security@example.com", "Check sign-in");

        assertEquals(1, channel.received().size());
        assertEquals(Priority.CRITICAL, channel.received().get(0).priority());
        assertEquals("security@example.com",
                channel.received().get(0).recipient());
    }

    @Test
    void decoratorChuyenTiepThongDiepKhongThayDoiNoiDung() throws Exception {
        RecordingChannel recording = new RecordingChannel();
        DeliveryChannel decorated =
                new LoggingChannel(new RetryChannel(recording, 2));
        Notification notification = new StandardNotification(decorated);

        notification.send("MSG-2", "user@example.com", "Hello");

        assertEquals("Hello", recording.received().get(0).content());
        assertEquals(Priority.NORMAL, recording.received().get(0).priority());
    }
}
~~~

Additional tests should cover **RetryChannel**: delegate throws a transient error on the first attempt then succeeds, non-transient errors are not retried, and the error is still thrown when attempts are exhausted. For real-world retries, tests should also verify that the same idempotency key is used across all attempts.

## How Do Bridge and Decorator Differ in What They Contribute?

| Question | Bridge | Decorator |
|---|---|---|
| Primary intent | Separate two independent dimensions of variation. | Add responsibilities to an object by wrapping it. |
| Core relationship | Abstraction holds an implementor. | Decorator holds a component with the same interface. |
| Why add classes? | Add a new abstraction type or implementation mechanism. | Add optional, composable behaviors. |
| Can layers be stacked? | Different implementors can be chosen; does not necessarily nest layers. | Multiple decorators can be nested to combine behaviors. |
| Modify original object? | Not required to separate the two dimensions. | Not required to modify the wrapped component. |

Bridge does not provide logging or retry on its own; Decorator does not create two independent hierarchies on its own. Combine them when a system needs both to separate abstraction/implementation and to attach toggleable behaviors around the implementation.

## Choosing to Wrap the Implementor or the Abstraction

A decorator can wrap any object with a suitable contract. The wrapping location depends on the behavior being added:

- **Wrap the implementor:** provider communication logging, connection retries, per-backend metrics, or rate limiting. Every abstraction using that channel receives the shared behavior.
- **Wrap the abstraction:** caching business results, auditing by notification type, or authorization checks at the notification operation level. The behavior applies only to the wrapped abstraction.

If wrapping **DeliveryChannel**, the wrapper must implement **DeliveryChannel**. If wrapping **Notification**, the wrapper must implement the corresponding abstraction API. Avoid placing a decorator at a lower layer if it needs to understand business policies that only exist at a higher layer.

## Common Mistakes When Combining the Two Patterns

| Mistake | Consequence | Resolution |
|---|---|---|
| Letting **Notification** instantiate **EmailChannel** itself | Bridge becomes tightly coupled to one implementor. | Inject **DeliveryChannel** from the composition root. |
| Decorator does not implement the same interface as the component | Cannot substitute the component in configuration. | Have the decorator implement **DeliveryChannel** and hold a delegate of the same type. |
| **LoggingChannel** alters content or priority | The wrapper changes contract semantics. | Keep data unchanged; add only observation behavior. |
| Retrying every exception | Retries authentication or invalid-data errors, creating unnecessary load. | Only retry transient failures per the contract. |
| Retrying non-idempotent send operations | Can send duplicates on ambiguous timeouts. | Use an idempotency key or do not retry automatically. |
| Placing business decorators on the implementor | The delivery channel must know notification types. | Choose the wrapping layer based on the added behavior's responsibility. |
| Nesting multiple decorators without documenting order | Hard to understand the scope of logging, retry, and metrics. | Assemble explicitly at the composition root and test the ordering. |
| Creating decorators for every minor behavior with no need to vary | Increases class count and unnecessary complexity. | Only wrap behaviors that are genuinely configurable or reusable. |

## Design Process When Combining Bridge and Decorator

1. Identify the two independent dimensions of variation and define the corresponding abstraction and implementor.
2. Define the implementor interface with clear enough semantics that multiple concrete implementors can substitute for one another.
3. Determine whether the additional behavior belongs to the business layer or the implementation layer.
4. Create decorators that implement the same interface as the component and hold a delegate via composition.
5. Choose the decorator nesting order at the composition root; clearly document the scope of each wrapper.
6. Pass the wrapped object into the abstraction like a regular implementor.
7. Test the abstraction/implementor matrix and separately test decorator behavior and ordering.
8. Verify that decorators do not break the contract, swallow errors, or cause unintended side effects.

The examples use **record** and **Stream.toList()**, so JDK 16 or higher is required; JDK 17 is a suitable choice for new projects. Types in the same package can be placed in separate files such as **NotificationMessage.java**, **DeliveryException.java**, **DeliveryChannel.java**, **EmailChannel.java**, **SmsChannel.java**, **Notification.java**, **StandardNotification.java**, **SecurityAlert.java**, **DeliveryChannelDecorator.java**, **LoggingChannel.java**, **RetryChannel.java**, and **BridgeDecoratorDemo.java**. Imports in each code block belong to their respective files; when combining multiple blocks into one file, consolidate imports at the top and declare each only once. Place JUnit test classes in a separate test source root.

Bridge establishes a boundary between two dimensions of variation; Decorator adds behavior by wrapping an object that adheres to the same contract. When decorators are placed at the right layer, you can swap delivery channels, change notification types, and toggle logging or retry without multiplying classes for every combination.
