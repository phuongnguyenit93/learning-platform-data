# Immutable Configuration vs. Runtime-Updated Configuration

In the **Composition Configuration** chapter of the **Dependency Injection (DI)** module, a key decision is: **after the application starts, are configuration values allowed to change?** Some values should be read, validated, and fixed when the composition root builds the object graph. Other values may need to be updated while the application continues serving requests or processing jobs.

**Dependency Injection** and **Inversion of Control (IoC)** separate code that **uses dependencies** from code that **creates and wires dependencies**. For configuration, that principle extends to: *consumers do not look up environment variables, read files, or connect to configuration services themselves; consumers receive only appropriate values or contracts providing values*. As a system scales to a DI container, how beans are registered may change, yet the responsibility for choosing **scope**, **lifecycle**, **update timing**, and **consistency level** remains.

After this lesson, you will be able to:

- Distinguish **immutable configuration objects** from **configuration update policies** and **changing business state**.
- Decide when to inject a fixed configuration via constructor and when to inject an updatable **snapshot source**.
- Explain why replacing **an entire validated snapshot** is safer than piecemeal updates across shared fields.
- Use `AtomicReference` to atomically publish new configuration versions in plain Java while keeping snapshots stable within each operation.
- Identify cases where changing values alone is insufficient: endpoints, connection pools, or business strategies may require replacing resources or executing a dedicated transition workflow.
- Test both fixed and runtime-updated configuration without needing a DI container.

## 1. Three Distinct Things: Immutability, Configuration Source, and Updatability

The phrase "immutable configuration" is easily misunderstood because there are at least three distinct levels:

| Concept | Meaning | Example |
| --- | --- | --- |
| **An immutable snapshot** | Fields of **one object** cannot be reassigned after creation; each snapshot is a consistent set of values | `BookingSettings(maxDays, dailyPrice, discountEnabled)` as a Java `record` |
| **Application-fixed configuration** | The entire application uses **the same snapshot** from bootstrap until shutdown | Timeout values and connection limits read at startup, with no reload support |
| **Runtime-updated configuration** | A configuration source can switch from snapshot revision 1 to snapshot revision 2 without stopping the process | Toggling a feature flag or adjusting a processing limit at runtime |

Consequently, **runtime-updated configuration does not require mutable objects**. You can create **multiple immutable snapshots** and swap the reference pointing to the current snapshot:

```text
At time T1: current --> Settings(revision=1, ...)
At time T2: current --> Settings(revision=2, ...)

Settings(revision=1) is never modified.
A request holding snapshot revision=1 still sees the old set of values.
New requests can see snapshot revision=2.
```

By contrast, if multiple threads share a `MutableSettings` with setters `setMaxDays(...)`, `setPrice(...)`, and `setDiscountEnabled(...)`, a request can observe **half old configuration and half new configuration**. Validating individual field updates does not guarantee consistency across the **set of values**.

**Distinguish further from business state:** Prices varying per customer, available vehicle counts, account balances, or order statuses are usually **business data queried or updated transactionally**, not deployment configuration. Do not put all dynamic data into a "global configuration object."

## 2. When Should You Choose Fixed Configuration?

In many applications, **a sensible default is to fix composition configuration at bootstrap**. This keeps the object graph easy to reason about, gives each instance a clear initialization state, and avoids a whole class of concurrent-update bugs.

Values that usually fit this approach:

- Selecting an in-memory vs. JDBC `BookingRepository` implementation for a deployment.
- Choosing the initialization endpoint of a client that does not support safe live endpoint replacement.
- Connection pool size configured at pool creation if the implementation does not support resizing.
- Immutable formatting policies of a one-shot batch job.
- Values whose changes require deploying a new application version or compatibility testing first.

Plain Java example:

```java
record HttpSettings(String baseUrl, int timeoutMillis) {
    HttpSettings {
        if (baseUrl == null || baseUrl.isBlank() || timeoutMillis <= 0) {
            throw new IllegalArgumentException("Invalid HTTP settings");
        }
    }
}

final class ExternalBookingClient {
    private final HttpSettings settings;

    ExternalBookingClient(HttpSettings settings) {
        this.settings = java.util.Objects.requireNonNull(settings);
    }

    HttpSettings settings() {
        return settings;
    }
}

// Composition root: read and validate values before building the client.
HttpSettings settings = new HttpSettings(
        "https://booking.example.invalid", 2_000);
ExternalBookingClient client = new ExternalBookingClient(settings);
```

Here, `ExternalBookingClient` receives an **immutable snapshot** via constructor, stores it in a `final` field, and never reads `System.getenv`. Changing process environment variables later **does not alter** `settings` on the existing instance. Even if an external config source is updated, the object graph itself does not change unless the application has a mechanism handling update events.

`record` gives `final` component fields for the references passed in; it does not automatically provide **deep immutability**. If a record holds a mutable `List` or mutable object, make defensive copies or enforce an immutability contract on those elements. With primitives and `String` in the example, snapshot immutability is easier to control.

### Benefits and Limitations

| Benefit | Limitation |
| --- | --- |
| Configuration errors are caught **early** at startup | Requires restart/redeploy to adopt new values |
| Can use `final` fields and constructor injection | Unsuitable when immediate adjustments without downtime are required |
| Stable object graph, easy to reason about and reproduce | Across multiple processes, rollouts of new values may not happen simultaneously |
| No concurrent update protocol needed in consumers | Fixed values do not guarantee ongoing compatibility with the external environment |

## 3. When Should You Support Runtime Updates?

*Runtime reload* (*hot reload*) is valuable when changes need quick effect yet **do not require restructuring the entire dependency graph**. Examples include:

- Toggling an existing feature in the application via a feature flag.
- Updating a configurable business threshold after passing appropriate validation and approval workflows.
- Tuning monitoring parameters or throttling limits when services are designed to read parameters at operation start.
- Selecting logging verbosity or updatable retry strategies per contract (with attention to per-task consistency).

Not every change is merely "swapping a field":

| Change | Is Swapping a Snapshot Enough? | Considerations |
| --- | --- | --- |
| Feature flag read per request | **Usually enough** if code supports both branches | Choose at request start and stay consistent throughout the request |
| Maximum rental days limit | Possible, if the use case reads one snapshot per decision | Store the applied revision on the transaction for auditing |
| Seasonal/customer/time-based pricing | **Unlikely**; likely business data | Pricing policy, price-lock timing, and trusted data sources |
| URL of a client with a connection pool | **Not sufficient alone** | Create new client, shift traffic, safely drain/close old client |
| Swapping infrastructure bean/implementation | Often requires updating **object graph** or restart | Scope, in-flight state, rollback capability |
| Rotating credentials | More than assigning a new `String` | Secret protection, client/session rotation, avoiding secret logs |

**Key condition:** Having an external update source such as a file, database, admin UI, or feature flag service **does not mean** business code must connect directly to that source. Configuration enters through an infrastructure adapter and becomes a validated snapshot; consumers know only a **snapshot-reading contract**.

## 4. Architecture: One Stable Object Graph, Multiple Published Snapshots

A testable design:

1. **Composition root** reads configuration at startup, validates it, and creates the initial snapshot.
2. The root creates a `SettingsSource` able to supply the current snapshot.
3. The root injects **`SettingsSource`** into the consumer via constructor injection.
4. A reload adapter (poller, file watcher, or admin command) fetches new data, parses it, and validates it **before publishing**.
5. The snapshot source replaces the **current reference in one atomic operation**.
6. Each request/job reads a snapshot **once at its decision boundary** to avoid mixing values across revisions.

```mermaid
flowchart TB
    Source["External source:<br/>file, remote config, admin"]
    Loader["Configuration adapter:<br/>read / parse / validate"]
    Root["Composition root"]
    Config["SettingsSource<br/>AtomicReference&lt;immutable snapshot&gt;"]
    Consumer["BookingPriceService<br/>constructor injection"]
    Request1["Request A"]
    Request2["Request B"]
    Source --> Loader
    Root -->|create and inject| Config
    Root -->|wire| Consumer
    Loader -->|publish valid snapshot| Config
    Consumer -->|snapshot()| Config
    Request1 -->|quote()| Consumer
    Request2 -->|quote()| Consumer
```

A DI container can help the root create, register, and manage the lifecycles of `SettingsSource` and the reload adapter. However, **containers do not automatically turn every immutable bean into an updatable bean**, and refreshing configuration does not automatically rebuild already-initialized clients or singletons. Framework-specific refresh/rebind mechanisms must be examined individually.

## 5. Complete Java 17 Example: Fixed Snapshot and Runtime Reload

The example simulates a rental pricing quote policy. Here, daily prices and discount rules serve only to **illustrate configuration values**; real commercial systems must define price-lock timing, modification permissions, and records of applied prices.

We have:

- `BookingSettings`: an **immutable record** holding validated values and a `revision`.
- `BookingSettingsSource`: the contract consumers use to read a snapshot.
- `FixedSettingsSource`: holds the startup snapshot, **does not support updates**.
- `ReloadableSettingsSource`: holds an `AtomicReference<BookingSettings>` and allows publishing a complete, valid new snapshot.
- `BookingPriceService`: keeps **a stable reference to the source**, then takes a snapshot **once per `quote` call**.

Save the entire code into `CompositionConfigurationDemo.java`:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public class CompositionConfigurationDemo {
    // An immutable snapshot: a set of values validated together.
    record BookingSettings(
            long revision,
            long dailyPriceVnd,
            int maxDays,
            boolean weeklyDiscountEnabled) {

        BookingSettings {
            if (revision <= 0) {
                throw new IllegalArgumentException(
                        "revision must be positive");
            }
            if (dailyPriceVnd <= 0) {
                throw new IllegalArgumentException(
                        "dailyPriceVnd must be positive");
            }
            if (maxDays < 1 || maxDays > 365) {
                throw new IllegalArgumentException(
                        "maxDays must be between 1 and 365");
            }
        }
    }

    // Consumer does not need to know whether config comes from a file or remote service.
    interface BookingSettingsSource {
        BookingSettings snapshot();
    }

    static final class FixedSettingsSource
            implements BookingSettingsSource {
        private final BookingSettings fixed;

        FixedSettingsSource(BookingSettings fixed) {
            this.fixed = Objects.requireNonNull(fixed, "fixed");
        }

        @Override
        public BookingSettings snapshot() {
            return fixed;
        }
    }

    static final class ReloadableSettingsSource
            implements BookingSettingsSource {
        private final AtomicReference<BookingSettings> current;

        ReloadableSettingsSource(BookingSettings initial) {
            current = new AtomicReference<>(
                    Objects.requireNonNull(initial, "initial"));
        }

        @Override
        public BookingSettings snapshot() {
            return current.get();
        }

        // Only admin/config code at the application boundary calls publish.
        void publish(BookingSettings candidate) {
            Objects.requireNonNull(candidate, "candidate");
            while (true) {
                BookingSettings previous = current.get();
                if (candidate.revision() <= previous.revision()) {
                    throw new IllegalArgumentException(
                            "Revision must increase");
                }
                if (current.compareAndSet(previous, candidate)) {
                    return;
                }
                // Another updater just published; re-read revision
                // and retry so a newer version is not overwritten.
            }
        }
    }

    record Quote(long totalVnd, long settingsRevision) { }

    static final class BookingPriceService {
        private final BookingSettingsSource settingsSource;

        BookingPriceService(BookingSettingsSource settingsSource) {
            this.settingsSource =
                    Objects.requireNonNull(settingsSource, "settingsSource");
        }

        Quote quote(int days) {
            // Pin one snapshot for the entire calculation of one call.
            BookingSettings settings = settingsSource.snapshot();
            if (days < 1 || days > settings.maxDays()) {
                throw new IllegalArgumentException(
                        "Days out of configured range");
            }

            long gross = Math.multiplyExact(
                    settings.dailyPriceVnd(), days);
            long total = days >= 7 && settings.weeklyDiscountEnabled()
                    ? gross - gross / 10
                    : gross;
            return new Quote(total, settings.revision());
        }
    }

    public static void main(String[] args) {
        // Composition root: establish startup snapshot.
        BookingSettings v1 =
                new BookingSettings(1, 500_000L, 30, true);

        // Fixed mode: always keeps v1 for the service's entire lifetime.
        BookingPriceService fixedService = new BookingPriceService(
                new FixedSettingsSource(v1));

        // Reloadable mode: stable source, current snapshot can change.
        ReloadableSettingsSource reloadable =
                new ReloadableSettingsSource(v1);
        BookingPriceService liveService =
                new BookingPriceService(reloadable);

        Quote beforeFixed = fixedService.quote(7);
        Quote beforeLive = liveService.quote(7);
        Quote expectedV1 = new Quote(3_150_000L, 1);

        if (!beforeFixed.equals(expectedV1)
                || !beforeLive.equals(expectedV1)) {
            throw new AssertionError("Wrong initial quote");
        }

        // Admin adapter parsed and validated config set v2.
        BookingSettings v2 =
                new BookingSettings(2, 600_000L, 30, false);
        reloadable.publish(v2);

        // Services are not recreated; only liveService picks up v2.
        Quote afterFixed = fixedService.quote(7);
        Quote afterLive = liveService.quote(7);
        if (!afterFixed.equals(expectedV1)
                || !afterLive.equals(new Quote(4_200_000L, 2))) {
            throw new AssertionError("Reload did not work as expected");
        }

        // Validation fails before publishing: v2 is retained.
        boolean invalidRejected = false;
        try {
            BookingSettings invalid =
                    new BookingSettings(3, -100L, 30, false);
            reloadable.publish(invalid);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }

        // Cannot roll back to an older revision.
        boolean staleRejected = false;
        try {
            reloadable.publish(v1);
        } catch (IllegalArgumentException expected) {
            staleRejected = true;
        }

        if (!invalidRejected
                || !staleRejected
                || reloadable.snapshot().revision() != 2
                || !liveService.quote(7).equals(afterLive)) {
            throw new AssertionError("Invalid reload was accepted");
        }

        System.out.println("Fixed: " + afterFixed.totalVnd()
                + " (revision " + afterFixed.settingsRevision() + ")");
        System.out.println("Live: " + afterLive.totalVnd()
                + " (revision " + afterLive.settingsRevision() + ")");
        System.out.println("Pure Java test: PASS");
    }
}
```

Compile and run:

```bash
javac CompositionConfigurationDemo.java
java CompositionConfigurationDemo
```

Expected output:

```text
Fixed: 3150000 (revision 1)
Live: 4200000 (revision 2)
Pure Java test: PASS
```

With 7 days at `500_000` VND/day, the initial gross is `3_500_000` VND; with a 10% discount it becomes **3,150,000 VND**. After updating to `600_000` VND/day and disabling the discount, the total is **4,200,000 VND**. `fixedService` stays on v1; `liveService` picks up v2 at the start of `quote` calls after the update.

**Important:** `BookingPriceService` knows only `BookingSettingsSource` and has no `if (isReloadable)`. The two configuration-delivery modes are chosen at the **composition root**, not inside business code. Tests can instantiate `FixedSettingsSource` or a fake returning a deterministic snapshot, completely without a DI container.

## 6. Why Replace the Whole Snapshot with `AtomicReference`?

If updating values independently:

```java
// Illustrates a risky design.
class MutableSettings {
    volatile long dailyPriceVnd = 500_000L;
    volatile int maxDays = 30;
    volatile boolean weeklyDiscount = true;
}

// An admin thread updates sequentially:
settings.dailyPriceVnd = 600_000L;
settings.weeklyDiscount = false;
```

A request-handling thread can read the new `dailyPriceVnd` alongside the old `weeklyDiscount`. `volatile` ensures visibility/ordering properties for each individual field access, **not turning two assignments into one atomic transaction**.

By contrast, `AtomicReference` holds a **reference to an immutable snapshot**:

```java
BookingSettings old = current.get();
BookingSettings updated = parseAndValidate(raw);
current.compareAndSet(old, updated);
```

A single `get()` returns a reference to **a complete set of values**. Consumers can never see a "new price with old discount" snapshot because both are fields of the same immutable object created before publication.

In `ReloadableSettingsSource.publish`:

1. `candidate` is already constructed and validated inside `BookingSettings`'s constructor.
2. The method checks that the revision is **greater than the published revision**.
3. `compareAndSet` replaces the snapshot only if no other updater replaced the version it read earlier.
4. If CAS fails due to a concurrent update, the method re-reads state and rechecks revision ordering.

Using CAS here prevents an **older-version update from overwriting a newer version** even with multiple competing updaters. In real systems, revisions must be managed by a trusted configuration source, and coordination is needed if multiple sources have write authority. **Atomic publication is not distributed transactions**; it does not guarantee all processes receive configuration simultaneously, nor does it replace cross-field validation or update access control.

### Never Put Side Effects Inside a CAS Loop

If you put email sending, opening a connection, or updating a database inside the `while` loop before `compareAndSet`, a failed CAS can trigger side effects repeatedly. Construct the validated candidate outside the loop, perform only the atomic publication inside the loop, and handle side effects or resource transitions in a separate coordination step capable of handling failures.

## 7. Consistency Within a Request or Long-Running Job

A more important question than "can it reload?" is: **at what point must an operation observe configuration?**

Suppose a request runs three steps: check day limits, compute price, confirm booking. If each step reads the config source separately:

```text
T1: validate day count with revision=1
T2: configuration publishes revision=2
T3: calculate price with revision=2
T4: persist order, unclear which values were applied
```

A single request may combine policies from two revisions. The simpler approach is to **capture one snapshot at the start of the unit of work** and pass it to every related step:

```java
// At the request/job boundary:
BookingSettings settingsForThisRequest = settingsSource.snapshot();

// Pass the same snapshot into the request's calculation steps:
validateBookingDays(days, settingsForThisRequest);
long total = calculateTotal(days, settingsForThisRequest);
storeQuote(total, settingsForThisRequest.revision());
```

The methods `validateBookingDays`, `calculateTotal`, and `storeQuote` above are **structural illustrations**, not a standalone program. `BookingPriceService.quote` in the complete example applies the principle of capturing one snapshot per invocation.

For long-running requests or jobs, you can choose:

- **Per-call snapshot:** changes take effect on subsequent calls without disrupting in-flight calculations.
- **Per-request/job snapshot:** all steps of the same job keep one revision until completion.
- **Re-read at checkpoints:** suitable for control signals like an emergency stop command, when semantics allow in-flight tasks to react immediately.

There is no single choice for every kind of configuration. For price quotes, consider **price-lock timing** and **storing the committed price** in transaction data; storing only a revision may be insufficient if historical sources can change or be deleted. For safety rules, sometimes new configuration must take effect immediately even mid-job, requiring a more explicit handling protocol than per-job snapshots.

## 8. Reload Pipeline: Parse, Validate, Publish, Observe, and Rollback

A reliable reload pipeline should have these steps:

```mermaid
flowchart TD
    Event["New config version arrives"]
    Parse["Read and parse into candidate"]
    Validate{"Candidate valid?"}
    Reconfig{"Need new/swapped resources?"}
    Prepare["Prepare new resources<br/>and check readiness"]
    Swap["Publish snapshot / swap routing<br/>via consistent protocol"]
    Observe["Log revision, audit,<br/>metrics, and monitoring"]
    Reject["Reject update<br/>keep current config"]
    Cleanup["Drain work on old resources<br/>and close when safe"]
    Event --> Parse --> Validate
    Validate -->|No| Reject
    Validate -->|Yes| Reconfig
    Reconfig -->|No| Swap
    Reconfig -->|Yes| Prepare --> Swap
    Swap --> Observe
    Swap --> Cleanup
```

For **value-only** updates, `publish` can be an `AtomicReference` swap. For updates **requiring new clients/pools**, publishing the snapshot and shifting routing between old and new resources is harder. You must ensure requests currently using the old client do not have resources closed underneath them while new requests route to the new client. Ref-counting, leases, or draining may be needed; **a single `AtomicReference` does not solve resource ownership**.

### Policy When Updates Fail

- **Keep the last known valid configuration** when candidate parsing/validation fails; never publish a half-baked state.
- **Report failures clearly** via logs/metrics (without secrets), recording revision, source, and cause; alert if the active config becomes stale.
- **Choose fail-open vs. fail-closed by risk:** failing to update a UI theme color differs from failing to update a security policy. Never default to keeping the old version if doing so violates safety requirements.
- **Ordered rollback:** under a monotonically increasing revision model, "reverting to an old value" should be published as a **newer revision**, not by overwriting with an older snapshot bearing a lower revision number.
- **Account for multiple instances:** each JVM has its own memory and config feed. One instance receiving a new revision does not prove other instances have received the same revision.

## 9. Which Configuration Belongs in the Composition Root?

The composition root is the natural place to centralize initial configuration handling and choose the update architecture. We can divide it into groups:

| Configuration Group | How Supplied to Consumer | Where Created/Read | When Changed |
| --- | --- | --- | --- |
| **Composition config** | Inject immutable objects and constructed adapters | Startup/composition root | Usually restart or controlled graph replacement |
| **Reloadable operational values** | Inject `SettingsSource` / snapshot-returning port | Root creates source; admin adapter updates | Upon publishing a valid new revision |
| **Transactional business data** | Via appropriate repository/domain service | Inside use case, under transaction policy | Per business rules, not treated as global config |
| **Secrets/tokens** | Via secure provisioning and appropriate client/adapter | Root or infrastructure adapter | Per secret rotation protocol, without widespread copying |

Reading environment variables on every operation:

```java
// Anti-pattern when repeated on every request:
int maxDays = Integer.parseInt(
        System.getenv().getOrDefault("BOOKING_MAX_DAYS", "30"));
```

couples business logic to the environment, makes test inputs hard to construct, and offers no guarantee on all platforms that changing external environment config alters returned values as desired. Better practice is parsing and validating **at the boundary** and providing snapshots to consumers; when updates are needed, build an explicit **reload pipeline**.

Bootstrap example:

```java
// Structural example in the composition root:
String rawDays = System.getenv().getOrDefault(
        "BOOKING_MAX_DAYS", "30");
int maxDays = Integer.parseInt(rawDays);
BookingSettings settings = new BookingSettings(
        1, 500_000L, maxDays, true);

BookingSettingsSource source = new FixedSettingsSource(settings);
BookingPriceService service = new BookingPriceService(source);
```

With multiple configuration sources (files, environment, command line, remote services), you need **precedence rules** and provenance tracking for the selected values. Do not pass a global config map containing sensitive information into every service just so they can look up keys by name.

## 10. Scope, Lifecycle, and Update Management

Both models require scope decisions:

| Component | Recommended Scope by Requirement | Lifecycle Responsibility |
| --- | --- | --- |
| Immutable snapshot | Shareable within the same process | No `close()` needed when holding values only |
| `FixedSettingsSource` | Application graph | No resources to close |
| `ReloadableSettingsSource` | Typically application graph | Publishes snapshots, retains current version |
| Config watcher/poller | Host process or explicit managed scope | Stop polling/listeners and thread pools on shutdown |
| Client/pool replaced on reload | Dedicated owner | Shift new requests, wait for in-flight requests, close old resources |
| In-flight request/job | Per execution | Hold appropriate snapshot across the entire unit of work |

A `BookingPriceService` instance can be shared if it **stores no per-request data in fields** and its dependencies support concurrent access. In the example, `AtomicReference` guarantees consistent snapshot publication; it **does not automatically make** auxiliary behaviors like opening clients, writing audits, or summing totals across transactions atomic.

When using a DI container, `SettingsSource` can be registered as a shared bean, injected via constructor, and its watcher managed with lifecycle callbacks. Still, a bean with a `final BookingSettings settings` field created at startup **does not update its field** merely because the container reloads a property file. If a framework supports refresh scopes/proxies, check when beans are recreated, how they synchronize with in-flight requests, and who closes old instances.

## 11. Testing Without a Container

Minimum test scenarios should cover:

| Scenario | What to Prove |
| --- | --- |
| **Fixed config** | Source always returns the same snapshot even after other sources change |
| **Dynamic config** | Consumer sees the new revision on calls after publish |
| **Invalid candidate** | Invalid values are rejected before publishing; old revision is preserved |
| **Stale update** | Lower or non-increasing revision is rejected |
| **Per-calculation consistency** | One `quote` call uses one revision for both validation and pricing |
| **Concurrency** | Reading snapshots never observes half-updated fields; multithreaded tests needed in real systems |
| **Resource rotation** | When clients/pools are swapped, the old client closes only after no consumer still uses it |

Additional plain Java test snippet:

```java
// Can be placed inside the same CompositionConfigurationDemo class.
BookingSettings first =
        new BookingSettings(1, 100_000L, 10, true);
ReloadableSettingsSource source =
        new ReloadableSettingsSource(first);

BookingSettings heldByOldRequest = source.snapshot();
source.publish(new BookingSettings(2, 200_000L, 20, false));
BookingSettings seenByNewRequest = source.snapshot();

if (heldByOldRequest.revision() != 1
        || heldByOldRequest.dailyPriceVnd() != 100_000L
        || seenByNewRequest.revision() != 2
        || seenByNewRequest.dailyPriceVnd() != 200_000L) {
    throw new AssertionError("Snapshots must not be mutated");
}
```

This snippet illustrates that **the old snapshot remains a valid, unmutated object**, while new consumers observe the new snapshot. You do not need an HTTP server, watcher, or DI container to verify this property.

## 12. Common Mistakes

| Mistake | Why It Is a Problem | Fix |
| --- | --- | --- |
| "Changing a property updates injected beans automatically." | Beans may hold values captured at startup | Design a reloadable source or proper bean recreation flow |
| Updating individual `volatile` fields | Requests can observe values from mixed revisions | Replace the whole immutable snapshot via one atomic reference |
| Reading the source multiple times within one calculation | One operation can mix two revisions | Capture snapshot once and pass it through related steps |
| Injecting request data as singleton config | State leaks across users/requests | Pass data per call or use request scope |
| Skipping validation before publishing | Invalid configuration enters running requests | Parse/validate candidate before replacing current value |
| Allowing old revisions to overwrite newer ones | Lost updates or uncontrolled rollback | Enforce ordering rules and proper publication checks |
| Changing an endpoint string while old client remains | Client keeps calling the old endpoint | Swap client/adapter per lifecycle and transition safely |
| Closing old pool immediately on reload | In-flight requests using the pool fail | Stop issuing new leases, drain work, and close safely |
| Pushing all dynamic values into config | Confuses business data with deployment settings | Use repositories/domain models for transactional info |
| Using reload to bypass change control | Hard to audit or causes drift across processes | Track revisions, update permissions, monitoring, and controlled rollbacks |

## 13. Exercises and Self-Check Questions

### Exercise 1 — Choosing Configuration Type

For each value below, explain whether it should be fixed at bootstrap, updated as a runtime snapshot, or handled as business data: DB address, timeout duration, feature flag, available vehicle count, contract rental rate, maximum day limit, and credentials. Analyze **risk level, blast radius, and involved resources** rather than just assigning labels.

### Exercise 2 — Immutable Configuration

Run `CompositionConfigurationDemo.java` and explain why `fixedService` still has `revision=1` after calling `reloadable.publish(v2)`. Replace `FixedSettingsSource` with a configuration injected directly into another service and compare constructor clarity.

### Exercise 3 — Runtime-Updated Configuration

Add revision 3, adjust `maxDays`, and verify whether a `quote(31)` call is rejected or accepted under the active revision. Try publishing a candidate with `revision=2` again and verify the source retains the latest revision.

### Exercise 4 — Consistency

Imagine an order goes through `validate -> quote -> save` while configuration updates mid-way. Write pseudocode that captures one `BookingSettings` at the request boundary and passes it to all three steps. Discuss storing **locked price** and **revision** in order data.

### Exercise 5 — Replacing Resources on Reload

Suppose changing an external service URL requires creating a new HTTP client. Sketch the sequence: prepare client, check readiness, publish new client, stop routing work to old client, wait for in-flight requests, and close old client. Show why `AtomicReference<String> endpoint` **is not sufficient on its own**.

### Exercise 6 — Testing Multiple Updaters

Design a test with two tasks attempting to publish revision 3 and revision 4. Explain why `compareAndSet` and revision checks prevent a lower revision from overwriting a higher one, yet **do not prove** all processes in a distributed system are already on revision 4.

### Self-Check Questions

- Can an immutable `record` configuration object be part of a runtime-updated configuration system?
- Why does `final BookingSettings settings` differ from `final BookingSettingsSource source` in observing updates?
- Does putting `volatile` on individual fields make multiple assignments one atomic update?
- If the application receives an invalid candidate, should it update partial fields or keep the old snapshot? Are there safety-policy exceptions to consider?
- How do you prevent a request from mixing rules across multiple revisions?
- Why does reloading a property not automatically rebuild already-created JDBC/HTTP clients?
- When using a DI container, who is still responsible for defining scope, resource ownership, and reload policies?

**Immutable configuration** gives the startup graph a clear, low-volatility, easily testable state. **Runtime-updated configuration** enables controlled behavioral changes, yet requires valid snapshots, atomic publication, application-timing policies, and lifecycle management for accompanying resources. This choice should be made at the **composition root**: inject fixed values when sufficient, inject a snapshot source with a clear contract when reload is truly needed, and keep use cases independent of reading files, environment variables, or DI containers.
