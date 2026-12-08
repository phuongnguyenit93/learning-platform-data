# Resolving by Type, Name, Qualifier, and Additional Metadata

## 1. Why Must a DI Container Resolve Dependencies?

In **Dependency Injection (DI)**, an object receives the collaborators it needs from outside, typically through its constructor. When wiring manually in plain Java, the **composition root** decides the exact instance passed into each constructor:

```java
MessageSender sender = new EmailSender();
NotificationService service = new NotificationService(sender);
```

When a system has many services and multiple implementations of the same interface, a **DI container** can store registrations (*registration/binding*), look up dependencies (*resolution*), and create and connect the **object graph** for us. However, a container cannot always infer the right choice from the Java type alone. If both `EmailSender` and `SmsSender` implement `MessageSender`, the request "provide a `MessageSender`" may not carry enough information.

This lesson belongs to the **DI Containers** chapter of the **Dependency Injection** module. The goal is to understand resolution by **type, name, qualifier, and additional metadata**, building on **Inversion of Control (IoC)**, constructor injection, and the composition root. Core examples use plain Java before comparing with several common container APIs. How beans/instances are selected also affects scopes, resource lifecycles, and testing.

After this lesson, you will be able to explain:

1. How a container looks up a dependency from registrations.
2. When type alone is enough, and when a name or qualifier is required.
3. How other metadata such as profiles, primary markers, generic types, and scopes affect resolution.
4. Why ambiguity should not be solved via field names, registration order, or implicit defaults.
5. How to simulate resolution, test selection, and control lifecycles in plain Java.

## 2. Distinguishing Registration, Resolution, and Injection

These three steps often go together, but they are not identical:

| Step | Question Answered | Example |
| --- | --- | --- |
| **Registration / binding** | Which implementations or factories are available? | Bind `MessageSender` to `EmailSender`, tagged `email` |
| **Resolution** | Which registration matches this dependency request? | Find `MessageSender` with qualifier `email` |
| **Injection** | How is the dependency supplied to the consumer? | Call `new NotificationService(resolvedSender)` |

A real container usually includes **instance creation** and scope management as well. It may create instances eagerly at startup or lazily on demand. Therefore, do not equate "resolved the right definition" with "every resolution creates a new object."

Suppose a system has these registrations:

```text
MessageSender + email --> EmailSender
MessageSender + sms   --> SmsSender
Clock + default       --> Clock.systemUTC()
```

The constructor `NotificationService(MessageSender, Clock)` states **what it needs**, yet the `MessageSender` requirement needs extra information so the container knows whether to choose email or SMS.

The **composition root** or container configuration is responsible for determining bindings. A business service should only receive already-selected dependencies through its constructor and call their operations. Scattering `container.get(...)` or `context.getBean(...)` calls inside business logic usually turns into a **service locator**, hiding dependencies from the constructor signature.

## 3. Type-Based Resolution

### 3.1. Single Candidate: Type Alone Is Usually Enough

Suppose the container has only one matching implementation:

```java
interface ClockSource {
    java.time.Instant now();
}

final class SystemClockSource implements ClockSource {
    @Override
    public java.time.Instant now() {
        return java.time.Instant.now();
    }
}

final class ExpirationService {
    private final ClockSource clock;

    ExpirationService(ClockSource clock) {
        this.clock = java.util.Objects.requireNonNull(clock);
    }
}
```

If only `SystemClockSource` is registered for `ClockSource`, the container can select it by the type the constructor requires. Lookup relies on type contracts: a concrete class may be requested via an interface, superclass, or type deemed compatible by the framework.

In popular containers, this process also considers registered bean scopes, *assignability*, and specific rules for generics/proxies. Do not assume every container uses the exact same algorithm.

### 3.2. No Candidates: Unsatisfied Dependency

For example, a constructor needs `ClockSource` but no matching registration exists. For required dependencies, the container typically fails when building the graph or during resolution. This is a **missing binding / unsatisfied dependency**.

Causes may include an undeclared bean, a class outside the scan path, an inactive profile, a wrong type, a wrong qualifier, or unmet conditional configuration. The fix is to locate the missing or misconfigured registration boundary; avoid quietly calling `new SystemClockSource()` inside the consumer to mask the error.

### 3.3. Multiple Candidates: Need an Explicit Selection Policy

```java
interface MessageSender {
    void send(String recipient, String text);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String text) {
        System.out.println("EMAIL to " + recipient + ": " + text);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String text) {
        System.out.println("SMS to " + recipient + ": " + text);
    }
}
```

If both implementations are registered, a constructor taking only `MessageSender` can create an **ambiguous dependency**. Some containers reject it and report multiple candidates; some apply `primary`, `priority`, bean name, or qualifier rules depending on the framework and injection point.

**Arbitrary selection based on scan/registration order is a fragile design.** If two behaviors differ in business meaning, express that difference in explicit configuration or intentional qualifiers.

## 4. Name-Based Resolution

A name is an identifier for a **registration**, such as `emailSender` or `smsSender`. Some containers allow fetching a bean by name from the composition root or use names as part of injection rules.

Conceptual example:

```text
"emailSender" --> EmailSender instance
"smsSender"   --> SmsSender instance
```

Names are useful when configuration or operational tools need to point to a specific registration. However:

- **Registration names do not have to match class names.** Objects of the same class can be registered multiple times under different names.
- **Constructor parameter or field names are not portable bean-selection contracts.** Some frameworks have parameter/field-name fallback mechanisms, but this depends on versions, compilation metadata, and framework rules.
- **Renaming a bean can break bindings** if consumers rely on that string. A qualifier expressing stable semantics is usually easier to maintain than an arbitrary name.
- **Names do not replace type checking.** A good container verifies that the returned object satisfies the type requested by the consumer.

In Spring, `ApplicationContext.getBean("emailSender")` is an example of name-based retrieval. That operation fits better at the wiring/management boundary. Putting it inside `NotificationService` couples the service to the container and makes isolated unit testing harder.

## 5. Qualifiers: Describing the Exact Variant to Inject

A **qualifier** is metadata attached to a registration or injection point to narrow down the candidate pool. Instead of "any `MessageSender`", a consumer can request "the `MessageSender` for transactional notifications" or "the `MessageSender` for channel `sms`".

```text
Request: type = MessageSender, qualifier = "transactional"
Candidates:
  MessageSender, qualifier = "transactional" --> TransactionalEmailSender
  MessageSender, qualifier = "marketing"     --> MarketingEmailSender
Result: TransactionalEmailSender
```

A qualifier can be a string, enum, annotation, or an annotation with attributes depending on the container. In **Spring**, `@Qualifier("transactional")` commonly uses a string value to narrow down beans. In **CDI/Jakarta**, developers can define qualifier annotations with custom semantics and attributes. `@Named` is also involved in naming/qualifying in some ecosystems, but **do not treat `name`, `@Named`, and every kind of `@Qualifier` as interchangeable across containers**.

### 5.1. Spring Example to Visualize Syntax

The snippet below **only illustrates Spring APIs** and is not part of the plain Java example in the next section:

```java
// Suppose there are two MessageSender beans:
@Component("emailSender")
class EmailSender implements MessageSender {
    // ...
}

@Component("smsSender")
class SmsSender implements MessageSender {
    // ...
}

@Service
class NotificationService {
    private final MessageSender sender;

    NotificationService(@Qualifier("smsSender") MessageSender sender) {
        this.sender = sender;
    }
}
```

Here, the qualifier at the injection point helps Spring distinguish two candidates implementing `MessageSender`. In a real example, you would also need annotation imports, interface method implementations, and component scanning configuration.

You do not need to put qualifiers on every constructor. If only one valid registration exists, type-based injection may already suffice; use qualifiers when multiple roles genuinely exist or a specific variant must be bound.

### 5.2. Use Semantic Qualifiers Instead of Infrastructure Names

Compare:

```text
@Qualifier("smtpSenderV2")       --> tied to technology/version
@Qualifier("transactional")      --> describes business purpose
```

If `transactional` can switch from SMTP to another adapter while preserving the contract, the consumer does not need to change. Still, qualifiers must be consistent across the team; colliding strings with different meanings still cause configuration errors.

## 6. What Other Metadata Does Resolution Depend On?

In real containers, "type + qualifier" is the easiest model to understand, yet the final choice may depend on additional facts. **Each framework supports its own set of rules and precedence order.**

| Information | What Can It Affect? | Misconceptions to Avoid |
| --- | --- | --- |
| **Bean name** | Lookup by identifier; name fallback in some frameworks | Not every container uses variable names to select |
| **Qualifier/annotation** | Narrows candidates by role | Not a class name or scope |
| **Primary/priority** | Picks preferred candidate when multiple beans match | Do not rely on one universal priority mechanism across all containers |
| **Profile/condition** | Determines which registrations are active per environment | This is a filtering/registration step, not always a runtime lookup |
| **Generic type** | Distinguishes, e.g., `Repository<Order>` vs. `Repository<User>` if container retains type info | Java type erasure makes raw `Class<?>` insufficient on its own |
| **Scope** | Reuses same instance or creates new within a boundary | Scope mainly governs instance lifecycle, not business role selection |
| **Optional/lazy/provider** | Allows absence, defers creation, or creates at use time | API-specific; does not automatically resolve ambiguity |
| **Collection/multibinding** | Receives a set of candidates instead of a single one | Must know which beans qualify and whether order is guaranteed |
| **Injection point** | Type, qualifier, annotations, and context where dependency is requested | Metadata at the usage site may differ from registration metadata |

### 6.1. Priority and Primary Are Not Substitutes for Meaningful Qualifiers

In Spring, `@Primary` can designate the preferred bean when multiple candidates match a single-value dependency. Yet if two senders serve two distinct purposes, a default primary can hide the fact that a consumer forgot to request the right role. Use qualifiers when the difference is **consumer-site semantics**; use primary only when a broad default truly applies.

In other containers, `@Priority` may govern interceptor ordering, alternative selection, or custom rules. There is no guarantee that "highest/lowest numeric priority wins" across every DI framework.

### 6.2. Profiles, Conditions, and Startup Selection

A configuration might register `FileMessageSender` in production, while registering `InMemoryMessageSender` locally or in tests. When configuration activates **only one** matching binding, type-based resolution is unambiguous again.

This differs from having multiple beans active simultaneously and using qualifiers to choose. The two techniques can be combined, but keep these distinct:

1. **Registration conditions** decide *which candidates are present* in the container.
2. **Injection-point resolution** decides *which of those candidates satisfies the request*.
3. **Scope** decides *which instance is supplied and how long it lives*.

### 6.3. Generic Types and Type Erasure

If both `Handler<Order>` and `Handler<User>` are needed, the two parameterized types share the same raw type `Handler.class` at runtime. A simple registry using only `Class<?>` as its key cannot tell them apart. Some frameworks preserve generic type metadata via `Type`, type tokens, or similar mechanisms to support resolution. Do not treat `Map<Class<?>, Object>` as a complete replica of a container's algorithm.

### 6.4. Collections and Providers

If business logic must invoke **all** plugins of a kind, a container supporting multibinding or list injection can fit better than selecting a single bean. If a dependency must be created per request/operation, injecting a **factory/provider** can make more sense than holding a long-lived instance. Both cases require clearly specifying candidate count, ordering, scope, and ownership.

## 7. Conceptual Resolution Algorithm

A single-value resolver can be understood through these conceptual steps:

```mermaid
flowchart TD
    Need["Constructor requirement<br/>Type + qualifier/metadata"]
    Available["Find activated registrations"]
    Type["Filter by compatible type"]
    Qual["Apply qualifier / name / framework metadata"]
    Count{"Valid candidate count?"}
    Missing["0: unsatisfied dependency"]
    One["1: select binding"]
    Many["Multiple: apply valid precedence<br/>or report ambiguity"]
    Scope["Create/retrieve instance per scope"]
    Inject["Inject into constructor"]

    Need --> Available --> Type --> Qual --> Count
    Count -->|"0"| Missing
    Count -->|"1"| One
    Count -->|">1"| Many
    One --> Scope --> Inject
    Many -->|"1 selected"| Scope
```

This is a **mental model**, not a mandatory standard algorithm. Frameworks may filter qualifiers before or after types, evaluate primary/priority by specific rules, or fail early at startup.

Even when resolution succeeds, the graph might still not be constructible. For example:

```text
ServiceA needs ServiceB
ServiceB needs ServiceA
```

With plain constructor injection and no special mechanism, this is a **circular dependency**: neither `ServiceA` nor `ServiceB` can be built first. Some containers detect and report the cycle; some provide deferral/proxies for certain cases. The design should review responsibility boundaries instead of treating every cycle as something the container must fix.

## 8. Plain Java Example: A Registry Resolving by Type + Qualifier

Before using a DI container, we can write a tiny registry to see the essence of a **binding key**. This example does not scan annotations, analyze constructors automatically, or provide automatic scoping. It only stores **factories** keyed by `(Class, qualifier)` pairs and provides instances when requested by the root.

Create the file **`App.java`** (Java 8 or higher):

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

interface MessageSender {
    void send(String recipient, String text);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String text) {
        System.out.println("EMAIL to " + recipient + ": " + text);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String text) {
        System.out.println("SMS to " + recipient + ": " + text);
    }
}

// Resolution key combining both type and qualifier.
final class BindingKey {
    private final Class<?> type;
    private final String qualifier;

    BindingKey(Class<?> type, String qualifier) {
        this.type = Objects.requireNonNull(type, "type");
        this.qualifier = Objects.requireNonNull(qualifier, "qualifier");
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof BindingKey)) {
            return false;
        }
        BindingKey that = (BindingKey) other;
        return type.equals(that.type) &&
               qualifier.equals(that.qualifier);
    }

    @Override
    public int hashCode() {
        return Objects.hash(type, qualifier);
    }
}

// Illustrates resolution; not a production DI container.
final class MiniRegistry {
    private final Map<BindingKey, Supplier<?>> providers = new HashMap<>();

    <T> void bind(
            Class<T> type,
            String qualifier,
            Supplier<? extends T> provider) {
        Objects.requireNonNull(provider, "provider");
        BindingKey key = new BindingKey(type, qualifier);
        if (providers.putIfAbsent(key, provider) != null) {
            throw new IllegalStateException(
                "Duplicate binding: " + type.getName() + "/" + qualifier);
        }
    }

    <T> T resolve(Class<T> type, String qualifier) {
        Supplier<?> provider = providers.get(new BindingKey(type, qualifier));
        if (provider == null) {
            throw new IllegalStateException(
                "No binding: " + type.getName() + "/" + qualifier);
        }
        Object instance = Objects.requireNonNull(
            provider.get(), "provider returned null");
        return type.cast(instance);
    }
}

final class NotificationService {
    private final MessageSender sender;

    NotificationService(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void notifyUser(String userId, String text) {
        sender.send(userId, text);
    }
}

public final class App {
    public static void main(String[] args) {
        // Composition root: register options at startup.
        MiniRegistry registry = new MiniRegistry();
        registry.bind(MessageSender.class, "email", EmailSender::new);
        registry.bind(MessageSender.class, "sms", SmsSender::new);

        // Selection can come from validated configuration.
        String channel = args.length == 0 ? "email" : args[0];
        MessageSender selected =
            registry.resolve(MessageSender.class, channel);

        // Consumer only knows MessageSender, not the registry.
        NotificationService notifications = new NotificationService(selected);
        notifications.notifyUser("user-7", "Your order is confirmed");
    }
}
```

Compile and run:

```bash
javac App.java
java App
java App sms
```

Corresponding output:

```text
EMAIL to user-7: Your order is confirmed
SMS to user-7: Your order is confirmed
```

Here the **type** of both bindings is `MessageSender.class`. The string `email` or `sms` acts as an **application-defined qualifier** distinguishing the two options. Calling `resolve(MessageSender.class, "push")` throws an error because no `push` binding exists. Calling `bind` twice with the same key pair is also rejected instead of silently overwriting.

### 8.1. What Does This Registry Have and What Does It Lack?

| Capabilities | Intentional Limitations |
| --- | --- |
| Registers and looks up by type/qualifier pair | Does not infer superclasses/other interfaces of the implementation |
| Reports missing or duplicate bindings | No ambiguity detection algorithm for type-only lookups |
| Checks provider results with `Class.cast` | Does not distinguish `Handler<Order>` from `Handler<User>` |
| Lets the root create and inject objects | Does not inspect or call constructors automatically |
| Provider is called on every resolution | No singleton/request scope, cache, lifecycle, or automatic `close()` |

Because it uses `Supplier<?>`, **each `resolve` invokes the supplier again**. With `EmailSender::new`, it creates a new instance; with `() -> existingSender`, repeated calls receive the same instance. That is **provider-determined behavior**, not a scoping system.

Do not pass `MiniRegistry` into `NotificationService`'s constructor. If the service calls `registry.resolve` inside business operations, its real dependencies stop being visible in the constructor, turning into a service locator.

### 8.2. Type, Name, and Qualifier: One Key or Multiple Keys?

In the small example, we used a `(type, qualifier)` pair; we did not store a **bean name** as an independent identifier. Real containers may have both a registration ID/name and a separate set of qualifiers, support multiple names/aliases, or qualifiers with multiple attributes.

This highlights the distinction:

- `type`: what capability the consumer needs;
- `name`: identifies a registration;
- `qualifier`: constrains selection by role;
- `scope/lifecycle metadata`: how the chosen instance is supplied and managed.

Avoid stuffing every kind of metadata into a single string key when designing large configurations. The plain Java example intentionally simulates only the **resolution** part, not a full real container.

## 9. Testing Resolution and Constructor Injection

Two parts must be tested for different purposes:

1. **Registration/resolution:** the right qualifier gets the right implementation; missing or duplicate bindings are rejected.
2. **Business logic:** `NotificationService` invokes its supplied dependency properly; fakes can be substituted without booting a full container.

Create **`AppTest.java`** in the same directory as `App.java`:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingSender implements MessageSender {
    final List<String> messages = new ArrayList<>();

    @Override
    public void send(String recipient, String text) {
        messages.add(recipient + ": " + text);
    }
}

public final class AppTest {
    public static void main(String[] args) {
        RecordingSender email = new RecordingSender();
        RecordingSender sms = new RecordingSender();
        MiniRegistry registry = new MiniRegistry();
        registry.bind(MessageSender.class, "email", () -> email);
        registry.bind(MessageSender.class, "sms", () -> sms);

        MessageSender selected = registry.resolve(MessageSender.class, "sms");
        check(selected == sms, "wrong qualifier resolution");

        NotificationService notifications = new NotificationService(selected);
        notifications.notifyUser("u-1", "Hello");
        check(sms.messages.equals(List.of("u-1: Hello")), "SMS not invoked");
        check(email.messages.isEmpty(), "email should be untouched");

        boolean missingRejected = false;
        try {
            registry.resolve(MessageSender.class, "push");
        } catch (IllegalStateException expected) {
            missingRejected = true;
        }
        check(missingRejected, "missing binding must be rejected");

        boolean duplicateRejected = false;
        try {
            registry.bind(MessageSender.class, "email", RecordingSender::new);
        } catch (IllegalStateException expected) {
            duplicateRejected = true;
        }
        check(duplicateRejected, "duplicate binding must be rejected");

        // Unit tests can inject fakes directly without using the registry.
        RecordingSender directFake = new RecordingSender();
        new NotificationService(directFake).notifyUser("u-2", "Ready");
        check(directFake.messages.equals(List.of("u-2: Ready")),
              "constructor injection failed");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run with JDK 11 or higher because the test uses `List.of`:

```bash
javac App.java AppTest.java
java AppTest
```

Expected output:

```text
PASS
```

This test checks **binding keys and consumer behavior**; it does not claim the sample registry has every feature of a framework. With a real container, add a **composition/configuration test** that boots the context and verifies critical bindings, especially when using profiles, conditional registrations, or custom qualifiers.

### 9.1. How Should Ambiguity Cases Be Tested?

The registry in section 8 requires an **explicit qualifier**, so there is no "type-only" lookup to cause ambiguity. If you extend the API with `resolve(MessageSender.class)`, clearly define the rules:

- No matching binding found → report missing dependency.
- Exactly one matching binding → return that instance.
- Multiple matching bindings with no valid selection rule → report ambiguity, listing the candidates.

Never pick the first entry out of a `HashMap`. If you want a default, configure it explicitly (for example, a meaningful `default` key or the framework's primary mechanism).

## 10. Scope, Ownership, and Lifecycle After Selecting a Binding

**Resolving the right implementation does not mean using the right instance at the right time.** A DI container can also manage lifetimes:

| Illustrative Scope | When Resolving the Same Binding | Considerations |
| --- | --- | --- |
| **Singleton/application** | Usually reuses one instance within the corresponding container | Instance may be shared across consumers; consider thread safety and shutdown |
| **Prototype/transient** | Usually creates a new instance per creation request | If it is an `AutoCloseable` resource, who owns closing it? |
| **Request** | Shared within one request, distinct across requests | Do not inject a request-scoped instance directly into a long-lived singleton without valid scoping/proxy support |
| **Session/operation** | Scoped to a session or unit of work | Must attach clear scope start and end points |

Scope names and how containers manage them vary widely. For example, a provider can defer obtaining a request-scoped instance, while a singleton should not hold a direct reference to an expired request resource. Containers can use proxies or providers to handle some cases, but they do not make every broken lifecycle design valid.

### 10.1. Ownership Must Be Clear Even With a Container

Suppose a `FileSender` implements `AutoCloseable` and is injected into multiple services. If the container creates and owns this singleton, it is usually responsible for closing it at shutdown per the framework's lifecycle configuration. Services **borrow** the instance and do not call `close()` themselves. If a factory creates resources outside container management, the container may not know to close them; specific ownership documentation is needed.

Plain Java example for short-lived resources:

```java
interface InputFactory {
    // Each open returns a new stream; the caller is responsible for closing it.
    java.io.InputStream open() throws java.io.IOException;
}

final class ImportService {
    private final InputFactory inputFactory;

    ImportService(InputFactory inputFactory) {
        this.inputFactory = java.util.Objects.requireNonNull(inputFactory);
    }

    long countBytes() throws java.io.IOException {
        try (java.io.InputStream stream = inputFactory.open()) {
            long count = 0;
            while (stream.read() != -1) {
                count++;
            }
            return count;
        }
    }
}
```

Here DI supplies the **factory**, while each operation owns the stream it opens. Do not inject a shared stream into a singleton just because the container can resolve `InputStream.class`.

### 10.2. Lookup by Name/Qualifier Is Not Free Runtime Routing

Some business logic needs to switch senders per tenant, user, or request. Reaching into the container to call `getBean(name)` inside every method creates framework coupling and can obscure scope. Usually it is better to design a **router/factory interface** and inject it; inside that adapter, select based on runtime data and take responsibility for lifecycles.

Similarly, changing a profile or configuration file after the container has built the graph **does not guarantee** instances update automatically. Runtime reload/hot swap requires dedicated mechanisms to recreate objects, transition consumers, and safely close old instances.

## 11. Common Design Mistakes

| Symptom | Cause / Impact | How to Address |
| --- | --- | --- |
| "There are two implementations of the interface; the container will guess." | May report ambiguity or pick an unintended default | Use meaningful qualifiers/bindings or activate only one implementation |
| Relying on field name `sender` to select a bean | Depends on compilation metadata and framework rules | Declare explicit qualifiers or define bindings at the root |
| Using class names as business qualifiers | Swapping adapters forces changes in consumers | Use stable role names like `transactional` |
| Always using `@Primary` to silence ambiguity | Hides missing semantic choices | Use primary only for true defaults; qualifiers for distinct roles |
| Ignoring generic types during registration | `Handler<Order>` and `Handler<User>` get mixed up | Use appropriate generic key / type-token mechanisms |
| Registering the same key twice and silently overwriting | Configuration errors are masked | Reject duplicates or define intentional overrides |
| Passing the container into a business service | Dependencies are hidden, hard to test in plain Java | Use constructor injection with concrete abstractions |
| Holding a request-scoped resource in a singleton | Uses resources after the scope has ended | Inject an appropriate provider/factory or adjust lifetime |
| Consumer closes a container-owned singleton itself | Other services use an already-closed resource | Let the owner/container perform shutdown |
| Assuming all frameworks resolve the same way | Differences in annotations, profiles, priorities, collections | Read the specific container's contract and test configuration |
| Missing config falls back silently | Selects the wrong channel or wrong policy | Fail fast with clear missing/ambiguous messages |

## 12. Practice Exercises

**Exercise 1 — Type-based resolution.** A container has exactly one `ClockSource` but two `MessageSender` beans. What problem might the constructor `ReportService(ClockSource, MessageSender)` encounter?

*Hint:* `ClockSource` can be selected by type, while `MessageSender` is ambiguous without a qualifier, primary marker, or another container selection rule.

**Exercise 2 — Designing meaningful qualifiers.** A system has two adapters: `TransactionalEmailSender` and `CampaignEmailSender`. Should you use qualifiers `smtp1`/`smtp2` or `transactional`/`marketing`? Why?

*Hint:* business roles are more stable than infrastructure names; adapters can change in the future without changing injection sites.

**Exercise 3 — Extending the registry.** Write `resolveUnique(Class<T> type)` for `MiniRegistry` that returns a binding when the type has exactly one candidate and throws an error when there are zero or multiple candidates.

*Hint:* scan keys with matching types and count candidates **before invoking the provider**; avoid instantiating unnecessary objects just to determine selection.

**Exercise 4 — Scope.** An application-scoped `AuditClient` is injected into multiple services. One service calls `close()` after every request. What is wrong and who should close the client?

*Hint:* the service is closing a shared resource; the owner/root/container must close it after all consumers finish. Also review the `AutoCloseable` contract.

**Exercise 5 — Generics.** An application needs `Formatter<Order>` and `Formatter<User>`. Why is a key using only `Formatter.class` insufficient?

*Hint:* type erasure; parameterized type metadata must be preserved, or a distinguishing qualifier/binding key must be added.

**Exercise 6 — Testing configuration.** A test profile intends to register only a fake sender, yet both the fake and real senders become active. List the items to check.

*Hint:* registration conditions, component scanning, active profiles, primary/qualifiers, and leftover definitions. Write a context-startup test to catch ambiguity early, and keep separate constructor-injection unit tests for consumers.

## 13. Checklist for Resolving Dependencies in a Container

1. **What type is requested?** Is it an interface, concrete class, or generic type requiring extra metadata?
2. **How many matching registrations exist?** None, exactly one, or more than one?
3. **Is there a meaningful qualifier/bean name?** Does the injection point rely on field names or fallback rules?
4. **Which conditions/profiles are active?** Was an implementation registered unintentionally?
5. **Is primary/priority used?** Does that rule match business semantics and the framework in use?
6. **Does the dependency need one or multiple instances?** Does it require a collection, provider, lazy lookup, or factory?
7. **What are the scope and ownership?** Is a consumer holding a short-lived dependency too long or closing a borrowed resource itself?
8. **Are configuration errors surfaced clearly?** Are missing/duplicate/ambiguous bindings caught before serving work?
9. **Can the consumer be unit-tested in plain Java?** Does the constructor accept abstractions so fakes can be injected directly?

## 14. Takeaways

**Type** states the capability a consumer needs. **Name** identifies a registration. **Qualifier** narrows candidates by role. **Additional metadata** such as registration conditions, generic types, primary/priority, collections, and scopes influence how a container locates bindings or creates instances.

An understandable DI setup keeps those decisions at the **composition root / container configuration**, while business services declare dependencies through constructor injection. Correct resolution is only the first step: the chosen instance must still have the right **scope, ownership, and lifecycle**, and missing or ambiguous cases must be tested explicitly. Understanding that workflow in plain Java lets you use a DI container effectively without losing the goal of IoC: separating dependency use from object creation and wiring.
