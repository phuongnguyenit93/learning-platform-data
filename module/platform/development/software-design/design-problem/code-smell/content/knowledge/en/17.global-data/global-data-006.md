# Passing Dependencies Explicitly Based on Usage Needs

## Learning Objectives

After this lesson, you will be able to:

- Explain why **Global Data** becomes a code smell when business components read or mutate shared state that **signatures and dependency structures do not reveal**.
- Distinguish **immutable constants**, **shared configuration**, **framework-managed lifecycle services**, and **mutable global state**, avoiding the conclusion that all shared data is wrong.
- Choose an appropriate dependency-passing style: **constructor injection**, **method parameters**, **factory/composition root**, **value objects**, or **interfaces/ports** only when they add real value.
- Identify **which consumers actually need a dependency**, rather than replacing globals with an `AppContext` object or overly long parameter lists threaded through every layer.
- Verify using **callers, tests, change history, metrics, runtime configuration, and concurrency scope**, then refactor step-by-step while preserving behavior.

## 1. What Is Global Data?

**Global Data** is data or state accessible from many places without being passed explicitly through normal APIs. In Java, common manifestations include:

- Mutable `static` fields.
- A singleton holding configuration or state accessed directly by many classes.
- Global service locators or registries.
- Caches, configuration maps, or request state stored in shared locations.
- `System.getProperty(...)`, environment variables, system time, or configuration read directly in many places.

Not all of them are bad. A constant:

```java
public static final int MAX_ITEMS_PER_PAGE = 100;
```

can be completely appropriate **if the value is genuinely a fixed convention, environment-independent, and has a single clear owner**.

The issue worth investigating is:

> **A function looks like it depends only on its parameters, yet its actual behavior also depends on data that can change elsewhere without the caller seeing it.**

Example:

```java
long shippingFeeVnd(long subtotalVnd) {
    return subtotalVnd >= GlobalSettings.freeShippingThresholdVnd
        ? 0L
        : GlobalSettings.standardFeeVnd;
}
```

Looking at the signature, a reader sees only `subtotalVnd`. Yet the outcome also depends on two global fields. If another test alters them or a new requirement updates config at runtime, the exact same input can return different outputs.

**A code smell is a hypothesis about coupling and maintainability, not automatically a bug.** Understand the data source, lifecycle, and mutation rights before refactoring.

## 2. Why Do Implicit Dependencies Make Changes Harder?

An **explicit** dependency appears in a constructor, method parameter, or the contract of an injected object:

```java
QuoteService(ShippingFeePolicy policy);
PriceQuote quote(long eligibleSubtotalVnd);
```

Readers can immediately see `QuoteService` needs a fee policy and must supply one upon construction.

An **implicit** dependency can be fetched directly at the usage site:

```java
final class QuoteService {
    PriceQuote quote(long eligibleSubtotalVnd) {
        long fee = GlobalSettings.feeFor(eligibleSubtotalVnd);
        // ...
        throw new UnsupportedOperationException("Illustrative");
    }
}
```

This commonly causes four problems:

1. **Hard to determine blast radius.** One config change can affect many components that declare no dependency.
2. **Hard to write independent tests.** Tests must mutate shared data and carefully restore state for subsequent tests.
3. **Hard to control lifecycles.** Per-request, per-tenant, or point-in-time configuration can mix with process-lifetime state.
4. **Hard to identify ownership.** Multiple classes read/write the same variables without knowing who upholds invariants.

However, **exposing every detail by adding ten parameters to every method is not the answer either**. The goal is **explicit dependencies at the boundaries where they are genuinely needed**, with a compact and semantically accurate model.

## 3. Types of Data Commonly Lumped Together as "Global"

Before changing code, classify the data.

| Category | Example | Primary Risk | Way to Reason About It |
| --- | --- | --- | --- |
| **Truly immutable constants** | A fixed protocol identifier | Mistaking changeable business constants for permanent conventions | Can stay `static final` if contract is clear |
| **Startup-time configuration** | Fee threshold, timeout, endpoint read at service boot | Components reading config inconsistently or hard to test | Parse once at composition root, pass typed values |
| **Runtime-mutable shared state** | Feature flags, exchange rates, session state, caches, counters | Race conditions, unintended edits, reading mixed versions | Clarify owner, lifetime, snapshots/versions, and update path |
| **Per-request/tenant data** | Locale, current user, delivery zone | Cross-request data leaks or wrong context usage | Pass per call or via request context at right boundary |
| **Cross-process source of truth** | Balances, inventory, order status in database | Lost updates, stale reads, concurrent writes | Authoritative owner, transactions, and sync contracts |
| **Dependencies on external systems** | Clock, HTTP client, payment gateway | Tests depend on time/network; coupling to SDKs | Inject interfaces or standard objects when valuable |

A `static final` field **does not guarantee immutable contents**. For example:

```java
static final List<String> ENABLED_MARKETS = new ArrayList<>();
```

The reference cannot be reassigned, yet the `ArrayList` contents remain mutable. If callers can `add` or `clear`, that is shared state needing control.

## 4. Running Example: Quoting Depending on Global Configuration

Assume an illustrative system with these rules:

- Standard shipping fee is **30,000 VND**.
- Orders with an **eligible subtotal of at least 500,000 VND** get free shipping.
- Input totals are non-negative VND.
- Discounts, taxes, and shipping zones are not considered yet.
- The quote contains pre-fee subtotal, shipping fee, and payable total.

This is a **lesson specification**, not a real production system's default policy. Real projects must clarify pre/post-discount thresholds, price-lock timing, and rounding rules.

### 4.1. Before: Configuration Mutable from Anywhere

```java
final class GlobalShippingSettings {
    static volatile long freeShippingFromVnd = 500_000L;
    static volatile long standardFeeVnd = 30_000L;

    private GlobalShippingSettings() {}
}

record PriceQuote(
    long eligibleSubtotalVnd,
    long shippingFeeVnd,
    long payableVnd
) {}

final class QuoteService {
    PriceQuote quote(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long fee = eligibleSubtotalVnd
                >= GlobalShippingSettings.freeShippingFromVnd
            ? 0L
            : GlobalShippingSettings.standardFeeVnd;

        return new PriceQuote(
            eligibleSubtotalVnd,
            fee,
            Math.addExact(eligibleSubtotalVnd, fee)
        );
    }
}
```

The `quote()` method takes one parameter, yet **is not a pure function of that input**: its output can change because somewhere else wrote to `GlobalShippingSettings`.

For instance, if a test or operational task runs:

```java
GlobalShippingSettings.freeShippingFromVnd = 700_000L;
```

then the exact same call `quote(600_000L)` yields a different fee than before. When mutation sites are undocumented, this becomes **temporal coupling**: you must know **when global data changed** to predict results.

#### Problems Persist Even with `volatile`

`volatile` gives visibility guarantees for reads/writes of **individual fields** under the Java memory model, yet it does not make **a pair of related values** update atomically together.

Suppose a thread updates:

```java
GlobalShippingSettings.freeShippingFromVnd = 700_000L;
GlobalShippingSettings.standardFeeVnd = 35_000L;
```

Another thread might read **the new threshold with the old fee**, depending on interleaving timing. If policy requires both values to belong to the same version, two separate fields are insufficient.

Furthermore, `volatile` **does not resolve responsibility**: who may mutate it, when, and should quotes within one transaction use mixed versions?

### 4.2. Before Structure Reveals Hidden Dependencies

```mermaid
flowchart TD
    A["CheckoutController"] --> B["QuoteService.quote(subtotal)"]
    B -. "reads implicitly" .-> C["GlobalShippingSettings"]
    D["Test A"] -->|"writes threshold"| C
    E["Admin task"] -->|"writes fee"| C
    F["Another service"] -. "reads implicitly" .-> C
```

Dashed arrows are **dependencies missing from `QuoteService`'s signature or constructor**. This diagram illustrates a scenario; in a real system, inspect actual callers and writers before concluding.

## 5. After: Typed Configuration Object with Clear Ownership

If threshold and fee are fixed configuration **for the lifetime of a `QuoteService`**, group them into an immutable value:

```java
record ShippingRules(
    long freeShippingFromVnd,
    long standardFeeVnd
) {
    ShippingRules {
        if (freeShippingFromVnd < 0 || standardFeeVnd < 0) {
            throw new IllegalArgumentException("Negative shipping rules");
        }
    }
}
```

This is a **value object** carrying parameters for **one shipping fee policy**, not an `AppContext` bag holding every piece of application data.

Fee calculation belongs to a dedicated component:

```java
import java.util.Objects;

final class ShippingFeePolicy {
    private final ShippingRules rules;

    ShippingFeePolicy(ShippingRules rules) {
        this.rules = Objects.requireNonNull(rules, "rules");
    }

    long feeVnd(long eligibleSubtotalVnd) {
        if (eligibleSubtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return eligibleSubtotalVnd >= rules.freeShippingFromVnd()
            ? 0L
            : rules.standardFeeVnd();
    }
}
```

And `QuoteService` receives the exact policy it needs:

```java
import java.util.Objects;

final class QuoteService {
    private final ShippingFeePolicy shippingFeePolicy;

    QuoteService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy =
            Objects.requireNonNull(shippingFeePolicy, "shippingFeePolicy");
    }

    PriceQuote quote(long eligibleSubtotalVnd) {
        long fee = shippingFeePolicy.feeVnd(eligibleSubtotalVnd);
        return new PriceQuote(
            eligibleSubtotalVnd,
            fee,
            Math.addExact(eligibleSubtotalVnd, fee)
        );
    }
}
```

In this example:

- `QuoteService` knows no environment variable names, config files, or loading mechanisms.
- `ShippingFeePolicy` owns the fee decision instead of looking up global state.
- `ShippingRules` enforces basic validity invariants for **the paired policy values**.
- Tests can instantiate **two distinct configurations** without mutating shared `static` fields.
- An instantiated `QuoteService` holds a **fixed rule version** because `ShippingRules` is a record of immutable primitive components.

This clarifies **dependency boundaries**. It does not yet prove the entire application is concurrency-safe or supports hot config reloads; those require separate design.

### 5.1. Wiring at the Composition Root

The **composition root** is where dependencies are assembled, typically near application startup or use-case creation. Pure Java example:

```java
ShippingRules rules = new ShippingRules(500_000L, 30_000L);
ShippingFeePolicy policy = new ShippingFeePolicy(rules);
QuoteService quoteService = new QuoteService(policy);

PriceQuote quote = quoteService.quote(499_999L);
// shippingFeeVnd = 30_000L; payableVnd = 529_999L
```

In a real application, config may come from environment variables, files, secret managers, or config services. What matters is **reading and validating at the appropriate boundary**, then passing validated values to consumers.

**You do not need to write a custom DI framework** to do this. Plain constructors can suffice. DI frameworks help when an app has lifecycles, scopes, and complex dependency graphs to manage, yet they do not replace defining sound contracts.

### 5.2. Diagram After Switching to Explicit Dependencies

```mermaid
flowchart TD
    A["Composition root: read and validate configuration"] --> B["ShippingRules: immutable value"]
    B --> C["ShippingFeePolicy"]
    C --> D["QuoteService"]
    D --> E["PriceQuote"]
    F["Controller / use case"] -->|"subtotal"| D
```

Only components that **actually use the policy** receive it. The controller does not need `ShippingRules` if it only calls `QuoteService.quote()`.

## 6. What Do Tests Prove Has Improved?

Protect **business rules** before restructuring, and add tests for **isolation between objects**.

### 6.1. JUnit 5 Tests for Fee Policy

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy =
        new ShippingFeePolicy(new ShippingRules(500_000L, 30_000L));

    @Test
    void chargesBelowThreshold() {
        assertEquals(30_000L, policy.feeVnd(499_999L));
    }

    @Test
    void waivesFeeExactlyAtThreshold() {
        assertEquals(0L, policy.feeVnd(500_000L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeVnd(-1L)
        );
    }

    @Test
    void rejectsInvalidConfiguration() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ShippingRules(-1L, 30_000L)
        );
    }
}
```

These tests verify **boundary inputs** and configuration invariants per lesson assumptions. They do not yet cover overflow in final totals, order contents, taxes, or payment.

### 6.2. Two Instances Using Separate Configurations Without Interference

A key advantage of dependency injection is that tests can construct independent environments:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class QuoteServiceTest {
    @Test
    void twoServicesUseTheirOwnShippingRules() {
        QuoteService regionA = new QuoteService(
            new ShippingFeePolicy(new ShippingRules(500_000L, 30_000L))
        );

        QuoteService regionB = new QuoteService(
            new ShippingFeePolicy(new ShippingRules(700_000L, 35_000L))
        );

        PriceQuote quoteA = regionA.quote(600_000L);
        PriceQuote quoteB = regionB.quote(600_000L);

        assertEquals(0L, quoteA.shippingFeeVnd());
        assertEquals(35_000L, quoteB.shippingFeeVnd());
        assertEquals(600_000L, quoteA.payableVnd());
        assertEquals(635_000L, quoteB.payableVnd());
    }
}
```

This **illustrates per-object configuration**, without claiming the real system has region A/B policies.

No test has to back up old global values and restore them in `finally` or `@AfterEach`. Both services coexist without mutating shared state.

### 6.3. Structural Tests Do Not Equal Full-System Verification

Before migrating a real application from globals to injected dependencies, also verify:

- All important consumers receive the right configuration version.
- DI registration, application startup, and deployment environments work.
- Finalized orders/invoices use **confirmed amounts**, rather than recomputing under new policies.
- If config reloads dynamically, update mechanics adhere to the contract.
- Error flows and transactional operations retain expected ordering and results.

**Green tests speak only for the tested cases.** They do not prove the design suits every environment or concurrency scenario.

## 7. When to Use Constructor Injection vs. Method Parameters?

Passing dependencies explicitly **does not mean putting every piece of data into constructors**. Examine **lifetime and responsibility**.

### 7.1. Constructor Injection: Dependencies Stable Across Object Lifetime

Usually fits **services or policies** an object always needs to fulfill its responsibility:

```java
final class OrderQuoteService {
    private final ShippingFeePolicy shippingFeePolicy;

    OrderQuoteService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = shippingFeePolicy;
    }

    PriceQuote quote(long subtotalVnd) {
        // Uses shippingFeePolicy to construct a quote.
        // ...
        throw new UnsupportedOperationException("Structural example");
    }
}
```

Benefits:

- An object cannot be validly constructed without its required dependencies.
- Tests can substitute policies with controlled configurations.
- Constructor structure shows what the component depends on.
- One configuration applies consistently across the object's lifetime.

**However:** constructors should not accept dozens of services if the object handles one small job; that may indicate **Large Class** or overbroad responsibility, not a reason to create a shared `AppContext` to hide them.

### 7.2. Method Parameters: Values Varying Per Call

A value such as `Locale`, `ZoneId`, `ShippingRegion`, or user-specific `DiscountCode` can change with every request. If an algorithm needs that value **per invocation**, a method parameter usually expresses the contract clearest:

```java
String formatAmount(Money amount, java.util.Locale locale);
long quoteShipping(ShippingRegion region, long eligibleSubtotalVnd);
```

There is no need to store `locale` inside a singleton or mutable field altered across requests.

#### Distinguish Values from Services

- `Locale locale` is usually a **call input** varying per user.
- `ShippingFeePolicy policy` is usually a **stable dependency** of a pricing component.
- `PaymentGateway gateway` can be an **I/O service** injected into an application service.
- `RequestId requestId` can be a **per-request value** for tracing, yet pure calculations that don't use it shouldn't be forced to take it.

### 7.3. Factory or Composition Root: Choosing Implementations

When there are two providers or two configuration sets, the **assembly layer** should select the fitting implementation and hand it to the consumer.

Do not let every method do:

```java
PaymentGateway gateway =
    GlobalServiceLocator.get(PaymentGateway.class);
```

If business logic must query a service locator mid-calculation, the dependency structure remains **hidden** even without `static GlobalConfig`.

**Dependency injection is valuable because dependencies are explicit and substitutable**, not because of a framework's name. A global service locator shifts dependency lookup to another API while keeping hidden-dependency risks.

### 7.4. Passing Style Selection Table

| Need | Approach to Consider | Reason |
| --- | --- | --- |
| Policy fixed for the object's lifetime | Constructor injection | Clear required dependencies, easy test setup |
| Data varying per request/call | Method parameter or request value object | Prevents mixing contexts across requests |
| Reading technical config from environment | Composition root / configuration adapter | Centralizes parsing, validation, and defaults |
| Picking one of several gateways at startup | Factory / DI registration | Consumer knows only the contract it needs |
| Configuration updated while running | Provider/snapshot with clear contract | Requires defining versioning, consistency, and read timing |
| Finalized transaction state | Domain aggregate/record persisted with owner | Independent of current global value |
| Unchanging mathematical or protocol constants | Named constants | No need to inject what is fixed |
| Temporary state of one calculation | Local variables | Eliminates unnecessary shared state |

## 8. Do Not Replace Globals with a Giant `AppContext`

A common "fix" wraps all global variables into one class and passes that class to every function:

```java
record AppContext(
    ShippingRules shippingRules,
    PaymentGateway paymentGateway,
    EmailSender emailSender,
    java.time.Clock clock,
    UserSession userSession,
    DatabaseConnection connection
) {}

long shippingFee(AppContext context, long subtotalVnd) {
    ShippingRules rules = context.shippingRules();
    return subtotalVnd >= rules.freeShippingFromVnd()
        ? 0L
        : rules.standardFeeVnd();
}
```

In this example, fee calculation **does not need** payment gateway, email, user session, or database. Such an `AppContext` makes signatures look short while **hiding dependencies** and potentially routing sensitive data through places that don't need it.

This situation can relate to a **disguised Long Parameter List**, **Data Clumps without a cohesive boundary**, or **Large Class**.

### Ask "What Does This Consumer Actually Need?"

| Consumer | Actual Dependencies | Data Not Needed |
| --- | --- | --- |
| `ShippingFeePolicy` | `ShippingRules` | Email, user session, database |
| `QuoteService` | `ShippingFeePolicy` | Raw config files, mailer, gateway |
| `CheckoutService` | Pricing + payment + order repository per use case | Policy-dependent, does not need entire app config |
| `NotificationService` | Sender + finalized notification payload | Does not need to recompute fees from global policy |
| `InvoicePresenter` | Saved invoice + formatting locale | Does not need payment gateway or current pricing config |
| Application startup | Config sources, registries, and required factories | Should not leak wholesale into domain |

The right mindset is **passing dependencies according to the component's need, not passing "everything it might ever want."**

### When Does a Context Object Still Make Sense?

A context carrying **cohesive data for a single request** can be useful, for example:

```java
record ShippingQuoteRequest(
    ShippingRegion region,
    long eligibleSubtotalVnd
) {}
```

Both fields jointly represent inputs to one shipping quote calculation. That differs from a service locator or an `AppContext` packing unrelated components.

There is no rule that "context objects are always bad." Examine its **meaning, immutability, lifetime, and usage sites**.

## 9. Clocks and Time: An Easily Overlooked Hidden Dependency

Even without application-defined `static` fields, reading system time inside business logic creates an implicit dependency.

Example:

```java
boolean promotionIsActive(java.time.Instant endExclusive) {
    return java.time.Instant.now().isBefore(endExclusive);
}
```

The outcome depends on **execution time**. Tests near the expiration boundary can fail inconsistently.

If a feature genuinely needs current time, inject `Clock` into the component using it:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class PromotionWindow {
    private final Clock clock;

    PromotionWindow(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    boolean isActive(Instant endExclusive) {
        Objects.requireNonNull(endExclusive, "endExclusive");
        return clock.instant().isBefore(endExclusive);
    }
}
```

Test using a fixed clock:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PromotionWindowTest {
    @Test
    void usesExplicitClockAtBoundary() {
        Instant now = Instant.parse("2026-03-01T00:00:00Z");
        Clock fixed = Clock.fixed(now, ZoneOffset.UTC);
        PromotionWindow window = new PromotionWindow(fixed);

        assertTrue(
            window.isActive(Instant.parse("2026-03-01T00:00:01Z"))
        );

        assertFalse(
            window.isActive(Instant.parse("2026-03-01T00:00:00Z"))
        );
    }
}
```

**Key point:** only `PromotionWindow` needs `Clock` in this example, not every pricing method. Similarly, reading time once at the start of a use case and passing `Instant now` into pure calculations works well when you need **one consistent timestamp throughout the flow**.

Avoid injecting `Clock` into every entity solely to eliminate `Instant.now()` in one spot.

## 10. When Configuration Changes at Runtime

The earlier example used `ShippingRules` immutable **for the object's lifetime**. Yet some systems allow updating fee rates at runtime per tenant or policy version.

If runtime updates are needed, answer first:

1. **Who is allowed to update?** Config admin, pricing service, or an approval workflow?
2. **Which value pairs must stay consistent?** Must threshold and fee belong to the same version?
3. **When is the new version read?** Per quote, per request, or per deployment?
4. **When are fees locked?** On quote view, order confirmation, or transaction recording?
5. **How is historical data handled?** Should it recompute when policy changes?
6. **Does the system run multiple instances?** Is updating one JVM enough?

### 10.1. A Provider with a Clear Contract May Fit

Instead of two `volatile` global fields, model configuration as a snapshot:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class ShippingRulesProvider {
    private final AtomicReference<ShippingRules> current;

    ShippingRulesProvider(ShippingRules initial) {
        current = new AtomicReference<>(
            Objects.requireNonNull(initial, "initial")
        );
    }

    ShippingRules snapshot() {
        return current.get();
    }

    void replace(ShippingRules next) {
        current.set(Objects.requireNonNull(next, "next"));
    }
}
```

If a use case needs **one consistent snapshot** per quote, the orchestrator can fetch:

```java
ShippingRules rulesForThisQuote = provider.snapshot();
ShippingFeePolicy policy = new ShippingFeePolicy(rulesForThisQuote);
long fee = policy.feeVnd(eligibleSubtotalVnd);
```

Here `AtomicReference` allows **swapping a reference to an entire immutable record** instead of updating fields piecemeal. However:

- It does not guarantee synchronized policy updates across **multiple JVMs**.
- It does not define who is authorized to call `replace()`.
- It does not guarantee a single request sticks to one version if it calls `snapshot()` repeatedly at different moments.
- It does not protect previously persisted transaction fees or historical data.
- It does not replace versioning, auditing, and config approval workflows.

In systems with genuine multi-policy requirements, **versioned snapshots or effective dates** may be needed. Do not add them "just in case we need them someday."

### 10.2. Keep the Provider Where It Is Used; Do Not Thread It Everywhere

If only the application service is responsible for selecting the active policy, let the **application service** accept the provider, grab a snapshot, and pass **the fixed values for that use case** down to calculation functions.

Do not force a pure calculation to query a global provider every time it reads a parameter. That both recreates coupling and risks observing mixed versions within one calculation.

## 11. Parallel Tests and Blast Radius

A global mutable field often makes tests **order-dependent**:

```java
@Test
void testWithDiscountedThreshold() {
    GlobalShippingSettings.freeShippingFromVnd = 700_000L;
    // Without restoring, other tests may be affected.
}
```

Some teams work around this by saving and restoring values after each test. That lowers risk yet still runs into trouble when **tests run in parallel** or another task touches the same variable.

With explicit dependencies, each test builds its own objects:

```java
ShippingRules firstRules = new ShippingRules(500_000L, 30_000L);
ShippingRules secondRules = new ShippingRules(700_000L, 35_000L);
```

This eliminates one class of **in-memory shared mutable state** between tests. However, if tests still share a database, files, network, or static caches, manage those dependencies separately; do not conclude "it's injected so races are impossible."

### Meaningful Verification Checkpoints

- Can tests A and B with differing configs run independently without mutating globals?
- Do outcomes depend on test execution order?
- Does a single service instance used by multiple threads retain unintended mutable state?
- Are per-request snapshots used consistently?
- In multi-process systems, do config updates and transactional data have proper synchronization contracts?

**Do not use these tests to claim a distributed system is safe** without inspecting databases, transactions, versioning, and actual mechanics.

## 12. Do Not Confuse Dependency Injection with "Everything Is an Interface"

Another overcorrection is creating an interface for every value and class:

```java
interface IShippingThresholdProvider {
    long getThreshold();
}

interface IShippingFeeProvider {
    long getFee();
}
```

When there is only one pair of immutable values and no need for independent substitution, this creates **Premature Generalization** or **Lazy Class**: extra layers with little new meaning.

A `ShippingRules` record and `ShippingFeePolicy` can suffice. Conversely, an interface for `PaymentGateway` can be highly valuable if it **isolates payment SDK details from the domain** even with a single provider.

Evaluate **contracts, lifecycles, and decision points** before introducing interfaces.

### Dependency Direction Also Matters

If a domain service accepts a concrete HTTP SDK rather than a business-contract port, the dependency is explicit yet still **in the wrong layer**. A small interface reflecting domain needs may be warranted.

If a pure calculation needs only `ShippingRules` values, passing the entire `IConfigurationServerClient` couples it to infrastructure it does not need.

**Explicit dependency does not mean many dependencies.** The target is **the minimal meaningful dependencies sufficient to carry out the responsibility**.

## 13. When Not to Remove Globals or Singletons

Global Data is an **investigation signal**, not an order to refactor everything.

### 13.1. Truly Immutable Constants

Mathematical constants or protocol codes defined by contract fit nicely as shared constants. If they cannot vary by environment or policy, passing them through constructors only adds clutter.

### 13.2. Loggers and Observability Mechanisms

Class- or framework-configured loggers can be reasonable shared utilities. Do not force every calculation to accept a logger solely to expose a technical dependency that doesn't alter business outcomes.

However, if a logger is configured with **per-request sensitive data** or a trace context stored in the wrong scope, still inspect boundaries and lifetimes.

### 13.3. DI-Managed Singletons with Valid State

A **stateless** singleton or one holding immutable config, shared for efficiency, can be appropriate. Check:

- Does it hold mutable state belonging to a request/tenant?
- Is it thread-safe per contract?
- Do its consumers declare dependencies via constructors?
- Is it genuinely the decision owner, or merely a global service locator?

**Singleton does not equal Global Data smell** when access, state, and lifecycle are clearly managed. Conversely, an injected singleton holding uncontrolled mutable config can still exhibit the smell.

### 13.4. Infrastructure-Owned Shared Data

Caches or connection pools can be managed centrally for performance and resource efficiency. This is not automatically wrong, provided ownership, consistency policies, refresh rules, and access bounds are clear.

Do not clone an entire cache per consumer just to "avoid globals"; operational cost can jump while risk remains.

## 14. Connection to Other Code Smells

Passing dependencies explicitly does not just address Global Data—it also tests responsibility boundaries.

| Smell | Common Relationship |
| --- | --- |
| **Long Method** | A function reads global config, calculates prices, charges payments, and sends emails; separating responsibilities clarifies each step's dependencies |
| **Large Class** | A constructor demanding dozens of services can reveal a class carrying too many reasons to change |
| **Duplicate Code** | Multiple sites read and interpret the same fee threshold; moving to an owner-backed policy centralizes rules |
| **Feature Envy** | A service reaches deep into another object's state to run rules belonging to that owner |
| **Shotgun Surgery** | Changing a global policy forces editing many callers/assumptions; distinguish widespread hacks from legitimate multi-layer updates |
| **Long Parameter List** | Threading all dependencies into every function builds long lists; pick the right reception point |
| **Data Clumps** | A set of parameters always traveling together may form a real value object like `ShippingRules` |
| **Mutable Data** | Shared state with many writers elevates risk; ownership and consistent snapshots may matter more than parameter syntax |
| **Lazy Class / Middle Man** | Adding forwarding layers to "inject dependencies" may merely obscure calls |
| **Premature Generalization** | Creating interfaces/providers for every constant makes design more complex than its real value |

**One indicator does not prove all other smells.** Many constructor parameters alone do not prove Large Class; inspect responsibilities and independent reasons to change.

## 15. How to Gather Evidence Before Fixing

Write a falsifiable hypothesis:

> "`QuoteService` reads two mutable values from `GlobalShippingSettings`, so outcomes depend on more than inputs; tests can interfere with each other and changing policies obscures consumers. I will locate all readers/writers, test boundary cases, verify config lifecycle, and move dependencies into a proper policy if evidence holds."

### 15.1. Reader/Writer Map

| Data | Who Reads? | Who Writes? | Write Timing | Proposed Owner |
| --- | --- | --- | --- | --- |
| Free threshold | Quote/pricing | Config loader? Admin task? | Startup or runtime? | Pricing configuration owner |
| Standard fee | Quote/pricing | Config loader? Admin task? | Startup or runtime? | Same fee policy version |
| Per-request locale | Presenter/UI | Request handler | Every request | Request input, not global |
| Current time | Promotion eligibility | System time source | Execution time | Clock/instant passed at right spot |
| Finalized order fee | Invoice/email/report | Checkout confirmation | Upon order confirmation | Order/transaction record |
| Available inventory | Checkout, operations | Inventory owner | Concurrent commands | Inventory service + DB transaction |

Question marks in the table mean **no evidence from the real system yet**. Do not record owners or write timings as facts before investigating.

### 15.2. Inspecting Callers and Configuration Sources

Look for:

1. Where `static` fields or singleton state are defined, read, and written.
2. Direct calls to `System.getProperty`, `System.getenv`, or config clients.
3. Services fetched from global registries or service locators.
4. Methods relying on system time, random generators, or default locales.
5. DI initialization, profile/tenant/config overrides, and dynamic reload points.
6. Data paths from input to **business decisions** and where values are finalized.
7. Whether config can change mid-calculation for a single request.

Searching only for `static` can miss mutable singletons, ThreadLocals, framework registries, or environment reads. Conversely, **never treat every `static final` as a risk**.

### 15.3. Hypothesis-Driven Tests

A meaningful verification suite can include:

- Two differently configured instances yield distinct results **without interfering with each other**.
- Invalid data is rejected **at the configuration boundary**.
- Outputs below/at/above thresholds remain unchanged across refactoring.
- Time-dependent logic uses a fixed clock/instant in tests.
- Startup config, DI wiring, and deployment artifacts match.
- Under hot reload, a single request uses one consistent policy snapshot.
- Invoice and email flows read finalized amounts rather than recomputing under new config.

With multiple workers or services, tests/documentation for config versioning and transactions may be needed beyond local class tests.

### 15.4. Change History

Read related commits/PRs and bugs:

- Have tests failed due to execution order or a test forgetting to reset globals?
- Did changing a threshold require updating multiple formulas or config read sites?
- Were there incidents because production and staging used different config sources?
- Were there bugs where one request read a new threshold and an old fee?
- Which boundary was the global originally introduced to serve? Is that boundary still needed?

**Do not assume** every multi-file commit is Shotgun Surgery. Genuine policy changes may legitimately require updating APIs, UI, DB, and tests together.

### 15.5. Metrics to Locate, Not to Pass Judgment

| Signal/Metric | Hint | Limitation |
| --- | --- | --- |
| Reader count of a global | Potential blast radius | Sharing an immutable constant can be sound |
| Writer count and write timing | Hidden race/side-effect risk | One owner can validly have multiple write ops |
| Number of tests relying on state resets | Sign of inter-test coupling | Tests may share DB/files, not just globals |
| Config keys read directly in domain | Scattered infrastructure dependencies | A boundary adapter reading config is fine |
| Constructor dependency count | Prompt to check class responsibility | Many dependencies can be valid for orchestrators |
| Unused context fields | Sign of overly broad passing | A contracted context may still legitimately carry full data |
| Regression bugs and co-change | Observable maintenance impact | Depends on measurement scope and commit hygiene |
| Complexity and LOC | Signals where to read closely | Does not directly measure dependency clarity |

There is no universal threshold like "more than two consumers requires injection" or "one static setter is unacceptable." Cross-check scope, invariants, and operations.

## 16. Step-by-Step Refactoring Instead of Changing Everything at Once

A small, verifiable roadmap:

1. **Pick one business decision** reading globals, e.g., free shipping threshold.
2. **Define the current contract**: values, units, config sources, error conditions, and effective timing.
3. **Add protective tests**: boundary results and isolation, plus integration tests if config is framework-loaded.
4. **Create named values** like `ShippingRules`, rather than copying all global state into a shared context.
5. **Move logic to its owner** such as `ShippingFeePolicy`, and inject dependencies via constructor if stable.
6. **Assemble at the composition root**, keeping business logic out of environment reads or service locators.
7. **Migrate callers incrementally**; temporary adapters can maintain API compatibility, but avoid two long-lived sources of truth.
8. **Verify runtime and tests**: outputs, errors, DI, configuration, finalized data, and test independence.
9. **Remove legacy global paths once safe**, documenting verified boundaries.
10. **Re-evaluate**: are dependencies clearer? Did you accidentally create a Long Parameter List, AppContext, or redundant wrappers?

### When Legacy APIs Must Stay Temporarily

A wrapper can exist to transition callers, yet clarify whether it still reads **old globals** or delegates to the **new owner**. Running both side by side without a single source of truth creates high divergence risk.

With external consumers or dynamic config loading, check reflection, DI, public APIs, and supported versions before removing legacy paths. Deleting an internal global is sometimes refactoring; deleting a public API with active users is a **contract change**.

### Separate Structural Changes from Policy Changes

In the example, migrating from globals to `ShippingRules` **without changing 500,000 VND / 30,000 VND** is one refactoring goal.

Simultaneously raising the threshold to 700,000 VND is a **business change** with its own expected values and effective date. Verify it separately to ease regression diagnosis.

## 17. Decision Diagram by Lifetime and Need

```mermaid
flowchart TD
    A["Spot global data or hidden dependency"] --> B{"Truly immutable with a fixed contract?"}
    B -->|"Yes"| C["Can keep constant or immutable shared value"]
    B -->|"No / unclear"| D["Identify owner, readers, writers, and usage timing"]
    D --> E{"Value stable across consumer lifetime?"}
    E -->|"Yes"| F["Constructor injection from composition root"]
    E -->|"No, per-call"| G["Method parameter / request value object"]
    E -->|"Updated at runtime"| H["Provider with version/snapshot and clear owner"]
    F --> I["Verify tests, callers, runtime, and history"]
    G --> I
    H --> I
    C --> I
    I --> J{"Dependencies minimal-sufficient and behavior protected?"}
    J -->|"No"| K["Revisit boundaries; avoid AppContext / coupling"]
    J -->|"Yes"| L["Stop and document remaining risks"]
```

The diagram is a reasoning frame. A single case can combine approaches: a service receives a policy in its constructor, a method takes per-request data, and the composition root reads config from the environment.

## 18. Common Mistakes

1. **"Every `static` is a Global Data smell."** Immutable constants or pure utilities can be sound.
2. **"Adding `static final` guarantees total immutability."** Mutable collections can still change contents.
3. **"Having `volatile` solves global configuration."** Per-field visibility does not guarantee atomic multi-field snapshots or clear ownership.
4. **"Moving all globals into `AppContext` solves it."** It only hides dependencies, potentially spreading data and increasing coupling.
5. **"Every method must receive every dependency via parameters."** Can create Long Parameter Lists and obscure main flows.
6. **"Constructor injection always works for per-request data."** A singleton holding mutable `UserSession` easily mixes user contexts.
7. **"Using a DI framework eliminates global state."** Mutable singletons can still cause races even when injected.
8. **"Create an interface for every dependency."** Can cause Premature Generalization; examine contracts and boundaries first.
9. **"Being able to inject a service means it fits the layer."** Domain code can still depend unnecessarily on external SDKs.
10. **"Green unit tests mean production config is right."** DI, environment, tenants, artifacts, and runtime updates still require verification.
11. **"Re-reading config at every step keeps things fresh."** One transaction could observe inconsistent policy versions.
12. **"Immutable snapshot data equals atomic transactions."** Those are two separate guarantees.
13. **"Changing config access is a convenient time to tweak fee thresholds."** Refactoring and business changes must be verified separately.
14. **"A service with private fields has no shared-state risk."** Instance scope, aliases, and concurrent usage are what matter.
15. **"Fewer changed files means a better refactoring."** Evaluate readability, ownership, tests, and remaining risks instead.

## 19. Practice Exercises

### Scenario A — Free Threshold in a Static Variable

An application has:

```java
final class Settings {
    static long freeShippingFromVnd = 500_000L;
}
```

Three different services read this field, and tests mutate and reset its value.

**Questions:**

1. Can the field change at runtime or only at startup?
2. Who owns the fee policy, and who are the consumers?
3. If migrating to `ShippingRules` and `ShippingFeePolicy`, which services need the policy?
4. Which test proves two different configs do not interfere with each other?
5. When can an immutable constant still be kept instead of injected?

### Scenario B — Per-Request Locale

A web app uses:

```java
GlobalSettings.currentLocale = request.locale();
String text = invoiceFormatter.format(invoice);
```

Multiple requests are processed concurrently.

**Questions:**

1. Why can process-wide shared locale cause bugs?
2. Should `Locale` be passed per call or stored in a per-request field?
3. Does a fee-calculating repository need locale, or only the formatter?
4. Which tests detect invoice text formatted with another request's locale?

### Scenario C — System Clock in Promotions

A `PromotionService` calls `Instant.now()` at multiple steps of a single transaction.

**Questions:**

1. How can repeated time reads cause inconsistency at expiration boundaries?
2. Should you inject `Clock` or pass a chosen `Instant now`?
3. Which component is responsible for picking the effective promotion timestamp?
4. Which fixed-clock tests protect right before, at, and after expiration?

### Scenario D — Config Hot Reload Across Multiple Servers

An admin simultaneously updates the free threshold and standard fee. The application runs on multiple instances, each currently holding two `volatile` fields.

**Questions:**

1. Why do two `volatile` fields fail to ensure a consistent config pair?
2. What part can `AtomicReference<ShippingRules>` solve within a single JVM?
3. If policy is locked for an order, what must the system persist to preserve history?
4. When multiple instances receive config at different times, how must ownership and versioning/distribution be defined?
5. What tests verify behavior across multiple instances rather than inside a single object?

### Scenario E — Service Locator Hiding Dependencies

A `CheckoutService` has no constructor parameters, yet inside calls:

```java
PaymentGateway gateway =
    GlobalServiceLocator.get(PaymentGateway.class);
```

**Questions:**

1. What is the service's true dependency?
2. What testing and readability benefits come from switching to constructor injection?
3. Which layer should own the `PaymentGateway` interface to keep the domain free of concrete SDKs?
4. When might a registry still be valid, such as a composition root or plugin loader?

### Capstone Exercise: Write a Decision Record

Pick a global or hidden dependency in a hypothetical project. Fill out the table:

| Item | What to Record |
| --- | --- |
| Data/dependency | Name, units, source, and reason for existing |
| Scope | Local, request, singleton, process, tenant, database |
| Readers and writers | Who reads/writes, under what conditions |
| Invariants/lifetime | Across what window must the value remain consistent |
| Owner | Component responsible for deciding/updating |
| Contracts to preserve | Outputs, errors, side effects, public APIs, historical data |
| Minimal dependency | Which policy, value, clock, or gateway the consumer truly needs |
| Passing mechanism | Constructor, method parameter, composition root, provider |
| Required tests | Boundary tests, test isolation, runtime/DI, concurrency if relevant |
| Counter-evidence | When the current global is a justified choice |
| Stopping criterion | Clear dependencies, right behavior, no oversized context |

Then conclude **KEEP / PASS EXPLICITLY / CHANGE OWNER / INSUFFICIENT EVIDENCE**. Give concrete reasons instead of applying a "delete every static" rule.

## Key Takeaways

**Passing dependencies explicitly based on usage needs reduces Global Data coupling without substituting another redundant structure.** Distinguish immutable constants, startup configuration, request data, and runtime mutable state; determine each one's owner and lifetime. Let every consumer receive **the exact value or service it needs** via constructor, parameters, or appropriate assembly boundaries. Verify with callers, tests, history, and operational scope; preserve behavior, finalized data, and valuable boundaries. The goal is not deleting every singleton, but making **responsibilities and dependencies clear enough to understand, test, and change safely**.
