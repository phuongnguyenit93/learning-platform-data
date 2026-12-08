# Specifying Ordering and Behavior for Missing or Duplicate Components

When a Java application has multiple components implementing the same interface, **Dependency Injection (DI)** separates the object using a dependency from the place that creates and wires it. Yet DI does not automatically answer: *Which implementation should be chosen? What if no matching implementation exists? What if two matching implementations exist? If multiple components must execute, what order is guaranteed?*

Those questions must be turned into an explicit **component selection policy**. If they are left to classpath scanning order, collection iteration order, accidental class-name sorting, or an undocumented default, behavior can shift whenever a module is added or configuration changes.

This lesson belongs to the **Component Selection** chapter of the **DEPENDENCY_INJECTION** module. We design explicit selection rules in plain Java, practice **constructor injection**, **composition root**, and **scope and lifecycle** management, and then test missing, duplicate, and ordering cases. These principles remain valuable when moving to a **DI container**, though the examples need no framework.

## 1. First decide whether you need *one* or *multiple* components

Suppose a system has multiple ways to calculate fees:

```java
interface FeePolicy {
    long calculate(long baseAmount);
}
```

If `CheckoutService` needs **exactly one** `FeePolicy` for a market, the application must pick a single implementation for that market. A list containing two valid policies represents **ambiguity**, not an implicit requirement to run both.

Conversely, a booking system may need **a pipeline** of steps: validate input, save data, write an audit log, and send a notification. Here having multiple components is normal; the challenge is choosing the required set and **defining the execution order**.

| Consumer need | Selection policy | If none found | If multiple found |
| --- | --- | --- | --- |
| Needs one required adapter | **Exactly one** by qualifier/key | Configuration error; halt startup | Ambiguity error unless a resolution rule exists |
| Has an optional feature | **Zero or one** | Use `Optional.empty()` or explicitly disable the feature | Still report duplicate/ambiguous error |
| Has multiple steps in a pipeline | **Multi-binding** into a list | Check whether any required step is missing | Accept distinct IDs; check order and duplicate IDs |
| Select by environment config | **Named/qualified selection** | Error or **explicitly defined** fallback | Two candidates for the same key fail or follow explicit precedence |
| Run all valid plugins | **Select all + ordered execution** | Empty set allowed if business permits | All valid plugins participate; not treated as a conflict |

Thus, "duplicate components" must be interpreted by **role and selection key**. Two different classes implementing `FeePolicy` are normal if the app supports multiple markets. Only when both are registered for **the exact same single-valued slot** without a resolution rule do they create a conflict.

## 2. Execution order differs from single-candidate selection precedence

There are at least two kinds of "order" in DI configuration:

1. **Selection precedence:** when multiple candidates qualify for a single role, which one takes priority? Example: explicit `fee.eu` configuration overrides any default.
2. **Execution order:** when multiple components work together, which runs first? Example: `validate → save → audit → notify`.

These two concepts are not interchangeable. A component given higher priority when choosing a single adapter does not automatically run first in a plugin list. For a processing chain with side effects, execution order can be a **business invariant**:

```mermaid
flowchart LR
    Root["Composition root"] --> Policy["Selection rules and configuration checks"]
    Policy --> V["10 · Validate"]
    V --> S["20 · Save"]
    S --> A["25 · Audit (optional)"]
    A --> N["30 · Notify"]
```

If `Notify` runs before `Save`, the system could report success before persisting data. If `Validate` is missing, the flow could bypass critical input checks. If two `Save` steps are registered with the same ID, business logic could write twice or the implementation choice becomes ambiguous.

The numbers `10, 20, 25, 30` are **application-defined positions**, not a special Java or container rule. They leave gaps for inserting new steps later.

### 2.1. Rules for equal positions

Two steps sharing the same `order` can follow one of two policies:

- **Reject (fail fast):** suitable when order affects results and swapping has no valid meaning; the application fails immediately during wiring.
- **Allow with a fixed secondary tie-breaker:** e.g., sort by `order` then by `id`, if steps at the same priority are order-independent and this is documented in the contract.

Never let equal-order steps run according to accidental `HashMap` iteration order, reflection order, or plugin discovery order. The main example below chooses **fail fast when two steps share the same position**.

## 3. Decision matrix for missing, duplicate, or invalid configuration

Before writing component selection code, specify the desired outcomes:

| Situation | Example's policy | Why |
| --- | --- | --- |
| Has `validate`, `save`, `notify` | Wire graph and run in ascending position order | All required steps are present |
| Missing `save` | Throw error **before accepting requests** | Avoid processing halfway before discovering there is nowhere to save |
| Missing `audit` | Continues running | `audit` is explicitly declared optional |
| Two steps registered with the same `id` | Throw error naming the ID | Cannot know which registration is authoritative |
| Two steps share the same `order` | Throw error naming the position | Execution order is undefined under this lesson's policy |
| `notify` positioned before `save` | Throw wiring error | Violates a mandatory business relationship |
| A `metrics` step with distinct ID and valid position | Allow addition | Extends the pipeline per contract |
| Zero candidates for a single required role | Throw configuration error | No valid implementation to pass to constructor |
| Two candidates for a single required role | Throw ambiguity error | Must not silently pick "the first candidate" |

**Fail fast** here means detecting errors at the **composition root** before objects are used. It does not mean all runtime business errors are eliminated: real adapters can still lose connections, requests can be invalid, or a step can throw an exception during execution.

### 3.1. When is fallback allowed?

Fallback should be applied only as an **explicit business/configuration decision**. For instance, an application might allow missing `metrics` and use a no-op metrics recorder; conversely, a missing storage adapter cannot silently use a no-op repository because data would be lost.

A sensible policy looks like:

```text
When config selects an adapter by key:
  - Exactly 1 adapter for key -> use that adapter.
  - 0 adapters -> use fallback ONLY IF fallback is explicitly allowed.
  - Multiple adapters for same key -> report conflict; do not fall back.
```

Stating the policy upfront also helps operations teams interpret config failures and prevents masking deployment mistakes.

## 4. Plain Java example: registering and ordering booking steps

We build a pipeline with three required steps (`validate`, `save`, `notify`) and one optional step (`audit`). Each registration has a **unique ID**, a **position**, and an **executable instance**. `CheckoutFlow` receives the list via constructor, validates configuration once, and retains the sorted list to handle requests.

```mermaid
flowchart TD
    Bootstrap["Composition root: build registration list"] --> Check{"Validate before use"}
    Check -->|"missing, duplicate ID, duplicate position, or invalid relation"| Error["Throw configuration error"]
    Check -->|"valid"| Sort["Sort by ascending order"]
    Sort --> Flow["Order-immutable CheckoutFlow"]
    Flow --> V["ValidateStep"]
    V --> S["SaveStep"]
    S --> A["AuditStep"]
    A --> N["NotifyStep"]
```

Save the code below as **`ComponentSelectionExample.java`**. It runs on JDK 11 or later without any DI container, Spring, or testing library.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class ComponentSelectionExample {
    private ComponentSelectionExample() {}

    public interface BookingStore {
        void save(String bookingId);
    }

    public interface NotificationSink {
        void send(String bookingId);
    }

    public interface CheckoutStep {
        void execute(Context context);
    }

    // ID and order are declared explicitly at the wiring site.
    public static final class Registration {
        public final String id;
        public final int order;
        public final CheckoutStep step;

        public Registration(String id, int order, CheckoutStep step) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("Component id must not be blank");
            }
            this.id = id;
            this.order = order;
            this.step = Objects.requireNonNull(step, "step");
        }
    }

    public static final class Context {
        private final String bookingId;
        private final List<String> events = new ArrayList<>();
        private boolean validated;
        private boolean saved;

        private Context(String bookingId) {
            this.bookingId = bookingId;
        }

        public String bookingId() {
            return bookingId;
        }

        public List<String> events() {
            return List.copyOf(events);
        }
    }

    public static final class ValidateStep implements CheckoutStep {
        @Override
        public void execute(Context context) {
            if (context.bookingId == null
                    || !context.bookingId.startsWith("BK-")) {
                throw new IllegalArgumentException("Invalid booking id");
            }
            context.validated = true;
            context.events.add("validate");
        }
    }

    public static final class SaveStep implements CheckoutStep {
        private final BookingStore store;

        public SaveStep(BookingStore store) {
            this.store = Objects.requireNonNull(store, "store");
        }

        @Override
        public void execute(Context context) {
            if (!context.validated) {
                throw new IllegalStateException("Booking must be validated");
            }
            store.save(context.bookingId);
            context.saved = true;
            context.events.add("save");
        }
    }

    public static final class AuditStep implements CheckoutStep {
        @Override
        public void execute(Context context) {
            context.events.add("audit");
        }
    }

    public static final class NotifyStep implements CheckoutStep {
        private final NotificationSink sink;

        public NotifyStep(NotificationSink sink) {
            this.sink = Objects.requireNonNull(sink, "sink");
        }

        @Override
        public void execute(Context context) {
            if (!context.saved) {
                throw new IllegalStateException("Booking must be saved");
            }
            sink.send(context.bookingId);
            context.events.add("notify");
        }
    }

    public static final class InMemoryBookingStore implements BookingStore {
        private final Set<String> saved = new HashSet<>();

        @Override
        public void save(String bookingId) {
            saved.add(bookingId);
        }

        public boolean contains(String bookingId) {
            return saved.contains(bookingId);
        }
    }

    public static final class CheckoutFlow {
        private static final Set<String> REQUIRED =
            Set.of("validate", "save", "notify");

        private final List<Registration> orderedSteps;

        public CheckoutFlow(List<Registration> registrations) {
            Objects.requireNonNull(registrations, "registrations");

            Map<String, Registration> byId = new HashMap<>();
            Map<Integer, String> byOrder = new HashMap<>();
            List<Registration> candidates = new ArrayList<>();

            for (Registration registration : registrations) {
                Objects.requireNonNull(registration, "registration");

                Registration earlier = byId.putIfAbsent(
                    registration.id, registration);
                if (earlier != null) {
                    throw new IllegalArgumentException(
                        "Duplicate component id: " + registration.id);
                }

                String occupiedBy = byOrder.putIfAbsent(
                    registration.order, registration.id);
                if (occupiedBy != null) {
                    throw new IllegalArgumentException(
                        "Duplicate order " + registration.order
                        + " for " + occupiedBy + " and " + registration.id);
                }

                candidates.add(registration);
            }

            Set<String> missing = new TreeSet<>(REQUIRED);
            missing.removeAll(byId.keySet());
            if (!missing.isEmpty()) {
                throw new IllegalStateException(
                    "Missing required components: " + missing);
            }

            requireBefore(byId, "validate", "save");
            requireBefore(byId, "save", "notify");

            // Orders are unique: outcome does not depend on input order.
            candidates.sort(Comparator.comparingInt(r -> r.order));
            this.orderedSteps = Collections.unmodifiableList(candidates);
        }

        private static void requireBefore(
                Map<String, Registration> byId, String first, String second) {
            if (byId.get(first).order >= byId.get(second).order) {
                throw new IllegalArgumentException(
                    "Invalid order: " + first + " must precede " + second);
            }
        }

        public List<String> run(String bookingId) {
            Context context = new Context(bookingId);
            for (Registration registration : orderedSteps) {
                registration.step.execute(context);
            }
            return context.events();
        }

        public List<String> componentIds() {
            List<String> result = new ArrayList<>();
            for (Registration registration : orderedSteps) {
                result.add(registration.id);
            }
            return List.copyOf(result);
        }
    }

    // Composition root builds the list. Input order is intentionally scrambled.
    public static List<Registration> registrations(
            BookingStore store, NotificationSink sink) {
        return Arrays.asList(
            new Registration("notify", 30, new NotifyStep(sink)),
            new Registration("audit", 25, new AuditStep()),
            new Registration("validate", 10, new ValidateStep()),
            new Registration("save", 20, new SaveStep(store))
        );
    }

    // Policy used when a consumer needs exactly one candidate for a role.
    public static <T> T requireExactlyOne(
            List<T> candidates, String roleName) {
        Objects.requireNonNull(candidates, "candidates");
        Objects.requireNonNull(roleName, "roleName");
        if (candidates.size() != 1) {
            throw new IllegalStateException(
                "Expected exactly one " + roleName
                + ", found " + candidates.size());
        }
        return Objects.requireNonNull(candidates.get(0), roleName);
    }

    public static void main(String[] args) {
        InMemoryBookingStore store = new InMemoryBookingStore();
        List<String> notifications = new ArrayList<>();
        NotificationSink sink = notifications::add;

        CheckoutFlow flow = new CheckoutFlow(registrations(store, sink));
        System.out.println("Components: " + flow.componentIds());
        System.out.println("Executed: " + flow.run("BK-101"));
        System.out.println("Saved: " + store.contains("BK-101"));
        System.out.println("Notified: " + notifications);
    }
}
```

Run:

```bash
javac ComponentSelectionExample.java
java ComponentSelectionExample
```

Expected output:

```text
Components: [validate, save, audit, notify]
Executed: [validate, save, audit, notify]
Saved: true
Notified: [BK-101]
```

### 4.1. Why validate before sorting?

`CheckoutFlow` checks **duplicate IDs**, **duplicate positions**, **missing required components**, and **invalid order relationships** inside its constructor. Only when valid does it build a structurally unmodifiable list with `Collections.unmodifiableList(...)`. Calling `run(...)` never has to re-scan components or pick a candidate by chance.

Here:

- `id` identifies a *registration role*, such as `save`. Two registrations both named `save` conflict even if they use instances of the same type.
- `order` controls **execution order**. Two different IDs sharing the same position are also rejected under this example's policy.
- `REQUIRED` defines the mandatory components; `audit` may be absent while keeping the pipeline valid.
- `requireBefore(...)` enforces the **business relationship** `validate < save < notify`. Having an ascending numerical sequence is **not enough** to guarantee the *right* business order.
- `registrations(...)` at the composition root selects concrete implementations and supplies store/sink to the steps. `CheckoutFlow` only needs the `CheckoutStep` contract and registration metadata.

The example intentionally uses `HashMap` to detect duplicates and do fast lookups, yet **never iterates a Map to determine execution order**. The list is explicitly sorted by `order` after confirming each position is unique.

### 4.2. An optional step does not mean ignoring runtime errors arbitrarily

`audit` is optional **under this policy**. If omitted, the flow runs `validate → save → notify`. If two `audit` entries share the same ID, the configuration is still invalid. If `AuditStep` fails during execution, this example lets the exception propagate; optional **presence** does not automatically mean runtime errors from that component should be swallowed.

In production systems, secondary steps might be queued, retried, or governed by a non-blocking policy on the main transaction. That is a **separate error-handling decision** that must be explicitly stated and tested.

## 5. Testing missing, duplicate, and ordering rules in plain Java

We write direct tests using constructors and simple fakes. There is no need to boot Spring, create an ApplicationContext, use reflection, or connect to a database.

Save `ComponentSelectionCheck.java` next to the example file:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class ComponentSelectionCheck {
    private static List<ComponentSelectionExample.Registration> defaults(
            ComponentSelectionExample.BookingStore store,
            ComponentSelectionExample.NotificationSink sink) {
        return new ArrayList<>(
            ComponentSelectionExample.registrations(store, sink));
    }

    private static void expectFailure(
            Runnable action, Class<? extends Throwable> type, String fragment) {
        try {
            action.run();
        } catch (Throwable failure) {
            if (type.isInstance(failure)
                    && failure.getMessage() != null
                    && failure.getMessage().contains(fragment)) {
                return;
            }
            throw new AssertionError(
                "Unexpected failure type/message: " + failure, failure);
        }
        throw new AssertionError("Expected failure containing: " + fragment);
    }

    private static void check(boolean value, String message) {
        if (!value) {
            throw new AssertionError(message);
        }
    }

    private static void orderedRegardlessOfInput() {
        ComponentSelectionExample.InMemoryBookingStore store =
            new ComponentSelectionExample.InMemoryBookingStore();
        List<String> sent = new ArrayList<>();
        ComponentSelectionExample.CheckoutFlow flow =
            new ComponentSelectionExample.CheckoutFlow(defaults(store, sent::add));

        check(flow.componentIds().equals(
            Arrays.asList("validate", "save", "audit", "notify")),
            "Incorrect component order");
        check(flow.run("BK-200").equals(
            Arrays.asList("validate", "save", "audit", "notify")),
            "Incorrect execution order");
        check(store.contains("BK-200")
            && sent.equals(Arrays.asList("BK-200")),
            "Wiring must reach correct adapters");
    }

    private static void missingMandatoryComponentFails() {
        List<ComponentSelectionExample.Registration> list =
            defaults(id -> {}, id -> {});
        list.removeIf(registration -> registration.id.equals("save"));
        expectFailure(
            () -> new ComponentSelectionExample.CheckoutFlow(list),
            IllegalStateException.class, "Missing required components: [save]");
    }

    private static void duplicateKeyFails() {
        List<ComponentSelectionExample.Registration> list =
            defaults(id -> {}, id -> {});
        list.add(new ComponentSelectionExample.Registration(
            "save", 40, new ComponentSelectionExample.AuditStep()));
        expectFailure(
            () -> new ComponentSelectionExample.CheckoutFlow(list),
            IllegalArgumentException.class, "Duplicate component id: save");
    }

    private static void duplicatePositionFails() {
        List<ComponentSelectionExample.Registration> list =
            defaults(id -> {}, id -> {});
        list.add(new ComponentSelectionExample.Registration(
            "metrics", 20, new ComponentSelectionExample.AuditStep()));
        expectFailure(
            () -> new ComponentSelectionExample.CheckoutFlow(list),
            IllegalArgumentException.class, "Duplicate order 20");
    }

    private static void invalidBusinessOrderFails() {
        List<ComponentSelectionExample.Registration> list =
            defaults(id -> {}, id -> {});
        list.removeIf(registration -> registration.id.equals("save"));
        list.add(new ComponentSelectionExample.Registration(
            "save", 40, new ComponentSelectionExample.SaveStep(id -> {})));
        expectFailure(
            () -> new ComponentSelectionExample.CheckoutFlow(list),
            IllegalArgumentException.class,
            "Invalid order: save must precede notify");
    }

    private static void exactlyOnePolicyRejectsZeroAndMany() {
        ComponentSelectionExample.BookingStore one = id -> {};
        check(ComponentSelectionExample.requireExactlyOne(
                List.of(one), "BookingStore") == one,
              "Single candidate must be selected");

        expectFailure(
            () -> ComponentSelectionExample.requireExactlyOne(
                List.<ComponentSelectionExample.BookingStore>of(),
                "BookingStore"),
            IllegalStateException.class, "found 0");
        expectFailure(
            () -> ComponentSelectionExample.requireExactlyOne(
                Arrays.asList(one, id -> {}), "BookingStore"),
            IllegalStateException.class, "found 2");
    }

    private static void storeFailureStopsNotification() {
        List<String> sent = new ArrayList<>();
        ComponentSelectionExample.BookingStore failingStore =
            id -> { throw new IllegalStateException("Store unavailable"); };
        ComponentSelectionExample.CheckoutFlow flow =
            new ComponentSelectionExample.CheckoutFlow(
                defaults(failingStore, sent::add));
        expectFailure(
            () -> flow.run("BK-FAIL"),
            IllegalStateException.class, "Store unavailable");
        check(sent.isEmpty(),
              "Notify must not run after SaveStep fails");
    }

    private static void separateGraphsHaveSeparateState() {
        ComponentSelectionExample.InMemoryBookingStore firstStore =
            new ComponentSelectionExample.InMemoryBookingStore();
        ComponentSelectionExample.InMemoryBookingStore secondStore =
            new ComponentSelectionExample.InMemoryBookingStore();

        ComponentSelectionExample.CheckoutFlow first =
            new ComponentSelectionExample.CheckoutFlow(
                defaults(firstStore, id -> {}));
        ComponentSelectionExample.CheckoutFlow second =
            new ComponentSelectionExample.CheckoutFlow(
                defaults(secondStore, id -> {}));

        first.run("BK-ONLY-FIRST");
        check(firstStore.contains("BK-ONLY-FIRST"),
              "First graph must save booking");
        check(!secondStore.contains("BK-ONLY-FIRST"),
              "Second graph must not share the first store state");
        check(second.componentIds().size() == 4,
              "Second graph must still be configured");
    }

    public static void main(String[] args) {
        orderedRegardlessOfInput();
        missingMandatoryComponentFails();
        duplicateKeyFails();
        duplicatePositionFails();
        invalidBusinessOrderFails();
        exactlyOnePolicyRejectsZeroAndMany();
        storeFailureStopsNotification();
        separateGraphsHaveSeparateState();
        System.out.println("PASS: 8 component selection checks");
    }
}
```

Compile and run:

```bash
javac ComponentSelectionExample.java ComponentSelectionCheck.java
java ComponentSelectionCheck
```

Expected output:

```text
PASS: 8 component selection checks
```

| Check | What is verified |
| --- | --- |
| `orderedRegardlessOfInput` | Scrambled input list still runs in specified order, reaching the right adapters |
| `missingMandatoryComponentFails` | Missing `save` is caught during graph construction |
| `duplicateKeyFails` | Two `save` registrations are not picked arbitrarily |
| `duplicatePositionFails` | Two different IDs sharing `order=20` are rejected |
| `invalidBusinessOrderFails` | `save` after `notify` is caught even without duplicate positions |
| `exactlyOnePolicyRejectsZeroAndMany` | Single-valued role accepts only one candidate |
| `storeFailureStopsNotification` | Save failure blocks notification in the example's synchronous flow |
| `separateGraphsHaveSeparateState` | Two composition graphs using separate stores do not leak in-memory state |

These checks use `AssertionError` so they do not require `-ea`. They verify selection rules and wiring of the example in **plain Java**. They do not test data durability, notification delivery guarantees, or thread safety in real adapters.

## 6. One role, multiple implementations: choosing transparently

The pipeline example needs **multiple** `CheckoutStep` instances, yet some roles allow **only one** implementation after applying selection criteria. Suppose there are two ways to send notifications, `EmailNotificationSink` and `SmsNotificationSink`, both implementing `NotificationSink`.

Coexistence does not automatically mean an error. When the composition root uses `channel=email`, a sensible process is:

1. Filter candidates by **qualifier/key** `email`.
2. Verify **exactly one** implementation matches the key.
3. Supply that instance via the constructor `NotifyStep(NotificationSink sink)`.
4. If missing, apply the policy: usually a configuration error if mandatory, or an explicitly documented fallback.
5. If two candidates share the same key, **report a conflict**, unless the system has an explainable resolution rule.

For instance, a manual registry can accept a list of keyed registrations, filter them, and call `requireExactlyOne(...)`. Do not populate `Map<String, NotificationSink>` with silent overwrites, because `put(...)` erases traces of the earlier candidate. If using a `Map`, inspect the previous value returned by `putIfAbsent(...)` to detect duplicates.

### 6.1. Priority hierarchies should be unambiguous

When an application genuinely needs a priority hierarchy among candidates for a single role, publish a clear order, such as:

```text
1. Explicit configuration/qualifier chosen by the deployer.
2. If no explicit choice: use the single valid default.
3. If no default exists: report missing required component.
4. If multiple defaults exist: report ambiguous configuration.
```

Never treat "the first class found" as a default. If using numeric priorities, decide upfront whether **two candidates tied at the top** are rejected or resolved via a fixed tie-breaker. If two different implementations at the same priority could alter business outcomes, **failing with an error** enables operators to resolve it deliberately.

### 6.2. When is configuration-based selection performed?

- **At startup:** the composition root reads configuration, selects a single instance, and passes it to the service. Easy to test and usually preferred when needs are stable.
- **Per request:** the consumer must choose based on request data such as tenant or transaction type. In that case, pass a router/factory with a specific contract, e.g., `NotificationRouter.send(channel, message)`, rather than holding a single `NotificationSink` singleton.
- **When configuration changes dynamically:** needs synchronization/snapshot updates and instance lifecycle management. Consumers should not read environment variables or a global registry on every call without a consistency policy.

**IoC** in this design lies in moving decisions about which components are valid and how the graph is wired out of business services. The service executes its processing rules; the composition root handles implementation selection and lifecycle management.

## 7. Registration order, creation order, and execution order are three different things

Some applications accept a list of plugins and assume list order equals execution order. That is reliable only when **input order is explicitly part of the contract**.

| Concept | Example | Should it be fixed? |
| --- | --- | --- |
| Discovery order | Classpath scanner finds `NotifyStep` before `ValidateStep` | Should not be used as business order |
| Registration order | Composition root adds objects to a `List` | Can be meaningful if the policy defines it |
| Creation order | Create `Store` before `SaveStep` because constructor needs store | Serves wiring; not necessarily execution order |
| Processing order | `Validate → Save → Audit → Notify` | Must reflect business relationships |
| Resource close order | Close dependent resource before the resource it uses | Must follow ownership/lifecycle contract |

In the example, steps are created when the composition root calls `registrations(...)`, while **execution order** is validated and sorted by `CheckoutFlow`. The input list can be reversed and the outcome stays identical.

If multiple steps run **in parallel**, linear ordering no longer fully describes relationships. Define dependencies as a directed graph instead, ensuring prerequisite tasks complete before dependent ones. In this lesson, we intentionally chose a **sequential** pipeline to keep ordering relationships transparent.

## 8. Scope and lifecycle during component selection

Picking the right class is not enough if the instance is used in the wrong scope.

| Component | Common scope decision | Risk to watch |
| --- | --- | --- |
| `CheckoutFlow` | Reusable if steps hold no request state | A mutable step shared unintentionally |
| `ValidateStep`, `AuditStep` in example | Hold no internal state, so reusable | Adding state later requires reviewing thread safety |
| `SaveStep` | Holds injected `BookingStore` reference | Does the store have state/connections with a compatible lifetime? |
| `NotifyStep` | Holds injected `NotificationSink` | Is the notification adapter concurrency-safe? |
| `Context` | Created fresh per `run(...)` | Request state must not be shared across runs |
| Real DB/HTTP adapter | Decided by composition root or container | Requires pool, transaction, and cleanup management in proper scope |

`CheckoutFlow` holds a **structurally** unmodifiable `List`, which does not make the `CheckoutStep` objects inside immutable. The example currently uses `HashSet` inside `InMemoryBookingStore`, which is not safe for concurrent writes across threads. Before placing the graph into a concurrent request-handling app, inspect thread safety or use suitable adapters.

If an optional plugin is missing and execution continues, the app should proceed only when **that feature is allowed to be absent**. If an invalid adapter is spotted yet the graph is still constructed, failures may surface late while requests are running. For resource-holding adapters, the composition root must also ensure owners close resources properly if initialization fails partway through.

## 9. When using a DI container, the policy must still be explicit

Popular DI containers provide mechanisms to declare qualifiers/names, primary components, conditional registrations, and multi-implementation collections. For example, in Spring, `@Qualifier` narrows candidates and `@Primary` can designate a preferred candidate for a single-valued dependency; `@Order` often relates to ordering inside component collections. Yet **exact semantics depend on framework, version, injection point, and configuration**.

Do not assume from annotations alone that:

- two components with the same name are handled according to your desired policy;
- a missing bean always halts startup (an optional dependency or conditional registration can change the outcome);
- list element order always matches instantiation order;
- a provider called multiple times always returns a new instance;
- the selected component has a scope compatible with its receiving service.

Specify **the contract the application requires**, then configure the container to enforce it and test that contract. The plain Java unit tests above remain useful because they document selection behavior, ordering, and configuration errors that a framework should never alter.

## 10. Common mistakes

**Picking the first candidate in a list.** `candidates.get(0)` makes sense only if list ordering is guaranteed and checked. For single-valued roles, verify the candidate count is exactly one or apply an explicit precedence policy.

**Silently overwriting when inserting into a map.** `registry.put(key, component)` can make a registration vanish. If duplicate keys are errors, use `putIfAbsent(...)` and throw a contextual exception.

**Using a fallback for a required dependency.** A no-op repository can let the system report success while saving nothing. Allow fallbacks only if the domain permits it and their use is clearly observable.

**Equating priority with order.** Precedence for picking a single adapter and execution order across multiple steps are distinct policies; design and name them separately.

**Allowing ties without a tie-breaker.** If two plugins share the same order, accidental ordering can cause elusive bugs. Reject ties or sort by a documented secondary key.

**Confusing absence with runtime failure.** Not registering an audit plugin is a configuration choice; a registered audit plugin throwing an exception while running is a different failure. Each situation needs its own policy.

**Over-relying on annotations.** Containers help with wiring, yet you must still verify duplicates, missing items, conditional behavior, scope, and resource ownership per application design.

## 11. Process for defining a component selection policy

1. **Classify the injection point.** Does the consumer need exactly one component, zero-or-one, or a list?
2. **Define the selection key.** Is it type, qualifier, business name, tenant, environment, or capability?
3. **Define required vs. optional roles.** Should missing a role fail, disable a feature, or use a fallback?
4. **Define conflicts.** How are duplicate IDs, duplicate qualifiers, multiple defaults, or equal priorities handled?
5. **Separate selection order from execution order.** For pipelines, specify mandatory precedence relationships and tie-breaking policies.
6. **Validate at the composition root.** Missing, duplicate, or misordered configurations should fail before serving requests.
7. **Choose instance identity and scope.** Determine which objects are shared, which are per-request, and who creates and closes them.
8. **Write plain Java checks.** Cover valid config, missing items, duplicates, scrambled input order, runtime failures, and graph isolation.
9. **Verify integration when adding a container.** Ensure framework configuration reflects the exact policy tested in plain Java.

### Practice scenario

An application has three `PaymentProcessor` implementations: `CardProcessor` for `card`, `BankTransferProcessor` for `bank`, and a `FallbackProcessor`. It also has three `PaymentHook` components: `FraudCheck`, `AuditLog`, and `ReceiptNotifier`.

Answer for yourself:

1. For `method=card`, which key selects **exactly one** processor? What should happen if two plugins both claim key `card`?
2. If no processor exists for `bank`, may the fallback be used? Which business conditions must be verified first?
3. What must the order of the three hooks be if a receipt must never be sent before fraud check and payment persistence succeed?
4. If two hooks both have `order=20`, would you fail or use a secondary key to sort? What makes that choice safe?
5. If a processor holds a per-request transaction while the service is application-wide, how must scope or factory design be adjusted?

One approach: pick the processor by unique key; missing or duplicate keys should fail configuration explicitly unless a domain-approved fallback exists. Hooks run in meaningful dependency order—such as checking fraud before recording results and issuing receipts only after payment confirmation. Stateful transactions must be created and managed in the matching scope; never share a mutable transaction across requests.

**Key takeaway:** When multiple implementations exist, **DI does not replace a selection policy**. An application must explicitly define allowed candidate counts, precedence, execution order, duplicate/missing detection, and ownership of supplied instances. Constructor injection keeps consumers focused on business logic; the composition root validates, selects, and wires per policy. Verifying with plain Java stabilizes that policy before moving to a DI container.
