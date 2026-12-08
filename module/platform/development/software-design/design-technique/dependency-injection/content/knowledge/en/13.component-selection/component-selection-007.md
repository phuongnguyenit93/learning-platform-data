# Default Implementations and Replacement Conditions

An application using **Dependency Injection (DI)** can define a contract such as `ShippingPolicy`, `ReceiptSender`, or `InvoiceRepository` while providing multiple implementations. At startup, the application must decide **which implementation is used**. For example, a learning application might default to standard shipping fees, whereas a configuration testing a promotional campaign selects another fee policy without modifying `CheckoutService`.

The key point is separating **where a dependency is used** from **where it is selected and created**. A *default* implementation must have clear semantics; a *replacement* implementation should be chosen only when defined conditions are met. Never silently "fall back to default" when configuration is invalid or an essential system fails, as that can hide unintended behavior.

This lesson belongs to the **Component Selection** chapter of the **DEPENDENCY_INJECTION** module. We will practice selection using **plain Java**, **constructor injection**, and a **composition root**, then examine how DI containers handle multiple implementations, configuration conditions, scope, and lifecycle.

## 1. Learning outcomes

After this lesson, you can:

- Explain the difference between a **contract**, **default implementation**, **replacement implementation**, and **selection condition**.
- Distinguish selecting an implementation **at application startup** from selecting a strategy **per business request**.
- Design a composition root that picks a single appropriate dependency from validated configuration, instead of letting services read environment variables or call `new` on adapters.
- Determine when a default is permitted and when the application must **fail fast** on missing or invalid configuration.
- Verify that a replacement implementation obeys the same contract with a compatible scope and lifecycle.
- Write a plain Java program using defaults, conditional replacement, and test doubles without a DI container.

## 2. What does "default" mean?

Suppose the application declares:

```java
interface ShippingPolicy {
    long feeCents(String destination);
}
```

Both `StandardShippingPolicy` and `FreeShippingPolicy` can implement this contract. **The interface does not determine which class is chosen**. A decision must be made at the wiring layer or in container configuration.

Here:

- **Contract:** `ShippingPolicy` describes the capability required by the consumer, including input/output semantics and error behavior.
- **Default implementation:** the designated choice **when no alternative variant is requested**, such as `StandardShippingPolicy`.
- **Replacement/override:** an implementation intentionally selected to replace the default under valid conditions, such as `FreeShippingPolicy` in promotional mode.
- **Selection condition:** an observable, testable rule, such as `shipping=free` in startup configuration.
- **Composition root:** the place that translates configuration into a concrete instance and injects `ShippingPolicy` into the consumer.

There is no rule that *the default must always be the simplest implementation*, *a class named "Default" is always picked*, or *every interface must have a default*. Sometimes **no default is allowed**: a production application needs real credentials or an explicitly specified backend; picking a no-op when config is missing can silently lose data.

### 2.1. Distinguishing default, fallback, and failover

These three concepts are easily conflated:

| Concept | Decision timing | Example | Notes |
| --- | --- | --- | --- |
| **Default** | When no valid alternative is requested | If no mode is passed, pick standard shipping | Must be a *permitted* default behavior |
| **Override/replacement** | When intentional config/selection conditions match | Mode `free` picks the free policy | Must not change the consumer's contract |
| **Error fallback** | When the active implementation fails at runtime | Backend A fails, try backend B | Requires error rules, idempotency, consistency, and data permissions |
| **Fail fast** | When configuration is invalid or required yet missing | `shipping=unknown` or missing production DSN | Report a clear error rather than silently switching policy |

A network failure in the chosen implementation **is not a signal to switch back to the default** unless the application explicitly defines such a fallback policy. For example, a failing payment service must never switch over to a "simulate payment success" adapter.

### 2.2. A good default needs an explicit contract

A useful default must answer:

1. When is the default chosen: missing option, explicit config, or both?
2. What guarantees does the default make regarding data and behavior?
3. In which environments is the default **permitted**?
4. How do we verify a replacement preserves contract semantics?
5. Who logs the actual selection for troubleshooting?

If the default is an in-memory repository, the application must state clearly that **data is non-durable**; it should never silently take effect in production merely because a database connection string is missing. If the default is a no-op sender, ensure skipping notifications **is intentional and permitted**.

## 3. Placing selection conditions at the right boundary

The consuming class should accept the contract:

```java
final class CheckoutService {
    private final ShippingPolicy shipping;

    CheckoutService(ShippingPolicy shipping) {
        this.shipping = java.util.Objects.requireNonNull(shipping);
    }

    long totalCents(long goodsCents, String destination) {
        long feeCents = shipping.feeCents(destination);
        return Math.addExact(goodsCents, feeCents);
    }
}
```

This is an abbreviated snippet to illustrate **dependency direction**; the full version with input validation is in Section 6. `CheckoutService` does not need to know environment variables, configuration annotations, adapter class names, or why this implementation was chosen.

Decision diagram at the composition root:

```mermaid
flowchart TD
    Config["Read startup configuration"]
    Valid{"Valid config?"}
    Selected{"Which policy selected?"}
    Default["StandardShippingPolicy<br/>permitted default"]
    Replacement["FreeShippingPolicy<br/>intentional replacement"]
    Reject["Report configuration error<br/>refuse startup"]
    Root["Composition root creates CheckoutService"]
    Use["CheckoutService uses ShippingPolicy"]

    Config --> Valid
    Valid -->|"No"| Reject
    Valid -->|"Yes"| Selected
    Selected -->|"Unspecified / standard"| Default
    Selected -->|"free"| Replacement
    Default --> Root
    Replacement --> Root
    Root --> Use
```

This process separates two decisions:

- **Configuration selecting an implementation:** handled during graph assembly. Only the composition root / configuration module knows the concrete classes.
- **Business logic using the implementation:** `CheckoutService` calls `shipping.feeCents(...)` through the injected interface.

Consequently, switching from default to replacement **requires no new `if` inside the service**. The same service can use a test double in unit tests or a real adapter in production.

## 4. Valid and invalid replacement conditions

A selection condition must be expressed using a clearly owned information source and evaluated at the right time.

| Condition type | Example | Where to evaluate | Things to watch |
| --- | --- | --- | --- |
| **Deployment environment** | Local uses in-memory repository; production uses database | Composition root at startup | Production must not silently fall back to in-memory when config is missing |
| **Operational configuration** | `shipping=standard` or `shipping=free` for an experiment | Composition root | Unknown values must fail; the selection must be logged |
| **Application-level feature rollout** | New implementation for a canary group of servers | Bootstrap/configuration per architecture | Which builds can roll back, and what is the flag's effective scope |
| **Platform capability** | Use an adapter supporting an API when a library/feature is present | Initialization point or adapter factory | Probe real capability; do not guess from class names |
| **Test mode** | Tests inject a fake or in-memory adapter | Composition root tests or constructor tests | Never let a fake become the production default |
| **Per-request data** | Shipping fee varies by order type, customer tier, or zone | Usually a business policy / strategy selector | Do not confuse per-request selection with startup configuration |

**Distinction needed:** if each order has a different shipping method, choosing a policy per order may be a **business rule**, not an application config condition. In that case, a `ShippingPolicySelector` or `ShippingQuoteService` with its own contract can select based on order data. The composition root injects the strategies/selector rather than deciding directly which orders get free shipping.

A feature flag can be updated **dynamically at runtime**. In that case, picking one bean at bootstrap will not automatically swap the service's implementation on every update. Decide explicitly whether a flag is *startup configuration*, *dynamic routing*, or a *business rule*, with matching consistency semantics and tests.

## 5. Anti-pattern: service selects its own implementation

```java
// Illustrative problem code, not a standalone program.
final class CheckoutService {
    long totalCents(long goodsCents, String destination) {
        String mode = System.getenv("SHIPPING_MODE");
        ShippingPolicy policy;
        if ("free".equals(mode)) {
            policy = new FreeShippingPolicy();
        } else {
            policy = new StandardShippingPolicy(1_500);
        }
        return Math.addExact(goodsCents, policy.feeCents(destination));
    }
}
```

Problems:

1. **Inverted dependency:** the business class imports both concrete classes and decides how to create them.
2. **Configuration read on the hot path:** tests must control environment variables, and changing config can cause inconsistent behavior across calls if the config source shifts.
3. **Wrong default on invalid config:** `SHIPPING_MODE=fre` gets treated as standard instead of reporting a typo. In critical business logic, this can be a dangerous bug.
4. **Hidden lifecycle:** if the policy is actually an adapter holding connections or expensive resources, instantiating it per call wastes resources and leaves closing ownership unclear.

Fix this by making `ShippingPolicy` a constructor dependency and moving configuration reading and concrete class selection to the composition root. A service calling `new` to create a **domain value object** is not the same problem; what must be separated is selecting **external infrastructure/policy dependencies** that the service should not decide itself.

## 6. Plain Java example: default and conditional replacement

The example uses two fee policies:

- **Default:** `StandardShippingPolicy` charges a flat 1,500 cents for a valid destination.
- **Replacement:** `FreeShippingPolicy` charges 0 cents in a free-shipping experiment configuration.

`CheckoutService` knows only `ShippingPolicy`. A `compose(...)` method selects the implementation from startup options. There is no DI container, network, database, or messaging. Amounts and policies are **illustrative assumptions for practicing dependency selection**, not real pricing tables.

### 6.1. Behavioral contract of `ShippingPolicy`

Both implementations must obey shared conventions:

- Input `destination` must be non-null and not blank.
- Result is in **cents** and **non-negative**.
- An invalid destination is rejected, never silently returning a negative error code.
- Consumers can add the fee to item price using `Math.addExact(...)` to catch overflow.

Matching the `feeCents(String)` signature is not enough: **both implementations must uphold the same contract**. If one implementation returns `-1` on error, it could subtract a cent from the total or force consumers to know adapter-specific quirks.

### 6.2. Complete program

Save as a single block in **`Main.java`** to run with JDK 11 or later:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class Main {
    enum ShippingMode {
        STANDARD, FREE
    }

    // Configuration parsed once before assembling the graph.
    static final class Settings {
        final ShippingMode shippingMode;

        Settings(ShippingMode shippingMode) {
            this.shippingMode = Objects.requireNonNull(
                    shippingMode, "shippingMode");
        }

        static Settings fromArgs(String[] args) {
            Objects.requireNonNull(args, "args");

            // Use default ONLY when NO argument is specified.
            if (args.length == 0) {
                return new Settings(ShippingMode.STANDARD);
            }

            if (args.length != 1 || args[0] == null
                    || !args[0].startsWith("--shipping=")) {
                throw new IllegalArgumentException(
                        "Usage: java Main [--shipping=standard|free]");
            }

            String chosen = args[0].substring("--shipping=".length());
            switch (chosen) {
                case "standard":
                    return new Settings(ShippingMode.STANDARD);
                case "free":
                    return new Settings(ShippingMode.FREE);
                default:
                    throw new IllegalArgumentException(
                            "Unknown shipping mode: " + chosen);
            }
        }
    }

    // Abstraction required by the consumer.
    interface ShippingPolicy {
        long feeCents(String destination);
    }

    static void requireDestination(String destination) {
        Objects.requireNonNull(destination, "destination");
        if (destination.isBlank()) {
            throw new IllegalArgumentException("destination is blank");
        }
    }

    // Example default: flat fee, no resources to close.
    static final class StandardShippingPolicy implements ShippingPolicy {
        private final long fixedFeeCents;

        StandardShippingPolicy(long fixedFeeCents) {
            if (fixedFeeCents < 0) {
                throw new IllegalArgumentException(
                        "shipping fee must be non-negative");
            }
            this.fixedFeeCents = fixedFeeCents;
        }

        @Override
        public long feeCents(String destination) {
            requireDestination(destination);
            return fixedFeeCents;
        }
    }

    // Configuration-based replacement: preserves the same behavioral contract.
    static final class FreeShippingPolicy implements ShippingPolicy {
        @Override
        public long feeCents(String destination) {
            requireDestination(destination);
            return 0;
        }
    }

    // Business service does not pick implementations or read args.
    static final class CheckoutService {
        private final ShippingPolicy shipping;

        CheckoutService(ShippingPolicy shipping) {
            this.shipping = Objects.requireNonNull(shipping, "shipping");
        }

        long totalCents(long goodsCents, String destination) {
            if (goodsCents < 0) {
                throw new IllegalArgumentException(
                        "goods price must be non-negative");
            }
            requireDestination(destination);
            long fee = shipping.feeCents(destination);
            if (fee < 0) {
                throw new IllegalStateException(
                        "shipping policy violated its contract");
            }
            return Math.addExact(goodsCents, fee);
        }
    }

    // Root returns the entry points needed by the application.
    static final class Application {
        final CheckoutService checkout;
        final ShippingMode selectedMode;

        Application(CheckoutService checkout, ShippingMode selectedMode) {
            this.checkout = Objects.requireNonNull(checkout, "checkout");
            this.selectedMode =
                    Objects.requireNonNull(selectedMode, "selectedMode");
        }
    }

    // COMPOSITION ROOT: only this place knows concrete implementation classes.
    static Application compose(Settings settings) {
        Objects.requireNonNull(settings, "settings");

        ShippingPolicy policy;
        switch (settings.shippingMode) {
            case STANDARD:
                policy = new StandardShippingPolicy(1_500);
                break;
            case FREE:
                policy = new FreeShippingPolicy();
                break;
            default:
                // Guard in case the enum grows before wiring is updated.
                throw new IllegalArgumentException(
                        "Shipping mode is not wired");
        }

        CheckoutService checkout = new CheckoutService(policy);
        return new Application(checkout, settings.shippingMode);
    }

    // Test double: observes how the service calls the contract.
    static final class RecordingShippingPolicy implements ShippingPolicy {
        final List<String> destinations = new ArrayList<>();
        private final long fee;

        RecordingShippingPolicy(long fee) {
            if (fee < 0) {
                throw new IllegalArgumentException("fee is negative");
            }
            this.fee = fee;
        }

        @Override
        public long feeCents(String destination) {
            requireDestination(destination);
            destinations.add(destination);
            return fee;
        }
    }

    public static void main(String[] args) {
        Settings settings = Settings.fromArgs(args);
        Application app = compose(settings);

        long total = app.checkout.totalCents(10_000, "HCM");
        long expected = settings.shippingMode == ShippingMode.STANDARD
                ? 11_500 : 10_000;
        if (total != expected) {
            throw new AssertionError("unexpected configured policy");
        }

        // Swap dependency in tests without editing CheckoutService.
        RecordingShippingPolicy fake = new RecordingShippingPolicy(250);
        CheckoutService underTest = new CheckoutService(fake);
        long testedTotal = underTest.totalCents(8_000, "DN");
        if (testedTotal != 8_250
                || !fake.destinations.equals(List.of("DN"))) {
            throw new AssertionError("incorrect service interaction");
        }

        String chosen = app.selectedMode == ShippingMode.STANDARD
                ? "standard" : "free";
        System.out.println("Selected shipping: " + chosen);
        System.out.println("Total: " + total + " cents");
        System.out.println("Plain Java verification: PASS");
    }
}
```

Compile and run with no configuration option specified:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Selected shipping: standard
Total: 11500 cents
Plain Java verification: PASS
```

Explicitly select the replacement implementation:

```bash
java Main --shipping=free
```

Output:

```text
Selected shipping: free
Total: 10000 cents
Plain Java verification: PASS
```

Invalid configuration is rejected:

```bash
java Main --shipping=fre
```

The program throws `IllegalArgumentException` with message `Unknown shipping mode: fre` and **refuses to proceed** with creating `CheckoutService` using an unrequested default. In this console exercise, the failure surfaces as an exception; real applications can translate it into a clear configuration error at bootstrap.

### 6.3. What the example proves

1. **Explicitly conditioned default:** only when no arguments are given does `Settings.fromArgs` pick `STANDARD`. An invalid value is not treated as "no value."
2. **Intentional override:** `--shipping=free` selects `FreeShippingPolicy` inside the composition root. The consumer stays unchanged.
3. **No global locator:** `CheckoutService` receives `ShippingPolicy` via constructor and can be instantiated independently in unit tests.
4. **Shared contract:** both policies reject invalid destinations and return non-negative fees.
5. **Configuration and usage separated:** `Settings` is parsed only at startup; `CheckoutService` does not inspect CLI arguments on every calculation.
6. **Selection vs. execution not conflated:** the program demonstrates pure calculation with no resources to open/close. If real adapters hold connections/threads, the composition root must also handle their lifecycles.

**Limitation:** the free-shipping policy in this example is chosen for **the entire process**. If a promotion applies only to eligible orders, swapping the policy at startup cannot satisfy the business rule. You then need a per-order policy selector with its own rules, injected as a collaborator.

## 7. When replacement conditions depend on each request

Consider when not every buyer receives the same policy:

```java
// Domain design sketch; not standalone runnable Java.
interface ShippingQuoteService {
    long feeCents(Order order);
}

final class RuleBasedShippingQuoteService implements ShippingQuoteService {
    private final ShippingPolicy standard;
    private final ShippingPolicy promotion;
    private final PromotionEligibility eligibility;

    RuleBasedShippingQuoteService(
            ShippingPolicy standard,
            ShippingPolicy promotion,
            PromotionEligibility eligibility) {
        this.standard = standard;
        this.promotion = promotion;
        this.eligibility = eligibility;
    }

    public long feeCents(Order order) {
        ShippingPolicy chosen = eligibility.isEligible(order)
                ? promotion : standard;
        return chosen.feeCents(order.destination());
    }
}
```

Here the composition root wires **both implementations** and injects them into `RuleBasedShippingQuoteService`. Deciding which order gets the promotion belongs to `PromotionEligibility`, a business contract/policy. Do not drag request data into bootstrap code just to reduce class count.

This differs from choosing an implementation by deployment environment: **startup selection** is usually stable across the graph's lifetime, while **business routing** executes per command or event. Both can use DI, yet carry **different responsibilities and condition-evaluation times**.

## 8. Multiple implementations: handling ambiguity and priority

When multiple implementations of the same contract exist, an **unambiguous** selection rule is required.

| Situation | Design to consider |
| --- | --- |
| Zero implementations for a required dependency | Wiring error; never create a consumer missing a dependency |
| Exactly one selected implementation | Inject that implementation directly via the contract |
| Multiple qualifying implementations | Needs selection conditions, qualifiers, keys, or an explicitly ordered strategy collection |
| A default plus one valid override | Override takes precedence per documented config policy |
| Two overrides both claiming priority | Throw configuration error or apply an intentional, tested precedence rule |
| Override missing dependencies or misconfigured | Startup failure; fall back only when **a safe fallback policy exists** |

A simple way to express the rule:

```text
If configuration is valid and specifies an override:
    use the selected override
If configuration leaves it unspecified and default is permitted:
    use the default
If configuration is invalid, missing required parts, or ambiguous:
    halt wiring and report an error
```

Do not rely on **classpath scan order**, filenames, unspecified registration order, or "first bean found" to pick a critical dependency. When a decision has business meaning or affects data, express and test it explicitly.

### 8.1. When defaults are forbidden

Example real payment configuration:

```text
mode=production
paymentProvider=<required>
```

If `paymentProvider` is missing, silently wiring a `FakePaymentGateway` or no-op adapter could make the application pretend payments succeeded. Here, **failing fast is safer than having a default**. Conversely, for a console teaching tool calculating shipping fees, a documented `"standard"` default makes sense.

### 8.2. Do not swap a contract for an incompatible implementation

A new adapter might implement the same interface yet change semantics: returning negative fees as error codes, using a different currency unit, or throwing undocumented exceptions. Wiring would type-check, yet the service would produce wrong results.

Verify not only **type compatibility** but also **behavioral substitutability**. This is a vital aspect of the **Liskov Substitution Principle (LSP)** in DI systems.

## 9. Comparing manual selection and DI containers

In plain Java, the composition root uses `if`, `switch`, or factories to pick instances. With a DI container, the same decision may be expressed by:

- Registering a default binding for an interface.
- Attaching qualifiers or names to distinguish implementations.
- Choosing implementations by environment, profile, or validated configuration.
- Conditionally registering a fallback binding only when no specific binding exists, if supported by the framework.
- Providing a factory/provider to create implementations per demand and lifecycle.

Exact behavior **varies by framework**. For instance, in parts of the Spring ecosystem, `@Primary` **prefers one candidate when multiple matching beans exist**, while conditional annotations/configurations decide whether a bean is registered at all. These two mechanisms **are not identical**: preferring a candidate at resolution time differs from registering a default only if no other implementation exists. Rules for profiles, auto-configuration, bean names, and precedence must be checked for your framework and version.

To avoid misunderstanding, the following is **conceptual pseudocode**, not an exact Java/Spring API:

```text
registerDefault(ShippingPolicy, StandardShippingPolicy)
when(config.shipping == "free"):
    replace(ShippingPolicy, FreeShippingPolicy)
if(config.shipping is unknown):
    failStartup()
```

No container understands those lines unless translated into its actual API configuration. What matters is preserving **the intent to choose one implementation conditionally and reject ambiguous or invalid cases**, just as `compose(Settings)` does in plain Java.

### 9.1. Replacing a bean does not automatically clean up old resources

If the default holds clients, threads, connection pools, or listeners, choosing a replacement can affect:

- **Scope:** singleton or per-request/per-task instance?
- **Ownership:** who creates, who closes, and who cleans up if startup fails?
- **Readiness:** does successful object construction mean the backend is ready?
- **State:** if swapping implementations while handling requests, how are in-flight data and tasks preserved?

In the plain Java example, both policies only perform arithmetic and need no closing. With a real `NotificationSender`, choosing the right adapter is only **part** of bootstrap: the root must also coordinate activation, shutdown, and errors.

### 9.2. Test overrides differ from production overrides

In unit tests, replacing `ShippingPolicy` with `RecordingShippingPolicy` is normal to observe calls. Production must never enable a test double due to missing configuration. Keep **test wiring**, **local wiring**, and **production wiring** clearly separated; test that each deployment configuration selects the right adapter and rejects disallowed options.

## 10. Testing selection conditions and contracts

Two distinct concerns need testing:

1. **Selection/wiring:** which configuration yields which instance?
2. **Behavior/contract:** does each instance uphold the rules consumers rely on?

A minimal test matrix for the example:

| Input / condition | Expected result | Test type |
| --- | --- | --- |
| No option passed | Selects `STANDARD`, total = 11,500 cents | Wiring/composition |
| `--shipping=standard` | Selects `STANDARD` | Wiring |
| `--shipping=free` | Selects `FREE`, total = 10,000 cents | Wiring/composition |
| `--shipping=fre` | Throws `IllegalArgumentException`, no fallback | Validation |
| Multiple unsupported options | Throws syntax error | Validation |
| Blank destination | Both policies reject | Contract |
| Valid destination | Both policies return non-negative values | Contract |
| Test double fee = 250 | `CheckoutService` uses exact fee and destination | Unit test |
| Policy violates contract (returns negative) | Consumer detects instead of adding negative fee | Defensive unit test |
| Sum overflows `long` | `Math.addExact` throws error | Boundary test |

**You do not need to run the entire real system for every unit test**. `CheckoutService` is instantiated directly with a fake; selection tests can invoke `Settings.fromArgs` and `compose` separately. When using a real container, add startup/configuration integration tests because annotations and registration rules can behave differently from intended wiring.

### 10.1. Contract tests across multiple implementations

Example verifying that every policy rejects blank destinations:

```java
// Uses nested classes inside Main.java from Section 6.
for (Main.ShippingPolicy policy : java.util.List.of(
        new Main.StandardShippingPolicy(1_500),
        new Main.FreeShippingPolicy())) {
    try {
        policy.feeCents("  ");
        throw new AssertionError("policy accepted blank destination");
    } catch (IllegalArgumentException expected) {
        // Expected contract behavior.
    }
}
```

The illustration above highlights an important limitation of manual exception checks: `AssertionError` is **not** caught by `catch (IllegalArgumentException)`, so if the policy returns normally, the check fails. In real projects, use a proper test framework for clearer failure reporting.

If adapters use networks, databases, or system clocks, add integration tests and real failure scenarios; a fake upholding a contract does not prove real adapters work properly.

## 11. Common anti-patterns

| Practice | Risk | Fix |
| --- | --- | --- |
| Service reads env vars and calls `new` on adapters | Direct coupling to config and infrastructure | Root reads config, creates instance, injects via contract |
| Unknown option silently falls back to default | Masks config errors, runs wrong policy | Use default only on valid condition; fail fast otherwise |
| Default is a no-op for a mandatory operation | Can silently lose data or transactions | No production default when business requires a real connection |
| Multiple implementations exist and picks "the first one" | Non-deterministic and hard to reproduce | Use explicit conditions, qualifiers, or selection keys |
| Per-request selection done at bootstrap | Lacks request data or forces shared mutable state | Move rules into a business selector/strategy |
| Creating a new client on every use | High I/O cost, unclear resource ownership | Create adapters in proper scope; manage lifecycle at root/factory |
| Replacement matches type but returns different units | Violates behavioral contract | Write contract tests and invariant checks |
| Feature flag changes without changing object graph | Assuming runtime automatically swaps implementations | Clarify startup selection vs. dynamic routing |
| Scoped dependency retained by a singleton after request | Captive dependency, leaked request state | Use factory/provider/params at the right time and valid scope |
| Testing each implementation without testing config | Miswiring still reaches production | Test default, override, invalid, and ambiguous cases |

## 12. Controlled component selection workflow

When adding a new implementation to the system:

1. **Define consumer needs.** What capability does it genuinely require? Should you keep the current contract or create a narrower abstraction?
2. **Document the contract.** Inputs/outputs, units, side effects, errors, and valid ranges must align across implementations.
3. **Decide whether a default exists.** Which environments use it, when does it apply, and when must config be required?
4. **Define replacement conditions.** Option, profile, rollout, capability, or business data? Evaluated at startup or per request?
5. **Centralize selection where responsibility belongs.** Root/configuration picks for the whole graph; business policy picks per order/request.
6. **Define precedence.** If multiple implementations qualify, specify tie-breaking or ambiguity failure.
7. **Check lifecycles.** Who creates, shares, starts, and closes the implementation? Is there request state or resources that could outlive their scope?
8. **Test wiring and contracts.** Test default, override, typos, missing config, contract violations, and failure scenarios.
9. **Ensure operational observability.** Log the selected mode/implementation without leaking secrets; never silently change policies on failure.
10. **Anticipate future changes.** Does a new implementation require editing consumers or only adding a binding/config? If many consumers need edits, revisit abstraction boundaries.

## 13. Self-check

**Scenario A.** A production application needs a real `PaymentGateway`. Configuration omits the provider, so the root defaults to `FakePaymentGateway` and returns "successful" transactions. Should this default remain?

**Hint:** No. A fake default is unacceptable for real payments. Refuse startup when mandatory configuration is missing, and add checks preventing test adapters from deploying to production.

**Scenario B.** `CheckoutService` accepts only `ShippingPolicy`. The root picks `StandardShippingPolicy` when no option is given and `FreeShippingPolicy` when `--shipping=free` is passed. The service knows neither class name. Is this DI?

**Hint:** Yes. The root chooses the concrete dependency and injects it via constructor; this is manual DI. Policy differences are resolved at the selection boundary.

**Scenario C.** `shipping=fre` is mistyped, and the app silently reverts to standard. Why is this more dangerous than throwing an error?

**Hint:** Because a typo can cause software to run an unintended policy without operators noticing. Distinguish **unspecified** from **invalidly specified**.

**Scenario D.** Two `RateProvider` implementations implement the same interface, but one returns cents while the other returns dollars using the same `long` type. Can they be swapped freely?

**Hint:** No. They do not preserve contract semantics despite compiling. Standardize units or convert inside an adapter, then verify with contract tests.

**Scenario E.** Each request must pick a discount policy based on customer tier. The team plans to read `System.getenv("CUSTOMER_TIER")` in the root to pick one instance for the whole app. What is wrong?

**Hint:** This decision depends on **per-request data**, not a single startup setting. Use a selector/business policy injected with the needed strategies.

**Scenario F.** A container holds two beans implementing `ReceiptSender`. The team assumes "whichever bean is scanned first will be injected." What should be done?

**Hint:** Clarify selection rules per framework: qualifiers, names, priority, or conditional registrations. When configuration is ambiguous, fail rather than relying on unspecified scan order.

**Scenario G.** The default uses a shared app-scoped client, while the replacement uses a per-request session. Can you swap by holding the new session inside a singleton `NotificationService`?

**Hint:** You cannot swap implementations while keeping incompatible lifetime assumptions. Change how the dependency is supplied per scope, using a factory/provider or structuring short-lived graph parts per request with guaranteed cleanup.

## 14. Key takeaways

- **A default implementation** is a permitted choice when conditions do not call for replacement; it is not a catch-all error handler.
- **A replacement implementation** must uphold the same contract and be chosen under explicit, testable conditions.
- **The composition root** selects dependencies for the object graph; **consumers only use contracts**, without reading config or instantiating adapters.
- **Missing required configuration or invalid configuration must fail early.** An inappropriate default can be more dangerous than a failed startup.
- **Startup selection and per-request selection are two different problems**; the latter usually belongs to business policy.
- **DI containers only automate selection and wiring** per configuration; you still must understand precedence, conditions, scope, lifecycle, and contract behavior.

When defining a default, ask: **"Why is this a safe choice when no override is present, which conditions legitimately allow replacement, and what must happen if configuration is invalid?"** Answering these three questions keeps the system flexible without trading correctness for convenience.
