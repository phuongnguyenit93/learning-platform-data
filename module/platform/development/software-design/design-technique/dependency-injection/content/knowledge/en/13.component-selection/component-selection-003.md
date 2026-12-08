# Selecting a Strategy Based on Per-Request Data

## 1. Why isn't component selection always fixed at startup?

In **Dependency Injection (DI)**, the composition root typically creates a concrete implementation and passes it into a service:

```java
ConfirmationSender sender = new EmailConfirmationSender();
BookingService service = new BookingService(sender);
```

This wiring works when **every request** uses the same confirmation channel. However, a booking application may let users choose **email**, **SMS**, or **push notification** for *each request*. When request A chooses email and request B chooses SMS, handling must vary according to **each request's runtime data**.

We should neither force the composition root to rebuild the entire application on every incoming request, nor let `BookingService` call `new EmailSender()` or read infrastructure configuration inside each `if` branch. One design approach is:

1. The composition root creates and configures **the available strategies**.
2. Constructor injection supplies the service with **a strategy selector** or a factory with a clear contract.
3. On each invocation, the service passes **the request's data** to the selector.
4. The selector returns the matching strategy; the service executes the use case through the shared contract.

This lesson belongs to the **Component Selection** section of the **DEPENDENCY_INJECTION** module. The module's goal is to learn **Dependency Injection** and **Inversion of Control (IoC)** to separate *using dependencies* from *creating and wiring objects*, practicing **constructor injection**, **composition root**, **scope/lifecycle** management, and testing in **plain Java** before introducing a DI container.

> **Principle:** Selectable strategies are externally configured **dependencies**. The channel chosen by the user is **per-request data**, passed at method invocation time. These two kinds of information arrive at different times and carry different responsibilities.

## 2. Distinguishing three types of selection decisions

Even though all three sound like "picking an implementation," you must distinguish the information source and the decision time:

| Decision type | Example | Appropriate timing | Decision maker |
| --- | --- | --- | --- |
| **By deployment environment** | Dev uses console; production uses real email API. | At startup/wiring time. | Composition root or DI container configuration. |
| **By request data** | Customer A chooses email; customer B chooses SMS. | When handling each request. | Injected strategy selector/factory, based on input data. |
| **By business rule** | High-risk bookings require extra verification. | When evaluating the use case. | Explicit business policy, which can be provided as a dependency. |

Do not confuse **environment** with **request**: if a singleton service reads `System.getenv("CHANNEL")` on every call, all customers can end up forced onto the same choice regardless of their input. Conversely, if a service accepts a `String channel` in its constructor and lives for the application's lifetime, the first customer's value can accidentally stick for subsequent customers.

In this lesson, `Channel` is **a per-request value**. When a real application applies additional customer policies, authorization, or country restrictions, the selector may need an explicit policy contract. Receiving an input string must never be treated as implicit permission to access every adapter.

## 3. Roles in a strategy-selection design

We use a **booking confirmation** example.

| Component | Responsibility | What does it know? |
| --- | --- | --- |
| `ConfirmationRequest` | Carries `bookingId`, channel, and recipient destination for **a single request**. | Input values; creates no dependencies. |
| `ConfirmationStrategy` | Shared contract to send a confirmation. | The `send(request)` capability and the channel type it supports. |
| `EmailStrategy` / `SmsStrategy` | Executes delivery via the corresponding adapter. | Details of its own channel; unaware of system-wide selection. |
| `StrategySelector` | Maps a channel to a registered strategy; fails if missing/invalid. | Strategies supplied at startup. |
| `BookingConfirmationService` | Orchestrates the use case: validates input, picks strategy, saves state, and triggers sending. | Repository and selector contracts; creates no adapters itself. |
| `Main.main()` | Creates strategies, selector, repository, and service. | Concrete implementation classes and environment configuration. |

```mermaid
flowchart TD
    ROOT["Main.main() / Composition root"]
    EMAIL["EmailStrategy #1"]
    SMS["SmsStrategy #1"]
    SELECTOR["StrategySelector #1"]
    REPO["ConfirmationRepository #1"]
    SERVICE["BookingConfirmationService #1"]
    R1["Request A: EMAIL"]
    R2["Request B: SMS"]

    ROOT -. "create" .-> EMAIL
    ROOT -. "create" .-> SMS
    ROOT -. "create, inject" .-> SELECTOR
    ROOT -. "create, inject" .-> REPO
    ROOT -. "create, inject" .-> SERVICE
    EMAIL -->|"register"| SELECTOR
    SMS -->|"register"| SELECTOR
    SERVICE -->|"holds reference"| SELECTOR
    SERVICE -->|"holds reference"| REPO
    R1 -->|"calls service"| SERVICE
    R2 -->|"calls service"| SERVICE
```

**The object graph is wired at startup.** On each request, only **which strategy edge is used** changes. Two requests can share the same `StrategySelector` instance while receiving different strategies.

Key distinction: the selector is not a global registry that classes pull from arbitrarily. It is an **explicit dependency declared in the consumer's constructor**, with a narrow contract of selecting a confirmation strategy. This allows swapping the selector or strategies in unit tests.

## 4. Implementations that hide dependencies

### 4.1. Instantiating adapters inside the service

```java
void confirm(ConfirmationRequest request) {
    if (request.channel() == Channel.EMAIL) {
        new EmailStrategy().send(request);
    } else {
        new SmsStrategy().send(request);
    }
}
```

This snippet is a **concept illustration**, not part of the plain Java program in Section 5. The service must know every channel's concrete class, decide how to construct adapters, and may repeatedly allocate resources on every call. Adding a new channel usually requires editing the service.

### 4.2. Service locator or container lookup inside business logic

```java
// Pseudocode, not a JDK API:
ConfirmationStrategy strategy =
        GlobalContainer.get("notification." + request.channel());
```

Here the service depends on a global container, registration naming conventions, and global state. The constructor signature fails to reveal what the service actually needs. Substituting fakes for testing also becomes harder.

### 4.3. Selecting a strategy by element index

```java
// Dangerous: depends on list order rather than semantics.
ConfirmationStrategy strategy = strategies.get(request.channelOrdinal());
```

Merely changing registration order can cause messages to go out on the wrong channel. Use meaningful keys like `Channel.EMAIL` and `Channel.SMS`, and detect duplicate or missing keys.

### 4.4. Unintended default branches

```java
// Design bug when SMS/PUSH is not configured:
return strategies.getOrDefault(channel, emailStrategy);
```

A customer who selected SMS could silently receive an email instead. If the system requires a **fallback**, that fallback must be a named, validated policy compatible with user consent—never a silent channel switch.

## 5. Plain Java example: selecting by each request's Channel

This example implements technology-independent contracts, an injected selector, and two email/SMS strategies. A `PUSH` value is declared to illustrate an unconfigured adapter: the system **fails explicitly** before recording confirmation, instead of falling back to email.

Save the **entire** code below to `Main.java`. Run with **JDK 11 or later**; no framework or DI container is required.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class Main {
    enum Channel {
        EMAIL, SMS, PUSH
    }

    // Per-request data, not a dependency of a singleton service.
    static final class ConfirmationRequest {
        final String bookingId;
        final Channel channel;
        final String destination;

        ConfirmationRequest(String bookingId, Channel channel,
                            String destination) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Invalid bookingId");
            }
            if (destination == null || destination.isBlank()) {
                throw new IllegalArgumentException("Invalid destination");
            }
            this.bookingId = bookingId;
            this.channel = Objects.requireNonNull(channel, "channel");
            this.destination = destination;
        }
    }

    // Contract needed by the use case, free of provider APIs.
    interface ConfirmationStrategy {
        Channel channel();
        void send(ConfirmationRequest request);
    }

    interface ConfirmationRepository {
        void markConfirmed(String bookingId);
    }

    static final class EmailStrategy implements ConfirmationStrategy {
        @Override
        public Channel channel() {
            return Channel.EMAIL;
        }

        @Override
        public void send(ConfirmationRequest request) {
            System.out.println(
                    "EMAIL to " + request.destination
                    + " for booking " + request.bookingId);
        }
    }

    static final class SmsStrategy implements ConfirmationStrategy {
        @Override
        public Channel channel() {
            return Channel.SMS;
        }

        @Override
        public void send(ConfirmationRequest request) {
            System.out.println(
                    "SMS to " + request.destination
                    + " for booking " + request.bookingId);
        }
    }

    // Map built only at startup and never modified afterward.
    static final class StrategySelector {
        private final Map<Channel, ConfirmationStrategy> byChannel;

        StrategySelector(Collection<? extends ConfirmationStrategy> strategies) {
            Objects.requireNonNull(strategies, "strategies");
            EnumMap<Channel, ConfirmationStrategy> registered =
                    new EnumMap<>(Channel.class);

            for (ConfirmationStrategy strategy : strategies) {
                Objects.requireNonNull(strategy, "strategy");
                Channel channel = Objects.requireNonNull(
                        strategy.channel(), "strategy.channel()");

                if (registered.putIfAbsent(channel, strategy) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate channel registration: " + channel);
                }
            }

            byChannel = Collections.unmodifiableMap(registered);
        }

        ConfirmationStrategy select(Channel channel) {
            Objects.requireNonNull(channel, "channel");
            ConfirmationStrategy result = byChannel.get(channel);

            if (result == null) {
                throw new IllegalArgumentException(
                        "No strategy configured for: " + channel);
            }
            return result;
        }
    }

    static final class InMemoryRepository implements ConfirmationRepository {
        private final Set<String> confirmed = new HashSet<>();

        @Override
        public void markConfirmed(String bookingId) {
            confirmed.add(bookingId);
            System.out.println("Saved confirmation " + bookingId);
        }

        boolean isConfirmed(String bookingId) {
            return confirmed.contains(bookingId);
        }
    }

    // Consumer: no new EmailStrategy(), no reading global profiles.
    static final class BookingConfirmationService {
        private final ConfirmationRepository repository;
        private final StrategySelector selector;

        BookingConfirmationService(
                ConfirmationRepository repository,
                StrategySelector selector) {
            this.repository = Objects.requireNonNull(
                    repository, "repository");
            this.selector = Objects.requireNonNull(selector, "selector");
        }

        void confirm(ConfirmationRequest request) {
            Objects.requireNonNull(request, "request");

            // Select and verify adapter presence before side effects.
            ConfirmationStrategy strategy = selector.select(request.channel);

            repository.markConfirmed(request.bookingId);
            strategy.send(request);
        }
    }

    public static void main(String[] args) {
        // COMPOSITION ROOT: select available adapters at startup.
        List<ConfirmationStrategy> strategies =
                List.of(new EmailStrategy(), new SmsStrategy());
        StrategySelector selector = new StrategySelector(strategies);
        InMemoryRepository repository = new InMemoryRepository();

        BookingConfirmationService service =
                new BookingConfirmationService(repository, selector);

        // Two different requests use the same service and same selector.
        service.confirm(new ConfirmationRequest(
                "B-101", Channel.EMAIL, "khach@example.com"));
        service.confirm(new ConfirmationRequest(
                "B-102", Channel.SMS, "+84901234567"));

        System.out.println("B-101 confirmed? "
                + repository.isConfirmed("B-101"));
        System.out.println("B-102 confirmed? "
                + repository.isConfirmed("B-102"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Saved confirmation B-101
EMAIL to khach@example.com for booking B-101
Saved confirmation B-102
SMS to +84901234567 for booking B-102
B-101 confirmed? true
B-102 confirmed? true
```

### Analyzing the per-request processing flow

```mermaid
sequenceDiagram
    participant Caller
    participant Service as BookingConfirmationService
    participant Selector as StrategySelector
    participant Repo as ConfirmationRepository
    participant Sender as ConfirmationStrategy

    Caller->>Service: confirm(request: EMAIL)
    Service->>Selector: select(EMAIL)
    Selector-->>Service: EmailStrategy
    Service->>Repo: markConfirmed(bookingId)
    Service->>Sender: send(request)
    Sender-->>Service: Done
    Service-->>Caller: Done
```

For an SMS request, the sequence stays identical; the selector returns `SmsStrategy`. `BookingConfirmationService` needs no code changes to handle registered channels.

### Intentional design choices

- `StrategySelector` is created **once** from the list of strategies. Adapters are not instantiated on every `confirm` call.
- The selector constructor checks for **null strategies**, **null keys**, and **duplicate keys**. Such wiring errors are caught at startup.
- `select(PUSH)` throws `IllegalArgumentException` because no implementation is registered, rather than silently picking email. Request errors are detected **before** calling `repository.markConfirmed`.
- `ConfirmationRequest` holds per-call data. The service has no `currentChannel` or `currentDestination` fields, preventing one request from seeing another request's data.
- `InMemoryRepository` uses a simple `HashSet` for demonstration; it is **not safe for concurrent updates** and is **not a production database**.
- The destination is only checked for non-blankness. Real systems need format validation, contact consent checks, and appropriate business rules; do not treat the example as a complete email/phone validator.

## 6. Handling missing strategies and invalid configuration

Try the following idea **inside a method using `service` from the Section 5 example**:

```java
service.confirm(new ConfirmationRequest(
        "B-103", Main.Channel.PUSH, "device-token"));
```

Because `PUSH` is not registered, the selector throws an exception. In the complete example above, when writing inside `Main.main()`, the enum name can be written shortly as `Channel.PUSH`. The `Main.Channel.PUSH` prefix suits code outside the `Main` class.

Two error categories must be distinguished:

| Situation | Where to handle? | Expectation |
| --- | --- | --- |
| Two strategies both declare `EMAIL` | `StrategySelector` constructor at wiring time. | Fail configuration immediately; do not pick "the last one". |
| Request picks `PUSH` with no adapter | `select(PUSH)` during request handling, or pre-check capabilities. | Report unsupported or disabled channel; do not silently fall back. |
| Request missing booking ID or destination | `ConfirmationRequest` constructor/validation. | Reject invalid input before causing side effects. |
| Valid channel, but customer is not allowed to use it | Application business/authorization policy. | Reject before sending; do not confuse "registered adapter" with "authorized to use". |
| Adapter fails to send due to network | Adapter and application error-handling mechanism. | Timeout/retry/idempotency or a designed failure-handling workflow. |

If the product requires **every channel to have an adapter before receiving traffic**, the composition root can verify the expected set of channels right after registration. If only certain channels are enabled by configuration, the selector can be wired with the environment's allowed set. Distinguish **configured allowed channels** from **the channel selected by a request**.

```java
// Illustration of a mandatory bootstrap check, placed in Main.main():
for (Channel required : List.of(Channel.EMAIL, Channel.SMS)) {
    selector.select(required); // Fail early if missing.
}
```

The snippet above only checks that the two channels committed by the deployment are present. It does not verify that external SMS/email endpoints are live; separate health/readiness checks are needed if that is a deployment requirement.

## 7. Unit tests: verifying right selection and zero side effects on failure

Because the service receives the repository and selector via constructor, tests can pass **fake strategies**, sending no real emails or SMS. Add the **`SelectionTest` class outside `Main`** at the bottom of `Main.java` from Section 5:

```java
class SelectionTest {
    static final class RecordingRepository
            implements Main.ConfirmationRepository {
        final java.util.List<String> events;

        RecordingRepository(java.util.List<String> events) {
            this.events = events;
        }

        @Override
        public void markConfirmed(String bookingId) {
            events.add("store:" + bookingId);
        }
    }

    static final class RecordingStrategy
            implements Main.ConfirmationStrategy {
        private final Main.Channel channel;
        private final java.util.List<String> events;

        RecordingStrategy(
                Main.Channel channel, java.util.List<String> events) {
            this.channel = channel;
            this.events = events;
        }

        @Override
        public Main.Channel channel() {
            return channel;
        }

        @Override
        public void send(Main.ConfirmationRequest request) {
            events.add(channel + ":" + request.bookingId);
        }
    }

    public static void main(String[] args) {
        java.util.List<String> events = new java.util.ArrayList<>();
        RecordingStrategy email =
                new RecordingStrategy(Main.Channel.EMAIL, events);
        RecordingStrategy sms =
                new RecordingStrategy(Main.Channel.SMS, events);

        Main.StrategySelector selector =
                new Main.StrategySelector(java.util.List.of(email, sms));
        Main.BookingConfirmationService service =
                new Main.BookingConfirmationService(
                        new RecordingRepository(events), selector);

        service.confirm(new Main.ConfirmationRequest(
                "B-201", Main.Channel.EMAIL, "test@example.com"));
        service.confirm(new Main.ConfirmationRequest(
                "B-202", Main.Channel.SMS, "+84900000000"));

        java.util.List<String> expected = java.util.List.of(
                "store:B-201", "EMAIL:B-201",
                "store:B-202", "SMS:B-202");

        if (!expected.equals(events)) {
            throw new AssertionError("Wrong strategy/order: " + events);
        }

        boolean missingRejected = false;
        try {
            service.confirm(new Main.ConfirmationRequest(
                    "B-203", Main.Channel.PUSH, "device-token"));
        } catch (IllegalArgumentException expectedException) {
            missingRejected = true;
        }
        if (!missingRejected || !expected.equals(events)) {
            throw new AssertionError(
                    "Unsupported channel must be rejected before saving");
        }

        boolean duplicateRejected = false;
        try {
            new Main.StrategySelector(java.util.List.of(
                    email,
                    new RecordingStrategy(Main.Channel.EMAIL, events)));
        } catch (IllegalArgumentException expectedException) {
            duplicateRejected = true;
        }
        if (!duplicateRejected) {
            throw new AssertionError(
                    "Duplicate strategy registration must be rejected");
        }

        System.out.println("PASS: correct selection, rejected missing/duplicate channel");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java
java SelectionTest
```

Expected output:

```text
PASS: correct selection, rejected missing/duplicate channel
```

The test verifies **channel selection paths**, save/send call ordering, unsupported channel handling, and duplicate registrations. It does not prove that SMTP, SMS APIs, or a real repository work, nor does it prove that saving and sending are **atomic**.

### When sending fails after saving

In the example, the order is:

```text
select strategy -> markConfirmed -> send
```

If `markConfirmed` succeeds but `send` throws an exception, the booking state has been saved while the notification remains incomplete. DI does not solve this automatically. Real applications may need a transactional outbox, proper transactions, retry/idempotency mechanisms, or a dedicated recovery policy.

**Selecting the strategy before writing** avoids side effects when a *strategy is missing*. It does not eliminate failures occurring after the save.

## 8. Should you use Strategy, Factory, Map, or switch?

There is no single approach for every system. The choice depends on the scale and nature of the strategies.

| Approach | Suitable when | Things to watch |
| --- | --- | --- |
| **Inject one fixed strategy** | The entire environment uses a single mechanism. | Cannot support per-request variation if data requires it. |
| **Inject two strategies and pick via a small branch** | There are two stable, clear branches. | The branch can live in a policy/selector if the service shouldn't know adapter names. Avoid over-abstraction. |
| **Inject a keyed selector/registry** | Multiple strategies are registered and chosen by runtime `Channel`. | Check for duplicate/missing keys; avoid global registries; don't stuff unrelated services into the selector. |
| **Inject a factory creating strategies on demand** | Each request genuinely needs its own instance or resources. | Manage ownership, scope, resource creation/closing, and initialization failures. |
| **Inject a domain policy deciding the strategy** | Selection criteria are business rules more complex than an enum. | Contracts and tests must express the policy; don't hide conditions in infra adapters. |

### Not every `switch` in business logic is wrong

A small `switch` picking an algorithm by transaction type can be valid business code if **branching itself is a domain policy**. The problem arises when business code has to know **how to construct infrastructure classes, configure API keys, or close clients**.

If you want to choose between two already-injected classes without a complex factory, starting with a small selector works well. As strategies grow, migrating to a map/factory is a purposeful refactoring. Do not build a mini container just to avoid three lines of `switch`.

### Is the selector a Service Locator?

`StrategySelector` here is a **strongly typed, narrowly scoped, injected** dependency that only returns implementations for a single confirmation contract. It differs from a global registry like `Object get(String name)` that any consumer queries for arbitrary services. Still, if the selector grows into a "gateway to fetch every bean" and gets passed everywhere, it brings the same problems as a service locator.

Keep abstractions scoped to **consumer needs** and expose required relationships in constructors.

## 9. When each request needs a stateful strategy

In the example, `EmailStrategy` and `SmsStrategy` do not store per-request data in fields. They can therefore be created once and shared in a sequential application. If an adapter holds mutable state, evaluate **thread safety** before sharing.

Avoid writing:

```java
class DangerousEmailStrategy {
    // A singleton mutated on every request.
    private String currentRecipient;

    void send(ConfirmationRequest request) {
        currentRecipient = request.destination();
        // Another request may overwrite this before sending.
    }
}
```

Instead, treat request values as **local variables or method parameters**. For resources with a per-request lifecycle, an injected factory may be needed.

```java
// Concept example, application-defined types:
interface ScopedStrategy extends AutoCloseable {
    void send(ConfirmationRequest request);
}

interface ScopedStrategyFactory {
    ScopedStrategy create(Channel channel);
}

final class ScopedBookingConfirmationService {
    private final ScopedStrategyFactory factory;

    ScopedBookingConfirmationService(ScopedStrategyFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    void notifyOne(ConfirmationRequest request) throws Exception {
        // Consumer uses a fresh strategy within an explicit scope.
        try (ScopedStrategy strategy = factory.create(request.channel())) {
            strategy.send(request);
        }
    }
}
```

This snippet is **an illustrative alternative design**, not meant to be merged into `Main.java` in Section 5. It intentionally creates and closes a strategy per call; the ownership contract must clearly state that the caller has the right to close the new strategy. If a factory returns a shared singleton while the consumer calls `close()` after each request, the resource could be closed while another request is still using it.

Points to decide:

1. **Shared/stateless:** strategies can be created once in the composition root, pointed to by the selector, and reused across requests; ensure implementations are genuinely concurrency-safe.
2. **Request-scoped:** a factory creates per-request resources; the request scope or caller is assigned closing responsibility.
3. **Transient per use:** a factory creates a new object per task; creation overhead can be significant, so monitor resources.
4. **Lazy shared:** a factory/lazy wrapper creates the strategy on first use and caches it; must synchronize if multiple threads trigger simultaneously.
5. **Failure during creation:** if a factory opens a socket/file and throws before returning the instance, the factory must clean up what it opened because the caller never received it to close.

**Scope is a wiring/lifecycle decision**, not inferred merely from having an interface or DI. Containers can support scopes, but proper ownership contracts and policies are still required.

## 10. Boundary between strategy selection and access control

Request data can be untrusted. If a client sends `channel: "SMS"`, the system must not treat that as permission to send SMS to any number.

A realistic application flow typically separates:

1. **Parse/validate input:** convert external values into a strongly typed `Channel`; validate required fields.
2. **Policy checks:** is the user allowed to use this channel, is the destination verified, is that region supported?
3. **Select available capability:** the selector resolves the configured implementation for the valid channel.
4. **Execute business logic:** update state and trigger sending via contracts.
5. **Handle failures:** define error responses, retry/idempotency, and side-effect consistency.

The selector's job in Section 5 is **mapping keys to strategies**. Do not assume the selector also enforces permissions, phone formatting, rate limits, or notification consent. When selection policies grow complex, extract an explicit domain/application policy and test it separately.

### Edge cases to test

| Case | Expectation |
| --- | --- |
| Null request or blank fields | Reject before calling repository/sender. |
| Channel not in enum or unparseable | Reject at parse/validation boundary; do not guess the channel. |
| Valid channel not registered by deployment | Return a meaningful error; no silent fallback. |
| Two adapters registered for the same Channel | Catch configuration error immediately when building the selector. |
| Channel disabled by tenant/customer permissions | Application policy rejects before side effects. |
| Adapter fails while sending | Preserve appropriate error details and follow recovery policy; DI does not auto-retry. |
| Concurrent requests | An immutable registry helps, but strategies and repositories must also be concurrency-safe when shared. |

## 11. From manual DI to a DI container

In plain Java, the composition root can build `StrategySelector` from `List.of(new EmailStrategy(), new SmsStrategy())`. When using a DI container, the container can instantiate/inject a list or map of implementations via framework mechanisms. Still, separate two layers of responsibility:

- **The container** manages instantiation, configuration, scoping, and wiring of strategies as declared.
- **The application** defines per-request selection criteria, permission policies, and how to handle channels lacking an adapter.

A container does not automatically know that `ConfirmationRequest.channel` corresponds to `ConfirmationStrategy.channel()`, does not automatically prevent duplicate registrations, and does not decide valid fallbacks unless explicitly configured or coded.

Good design lets you swap **the wiring mechanism** while keeping the **`ConfirmationStrategy`, `StrategySelector`, and `BookingConfirmationService` contracts**. Fake-based testing still runs outside the container.

## 12. Practice exercises and self-check hints

**Exercise 1 — Add a strategy.** Write `PushStrategy implements ConfirmationStrategy` whose `channel()` returns `PUSH`. Register it in `StrategySelector` inside `Main.main()`, then invoke the service with a `ConfirmationRequest` using PUSH. Verify `BookingConfirmationService` needs no edits.

**Exercise 2 — Missing adapter.** Remove `SmsStrategy` from the registration list while still issuing an SMS request. Predict the exception and check whether `InMemoryRepository` records a confirmation for that request. Why must the strategy be selected **before** performing side effects?

**Exercise 3 — Duplicate key.** Register two implementations that both return `Channel.EMAIL`. Why shouldn't you pick "the last registered one"? Write a test confirming the `StrategySelector` constructor throws on duplicates.

**Exercise 4 — Compare two dependency types.** Classify `StrategySelector`, `ConfirmationRepository`, `ConfirmationRequest`, `request.channel`, and `request.destination` as either **injected collaborators** or **per-call data**. Why shouldn't `request.destination` be stored in a singleton service field?

**Exercise 5 — Scope.** An email strategy holds a shared `HttpClient` and a request counter. Can it be registered as a singleton? If a separate session must be created per request, what factory/lifecycle approach fits? State who is responsible for closing the resource.

**Exercise 6 — Business rule.** A tenant is banned from using SMS even though the deployment includes `SmsStrategy`. Where should permission be checked? Why is `selector.select(SMS)` succeeding insufficient to proceed with sending?

### Self-check hints

- **Exercise 1:** add `PushStrategy` and register it at the composition root. The consumer still just calls `selector.select(request.channel)` and `strategy.send(request)`.
- **Exercise 2:** `select(SMS)` throws `IllegalArgumentException` when the adapter is missing, before `markConfirmed`; state has not been altered by that request.
- **Exercise 3:** duplicate registrations can make outcomes depend on configuration order; it is better to reject them at startup.
- **Exercise 4:** selector and repository are stable dependencies of the service; request and its fields are per-call data.
- **Exercise 5:** sharing is safe only if the client/strategy and counter are designed for concurrency; per-session resources need a factory and ownership within the corresponding scope.
- **Exercise 6:** check permissions in an application/domain policy before side effects; the selector only confirms an implementation exists.

**Key takeaway:** when strategy choice depends on per-request data, **inject the selection capability** and **pick the implementation at processing time**. The composition root still creates and owns dependencies; the service still programs to interfaces; the request supplies only the data determining the channel. This design keeps clear boundaries between runtime selection, environment configuration, business policy, and lifecycle, while enabling plain-Java testing before adopting a DI container.
