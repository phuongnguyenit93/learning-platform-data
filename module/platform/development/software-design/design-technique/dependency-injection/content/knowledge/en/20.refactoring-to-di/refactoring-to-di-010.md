# Evaluating Refactoring via Readability, Replaceability, and Testability

A **refactoring to Dependency Injection (DI)** does not succeed merely because we added constructors, interfaces, or `@Inject` annotations. If after editing, readers still cannot tell what a service depends on, swapping adapters requires editing business logic directly, or every unit test still boots a framework and database, then **the design benefits have not been demonstrated**.

To evaluate a refactoring, observe concrete changes: **is the code easier to read, are dependencies genuinely replaceable, and can behavior be tested in plain Java?** At the same time, existing correct business behaviors must stay intact unless a separate functional change was requested.

This lesson belongs to the **Refactoring to DI** chapter of the **DEPENDENCY_INJECTION** module. We use **constructor injection**, a **composition root**, and **Inversion of Control (IoC)** to separate *using dependencies* from *creating/wiring dependencies*, examine scope and lifecycle decisions, and establish acceptance criteria before considering a DI container.

## 1. Refactoring goal: change structure without silently altering business logic

Suppose a booking confirmation service needs to:

- Capture the confirmation timestamp.
- Persist the confirmation.
- Send a notification request after saving succeeds.

In the legacy design, the service invokes `new` for a store class, a sender class, and calls `Instant.now()`. The service both executes business logic and decides which infrastructure to use.

When refactoring to DI, we expect:

1. The service explicitly declares **the capabilities it needs**, typically via constructor parameters.
2. The composition root selects implementations, builds the object graph, and passes instances into the service.
3. Swapping an adapter does not force edits to the booking confirmation algorithm.
4. Tests can supply fake/in-memory adapters and `Clock.fixed(...)` without a database or booting a container.
5. Inputs, outputs, effect ordering, and failure rules **still follow the agreed contract**.

In this context, refactoring **does not mean rewriting the architecture from scratch**. Prefer a small transition path, preserve observable behavior, and spin functional changes out into separate requests.

### 1.1. Do not measure by interface count

A flawed metric is: "we had 2 interfaces before and 12 interfaces after, so DI improved." Interfaces help only when they:

- Place a contract precisely where consumers need it.
- Clarify implementation or test-double replaceability.
- Keep storage/network/framework details out of business logic.

If every class gets a one-to-one interface with no real boundary or substitution need, file counts and indirection rise with zero benefit. **The goal is reducing harmful coupling, not maximizing abstraction layers.**

## 2. Three evaluation axes: readability, replaceability, testability

| Axis | Core question | Strong evidence | Warning signs |
| --- | --- | --- | --- |
| **Readability** | Can a newcomer trace required dependencies and where implementations are chosen? | Constructors list true capabilities, composition root centralizes wiring, contracts have meaningful names | Service calls `new` on infrastructure, reads config in multiple spots, or pulls dependencies via global registry |
| **Replaceability** | Can you swap adapters or test environments without editing business code? | The exact same service works with two externally supplied implementations/fakes | Requires editing `if`s, casts, concrete classes, or reflection inside the service |
| **Testability** | Can business rules be tested in plain Java with controlled time and failures? | `new Service(fake, fixedClock)`; happy and failure paths tested independently | Unit tests need databases, networks, framework contexts, `Thread.sleep`, or environment state |

The three axes are related yet **not identical**. A readable graph can still be hard to replace if consumers accept concrete classes. A mock-friendly interface-based service stays hard to understand if dependencies are secretly pulled from a service locator. A green unit-test suite does not prove the production composition root wired the right adapters.

### 2.1. Evaluate with concrete tasks, not gut feelings

Instead of asking vaguely "is the code cleaner?", perform three verification tasks:

1. **Read:** From the service constructor, name its direct dependencies, each dependency's purpose, and where each is created at bootstrap.
2. **Replace:** Swap the sender from an in-memory recorder to a console printer **at the wiring point only**, without editing the service.
3. **Test:** Verify "save before send" and "do not send if save fails" using fakes in a standalone Java program.

If any task gets stuck, record the specific blocker. That provides **actionable input** for the next refinement pass—far better than inventing an undefined "clean code" score.

## 3. Before refactoring: concrete dependencies hidden in business logic

The snippet below illustrates an **anti-pattern**, not a standalone compilable file (the adapters are not defined here):

```java
final class LegacyBookingService {
    void confirm(String bookingId) {
        // Service picks storage and notification itself.
        LegacyDbStore store = new LegacyDbStore();
        LegacyEmailClient email = new LegacyEmailClient();

        store.save(bookingId, java.time.Instant.now());
        email.sendConfirmed(bookingId);
    }
}
```

Multiple issues appear across the three axes:

- **Readability:** an empty constructor hides that the service needs DB and email; you must read the method body to spot dependencies.
- **Replaceability:** tests wanting in-memory storage or a fake sender must edit `confirm(...)`, add temporary hooks, or use heavy interception tricks.
- **Testability:** `Instant.now()` makes timestamps hard to reproduce; constructors may open DB or network connections as soon as tests run.
- **Lifecycle:** if every call opens a real client, you still must decide who closes connections, whether pooling applies, and when cleanup happens.
- **Wiring:** adapter-creation rules sit scattered inside business code instead of at the composition root.

Not every `new` is bad. Instantiating small **business values** like `new Confirmation(...)` inside a service can be completely reasonable. The problem is a service selecting **replaceable or scope-managed infrastructure dependencies**, not the `new` keyword itself.

## 4. After refactoring: consumer contracts and composition-root wiring

We separate two capabilities:

```java
interface ConfirmationStore {
    void save(Confirmation confirmation);
}

interface NotificationSender {
    void send(Confirmation confirmation);
}
```

`Confirmation` is application data. The service uses these two interfaces plus the JDK's `Clock`. The composition root creates implementations and injects them via constructor.

```mermaid
flowchart TB
    Root["Composition root"] --> Service["ConfirmationService"]
    Root --> Store["InMemoryConfirmationStore"]
    Root --> Sender["RecordingNotificationSender"]
    Root --> Clock["Clock"]
    Service -->|"ConfirmationStore"| Store
    Service -->|"NotificationSender"| Sender
    Service -->|"Clock"| Clock
    Alt["ConsoleNotificationSender"] -.->|"swapped at composition root"| Root
```

**IoC** appears because the service no longer controls dependency creation. **DI** is passing objects from outside into the constructor. Neither requires Spring or a container; for small graphs, `main()` is a valid composition root.

### 4.1. Self-contained Java 11 example

Save the code below into **`RefactorEvaluationExample.java`**. It needs no external libraries:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class RefactorEvaluationExample {
    private RefactorEvaluationExample() {}

    public interface ConfirmationStore {
        void save(Confirmation confirmation);
    }

    public interface NotificationSender {
        void send(Confirmation confirmation);
    }

    public static final class Confirmation {
        private final String bookingId;
        private final Instant confirmedAt;

        public Confirmation(String bookingId, Instant confirmedAt) {
            this.bookingId = Objects.requireNonNull(bookingId, "bookingId");
            this.confirmedAt =
                Objects.requireNonNull(confirmedAt, "confirmedAt");
        }

        public String bookingId() {
            return bookingId;
        }

        public Instant confirmedAt() {
            return confirmedAt;
        }
    }

    public static final class ConfirmationService {
        private final ConfirmationStore store;
        private final NotificationSender sender;
        private final Clock clock;

        public ConfirmationService(
                ConfirmationStore store,
                NotificationSender sender,
                Clock clock) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public Confirmation confirm(String bookingId) {
            if (bookingId == null || bookingId.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "bookingId must not be blank");
            }

            Confirmation confirmation =
                new Confirmation(bookingId, clock.instant());
            store.save(confirmation);
            sender.send(confirmation);
            return confirmation;
        }
    }

    public static final class InMemoryConfirmationStore
            implements ConfirmationStore {
        private final Map<String, Confirmation> byId = new HashMap<>();

        @Override
        public void save(Confirmation confirmation) {
            byId.put(confirmation.bookingId(), confirmation);
        }

        public Confirmation find(String bookingId) {
            return byId.get(bookingId);
        }
    }

    public static final class RecordingNotificationSender
            implements NotificationSender {
        private final List<String> sentIds = new ArrayList<>();

        @Override
        public void send(Confirmation confirmation) {
            sentIds.add(confirmation.bookingId());
        }

        public List<String> sentIds() {
            return List.copyOf(sentIds);
        }
    }

    public static final class ConsoleNotificationSender
            implements NotificationSender {
        @Override
        public void send(Confirmation confirmation) {
            System.out.println(
                "Notification requested for " + confirmation.bookingId());
        }
    }

    // Exposes only helpful entry points for demo inspection.
    public static final class DemoGraph {
        public final ConfirmationService service;
        public final InMemoryConfirmationStore store;

        private DemoGraph(
                ConfirmationService service,
                InMemoryConfirmationStore store) {
            this.service = service;
            this.store = store;
        }
    }

    // Small composition root: creates store, injects sender and clock.
    public static DemoGraph compose(
            NotificationSender sender, Clock clock) {
        Objects.requireNonNull(sender, "sender");
        Objects.requireNonNull(clock, "clock");
        InMemoryConfirmationStore store = new InMemoryConfirmationStore();
        ConfirmationService service =
            new ConfirmationService(store, sender, clock);
        return new DemoGraph(service, store);
    }

    public static void main(String[] args) {
        Clock fixed = Clock.fixed(
            Instant.parse("2026-01-10T10:15:30Z"), ZoneOffset.UTC);
        RecordingNotificationSender sender =
            new RecordingNotificationSender();
        DemoGraph graph = compose(sender, fixed);

        graph.service.confirm("BK-101");
        System.out.println("Stored at: "
            + graph.store.find("BK-101").confirmedAt());
        System.out.println("Sent: " + sender.sentIds());
    }
}
```

Compile and run:

```bash
javac RefactorEvaluationExample.java
java RefactorEvaluationExample
```

Expected output:

```text
Stored at: 2026-01-10T10:15:30Z
Sent: [BK-101]
```

### 4.2. Reading the post-refactoring architecture

Simply glancing at `ConfirmationService`'s constructor reveals three needs: persistence, notification, and time. There are no `memory`, `console`, server address, or framework decisions inside the service.

Inside `compose(...)`, we see the service receives **the exact store instance held by the graph for observation**, alongside caller-supplied sender and clock. Thus we can trace "who creates? who supplies? who uses?" without hunting across the codebase.

Instead of `RecordingNotificationSender`, the composition root can pass:

```java
RefactorEvaluationExample.DemoGraph graph =
    RefactorEvaluationExample.compose(
        new RefactorEvaluationExample.ConsoleNotificationSender(),
        java.time.Clock.systemUTC());
```

That is an **alternative wiring choice**, not a modification to `ConfirmationService`. Business code continues calling `NotificationSender.send(...)`. Swapping works smoothly because both adapters honor the same contract; real systems also need contract tests for critical guarantees like errors, idempotency, and delivery semantics if included in the interface.

### 4.3. Do not accidentally alter effect ordering

The refactored sample preserves **save first, send second**. If the store throws an exception, the sender is never called. If the sender fails after saving succeeds, the example does not automatically roll back persisted data. That is an **existing domain limitation of the illustrative synchronous design**, not something DI fixes automatically.

If the product needs durable consistency between persistence and notification, design transactions/outboxes, retries, and idempotency separately. Avoid burying such a behavioral change inside a commit described as "DI refactoring only."

## 5. Evaluating readability: clarifying the dependency graph and ownership

After refactoring, hand the code to someone uninvolved in the edit and ask them to answer:

1. Which required dependencies does `ConfirmationService` have?
2. Which adapters are selected at runtime in production? Where does that selection live?
3. Who creates `Clock`, and can it be swapped for a fixed clock in tests?
4. Do two distinct services share a store, pool, or sender? Is that clear at the composition root or buried in global state?
5. If a sender has `close()`, **who is its owner** and when does it close?

A good refactoring lets readers answer from **constructors, interface names, and the composition root**, without reading deep business methods to uncover self-created adapters.

### 5.1. Readability indicators

| Positive indicator | Indicator needing review |
| --- | --- |
| Constructor lists important, required dependencies | Empty constructor while code calls service locators or `System.getenv()` |
| Interfaces are named after capabilities the consumer needs | Interfaces hold dozens of methods unrelated to the consumer |
| Composition root centralizes adapter selection | `if/else` selection rules scattered across services |
| Infrastructure creation appears in bootstrap/factories | Business service directly invokes `new DbClient()` |
| Scope and ownership are traceable | Consumer calls `close()` on shared clients or retains short-lived dependencies |
| Missing dependency failures surface early in constructor/wiring | `null` propagates deep until runtime request execution fails |

You do not have to cram everything into **one gigantic `main()` method**. When graphs grow, the composition root can call small wiring functions/modules grouped by responsibility, provided creation and selection rules stay at the configuration boundary. Readability means **clear traceability**, not "all code in one file."

### 5.2. Do not confuse fewer classes with higher readability

A refactoring may add two interfaces and a bootstrap class—meaning **more files**—yet clarify connections and shrink what consumers must know. Conversely, creating an `ApplicationDependencies` holding 40 services and passing it to every consumer shrinks constructor parameter counts while obscuring real dependencies.

Never replace explicit constructor injection with a **disguised service locator** merely to shorten constructors.

## 6. Evaluating replaceability: swapping components without touching algorithms

Replaceability can be tested through **bounded change experiments**:

**Experiment A — swap sender.** The composition root passes `RecordingNotificationSender` instead of `ConsoleNotificationSender`. Without editing `ConfirmationService.confirm(...)`, the record still saves and the test sender observes the ID.

**Experiment B — swap store.** Pass a fake `ConfirmationStore` to record saved objects and call ordering without modifying the service. In a real app, an in-memory adapter swaps to JDBC when both fulfill the contract.

**Experiment C — swap time source.** Pass `Clock.fixed(...)`; all assertions become deterministic without changing how the service builds `Confirmation`.

| Component to swap | If DI design succeeds | Warning sign of failure |
| --- | --- | --- |
| Memory store ↔ database adapter | Update wiring and adapter config; business logic stays intact | Must edit SQL/`new` calls inside the service |
| Console sender ↔ email/test fake | Swap supplied implementation | Service knows concrete classes, casts, or switches on adapters |
| `Clock.systemUTC()` ↔ `Clock.fixed(...)` | Swap constructor dependency | Service calls `Instant.now()` in scattered places |
| Environment configuration | Parse/validate at bootstrap, supply typed values | Service reads files/env on every call |
| Client/pool scope | Adjust factory/composition root, re-test lifecycle | Service creates/closes clients inside every business flow |

**Important limitation:** two classes implementing the same interface are not automatically **behaviorally equivalent**. A fake store does not guarantee transactions, uniqueness, or durability; a real email adapter faces network failures and duplicate-delivery risks. Valid replacement requires checking **semantic contracts**, especially failure behavior, idempotency, and resource ownership.

### 6.1. When to pass a factory instead of an instance?

If a service needs **one stable sender**, injecting `NotificationSender` directly is usually enough. If each request needs its own connection/transaction, the composition root can supply a factory or provider with an explicit lifecycle contract.

Do not convert every `T` into `Supplier<T>` claiming "it's easier to replace." A `Supplier` only represents **a capability to fetch an object**; it guarantees neither fresh creation, sharing, nor cleanup. A factory earns its keep when the consumer genuinely controls **when to obtain or instantiate a dependency**.

## 7. Evaluating testability: plain Java, test doubles, and failure paths

Strong evidence of a good refactoring is **business tests that do not boot a framework**. Tests instantiate the real `ConfirmationService` and supply fake collaborators via interfaces. We verify data, effect ordering, error branches, and isolation across graphs.

Create **`RefactorEvaluationCheck.java`** in the same directory as section 4's example:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class RefactorEvaluationCheck {
    private static final Instant FIXED_INSTANT =
        Instant.parse("2026-01-10T10:15:30Z");
    private static final Clock FIXED_CLOCK =
        Clock.fixed(FIXED_INSTANT, ZoneOffset.UTC);

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void injectedGraphUsesExpectedCollaborators() {
        RefactorEvaluationExample.RecordingNotificationSender sender =
            new RefactorEvaluationExample.RecordingNotificationSender();
        RefactorEvaluationExample.DemoGraph graph =
            RefactorEvaluationExample.compose(sender, FIXED_CLOCK);

        RefactorEvaluationExample.Confirmation result =
            graph.service.confirm("BK-201");

        check(graph.store.find("BK-201") == result,
              "Service must use store from the composed graph");
        check(FIXED_INSTANT.equals(result.confirmedAt()),
              "Service must use injected clock");
        check(sender.sentIds().equals(List.of("BK-201")),
              "Service must use injected sender");
    }

    private static void senderCanBeReplacedWithoutEditingService() {
        List<String> observed = new ArrayList<>();
        RefactorEvaluationExample.ConfirmationStore store =
            confirmation -> {};
        RefactorEvaluationExample.NotificationSender replacement =
            confirmation -> observed.add("fake:" + confirmation.bookingId());
        RefactorEvaluationExample.ConfirmationService service =
            new RefactorEvaluationExample.ConfirmationService(
                store, replacement, FIXED_CLOCK);

        service.confirm("BK-202");
        check(observed.equals(List.of("fake:BK-202")),
              "Replacement sender should work with unchanged service");
    }

    private static void invalidInputHasNoSideEffects() {
        AtomicInteger calls = new AtomicInteger();
        RefactorEvaluationExample.ConfirmationService service =
            new RefactorEvaluationExample.ConfirmationService(
                confirmation -> calls.incrementAndGet(),
                confirmation -> calls.incrementAndGet(),
                FIXED_CLOCK);

        boolean rejected = false;
        try {
            service.confirm("  ");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected && calls.get() == 0,
              "Invalid input must not call store or sender");
    }

    private static void missingDependencyFailsImmediately() {
        boolean rejected = false;
        try {
            new RefactorEvaluationExample.ConfirmationService(
                null, confirmation -> {}, FIXED_CLOCK);
        } catch (NullPointerException expected) {
            rejected = "store".equals(expected.getMessage());
        }
        check(rejected, "Missing store must fail in constructor");
    }

    private static void saveMustPrecedeSend() {
        List<String> events = new ArrayList<>();
        RefactorEvaluationExample.ConfirmationStore store =
            confirmation -> events.add("save");
        RefactorEvaluationExample.NotificationSender sender =
            confirmation -> events.add("send");
        RefactorEvaluationExample.ConfirmationService service =
            new RefactorEvaluationExample.ConfirmationService(
                store, sender, FIXED_CLOCK);

        service.confirm("BK-203");
        check(events.equals(Arrays.asList("save", "send")),
              "Expected save before notification");
    }

    private static void saveFailurePreventsSend() {
        AtomicInteger sentCount = new AtomicInteger();
        RefactorEvaluationExample.ConfirmationStore failingStore =
            confirmation -> {
                throw new IllegalStateException("Storage unavailable");
            };
        RefactorEvaluationExample.ConfirmationService service =
            new RefactorEvaluationExample.ConfirmationService(
                failingStore,
                confirmation -> sentCount.incrementAndGet(),
                FIXED_CLOCK);

        boolean failed = false;
        try {
            service.confirm("BK-204");
        } catch (IllegalStateException expected) {
            failed = "Storage unavailable".equals(expected.getMessage());
        }
        check(failed && sentCount.get() == 0,
              "Storage failure must stop the notification");
    }

    private static void senderFailureRemainsObservable() {
        List<RefactorEvaluationExample.Confirmation> stored =
            new ArrayList<>();
        RefactorEvaluationExample.ConfirmationService service =
            new RefactorEvaluationExample.ConfirmationService(
                stored::add,
                confirmation -> {
                    throw new IllegalStateException("Sender unavailable");
                },
                FIXED_CLOCK);

        boolean failed = false;
        try {
            service.confirm("BK-205");
        } catch (IllegalStateException expected) {
            failed = "Sender unavailable".equals(expected.getMessage());
        }
        check(failed && stored.size() == 1,
              "Sender failure must be visible after a successful save");
    }

    private static void graphsHaveIndependentInMemoryState() {
        RefactorEvaluationExample.NotificationSender silent =
            confirmation -> {};
        RefactorEvaluationExample.DemoGraph first =
            RefactorEvaluationExample.compose(silent, FIXED_CLOCK);
        RefactorEvaluationExample.DemoGraph second =
            RefactorEvaluationExample.compose(silent, FIXED_CLOCK);

        first.service.confirm("BK-206");
        check(first.service != second.service,
              "Separate graphs should have separate service instances");
        check(first.store != second.store,
              "Separate graphs should have separate store instances");
        check(first.store.find("BK-206") != null,
              "First graph must store confirmation");
        check(second.store.find("BK-206") == null,
              "Second graph must not inherit in-memory state");
    }

    public static void main(String[] args) {
        injectedGraphUsesExpectedCollaborators();
        senderCanBeReplacedWithoutEditingService();
        invalidInputHasNoSideEffects();
        missingDependencyFailsImmediately();
        saveMustPrecedeSend();
        saveFailurePreventsSend();
        senderFailureRemainsObservable();
        graphsHaveIndependentInMemoryState();
        System.out.println("PASS: 8 refactor-to-DI checks");
    }
}
```

Compile and run independently of any container:

```bash
javac RefactorEvaluationExample.java RefactorEvaluationCheck.java
java RefactorEvaluationCheck
```

If all checks pass, the program prints:

```text
PASS: 8 refactor-to-DI checks
```

Each `check(...)` throws `AssertionError` on violation, so it does not depend on the `-ea` flag. Every test creates the needed service/fixtures itself without `@SpringBootTest`, a CDI context, a Guice injector, a network, or a database.

### 7.1. What evidence does each check provide?

| Check | Verified property |
| --- | --- |
| `injectedGraphUsesExpectedCollaborators` | Small composition root wires the exact store, sender, and clock |
| `senderCanBeReplacedWithoutEditingService` | Adapters swap via constructor without editing the service |
| `invalidInputHasNoSideEffects` | Input rules are checked before causing side effects |
| `missingDependencyFailsImmediately` | Required dependencies are declared and validated eagerly |
| `saveMustPrecedeSend` | Business ordering stays intact after refactoring |
| `saveFailurePreventsSend` | Persistence errors prevent sending notifications |
| `senderFailureRemainsObservable` | Send errors surface rather than silently claiming full success |
| `graphsHaveIndependentInMemoryState` | Composition creates isolated instances/stores per example policy |

**Limitations of these conclusions:** fakes do not prove a JDBC adapter runs valid SQL, a real sender delivers mail, or a shared client is thread-safe. Those require appropriate **contract tests** or **integration tests**. This suite also does not verify whether a production DI container selects the right beans/bindings; if using a container, add smoke tests against relevant real configuration.

## 8. Verifying refactoring did not drift from legacy contracts

**Easier to test** and **not breaking old behavior** are two distinct requirements. Before refactoring, record the behaviors to preserve:

| Contract to preserve | How to gather evidence |
| --- | --- |
| Valid/invalid input formats | Representative and boundary cases; check expected error types |
| Output values | Compare outcomes on identical data, using fixed time where possible |
| Side-effect ordering | Fakes record `save → send` |
| Behavior when store fails | No send and appropriate error propagation |
| Behavior when sender fails | Do not swallow errors; clarify persisted state already written |
| Instance creation/sharing | Verify at composition root and by scope |
| Resource ownership | Identify who creates/closes and impact on other consumers |
| Environment configuration | Verify modes/qualifiers/endpoints apply properly when wiring graph |

Before editing, if legacy code still runs, write **characterization tests** capturing actual behavior—especially volatile branches. Yet never "freeze" a known bug as a permanent requirement: classify it and address it in an intentional functional change.

After refactoring, re-run the same checks at an appropriate level. Properties like call ordering or exception types may belong to the contract; internal details unobservable by clients usually should not be locked down by tests, or valid future refactorings become painful.

### 8.1. Splitting refactoring into small slices

A risk-reducing roadmap:

1. Pick a service with clear side effects and define outputs, errors, and ordering to preserve.
2. Extract one infrastructure boundary into an interface/constructor parameter without yet swapping real implementations.
3. Move adapter creation to the composition root or a factory.
4. Write plain Java unit tests with fakes for the extracted service.
5. Run regression/integration tests confirming real adapters still wire and behave properly.
6. Move the next dependency; repeat until the service stops creating unneeded infrastructure.
7. As graphs grow, group wiring logic into responsibility-focused functions/modules.

This yields readable diffs and easier fault localization than simultaneously changing architecture, databases, processing order, and frameworks.

## 9. Scope and lifecycle are part of acceptance criteria

Fixing constructors while **mismanaging scope** can leave an application worse off than before:

| Decision | Acceptance question |
| --- | --- |
| One shared instance | Which consumers may share this state? Is the adapter thread-safe? |
| One instance per request/job | Who creates and who closes it? Is it retained inside a singleton? |
| Long-lived client/pool | Was it accidentally recreated on every service call? |
| Externally injected resource | Does the consumer call `close()` on a resource it does not own? |
| Factory/provider | Does it truly create fresh instances or return a cached one? Are scope and cleanup documented? |
| Async tasks | Do they retain request context/transactions past lifetime or leak state across tasks? |

In section 4's example, `InMemoryConfirmationStore` uses `HashMap` and `RecordingNotificationSender` uses `ArrayList` to illustrate sequential flows. **Never assume they are safe for concurrent multithreaded calls.** If a graph is shared across parallel HTTP requests, verify or switch to appropriate adapters and synchronization.

For `AutoCloseable` resources, the composition root or owner must handle cleanup per contract. A service receiving a dependency to use **does not automatically receive permission to close it**. Unit tests can verify fakes are not closed prematurely, while integration tests verify real resources release cleanly on shutdown.

## 10. With a DI container: add wiring checks, don't replace all unit tests

Once manual DI is clear, an application may adopt Spring, Jakarta CDI, Guice, or another DI container. Moving to a container **does not erase** post-refactoring proofs:

- Unit tests like `new ConfirmationService(fake, fixedClock)` continue testing business rules.
- Contracts `ConfirmationStore` and `NotificationSender` continue expressing consumer needs.
- The composition root turns into framework bean/binding/module configuration.

However, add **container smoke tests** to verify:

1. Required beans/bindings are registered.
2. No missing or ambiguous bindings when multiple implementations exist.
3. Configurations/qualifiers select the right adapters per environment.
4. Scopes and lifetimes are right for mutable instances or shared resources.
5. Producers/factories/cleanup hooks behave as expected under real runtime conditions.

A green unit-test suite **does not prove** the production DI container boots cleanly. Conversely, a booting container test **does not prove** business rules are right. The two test levels serve distinct responsibilities.

## 11. Post-refactoring scorecard

Rather than declaring subjectively "refactoring succeeded," record reviewable evidence. Use the table below as a **checklist**, not a numeric score:

| Acceptance criterion | How to verify | Expected outcome |
| --- | --- | --- |
| **Visible dependencies** | Inspect constructors and graph diagram | Required dependencies identifiable without hunting global lookups |
| **Locatable composition root** | Find where adapters and services are created | Implementation selection rules concentrated in bootstrap/factories |
| **Adapter swappable without editing business logic** | Run `RecordingNotificationSender` then swap to fake/console | `ConfirmationService.confirm(...)` untouched |
| **Deterministic test time** | Replace `Clock.systemUTC()` with `Clock.fixed(...)` | Assertions independent of runtime wall clock |
| **Framework-free unit tests** | Compile/run `RefactorEvaluationCheck` | No DB, HTTP, or container startup required |
| **Error paths tested** | Make store/sender throw exceptions | Clear ordering and propagation rules observed |
| **Proper scopes** | Instantiate two graphs and inspect instances/state | No unintended shared state |
| **Before/after behavioral parity** | Regression/characterization tests | Confirmed contract upheld |
| **Resources have owners** | Audit `close()`, shutdown, transactions | No premature closes or leaked resources |
| **Production wiring checked** | Container/adapter integration smoke tests if applicable | Right implementations, configs, and lifecycles |

For a concise pull-request summary, grade each item as **Pass / Needs follow-up / Unverified**. **Unverified** does not mean **failed**, yet must state what remains missing (e.g., not yet tested against a real database or shutdown). Never turn a checklist into a point average hiding a severe bug like leaked data or mismanaged transactions.

### 11.1. Example evidence-backed review notes

```text
READABILITY
  Pass: ConfirmationService constructor lists 3 dependencies.
  Pass: Sender selection lives in compose(...).

REPLACEABILITY
  Pass: Swapping NotificationSender for lambda fake needed no service edits.
  Needs follow-up: Verify new JDBC adapter honors error/persistence contract.

TESTABILITY
  Pass: 8 small business/wiring checks run in plain Java.
  Unverified: Production configuration smoke test in DI container.

BEHAVIOR / LIFECYCLE
  Pass: save before send; save failure blocks send.
  Needs follow-up: Cleanup and thread safety of production adapters.
```

These lines are an **example format based on the lesson's demo**, not actual tool output from the lesson. Real reviews must reflect actual code, test outputs, and verified environments.

## 12. Common evaluation mistakes

**"Every dependency has an interface, so we're done."** Interfaces accomplish nothing if consumers still call a service locator, cast to concrete types, or rely on global state. Prove replaceability by actually swapping adapters.

**"Shorter code is more readable."** Fewer constructor parameters might simply mean stuffing everything into a massive `AppContext`. Evaluate traceability of real dependencies, not line counts.

**"It's mockable, so the tests are good."** Mocking every internal interaction couples tests tightly to implementation details. Prioritize testing meaningful business behaviors and ordering. Cover error paths, not just happy paths.

**"Calling `new Service(...)` works, so production will work."** Unit tests do not resolve production beans or qualifiers. Test real composition whenever wiring changes.

**"DI refactoring automatically handles thread safety and resource ownership."** No. A shared mutable singleton can still suffer data races; a shared client can still be closed prematurely by a consumer. Manage scope and lifecycle by contract.

**"Factories/providers always create fresh instances."** A provider might repeatedly return the same singleton. Check instance identity, ownership, and creation timing from the contract, not the API name.

**"Same return value before and after is enough."** Two versions can return identical data while reordering save/send, calling adapters twice, or causing side effects on invalid inputs. Explicitly verify observable invariants.

**"To refactor, we must switch to a framework right away."** Manual DI suffices to separate creation from usage. Adopt a DI container only when wiring/scope complexity makes automation clearly worthwhile.

## 13. Exercise: accepting a refactoring-to-DI pull request

A pull request replaces:

```java
final class PaymentService {
    void pay(String orderId) {
        PaymentGateway gateway = new CardGateway();
        gateway.charge(orderId);
    }
}
```

with:

```java
final class PaymentService {
    private final PaymentGateway gateway;

    PaymentService(PaymentGateway gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
    }

    void pay(String orderId) {
        gateway.charge(orderId);
    }
}
```

These are two **illustrative snippets**, excluding definitions of `PaymentGateway` and `CardGateway`. Evaluate for yourself:

1. Which dependencies become readable in the new constructor? Are any hidden dependencies left?
2. To use `FakePaymentGateway` in unit tests, do you still need to edit `PaymentService`?
3. Which component should instantiate `CardGateway` in production, and who owns any client/connection the gateway uses?
4. If `CardGateway.charge(...)` throws an exception, is behavior still preserved as before?
5. If the gateway is tied to a per-request transaction, is passing one instance into a singleton service appropriate?
6. Which tests verify `PaymentService` logic in plain Java, and which must run against a real gateway or DI container?
7. Are extra interfaces or factories needed, or is supplying `PaymentGateway` sufficient?

One sample answer: the refactoring clarifies the required dependency and enables swapping with a fake via the constructor; the composition root/container must supply the right gateway. Unit tests verify `charge` invocation and error propagation; integration tests verify bindings or real payment protocols in a test environment. Scope and close-ownership decisions still need separate attention. When those criteria are backed by appropriate evidence, the PR has solid grounds to be accepted as a **design improvement** rather than mere syntax shuffling.

**Key takeaway:** success in refactoring to DI shows up in **graph readability, dependency replaceability at the wiring point, and framework-independent business testability**. Constructor injection and composition roots establish the needed boundaries; checks on behavior, scope, lifecycle, and wiring confirm those boundaries genuinely pay off. Evaluate using **concrete tasks and evidence**, not counts of interfaces, annotations, or changed lines.
