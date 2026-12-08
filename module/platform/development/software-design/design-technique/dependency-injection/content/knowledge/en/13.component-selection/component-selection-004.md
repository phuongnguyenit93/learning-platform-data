# Component Names, Qualifiers, and Identifying Keys

## 1. The problem: one contract with multiple implementations

In **Dependency Injection (DI)**, a business class declares **the dependencies it needs to use**, while the wiring layer decides which concrete objects to create and supply. When there is only one suitable implementation, constructor injection is straightforward:

~~~java
NotificationSender sender = new EmailSender();
ReceiptService receipts = new ReceiptService(sender);
~~~

This is **wiring in plain Java**: `ReceiptService` receives an object satisfying the `NotificationSender` contract. But if the application has both `EmailSender` and `SmsSender`, a new question arises:

> When multiple objects satisfy the same contract, **which object** does the application pick, based on **which identifying information**, and **who is responsible for choosing**?

This is the **component selection** problem. Names, qualifiers, and identifying keys express that choice, though they do not mean the exact same thing across all systems.

For example, consider two different purposes:

- **Order receipts are always sent by email:** The decision to use `EmailSender` can be made **once at the composition root**, and the selected instance is injected into `ReceiptService`.
- **Users choose email or SMS per request:** The decision actually **varies per operation**. A notification dispatcher can receive a registry mapping `Channel.EMAIL`/`Channel.SMS` to the right sender.

This lesson belongs to the **Component Selection** chapter of the **DEPENDENCY_INJECTION** module. The goal is to understand the relationship between contracts and identifiers, practice selection via constructor injection and a composition root in plain Java, and only then connect these ideas to DI container bean names and qualifiers.

## 2. Distinguishing type, name, qualifier, and key

The four elements below can share the same text string yet serve different roles.

| Element | What question does it answer? | Example | Notes |
| --- | --- | --- | --- |
| **Type / contract** | What **capability** does the object provide? | `NotificationSender` | Multiple classes can implement the same type |
| **Name / component name** | How is the component **registered or named** in a registry/container? | `"emailSender"` | Uniqueness rules, scope, and defaults depend on the registration mechanism |
| **Qualifier / discriminator** | Among multiple type-compatible components, **which variant fits this injection point**? | `"email"`, `"primary"`, or an annotation with attributes | A qualifier can be a string or typed metadata; depends on the DI framework |
| **Key / lookup key** | **Which value** is used to retrieve a choice from a mapping? | `Channel.EMAIL` | Can be an `enum`, string, record, or value object |

**Type** represents capability. **Name** identifies an entry in a registration system. **Qualifier** adds a constraint to pick a candidate at an injection point. **Key** is the value used for lookup, especially during runtime selection.

For example, `EmailSender` might:

- Have type `NotificationSender`;
- Be registered in a container under the name `"transactionalEmailSender"`;
- Carry the semantic qualifier `"transactional"`;
- Be bound to the key `Channel.EMAIL` in an application-built registry.

These identifiers **do not have to be equal**. Never derive the key `Channel.EMAIL` from the Java class name `EmailSender`, or assume renaming a variable automatically updates qualifiers everywhere.

### "Component identity" is not "business entity identity"

A component name like `"emailSender"` identifies a component in the wiring system. Conversely, `orderId` or `tenantId` identifies an order or tenant in the business domain. Mixing them into the same free-form string blurs semantics and makes configuration harder to validate.

For instance, `"primary"` is sometimes a qualifier for an implementation, but cannot be used as proof that a user has access to a tenant with ID `"primary"`. **Component selection keys never replace authentication and authorization checks.**

## 3. Why selecting by type alone may not be enough

Consider two implementations:

~~~java
interface NotificationSender {
    void send(String destination, String message);
}

final class EmailSender implements NotificationSender {
    public void send(String destination, String message) {
        System.out.println("EMAIL " + destination + ": " + message);
    }
}

final class SmsSender implements NotificationSender {
    public void send(String destination, String message) {
        System.out.println("SMS " + destination + ": " + message);
    }
}
~~~

The snippet above illustrates the types; a full runnable example appears later.

If a container manages **two objects of the same type** `NotificationSender` and an injection point asks only for `NotificationSender`, the container may lack enough information to pick a single candidate. Depending on the framework and configuration, this can cause an *ambiguous dependency* error, requiring a qualifier, a default priority, or explicit registration configuration.

In **manual DI**, the composition root itself must choose:

~~~java
NotificationSender email = new EmailSender();
NotificationSender sms = new SmsSender();

// The underlying dependency is explicitly chosen before injection.
ReceiptService receipts = new ReceiptService(email);
~~~

Thus, having multiple implementations of the same type **does not make Java constructor injection ambiguous**. A constructor receives the exact reference passed by the caller; ambiguity arises at **the reference-selection step**, especially when a container performs it automatically.

Diagram:

~~~mermaid
flowchart TB
    Root["Composition root"]
    Email["EmailSender : NotificationSender"]
    Sms["SmsSender : NotificationSender"]
    Receipt["ReceiptService"]
    Root -->|"create"| Email
    Root -->|"create"| Sms
    Root -->|"select EmailSender and inject"| Receipt
    Receipt -->|"send receipt via selected reference"| Email
~~~

In this model, `ReceiptService` does not need to know registration names, qualifiers, adapter class names, or how implementations are chosen. This is usually the simplest option when **the selection policy does not change per request**.

## 4. Two kinds of selection: static configuration and runtime selection

### 4.1. Selecting once at the composition root

Example: all order receipts must be sent by email. The composition root creates the email sender and passes it into the service:

~~~java
NotificationSender sender = new EmailSender();
ReceiptService receipts = new ReceiptService(sender);
~~~

If a different email adapter is used later, only the selection in the wiring layer changes. The service keeps the `NotificationSender` contract and stays unaware of the details.

Selection can also depend on **startup configuration**:

~~~java
// Sketch: config is configuration validated earlier.
NotificationSender sender = config.useSandbox()
        ? new ConsoleSender()
        : new ProductionEmailSender(config.emailSettings());
ReceiptService receipts = new ReceiptService(sender);
~~~

This illustrates the principle; `ConsoleSender`, `ProductionEmailSender`, and `config` must be defined for the application. The key point is that **selection configuration is handled at the composition root**, not hidden inside `ReceiptService`'s constructor.

### 4.2. Selecting from each operation's data

Suppose marketing notifications can go via email or SMS according to the user's verified preference. An operation receives a `Channel` and must look up the matching sender.

In this case, forcing `NotificationRouter` to hold a single fixed sender is insufficient. You can use a **registry** mapping a semantic key to a sender:

~~~text
Channel.EMAIL --> EmailSender
Channel.SMS   --> SmsSender
~~~

That is a **typed dependency map** built at the composition root. Business logic sees `Channel` (a domain concept) and the `NotificationSender` contract, without knowing container bean names.

What distinguishes this from a service locator is that this registry has a **narrow, explicit role**: providing senders for a specific set of notification channels. A general service locator like `getBean(String)` or `resolve(Class<?>)` allows any service to pull any dependency arbitrarily, hiding the service's true dependency list.

## 5. Plain Java example: typed-key registry and implementation selection

Save all the code below as **`ComponentSelectionDemo.java`**. It uses Java 11 or later and requires no Spring or DI container.

~~~java
import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Objects;

public final class ComponentSelectionDemo {

    // Typed key, stable across the set of supported channels.
    public enum Channel {
        EMAIL,
        SMS
    }

    public interface NotificationSender {
        void send(String destination, String message);
    }

    public static final class EmailSender implements NotificationSender {
        @Override
        public void send(String destination, String message) {
            System.out.println("EMAIL -> " + destination + ": " + message);
        }
    }

    public static final class SmsSender implements NotificationSender {
        @Override
        public void send(String destination, String message) {
            System.out.println("SMS -> " + destination + ": " + message);
        }
    }

    // Used only during wiring. Rejects registering the same key twice.
    public static final class SenderBindings {
        private final EnumMap<Channel, NotificationSender> entries =
                new EnumMap<>(Channel.class);

        public SenderBindings bind(
                Channel channel, NotificationSender sender) {
            Objects.requireNonNull(channel, "channel");
            Objects.requireNonNull(sender, "sender");

            if (entries.containsKey(channel)) {
                throw new IllegalArgumentException(
                        "Duplicate channel registration: " + channel);
            }
            entries.put(channel, sender);
            return this;
        }

        public SenderRegistry build() {
            return new SenderRegistry(entries);
        }
    }

    // Registry with an immutable key -> instance mapping once built.
    public static final class SenderRegistry {
        private final Map<Channel, NotificationSender> senders;

        private SenderRegistry(Map<Channel, NotificationSender> configured) {
            EnumMap<Channel, NotificationSender> copy =
                    new EnumMap<>(Channel.class);
            copy.putAll(Objects.requireNonNull(configured, "configured"));

            if (!copy.keySet().containsAll(EnumSet.allOf(Channel.class))) {
                throw new IllegalArgumentException(
                        "Missing registration for one or more channels");
            }

            this.senders = Collections.unmodifiableMap(copy);
        }

        public NotificationSender require(Channel channel) {
            Objects.requireNonNull(channel, "channel");
            NotificationSender selected = senders.get(channel);
            if (selected == null) {
                throw new IllegalArgumentException(
                        "Unsupported channel: " + channel);
            }
            return selected;
        }
    }

    // Case 1: policy pre-selects receipt channel at the composition root.
    public static final class ReceiptService {
        private final NotificationSender sender;

        public ReceiptService(NotificationSender sender) {
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        public void sendReceipt(String destination, String orderId) {
            if (destination == null || destination.isBlank()) {
                throw new IllegalArgumentException("Invalid destination");
            }
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid orderId");
            }

            sender.send(destination, "Receipt for " + orderId);
        }
    }

    // Case 2: channel is selected per operation.
    public static final class NotificationRouter {
        private final SenderRegistry registry;

        public NotificationRouter(SenderRegistry registry) {
            this.registry = Objects.requireNonNull(registry, "registry");
        }

        public void deliver(
                Channel channel, String destination, String message) {
            Objects.requireNonNull(channel, "channel");
            if (destination == null || destination.isBlank()) {
                throw new IllegalArgumentException("Invalid destination");
            }
            if (message == null || message.isBlank()) {
                throw new IllegalArgumentException("Invalid message");
            }

            registry.require(channel).send(destination, message);
        }
    }

    public static void main(String[] args) {
        // Composition root selects and registers instances intentionally.
        SenderRegistry registry = new SenderBindings()
                .bind(Channel.EMAIL, new EmailSender())
                .bind(Channel.SMS, new SmsSender())
                .build();

        // Single selection: ReceiptService knows only NotificationSender.
        ReceiptService receipts =
                new ReceiptService(registry.require(Channel.EMAIL));
        receipts.sendReceipt("an@example.com", "ORDER-001");

        // Per-call selection: Router is injected with a typed registry.
        NotificationRouter router = new NotificationRouter(registry);
        router.deliver(Channel.SMS, "0900000000", "Order shipped");
        router.deliver(Channel.EMAIL, "binh@example.com", "New notification");
    }
}
~~~

Compile and run:

~~~bash
javac ComponentSelectionDemo.java
java ComponentSelectionDemo
~~~

Expected output:

~~~text
EMAIL -> an@example.com: Receipt for ORDER-001
SMS -> 0900000000: Order shipped
EMAIL -> binh@example.com: New notification
~~~

### Key design decisions in the example

**`SenderBindings` is used during wiring.** It rejects duplicate `Channel` registrations. This catches configuration mistakes immediately at the composition root instead of silently accepting "last registration wins" behavior.

**`SenderRegistry` takes a copy.** The `EnumMap` is copied when `build()` finishes and wrapped with `Collections.unmodifiableMap`. Afterward, modifying the builder does not affect the assembled mapping. Immutability here applies only to the **mapping**; individual sender instances may hold mutable internal state and must be evaluated separately for thread safety.

**Validating completeness at startup.** The example assumes **both EMAIL and SMS are required**, so `build()` rejects configurations missing a channel. In a system where SMS can be disabled, the valid policy can differ: require only enabled channels and return a clear error if a request asks for an unsupported channel. Choose a consistent policy.

**`ReceiptService` knows nothing about the registry.** It receives a single pre-selected sender and uses only its sending capability. This fits when routing is not the service's responsibility.

**`NotificationRouter` knows `Channel` per business requirements.** The router needs runtime selection, so holding an injected registry makes sense. It does not need to know what classes `EmailSender` or `SmsSender` are.

Overview diagram:

~~~mermaid
flowchart TB
    Root["App.main() — composition root"]
    Root -->|"bind Channel.EMAIL"| Email["EmailSender"]
    Root -->|"bind Channel.SMS"| Sms["SmsSender"]
    Root -->|"build"| Registry["SenderRegistry (key -> sender)"]
    Registry -->|"EMAIL"| Email
    Registry -->|"SMS"| Sms
    Root -->|"require EMAIL, inject sender"| Receipt["ReceiptService"]
    Root -->|"inject registry"| Router["NotificationRouter"]
    Receipt -.->|"send via selected sender"| Email
    Router -->|"lookup channel on call"| Registry
~~~

## 6. Testing valid selection, missing keys, and duplicate keys

A registry is valuable only if selection is reliable and configuration errors are caught properly. Tests should check both **the happy path** and **failure paths**:

- Registering `EMAIL` and `SMS` resolves to the right senders.
- `ReceiptService` is wired with the email sender despite multiple implementations existing.
- `NotificationRouter` picks the right sender based on the call's `Channel`.
- Duplicate registration for the same key is rejected rather than silently overwritten.
- Missing a required key causes graph construction to fail before handling requests.
- Invalid arguments or data do not accidentally invoke another sender.

Save **`ComponentSelectionDemoTest.java`** next to the example file:

~~~java
public final class ComponentSelectionDemoTest {

    static final class RecordingSender
            implements ComponentSelectionDemo.NotificationSender {
        int calls;
        String lastDestination;
        String lastMessage;

        @Override
        public void send(String destination, String message) {
            calls++;
            lastDestination = destination;
            lastMessage = message;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectIllegalArgument(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("Must throw IllegalArgumentException");
    }

    public static void main(String[] args) {
        RecordingSender email = new RecordingSender();
        RecordingSender sms = new RecordingSender();

        ComponentSelectionDemo.SenderRegistry registry =
                new ComponentSelectionDemo.SenderBindings()
                        .bind(ComponentSelectionDemo.Channel.EMAIL, email)
                        .bind(ComponentSelectionDemo.Channel.SMS, sms)
                        .build();

        // Same contract, each exact instance is selected.
        check(registry.require(ComponentSelectionDemo.Channel.EMAIL) == email,
                "EMAIL must point to email sender");
        check(registry.require(ComponentSelectionDemo.Channel.SMS) == sms,
                "SMS must point to SMS sender");

        // Static selection: receipts always use email.
        ComponentSelectionDemo.ReceiptService receipts =
                new ComponentSelectionDemo.ReceiptService(
                        registry.require(ComponentSelectionDemo.Channel.EMAIL));
        receipts.sendReceipt("an@example.com", "ORDER-001");
        check(email.calls == 1, "Email must be called once");
        check(sms.calls == 0, "SMS must not be called when sending receipt");

        // Dynamic selection: channel passed per call.
        ComponentSelectionDemo.NotificationRouter router =
                new ComponentSelectionDemo.NotificationRouter(registry);
        router.deliver(
                ComponentSelectionDemo.Channel.SMS,
                "0900000000",
                "Phone verification");
        check(sms.calls == 1, "Router must select SMS");
        check("0900000000".equals(sms.lastDestination),
                "Router passed wrong recipient");

        router.deliver(
                ComponentSelectionDemo.Channel.EMAIL,
                "binh@example.com",
                "Email notification");
        check(email.calls == 2, "Router must select email");

        // A key cannot be registered twice.
        ComponentSelectionDemo.SenderBindings duplicate =
                new ComponentSelectionDemo.SenderBindings()
                        .bind(ComponentSelectionDemo.Channel.EMAIL, email);
        expectIllegalArgument(() ->
                duplicate.bind(ComponentSelectionDemo.Channel.EMAIL, sms));

        // Do not publish a registry missing a required channel.
        ComponentSelectionDemo.SenderBindings incomplete =
                new ComponentSelectionDemo.SenderBindings()
                        .bind(ComponentSelectionDemo.Channel.EMAIL, email);
        expectIllegalArgument(() -> incomplete.build());

        // Invalid input must not dispatch notifications.
        expectIllegalArgument(() ->
                router.deliver(
                        ComponentSelectionDemo.Channel.SMS, "  ", "Notification"));
        check(sms.calls == 1, "Must not send when destination is invalid");

        System.out.println("All checks passed.");
    }
}
~~~

Run:

~~~bash
javac ComponentSelectionDemo.java ComponentSelectionDemoTest.java
java ComponentSelectionDemoTest
~~~

This test uses plain Java without any DI container or mocking framework. It verifies the behavior of **composition root + registry + consumer** rather than just checking that `get()` returns some arbitrary object.

You can also add tests for mutating the builder after `build()`, verifying it does not alter the existing registry; or adding a new channel to `enum Channel` and confirming startup requires its binding.

## 7. When to use a string key, enum, or custom identifier type?

A good key should be stable, meaningful, and verifiable at the configuration boundary.

| Representation | Strengths | Risks / situations to weigh |
| --- | --- | --- |
| `String`, e.g., `"email"` | Convenient for YAML, env vars, and external config | Easy to typo, arbitrarily rename, create synonym collisions, and hard to trace references |
| `enum Channel` | Closed value set, compile-time type checking, supports `EnumMap` | Requires code edits/extensions for new channels; unsuitable for fully dynamic plugin keys |
| Value object/record like `ComponentKey` | Can validate naming standards, namespaces, versions, and domain attributes | Requires designing consistent equality, normalization, and serialization rules |
| `Class<T>` | Convenient for type-based mapping | Insufficient to distinguish multiple instances of the same type; easily becomes a general service locator |

In the example, the two channels are well-defined and rarely change, so an `enum` is simpler and safer than scattered strings.

If a plugin system lets third parties register new channels without recompiling, `String` or a namespaced value object can fit better. In that case, define clearly:

- Are keys **case-sensitive** or not?
- Is whitespace trimmed or are legacy aliases normalized?
- Must a key be **unique within** a tenant, module, or the entire application?
- Do keys change across versions, and are old configs still supported?
- If a key does not exist, what error is returned and at what stage?

Never use a class name like `com.example.EmailSender` as a default business key. Refactoring packages or classes is a technical change that should not break external configurations and contracts.

### Example of a structured identifier

~~~java
// Java 16+: illustrates a key with namespace and name, not a standalone file.
record ComponentKey(String namespace, String name) {
    ComponentKey {
        if (namespace == null || namespace.isBlank()
                || name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid key");
        }
    }
}
~~~

A version or channel type can be added if the application needs it. However, if there are only `EMAIL` and `SMS`, that record would be unnecessary complexity. **Choose the key representation according to known variability**, rather than building a generic plugin mechanism prematurely.

## 8. Qualifiers in DI containers: same principle, different expression

When using a DI container, choosing an implementation is often expressed via **metadata at registration or injection points**. Common concepts include:

- **Component/bean name:** an identifier assigned by configuration or the container.
- **Qualifier:** a discriminator or extra constraint used to pick a candidate among type-compatible objects.
- **Default/priority:** some containers provide a way to mark a preferred candidate when no qualifier is specified.
- **Collection injection:** can gather multiple implementations of a type to organize selection, depending on the framework.

Conceptual example in Spring:

~~~java
// Illustrates annotation syntax only; requires Spring libraries and config.
final class ReceiptService {
    private final NotificationSender sender;

    ReceiptService(@Qualifier("email") NotificationSender sender) {
        this.sender = sender;
    }
}
~~~

Here, the `"email"` qualifier is part of the **container wiring mechanism**, distinguishing candidates that satisfy `NotificationSender`. It does not mean `ReceiptService` asks the container "give me the bean named email" on every send.

Spring also has concepts like `@Primary` and named bean registration; Jakarta CDI has its own qualifier annotation system. **Exact selection rules, annotation names, multi-candidate resolution, and precedence depend on the framework and version**, so consult framework documentation during implementation. The annotation snippet here is illustrative syntax, not plain Java for the hands-on exercise.

More importantly, the exact same selection goal can be achieved **without a framework** by writing:

~~~java
ReceiptService receipts = new ReceiptService(emailSender);
~~~

A container can automate how dependencies are **chosen and passed** per configuration; the design thinking remains defining the right contracts, qualifier semantics, and instance scopes.

## 9. Stable identifiers must not obscure ownership and scope

Two components with the same type and different qualifiers can still have **different lifecycles**. For example:

- `EmailSender` holds a shared HTTP client for the application's lifetime.
- `SmsSender` holds a transactional session created per request.
- `NotificationRouter` lives for the entire application.

If an app-scoped registry stores a request's **actual session** in a field, you have created a **captive dependency**: the router holds a short-lived resource beyond its lifetime. Renaming beans or qualifiers will not fix this scope bug.

You must separate:

1. **Which implementation to choose:** key/qualifier picks the sender or how to create it.
2. **Which scope supplies the instance:** shared, newly created, or per-request.
3. **Who owns and closes the instance:** composition root, request boundary, factory, or caller.

If SMS needs a separate session for every send, the app-scoped registry can hold a **session-creating factory** or a sender designed to open/close sessions per operation, instead of holding onto the first request's opened session.

~~~mermaid
flowchart LR
    Router["Shared NotificationRouter"]
    Binding["Channel.SMS -> SmsSenderFactory"]
    Session["Per-request/task SmsSession"]
    Router --> Binding
    Binding -->|"create in matching scope"| Session
    Session -->|"close when finished"| End["End of task"]
~~~

Add proper resource management and thread safety in real implementations; the diagram illustrates only lifecycle relationships.

## 10. Configuration errors and fallback policies

When multiple implementations exist, **component selection failures** must be handled transparently.

| Situation | Usually suitable policy | Why |
| --- | --- | --- |
| Two bindings for the same key in the same scope | Reject at build/startup | Avoids accidental "last registration wins" |
| Missing required binding | Fail fast during wiring | Avoids deferring errors until the first request |
| Request chooses an unsupported channel | Return a meaningful error; do not pick an arbitrary adapter | Protects the user's stated intent |
| Multiple beans of the same type without clear qualifiers | Require injection point or config to disambiguate | Prevents picking the wrong implementation |
| Config key is renamed | Have a defined migration/alias strategy | Avoids breaking operational configuration |
| Selected adapter fails at runtime | Handle via dedicated retry/failover policy | Selecting right does not guarantee the network never fails |

**Never automatically fall back from SMS to email** just because a binding is missing or SMS delivery fails: that can alter the user's chosen communication channel, affecting privacy or business rules. Fallback should occur only when **explicitly permitted by product policy**, contact details are suitable, and prerequisites are validated.

Identifying keys are not secrets. Never use a **key value** or **bean name** as a substitute for authentication and authorization. For instance, a request sending `Channel.EMAIL` does not prove the caller is authorized to send to any arbitrary address.

## 11. Anti-pattern: scattering names and pulling dependencies from a container inside business logic

A service knows exact bean names and queries the container itself:

~~~java
// Anti-pattern sketch, depends on container APIs.
final class WrongReceiptService {
    private final BeanContainer container;

    WrongReceiptService(BeanContainer container) {
        this.container = container;
    }

    void sendReceipt(String destination) {
        NotificationSender sender =
                (NotificationSender) container.get("emailSender");
        sender.send(destination, "Receipt");
    }
}
~~~

`BeanContainer` and `get` are purely illustrative, not standard Java. Problems:

- **Real dependencies are hidden:** the constructor says the service needs a container, not that it needs a `NotificationSender`.
- **Bean names become business details:** changing registration config can break the service at runtime.
- **Testing is harder:** tests must set up a fake container or mock lookup mechanics unrelated to sending receipts.
- **Scope control is difficult:** the service can pull resources with incompatible lifetimes or accidentally retain short-lived objects.

If the choice is fixed, inject the selected `NotificationSender` directly. If selection is genuinely dynamic business behavior, inject a **specialized registry/router/factory with a clear contract**. Not every lookup is bad; what to avoid is turning the entire container into a "service toolbox" that any service can query at will.

## 12. How to make decisions when designing component selection

A concise checklist you can use immediately when reviewing a composition root:

1. **Identify the needed capability:** e.g., `NotificationSender.send`. The contract should describe what the caller needs without forcing it to know internal adapters.
2. **Identify the number of choices and decision timing:** one implementation at startup, or varying per operation?
3. **Choose stable, meaningful names:** such as `EMAIL`, `SMS`, or qualifier `transactional`, avoiding variable/package names as business config.
4. **Define uniqueness scope:** within a registry, does each key allow only one binding? Within a container, does qualifier + type yield a single valid candidate?
5. **Validate completeness at the wiring point:** fail fast on duplicates/missing requirements, and build the complete graph before publishing it.
6. **Review lifecycles:** keys/qualifiers do not solve shared mutable state, request scope, or closeable resources.
7. **Test the selection decision:** prove the right sender is invoked; test both missing/duplicate configurations and invalid runtime inputs.

### Practice exercises

**Exercise 1 — Add a new channel:** Extend `Channel` with `PUSH` and add `PushSender`. Observe why `SenderRegistry.build()` reports a missing registration until the composition root declares the binding. Design a test ensuring PUSH notifications are never sent over SMS.

**Exercise 2 — Static environment-based selection:** Write two `PaymentGateway` implementations, sandbox and production, along with a `PaymentService`. Choose the gateway using validated startup configuration. Keep `PaymentService` unaware of class names or bean names.

**Exercise 3 — String keys:** Replace `Channel` with `String` because the application needs plugin-registered channels. Propose normalization rules, duplicate-key detection, and unknown-key handling. Explain why renaming a Java class should not break channel configuration.

**Exercise 4 — Qualifiers and scope:** An app-scoped registry holds three senders, one of which keeps per-request state. Identify the lifecycle violation and redesign the binding so the registry holds a factory or a sender safe across concurrent requests.

**Exercise 5 — Negative tests:** Construct one configuration with two bindings for `EMAIL`, one missing `SMS`, and one request with a blank destination. Determine which errors must appear at build time and which must appear during request handling.

To self-evaluate, answer three questions: **Which contract does the component satisfy? Which name, qualifier, or key identifies the choice? Should that decision happen at the composition root or per operation?** Once you distinguish these three factors, you can organize component selection in plain Java using constructor injection and a composition root, then move to a DI container while staying in control of scope and lifecycle.
