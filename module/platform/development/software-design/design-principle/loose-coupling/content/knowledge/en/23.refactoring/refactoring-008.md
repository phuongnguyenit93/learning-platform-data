# Replacing Inappropriate Inheritance with Composition and Delegation

This lesson belongs to the **SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING** module in the **Refactoring** chapter. The module teaches how to design loosely coupled components to reduce cascading impacts when implementations change while preserving clear collaboration contracts. Learners identify tight coupling and use encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on recognizing inheritance relationships that expose details or create unnecessary constraints, then migrating reuse to composition and delegation.

## 1. When does inheritance become a source of coupling?

Inheritance allows a subclass to receive properties and behaviors from a superclass while optionally adding or overriding behavior. It is useful when the subclass is genuinely a specialized form of the superclass and can substitute for it under its contract.

Inheritance becomes problematic when used primarily for code reuse. The subclass can inherit public APIs, state, invariants, lifecycles, and internal assumptions it does not need. When the superclass changes, the subclass may have to change even though its business needs have not changed.

For example, a notification service inherits directly from an SMTP client merely to call its email-sending methods:

~~~java
public class SmtpClient {
    public void connect() { /* open SMTP connection */ }
    public void authenticate() { /* authenticate */ }
    public void sendRaw(String recipient, String body) { /* send SMTP */ }
    public void close() { /* close connection */ }
}

public class NotificationService extends SmtpClient {
    public void sendWelcome(String email) {
        connect();
        authenticate();
        sendRaw(email, "Welcome");
        close();
    }
}
~~~

`NotificationService` is not an SMTP client in the business sense. It is a notification service that uses a delivery mechanism. Because of inheritance, any caller can invoke `connect`, `authenticate`, and `sendRaw` directly on `NotificationService`, even though those operations belong to a transport adapter.

If SMTP is replaced with an email API or message broker, the service class and callers can be impacted by implementation changes. This is coupling caused by an inheritance relationship that misrepresents the collaboration relationship.

## 2. Distinguish inheritance, composition, and delegation

| Mechanism | Meaning | Example |
| --- | --- | --- |
| Inheritance | A subclass is a specialization of the superclass and inherits the parent's contract | `SavingsAccount extends Account` if every `SavingsAccount` honors the `Account` contract |
| Composition | An object is built from or holds other collaborators to carry out responsibilities | `NotificationService` has a `MessageSender` |
| Delegation | An object hands off part of its work to a collaborator it holds | `NotificationService.sendWelcome()` calls `sender.send()` |

Composition describes collaboration structure: an object contains other components. Delegation describes how responsibility is forwarded: the object delegates an operation to a collaborator.

Both mechanisms often work together. An object receives a collaborator via constructor and delegates appropriate operations to it. Callers see only the owner object's business API without needing to know which library the collaborator uses.

## 3. Signs of an inappropriate inheritance relationship

Consider refactoring when one or more signs appear:

- A subclass inherits solely to reuse a few utility methods from the superclass.
- A subclass must override several methods to disable unwanted behavior.
- Superclass methods expose operations that the subclass should not allow callers to invoke.
- A subclass relies on protected fields or the internal call order of superclass hooks.
- Changes to the superclass repeatedly break unrelated subclasses.
- The subclass cannot substitute for the superclass while preserving contract semantics.
- You want to swap algorithms or providers at runtime, yet the hierarchy fixes one type at compile time.
- A superclass has many subclasses with widely divergent conditional branches, states, or lifecycles.

A concrete warning sign is a subclass overriding a method to throw `UnsupportedOperationException`. That usually signals the superclass is imposing an unsuitable contract on the subclass.

Still, having many subclasses or overrides does not automatically prove the design is wrong. A stable hierarchy with clear contracts whose subtypes genuinely substitute for the base type can be a sound choice.

## 4. Verify the "is-a" relationship and the Liskov Substitution Principle

Before replacing inheritance, check whether the subtype relationship holds behaviorally. The Liskov Substitution Principle (LSP) requires that objects of a subtype can be used wherever the base type is expected without forcing callers to change valid assumptions.

A subtype must not:

- Strengthen preconditions in ways that make valid callers of the base type invalid.
- Weaken results or postconditions promised by the base type.
- Violate base type invariants.
- Alter key semantics such as idempotency, ordering, or lifecycle without a matching contract.

For example, if `ReadOnlyAccount` extends `Account` yet overrides `withdraw()` to always throw an error, callers using `Account` face unexpected behavior. Split capabilities into small interfaces such as `AccountView` and `WithdrawableAccount`, or model withdrawals via an authorized use case.

Not every "is-a" relationship requires class inheritance. Implementing interfaces can express subtype contracts without forcing shared state or implementation. Conversely, if two classes lack a valid substitution relationship, composition usually expresses the design more accurately.

## 5. Refactoring example: notification service using MessageSender

Instead of extending an SMTP client, define a port describing the messaging capability:

~~~java
public record Message(String recipient, String subject, String body) {}

public interface MessageSender {
    void send(Message message);
}
~~~

The SMTP adapter implements the port:

~~~java
public final class SmtpMessageSender implements MessageSender {
    private final SmtpTransport transport;

    public SmtpMessageSender(SmtpTransport transport) {
        this.transport = transport;
    }

    @Override
    public void send(Message message) {
        transport.connect();
        try {
            transport.authenticate();
            transport.send(message.recipient(), message.subject(), message.body());
        } finally {
            transport.close();
        }
    }
}
~~~

The business service holds the collaborator and delegates sending:

~~~java
public final class NotificationService {
    private final MessageSender sender;

    public NotificationService(MessageSender sender) {
        this.sender = sender;
    }

    public void sendWelcome(String email) {
        Message message = new Message(
            email,
            "Welcome",
            "Welcome to our service."
        );
        sender.send(message);
    }
}
~~~

Now `NotificationService` only knows the `MessageSender` contract. SMTP connection, authentication, and closing are encapsulated inside the adapter. When switching to another provider, you only need another port implementation and updated wiring at the composition root.

In production, sending email often requires retries, idempotency, or an outbox. Those policies should live in the appropriate application/adapter layer aligned with semantics, never assuming a single `send()` call guarantees delivery to the recipient's inbox.

## 6. Dependency injection selects the collaborator

The composition root instantiates and connects objects. With Spring, implementations can be registered as follows:

~~~java
@Configuration
public class NotificationConfiguration {
    @Bean
    MessageSender messageSender(SmtpTransport transport) {
        return new SmtpMessageSender(transport);
    }

    @Bean
    NotificationService notificationService(MessageSender sender) {
        return new NotificationService(sender);
    }
}
~~~

If an HTTP provider is later adopted, add `HttpMessageSender` and select the appropriate bean per profile or configuration. `NotificationService` does not need to know about Spring profiles, SMTP hosts, or HTTP SDKs.

Constructor injection also allows tests to supply fakes directly without a Spring context. Dependencies are explicitly declared, objects do not look up collaborators from a global registry, and they can be constructed in other environments.

Do not create an interface merely to wrap a class that lacks meaningful replaceability or boundaries. Ports should express capabilities callers need rather than mirroring every public method of an implementation.

## 7. Testing after switching to composition

A fake sender verifies business behavior and confirms delegation:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

final class FakeMessageSender implements MessageSender {
    private final List<Message> sent = new ArrayList<>();

    @Override
    public void send(Message message) {
        sent.add(message);
    }

    List<Message> sentMessages() {
        return List.copyOf(sent);
    }
}

class NotificationServiceTest {
    @Test
    void sendsWelcomeMessageToRequestedRecipient() {
        FakeMessageSender sender = new FakeMessageSender();
        NotificationService service = new NotificationService(sender);

        service.sendWelcome("user@example.com");

        assertEquals(1, sender.sentMessages().size());
        assertEquals("user@example.com", sender.sentMessages().get(0).recipient());
        assertEquals("Welcome", sender.sentMessages().get(0).subject());
    }
}
~~~

The test focuses on the business contract: right recipient and right notification content. It does not start an SMTP server or check sockets or authentication. Those details belong in adapter integration tests.

After refactoring, retain earlier business tests and move SMTP protocol assertions into `SmtpMessageSender` tests. As long as the `MessageSender` contract stays unchanged, swapping adapters should not force edits to `NotificationService` tests.

## 8. Composition does not mean merely moving a dependency into a field

A good refactor clarifies ownership and contracts. If `NotificationService` holds a concrete `SmtpClient` and calls its entire API, the dependency shifted from inheritance to a field, yet technological coupling remains.

Comparison:

| Design | What does caller/use case know? | Changeability |
| --- | --- | --- |
| `NotificationService extends SmtpClient` | Knows both business logic and inherited SMTP API | Changing transport can impact hierarchy and callers |
| `NotificationService` has `SmtpClient` | No longer inherits, yet still knows concrete SMTP | Object can be replaced, yet use case still depends on SMTP |
| `NotificationService` has `MessageSender` | Knows only the message-sending capability | Can swap SMTP, HTTP provider, or fake |

The goal is depending on an abstraction aligned with caller needs. Composition provides structural flexibility; encapsulation and dependency inversion keep implementation details inside.

## 9. Delegation and limiting the public API

Delegation lets the owning object expose only operations meaningful to callers. For example, `NotificationService` exposes `sendWelcome()` and `sendPasswordReset()`; it does not expose `connect()`, `authenticate()`, or `close()`.

~~~mermaid
flowchart TD
    C[Caller] --> N[NotificationService]
    N -->|send message| P[MessageSender port]
    P --> S[SmtpMessageSender]
    S --> T[SMTP transport]
~~~

Callers depend on `NotificationService`'s business API. The service delegates sending to the port; the adapter delegates further to the concrete transport. Each layer exposes only the capability the upper layer needs.

Avoid building a facade that mechanically forwards every method of a collaborator. If the owner's API nearly mirrors the collaborator, consider letting callers depend directly on the port or redesigning the boundary.

## 10. Composition with Strategy to vary algorithms

Inheritance is often used to choose algorithm variants: `StandardPricing`, `HolidayPricing`, `MemberPricing`. If variants differ only in pricing policy, extract the policy into a collaborator:

~~~java
public interface DiscountPolicy {
    Money discountFor(Customer customer, Cart cart);
}

public final class CheckoutPricing {
    private final DiscountPolicy discountPolicy;

    public CheckoutPricing(DiscountPolicy discountPolicy) {
        this.discountPolicy = discountPolicy;
    }

    public Money total(Customer customer, Cart cart) {
        Money subtotal = cart.subtotal();
        return subtotal.subtract(discountPolicy.discountFor(customer, cart));
    }
}
~~~

Different policies implement the same contract:

~~~java
public final class NoDiscountPolicy implements DiscountPolicy {
    @Override
    public Money discountFor(Customer customer, Cart cart) {
        return Money.zero(cart.currency());
    }
}

public final class MemberDiscountPolicy implements DiscountPolicy {
    @Override
    public Money discountFor(Customer customer, Cart cart) {
        return customer.isMember()
            ? cart.subtotal().multiply(0.10)
            : Money.zero(cart.currency());
    }
}
~~~

`CheckoutPricing` does not need subclasses per customer tier. Policies are selected via dependency injection and can vary by configuration, tenant, or use case. Policy selection must follow authoritative business rules; callers should not arbitrarily pick discounts beyond their authorization.

## 11. Composition with Decorator to add behavior

Another need is adding logging, metrics, caching, or retries around a collaborator. Subclasses can override base class methods, yet easily couple to protected hooks and internal details.

A Decorator implements the same interface, holds a collaborator, and delegates after adding behavior:

~~~java
public final class LoggingMessageSender implements MessageSender {
    private final MessageSender delegate;
    private final Logger logger;

    public LoggingMessageSender(MessageSender delegate, Logger logger) {
        this.delegate = delegate;
        this.logger = logger;
    }

    @Override
    public void send(Message message) {
        logger.info("Sending notification to {}", mask(message.recipient()));
        delegate.send(message);
    }
}
~~~

Decorators can be layered: logging -> metrics -> provider adapter. Each decorator keeps the same contract and can be tested independently.

Avoid logging message bodies or sensitive data unnecessarily. Similarly, a retry decorator should not be added blindly to every send operation: assess idempotency and the possibility that the provider received the request before timing out.

## 12. Composition with Adapter to isolate technology

If a business class inherits from an SDK or framework class, changing technology often alters the domain/API. Adapters translate from internal contracts to external protocols.

For example, `PaymentService` should not extend an HTTP client. It depends on a `PaymentGateway` port; `ProviderPaymentGateway` converts business requests into HTTP requests, then converts provider responses/errors into internal outcomes and exceptions.

The adapter is responsible for:

- Mapping data between internal models and provider DTOs.
- Handling authentication, timeouts, and serialization.
- Translating technical errors into application-meaningful errors.
- Hiding URLs, SDKs, protocols, and API versions.

Thus, the provider can change without forcing use cases to inherit or import SDK classes.

## 13. Composition and collaborator lifecycles

When switching from inheritance to composition, determine who owns the collaborator's lifecycle:

- Who instantiates the collaborator?
- Who closes resources?
- Is the collaborator shared across many objects or owned by one object?
- Is it thread-safe when shared?
- When the owning object closes, must the collaborator close as well?

For example, `NotificationService` does not necessarily own the SMTP connection if the sender manages a shared connection pool. If `NotificationService` closes a shared collaborator itself, it can break other callers.

Ownership should be expressed through constructors, factories, or lifecycle interfaces. An object should only close resources it genuinely owns. With Spring singleton beans, lifecycles are usually container-managed; avoid having both the container and manual code close the same resource.

## 14. Composition can produce overly complex object graphs

Composition clarifies collaboration, yet if every tiny operation is wrapped in unnecessary objects, the object graph becomes hard to follow. Signs:

- A simple behavior passes through several layers merely forwarding arguments.
- Many interfaces have a single implementation without representing meaningful boundaries.
- Dependency injection configures excessive objects without enabling real replaceability.
- Business logic is scattered across many collaborators, making ownership hard to trace.

Keep collaborators at meaningful responsibility boundaries. A small interface for a policy or external port is usually helpful; an interface for every pure helper can create mere ceremony.

Composition is not an end in itself. The goal is clarifying each component's responsibilities, contracts, and reasons to change.

## 15. When should you keep inheritance?

Inheritance remains appropriate when:

- The subtype relationship genuinely holds under contracts and LSP.
- The base class defines a stable, documented, and well-tested contract.
- Subclasses differ only at intentionally designed extension points.
- Sharing state/lifecycle is a natural part of the model.
- A framework requires a specific extension class and the framework boundary is isolated.

For example, implementations of an abstract syntax tree node can be true subtypes if every node obeys the same contract. A framework template method can also make sense if hooks are stably designed and subclasses do not rely on private details.

Do not mechanically replace every inheritance relationship with composition. When subtype relationships are clear and hierarchies naturally model the domain, keeping inheritance can be simpler.

## 16. Workflow for refactoring from inheritance to composition

Follow these steps:

1. **Identify why inheritance exists:** which behaviors does the subclass use—is it a true subtype or just reusing code?
2. **List inherited contracts:** public/protected methods, fields, lifecycles, invariants, and side effects.
3. **Identify needed capabilities:** define a small port reflecting the subclass's needs.
4. **Create collaborators:** move the needed behavior or integration into separate objects.
5. **Inject collaborators:** pass via constructor or factory; avoid instantiating concrete dependencies internally.
6. **Delegate behavior:** the owning class calls collaborators via contracts and exposes only needed business APIs.
7. **Move tests to matching boundaries:** keep business tests on the owning class; move protocol/implementation tests to adapters.
8. **Update the composition root:** wire real implementations in production and fakes in unit tests.
9. **Check lifecycle and concurrency:** clarify ownership, thread safety, pooling, and close semantics.
10. **Remove the legacy hierarchy:** delete the base class or compatibility paths only after callers migrate and no valid consumers remain.

Incremental refactoring keeps the system runnable. You can introduce the port and new adapter first, migrate one caller, run tests, and only then remove legacy inheritance.

## 17. Before/after examples of implementation changes

| Scenario | Before refactoring | After refactoring |
| --- | --- | --- |
| Swap SMTP for HTTP email provider | Edit subclass extending SMTP client and callers using SMTP API | Add adapter implementing `MessageSender`, change wiring |
| Add a new pricing policy | Add `Checkout` subclass or override total method | Add `DiscountPolicy` and inject the chosen policy |
| Add logging around sender | Override `send` and call `super`, relying on hook order | Wrap sender with `LoggingMessageSender` |
| Test use case | Must construct base class or mock framework client | Inject fake port, test business behavior |
| Manage lifecycle | Subclass can accidentally expose/close parent resources | Collaborator owns lifecycle under a clear contract |

After refactoring, a provider change typically affects only the adapter and wiring if the port contract holds. If external semantics change, the application may require deliberate edits; composition does not eliminate all impact, it localizes impact to the right boundaries.

## 18. Testing collaborator substitutability

Every port implementation must honor the same contract. For `MessageSender`, expectations can include:

- Sending the right message to the supplied recipient.
- Converting provider errors into stable application exceptions.
- Not silently altering subject/body.
- Publishing timeout or duplicate-send semantics.
- Releasing resources according to the ownership contract.

The same contract tests can run against the SMTP adapter, HTTP adapter, and fake. Separate integration tests verify protocol, authentication, timeouts, and serialization. Business tests of `NotificationService` need no edits when a new adapter obeys the contract.

Do not verify only interface compilation. Two implementations with identical signatures yet differing semantics can still couple callers to a concrete implementation type.

## 19. Migration risks and mitigations

Common risks:

- **Lost behavior:** hidden superclass logic fails to move into the collaborator. Before deleting the hierarchy, inventory behaviors and corresponding tests.
- **Altered call order:** the base class may perform automatic setup or cleanup; the new adapter must preserve lifecycle semantics.
- **Changed exceptions:** the superclass may throw specific exceptions; the new port needs a stable error contract.
- **Concurrency shifts:** a base object may hold isolated state; a shared collaborator might not be thread-safe.
- **Double resource ownership:** both the owning object and collaborator close the same connection or client.
- **API compatibility:** external callers using inherited methods may hit breaking changes.

Mitigate risks with characterization tests before refactoring, contract tests after introducing ports, integration tests for new adapters, and migration/deprecation if public APIs are widely used.

## 20. Common anti-patterns

**Inheriting to grab one helper method:** the subclass inherits an entire unneeded API and state. Extract the needed behavior into a small collaborator.

**Switching `extends` to a field while keeping the concrete class:** technological coupling remains. Depend on a port with fitting semantics.

**Creating a facade forwarding the entire API:** the owning object adds no meaning and merely hides the collaborator's name. Redesign the API or let callers use the port directly.

**Using inheritance for runtime algorithm selection:** hierarchies fix choices and resist configuration. Inject a Strategy instead.

**Overriding to disable parent methods:** usually signals an overly broad base contract or false subtype. Split capabilities or use composition.

**Sharing mutable non-thread-safe collaborators:** concurrent calls from multiple owners cause race conditions. Define concurrency contracts or create separate instances.

**Ignoring lifecycle:** resources get closed twice or never closed. Document ownership and cleanup responsibility.

**Over-abstracting:** object graphs grow complex without reducing coupling. Create ports only at boundaries with genuine reasons to change or real substitutability.

## 21. Self-assessment checklist

Before replacing inheritance with composition/delegation, verify:

- [ ] Does the subtype relationship genuinely hold under contracts and LSP?
- [ ] Does the subclass inherit APIs, state, or lifecycles it does not need?
- [ ] Have all behaviors and protected hooks needing preservation been listed?
- [ ] Does the new collaborator have a small, technology-neutral contract?
- [ ] Does the owning class expose only operations meaningful to callers?
- [ ] Does delegation preserve semantics and error handling?
- [ ] Are dependencies injected via constructor/factory/composition root?
- [ ] Are collaborator ownership, cleanup, and thread safety clear?
- [ ] Do business tests focus on behavior and adapter tests focus on technology?
- [ ] Do alternative implementations share contract tests?
- [ ] Have public API compatibility and migration been considered?
- [ ] Does the refactor truly reduce co-change reasons without adding superfluous abstractions?

## 22. Conclusion

Inheritance fits when a subtype can genuinely substitute for the base type and honor the same contract. When a class inherits primarily to reuse implementation, it can pull in unnecessary APIs, state, and assumptions, causing parent changes to ripple into subclasses and callers.

Composition lets an object hold collaborators; delegation hands work off through contracts callers need. Combining small ports, dependency injection, adapters, and contract tests makes it possible to swap transports or algorithms without forcing business logic to know implementation details. Refactor based on actual semantics and ownership—keep inheritance when subtype relationships hold, and use composition when collaboration expresses the design more accurately.
