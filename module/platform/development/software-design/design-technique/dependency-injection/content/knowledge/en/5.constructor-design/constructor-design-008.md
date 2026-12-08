# Optional Dependencies and Intentional Default Choices

In **Dependency Injection (DI)**, a constructor usually expresses what an object **needs to function properly**. However, not every collaborator is always mandatory: a service might record extra metrics when monitoring is enabled, enrich information with an optional service, or use a default policy when callers do not supply custom configuration.

The hard part is not how to write a nullable parameter. The hard part is **deciding when the absence of a dependency is genuinely valid and how the object must behave when it is absent**. A carelessly chosen default can let the program keep running while silently skipping an important responsibility.

This lesson belongs to the **Constructor Design** part of the **Dependency Injection** module. We will practice in plain Java: distinguishing required vs. optional dependencies, designing overloads and default objects, keeping *composition root* boundaries clear, testing both with and without dependencies, and examining scope and lifecycle before using a DI container.

## 1. What Makes a Dependency *Truly* Optional?

A dependency is **required** if without it the object cannot fulfill its declared contract properly. A dependency should be called **optional** only when its absence already has **valid, well-defined semantics**.

For example, an `OrderService` might need:

- `OrderRepository` to save orders: **required**. If the order cannot be saved, placing the order fails; replacing the repository with an object that ignores `save` produces wrong results.
- `MetricsRecorder` to count placed orders: **potentially optional** if the product contract allows running without collecting metrics. When measurement is disabled, the default behavior can be *do not record metrics*.
- `AuditTrail` to write audit logs for regulatory compliance: **required** if the system requires every order to leave an audit trail. Using `NoOpAuditTrail` when audit is unconfigured hides a configuration error rather than providing DI flexibility.

Optionality is a **contract and business decision**, not a property of a Java type. The very same `Notifier` might be optional in an internal utility yet required in a system obligated to send transaction confirmations.

| Situation | Can the dependency be absent? | Behavior to clarify |
| --- | --- | --- |
| Performance metrics unconfigured in a learning environment | Yes, if measurement is not part of the required contract | Intentionally skip recording metrics |
| No repository to persist orders | No | Reject creating `OrderService` right at wiring time |
| Payment gateway unconfigured for real checkout | No | Fail with a configuration error instead of faking a successful charge |
| Secondary data enricher unavailable | Possibly | Return base data; contract must state enrichment info may be absent |
| Mandatory audit logging system missing | No | Do not start audit-requiring features when unconfigured |

**Decision question:** "If the dependency is absent, what behavior remains valid under the contract?" If you cannot answer concretely, do not mark the dependency optional yet.

## 2. Why `null` Is Not a Good Default Design

Easy to write yet confusing to use is letting a constructor parameter be `null`:

```java
// Illustrates a design prone to ambiguity.
final class OrderService {
    private final OrderRepository repository;
    private final MetricsRecorder metrics;

    OrderService(OrderRepository repository, MetricsRecorder metrics) {
        this.repository = repository;
        this.metrics = metrics; // Is null accepted or an error?
    }

    void place(Order order) {
        repository.save(order);
        if (metrics != null) {
            metrics.increment("orders.placed");
        }
    }
}
```

This design embeds an important configuration rule inside an `if (metrics != null)` branch deep in business logic. Callers must guess whether `null` means "metrics disabled," "unconfigured," or a programming bug. Across multiple methods, `null` checks get duplicated or forgotten.

Another variant worth examining:

```java
// Avoids repeating null checks, yet the API still uses null to encode intent.
this.metrics = metrics == null ? MetricsRecorder.NO_OP : metrics;
```

That snippet may work technically, yet if someone accidentally passes `null` due to miswiring, that bug gets silently turned into "metrics off." It is better to **have an explicit default path** and **reject `null` in the full-argument constructor**.

## 3. Two Constructors: One Default and One Explicitly Configured

If **the absence of metrics is a valid mode**, constructor overloading can clearly express both ways to instantiate the object:

```java
final class OrderService {
    private final OrderRepository repository;
    private final MetricsRecorder metrics;

    // Published default mode: do not record metrics.
    OrderService(OrderRepository repository) {
        this(repository, MetricsRecorder.NO_OP);
    }

    // Explicitly configured mode: requires non-null metrics.
    OrderService(OrderRepository repository, MetricsRecorder metrics) {
        this.repository = java.util.Objects.requireNonNull(
                repository, "repository");
        this.metrics = java.util.Objects.requireNonNull(
                metrics, "metrics");
    }

    void place(Order order) {
        repository.save(order);
        metrics.increment("orders.placed");
    }
}
```

In this example, `MetricsRecorder.NO_OP` is an implementation of `MetricsRecorder` that does nothing; we will define it fully in the hands-on section. The two constructors express two choices:

```java
// Intentionally chooses mode without metric collection.
OrderService withoutMetrics = new OrderService(repository);

// Intentionally supplies a metric-collecting collaborator.
OrderService withMetrics = new OrderService(repository, metricsRecorder);
```

Business logic in `place` interacts solely with the **`MetricsRecorder` contract**, needing no `null` branching. Passing `null` to the two-argument constructor fails right at object creation. If `repository` is missing, **both constructors** refuse instantiation.

### Why Prefer One Canonical Constructor?

The one-argument constructor calls `this(repository, MetricsRecorder.NO_OP)`; the two-argument constructor is the **only place** validating arguments and assigning `final` fields. This is **constructor chaining**, which avoids duplicating initialization logic and ensures all construction paths uphold the same invariants.

If a class has three or four optional dependencies, creating overloads for every combination explodes quickly. In that case, consider a configuration object, a builder, or letting the composition root supply all dependencies instead of adding dozens of constructors with hard-to-remember argument orders.

## 4. The Null Object Pattern: A Default with Clear Behavior

A **Null Object** is an implementation conforming to the same interface as a real collaborator, representing "do not perform the side task." For example:

```java
@FunctionalInterface
interface MetricsRecorder {
    void increment(String metricName);

    MetricsRecorder NO_OP = metricName -> { };
}
```

`NO_OP` can be used anywhere a `MetricsRecorder` is accepted; callers and services need no `if` branches to distinguish modes. This implementation **holds no state**, so sharing a single instance is appropriate for this specific example.

However, **a Null Object is safe only when "do nothing" is a valid outcome**. Never build a `NoOpPaymentGateway` that pretends payments succeeded or a `NoOpAuditTrail` that silently drops mandatory audit records. For critical dependencies, the right design is **fail fast**: demand a valid object before running business logic.

Comparing several default options:

| Default approach | When appropriate | Risk if misused |
| --- | --- | --- |
| `MetricsRecorder.NO_OP` | Recording metrics is permitted to be completely disabled | Assuming the app is always collecting metrics |
| Conservative implementation, e.g., `RetryPolicy.noRetry()` | No retry is an agreed valid policy | Missing mandatory retry behavior; policy unsuitable for error type |
| Selecting a concrete timeout at configuration site | A reasonable, published value exists | Default becomes outdated or diverges across environments |
| No default, injection required | Missing dependency violates the contract | Requires complete wiring before running, though errors surface early |

None of the options in the table is universally right for every system. Base your choice on the contract and operational requirements.

## 5. Complete Java 17 Example: Two Wiring Modes and Tests

The following example runs standalone with JDK 17 or later. `OrderRepository` is always required; `MetricsRecorder` has a clearly defined default mode; plain Java test doubles verify both modes and construction failures.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Order(String id, int quantity) {
    Order {
        Objects.requireNonNull(id, "id");
        if (id.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

@FunctionalInterface
interface OrderRepository {
    void save(Order order);
}

@FunctionalInterface
interface MetricsRecorder {
    void increment(String metricName);

    // Permitted not to record metrics if the system chooses this mode.
    MetricsRecorder NO_OP = metricName -> { };
}

final class OrderService {
    private final OrderRepository repository;
    private final MetricsRecorder metrics;

    OrderService(OrderRepository repository) {
        this(repository, MetricsRecorder.NO_OP);
    }

    OrderService(OrderRepository repository, MetricsRecorder metrics) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.metrics = Objects.requireNonNull(metrics, "metrics");
    }

    void place(Order order) {
        Objects.requireNonNull(order, "order");
        repository.save(order);
        metrics.increment("orders.placed");
    }
}

public class Main {
    public static void main(String[] args) {
        List<Order> saved = new ArrayList<>();
        List<String> metrics = new ArrayList<>();

        // Test double: saves to a list instead of a real database.
        OrderRepository repository = saved::add;

        // Metric-collecting mode: pass collaborator from outside.
        OrderService observed = new OrderService(repository, metrics::add);
        observed.place(new Order("O-101", 2));

        // Default mode chosen via overload: no metrics collected.
        OrderService quiet = new OrderService(repository);
        quiet.place(new Order("O-102", 1));

        check(saved.equals(List.of(
                new Order("O-101", 2), new Order("O-102", 1))),
                "Both orders must be saved");
        check(metrics.equals(List.of("orders.placed")),
                "Only the call with a real recorder should emit a metric");

        // Explicitly passing null to the two-argument overload is a configuration error.
        boolean rejectedNull = false;
        try {
            new OrderService(repository, null);
        } catch (NullPointerException expected) {
            rejectedNull = true;
        }
        check(rejectedNull, "Constructor must reject null metrics");

        // Order save failure happens before recording metrics.
        List<String> metricsAfterFailure = new ArrayList<>();
        OrderRepository failingRepository = order -> {
            throw new IllegalStateException("Storage unavailable");
        };

        boolean storageFailed = false;
        try {
            new OrderService(failingRepository, metricsAfterFailure::add)
                    .place(new Order("O-103", 3));
        } catch (IllegalStateException expected) {
            storageFailed = true;
        }
        check(storageFailed, "Save error must propagate");
        check(metricsAfterFailure.isEmpty(),
                "Must not record metric when order save fails");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Save into `Main.java` and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
PASS
```

The example verifies four distinct behaviors: the required repository still saves orders in both modes; the injected recorder records metrics; the default option emits no metrics; explicitly passing `null` is not treated as "pick a mode automatically." Additionally, when the repository throws an error, the service never proceeds to record a metric.

**Limit to understand:** if saving succeeds yet `metrics.increment(...)` throws an exception, `place` also throws even though the order was saved. Whether metric recording is allowed to fail an operation is a **separate error policy** that must be decided independently. Do not silently swallow all exceptions inside `OrderService` merely because `MetricsRecorder` is called optional. If *best-effort* metric collection is required, design an adapter with an explicit error-handling policy at the metrics boundary and test that policy.

## 6. Defaults in the Constructor or in the Composition Root?

Both locations can be valid, carrying different levels of commitment.

### Approach A: Constructor Publishes a Stable Default

```java
// Caller need not know recorder details when accepting the default mode.
OrderService service = new OrderService(repository);
```

Suitable when **not recording metrics is a stable, documented default mode** acceptable to every caller using the one-argument constructor. A constructor overload is part of the public API: if the default later switches from `NO_OP` to a real recorder, call sites invoking the one-argument overload change behavior even without editing their code.

### Approach B: Composition Root Decides Every Mode

```java
// Wiring illustration: productionRecorder was created in bootstrap layer.
MetricsRecorder recorder = metricsEnabled
        ? productionRecorder
        : MetricsRecorder.NO_OP;

OrderService service = new OrderService(repository, recorder);
```

In this approach, `OrderService` needs only the two-argument constructor and always demands a non-null `MetricsRecorder`. The **toggle for enabling/disabling metrics** lives in the *composition root* (typically `main`, bootstrap, or app configuration), which knows the deployment environment. This fits especially well when each environment must choose its mode explicitly.

```mermaid
flowchart TD
    Config["Application config"] --> Root["Composition root"]
    Root -->|"create"| Repo["OrderRepository"]
    Root --> Choice{"Enable metrics?"}
    Choice -->|"Yes"| Real["Real MetricsRecorder"]
    Choice -->|"No"| NoOp["MetricsRecorder.NO_OP"]
    Repo --> Service["OrderService"]
    Real --> Service
    NoOp --> Service
```

**Practical rule:** if a default choice is an API-level commitment of the object itself, a constructor overload can work well. If the choice depends on environment, tenant, operational policy, or deployment settings, move that decision to the composition root and inject the chosen dependency.

Do not place logic that reads environment variables, opens network connections, or picks implementations by profile inside a business constructor:

```java
// Avoid letting the service decide dependencies from the runtime environment.
this.metrics = System.getenv("ENABLE_METRICS") != null
        ? new NetworkMetricsRecorder(/* ... */)
        : MetricsRecorder.NO_OP;
```

`NetworkMetricsRecorder` here is an illustrative name. Writing it this way couples `OrderService` to the environment, a concrete implementation, and resource lifecycles, while making unit tests hard to control. If a default requires opening connections, allocating executors, or closing resources, the **composition root** is usually a far better place to create and own it.

## 7. Distinguishing Defaults for *Dependencies* from Defaults for *Configuration Values*

Not every parameter with a default value is an injectable dependency. For example, `Duration timeout`, retry counts, display language, or batch size are typically **configuration values**. They still need clear design, yet you do not need to create interfaces just to represent values.

```java
import java.time.Duration;
import java.util.Objects;

record ClientOptions(Duration timeout, int maxRetries) {
    ClientOptions {
        Objects.requireNonNull(timeout, "timeout");
        if (timeout.isZero() || timeout.isNegative() || maxRetries < 0) {
            throw new IllegalArgumentException("Invalid client options");
        }
    }

    static ClientOptions defaults() {
        return new ClientOptions(Duration.ofSeconds(3), 0);
    }
}
```

This snippet illustrates a standalone configuration type, not something to paste into `Main.java` in section 5. `ClientOptions.defaults()` states **precisely** that the timeout is three seconds and default retries are zero. These values are examples only; real applications must pick numbers based on service characteristics and operational SLAs rather than copying blindly.

If a client accepts `ClientOptions` in its constructor, you can offer `new Client(options)` or `new Client(ClientOptions.defaults())`; what matters is that default values are named, validated, and easily replaced by explicit configuration.

### When to Use a Configuration Object or Builder?

When multiple parameters together describe *one configuration group*, a record like `ClientOptions` avoids hard-to-read constructors like `Client(Duration, int, boolean, int, ...)`. A builder can help when there are many options, several genuinely optional fields, and named setters improve readability. Yet a builder does not turn required dependencies into optional ones: `build()` must still validate all required conditions.

Avoid creating an "options bag" stuffed with unrelated repositories, connection pools, event publishers, timeouts, and booleans. Dependencies with distinct responsibilities should be declared transparently; configuration objects help only when values genuinely belong to one concept.

## 8. `Optional<T>`, `null`, and Overloads: Which Is Most Readable?

In Java, `Optional<T>` expresses a value that *may or may not be present* in certain APIs. It is not automatically the best choice for every constructor parameter or dependency field.

| Representation | Advantages | Trade-offs |
| --- | --- | --- |
| Overloads `OrderService(repo)` and `OrderService(repo, recorder)` | Explicit API for default mode, readable at call sites | Overload count grows rapidly if many options exist |
| Full constructor `OrderService(repo, recorder)` injecting `NO_OP` at composition root | No missing-dependency state, clear wiring | Wiring site must select every mode |
| `Optional<MetricsRecorder>` parameter | Type system expresses possible absence | Callers must wrap in `Optional`; verbose API; still must define absent behavior |
| Allowing `null` | Less code at call sites | Easy to confuse absent value with miswiring; weaker contract clarity |
| Setter to add after creation | Can reconfigure at runtime | Object may be left unconfigured; harder to reason about sharing and concurrency |

You do not have to ban `Optional` from constructors outright, yet when a valid default is already represented by a Null Object or an overload, `Optional<MetricsRecorder>` rarely improves clarity. Specifically, **`Optional.empty()` does not say what the default behavior is**; it only states that the value is absent.

Conversely, when **absence itself is domain data** (for example, a search result that may not exist), `Optional` has its own natural purpose. Do not confuse modeling potentially absent domain data with managing an optional collaborator in a constructor.

## 9. Scope, Lifecycle, and Silent Default Pitfalls

DI separates **using** a dependency from **creating and wiring** it, yet constructor overloading or a Null Object alone does not determine the scope and lifecycle of every implementation.

1. **Stateless No-Op:** `MetricsRecorder.NO_OP` in the example holds no data so it can be shared safely; that conclusion does not apply automatically to every implementation of the interface.
2. **Resource-holding implementations:** a recorder using sockets, an HTTP client, a thread pool, or files may need explicit closing rules. If the composition root creates it, the composition root is usually responsible for coordinating shutdown after services stop using it.
3. **Per-request stateful dependencies:** do not hide one in a singleton field just because a default overload exists. It may need to be passed per call or created in an appropriate scope.
4. **Defaults can change observable behavior:** swapping `NO_OP` for a real recorder can introduce I/O, latency, or new failure modes. Treat changing a default as an observable contract change worth testing.

More importantly, **"optional" does not mean "allowed to fail silently."** A dependency may be optional *at construction*, yet once a caller intentionally enables it, whether a metric-recording error should fail the request still requires an explicit policy. Likewise, a missing required dependency should fail early rather than being replaced with a dummy implementation just to let the app boot.

## 10. Design Mistakes to Avoid

### 10.1. Using a No-Op to Mask Misconfiguration

```java
// WRONG if saving orders is a mandatory responsibility of the service.
OrderRepository noOpRepository = order -> { };
OrderService service = new OrderService(noOpRepository);
```

`place` appears to succeed yet the order is never saved. That is not a safe default for a repository. Never turn missing critical dependencies into fake successes.

### 10.2. Environment-Dependent Defaults Hidden in Constructors

A service reading `System.getenv(...)` itself, creating adapters, and switching modes based on environment variables makes test results, resource lifecycles, and wiring hard to observe. Move adapter selection to the composition root.

### 10.3. Accepting `null` to Save One Overload

If two valid construction modes are needed, provide two expressive ways to construct the object. The two-argument constructor should reject `null` to catch misassignments from outside.

### 10.4. Creating Too Many Constructors Just to Cover Every Combination

For instance, a service with three independent flags `metrics`, `tracing`, and `cache` yields many on/off combinations. Do not rush to write a constructor for every combination. Keep a single full constructor and let the composition root pass the appropriate implementations, or group related **configuration values** into a dedicated type.

### 10.5. Changing Defaults Without Updating Tests and Docs

Changing a default can directly alter the behavior of dozens of service instantiation sites. Name default values clearly, test both a default path and a custom path; whenever the contract changes, update call sites and documentation.

## 11. Practice Exercises

**Exercise 1 — Classify dependencies.** `CheckoutService` has mandatory `PaymentGateway` and `AuditTrail`, plus `PerformanceMetrics` that can be disabled. Choose which is allowed to have a No-Op default. Explain in terms of the system contract rather than whether an interface exists.

**Exercise 2 — Refactor a constructor.** An `ExportService` receives `DocumentRepository` and `MetricsRecorder`, currently accepting `null` for both. Make the repository mandatory, add an overload selecting `MetricsRecorder.NO_OP`, and validate parameters with `Objects.requireNonNull` in the full constructor.

**Exercise 3 — Choose where the default lives.** One deployment enables metrics while another disables them; both share the same `OrderService` code. Compare letting `OrderService` read environment config vs. letting the composition root choose the recorder and inject it. Explain the impact on unit tests and resource lifecycles.

**Exercise 4 — Test metric failures.** Using the section 5 example, create a `MetricsRecorder` that always throws `IllegalStateException`. Observe that the repository already saved the order before the exception was thrown. Propose an appropriate error-handling policy for a hypothetical application and decide which layer should enforce it.

## 12. Comprehension Self-Check

**Question 1.** Why should `repository` not be optional in `OrderService`? Because placing an order promises to persist data; without a repository, the contract cannot be fulfilled.

**Question 2.** Is `MetricsRecorder.NO_OP` itself DI? By itself it is an implementation. Supplying this instance from outside, or selecting it via a constructor overload that delegates to the full constructor, is a way of organizing dependencies; the core of DI lies in the service using a provided collaborator instead of creating infrastructure adapters itself.

**Question 3.** Can a default used across all environments be changed without affecting callers? Not safely assumed. Changing a default can change I/O, thrown errors, latency, or outputs, so treat it as a change to observable behavior.

**Question 4.** Should `Optional<AuditTrail>` be used to handle a missing required audit trail? No. `Optional` only represents a value that may be absent; it does not make a missing mandatory collaborator valid.

**Question 5.** If metrics are optional, is `metrics.increment` allowed to throw errors? That is a separate error-policy decision. A constructor choosing enabled/disabled measurement modes does not automatically define what the application should do when an enabled recorder fails.

## Takeaways

- An **optional dependency** is truly optional only when the system defines a concrete, valid behavior when it is omitted.
- **Required dependencies** must be validated upon initialization; never use `null` or No-Op to mask missing essential functionality.
- **Constructor overloads** can publish a stable default; **Null Object** expresses a "do nothing" mode when that mode has clear business meaning.
- If a mode depends on environment or deployment settings, letting the **composition root** choose the implementation and inject it keeps wiring boundaries transparent.
- Defaults must account for **contracts, failure behavior, scope, lifecycle, and impact of change**. A good constructor helps readers see what is mandatory and what is an intentional choice, even before using a DI container.
