# Reusing Code Across Implementations Without Creating Reverse Dependencies

In the Bridge pattern, multiple **ConcreteImplementor** classes may need the same processing logic: normalizing data, validating inputs, logging, timing, applying retry policies, or converting formats. You can reuse that shared portion through helpers, injected collaborators, decorators, or an appropriate base class. What matters is that the shared code serves the Implementor contract and implementations without pulling them into a reverse dependency on the Abstraction.

For example, `EmailSender` and `SmsSender` may both normalize content before sending. Both classes can share `MessagePolicy`, while keeping their email and SMS service calls separate. `Notification` only knows the `MessageSender` interface; it does not need to know how `MessagePolicy`, `EmailSender`, or `SmsSender` work.

## 1. Preserving the Dependency Direction

Bridge has two dimensions of variation. The Abstraction describes high-level behavior for the client; the Implementor describes the underlying operations the Abstraction needs. ConcreteImplementors realize the Implementor contract.

When reusing code across ConcreteImplementors, preserve that boundary:

- The Abstraction depends on the Implementor contract.
- ConcreteImplementors implement the contract and may use shared supporting components.
- Shared supporting components depend only on the data types, interfaces, or foundational libraries they genuinely need.
- Implementation and supporting components do not call back into the Abstraction or refined abstraction classes.
- The application's initialization site may know both the Abstraction and ConcreteImplementors in order to wire them together.

Dependency direction diagram:

```mermaid
flowchart TD
    Client --> Abstraction
    Abstraction --> Implementor
    EmailSender --> Implementor
    SmsSender --> Implementor
    EmailSender --> SharedSupport
    SmsSender --> SharedSupport
    CompositionRoot --> Abstraction
    CompositionRoot --> EmailSender
    CompositionRoot --> SmsSender
```

Arrows represent usage or dependency relationships. `SharedSupport` has no arrow pointing to `Abstraction`. `CompositionRoot` is the assembly point, so it can know classes on both sides without leaking those details into business classes.

If `EmailSender` calls `notification.formatMessage()` or accepts an entire `Notification` object to extract data, the implementation has become aware of the abstraction. Changes to the abstraction's API could then force the backend to change as well, and the two Bridge dimensions are no longer independent. Necessary information should be passed through parameters or neutral data types in the Implementor contract.

## 2. Appropriate Reuse Approaches

### 2.1. Stateless helpers

A pure helper suits small, deterministic logic that does not need to retain state across individual sends, such as normalizing strings, computing checksums, or validating common formats. Static methods or a shared object can be used.

For example, `MessagePolicy` can trim excess whitespace and check for empty content. This helper does not need to know whether the content will go through email or SMS. Channel-specific rules, such as SMS length limits or email address validation, remain in the corresponding implementation.

### 2.2. Injected collaborators

When shared logic has configuration, dependencies, or needs to be swapped in tests, represent it as a collaborator and pass it via the constructor. Examples include `RetryPolicy`, `Clock`, `MetricsRecorder`, `PayloadEncoder`, or `CredentialProvider`.

Two ConcreteImplementors can share the same instance if the collaborator is safe for sharing and holds no per-call state. If it carries per-request state, instantiate it with the appropriate scope or pass data through parameters. Do not share a mutable object across multiple threads without explicit synchronization rules.

### 2.3. Decorators over the Implementor contract

A decorator implements the same Implementor interface and wraps another implementation. This approach fits cross-cutting behaviors such as retries, logging, metrics, tracing, or caching. The decorator only knows the interface and its delegate; it does not need to know which abstraction class is using it.

For example, `RetryingMessageSender` can wrap `EmailSender` or `SmsSender`. `Notification` still receives `MessageSender`, so adding retries does not change the abstraction. Be careful with operations that have side effects: only retry errors known to be transient and safe to repeat. If the backend already sent successfully but the response was lost, retrying can produce duplicate messages; in that case an idempotency key or appropriate handling policy is required.

### 2.4. Shared base classes

An abstract base class on the implementation side can be used when multiple implementations truly share a stable workflow or a common invariant. The base class should depend only on the Implementor contract and neutral types. For example, an `AbstractBufferedSender` can hold buffer-flushing rules if every implementation in that group shares the exact same lifecycle.

Do not create a parent class just to group a few lines of duplicate code. Inheritance creates tight coupling and Java allows only a single direct superclass; helpers or composition are usually more flexible. If two backends have different lifecycles, error policies, or capabilities, let them use a shared collaborator instead of forcing them into the same superclass.

## 3. Java Example: Sharing a Policy Between EmailSender and SmsSender

In this example, `MessageSender` is the Implementor contract. `Notification` is the Abstraction. Both ConcreteImplementors share `MessagePolicy`, while each class remains responsible for channel-specific behavior.

```java
import java.util.Objects;

interface MessageSender {
    void send(String recipient, String content);
}

record PreparedMessage(String recipient, String content) {}

final class MessagePolicy {
    PreparedMessage prepare(String recipient, String content) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("Recipient is required");
        }
        if (content == null || content.isBlank()) {
            throw new IllegalArgumentException("Content is required");
        }

        return new PreparedMessage(recipient.trim(), content.strip());
    }
}

interface EmailGateway {
    void deliver(String address, String content);
}

interface SmsGateway {
    void deliver(String phoneNumber, String content);
}

final class EmailSender implements MessageSender {
    private final EmailGateway gateway;
    private final MessagePolicy policy;

    EmailSender(EmailGateway gateway, MessagePolicy policy) {
        this.gateway = Objects.requireNonNull(gateway);
        this.policy = Objects.requireNonNull(policy);
    }

    @Override
    public void send(String recipient, String content) {
        PreparedMessage message = policy.prepare(recipient, content);
        if (!message.recipient().contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
        gateway.deliver(message.recipient(), message.content());
    }
}

final class SmsSender implements MessageSender {
    private static final int MAX_SMS_LENGTH = 160;

    private final SmsGateway gateway;
    private final MessagePolicy policy;

    SmsSender(SmsGateway gateway, MessagePolicy policy) {
        this.gateway = Objects.requireNonNull(gateway);
        this.policy = Objects.requireNonNull(policy);
    }

    @Override
    public void send(String recipient, String content) {
        PreparedMessage message = policy.prepare(recipient, content);
        if (!message.recipient().matches("\\+?[0-9]{8,15}")) {
            throw new IllegalArgumentException("Invalid phone number");
        }
        if (message.content().length() > MAX_SMS_LENGTH) {
            throw new IllegalArgumentException("SMS content is too long");
        }
        gateway.deliver(message.recipient(), message.content());
    }
}

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender);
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
```

`MessagePolicy` only normalizes common data. It does not import `Notification`, does not accept `UrgentNotification`, and does not know how many types of abstraction exist. `EmailSender` validates email addresses itself; `SmsSender` validates phone numbers and length limits itself. Channel-specific details are not pushed into the helper merely because both classes use it.

The two gateway interfaces represent call points to external services. In a real application, adapters for the email or SMS SDKs implement these gateways and translate vendor exceptions into errors matching the application's contract. They do not need to know which class `Notification` is.

### Wiring at the composition root

The initialization site creates a shared collaborator and passes it to both implementations:

```java
MessagePolicy sharedPolicy = new MessagePolicy();

MessageSender emailSender =
        new EmailSender(emailGateway, sharedPolicy);
MessageSender smsSender =
        new SmsSender(smsGateway, sharedPolicy);

Notification emailAlert = new UrgentNotification(emailSender);
Notification smsAlert = new UrgentNotification(smsSender);

emailAlert.sendTo("ops@example.com", "Service is unavailable");
smsAlert.sendTo("+84900000000", "Service is unavailable");
```

`emailGateway` and `smsGateway` are adapters configured at the composition root. The same `MessagePolicy` is reused without creating a dependency from the implementation back to the abstraction. If the policy needs per-channel configuration, two differently configured instances of the same `MessagePolicy` type can be passed instead.

## 4. Decorator Example for Reusing Retry Logic

Retry is a behavior applicable across multiple implementations. Instead of writing the same retry loop inside `EmailSender` and `SmsSender`, you can wrap any `MessageSender` with a decorator.

```java
final class DeliveryException extends RuntimeException {
    private final boolean retryable;

    DeliveryException(String message, boolean retryable) {
        super(message);
        this.retryable = retryable;
    }

    boolean retryable() {
        return retryable;
    }
}

final class RetryingMessageSender implements MessageSender {
    private final MessageSender delegate;
    private final int maxAttempts;

    RetryingMessageSender(MessageSender delegate, int maxAttempts) {
        this.delegate = Objects.requireNonNull(delegate);
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        this.maxAttempts = maxAttempts;
    }

    @Override
    public void send(String recipient, String content) {
        for (int attempt = 1; ; attempt++) {
            try {
                delegate.send(recipient, content);
                return;
            } catch (DeliveryException error) {
                if (!error.retryable() || attempt >= maxAttempts) {
                    throw error;
                }
            }
        }
    }
}
```

This decorator depends only on `MessageSender` and `DeliveryException`. It does not know whether the delegate is email or SMS, nor which notification type uses the delegate. The same decorator can wrap both:

```java
MessageSender reliableEmail =
        new RetryingMessageSender(emailSender, 3);
MessageSender reliableSms =
        new RetryingMessageSender(smsSender, 3);

Notification emailAlert = new UrgentNotification(reliableEmail);
Notification smsAlert = new UrgentNotification(reliableSms);
```

The snippet illustrates limiting the number of attempts without yet implementing wait delays. In a real system, consider exponential backoff, jitter, timeouts, and total time limits. Only mark an error as retryable when the operation is known to be safe to repeat. With message delivery, a timeout does not prove the provider did not receive the request; use an idempotency key if the API supports it, or do not retry errors with indeterminate outcomes.

## 5. Distinguishing Shared Code from Reverse Dependencies

| Design | Reusable? | Dependency risk |
|---|---|---|
| `MessagePolicy` processing strings and validating common data | Yes, across multiple senders | Low if it depends only on neutral types |
| `RetryingMessageSender` wrapping the Implementor interface | Yes, for any compatible sender | Low; the decorator only knows the contract and delegate |
| `EmailSender` calling `Notification.format()` | Reuses formatting logic | High; the implementation depends back on the abstraction |
| `MessagePolicy` receiving `UrgentNotification` to fetch content | Looks shared, yet tied to a refined abstraction | High; the helper is no longer independent |
| A superclass holding vendor-specific logic | Shares some code | High; implementations are forced into the same inheritance hierarchy |

If logic can only be written by accepting the entire Abstraction object, re-examine the data boundary. Either the Abstraction should pass a simpler value through the Implementor, or that logic genuinely belongs to the abstraction and should not be placed in implementation support.

## 6. When to Use a Helper, Collaborator, Decorator, or Base Class?

| Mechanism | Use when | Example |
|---|---|---|
| Pure helper | Small, stateless logic with deterministic output | Content normalization, checksums |
| Collaborator via composition | Logic with configuration, dependencies, or needing replacement in tests | Retry policy, clock, metrics |
| Decorator | Adding behavior before/after a call without modifying the original implementation | Retry, logging, tracing |
| Base class | Multiple implementations share a genuinely identical workflow and invariants | Shared buffer lifecycle |

Prefer helpers or composition when implementations only share a service. Choose a decorator when you want to wrap behavior around the entire contract. Only use a base class when the inheritance relationship accurately reflects a group of implementations that share the same rules and change together.

Not every piece of duplication needs to be abstracted. If two short code blocks have different meanings or are expected to change for different reasons, keeping them separate can be easier to maintain. Reuse a stable shared rule, not merely similar syntax.

## 7. Signs of Reverse Dependencies to Eliminate

- A ConcreteImplementor imports the package of `Abstraction`, `RefinedAbstraction`, or the UI class calling it.
- A shared helper takes a concrete abstraction class as a parameter instead of neutral data.
- An implementation calls a callback on the abstraction to ask the abstraction to perform part of the backend's work.
- An Implementor interface contains methods taking or returning types specific to the abstraction.
- A shared supporting component knows backend names or checks concrete types to choose behavior.
- The composition root is placed inside the abstraction, causing high-level classes to instantiate concrete backends themselves.

If a callback is needed, define the callback explicitly using a neutral contract and make the dependency direction intentional. Do not pass back the entire Abstraction object just to invoke one method. When selecting an implementation is needed, do it at the composition root or a factory instead of scattering `if (sender instanceof ...)` conditions inside business classes.

## 8. Process for Refactoring Shared Code

1. **Find duplication and reasons for change.** Determine whether code blocks across ConcreteImplementors share the same semantics or only look syntactically similar.
2. **Identify the minimal data required.** Extract neutral parameters and results; do not pass the entire Abstraction into a helper.
3. **Choose the reuse mechanism.** Use a helper for pure logic, a collaborator for configurable services, a decorator for behavior wrapping the interface, or a base class when genuine shared invariants exist.
4. **Place components on the proper side.** Keep helpers and collaborators in a shared implementation package/module or a neutral foundational module.
5. **Check dependency direction.** Ensure helpers do not import the Abstraction and ConcreteImplementors do not call back into the abstraction.
6. **Test with a second implementation.** If the shared component has to inspect class names or backend types, the shared contract may have the wrong scope.
7. **Test behavior and substitutability.** Verify that implementations preserve their own behaviors, shared parts can be tested independently, and wiring introduces no dependency cycles.

## 9. Review Checklist

- [ ] Shared code represents a rule with the same meaning across implementations.
- [ ] Helpers or collaborators do not depend on Abstraction or RefinedAbstraction.
- [ ] ConcreteImplementors depend only on the Implementor contract and neutral supporting components.
- [ ] Backend-specific logic remains inside the corresponding implementation.
- [ ] Decorators use only the Implementor interface and do not need to know the abstraction type.
- [ ] Base classes are used only when genuine shared invariants or workflows exist.
- [ ] Shared resources and state have clear ownership, lifecycle, and synchronization rules.
- [ ] A new ConcreteImplementor can be added without modifying helpers to recognize the new class.

Reusing code on the implementation side avoids repeating identical policies and technical operations. When helpers, collaborators, and decorators know only the neutral contract, Bridge retains a clean dependency direction: the Abstraction calls the Implementor, and implementations share support without needing to know back which abstraction is using them.
