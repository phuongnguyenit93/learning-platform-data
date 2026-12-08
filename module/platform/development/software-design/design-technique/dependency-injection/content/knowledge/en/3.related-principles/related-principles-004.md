# Separating Business Responsibility from Instantiation Responsibility

## 1. Why separate these two responsibilities?

In software design, a class may **need to use** a database, an email service, the system clock, or an external API without **deciding itself** how to create and configure those dependencies. This is one of the key boundaries of **Dependency Injection (DI)** and **Inversion of Control (IoC)**.

Consider a feature that reminds customers to renew a service plan. The business rule is: *only send a reminder when the plan has 0 to 3 days remaining before expiration*. To carry this out, the application needs to know the current date and needs a means to send the reminder.

Three distinct questions emerge:

1. **When should a reminder be sent?** This is a business decision: calculate days remaining and apply the 0–3 day rule.
2. **By what channel is it sent and where does the time come from?** This is an implementation decision: email, SMS, or console; a real clock or a fixed clock for testing.
3. **Who creates those objects and connects them?** This is a wiring decision: the application startup site chooses implementations, supplies configuration, and passes dependencies to the service.

If all three decisions live in one class, every change to the delivery channel, environment configuration, or reminder rule can lead to editing the same place. As a result, business code becomes tied to operational details and difficult to test independently.

**Separating business responsibility from instantiation responsibility** means the business class expresses *what it needs to do and what capabilities it requires*, while wiring code decides *which objects provide those capabilities and how they are created*.

## 2. Identifying the right responsibility boundaries

| Responsibility | Question to answer | Typical location | Example in the renewal reminder feature |
| --- | --- | --- | --- |
| **Business rules (policy)** | When should it execute? What data is valid? | Domain service or appropriate application service | Remind only when 0–3 days remain |
| **Use case orchestration** | In what order do business steps occur? | Application service | Check condition, then call the sending mechanism |
| **Mechanism / infrastructure** | Through which channel to send, which system to connect to? | Adapter, repository, or gateway | Send via email, SMS, console |
| **Creation and wiring (construction/wiring)** | Which implementation to use? What config? How many objects to create? | Composition root, application config code | Create `ConsoleReminderSender`, select `Clock` by timezone |
| **Lifecycle management** | Who owns, shares, and releases resources? | Component that creates or manages resources | Reuse email client, close when application shuts down |

Boundaries do not have to map to five separate Java classes. A small use case might only need one service, one interface, one adapter, and one `main`. What matters is that **decisions to swap infrastructure are not buried inside the business algorithm**.

### Changes with different drivers

- If the business policy changes from reminding **3 days** before expiration to **5 days**, the code enforcing the reminder policy needs to change.
- If switching from console output to sending email, the `ReminderSender` implementation and wiring configuration need to change.
- If testing on a fixed date is needed, the test supplies a fixed `Clock` without modifying the reminder logic.
- If deploying the application to another environment, server addresses, tokens, or certificates should be supplied through configuration at the startup boundary, not hardcoded inside the business service.

This is also a practical way to think about **Separation of Concerns**: decisions driven by different reasons for change are placed at appropriate boundaries.

## 3. Before separation: the service creates dependencies itself

The following example is only a **snippet illustrating the problem**; `SmtpReminderSender` is assumed to be an existing email-sending adapter in the system:

```java
final class RenewalReminderService {
    private final SmtpReminderSender sender =
            new SmtpReminderSender(System.getenv("SMTP_HOST"));

    boolean remindIfDue(String accountId, LocalDate expiresOn) {
        long daysLeft = ChronoUnit.DAYS.between(LocalDate.now(), expiresOn);
        if (daysLeft < 0 || daysLeft > 3) {
            return false;
        }

        sender.send(accountId, "Your service plan is about to expire");
        return true;
    }
}
```

This code mixes multiple responsibilities:

- `daysLeft` and the `0..3` condition are **business rules**.
- `new SmtpReminderSender(...)` is **infrastructure instantiation and implementation selection**.
- `System.getenv("SMTP_HOST")` is **reading operational configuration**.
- `LocalDate.now()` directly fetches the date from the **runtime environment**; in tests it is very hard to control time deliberately.

The consequence is not merely difficulty replacing email with SMS. Simply missing an environment variable on the machine or having an unavailable SMTP server can interfere with instantiating the service or testing the reminder condition. When reading `RenewalReminderService`, a reader also has to understand SMTP details, even though those details do not explain the reminder rule.

A hasty fix is to create a `createSender()` method inside the service and call it. However, the service still owns the decision to choose and create the adapter; we have only moved the code's location. To truly separate responsibilities, **the point of dependency creation must sit outside the object that uses it**.

## 4. After separation: constructor injection and composition root

We pass two dependencies through the constructor:

- `ReminderSender`: a contract describing the action of sending a reminder. The service knows nothing about email, SMS, or console.
- `Clock`: a swappable source of time. Java already provides this abstraction in `java.time`, so there is no need to invent a custom clock interface just for testing.

In this example, `RenewalReminderService` retains the responsibility of expressing rules and orchestrating the use case. The startup point decides implementations and wiring.

### Complete example in plain Java

Save the following code to `ReminderApplication.java` (JDK 11 or later):

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

// Capability needed by the business logic, containing no SMTP/SMS details.
interface ReminderSender {
    void send(String accountId, String message);
}

// One concrete implementation: prints to the console.
final class ConsoleReminderSender implements ReminderSender {
    @Override
    public void send(String accountId, String message) {
        System.out.println("[" + accountId + "] " + message);
    }
}

// Reminder policy and orchestration of the send call.
final class RenewalReminderService {
    private final Clock clock;
    private final ReminderSender sender;

    RenewalReminderService(Clock clock, ReminderSender sender) {
        this.clock = Objects.requireNonNull(clock, "clock");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    boolean remindIfDue(String accountId, LocalDate expiresOn) {
        if (accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException("Invalid accountId");
        }
        Objects.requireNonNull(expiresOn, "expiresOn");

        LocalDate today = LocalDate.now(clock);
        long daysLeft = ChronoUnit.DAYS.between(today, expiresOn);

        if (daysLeft < 0 || daysLeft > 3) {
            return false;
        }

        sender.send(accountId, "Your plan expires on " + expiresOn);
        return true;
    }
}

public final class ReminderApplication {
    public static void main(String[] args) {
        // Composition root: decides configuration, creates, and wires objects.
        Clock clock = Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
        ReminderSender sender = new ConsoleReminderSender();
        RenewalReminderService service = new RenewalReminderService(clock, sender);

        service.remindIfDue("khach-001", LocalDate.now(clock).plusDays(2));
    }
}
```

Run using the JDK, without frameworks or a DI container:

```bash
javac ReminderApplication.java
java ReminderApplication
```

The program will print one reminder for `khach-001`, with an expiration date equal to the execution date plus two days. **Only `main` uses `new ConsoleReminderSender()`**; the service only receives an object adhering to the `ReminderSender` contract.

### Wiring a small object graph

```mermaid
flowchart TB
    Root["ReminderApplication.main()\nComposition root"]
    Clock["Clock: time source"]
    Adapter["ConsoleReminderSender: adapter"]
    Service["RenewalReminderService: use case"]
    Root -->|creates or selects| Clock
    Root -->|creates| Adapter
    Root -->|passes via constructor| Service
    Service -.->|uses| Clock
    Service -.->|calls via ReminderSender| Adapter
```

This wiring point is called the **composition root**: a location near application startup responsible for constructing the required objects and passing them to where they are used. When an application uses Spring or another DI container, the container can automate the wiring step; the principle of responsibility separation remains the same.

If we want to send real emails, we write another adapter adhering to `ReminderSender` and change the configuration in the composition root:

```java
// Illustrating swapping adapters: EmailReminderSender and mailClient
// are infrastructure components implemented by the application.
ReminderSender sender = new EmailReminderSender(mailClient);
RenewalReminderService service = new RenewalReminderService(clock, sender);
```

There is no need to modify the `daysLeft` calculation or conditional statement in `RenewalReminderService`. The code above is a replacement snippet, not part of the complete runnable example above.

## 5. Testing business logic without instantiating real infrastructure

To test the **0–3 day** rule, we do not need to send emails, configure SMTP, or wait for the computer's clock to reach a specific date. We supply:

1. A `Clock.fixed(...)` so today's date is predetermined.
2. A `RecordingSender` that records call counts instead of a real adapter.

Create `RenewalReminderServiceTest.java` in the same directory as `ReminderApplication.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public final class RenewalReminderServiceTest {
    static final class RecordingSender implements ReminderSender {
        int count;
        String lastAccountId;
        String lastMessage;

        @Override
        public void send(String accountId, String message) {
            count++;
            lastAccountId = accountId;
            lastMessage = message;
        }
    }

    static void assertTrue(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-11-18T00:00:00Z"), zone);
        // 07:00 on 2026-11-18 in Vietnam.
        LocalDate today = LocalDate.now(fixedClock);

        RecordingSender sender = new RecordingSender();
        RenewalReminderService service =
                new RenewalReminderService(fixedClock, sender);

        boolean sent = service.remindIfDue("khach-001", today.plusDays(2));
        assertTrue(sent, "2 days remaining must send reminder");
        assertTrue(sender.count == 1, "Must send exactly once");
        assertTrue("khach-001".equals(sender.lastAccountId), "Wrong account");
        assertTrue(sender.lastMessage.contains("2026"), "Missing expiration date");

        boolean tooEarly = service.remindIfDue("khach-002", today.plusDays(7));
        assertTrue(!tooEarly, "7 days remaining must not remind yet");
        assertTrue(sender.count == 1, "Must not trigger another send");

        boolean expired = service.remindIfDue("khach-003", today.minusDays(1));
        assertTrue(!expired, "Expired plan does not fall under this rule");
        assertTrue(sender.count == 1, "Must not send reminder for expired plan");

        boolean lastDay = service.remindIfDue("khach-004", today);
        assertTrue(lastDay, "Expiration day must still remind");
        assertTrue(sender.count == 2, "Must have two valid sends");

        System.out.println("All tests passed.");
    }
}
```

Run:

```bash
javac ReminderApplication.java RenewalReminderServiceTest.java
java RenewalReminderServiceTest
```

Expected output: `All tests passed.` The test verifies the rule at **key boundaries**: two days left, seven days left, expired, and on the expiration day itself. It also asserts the send count to catch unintended side effects.

This illustrates the design benefit: to verify *when to send*, we do not need to instantiate *how to actually send*. If the email adapter later breaks or changes providers, the business test remains independent. However, the email adapter still needs its own tests to verify configuration and actual communication.

## 6. Relationship to SRP, DIP, DI, and IoC

Related principles reinforce one another but are not synonymous:

| Concept | Focus | Relation to separating instantiation |
| --- | --- | --- |
| **Single Responsibility Principle (SRP)** | A module should focus on responsibility toward one group of actors or one cohesive reason to change | Reminder rules and choosing/configuring SMTP change for different reasons, justifying separation |
| **Separation of Concerns** | Separate concerns so readers and maintainers can focus on the relevant problem | Distinguish policy, orchestration, delivery mechanism, and wiring site |
| **Dependency Inversion Principle (DIP)** | High-level business code and low-level details both depend on appropriate abstractions | The service accepts `ReminderSender`; concrete adapters implement this contract |
| **Dependency Injection (DI)** | Dependencies are supplied from outside to the using object | `Clock` and `ReminderSender` are passed via constructor |
| **Inversion of Control (IoC)** | Shift control or decision authority away from a component | The service does not choose the adapter or clock source itself; the wiring site decides |

**DI does not automatically guarantee SRP or DIP.** A service can receive 12 dependencies via constructor and still carry too many use cases. A service directly injected with `SmtpReminderSender` still uses DI, yet remains tied to SMTP details. Design quality lies in *responsibility and dependency boundaries*, not merely replacing `new` with constructor parameters.

**No interface is needed for every dependency.** `Clock` is an abstraction already provided by the JDK; immutable value classes like `LocalDate` do not need custom interfaces. Creating an interface is useful when it expresses a business contract or a genuine substitution seam, not just to satisfy a structural template.

## 7. `new` still has its place: distinguishing creating values from creating services

A common misunderstanding is "using DI means never using `new` anywhere." What should be avoided is **letting business logic decide the infrastructure services it depends on**. Creating value objects, local collections, or internal objects that do not alter architectural boundaries remains completely normal.

For example:

```java
// Usually reasonable in business code: creating a new value.
LocalDate renewalDate = expiresOn.plusMonths(1);

// Also reasonable: local object used for computation.
List<String> warnings = new ArrayList<>();
```

Conversely, if a service calls `new SmtpClient(host, token)` or `new JdbcRepository(url)` itself, it must additionally know where to read configuration, how to handle connection errors, and resource lifecycles. Those decisions should normally live outside the service.

Some cases require creating **a new object per processing call**. In those cases, pre-injecting one fixed instance is not always necessary. A factory or creation capability with a clear contract can be injected instead:

```java
interface ReportWriterFactory {
    ReportWriter create(ReportFormat format);
}

// The service depends on the ability to create a writer;
// the composition root provides the factory implementation.
```

This is a design-guiding snippet; `ReportWriter` and `ReportFormat` are assumed to be application types. A factory is needed when *the object creation decision genuinely varies per request*, such as output file format or a processing session's scope. If there is only a single stable required dependency, direct constructor injection is usually simpler.

**Factory differs from Service Locator:** a factory explicitly represents the capability to create a specific needed object type; a Service Locator like `container.get(...)` scattered across services hides dependencies and pulls wiring mechanisms into business code.

## 8. Managing scope and lifecycle when separating instantiation

Separating instantiation also forces us to answer **who owns an object**, **how long it is shared**, and **when it is released**. These design decisions exist even without a container.

| Usage pattern | Manual creation approach | What to verify |
| --- | --- | --- |
| **Shared across the entire application** | Composition root creates one instance and passes it to multiple services | Does it hold mutable state? Is it safe when accessed concurrently by multiple threads? |
| **Per request or task** | Created within request/task scope, passed to relevant components, ended when processing finishes | Does a long-lived object accidentally retain a reference to an expired resource? |
| **Per use** | A factory creates a new instance when needed | Is creation cost high? Who closes the resource after use? |

`Clock` and `ConsoleReminderSender` in the simple example can be shared. A real SMTP client may have connections, pools, and its own cleanup mechanism; the component owning its lifecycle must ensure the resource is closed per that client's contract. `RenewalReminderService` should not close a sender shared by multiple services.

Another risk is accidentally keeping *per-request* state inside a shared service. For example, if `RenewalReminderService` has a `currentAccountId` field assigned on each call, two concurrent requests could overwrite each other. A stateless design like the example—passing `accountId` as a method parameter—typically prevents this class of bug.

A DI container can help instantiate objects by scope and run lifecycle hooks, yet **it cannot replace decisions about who may share what, who owns resources, and which objects hold state**.

## 9. Signs that responsibilities are not yet cleanly separated

| Code smell | Why revisit it | Common remedy |
| --- | --- | --- |
| Service reads `System.getenv`, YAML, or API keys to configure adapters itself | Business code is affected by deployment environment | Read config at startup and pass required objects or config values |
| Service calls `new HttpClient`, `new Repository`, or opens connections itself on every call | Business rules are coupled to infrastructure mechanics, cost, and lifecycle | Supply gateway/repository/client via constructor; manage resources in the owner |
| Use-case tests require real SMTP, database, or live API calls | Hard to isolate rules and control failure cases | Inject test doubles and write separate integration tests for adapters |
| Service calls `LocalDate.now()`/`Instant.now()` in multiple places within time-dependent rules | Time-boundary tests are unstable and can drift within the same execution | Inject `Clock` and obtain timestamps consistently |
| Constructor has too many unrelated dependencies | One class may be carrying multiple responsibilities | Review use cases and split modules according to actual drivers of change |
| Service receives the container directly and calls `getBean`/`resolve` itself | Dependency graph is hard to see from the class API | Keep the container at the composition root and inject explicit dependencies |
| Dependencies form a cycle `A -> B -> A` | Responsibilities are intertwined, hard to wire and manage lifecycles | Re-examine dependency direction, extract shared parts, or redesign collaboration flow |

Separating instantiation **does not mean** the business service cannot orchestrate calls. `RenewalReminderService` still decides **when** to call `sender.send(...)`; that is use-case behavior. What is moved outside is deciding **which `sender` to use, how to create it, and how long it lives**.

At the same time, separating responsibilities does not automatically solve problems like transactional consistency, duplicate notifications, or retry handling. A real reminder system still needs mechanisms to prevent duplicate sends, record delivery state, or retry appropriately; those components can be introduced via separate abstractions when the need arises.

## 10. Process for refactoring a class that creates its own dependencies

You can follow this sequence:

1. **Isolate business rules.** Identify conditions, invariants, and input data on which the business outcome depends.
2. **List services the class instantiates itself.** Flag `new` for network clients, repositories, senders, schedulers, or config-reading blocks; distinguish them from ordinary value object creation.
3. **Define minimal contracts.** Include only actions the service truly needs, such as `ReminderSender.send(...)`, rather than passing an entire mail system and all its APIs.
4. **Move required dependencies into the constructor.** Keep fields `final` where possible and check for `null` on receipt so the object is always valid.
5. **Move creation and wiring to the composition root.** Instantiate adapters, supply config, choose `Clock`, and pass them into the service.
6. **Write tests with controllable dependencies.** Test doubles record calls; `Clock.fixed` yields deterministic time; verify both cases with and without side effects.
7. **Review scope and ownership.** Decide which objects are shared, which are created per task, and who is responsible for closing resources.

After refactoring, test two hypothetical changes: **swapping console for email** and **changing the reminder rule from 3 to 5 days**. If swapping the adapter mainly affects the implementation class and wiring site, while changing the rule mainly affects use-case logic, the boundaries have become clearer.

## 11. Practice exercises

**Exercise 1 — Classify responsibilities.** Given an `OrderService` snippet that calculates discounts, calls `System.getenv("DB_URL")`, creates `JdbcOrderRepository`, and validates order data. Classify each operation as business rule, orchestration, or infrastructure initialization. Point out what may change when moving from development to production.

**Exercise 2 — Swap implementations.** Write `RecordingSender` and `EmailReminderSender` (you can simulate sending instead of making network calls). Swap one of them in `ReminderApplication.main()`. Keep `RenewalReminderService` unchanged and explain why it does not need editing.

**Exercise 3 — Time boundaries.** Use `Clock.fixed(...)` to precisely test 4 days left, 3 days left, 0 days left, and 1 day overdue. If the business wants to remind *only at 3 days before expiration*, where would you edit? Why?

**Exercise 4 — Lifecycle.** Suppose an `SmtpClient` is shared across multiple services and has a `close()` method. Determine where it is instantiated, where references are passed, who is allowed to close the client, and when to close it. What happens if each service closes the client itself right after its own call?

When evaluating a design yourself, ask three questions: **What does the business class decide? Which external capabilities does it need? Who chooses, creates, and owns the objects providing those capabilities?** Answering these three questions clearly in plain Java is the foundation for moving to a DI container while preserving design boundaries.
