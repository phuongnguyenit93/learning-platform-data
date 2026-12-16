# Determining Who Is Responsible for Opening, Closing, and Sharing Implementations

Bridge separates abstraction from implementor through composition, but holding a reference to an implementor does not automatically determine who owns the resource, who must open or close it, and whether that object can be shared across multiple abstractions. These questions belong to object lifecycle management and must be answered explicitly when designing production systems.

In Java, an implementor can be a lightweight object holding no resources, or a client holding a socket, file handle, database connection, or session with an external service. If an abstraction arbitrarily closes a shared implementor, it can break other abstractions. If nobody closes a resource-owning implementor, the application can leak connections or file descriptors.

## Distinguishing Using a Dependency from Owning a Dependency

Consider a notification abstraction holding a delivery channel implementor:

~~~java
interface DeliveryChannel {
    void deliver(String recipient, String content);
}

abstract class Notification {
    private final DeliveryChannel channel;

    protected Notification(DeliveryChannel channel) {
        this.channel = java.util.Objects.requireNonNull(channel);
    }

    public final void send(String recipient, String content) {
        channel.deliver(recipient, content);
    }
}
~~~

The constructor receives a reference and the class invokes methods on that object. This only shows that **Notification uses DeliveryChannel**. It does not prove that **Notification owns DeliveryChannel**.

Two scenarios can share the same field structure yet have different lifecycles:

- A notification is created with a dedicated channel for that single execution. If ownership is transferred into the abstraction, the abstraction can be responsible for closing the channel.
- Multiple notifications share a single channel created and shared by the application. The channel belongs to the application scope or dependency injection container; each notification only borrows it for use.

The rule to uphold is: **the party that creates and manages the resource lifecycle must be clearly identified; a party that only borrows the dependency must not arbitrarily close it**. Constructor injection does not automatically transfer ownership. The contract and assembly must state that ownership explicitly.

## What Components Does Bridge Have in a Resource-Holding Example?

Let us use a notification delivery system:

| Component | Role | Lifecycle Responsibility |
|---|---|---|
| Notification | Abstraction | Uses the channel to send; does not own the channel by default. |
| StandardNotification, SecurityAlert | Refined abstraction | Builds content or business policy; does not open/close the channel. |
| DeliveryChannel | Implementor | Defines operations and the open/close contract if backends hold resources. |
| SmtpChannel, SmsChannel | Concrete implementor | Manages its own connection state or underlying client. |
| Composition root / application container | Assembly site | Chooses scope, creates the resource owner, and closes resources when the scope ends. |

Dependency and ownership diagram:

~~~mermaid
classDiagram
    class Notification {
        -DeliveryChannel channel
        +send()
    }
    class DeliveryChannel {
        <<interface>>
        +open()
        +deliver()
        +close()
    }
    class SmtpChannel
    class SmsChannel
    class ApplicationScope {
        +start()
        +stop()
    }
    Notification o--> DeliveryChannel : Bridge composition
    DeliveryChannel <|.. SmtpChannel
    DeliveryChannel <|.. SmsChannel
    ApplicationScope --> DeliveryChannel : owns
    ApplicationScope ..> Notification : assembles
~~~

The composition root can create the channel, open the channel, inject the channel into multiple abstractions, and then close the channel when the application or scope ends. The abstraction focuses on business logic and does not need to know whether the connection is opened via a socket or an SDK.

## Putting Lifecycle into the Implementor Contract

If all concrete implementors need to be initialized and released, the contract can extend AutoCloseable:

~~~java
interface DeliveryChannel extends AutoCloseable {
    void open();

    void deliver(String recipient, String content);

    @Override
    void close();
}
~~~

In this example, the methods use unchecked exceptions to focus on lifecycle rules. Real-world applications may use specialized exceptions or checked exceptions depending on the underlying library's contract.

Not every implementor needs to hold resources. An immutable or stateless implementor can implement open/close as no-ops if that fits the contract. Do not add lifecycle methods to every interface just because one specific implementation needs them; if some implementors do not need lifecycle management, consider separating the resource-management capability from the core operational contract.

## Example of a Concrete Implementor Managing a Connection

A transport represents an email-sending library client:

~~~java
interface MailTransport extends AutoCloseable {
    void connect();

    void send(String recipient, String content);

    @Override
    void close();
}

final class ConsoleMailTransport implements MailTransport {
    private boolean connected;

    @Override
    public synchronized void connect() {
        if (connected) {
            return;
        }
        connected = true;
        System.out.println("Transport connected");
    }

    @Override
    public synchronized void send(String recipient, String content) {
        if (!connected) {
            throw new IllegalStateException("Transport is not connected");
        }
        System.out.println("Mail to " + recipient + ": " + content);
    }

    @Override
    public synchronized void close() {
        if (!connected) {
            return;
        }
        connected = false;
        System.out.println("Transport closed");
    }
}
~~~

The concrete implementor holds the transport and manages the connection state:

~~~java
import java.util.Objects;

final class SmtpChannel implements DeliveryChannel {
    private enum State {
        NEW,
        OPEN,
        CLOSED
    }

    private final MailTransport transport;
    private State state = State.NEW;

    // Ownership of MailTransport is transferred to SmtpChannel.
    SmtpChannel(MailTransport transport) {
        this.transport = Objects.requireNonNull(transport);
    }

    @Override
    public synchronized void open() {
        if (state == State.OPEN) {
            return;
        }
        if (state == State.CLOSED) {
            throw new IllegalStateException("Channel is already closed");
        }
        transport.connect();
        state = State.OPEN;
    }

    @Override
    public synchronized void deliver(String recipient, String content) {
        if (state != State.OPEN) {
            throw new IllegalStateException("Open channel before delivery");
        }
        transport.send(recipient, content);
    }

    @Override
    public synchronized void close() {
        if (state == State.CLOSED) {
            return;
        }
        try {
            transport.close();
        } finally {
            state = State.CLOSED;
        }
    }
}
~~~

The example defines these rules:

- Calling open multiple times while the channel is open is safe and does not create a second connection.
- Sending is not allowed when the channel is not yet open or is already closed.
- close can be called multiple times but releases the transport only once.
- Once closed, the channel cannot be reopened; to establish a new connection, create a new instance.
- SmtpChannel owns the MailTransport received via constructor and is responsible for closing that transport.

Synchronizing the methods in the example serializes send and close operations. This is easy to understand but can limit throughput. For production clients supporting concurrent calls, rely on the client's thread-safety guarantees and an appropriate shutdown strategy rather than mechanically serializing every send.

## The Abstraction Does Not Open and Close a Borrowed Implementor

The refined abstraction classes only use the channel:

~~~java
import java.util.Objects;

abstract class Notification {
    private final DeliveryChannel channel;

    protected Notification(DeliveryChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    public final void send(String recipient, String content) {
        channel.deliver(recipient, content);
    }
}

final class StandardNotification extends Notification {
    StandardNotification(DeliveryChannel channel) {
        super(channel);
    }
}

final class SecurityAlert extends Notification {
    SecurityAlert(DeliveryChannel channel) {
        super(channel);
    }
}
~~~

Notification does not implement AutoCloseable and does not call channel.open or channel.close. This decision is right when the channel is owned by the application scope and may be shared by multiple notifications. The abstraction only uses the channel during the window in which the owner guarantees the channel is open.

If each Notification is designed to own its own dedicated channel, express that transfer of ownership with an intentional API or factory. Do not force readers to infer ownership merely from whether a field is final or a constructor accepts an object.

## The Composition Root Manages Resources with try-with-resources

When the application scope creates and owns the channel, try-with-resources is a simple way to ensure close is called even if processing throws an error:

~~~java
public class NotificationApplication {
    public static void main(String[] args) {
        DeliveryChannel channel =
                new SmtpChannel(new ConsoleMailTransport());

        try (channel) {
            channel.open();

            Notification standard = new StandardNotification(channel);
            Notification security = new SecurityAlert(channel);

            standard.send(
                    "customer@example.com",
                    "Your order has been confirmed.");
            security.send(
                    "security@example.com",
                    "Unusual login detected.");
        }
    }
}
~~~

Here, the resource variable is declared where it is owned. Both abstractions share the channel, yet neither abstraction closes it. When the try block finishes, the application scope closes the channel exactly once. If open or send throws an exception, Java still calls close when exiting the try block.

In Java 9 and later, a previously declared variable can be used as a resource if it is final or effectively final. For older Java projects, declare the object directly inside the try-with-resources parentheses.

## When a Decorator Participates in Lifecycle Management

A Decorator implements the same interface as the wrapped channel. If the composition root creates a decorator chain and transfers ownership of that chain to the outermost decorator, close must be forwarded through each wrapper layer down to the final resource.

A base decorator can explicitly represent delegate ownership:

~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicBoolean;

enum DelegateOwnership {
    OWNED,
    BORROWED
}

abstract class ChannelDecorator implements DeliveryChannel {
    protected final DeliveryChannel delegate;
    private final DelegateOwnership ownership;
    private final AtomicBoolean closed = new AtomicBoolean();

    protected ChannelDecorator(
            DeliveryChannel delegate,
            DelegateOwnership ownership) {
        this.delegate = Objects.requireNonNull(delegate);
        this.ownership = Objects.requireNonNull(ownership);
    }

    @Override
    public void open() {
        ensureNotClosed();
        delegate.open();
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)
                && ownership == DelegateOwnership.OWNED) {
            delegate.close();
        }
    }

    protected final void ensureNotClosed() {
        if (closed.get()) {
            throw new IllegalStateException("Decorator is closed");
        }
    }
}
~~~

A logging decorator forwards the send operation:

~~~java
final class LoggingChannel extends ChannelDecorator {
    LoggingChannel(
            DeliveryChannel delegate,
            DelegateOwnership ownership) {
        super(delegate, ownership);
    }

    @Override
    public void deliver(String recipient, String content) {
        ensureNotClosed();
        System.out.println("Sending to " + recipient);
        delegate.deliver(recipient, content);
    }
}
~~~

When ownership is OWNED, the decorator takes responsibility for closing the delegate. When ownership is BORROWED, the decorator does not close the delegate; the external owner must still manage it. AtomicBoolean ensures repeated close calls on the same decorator forward only once. If multiple wrappers are marked OWNED for the same delegate, repeated closing can occur across different wrappers; therefore, each resource should have one clear ownership path.

Assembling a chain where the outermost decorator owns the inner layer:

~~~java
DeliveryChannel channel =
        new LoggingChannel(
                new SmtpChannel(new ConsoleMailTransport()),
                DelegateOwnership.OWNED);

try (channel) {
    channel.open();
    Notification notification = new StandardNotification(channel);
    notification.send("customer@example.com", "Your order is ready.");
}
~~~

When closing the outer decorator, ownership propagates down to SmtpChannel, and then SmtpChannel closes MailTransport. The application scope only needs to close the outermost object. Do not separately close both the wrapper and the delegate afterward.

If the decorator only borrows a container-managed singleton, use BORROWED. When the wrapper finishes, the container still owns the singleton and decides when to close it.

## Sharing Implementations: Stateless, Stateful, and Thread-Safe

An implementor may be used by a single abstraction or shared among multiple abstractions. The sharing decision depends on state and concurrency contracts:

| Implementor Type | Shareability | Condition |
|---|---|---|
| Stateless, immutable | Usually broadly shareable | Holds no per-request data; all internal dependencies are also concurrency-safe. |
| Stateful but thread-safe | Shareable within an appropriate scope | State is synchronized and does not mix up data across requests. |
| Stateful, not thread-safe | Should not be shared concurrently | Use separate instances per request/thread or place behind a pool with borrow/return rules. |
| Holds limited resources such as connections | Share via pool or clear owner | Do not let individual abstractions close shared resources themselves. |

A common mistake is storing request data in an implementor field:

~~~java
final class UnsafeChannel implements DeliveryChannel {
    private String currentRecipient;

    @Override
    public void open() {
    }

    @Override
    public void deliver(String recipient, String content) {
        currentRecipient = recipient;
        // Another concurrent call may overwrite currentRecipient.
        System.out.println("Sending to " + currentRecipient);
    }

    @Override
    public void close() {
    }
}
~~~

If the same UnsafeChannel is shared across multiple threads, the currentRecipient field can be overwritten between calls. Per-delivery data should be local variables or method parameters. Keep shared state only when there is a clear reason and proper synchronization.

A stateless implementor can be shared:

~~~java
final class PrefixingChannel implements DeliveryChannel {
    private final String prefix;

    PrefixingChannel(String prefix) {
        this.prefix = java.util.Objects.requireNonNull(prefix);
    }

    @Override
    public void open() {
    }

    @Override
    public void deliver(String recipient, String content) {
        System.out.println(
                prefix + " to " + recipient + ": " + content);
    }

    @Override
    public void close() {
    }
}
~~~

PrefixingChannel has immutable configuration state and holds no per-request data, so it can be shared if its other dependencies also follow that rule. Even so, if the channel implements AutoCloseable, you must identify who owns the shared instance and allow only that owner to close it.

## Choosing a Scope for the Implementation

Scope determines the lifetime and sharing boundaries of an object:

- **Transient:** creates a new instance every time it is needed. The caller creating the object is also typically where it is owned and closed if the instance holds resources.
- **Request-scoped:** one instance serves one request or unit of work. The request scope closes the instance when processing finishes.
- **Application singleton:** one instance shared across the application lifetime. The application container owns opening and closing; the implementor must support concurrent access if multiple requests use it simultaneously.
- **Pooled:** the pool owns the underlying resources. Callers borrow and return resources according to the contract; callers do not close the underlying resource themselves when the right operation is releasing/returning it to the pool.

Do not choose singleton merely to reduce object allocations. For sockets or database connections, a single singleton can bottleneck throughput or be unsafe for concurrent use. Use a pool or a multi-threaded client designed for sharing.

## Replacing Implementations Without Breaking the Lifecycle

Bridge allows replacing the implementor, but the two implementors must have compatible lifecycle contracts:

- If the abstraction is configured with an already-open channel, the new implementation must also be ready to accept calls under the same convention.
- If the composition root owns the resource, replacing the channel must include stopping use of the old instance, closing it, and opening the new instance in a safe order.
- Do not replace a dependency actively used by multiple threads by immediately closing the old instance. You must stop accepting new work, wait for in-flight operations to complete, and only then close it.
- If the new implementation has a different scope or concurrency capability, adjust the sharing configuration accordingly.

Example of switching configuration in a sequential scope:

~~~java
DeliveryChannel oldChannel =
        new SmtpChannel(new ConsoleMailTransport());

try (oldChannel) {
    oldChannel.open();
    Notification first = new StandardNotification(oldChannel);
    first.send("a@example.com", "Sent by old channel");
}

DeliveryChannel newChannel =
        new SmtpChannel(new ConsoleMailTransport());

try (newChannel) {
    newChannel.open();
    Notification second = new SecurityAlert(newChannel);
    second.send("b@example.com", "Sent by replacement channel");
}
~~~

The two scopes are managed sequentially: the old channel is closed before the new channel starts serving. For live systems requiring hot swapping, a drain and safe traffic-switching mechanism is needed instead of directly applying this simple sequence.

## Testing Ownership and Lifecycles

A fake resource that counts open, deliver, and close calls helps verify whether the owner manages them properly:

~~~java
final class CountingChannel implements DeliveryChannel {
    int openCount;
    int deliverCount;
    int closeCount;

    @Override
    public void open() {
        openCount++;
    }

    @Override
    public void deliver(String recipient, String content) {
        deliverCount++;
    }

    @Override
    public void close() {
        closeCount++;
    }
}
~~~

JUnit tests can verify that the abstraction does not close a shared dependency and that a decorator only closes its delegate when given ownership:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ChannelLifecycleTest {
    @Test
    void notificationKhongDongChannelDuocMuon() {
        CountingChannel channel = new CountingChannel();
        Notification notification = new StandardNotification(channel);

        notification.send("user@example.com", "Hello");

        assertEquals(1, channel.deliverCount);
        assertEquals(0, channel.closeCount);
    }

    @Test
    void decoratorBorrowedKhongDongDelegate() {
        CountingChannel channel = new CountingChannel();
        DeliveryChannel wrapper =
                new LoggingChannel(channel, DelegateOwnership.BORROWED);

        wrapper.close();

        assertEquals(0, channel.closeCount);
    }

    @Test
    void decoratorOwnedDongDelegateMotLan() {
        CountingChannel channel = new CountingChannel();
        DeliveryChannel wrapper =
                new LoggingChannel(channel, DelegateOwnership.OWNED);

        wrapper.close();
        wrapper.close();

        assertEquals(1, channel.closeCount);
    }
}
~~~

In real applications, add tests for open failure, close after open failure, send after close, shutdown while calls are in flight, and two abstractions sharing one implementation. Tests must verify that the resource is released exactly once and that no abstraction closes a resource it only borrows.

## Common Mistakes When Managing Lifecycles

| Mistake | Consequence | Fix |
|---|---|---|
| Each abstraction calls close on the implementor | Another abstraction may still be using that resource. | Only the owner closes; borrowing abstractions only use it. |
| No clear owner | The resource may never be released. | Place ownership at the composition root, container, or scope. |
| Closing both the wrapper and delegate separately | May close the same resource multiple times. | Choose a single ownership path; the outermost wrapper closes the owned chain. |
| Sharing a stateful implementor without thread safety | Request data may mix or state may corrupt. | Use separate instances, a pool, or proper synchronization. |
| Calling send before open or after close | Backend is in an invalid state. | Define a state machine and validate state in the implementor. |
| Reopening a closed resource when the backend does not support it | Unpredictable runtime errors. | Clearly specify reopen capability; if unsupported, create a new instance. |
| Using a singleton for limited resources without a pool | Contention, concurrency limits, or sharing bugs. | Choose scope and pooling according to resource characteristics. |
| Retrying or swapping backends while old requests are still running | Can lose results, duplicate sends, or close in-use resources. | Drain in-flight operations before replacing or shutting down. |

## Review Checklist Before Putting Bridge into Production

1. Does each implementor need open/close, or is it just a stateless object?
2. Who creates the resource and who owns the right to close it?
3. Is constructor injection transferring only a reference or also transferring ownership? Is that documented clearly?
4. Does the abstraction only borrow the implementor or actually own it?
5. If a Decorator is present, is delegate ownership OWNED or BORROWED?
6. Is there exactly one close path for each resource?
7. Are states before open, after open, after close, and on open failure defined?
8. Can the implementor be shared across multiple abstractions or threads?
9. If shared, are its internal state and dependencies thread-safe?
10. Does the scope or pool close/return the resource at the right time?
11. Does replacing an implementation or shutting down wait for in-flight operations to complete?
12. Are there tests confirming borrowed dependencies are not accidentally closed and resources do not leak?

The examples use **record** (where applicable), so JDK 16 or later is required; JDK 17 is a suitable choice for new projects. You can place the types in the same package in separate files such as **DeliveryChannel.java**, **MailTransport.java**, **ConsoleMailTransport.java**, **SmtpChannel.java**, **Notification.java**, **StandardNotification.java**, **SecurityAlert.java**, **ChannelDecorator.java**, **LoggingChannel.java**, **NotificationApplication.java**, and **ChannelLifecycleTest.java**. Imports in each code block belong to its respective file; when combining multiple blocks into one file, group imports at the top and declare each once. Place JUnit test classes in a separate test source root.

Bridge defines how the abstraction uses the implementor via composition. For safe operation, you must also determine who owns the implementor, where the resource is opened and closed, and when it can be shared. When ownership, lifecycle, and thread safety are explicitly documented, you can replace implementations without accidentally closing resources or breaking shared abstractions.
