# Multiple Matching Implementations and Ambiguous Selection Configuration

## Learning Objectives

After this lesson, you will be able to:

- Identify the error where **multiple implementations satisfy the same dependency** but the wiring mechanism does not know which instance to choose.
- Distinguish between **missing implementation**, **duplicate candidates**, **resolved but unintended choice**, and **intentional use of multiple implementations**.
- Read the object graph and configuration trace to identify the **injection point**, **candidate set**, **resolution criteria**, and **scope** of the provided instance.
- Choose the matching solution: **explicit selection at the composition root**, qualifier/bean name, intentional primary/default, environment-based registration, or a narrowly scoped catalog/factory.
- Avoid dangerous fixes such as picking the first element, relying on class-scan ordering, adding an implicit default, or passing the container into business layers.
- Write plain Java examples and fake-based tests to detect **duplicate mappings**, **missing mappings**, **misconfiguration**, and **dispatching to the wrong provider** before using a DI container.

This lesson belongs to the **DI Diagnostics** chapter in the **Dependency Injection (DI) and Inversion of Control (IoC)** module. When using constructor injection, a consumer typically declares that it needs a **contract** (interface), not a concrete class. That decouples using a dependency from creating/wiring it. However, when multiple objects implement that contract, **the composition root or DI container must have a sufficiently clear selection rule**. Without a rule, an error may appear immediately at startup; with an ambiguous rule, the application may still run while using the wrong provider.

## 1. One Interface, Multiple Implementations: What Is Ambiguous?

Suppose a notification application has the contract:

```java
interface MessageSender {
    void send(String recipient, String content);
}
```

There are two implementations:

```java
final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        // Send email via an appropriate adapter.
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        // Send SMS via an appropriate adapter.
    }
}
```

The consumer only declares:

```java
final class NotificationService {
    private final MessageSender sender;

    NotificationService(MessageSender sender) {
        this.sender = sender;
    }
}
```

The introductory code blocks in this section are **standalone illustrative snippets**, not combined with the complete program in section 5. That program redefines the `MessageSender` contract as `send(DeliveryRequest)` and returns a demo status to observe test outcomes.

In terms of **Java types**, both `EmailSender` and `SmsSender` can be passed into the constructor. In plain Java, the code calling the constructor must make the decision:

```java
NotificationService emailService =
        new NotificationService(new EmailSender());

NotificationService smsService =
        new NotificationService(new SmsSender());
```

Here there is **no ambiguity error**: the two `new NotificationService(...)` calls explicitly choose concrete instances. Ambiguity usually arises when delegating dependency selection to an **automatic mechanism**, such as asking a container to resolve a single `MessageSender` when the registry contains **two matching beans/registrations**.

### A Candidate Graph Is Not Yet a Wired Graph

```mermaid
flowchart LR
    N["NotificationService<br/>needs one MessageSender"]
    E["EmailSender<br/>candidate A"]
    S["SmsSender<br/>candidate B"]
    N -.->|can be wired with| E
    N -.->|can be wired with| S
    D{"Who decides<br/>to pick one?"}
    D -.-> N
```

The dashed lines represent **selection possibilities**, not the service holding both references simultaneously. A container should not guess a business rule like "prefer email" simply because one class name appears earlier in a list.

After explicit selection, the instance graph becomes truly clear:

```mermaid
flowchart LR
    M["Main / composition root"] -->|selects EMAIL| E["email : EmailSender"]
    M -->|constructor injection| N["notification : NotificationService"]
    N -->|sender| E
    S["sms : SmsSender"] -.->|may be registered<br/>but not injected here| N
```

In this diagram, `NotificationService` holds **one** `sender`, namely the selected email instance. `SmsSender` may exist for another consumer, or need not be created if configuration only uses email.

## 2. Distinguishing Four Situations During Diagnosis

A "bean not found" error and a "multiple beans found" error require different treatments. An application that raises no error yet uses the wrong provider requires yet another kind of check.

| Situation | Sign | Questions to Ask | Direction to Handle |
| --- | --- | --- | --- |
| **No candidates** | Container cannot find dependency by type/qualifier | Is it registered? Which condition/profile excluded it? | Register properly, fix condition, or declare truly optional if contract allows. |
| **One candidate** | Resolves to a single object | Is it the intended implementation/scope? | Verify behavior and configuration; do not stop at startup success. |
| **Multiple candidates** | Container reports unable to determine unique bean or needs qualifier | Does this injection point need **one** or **many**? Selected by environment or per request? | Set an explicit selection rule matching the decision timing. |
| **Wrong choice without error** | Notifications go to wrong channel, test config uses real adapter | Is a default/primary/key/ordering masking the selection? | Verify the actual injected provider and add config-specific tests. |

A system can also have **duplicate business keys**: two implementations both claim to handle the `EMAIL` channel. This is ambiguity **at the selection catalog**, even if the DI container can validly instantiate both beans.

For example, `SmtpEmailSender` and `QueueEmailSender` both implement `MessageSender`. If you want to pick **one email provider per environment**, you need a rule in the composition root; if you want **both to handle it** (e.g., primary and fallback), you must define explicit fallback policy, error handling, and duplicate-send prevention. Do not simply pick the first sender that appears.

## 3. Diagnostic Workflow: From Injection Point to Configuration

When encountering a dependency resolution error, do not start by adding annotations at random. Investigate in this order:

1. **Identify the injection point:** which constructor/method/field requires `MessageSender`? Are there accompanying qualifiers, bean names, or generic parameters?
2. **Determine what the consumer truly needs:** one fixed sender for the environment or a set of senders chosen by runtime data?
3. **List matching registrations/beans:** names, object types, qualifiers, activation conditions, profiles, and scopes. Do not infer solely from source class names while ignoring runtime config.
4. **Cross-check the framework's resolution rules:** type matching, qualifiers, primary/default, priority, and contextual availability; each framework has its own precedence order.
5. **Inspect the actually active configuration:** which profiles are enabled, which config files are loaded, and which bean definitions are active? Avoid assuming the test environment matches production.
6. **Classify the error:** completely missing, too many candidates, duplicate key, or resolved to the wrong provider.
7. **Fix at the assembly boundary when appropriate:** the consumer only needs the contract; the composition root decides the instance by meaningful criteria.
8. **Verify both sides:** can the context be built **and** is the right provider selected? This can be checked using fakes/spies or integration tests.

### Symptom and Probable Cause Table

| Symptom | Hypothesis Worth Checking | Do Not Jump to Conclusions |
| --- | --- | --- |
| "Expected single bean but found 2" or equivalent | Two beans match one single injection point; missing discriminator | "The framework is buggy" or "randomly delete an implementation." |
| "No qualifying bean" or equivalent | Bean unregistered, scope/profile/condition inactive, qualifier mismatch | "Must make the dependency nullable." |
| Tests pass, production sends on wrong channel | Default/primary/profile/runtime config differs from tests; environments resolve differently | "Constructor injection isn't working." |
| Different sender chosen inconsistently | Relying on collection order, unguaranteed registration order, or runtime state | "File scan order is always deterministic." |
| All requests use email even when request picks SMS | Sender chosen at startup when decision needs to happen **per request** | "Adding a qualifier on the field will read the request." |
| Error only surfaces on rare branches | Lazy/provider resolution or missing mapping checked too late | "Startup success means all dependencies are complete." |

**Takeaway:** multi-candidate errors are not merely an annotation problem. They often expose a design that **has not clearly defined selection criteria** and **selection timing**.

## 4. Selecting One Fixed Implementation or Selecting Per Request?

Two seemingly similar problems require two different organizational approaches.

### Case A — Choose Once at Wiring Time

For example, a test deployment always uses console email, while another always uses console SMS. The `--channel=email` or `--channel=sms` setting is known **before creating the service**.

```text
AppConfig (--channel=email)
    -> composition root selects EmailSender
    -> new NotificationService(emailSender)
    -> every call on this service uses EmailSender
```

The consumer needs no reference to `AppConfig` or the DI container. Changing configuration and **wiring a different service** is intentional behavior. Mutating a config variable after the service is constructed **does not automatically replace the injected field**.

### Case B — Choose Based on Runtime Data

For example, each request carries a `NotificationChannel`, or a `ChannelPolicy` selects a channel by notification type. If the same service must handle both email and SMS **at runtime**, do not try to pick a single fixed `MessageSender` at startup and expect it to switch per request.

You can inject a **narrowly typed catalog/factory**, for example:

```java
MessageSender selected = catalog.require(request.channel);
selected.send(request.delivery);
```

This is a lookup by **business enum**, not an arbitrary bean-lookup API. The policy choosing `request.channel` (or `ChannelPolicy.select(request)`) belongs to business logic; **mapping enum → implementation** belongs to the composition root/adapter layer. If designing a shared catalog, it should explicitly reject missing or duplicate channels rather than silently falling back.

### Decision Table

| Decision Input | Timing | Usually Appropriate Design |
| --- | --- | --- |
| Deployment environment always uses one sender | At bootstrap | Select one bean/instance at the composition root, inject directly into consumer. |
| One consumer must use email, another must use SMS | When wiring each consumer | Specific qualifier/registration or explicit constructor injection per consumer. |
| Each request picks EMAIL/SMS | When request arrives | Inject a narrow catalog/factory; pass runtime channel into method. |
| Selection rule based on business logic | Per request or per decision | Extract `ChannelPolicy`; it returns a meaningful channel, not a bean name. |
| Try another sender if one fails | After primary sender failure | Define explicit policy for cost, consent, idempotency, and result reporting; don't just grab the next item. |
| Need to send via **multiple** senders | An intentional operation | Inject a collection or composite with contracts on ordering, errors, and results; don't treat it as "pick one". |

## 5. Plain Java: Typed Catalog and Fail-Fast Selection

This example clarifies what a container must decide, without needing a DI framework. We have two senders `EMAIL` and `SMS`, a startup configuration choosing a channel, and a catalog that detects **two senders declaring the same channel**.

Save the following in **`Main.java`** (JDK 8 or later):

```java
import java.util.Arrays;
import java.util.Collection;
import java.util.EnumMap;
import java.util.Map;
import java.util.Objects;

// Kênh mang ý nghĩa nghiệp vụ, không phải tên bean hoặc class Java.
enum NotificationChannel {
    EMAIL, SMS
}

final class DeliveryRequest {
    final String recipient;
    final String content;

    DeliveryRequest(String recipient, String content) {
        this.recipient = requiredText(recipient, "recipient");
        this.content = requiredText(content, "content");
    }

    private static String requiredText(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(field + " phải có giá trị");
        }
        return value;
    }
}

// Mỗi adapter có một vai trò kênh rõ ràng trong demo.
interface MessageSender {
    NotificationChannel channel();
    String send(DeliveryRequest request);
}

final class ConsoleEmailSender implements MessageSender {
    @Override
    public NotificationChannel channel() {
        return NotificationChannel.EMAIL;
    }

    @Override
    public String send(DeliveryRequest request) {
        System.out.println("[DEMO EMAIL] " + request.recipient
                + " <- " + request.content);
        return "EMAIL-SENT";
    }
}

final class ConsoleSmsSender implements MessageSender {
    @Override
    public NotificationChannel channel() {
        return NotificationChannel.SMS;
    }

    @Override
    public String send(DeliveryRequest request) {
        System.out.println("[DEMO SMS] " + request.recipient
                + " <- " + request.content);
        return "SMS-SENT";
    }
}

// Chỉ biết cách cấp sender theo kênh đã khai báo.
final class SenderCatalog {
    private final Map<NotificationChannel, MessageSender> byChannel =
            new EnumMap<>(NotificationChannel.class);

    SenderCatalog(Collection<? extends MessageSender> candidates) {
        Objects.requireNonNull(candidates, "candidates");
        for (MessageSender candidate : candidates) {
            MessageSender sender =
                    Objects.requireNonNull(candidate, "candidate");
            NotificationChannel channel =
                    Objects.requireNonNull(sender.channel(), "sender.channel()");
            MessageSender previous = byChannel.putIfAbsent(channel, sender);
            if (previous != null) {
                throw new IllegalStateException(
                        "Trùng sender cho kênh " + channel
                        + ": " + previous.getClass().getSimpleName()
                        + " và " + sender.getClass().getSimpleName());
            }
        }
    }

    MessageSender require(NotificationChannel channel) {
        Objects.requireNonNull(channel, "channel");
        MessageSender sender = byChannel.get(channel);
        if (sender == null) {
            throw new IllegalStateException(
                    "Chưa cấu hình sender cho kênh " + channel);
        }
        return sender;
    }
}

// Cấu hình startup: từ chối thiếu hoặc không nhận diện kênh.
final class AppConfig {
    final NotificationChannel selectedChannel;

    private AppConfig(NotificationChannel selectedChannel) {
        this.selectedChannel =
                Objects.requireNonNull(selectedChannel, "selectedChannel");
    }

    static AppConfig parse(String[] args) {
        Objects.requireNonNull(args, "args");
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Dùng --channel=email hoặc --channel=sms");
        }
        if ("--channel=email".equals(args[0])) {
            return new AppConfig(NotificationChannel.EMAIL);
        }
        if ("--channel=sms".equals(args[0])) {
            return new AppConfig(NotificationChannel.SMS);
        }
        throw new IllegalArgumentException(
                "Kênh không được hỗ trợ: " + args[0]);
    }
}

// Consumer chỉ cần MỘT sender đã được chọn tường minh.
final class NotificationService {
    private final MessageSender sender;

    NotificationService(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    String notify(DeliveryRequest request) {
        return sender.send(Objects.requireNonNull(request, "request"));
    }
}

// Composition root: tạo ứng viên, giải quyết lựa chọn, inject.
public class Main {
    public static void main(String[] args) {
        AppConfig config = AppConfig.parse(args);

        SenderCatalog catalog = new SenderCatalog(Arrays.asList(
                new ConsoleEmailSender(),
                new ConsoleSmsSender()));

        // Chọn tại composition root, không tra cứu trong NotificationService.
        MessageSender selected = catalog.require(config.selectedChannel);
        NotificationService service = new NotificationService(selected);

        String recipient = config.selectedChannel == NotificationChannel.EMAIL
                ? "khach@example.com" : "0900000000";
        String outcome = service.notify(
                new DeliveryRequest(recipient, "Xác nhận đơn DH-02"));
        System.out.println("Kết quả: " + outcome);
    }
}
```

Compile:

```bash
javac -encoding UTF-8 Main.java
```

Test the email channel:

```bash
java Main --channel=email
```

Expected output:

```text
[DEMO EMAIL] khach@example.com <- Xác nhận đơn DH-02
Kết quả: EMAIL-SENT
```

Test the SMS channel:

```bash
java Main --channel=sms
```

Expected output:

```text
[DEMO SMS] 0900000000 <- Xác nhận đơn DH-02
Kết quả: SMS-SENT
```

The example **does not actually send email or SMS**. The adapters only print to the console to focus on selection and wiring.

### Why Does This Catalog Diagnose Better Than "Taking the First One"?

Suppose we register:

```java
new SenderCatalog(Arrays.asList(
        new ConsoleEmailSender(),
        new ConsoleEmailSender()));
```

Both candidates declare `channel() == EMAIL`. The catalog constructor **immediately throws `IllegalStateException`**, instead of arbitrarily picking the first or last registered sender. If only email exists while `config.selectedChannel == SMS`, `require(SMS)` also **reports a missing mapping**; it does not automatically fall back to email.

Key points:

- **Duplicate channel:** an error in **the candidate set for a selection**, not a Java compilation error.
- **Missing channel:** only an error for a channel **actually needed**. A fixed-EMAIL app can intentionally omit creating SMS; an app supporting both per request must verify all supported channels are present.
- **Catalog only knows two channels:** it does not let the service arbitrarily call `resolve(OrderRepository.class)` or fetch beans by name. It is a **typed lookup with a narrow capability scope**.
- **Startup selection:** `NotificationService` receives the chosen instance and does not hold `AppConfig` or the catalog to re-read on every `notify(...)`.

In a real system, one provider may support **multiple channels** or one channel may have **multiple providers** for primary/fallback. In that case, you can place the mapping in the composition root as a `Map<NotificationChannel, MessageSender>` or a dedicated provider selection policy, rather than forcing every adapter to have a single `channel()` method. What must be preserved is a **clear contract and ambiguity detection**.

## 6. When the Same Consumer Must Select Per Request

The `NotificationService` above is used when **startup config selects a fixed sender**. If each request has its own channel, make the runtime data explicit:

```java
// Snippet extending independently of Main.main, using classes from section 5.
final class PerRequestNotifier {
    private final SenderCatalog senders;

    PerRequestNotifier(SenderCatalog senders) {
        this.senders = java.util.Objects.requireNonNull(senders, "senders");
    }

    String notify(NotificationChannel channel, DeliveryRequest request) {
        MessageSender sender = senders.require(channel);
        return sender.send(request);
    }
}
```

Here `PerRequestNotifier` knows nothing about `ConsoleEmailSender`, `ConsoleSmsSender`, bean names, or a container. It only knows `NotificationChannel` and a catalog with **limited capabilities**. If the channel must be determined by rules (e.g., whether the customer consented to SMS), extract that logic into a `ChannelPolicy` with a clear contract:

```java
// Policy API illustration; no concrete business implementation included.
interface ChannelPolicy {
    NotificationChannel choose(NotificationIntent intent);
}
```

In this sketch, `NotificationIntent` represents business data and is not yet defined. **The policy decides the channel**, while the catalog **returns the implementation for that channel**; bean names must not be turned into business decisions. If runtime disallows SMS in a market, that may be a policy condition or declared availability; a missing bean should not become a silent way to re-select a delivery method.

## 7. Tools in a DI Container: When to Choose Which?

DI frameworks use different names, but common solution groups include:

| Mechanism | When Appropriate | Risk If Overused |
| --- | --- | --- |
| **Select bean at composition root** | One fixed instance per consumer, explicit config | Wiring many branches requires testing config combinations. |
| **Qualifier / named binding** | Same interface has multiple implementations, injection point must specify one | Consumers or config may depend on technical names/keys; registrations must stay synchronized. |
| **Primary/default** | One default implementation is genuinely right for most consumers | Masks ambiguity if a new implementation is added without reviewing exception points. |
| **Profile/conditional registration** | Register only one adapter suited to the environment | Two conditions active together or neither active can still cause errors. |
| **List of multiple beans** | Need **all** implementations as a pipeline/aggregator | Does not mean "container will automatically know which is best"; ordering and errors must be defined. |
| **Catalog/typed factory** | Select by runtime data with an explicit domain key | Must detect duplicate/missing keys; avoid growing into a general locator. |
| **Provider/lazy access** | Resolve at a different time or scope | Does not automatically resolve *implementation selection* ambiguity. |

### Spring Conceptual Example: Explicit Qualifier

In Spring, one deliberate registration approach is creating two named beans and specifying which bean to inject. The snippet below **illustrates registration**, requires Spring Context on the classpath inside a suitable Spring project, and cannot run via `javac Main.java` alone.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SenderConfiguration {
    @Bean("emailSender")
    MessageSender emailSender() {
        return new ConsoleEmailSender();
    }

    @Bean("smsSender")
    MessageSender smsSender() {
        return new ConsoleSmsSender();
    }

    @Bean
    NotificationService notificationService(
            @Qualifier("emailSender") MessageSender selected) {
        return new NotificationService(selected);
    }
}
```

In the example:

- `@Bean` gives the container two `MessageSender` beans.
- `@Qualifier("emailSender")` clarifies that **this injection point needs the email bean**, rather than making the container guess.
- `NotificationService` still knows only the interface; the qualifier resides in the configuration layer.
- `new ConsoleEmailSender()` inside a `@Bean` method **does not violate DI**, because the method registers the returned object with the container.

If you write a `MessageSender` injection point **without a distinguishing mechanism** when two beans both match, Spring typically reports an error like **`NoUniqueBeanDefinitionException`** or an equivalent cause in a bean creation failure. Exact messages and resolution rules depend on the version and configuration, so read **the listed bean names and the injection point** in the stack trace rather than just the final error line.

### `@Primary` Is Not a Business Rule

Spring provides a mechanism to mark one bean as **default priority** across many by-type resolutions. It is convenient when one implementation is truly the default for most consumers. However, if one consumer needs SMS while another needs email, marking email as primary **does not explain** why the SMS consumer needs an exception. At special injection points, an explicit qualifier or specific root configuration is usually easier to verify.

With **profiles or conditional beans**, verify the **configuration actually activated**. Just because two classes are annotated with different conditions does not guarantee they are mutually exclusive: both conditions might be true, or both false. When uncertain, a startup check for each important profile is more valuable than guessing from annotations.

### `List<MessageSender>` Is Not an Automatic Solution for Single-Bean Injection

A container can supply a **collection of multiple implementations** if that is what the consumer wants. But if the service only needs **one** sender, changing the field from `MessageSender` to `List<MessageSender>` and calling `get(0)` simply pushes the ambiguity to runtime. If using a collection to build a catalog, you need a **meaningful key**, duplicate-key handling rules, and checks for required channels.

## 8. Testing Selection and Configuration with Fakes in Plain Java

You do not need a DI container to verify the core rules of this lesson:

1. EMAIL configuration must inject **the exact EMAIL fake sender**, without calling SMS.
2. SMS configuration must inject the right SMS fake.
3. Two senders both claiming EMAIL must be caught **before sending**.
4. Config requesting SMS when the catalog lacks SMS must fail **without silent fallback**.
5. Invalid channel names or missing arguments must be rejected immediately when parsing config.
6. Selecting a channel at startup does not make the consumer dynamically look up/switch implementations during send.

Save the following in **`SelectionDiagnosticsCheck.java`** next to `Main.java`:

```java
import java.util.Arrays;
import java.util.Collections;

public class SelectionDiagnosticsCheck {
    static final class FakeSender implements MessageSender {
        private final NotificationChannel supportedChannel;
        int sends;
        DeliveryRequest lastRequest;

        FakeSender(NotificationChannel supportedChannel) {
            this.supportedChannel = supportedChannel;
        }

        @Override
        public NotificationChannel channel() {
            return supportedChannel;
        }

        @Override
        public String send(DeliveryRequest request) {
            sends++;
            lastRequest = request;
            return supportedChannel.name() + "-FAKE";
        }
    }

    static void assertThrows(Runnable action, String expectedFragment) {
        try {
            action.run();
            throw new AssertionError("Lẽ ra phải từ chối cấu hình");
        } catch (IllegalArgumentException | IllegalStateException expected) {
            if (expected.getMessage() == null
                    || !expected.getMessage().contains(expectedFragment)) {
                throw new AssertionError("Sai nguyên nhân lỗi: " + expected);
            }
        }
    }

    public static void main(String[] args) {
        FakeSender email = new FakeSender(NotificationChannel.EMAIL);
        FakeSender sms = new FakeSender(NotificationChannel.SMS);
        SenderCatalog catalog = new SenderCatalog(Arrays.asList(email, sms));

        // 1. Inject EMAIL rõ ràng và quan sát đúng fake.
        AppConfig configEmail = AppConfig.parse(
                new String[] { "--channel=email" });
        NotificationService emailService =
                new NotificationService(catalog.require(configEmail.selectedChannel));
        String emailResult = emailService.notify(
                new DeliveryRequest("a@example.com", "test email"));
        if (!"EMAIL-FAKE".equals(emailResult)
                || email.sends != 1 || sms.sends != 0
                || !"a@example.com".equals(email.lastRequest.recipient)) {
            throw new AssertionError("Inject nhầm sender EMAIL");
        }

        // 2. Inject SMS rõ ràng mà không thay mã NotificationService.
        AppConfig configSms = AppConfig.parse(
                new String[] { "--channel=sms" });
        NotificationService smsService =
                new NotificationService(catalog.require(configSms.selectedChannel));
        String smsResult = smsService.notify(
                new DeliveryRequest("0900000000", "test sms"));
        if (!"SMS-FAKE".equals(smsResult)
                || sms.sends != 1 || email.sends != 1) {
            throw new AssertionError("Inject nhầm sender SMS");
        }

        // 3. Hai candidate cùng công bố EMAIL -> lỗi trùng mapping.
        assertThrows(() -> new SenderCatalog(Arrays.asList(
                new FakeSender(NotificationChannel.EMAIL),
                new FakeSender(NotificationChannel.EMAIL))), "Trùng sender");

        // 4. Catalog chỉ có EMAIL, yêu cầu SMS -> lỗi thiếu mapping.
        SenderCatalog emailOnly = new SenderCatalog(
                Collections.singletonList(
                        new FakeSender(NotificationChannel.EMAIL)));
        assertThrows(() -> emailOnly.require(NotificationChannel.SMS),
                "Chưa cấu hình sender");

        // 5. Config không có default ngầm khi đầu vào sai.
        assertThrows(() -> AppConfig.parse(new String[] {}),
                "Dùng --channel");
        assertThrows(() -> AppConfig.parse(
                new String[] { "--channel=push" }), "không được hỗ trợ");

        // 6. Service đã inject EMAIL tiếp tục dùng EMAIL.
        // Đổi biến config của caller không làm field sender tự thay.
        emailService.notify(new DeliveryRequest("b@example.com", "again"));
        if (email.sends != 2 || sms.sends != 1) {
            throw new AssertionError("Dependency đã inject bị đổi ngoài ý muốn");
        }

        System.out.println("PASS: phân giải rõ, bắt trùng/thiếu và config sai");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java SelectionDiagnosticsCheck.java
java SelectionDiagnosticsCheck
```

This test verifies **provider selection behavior and configuration validation** in plain Java. It **does not prove** that real bean registrations/qualifiers in Spring or another framework are accurate. When using a framework, add **integration tests that boot the context under relevant profiles/configurations** and verify which bean is actually injected.

## 9. Scope and Lifecycle When Multiple Implementations Exist

Fixing a "multiple beans" error by picking the right name only resolves **the right dependency type**, which is not enough to guarantee **the right lifecycle**.

| Case | What to Verify |
| --- | --- |
| Email adapter has a shared SMTP client | Is the client thread-safe for concurrent use? Who closes it on app shutdown? |
| SMS adapter opens a connection/session per send | Is there a factory supplying per-operation sessions and closing at final use? |
| Singleton `NotificationService` holds a once-injected `MessageSender` | Even if the implementation has prototype scope in the container, the service may keep **the same instance it received**. |
| Collection of multiple beans | What scope does each bean have? Is the list built at startup or resolved dynamically? |
| Provider/lazy reference | When is it resolved, under what request scope, and does it actually help choose the right implementation? |
| Asynchronous adapter | Does `send(...)` mean "accepted" or "delivered"? Until what milestone must resources stay open? |

A common mistake is adding `@Primary` to make the context boot and then overlooking that a client is shared across threads. **Choosing the right bean and managing the right instance are two distinct steps.** Constructor injection does not automatically ensure thread safety, and the container does not automatically know when a resource is last used during async work.

If one request needs a different sender than the previous request, distinguish **re-selecting an implementation** from **re-creating an instance**: the same `EmailSender` can serve multiple email requests; switching channels between EMAIL/SMS does not automatically require recreating the entire client.

## 10. Fixes That Merely Mask Ambiguity

### 10.1. Taking the First Element

```java
// Anti-pattern if multiple senders exist and one business choice is needed:
MessageSender selected = senders.get(0);
```

If collection order has no explicit business contract, taking the first element is an **implicit rule**. Even if a framework supports ordering, sequence numbers should only be used when **precedence is explicitly defined**, such as an ordered processing pipeline; they should not be used to pretend to solve choosing between email and SMS.

### 10.2. Marking Primary Arbitrarily

A default bean may resolve one by-type injection point while causing other consumers needing another choice to **receive the wrong bean silently without error**. Only use primary when there is a **documented true default** and tests for exception points.

### 10.3. Passing the DI Container into the Consumer

```java
// Service Locator anti-pattern; Container is a hypothetical API.
class WrongNotificationService {
    private final Container container;

    WrongNotificationService(Container container) {
        this.container = container;
    }

    void notify(DeliveryRequest request) {
        MessageSender sender =
                container.resolve(MessageSender.class, "email");
        sender.send(request);
    }
}
```

This is not standalone Java code because `Container` is undefined. The service no longer exposes a `MessageSender` dependency or a domain-typed catalog; it depends on the resolution mechanism and hardcodes the `"email"` key in business logic. Resolve once at the composition root, or inject a narrowly scoped factory/catalog when per-request selection is needed.

### 10.4. Using `null` or No-Op to Dodge Missing Bean Errors

A **truly optional** feature may have a valid no-op implementation, but you should not create `NoOpPaymentGateway` just to stop the context from complaining about a missing payment gateway. Mandatory features missing a dependency must **fail fast** or be handled by a contract-defined rejection state, never silently pretending to succeed.

### 10.5. Enabling Multiple Profiles Without Testing Combinations

A configuration may work in isolation yet fail when multiple profiles are active together. List permitted configurations, verify which registrations are active, and test important combinations. Do not assume two different profile names are inherently **mutually exclusive**.

### 10.6. Creating a General Catalog to Resolve Every Interface

```java
// Anti-pattern if business services use it to look up arbitrary beans:
// <T> T resolve(Class<T> type, String name)
```

A `NotificationChannel → MessageSender` catalog has a clear functional scope; a registry resolving **every** dependency risks becoming a Service Locator with hidden dependencies, delayed error messages, and opaque scopes.

## 11. Diagnostic and Testing Checklist at the Composition Root

When fixing DI ambiguity errors, check in order:

1. **Does the injection point need one object or a set of objects?** If it needs one, do not switch to a list and grab the first element just to avoid the error.
2. **Which candidates match together?** Record the bean/registration name, interface, qualifier, conditions, and scope of each candidate.
3. **What does the selection criterion mean?** Environment, specific consumer, business channel, runtime policy, or fallback?
4. **When is the decision made?** At startup, when a request arrives, or when an error occurs?
5. **What happens on a missing mapping?** Fail-fast or optional feature? If fallback, is there business consent/contract?
6. **Are duplicate mappings detected?** For instance, two senders registered for the same channel must not silently overwrite each other.
7. **Was the actual chosen implementation verified?** Do not stop at seeing the context boot successfully.
8. **Is policy separated from bean selection?** Policy returns a business value; the composition root/catalog maps it to an implementation.
9. **Are scope and ownership clear?** Who creates, shares, and closes clients/sessions, especially under concurrent requests?
10. **Are plain Java tests and framework tests separate?** Unit tests observe logic/catalog behavior; integration tests verify real registrations/qualifiers/profiles.

### Applied Exercise

A payment application has a `PaymentProcessor` interface with three implementations:

- `CardProcessor` processes cards.
- `BankTransferProcessor` processes bank transfers.
- `FakeCardProcessor` serves test environments.

A `CheckoutService` needs to process transactions based on the **method selected by the customer**, while the production/test environment decides the **concrete implementation for CARD**.

Answer the following:

1. If the container sees three `PaymentProcessor` beans and the constructor only accepts `PaymentProcessor`, what question is missing in the design?
2. If the customer can choose CARD or BANK_TRANSFER per request, why is a fixed qualifier on `CheckoutService` not enough?
3. If production chooses `CardProcessor` while test chooses `FakeCardProcessor`, where should this mapping be decided?
4. If both `CardProcessor` and `FakeCardProcessor` are registered for the CARD key in the same configuration, what should happen?
5. If CARD fails, may the system automatically switch to bank transfer on the customer's behalf?
6. Which scenarios should be tested to ensure both the **selection rule** and the **actual provided bean** are right?

**Hints:** (1) Missing criteria to choose a specific processor at the injection point, or the right design should accept a catalog when selecting per request. (2) The decision varies with runtime data; a startup qualifier does not switch per request. (3) Composition root / environment-specific DI configuration, not transaction processing code. (4) Report a duplicate configuration error or apply a **predefined and explicitly tested** precedence policy, never pick randomly. (5) Not by default; payment method reflects customer consent/commitment, and fallback requires separate policy and error handling. (6) Unit tests for policy/catalog with fakes, profile-based integration tests to confirm the right processor, plus scope checks and missing/duplicate mapping error tests.

**Conclusion:** when multiple implementations match, the central question is not "how do I make the container stop complaining" but **"which candidate must be chosen, by what criteria, at what time, and who is responsible?"** Constructor injection lets the consumer express the needed contract; the composition root and DI configuration choose the right instance, while narrow catalogs/factories support runtime contextual selection when needed. **Explicit selection, early missing/duplicate detection, and testing the actual provider** make the object graph clearer and safer than relying on implicit defaults.
