# Tracking Errors and Variant Information at the Point of Product Creation to Support Operations

In the **Abstract Factory** design pattern, a concrete factory creates products belonging to the same family, such as `LightButton` and `LightCheckbox` for the Light family or `DarkButton` and `DarkCheckbox` for the Dark family. Business code typically sees only `Button`, `Checkbox`, and `GuiFactory`. This abstraction enables swapping product families, yet at the same time makes it difficult for operators to know **which family was selected, which variant was actually created, and where an error occurred** if the system does not record appropriate information.

This lesson from the **Architecture Integration** chapter explains how to add *observability* **at the product-creation boundary**. We will distinguish factory-selection events from product-creation events, design structured tracking data, use a **decorator** to record successes/failures and verify variants, and protect business code from direct dependencies on logging or tracing infrastructure.

The goal is having enough evidence to answer operational questions such as: "Why is the screen using the Dark UI?", "Which family failed during Checkbox creation?", "Did a new factory version increase initialization errors?", and "Are the two products just created truly from the same family?".

## 1. Identifying Observation Points in the Abstract Factory Lifecycle

An application may support Light, Dark, and HighContrast families. Each family implements two **product types**:

| Product family | Button | Checkbox | Concrete factory |
| --- | --- | --- | --- |
| Light | LightButton | LightCheckbox | LightGuiFactory |
| Dark | DarkButton | DarkCheckbox | DarkGuiFactory |
| HighContrast | HighContrastButton | HighContrastCheckbox | HighContrastGuiFactory |

The initialization process should be viewed as **four distinct phases**:

1. **Reading and validating configuration:** which family is requested, such as `ui.theme=dark`?
2. **Selecting or constructing the factory:** was a matching concrete factory found; is the factory properly configured?
3. **Creating each product:** did `createButton()` and `createCheckbox()` succeed, how long did they take, and which variant did they return?
4. **Using the product:** did `render()`, `press()`, or business operations on the product succeed?

**The product-creation point only observes phase 3 directly.** A decorator wrapping `GuiFactory` will not automatically see a wrong-factory-name error in phase 2 if that event occurred **before the decorator was constructed**. Nor will it automatically know about errors occurring later inside `Button.render()` during phase 4. Instrumentation must be placed at the exact spots where errors can happen.

### Concrete Operational Scenario

Suppose the application selects DarkGuiFactory successfully and creates DarkButton successfully, but `createCheckbox()` throws an exception because a UI resource is missing. If the log only says "screen initialization failed", operators do not know which class to inspect.

A record at the factory boundary should specify:

~~~text
event=factory_product_create
result=failure
family=dark
factory=dark-gui
factory_version=1
product_type=checkbox
expected_variant=dark-checkbox-v1
error_kind=invalid_state
correlation_id=demo-001
~~~

This is **illustrative data**, not a mandatory log format of a specific Java library. Expected variant information is known **before calling the creation method**, so even if the method throws and no instance is returned, the event still carries context for diagnosis.

## 2. Distinguishing Expected Information from Actual Variants

When using Abstract Factory, three names are easily confused:

| Metadata field | Example | Information source |
| --- | --- | --- |
| **familyId** | `dark` | Family selected in the composition root |
| **productType** | `checkbox` | Product type requested by the client |
| **expectedVariantId** | `dark-checkbox-v1` | Variant the configured concrete factory is expected to create |
| **actualVariantId** | `dark-checkbox-v1` or `light-checkbox-v1` | Metadata returned by the actual product after creation |
| **factoryId / factoryVersion** | `dark-gui` / `1` | Version of the registered concrete factory or provider |

**Expected** and **actual** differ in meaning. Do not record `expectedVariantId` as the "actual variant" when the factory just failed or returned the wrong product. A system encountering a family-mixing bug might record:

~~~text
family=dark
product_type=checkbox
expected_variant=dark-checkbox-v1
actual_variant=light-checkbox-v1
result=failure
error_kind=family_mismatch
~~~

In practice, not every product has an API returning metadata. Information can come from a registered **factory descriptor**, an **optional metadata interface**, or dedicated checks at the integration layer. If the actual variant has not been verified, record `actual_variant=unknown` rather than guessing from class names or configuration.

### Identifiers Should Be Stable

Java class names like `com.example.ui.DarkButton` often change during package refactoring, whereas operational identifiers like `dark-button-v1` can remain stable per release conventions. When designing metadata:

- Use **short, controlled, documented IDs** for families, product types, variants, and factories.
- Separate **logical ID** from **version** of the factory or plugin; the same family can have multiple implementations over time.
- Clearly define whether "v1" means the version of the **variant**, **protocol**, or **release** to avoid confusion.
- Do not use default Java `toString()` as a long-lived identifier; it may contain memory addresses or unstable details.

Having the same family ID **does not guarantee absolute compatibility**. If Button and Checkbox must share protocol versions, rendering capabilities, or resource states, add corresponding behavioral or capability checks.

## 3. Where Should Instrumentation Sit in the Architecture?

**The composition root** selects the factory from configuration and passes it to the client. To observe product creation without modifying business code, you can wrap the concrete factory with a **decorator** that also implements `GuiFactory`.

~~~mermaid
flowchart TB
    Config["Config: ui.theme"] --> Root["Composition root"]
    Root --> Concrete["LightGuiFactory / DarkGuiFactory"]
    Root --> Descriptor["FactoryDescriptor: family, version, variants"]
    Root --> Telemetry["CreationTelemetry"]
    Concrete --> Decorator["ObservingGuiFactory"]
    Descriptor --> Decorator
    Telemetry --> Decorator
    Root --> Decorator
    Screen["SettingsScreen"] --> Contract["GuiFactory"]
    Decorator -. "implements" .-> Contract
    Decorator -->|createButton| Concrete
    Decorator -->|createCheckbox| Concrete
    Decorator --> Events["CreationEvent: success / failure"]
    Events --> Telemetry
~~~

The diagram shows two separated responsibilities:

- **The concrete factory** remains responsible for creating the matching product suite. It does not need to know how to emit logs, metrics, or traces.
- **ObservingGuiFactory** observes creation calls, records metadata, duration, and errors, then returns the product or **rethrows the original error**.

The client receives only a `GuiFactory`. If you later switch from console logs to OpenTelemetry, another metrics backend, or tracing, the `Button` and `Checkbox` contracts and `SettingsScreen` code require no changes.

### Why Pass Telemetry via the Constructor?

The decorator receives `CreationTelemetry` via its constructor along with the factory and metadata. It does not call `GlobalServices.get(Logger.class)` or use a global Service Locator. This makes it easy to test the decorator with a fake telemetry sink and clarifies **who owns infrastructure dependencies**.

If the system uses a DI container, the container can wire the decorator in the composition root. There is no need to pass the entire container into concrete products or let each product look up logging infrastructure itself.

## 4. Designing a Structured Product-Creation Event

An event should contain enough data to diagnose **a single product-creation call**, without dumping unbounded user data or the created objects themselves.

| Information group | Illustrative fields | Operational meaning |
| --- | --- | --- |
| **Context** | `correlationId`, `operation` | Links events from the same request or screen initialization |
| **Family selection decision** | `familyId`, `factoryId`, `factoryVersion` | Identifies exactly which provider is active |
| **Product** | `productType`, `expectedVariantId`, `actualVariantId` | Distinguishes product type and expected vs. actual variant |
| **Outcome** | `success` or `failure` | Tracks creation success rates |
| **Timing** | `durationNanos` or duration histogram | Evaluates creation speed and post-release changes |
| **Controlled error** | `errorKind` | Categorizes errors without using raw exception messages verbatim |

**Do not log full configuration contents, access tokens, sessions, user data, connection strings, or product objects** into events. If stack traces are needed, use an error-logging channel with access controls and sensitive-data redaction policies.

### Recording Metadata at Creation Time

For products created thousands of times, emitting detailed logs on every call can increase volume and cost. Distinguish:

- **Structured logs:** can retain detailed failure events for investigation; success events can be sampled based on traffic.
- **Metrics:** count successes/failures and observe duration histograms using low-cardinality labels like family, productType, outcome, and factoryVersion.
- **Distributed traces:** use spans or events under the active trace to link a factory selection with product-creation steps when tracing is enabled.

Do not put `correlationId`, user IDs, object IDs, or dynamic paths into **metric labels**, because label combinations (*cardinality*) will explode. Per-request IDs belong in traces/logs; metrics should use **finite, bounded-value labels**.

## 5. Complete Java Example: Observing Decorator and Variant Verification

The example uses **Light** and **Dark**, each having Button and Checkbox. An additional `VariantTagged` interface allows concrete products to advertise their variant ID upon creation. This interface serves verification in the example; it is **not added to Button or Checkbox**, preserving the basic product contracts.

For convenience, all code is placed in **a single `Main.java` file**, compatible with Java 8 and above, with no external libraries. `DarkGuiFactory` includes an option to simulate a Checkbox creation failure so the failure path can be observed.

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public class Main {
    // Abstract Products and Abstract Factory keep APIs simple.
    interface Button {
        String render();
    }

    interface Checkbox {
        String render();
    }

    interface GuiFactory {
        Button createButton();
        Checkbox createCheckbox();
    }

    // Additional metadata: concrete product advertises actual family and variant.
    interface VariantTagged {
        String familyId();
        String variantId();
    }

    // Two concrete products of the Light family.
    static final class LightButton implements Button, VariantTagged {
        public String render() {
            return "[Light] Button";
        }

        public String familyId() {
            return "light";
        }

        public String variantId() {
            return "light-button-v1";
        }
    }

    static final class LightCheckbox implements Checkbox, VariantTagged {
        public String render() {
            return "[Light] Checkbox";
        }

        public String familyId() {
            return "light";
        }

        public String variantId() {
            return "light-checkbox-v1";
        }
    }

    // Two concrete products of the Dark family.
    static final class DarkButton implements Button, VariantTagged {
        public String render() {
            return "[Dark] Button";
        }

        public String familyId() {
            return "dark";
        }

        public String variantId() {
            return "dark-button-v1";
        }
    }

    static final class DarkCheckbox implements Checkbox, VariantTagged {
        public String render() {
            return "[Dark] Checkbox";
        }

        public String familyId() {
            return "dark";
        }

        public String variantId() {
            return "dark-checkbox-v1";
        }
    }

    // Concrete factories are only responsible for creating products.
    static final class LightGuiFactory implements GuiFactory {
        public Button createButton() {
            return new LightButton();
        }

        public Checkbox createCheckbox() {
            return new LightCheckbox();
        }
    }

    static final class DarkGuiFactory implements GuiFactory {
        private final boolean failCheckbox;

        DarkGuiFactory(boolean failCheckbox) {
            this.failCheckbox = failCheckbox;
        }

        public Button createButton() {
            return new DarkButton();
        }

        public Checkbox createCheckbox() {
            if (failCheckbox) {
                throw new IllegalStateException(
                        "Simulated missing resource for DarkCheckbox");
            }
            return new DarkCheckbox();
        }
    }

    // Registration data, known upfront even when product creation fails.
    static final class FactoryDescriptor {
        final String familyId;
        final String factoryId;
        final String factoryVersion;
        final String buttonVariantId;
        final String checkboxVariantId;

        FactoryDescriptor(
                String familyId, String factoryId, String factoryVersion,
                String buttonVariantId, String checkboxVariantId) {
            this.familyId = Objects.requireNonNull(familyId);
            this.factoryId = Objects.requireNonNull(factoryId);
            this.factoryVersion = Objects.requireNonNull(factoryVersion);
            this.buttonVariantId = Objects.requireNonNull(buttonVariantId);
            this.checkboxVariantId = Objects.requireNonNull(checkboxVariantId);
        }
    }

    // Tracking record: all fields are explicitly typed.
    static final class CreationEvent {
        final String correlationId;
        final String familyId;
        final String factoryId;
        final String factoryVersion;
        final String productType;
        final String expectedVariant;
        final String actualVariant;
        final String outcome;
        final String errorKind;
        final long durationNanos;

        CreationEvent(
                String correlationId, FactoryDescriptor descriptor,
                String productType, String expectedVariant,
                String actualVariant, String outcome, String errorKind,
                long durationNanos) {
            this.correlationId = correlationId;
            this.familyId = descriptor.familyId;
            this.factoryId = descriptor.factoryId;
            this.factoryVersion = descriptor.factoryVersion;
            this.productType = productType;
            this.expectedVariant = expectedVariant;
            this.actualVariant = actualVariant;
            this.outcome = outcome;
            this.errorKind = errorKind;
            this.durationNanos = durationNanos;
        }
    }

    interface CreationTelemetry {
        void record(CreationEvent event);
    }

    // Demo uses console; real systems can use logging/metrics/tracing.
    static final class ConsoleTelemetry implements CreationTelemetry {
        @Override
        public void record(CreationEvent e) {
            System.out.println(
                    "CREATE outcome=" + e.outcome
                    + " correlation=" + e.correlationId
                    + " family=" + e.familyId
                    + " factory=" + e.factoryId
                    + " version=" + e.factoryVersion
                    + " product=" + e.productType
                    + " expected=" + e.expectedVariant
                    + " actual=" + e.actualVariant
                    + " duration_ns=" + e.durationNanos
                    + " error=" + e.errorKind);
        }
    }

    static final class FamilyMismatchException extends IllegalStateException {
        FamilyMismatchException(String message) {
            super(message);
        }
    }

    // Decorator: records every product-creation call.
    static final class ObservingGuiFactory implements GuiFactory {
        private final GuiFactory delegate;
        private final FactoryDescriptor descriptor;
        private final CreationTelemetry telemetry;
        private final String correlationId;

        ObservingGuiFactory(
                GuiFactory delegate, FactoryDescriptor descriptor,
                CreationTelemetry telemetry, String correlationId) {
            this.delegate = Objects.requireNonNull(delegate, "delegate");
            this.descriptor = Objects.requireNonNull(
                    descriptor, "descriptor");
            this.telemetry = Objects.requireNonNull(telemetry, "telemetry");
            this.correlationId = Objects.requireNonNull(
                    correlationId, "correlationId");
        }

        @Override
        public Button createButton() {
            return observe(
                    "button", descriptor.buttonVariantId,
                    delegate::createButton);
        }

        @Override
        public Checkbox createCheckbox() {
            return observe(
                    "checkbox", descriptor.checkboxVariantId,
                    delegate::createCheckbox);
        }

        private <T> T observe(
                String type, String expectedVariant, Supplier<T> creation) {
            long startedAt = System.nanoTime();
            String actualVariant = "unknown";

            try {
                T product = Objects.requireNonNull(
                        creation.get(), "Factory returned null for " + type);

                // Lesson enforces a policy requiring metadata.
                if (!(product instanceof VariantTagged)) {
                    throw new IllegalStateException(
                            "Product missing VariantTagged: " + type);
                }

                VariantTagged tagged = (VariantTagged) product;
                actualVariant = tagged.variantId();
                if (!descriptor.familyId.equals(tagged.familyId())
                        || !expectedVariant.equals(actualVariant)) {
                    throw new FamilyMismatchException(
                            "Product does not match expected family/variant: "
                                    + type);
                }

                publishSafely(new CreationEvent(
                        correlationId, descriptor, type, expectedVariant,
                        actualVariant, "success", "none",
                        elapsedSince(startedAt)));
                return product;
            } catch (RuntimeException failure) {
                publishSafely(new CreationEvent(
                        correlationId, descriptor, type, expectedVariant,
                        actualVariant, "failure", errorKind(failure),
                        elapsedSince(startedAt)));
                throw failure; // Preserve original product-creation error for caller.
            }
        }

        private static long elapsedSince(long startedAt) {
            return Math.max(0L, System.nanoTime() - startedAt);
        }

        private static String errorKind(RuntimeException failure) {
            if (failure instanceof FamilyMismatchException) {
                return "family_mismatch";
            }
            if (failure instanceof NullPointerException) {
                return "contract_null";
            }
            if (failure instanceof IllegalArgumentException) {
                return "invalid_configuration";
            }
            if (failure instanceof IllegalStateException) {
                return "invalid_state";
            }
            return "unexpected_runtime";
        }

        private void publishSafely(CreationEvent event) {
            try {
                telemetry.record(event);
            } catch (RuntimeException telemetryFailure) {
                // Telemetry must not mask errors or block valid products.
                System.err.println("WARN creation_telemetry_unavailable");
            }
        }
    }

    // Client uses only Abstract Factory and Abstract Products.
    static final class SettingsScreen {
        private final Button button;
        private final Checkbox checkbox;

        SettingsScreen(GuiFactory factory) {
            Objects.requireNonNull(factory, "factory");
            this.button = Objects.requireNonNull(
                    factory.createButton(), "button");
            this.checkbox = Objects.requireNonNull(
                    factory.createCheckbox(), "checkbox");
        }

        String render() {
            return button.render() + System.lineSeparator()
                    + checkbox.render();
        }
    }

    public static void main(String[] args) {
        if (args.length > 2) {
            throw new IllegalArgumentException(
                    "Usage: java Main [light|dark] [fail]");
        }

        String theme = args.length == 0 ? "light" : args[0];
        boolean fail = args.length == 2;
        if (fail && !"fail".equalsIgnoreCase(args[1])) {
            throw new IllegalArgumentException("Only the fail option is supported");
        }

        // Composition root selects family, metadata, and telemetry.
        GuiFactory concrete;
        FactoryDescriptor descriptor;
        if ("light".equalsIgnoreCase(theme)) {
            if (fail) {
                throw new IllegalArgumentException(
                        "Failure simulation is only supported for the dark family");
            }
            concrete = new LightGuiFactory();
            descriptor = new FactoryDescriptor(
                    "light", "light-gui", "1",
                    "light-button-v1", "light-checkbox-v1");
        } else if ("dark".equalsIgnoreCase(theme)) {
            concrete = new DarkGuiFactory(fail);
            descriptor = new FactoryDescriptor(
                    "dark", "dark-gui", "1",
                    "dark-button-v1", "dark-checkbox-v1");
        } else {
            throw new IllegalArgumentException(
                    "Unsupported theme: " + theme);
        }

        GuiFactory factory = new ObservingGuiFactory(
                concrete, descriptor, new ConsoleTelemetry(), "demo-001");
        SettingsScreen screen = new SettingsScreen(factory);
        System.out.println(screen.render());
    }
}
~~~

### Compiling and Viewing Success Events

Create a `Main.java` file, place the Java code above into it, and use JDK 8 or higher:

~~~text
javac -encoding UTF-8 Main.java
java Main dark
~~~

The output has the form (`duration_ns` varies between runs):

~~~text
CREATE outcome=success correlation=demo-001 family=dark factory=dark-gui version=1 product=button expected=dark-button-v1 actual=dark-button-v1 duration_ns=... error=none
CREATE outcome=success correlation=demo-001 family=dark factory=dark-gui version=1 product=checkbox expected=dark-checkbox-v1 actual=dark-checkbox-v1 duration_ns=... error=none
[Dark] Button
[Dark] Checkbox
~~~

In the example, each product is created **once**, so there are two success events. If the client calls `createButton()` multiple times, the decorator likewise records multiple events, accurately reflecting the number of **creation calls** it observed.

### Simulating a Failure of One Product Type

~~~text
java Main dark fail
~~~

Output before the JVM prints the stack trace:

~~~text
CREATE outcome=success correlation=demo-001 family=dark factory=dark-gui version=1 product=button expected=dark-button-v1 actual=dark-button-v1 duration_ns=... error=none
CREATE outcome=failure correlation=demo-001 family=dark factory=dark-gui version=1 product=checkbox expected=dark-checkbox-v1 actual=unknown duration_ns=... error=invalid_state
~~~

Then the original `IllegalStateException` is still thrown; `SettingsScreen` **is not completely created** and the program terminates with an error. Since no DarkCheckbox succeeded, `actual=unknown` is more accurate than filling in `dark-checkbox-v1`.

In a real application, the error can be translated by the calling layer into a structured error result or handled according to initialization policy. What matters is that the decorator **does not silently switch to the Light family**, does not return a dummy object, and does not swallow the error.

### Limitations of the Example

`VariantTagged` is an additional metadata contract proactively implemented by the concrete products. The decorator in the example **requires** metadata to verify family and variant. When working with legacy libraries/SDKs that do not provide metadata, you can choose another policy: record `actual=unknown` and rely on registered factory info, or use an adapter to attach metadata. Do not turn a valid SDK into an error solely because it does not know the `VariantTagged` interface, unless that is a system requirement.

The example also does not emit a real trace or histogram metric; `CreationTelemetry` is merely an integration port simulated via console. When integrating a real observability backend, keep **the same event semantics** and restrict which labels are emitted.

## 6. Classifying Errors by Location and Cause

All errors may surface during initialization, yet they should not be lumped into a single generic label like `create_failed`.

| Failure point | Example | How to observe and handle |
| --- | --- | --- |
| **Factory selection** | `ui.theme` value has no provider | Log error in composition root or registry; report invalid configuration |
| **Factory creation** | Constructor needs a config key or resource that is absent | Record factory ID, version, and initialization cause |
| **Product creation** | `createCheckbox()` throws | Record productType, selected family, expected variant, duration, and error group |
| **Contract violation** | Factory returns `null` or wrong product type | Fail fast, record `contract_null` or corresponding error category |
| **Wrong family/variant** | Dark factory returns LightCheckbox | Record expected/actual; reject assembling the product suite |
| **Product usage** | `render()` fails after the screen was created | Observe at usage operation; do not miscount as a product-creation error |

**Observability principle:** record the right context where the best evidence exists, then **correlate events** via correlation ID or trace ID. Do not try to solve every kind of error with a single log statement in `main()`.

### Partial Failures and Already-Created Resources

Suppose Button was created and acquired native resources, while Checkbox failed. In that case, reporting the error is only the first step; the application also must determine **who cleans up the already-created Button**. The `SettingsScreen` constructor in the example only holds simple objects owning no resources, so cleanup is omitted.

With real resources, an explicit lifecycle-management mechanism is required: create the product suite within a `try/finally` scope, use `AutoCloseable` when appropriate, or assign rollback/cleanup responsibility to the assembly layer. **A logging decorator does not replace resource management.**

### Should You Retry Automatically?

Do not retry every `createCheckbox()` error by default. If the failure comes from misconfiguration or mixed families, retrying will not fix the root cause. If the error comes from a transient infrastructure resource, retrying may make sense, provided you examine the **idempotency** of creation, retry limits, timing, and resource impact. Retry logic belongs in a layer with sufficient business context, tracked separately so **creation attempts** are not confused with **request counts**.

## 7. Metrics and Tracing: Using Data for the Right Purpose

A practical observability design can start with a few well-defined metrics:

| Example metric | Type | Labels to keep bounded |
| --- | --- | --- |
| `factory_product_creation_total` | Counter | `family`, `product_type`, `outcome`, `factory_version` |
| `factory_product_creation_duration_seconds` | Histogram | `family`, `product_type`, `outcome` |
| `factory_selection_failure_total` | Counter | normalized `reason` or `source` |
| `factory_family_mismatch_total` | Counter | `family`, `product_type` |

Metric names are illustrative. Keep units consistent: `System.nanoTime()` yields nanoseconds for duration measurement; when exporting a histogram in seconds, **convert units properly** rather than feeding raw nanosecond values into a `_seconds`-suffixed metric.

A trace might contain:

~~~text
request trace
  └─ select GUI family: dark
       └─ build SettingsScreen
            ├─ create button: dark-button-v1 [success]
            └─ create checkbox: dark-checkbox-v1 [failure]
~~~

In a tracing-enabled system, spans must have proper parent/child relationships and error statuses. A plain `correlationId` is only a label used for linking; it **does not automatically produce a distributed trace**.

### Three Operational Pitfalls

1. **High cardinality:** attaching user or request IDs to metrics sharply increases the number of time series. Keep these IDs in logs/traces under an appropriate policy.
2. **Double counting:** instrumenting both inside the concrete factory and in the decorator can double-count a single creation. Define **the metric-recording boundary** clearly; if both layers are measured, metric names must express distinct operations.
3. **Semantic drift from caching/pooling:** if the factory returns a cached object, the decorator event measures **a product-retrieval call**, not necessarily a **new object allocation**. Name the metric/event accurately, or add `created` vs. `reused` metadata if operations need the distinction.

## 8. Preventing Observability from Altering Business Behavior

In the Java demo, `publishSafely()` catches `RuntimeException` from telemetry and prints a short warning. The goal is to prevent an observability outage from **losing a valid result** or **masking the factory's original exception**.

In a real system, you must also decide:

- **Is telemetry allowed to block the calling thread?** If the logging backend is slow, synchronous writes on the product-creation path increase latency; a bounded buffer or asynchronous writer may be needed.
- **When the buffer is full, what takes priority?** Drop success logs first and keep failure signals, or use a dedicated buffer while avoiding stalling the main system.
- **If telemetry itself fails, can it be detected?** You need a metric or secondary diagnostic channel for dropped telemetry, avoiding infinite error-logging loops.
- **When users request debug info, how is access controlled?** Logs may reveal internal topology and provider names. Apply access controls and retention limits.

Do not automatically record `exception.getMessage()` into metric labels or public logs. Messages can contain dynamic content, file paths, IDs, or secrets. Instead, use a finite `errorKind` such as `invalid_configuration`, `invalid_state`, `contract_null`, and `family_mismatch`; store details only in controlled channels when genuinely needed.

**Note on compatibility guarantees:** comparing `familyId` and `variantId` in the example only confirms metadata self-reported by the object. A product could declare the right ID yet execute the wrong protocol or use an incompatible version. Those rules still need verification through contracts and integration tests.

## 9. When to Use a Decorator vs. Logging Directly Inside the Concrete Factory?

| Instrumentation placement | Suitable when | Trade-off |
| --- | --- | --- |
| **Decorator wrapping GuiFactory** | You want uniform tracking of creation calls across multiple families | Must wire the decorator in the right place; cannot see steps inside creation methods |
| **Instrumentation inside concrete factory** | You need to measure internal steps like loading assets, initializing SDKs, or protocol negotiation | Easy to duplicate logic and introduce infrastructure dependencies into each family |
| **Observation at registry/composition root** | You want to know family-selection config, missing providers, or factory creation errors | Does not automatically track individual products after the factory is created |
| **Tracking in client or product** | You need to observe `render()`, `press()`, or post-creation business behavior | Does not capture errors happening before the product is returned |

Usually you can combine them: **registry tracks selection**, **decorator tracks product creation**, while internal or post-creation operations are observed at their appropriate layers. Each layer should have distinct event names and responsibilities to avoid duplicate recording.

### Do Not Alter Public Product Interfaces Just to Add Logging

If `Button` currently only requires `render()`, forcing every implementation to add `getVariantInfo()` can break compatibility with older plugins. In the example, `VariantTagged` is an opt-in interface implemented by concrete products; metadata in a registry or an adapter can also be used.

**Decisions should follow the public contract:** if products must carry family identity per business requirements, metadata can be part of the official contract. If it serves operations only, consider adding it without forcing every product author to change the API.

## 10. Testing and Pre-Production Checklist

To test the decorator, provide a fake `CreationTelemetry` that stores `CreationEvent` objects into a list and construct a screen:

~~~java
// Place this class inside Main.java of the example or in a test in the same package.
static final class RecordingTelemetry implements CreationTelemetry {
    final java.util.List<CreationEvent> events =
            new java.util.ArrayList<>();

    @Override
    public void record(CreationEvent event) {
        events.add(event);
    }
}
~~~

Example usage in a sequential test: create an `ObservingGuiFactory` with `RecordingTelemetry`, call `createButton()` and `createCheckbox()`, then assert **two success events** with the right family, productType, and variants; pass a failing factory to assert **one failure event** while verifying the original exception is still thrown. `ArrayList` in the example does not guarantee thread safety when multiple threads write simultaneously.

Scenarios to test:

| Scenario | Result to verify |
| --- | --- |
| Create same-family Button and Checkbox | Exactly two success events, accurate family ID and variants |
| `createCheckbox()` throws | Failure event recorded for Checkbox; original exception still reaches caller |
| Factory returns `null` | Records `contract_null`; never reports a null product as success |
| Factory returns a different-family variant | Records expected and actual; detects `family_mismatch` |
| Telemetry throws `RuntimeException` | Success result or original factory error is not replaced by the telemetry error |
| Factory name not found | Error recorded at factory-selection step, even before the decorator exists |
| Two concurrent creation calls | Events do not mix context/correlation, and the sink is concurrency-safe |
| Code uses a cache or pool | Metrics accurately describe "factory call" vs. "new instance allocation" |

### Design Checklist

- [ ] Events distinguish **factory selection**, **product creation**, and **product usage**.
- [ ] **Family ID, factory ID/version, productType, and expected variant** are present when creation fails.
- [ ] **Actual variant** is recorded only when verifiable evidence exists.
- [ ] **Correlation/trace ID** is scoped per request, not accidentally stored in a singleton shared across all users.
- [ ] No secrets or personal data leak into logs; metric labels have bounded cardinality.
- [ ] Product errors are never hidden by telemetry; no silent fallback to another family.
- [ ] Policies exist for sampling, latency management, telemetry loss handling, and log access control.
- [ ] Test cases cover partial factory creation, wrong family, and plugin/SDK failures.

## 11. Practice Exercises

**Exercise A — Add a new family:** implement HighContrastButton, HighContrastCheckbox, and HighContrastGuiFactory; provide a FactoryDescriptor with matching variant IDs. Swap the factory at the composition root and prove that neither SettingsScreen nor ObservingGuiFactory needs algorithm changes.

**Exercise B — Detect mixed families:** deliberately modify `DarkGuiFactory.createCheckbox()` to return `LightCheckbox`. Run the application and verify telemetry shows `error=family_mismatch`, `expected=dark-checkbox-v1`, and `actual=light-checkbox-v1`, while the client does not receive a valid screen.

**Exercise C — Simulate telemetry outage:** create a `CreationTelemetry` that always throws `IllegalStateException`. Verify that calling the factory on success still returns the right products and that the original factory error is still thrown when the concrete factory fails.

**Exercise D — Design metrics:** from `CreationEvent`, propose a Counter and a Histogram to measure creation error rates by family and product type. List the labels you would use and explain why `correlationId` should not be placed in metric labels.

**Exercise E — Add tracing:** link one factory selection with two product-creation calls using corresponding spans. Explain when to start a new span, when to only attach an event to the current span, and how to propagate correlation IDs across asynchronous processing.

**Exercise F — Distinguish creation from usage:** suppose `DarkCheckbox.render()` throws an error after `SettingsScreen` was created successfully. Identify which events must still be marked success, where the error is recorded at the product-usage layer, and why a render error should not be counted as a `createCheckbox` failure.

## 12. Key Takeaways

- **The factory boundary** is the right place to record **product type, family, variant, creation outcome, and duration**, even when creation fails.
- **Expected family/variant IDs** are known from configuration or factory registration; **actual variant** is only asserted when verified evidence exists after creation.
- **A decorator implementing the same abstract factory interface** centralizes observation in one place without client or concrete products needing to know the logging backend.
- **Product-creation errors must be preserved**, and telemetry needs its own error-handling policy; the decorator must never silently switch families or swallow errors.
- **Logs, metrics, and traces serve different purposes**; dynamic per-request fields belong in logs/traces, not in high-cardinality metric labels.
- Observing product creation **does not replace** observing factory selection, product operations, resource cleanup, or real compatibility testing.

When integrating Abstract Factory into a large system, variant info and errors recorded **right at the creation point** help pinpoint quickly whether an issue lies in configuration, the factory, or a concrete product. That design works best when it preserves Abstract Factory's dependency boundaries and clearly separates **what was observed** from **what was merely expected**.
