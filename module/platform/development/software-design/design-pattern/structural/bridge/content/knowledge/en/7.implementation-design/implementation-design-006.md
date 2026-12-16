# Designing Stateless and Stateful Implementations

## Two Ways of Holding State on the Implementor Side

In the **Bridge** pattern, the abstraction holds a reference to an `Implementor` interface and delegates underlying operations through that interface. `ConcreteImplementor` classes can differ in how they manage state: some implementations keep no mutable state across calls, while others must retain state to maintain sessions, connections, buffers, or processing progress.

This difference directly affects instantiation, object sharing, concurrency handling, error recovery, and resource cleanup. Choosing the right state model makes implementations substitutable without forcing the abstraction or clients to know backend details.

The running example throughout this lesson is a notification system. The `Notification` abstraction has variants such as standard notifications and urgent notifications. The `MessageChannel` implementor can be realized by an HTTP channel that keeps no object-level session, or a session channel that must maintain a session ID and message sequence numbers.

After this lesson, you will be able to:

- Distinguish stateless implementations from stateful implementations.
- Identify which kind of state belongs to the abstraction and which belongs to the concrete implementor.
- Design constructors, lifecycles, and ownership scopes for stateful implementations.
- Determine how to share objects safely when used concurrently by multiple threads.
- Test substitutability, state isolation, and failure recovery.

## Stateless Implementations

An implementation is considered **stateless** when it does not retain data that changes per request or tracks a client's progress across calls. Each invocation receives all required data through parameters, performs the work using local variables, and returns a result. The object can still have fields, as long as they are immutable configuration or dependencies.

For example, `StatelessHttpChannel` holds an endpoint and a configured HTTP transport. When sending a notification, it receives content via parameters, builds a local request, and returns a reference ID. It does not retain the last recipient, last message content, send count, or user-specific state.

Common characteristics:

- Fields are `final` and hold immutable configuration or externally managed dependencies.
- Per-request data lives only on the stack or in local variables of the call.
- No state reset operation is needed between two clients.
- A single instance can be reused across many requests if the dependencies it calls support concurrent access.
- Unit tests are usually easy to write because results depend on parameters and dependency responses.

Stateless does not mean having zero fields or using no resources. An HTTP client can manage an internal connection pool; the channel can still hold no per-user business state. What to examine is what state the instance owns, whether it mutates between calls, and whether sharing it affects other clients.

## Stateful Implementations

A **stateful** implementation retains data that changes across multiple calls to maintain operational context. That state may be a session ID, device connection, protocol sequence number, stream read position, accumulated buffer, or transaction state.

For example, a socket-based communication channel may need to open a session once, send multiple messages with incrementing sequence numbers, and then close the session. Each `send` call depends on state established by previous calls. If every send opened a new session, the implementation would no longer follow the protocol correctly.

Common characteristics:

- The instance holds mutable state such as `sessionId`, `connected`, `sequenceNumber`, or buffers.
- Valid states and state transitions must be defined, such as `DISCONNECTED → CONNECTED → CLOSED`.
- Who creates, shares, closes, and recovers the object must be determined.
- Concurrent access must be controlled so two calls do not corrupt session data.
- Mid-session errors can cause in-memory state to go out of sync with backend state.

A stateful implementation is not inherently bad design. It is appropriate when the protocol or resource requires maintaining context. Problems arise when ownership scope is unclear, state is shared across unrelated clients, or the abstraction has to know session details to use the implementation.

## Placing State on the Right Side of Bridge

Distinguish the abstraction's business state from the implementation's technical state.

| State category | Example | Appropriate location |
| --- | --- | --- |
| Business state | Notification priority, content type, delivery policy | Abstraction or domain object |
| Single-request data | Recipient, content, correlation ID | Immutable request object passed through the interface |
| Protocol state | Session ID, sequence number, connection status | Stateful ConcreteImplementor |
| Implementation configuration | Endpoint URL, timeout, queue name | Immutable configuration injected into the concrete implementor |
| Shared resources | HTTP connection pool or thread-safe SDK client | Dependency managed by the application lifecycle |

Do not store the recipient or content of the latest request in a channel field if that information is needed only for a single send. Conversely, do not force the abstraction to manage sockets, session IDs, or sequence numbers if those are backend protocol details.

A useful rule is: **the abstraction keeps the state needed to decide business behavior; the implementor keeps the state needed to fulfill the contract with a concrete technology**. If state belongs to a single request, pass it through parameters or an immutable request object rather than making it long-lived state of a singleton.

## Java Example: Two ConcreteImplementors Under One Contract

The following Java example nests classes in a single file. `StatelessHttpChannel` holds immutable configuration and handles each message independently. `StatefulSessionChannel` maintains the session, sequence number, and connection lifecycle. Both implement `MessageChannel`, so both can be passed into the `Notification` abstraction.

```java
import java.util.Objects;

public class BridgeImplementationStateExample {
    static final class Message {
        private final String idempotencyKey;
        private final String recipient;
        private final String content;

        Message(String idempotencyKey, String recipient, String content) {
            this.idempotencyKey = Objects.requireNonNull(idempotencyKey);
            this.recipient = Objects.requireNonNull(recipient);
            this.content = Objects.requireNonNull(content);
        }

        String getIdempotencyKey() {
            return idempotencyKey;
        }

        String getRecipient() {
            return recipient;
        }

        String getContent() {
            return content;
        }
    }

    static final class SendReceipt {
        private final String reference;

        SendReceipt(String reference) {
            this.reference = Objects.requireNonNull(reference);
        }

        String getReference() {
            return reference;
        }
    }

    interface MessageChannel {
        SendReceipt send(Message message);
    }

    static final class TransportException extends RuntimeException {
        TransportException(String message) {
            super(message);
        }
    }

    static final class ChannelException extends RuntimeException {
        ChannelException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    interface HttpTransport {
        SendReceipt post(String endpoint, Message message);
    }

    static final class StatelessHttpChannel implements MessageChannel {
        private final String endpoint;
        private final HttpTransport transport;

        StatelessHttpChannel(String endpoint, HttpTransport transport) {
            this.endpoint = Objects.requireNonNull(endpoint);
            this.transport = Objects.requireNonNull(transport);
        }

        @Override
        public SendReceipt send(Message message) {
            Objects.requireNonNull(message, "message");
            try {
                // All per-send data exists only within this call.
                return transport.post(endpoint, message);
            } catch (TransportException ex) {
                throw new ChannelException("HTTP channel failed", ex);
            }
        }
    }

    interface SessionTransport {
        String openSession();
        SendReceipt send(String sessionId, long sequence, Message message);
        void closeSession(String sessionId);
    }

    static final class StatefulSessionChannel
            implements MessageChannel, AutoCloseable {
        private final SessionTransport transport;
        private String sessionId;
        private long nextSequence;
        private boolean closed;

        StatefulSessionChannel(SessionTransport transport) {
            this.transport = Objects.requireNonNull(transport);
        }

        @Override
        public synchronized SendReceipt send(Message message) {
            Objects.requireNonNull(message, "message");
            if (closed) {
                throw new IllegalStateException("channel is closed");
            }

            try {
                if (sessionId == null) {
                    sessionId = transport.openSession();
                    nextSequence = 0;
                }

                long sequence = ++nextSequence;
                return transport.send(sessionId, sequence, message);
            } catch (TransportException ex) {
                // After a transport failure, local session state is no longer reliable.
                sessionId = null;
                nextSequence = 0;
                throw new ChannelException("session channel failed", ex);
            }
        }

        @Override
        public synchronized void close() {
            if (closed) {
                return;
            }

            String currentSession = sessionId;
            sessionId = null;
            nextSequence = 0;
            closed = true;

            if (currentSession != null) {
                try {
                    transport.closeSession(currentSession);
                } catch (TransportException ex) {
                    throw new ChannelException("could not close session", ex);
                }
            }
        }
    }

    static abstract class Notification {
        private final MessageChannel channel;

        protected Notification(MessageChannel channel) {
            this.channel = Objects.requireNonNull(channel);
        }

        protected final SendReceipt sendThroughChannel(Message message) {
            return channel.send(message);
        }

        public abstract SendReceipt send(Message message);
    }

    static final class StandardNotification extends Notification {
        StandardNotification(MessageChannel channel) {
            super(channel);
        }

        @Override
        public SendReceipt send(Message message) {
            return sendThroughChannel(message);
        }
    }

    static final class UrgentNotification extends Notification {
        UrgentNotification(MessageChannel channel) {
            super(channel);
        }

        @Override
        public SendReceipt send(Message message) {
            Message urgentMessage = new Message(
                    message.getIdempotencyKey(),
                    message.getRecipient(),
                    "[URGENT] " + message.getContent());
            return sendThroughChannel(urgentMessage);
        }
    }

    public static void main(String[] args) {
        HttpTransport httpTransport = (endpoint, message) ->
                new SendReceipt("http-" + message.getIdempotencyKey());

        Notification statelessNotification = new UrgentNotification(
                new StatelessHttpChannel("https://notify.example/api", httpTransport));

        Message first = new Message("request-001", "team@example.com", "Build completed");
        System.out.println(statelessNotification.send(first).getReference());

        SessionTransport sessionTransport = new SessionTransport() {
            @Override
            public String openSession() {
                return "session-42";
            }

            @Override
            public SendReceipt send(
                    String sessionId, long sequence, Message message) {
                return new SendReceipt(sessionId + "-" + sequence);
            }

            @Override
            public void closeSession(String sessionId) {
                System.out.println("Closed " + sessionId);
            }
        };

        try (StatefulSessionChannel channel =
                     new StatefulSessionChannel(sessionTransport)) {
            Notification sessionNotification = new StandardNotification(channel);
            Message second = new Message(
                    "request-002", "ops@example.com", "Service status changed");
            System.out.println(sessionNotification.send(second).getReference());
        }
    }
}
```

### What differs between the two implementations?

| Property | `StatelessHttpChannel` | `StatefulSessionChannel` |
| --- | --- | --- |
| Fields | Immutable endpoint and transport | Transport, session ID, sequence, closed flag |
| Per-send data | Received via `Message`, used within the call | Received via `Message`, while updating session state |
| Multiple calls | Each call is independent at the channel level | Calls share session and ordering |
| Lifecycle | Usually tied to application or dependency lifecycle | Needs opening, maintaining, and closing the session |
| Concurrency | Shareable if transport is thread-safe | Synchronize or isolate instances per session |
| After transport failure | Returns error to caller; no internal session to recover | Clears local session state because remote state is no longer certain |

Both channels implement `MessageChannel.send`. `Notification` does not check `instanceof`, does not know URLs or session IDs, and does not need to change when switching from HTTP to session transport. This is the key point of Bridge: internal state inside a concrete implementor does not alter the contract used by the abstraction.

## Lifecycle of a Stateful Implementation

When a concrete implementor holds resources or a session, an explicit lifecycle should be modeled. A simple cycle may look like:

```mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Connected: openSession succeeds
    Connected --> Connected: send succeeds
    Connected --> Disconnected: transport failure
    Connected --> Closed: close
    Disconnected --> Closed: close
    Closed --> [*]
```

Principles to apply:

- **Intentional initialization:** open the connection either eagerly in the constructor or lazily on the first call. Lazy opening avoids holding connections when unused, though initialization failures surface on the first call.
- **Explicit closing:** if the object owns sockets, files, or sessions, provide `close()` and use `try-with-resources` where appropriate.
- **No use after close:** specify behavior after `close`; for example, the snippet throws `IllegalStateException`.
- **Failure recovery:** when a connection drops, local state may no longer match the server. Mark the session invalid and establish a new session according to policy.
- **Do not assume remote state with certainty:** timeouts can occur after the server has already processed the request. Use idempotency keys or a status query mechanism to prevent duplicate sends.

The code snippet illustrates resetting the session upon encountering `TransportException`. In a real system, reopening a session may require backoff, retry limits, re-authentication, and handling resource-closing errors. Those policies should be defined at a layer with sufficient operational context.

## Instance Sharing and Thread Safety

Stateless implementations are generally easier to share, yet they are safe only when every dependency is also safe under concurrent calls. A channel with no mutable fields can still suffer race conditions if `HttpTransport` uses an unsynchronized shared buffer.

For stateful implementations, clearly decide the sharing scope:

| Scope | When appropriate | Things to watch out for |
| --- | --- | --- |
| One instance for the entire application | State does not belong to a user/session; all operations can be safely shared | Synchronize state and protect data across requests. |
| One instance per session or tenant | State is tied to a specific connection or customer | Create, store, and close instances according to lifecycle; never let one session use another session's state. |
| One instance per operation | State exists only for one unit of work and creation cost is low | May increase connection overhead; must close resources after the operation. |
| Pool of instances | Creating connections is expensive and they can be reused under rules | Reset state before returning to the pool; never lend to two callers simultaneously. |

In the example, `send` and `close` on `StatefulSessionChannel` are `synchronized` to protect session ID, sequence, and closed state on the same instance. This only serializes access to that object; it does not turn a shared session into separate sessions for multiple tenants. If each tenant needs its own session, create one instance per tenant or manage sessions in a keyed registry with an explicit lifecycle.

Do not use `static` mutable fields to store the current session. That approach can cause one request to overwrite another request's state and make tests depend on execution order.

## Choosing Stateless vs. Stateful Based on Requirements

| Question | Leans stateless | Leans stateful |
| --- | --- | --- |
| Does each call have enough data to execute independently? | Yes | No, needs context from prior calls |
| Does the backend require maintaining a session or ordering? | No | Yes |
| Is the retained data immutable configuration? | Can be kept in `final` fields | Can be combined with mutable operational state |
| Can one instance be shared across many clients? | Usually yes, if dependencies are thread-safe | Only if state is genuinely shared and access is protected |
| Is dedicated resource cleanup needed? | Usually managed by dependencies | Usually yes, needs an explicit lifecycle |

Prefer stateless when the backend allows each request to execute independently. Choose stateful when the protocol or resource requires maintaining context across calls. Do not introduce state just to store data that can be passed directly as parameters; conversely, do not eliminate necessary state just to get a more easily shared implementation.

## Testing Stateless and Stateful Implementations

Testing needs to verify both the shared contract and each concrete implementor's state-management characteristics.

**For stateless implementations:**

- Send two different requests back-to-back and verify that data from the previous request does not affect the next request.
- Invoke concurrently from multiple threads if instance sharing is planned; verify dependencies are used safely.
- Verify immutable configuration is not modified by a send operation.
- Check that an error in one request does not leave subsequent requests stuck in an old error state.

**For stateful implementations:**

- Verify that sessions are opened only when needed and reused according to the intended scope.
- Verify that sequence numbers increment in order and do not duplicate under concurrent calls.
- Verify that transport failures transition the object to a recoverable state or report clear errors.
- Verify that `close()` releases resources, is safe to call repeatedly if allowed by the contract, and rejects operations after closing.
- Verify that state from one tenant or session does not leak to another tenant or session.
- Test scenarios where the server received the request but the client lost the response; verify idempotency or reconciliation prevents duplicate delivery.

**For Bridge overall:**

- Run the same contract test suite across both stateless and stateful implementations.
- Use the same refined abstraction with each implementation and verify clients do not have to change how they call it.
- Add a new implementation to verify whether modifying the abstraction or creating custom glue classes is required.

## Common Design Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Storing latest request data in a field of a stateless channel | Subsequent requests may mistakenly use data from a prior request | Pass data via parameters or immutable request objects. |
| Using one stateful singleton for multiple user sessions | State and data can bleed between clients | Scope instances per session/tenant or manage state with explicit keys. |
| Using `synchronized` without defining ownership scope | Calls are serialized yet still improperly share a single session | Design instance scope first, then pick the synchronization mechanism. |
| Failing to close sockets, streams, or sessions | Resource leaks and connection exhaustion | Use `AutoCloseable`, `try-with-resources`, or a lifecycle manager. |
| Continuing to use a session after a timeout as if it were still valid | Sequence numbers and client state can drift from the server | Mark the session indeterminate, reconnect, and reconcile using idempotency keys. |
| Moving technical state into the abstraction | The abstraction becomes coupled to one backend's protocol | Keep sessions, connections, and sequences inside the concrete implementor. |
| Two implementations having different semantics despite the same interface | Swapping implementations alters result meaning | Define the shared contract clearly and test contract compliance for all implementations. |

## Design Checklist

Before finalizing a concrete implementor, answer:

1. Does the instance hold mutable state across multiple calls? If so, what technical requirement does that state serve?
2. Which configuration can be `final`, which data should live only for a single call, and which data must persist across a session?
3. Who owns the instance: the entire application, one tenant, one session, or one operation?
4. Will multiple threads call the instance concurrently? Is synchronization, thread confinement, or pooling needed?
5. When errors occur, can local state and backend state diverge? What is the recovery and duplicate-prevention mechanism?
6. Who closes resources, and how is post-close behavior specified?
7. Does the implementation continue adhering to the same contract so it remains substitutable within the abstraction?

Bridge does not require all implementations to be stateless or all to be stateful. What matters is selecting a state-management strategy suited to the protocol, placing state on the right side, controlling lifecycles, and keeping the `Implementor` contract stable. That way, the abstraction can use diverse backends without taking on the burden of managing each backend's technical state.
