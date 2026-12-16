# Keeping an Intermediary Class When Interface Stability or Shared Policy Enforcement Is Needed

## Learning Objectives

After this lesson, you can:

- Explain why **Middle Man (intermediary class)** is a code smell *to investigate*, not a class type that must always be eliminated.
- Distinguish a class that **merely forwards calls without adding value** from a **Facade, Adapter, Anti-Corruption Layer, Proxy, or application port** protecting a meaningful boundary.
- Evaluate two strong reasons to **keep an intermediary class**: (1) stabilizing interfaces and contracts for callers; (2) enforcing **shared policies** across multiple entry paths.
- Determine where policies should live to avoid **bypasses**, duplicate checks, wrong-layer dependencies, and diverging behavior across consumers.
- Write Java 17/JUnit 5 examples verifying input contracts, valid/invalid cases, fee calculations, and independence between a stable API and a changing engine.
- Gather evidence from **source code, tests, change history, public APIs, and metrics**; choose **Remove Middle Man, Inline Method, Hide Delegate, Extract Class, or keeping the intermediary class** appropriately rather than deleting mechanically.

## 1. What Is a Middle Man and Why Can It Cause Trouble?

A class may be called a **Middle Man** when most of its work is receiving calls and forwarding them intact to another object.

Example:

```java
final class CustomerForwarder {
    private final CustomerService service;

    CustomerForwarder(CustomerService service) {
        this.service = service;
    }

    Customer findById(String id) {
        return service.findById(id);
    }

    void updateName(String id, String name) {
        service.updateName(id, name);
    }

    void deleteById(String id) {
        service.deleteById(id);
    }
}
```

If `CustomerForwarder` provides no stable contract, does not protect data, hides no external system, enforces no access control, and clarifies no responsibility, readers have to go through an extra class to find where behavior is implemented. Every time `CustomerService` adds a method, the team must add a matching wrapper.

That is why **Middle Man** can be a code smell: the class adds navigation and maintenance cost while **showing no independent value**.

However, the word “intermediary” is not enough to conclude a class is redundant. In many systems, the class sitting in the middle creates a **stable contract** or a **unified policy enforcement point**.

For example, a class of only a few lines that is the single place translating external SDK error codes into stable business errors can have value far beyond its line count.

> **Core question of the lesson:** If this class is removed and callers invoke the underlying dependency directly, **which contract, access control, consistency guarantee, or modifiability will be affected?**

The answer must rest on the actual system and existing requirements, not solely on the number of forwarding methods.

## 2. Two Strong Reasons to Keep an Intermediary Class

### 2.1. Stable Interface

A stable interface lets callers depend on **published concepts and behaviors**, while the underlying implementation can change.

An intermediary class can shield changes such as:

- Swapping libraries, SDKs, or service providers.
- Splitting a monolithic algorithm into multiple small policies.
- Changing storage mechanisms or internal data structures.
- Moving from an in-process module to a networked service.
- Renaming **internal** methods, parameters, and data structures.
- Moving logic between classes without forcing all callers to know about the shift.

An intermediary class must protect **a genuinely committed contract**. You should not create an interface just because “we might swap implementations later” when there are no consumers, boundaries, or testing needs yet.

### 2.2. Shared Policy Enforcement

An intermediary point can enforce rules that **must stay identical** across multiple entry paths, such as:

- Normalizing and validating an API's inputs.
- Converting external codes or types into valid domain types.
- Checking permissions at a **protected boundary**.
- Mapping technical errors into API contract errors.
- Recording audit logs for important events as required.
- Applying rate limits, quotas, or access policies for a consumer group.
- Selecting a consistent configuration or policy version at the start of a use case.

These tasks should not be scattered across every controller, job, and adapter if they are truly **the same rule**.

However, not every policy belongs in a facade. **Domain invariants** must be protected by the domain owner; **transactions** must sit at the appropriate transaction boundary; **security** must not rely solely on one wrapper that other paths can bypass.

Keeping an intermediary class makes sense only when we know **which policy, applied to which callers, whether it can be bypassed, and which tests protect it**.

## 3. Distinguishing Pointless Forwarding from a Valuable Boundary

| Signal | Intermediary worth considering for removal | Intermediary with a reason to keep |
| --- | --- | --- |
| Forwarding a call | No change in responsibility, name, or contract | Protects a published API or an important boundary |
| Parameters | Echoes every internal parameter and every API change | Provides stable input data, maps to meaningful internal types |
| Errors | Accidentally leaks raw detailed errors from dependency | Translates errors according to a confirmed contract |
| Policy | Only passes calls along, with no owner or checks | Unifies rule enforcement for relevant entry paths |
| Dependencies | Callers still know and call underlying implementation directly | Callers truly depend on boundary; implementation is hidden |
| Changes | Changing lower-layer method forces editing wrapper and all callers | Lower layer can change without changing callers |
| Tests | Mostly assert “called that other method” repetitively | Has meaningful contract, boundary, and policy tests |
| Lifecycle | Holds no needed invariant, scope, or boundary | Owns scope, versioning, API publication, or permission protection |
| Business value | Cannot describe what is lost when deleted | Specific consumers/contracts/rules are impacted when deleted |

A class with **few LOC** is not automatically redundant; a class with **many LOC** is not automatically valuable. Identify responsibilities and verify the impact of removing it.

## 4. Running Scenario: A Shipping Quote Interface That Must Stay Stable

Suppose a commerce system provides a shipping quote API for two internal or integration consumers:

- An HTTP quoting endpoint.
- A batch program processing data from a legacy version.

Both already depend on the same logical contract:

```java
public interface ShippingQuoteApi {
    long quoteShippingVnd(
        String deliveryModeCode,
        long eligibleSubtotalVnd
    );
}
```

In this example, the contract supports:

- `deliveryModeCode` is **"STANDARD"** or **"EXPRESS"**, case-sensitive.
- `eligibleSubtotalVnd` is a non-negative integer in VND.
- The **public quote** channel supports input values **not exceeding 20,000,000 VND**.
- STANDARD: free when eligible subtotal is **at least 500,000 VND**, otherwise **30,000 VND**.
- EXPRESS: flat fee of **60,000 VND**, with no free threshold.
- Invalid or unsupported inputs are rejected with `IllegalArgumentException` at the illustrative Java boundary.
- Both consumers must receive **identical results and validation rules** for the same input.

These are **business assumptions specific to this lesson**, not default policies for all shipping systems. In a real system, you must confirm fee lock-in timing, pre/post-promotion amounts, taxes, API formats, error codes, and historical data.

### Why Is This Contract Important?

Internal processing can be improved: from a method taking `String` to an engine taking typed `DeliveryMode` and immutable `ShippingQuoteCommand`.

**Callers can continue using `ShippingQuoteApi.quoteShippingVnd(String, long)`**, provided committed input/output behavior stays accurate and the access path is preserved.

If each consumer directly called the engine after refactoring, every consumer would have to parse mode codes, build commands, and apply public limits. Some consumers might **skip validation** or treat unknown codes as STANDARD.

That is a concrete reason to **keep a responsible intermediary class**.

## 5. Before: A Class That Almost Exclusively Forwards

Suppose the legacy implementation is:

```java
final class LegacyShippingQuoteFacade implements ShippingQuoteApi {
    private final LegacyShippingCalculator calculator;

    LegacyShippingQuoteFacade(LegacyShippingCalculator calculator) {
        this.calculator = calculator;
    }

    @Override
    public long quoteShippingVnd(
            String deliveryModeCode,
            long eligibleSubtotalVnd
    ) {
        return calculator.calculate(
            deliveryModeCode, eligibleSubtotalVnd
        );
    }
}
```

This class only forwards. If it were **not a consumer-facing boundary**, the Middle Man suspicion would be quite clear.

However, in the assumed scenario, `ShippingQuoteApi` is **the interface callers already use**. Deleting the entire intermediary class and letting callers use `LegacyShippingCalculator` directly could force every caller to depend on the legacy implementation.

Instead of immediately deciding “delete the wrapper,” we should check:

1. Is `ShippingQuoteApi` genuinely a maintained contract?
2. Do callers use the concrete class and constructor, or only the interface via DI?
3. Does the new engine have a different signature and error model?
4. Which validation rules must stay identical across entry paths?
5. Do any callers invoke the engine directly, bypassing the facade?
6. Where are fee-schedule effective dates and public limits managed?

If there is evidence of those responsibilities, we can **keep the intermediary role while refactoring the internal design for clarity**, rather than copying every calculator method verbatim.

## 6. After: Separating Typed Data and Fee Calculation from the Public Interface

A structure might include:

- **ShippingQuoteApi:** existing public input contract.
- **ShippingQuoteFacade:** converter and policy enforcer for the public quote channel.
- **PublicQuotePolicy:** validation specific to the public quote channel.
- **ShippingQuoteCommand:** typed input protecting core invariants.
- **ShippingFeeEngine:** executes the calculation per rate schedule.
- **ShippingRates:** a cohesive set of parameters sharing a version and semantics.

The Java 17 examples below are **alternative declarations in their respective files within the same package**, not multiple `public class`es in one file. `ShippingQuoteApi` was already defined in section 4.

### 6.1. Delivery Mode Type and External Code Parsing

```java
enum DeliveryMode {
    STANDARD,
    EXPRESS;

    static DeliveryMode fromExternalCode(String rawCode) {
        if (rawCode == null) {
            throw new IllegalArgumentException(
                "Missing delivery mode"
            );
        }

        return switch (rawCode) {
            case "STANDARD" -> STANDARD;
            case "EXPRESS" -> EXPRESS;
            default -> throw new IllegalArgumentException(
                "Unsupported delivery mode: " + rawCode
            );
        };
    }
}
```

In the example, the parser **does not auto-trim or change case**, preserving the contract assumption that only exact codes are accepted. If the published API allowed `" express "`, that behavior must be preserved; changing parsing rules is a **contract change**, not a pure refactoring.

Do not convert unrecognized codes to `STANDARD` just to make a call succeed; an invalid value does not automatically mean a valid default choice.

### 6.2. Typed Input and Universal Invariants

```java
record ShippingQuoteCommand(
    DeliveryMode mode,
    long eligibleSubtotalVnd
) {
    ShippingQuoteCommand {
        if (mode == null) {
            throw new IllegalArgumentException(
                "Missing delivery mode"
            );
        }

        if (eligibleSubtotalVnd < 0L) {
            throw new IllegalArgumentException(
                "Negative eligible subtotal"
            );
        }
    }
}
```

These are **universal invariants for a fee-calculation input** in the lesson model: a missing mode and a negative subtotal are both invalid, whether the caller is a public API or an internal pricing flow.

If a rule must hold **across all execution paths**, checking only at the facade is insufficient; domain types, entities, or engines must also protect core invariants.

### 6.3. Rate Schedule as a Value Object

```java
record ShippingRates(
    long freeStandardFromVnd,
    long standardFeeVnd,
    long expressFeeVnd
) {
    ShippingRates {
        if (freeStandardFromVnd < 0L
                || standardFeeVnd < 0L
                || expressFeeVnd < 0L) {
            throw new IllegalArgumentException(
                "Negative rate configuration"
            );
        }
    }
}
```

These three values can be loaded from configuration at startup. In the example, they are treated as **an immutable rate-schedule version for the engine's lifetime**.

Do not have policies read separate `static volatile` fields on every calculation without defining consistency requirements. If hot reload exists, add a **snapshot/version/owner** according to real needs.

### 6.4. Internal Engine Needs Only Typed Input

```java
import java.util.Objects;

final class ShippingFeeEngine {
    private final ShippingRates rates;

    ShippingFeeEngine(ShippingRates rates) {
        this.rates = Objects.requireNonNull(rates, "rates");
    }

    long calculate(ShippingQuoteCommand command) {
        Objects.requireNonNull(command, "command");

        return switch (command.mode()) {
            case STANDARD ->
                command.eligibleSubtotalVnd()
                    >= rates.freeStandardFromVnd()
                    ? 0L
                    : rates.standardFeeVnd();

            case EXPRESS -> rates.expressFeeVnd();
        };
    }
}
```

The engine does not need to know:

- Whether API codes are uppercase or contain whitespace.
- What quote value limit the public channel enforces.
- Which HTTP status REST uses for invalid input.
- Whether the legacy batch consumer reads from files or queues.
- Which configuration file stores the shipping policy.

Those responsibilities belong at their **appropriate boundaries**. The engine focuses on **fee rules**.

### 6.5. Shared Policy for the Public Quote Channel

```java
final class PublicQuotePolicy {
    private final long maxEligibleSubtotalVnd;

    PublicQuotePolicy(long maxEligibleSubtotalVnd) {
        if (maxEligibleSubtotalVnd < 0L) {
            throw new IllegalArgumentException(
                "Invalid public quote limit"
            );
        }
        this.maxEligibleSubtotalVnd = maxEligibleSubtotalVnd;
    }

    ShippingQuoteCommand validate(
            String deliveryModeCode,
            long eligibleSubtotalVnd
    ) {
        if (eligibleSubtotalVnd < 0L
                || eligibleSubtotalVnd > maxEligibleSubtotalVnd) {
            throw new IllegalArgumentException(
                "Subtotal outside public quote range"
            );
        }

        DeliveryMode mode =
            DeliveryMode.fromExternalCode(deliveryModeCode);

        return new ShippingQuoteCommand(
            mode,
            eligibleSubtotalVnd
        );
    }
}
```

**A policy's scope must be named accurately:** the 20 million VND limit here is **a contract of the public quote channel**, not a universal invariant that every fee calculation in the system must have a subtotal under 20 million.

If an internal job has a contract to calculate fees for larger batches, it can use the engine with a valid `ShippingQuoteCommand` without going through `PublicQuotePolicy`. If that limit were a **mandatory safety rule for all channels**, it would need to live in an owner protecting every execution path rather than relying solely on the facade.

### 6.6. Facade Preserves Interface and Applies Policy Before Calling Engine

```java
import java.util.Objects;

final class ShippingQuoteFacade implements ShippingQuoteApi {
    private final PublicQuotePolicy publicPolicy;
    private final ShippingFeeEngine engine;

    ShippingQuoteFacade(
            PublicQuotePolicy publicPolicy,
            ShippingFeeEngine engine
    ) {
        this.publicPolicy =
            Objects.requireNonNull(publicPolicy, "publicPolicy");
        this.engine = Objects.requireNonNull(engine, "engine");
    }

    @Override
    public long quoteShippingVnd(
            String deliveryModeCode,
            long eligibleSubtotalVnd
    ) {
        ShippingQuoteCommand command =
            publicPolicy.validate(
                deliveryModeCode, eligibleSubtotalVnd
            );

        return engine.calculate(command);
    }
}
```

The public method is preserved:

```java
long quoteShippingVnd(String deliveryModeCode, long eligibleSubtotalVnd)
```

Yet the underlying engine changed to:

```java
long calculate(ShippingQuoteCommand command)
```

**This is the value of the intermediary class: callers are not forced to depend on `DeliveryMode`, `ShippingQuoteCommand`, or `ShippingRates` just because we improved the internal implementation.**

The facade does not have to own all business logic. It holds **a boundary responsibility**: understanding the public input contract, applying channel-appropriate shared policy, and forwarding to the typed engine.

## 7. Assembly and How Consumers Use the Same Boundary

In the example, assume the facade is assembled at the **composition root** and provided to consumers via `ShippingQuoteApi`.

```java
ShippingRates rates = new ShippingRates(
    500_000L,   // STANDARD free threshold.
    30_000L,    // STANDARD fee below threshold.
    60_000L     // EXPRESS fee.
);

ShippingQuoteApi api = new ShippingQuoteFacade(
    new PublicQuotePolicy(20_000_000L),
    new ShippingFeeEngine(rates)
);

long standardFee = api.quoteShippingVnd(
    "STANDARD", 499_999L
); // 30_000 VND

long expressFee = api.quoteShippingVnd(
    "EXPRESS", 800_000L
); // 60_000 VND
```

Both entry points can depend solely on the interface:

```java
final class QuoteEndpointHandler {
    private final ShippingQuoteApi api;

    QuoteEndpointHandler(ShippingQuoteApi api) {
        this.api = api;
    }

    long handle(String mode, long subtotalVnd) {
        return api.quoteShippingVnd(mode, subtotalVnd);
    }
}

final class LegacyBatchQuoteHandler {
    private final ShippingQuoteApi api;

    LegacyBatchQuoteHandler(ShippingQuoteApi api) {
        this.api = api;
    }

    long quoteRow(String modeCode, long subtotalVnd) {
        return api.quoteShippingVnd(modeCode, subtotalVnd);
    }
}
```

Both handlers here are short, yet **they represent two distinct boundaries**, such as REST and batch, rather than necessarily requiring two separate classes in every application. A real HTTP layer also maps Java errors to appropriate responses; a batch layer may need to record per-row error results.

**Shared policy** resides in the `ShippingQuoteApi` implementation. If the endpoint or batch has extra channel-specific rules, place them at their own boundary rather than stuffing every rule into the facade.

### A Dependency Diagram

```mermaid
flowchart TD
    A["HTTP quote handler"] -->|"calls stable contract"| I["ShippingQuoteApi"]
    B["Legacy batch handler"] -->|"calls stable contract"| I
    I --> F["ShippingQuoteFacade"]
    F --> P["PublicQuotePolicy: public channel validation"]
    P --> V["ShippingQuoteCommand: typed input"]
    F --> E["ShippingFeeEngine"]
    V --> E
    E --> R["ShippingRates: immutable snapshot"]
```

If we removed the facade and let both HTTP and batch call the engine directly, both entry paths would have to parse modes and check thresholds themselves, increasing the risk of **identical rules being implemented differently**.

## 8. Verifying the Stable Interface with Contract Tests

A **contract test** cares about what consumers are entitled to expect, not how many classes sit underneath.

### 8.1. Table of Behavior to Preserve

| Public input | Expected result/behavior | Reason |
| --- | --- | --- |
| STANDARD, 0 VND | 30,000 VND | Smallest valid boundary |
| STANDARD, 499,999 VND | 30,000 VND | Just below threshold |
| STANDARD, 500,000 VND | 0 VND | Exact threshold |
| STANDARD, 500,001 VND | 0 VND | Just above threshold |
| EXPRESS, 100,000 VND | 60,000 VND | STANDARD threshold does not apply |
| EXPRESS, 800,000 VND | 60,000 VND | EXPRESS is not automatically free |
| STANDARD, 20,000,000 VND | 0 VND | Exact public limit |
| STANDARD, 20,000,001 VND | Reject | Exceeds public limit |
| STANDARD, -1 VND | Reject | Invalid numeric data |
| null, 100,000 VND | Reject | Missing mode code |
| "DRONE", 100,000 VND | Reject | Unsupported code |
| "express", 100,000 VND | Reject per illustrative contract | Codes are case-sensitive |

Do not test only “happy paths.” A facade responsible for protecting an interface must clarify **defaults, invalid inputs, and error policies**.

### 8.2. JUnit 5: Output and Boundary Contract

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingQuoteApiContractTest {
    private final ShippingQuoteApi api =
        new ShippingQuoteFacade(
            new PublicQuotePolicy(20_000_000L),
            new ShippingFeeEngine(
                new ShippingRates(
                    500_000L, 30_000L, 60_000L
                )
            )
        );

    @Test
    void standardPreservesFreeShippingBoundary() {
        assertEquals(
            30_000L,
            api.quoteShippingVnd("STANDARD", 499_999L)
        );
        assertEquals(
            0L,
            api.quoteShippingVnd("STANDARD", 500_000L)
        );
        assertEquals(
            0L,
            api.quoteShippingVnd("STANDARD", 500_001L)
        );
    }

    @Test
    void expressUsesItsOwnRate() {
        assertEquals(
            60_000L,
            api.quoteShippingVnd("EXPRESS", 100_000L)
        );
        assertEquals(
            60_000L,
            api.quoteShippingVnd("EXPRESS", 800_000L)
        );
    }

    @Test
    void publicLimitIsInclusiveAndEnforced() {
        assertEquals(
            0L,
            api.quoteShippingVnd("STANDARD", 20_000_000L)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(
                "STANDARD", 20_000_001L
            )
        );
    }

    @Test
    void invalidInputsDoNotFallBackToStandard() {
        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(null, 100_000L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(
                "DRONE", 100_000L
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(
                "express", 100_000L
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> api.quoteShippingVnd(
                "STANDARD", -1L
            )
        );
    }
}
```

These tests prove the **illustrative contract on selected cases**. They do not test HTTP statuses, JSON schemas, payment logic, or full environment configuration.

If a real application has an external contract, you must also test **wire formats, headers, error codes, versioning, timeout behavior, and how consumers decode results**.

### 8.3. Verifying Two Entry Paths Do Not Enforce Diverging Policies

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class MultipleEntryPointsTest {
    private final ShippingQuoteApi api =
        new ShippingQuoteFacade(
            new PublicQuotePolicy(20_000_000L),
            new ShippingFeeEngine(
                new ShippingRates(
                    500_000L, 30_000L, 60_000L
                )
            )
        );

    @Test
    void httpAndBatchUseSamePricingRule() {
        QuoteEndpointHandler endpoint =
            new QuoteEndpointHandler(api);

        LegacyBatchQuoteHandler batch =
            new LegacyBatchQuoteHandler(api);

        assertEquals(
            endpoint.handle("STANDARD", 400_000L),
            batch.quoteRow("STANDARD", 400_000L)
        );
        assertEquals(
            30_000L,
            batch.quoteRow("STANDARD", 400_000L)
        );
    }

    @Test
    void bothPathsRejectUnsupportedMode() {
        QuoteEndpointHandler endpoint =
            new QuoteEndpointHandler(api);

        LegacyBatchQuoteHandler batch =
            new LegacyBatchQuoteHandler(api);

        assertThrows(
            IllegalArgumentException.class,
            () -> endpoint.handle("UNKNOWN", 400_000L)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> batch.quoteRow("UNKNOWN", 400_000L)
        );
    }
}
```

This is an illustrative Java-layer test. A real system must also test that **the wiring/DI of both adapters actually uses the same boundary**, not just manually passing the same instance in a test.

### 8.4. Distinguishing Public Policy from Internal Invariants

An internal consumer permitted to calculate batches above the public quote limit can call the engine directly under a different contract:

```java
ShippingFeeEngine engine = new ShippingFeeEngine(
    new ShippingRates(500_000L, 30_000L, 60_000L)
);

long internalFee = engine.calculate(
    new ShippingQuoteCommand(
        DeliveryMode.EXPRESS,
        25_000_000L
    )
);
// internalFee == 60_000L per illustrative rules.
```

This **is not a bypass bug**, if the 20 million limit applies only to the public channel and the engine already protects the calculation's necessary invariants.

Conversely, if that limit is a **mandatory financial safety bound for every calculation**, this call path proves **the policy was placed at the wrong boundary** and must be fixed.

**Question to verify:** is the policy *channel-local* or *domain-universal*?

## 9. What Does “Interface Stability” Encompass?

Keeping a method name unchanged is not enough. An API has many contract dimensions.

| Dimension | Example to protect |
| --- | --- |
| **Name and signature** | `quoteShippingVnd(String, long)` continues working |
| **Types and units** | Input/output are VND, never silently switched to decimals |
| **Semantics** | 500,000 VND threshold applies only to STANDARD |
| **Validation** | Nulls, unknown codes, negatives, public limits per policy |
| **Errors** | Error types, error codes, detection timing, retryability |
| **Evaluation order** | Validate before calling engine or side-effecting services |
| **Implementation compatibility** | Constructors, binary ABI, method visibility if public Java API |
| **Wire compatibility** | JSON fields, enum codes, HTTP statuses, schemas, and versions |
| **Effective timing** | Which rate schedule applies at quote time vs. order lock-in |
| **Side effects** | Logging, auditing, rate limiting, caching, transactions |
| **Authorization** | Who can call, who can calculate, and which data users see |

If before refactoring the API accepted lowercase yet the new parser rejects it, then **preserving the signature does not mean preserving the contract**.

If old code threw errors after writing state and new code throws before writing, that may be a desirable improvement, yet it can be a **behavior change impacting callers**.

### 9.1. Source Compatibility Differs from Binary Compatibility

In Java, keeping names and parameters usually lets caller code **recompile**. Yet a published library also needs to check:

- Return types and visibility.
- Do previous public constructors still exist?
- Exception order and semantics.
- Is the class final or not, and are there external subclasses?
- Did an interface gain an abstract method?
- Do callers use reflection or annotations to locate the class?
- Did type relationships and package structure change?

In the example, `ShippingQuoteApi` is **the contract callers are assumed to use** via dependency injection. If real callers instantiate `LegacyShippingQuoteFacade` via a public constructor, deleting the class or changing its constructor **breaks another contract**. In that case, keep a compatibility adapter or follow a clear versioning/deprecation plan.

### 9.2. Contract Stability Does Not Mean Freezing All Implementations

Internal refactoring steps can happen behind the boundary:

- Extracting fee logic into a dedicated policy.
- Swapping SDKs or rate-schedule access mechanisms.
- Moving configuration into a value object.
- Optimizing calculations or caching when backed by evidence.
- Moving communication to an external service.

Yet every change must still satisfy **the contract observable by consumers**. An intermediary class alone does not guarantee compatibility; tests and change governance are required.

## 10. Shared Policy: Assign the Right Owner and Avoid “Double Checking”

An intermediary class can protect a shared policy for multiple entry paths. However, **you should not lump every kind of rule into a single class**.

### 10.1. Three Easily Confused Layers of Responsibility

| Rule | Potentially appropriate place | Why? |
| --- | --- | --- |
| Public codes `"STANDARD"`/`"EXPRESS"`, public quote limit | Facade / adapter / public channel policy | This is a channel-specific contract |
| Non-negative subtotal, command must have mode | Value object/domain input | Invariant across all fee-calculation paths |
| STANDARD/EXPRESS fee formula | ShippingFeeEngine / domain policy | Fee-calculation business decision |
| HTTP 400 with appropriate error code | HTTP adapter | Error representation on HTTP protocol |
| Logging request/correlation ID | Filter, middleware, gateway, or appropriate boundary | Cross-cutting technical policy across requests |
| Checking which customer's quote a user can view | AuthZ at trusted boundary + proper domain owner | Other paths must not bypass it |
| Persisting order state and charging payment | Application service/transaction boundary | Has side effects, rollback, and idempotency |
| Fee of a finalized order | Order/invoice transaction record | Never recompute with a new rate schedule |

Multiple layers can **all validate data** yet for **different purposes**. For example, the HTTP adapter checks JSON structure; the domain value object protects non-negative amounts. This is not pointless duplication if each layer protects its own contract.

Conversely, if both controller and batch duplicate “subtotal from 0 to 20 million,” moving it into `PublicQuotePolicy` can reduce **duplicated rules**.

### 10.2. Where Can a Mandatory Policy Be Bypassed?

Suppose permission checking only exists in:

```java
final class QuoteFacadeWithAuthorization {
    private final ShippingFeeEngine engine;
    private final QuoteAccessControl access;

    QuoteFacadeWithAuthorization(
        ShippingFeeEngine engine,
        QuoteAccessControl access
    ) {
        this.engine = engine;
        this.access = access;
    }

    long quote(UserPrincipal user, ShippingQuoteCommand command) {
        access.requireCanQuote(user, command);
        return engine.calculate(command);
    }
}
```

This is **architectural illustrative code**; `QuoteAccessControl` and `UserPrincipal` are assumed to have their own contracts. If another controller receives `ShippingFeeEngine` directly and handles user requests, it can **bypass permission checks**.

Therefore, when an intermediary class is a **security enforcement point**, verify:

- Must **all untrusted entry paths** pass through it?
- Do dependency injection, routing, queue consumers, and background jobs have another path?
- Do different use cases require different permissions?
- Can checks be enforced at application boundaries, middleware, and proper domain owners?
- Are there negative tests for unauthorized callers and *object-level authorization* checks?

**Do not call a facade “safe” simply because it has a permission-checking method.** Enforcement completeness depends on all execution paths.

## 11. Shared Policies with Side Effects: Order Must Be Preserved

A facade may apply auditing, transactions, rate limiting, or retries. When those policies have side effects, the intermediary class is no longer a mere “pass-through.”

### 11.1. Order of Checks and Execution

Example of an access-controlled flow:

```text
Request
  -> Authenticate identity and permissions (per contract)
  -> Validate data / channel limits
  -> Execute use case
  -> Record outcome / appropriate audit
  -> Return response
```

This is an **illustrative ordering**, not a universal formula. A system might need to audit rejected requests as well, or rate-limit before expensive parsing. What matters is **deliberate choice and testing**.

If refactoring deletes the intermediary, a caller might call the engine directly **before permission checks**, altering the protection boundary.

### 11.2. Transactions Do Not Automatically Follow Methods When Moving Code

In an application using a transaction interceptor, a method on an intermediary class may be where the transaction starts. If you delete the wrapper and call an internal method directly, the transaction or interceptor may no longer trigger as before.

Check:

- On which class are annotations and proxies applied?
- Does self-invocation bypass the proxy?
- Within which transaction do DB writes run?
- When an error happens mid-way, how does rollback occur?
- Do jobs and HTTP adapters share the same transaction boundary?

Do not keep all middleware on a facade merely out of convenience. Place transactions at the appropriate **use case owner**, and keep the intermediary class if it genuinely serves as the protected boundary.

### 11.3. Retries and Idempotency

An intermediary class might retry failed calls. Yet if the dependency performs **payment, order placement, or reservation**, arbitrary retries can cause duplicate side effects.

Before keeping retries in a middle man, answer:

- Is the call idempotent by contract?
- Is there an idempotency key or duplicate-request detection mechanism?
- Which exceptions may be retried, and with what limits?
- Does the caller also retry externally?
- What is the defined outcome on timeout when the backend already succeeded?

A “wrapper with retry” is not automatically a valuable abstraction if it risks **double charging** or amplifying errors. An intermediary's value must tie to the **right policy**, not just more lines of code.

### 11.4. Caching and Finalized Data

Caching can fit a stable boundary, yet needs accurate keys and validity periods. For quotes:

- Mode, subtotal, rate-schedule version, tenant, and relevant pricing factors may all belong in the cache key.
- If the rate schedule changes, cached entries must be invalidated or version-separated.
- A temporary quote value should not be treated as a **finalized transaction amount**.
- Call paths with different permissions/tenants must never accidentally share sensitive results.

Do not keep a cache just because it lives in a wrapper; require performance evidence and a consistency contract.

## 12. Types of Intermediaries to Distinguish

The patterns below can look similar at the level of “one class calls another,” yet their **responsibilities differ**.

### Facade

Provides **a simple, stable interface** for a complex group of components. It may hide multiple policies, mappers, or modules.

Signal to keep: multiple callers depend on a committed API; internals change without callers needing edits.

### Adapter

Converts between two **incompatible interfaces** so they can work together—for example, legacy API uses mode strings while new engine uses enums.

Signal to keep: consumers or SDKs require compatibility, and translation responsibility is tested.

### Anti-Corruption Layer (ACL)

In domain design, isolates an external system's model so its concepts do not “leak” into the internal domain.

Signal to keep: partner data types, states, and semantics differ from the domain model; swapping partners does not force the domain to change.

### Proxy

Controls access to an object: e.g., permission checking, lazy loading, or remote invocation.

Signal to keep: access mechanism has a clear contract; not merely a redundant forwarder.

### Decorator

Augments behavior around an existing interface, e.g., metrics or tracing under a chosen contract.

Signal to keep: policy spans multiple implementations and wrapping assembly is explicit. However, do not create **decorators for every object** without a requirement.

### Application service / use-case boundary

Coordinates business steps, transactions, authorization, and calls to domain/infrastructure.

Signal to keep: owns responsibility for a real use case, even if a simple case calls just one domain method.

### Middle Man in the True Code Smell Sense

Merely copies dependency methods, stabilizes no contract, protects no policy, has no separate reason to change, and creates extra work whenever the dependency changes.

**Do not identify patterns solely by class name.** A class named `OrderFacade` can still be a redundant Middle Man; a class named `OrderProxy` can still omit permission checks.

## 13. When Should an Intermediary Class Be Kept Even with One-Line Methods?

There is an important scenario: **a class with very little code that is a committed boundary for callers**.

Example:

```java
public interface CustomerDirectory {
    CustomerSummary find(String customerId);
}

final class DirectoryAdapter implements CustomerDirectory {
    private final VendorDirectoryClient vendor;

    DirectoryAdapter(VendorDirectoryClient vendor) {
        this.vendor = vendor;
    }

    @Override
    public CustomerSummary find(String customerId) {
        return vendor.findSummary(customerId);
    }
}
```

This is a **sketch** with `CustomerSummary` and `VendorDirectoryClient` assumed already defined. The body has only one call, yet `CustomerDirectory` can keep the domain **independent of the vendor SDK**.

If the SDK or vendor implementation is swapped, callers still use `CustomerDirectory.find(...)`.

Still, check:

- Is it truly a **boundary between domain and vendor**?
- Is `CustomerSummary` a real domain type or just a renamed vendor DTO?
- Do constructors/wiring and errors still leak the SDK outward?
- Are any consumers calling `VendorDirectoryClient` directly, rendering the boundary ineffective?
- Is there a current need to keep it, or just “in case someday”?

**The number of forwarding lines does not measure a boundary's value.**

## 14. When Is Remove Middle Man Still the Better Choice?

Do not keep every wrapper just because a hypothetical excuse can be invented.

Example:

```java
final class OrderFacade {
    private final OrderService service;

    OrderFacade(OrderService service) {
        this.service = service;
    }

    Order find(String id) {
        return service.find(id);
    }

    Order create(OrderRequest request) {
        return service.create(request);
    }

    void cancel(String id) {
        service.cancel(id);
    }
}
```

If `OrderFacade` and `OrderService` live in the same internal module with no public contract, no policy/boundary, and every caller can use `OrderService` without noticeably increasing coupling, the facade may contribute no value.

**Remove Middle Man** can simplify the call flow:

```java
// Before:
Order order = orderFacade.find(id);

// After, if the boundary is genuinely unnecessary:
Order order = orderService.find(id);
```

Before switching, however, locate all callers, DI metadata, and side effects held in the wrapper. If the wrapper records audits or checks permissions, letting callers invoke the dependency directly can alter critical behavior.

### Keep Part, Remove Part

A class may hold both genuinely valuable methods and forwarding methods that are no longer needed.

You do not have to delete the entire class. You can:

1. **Keep the public API** and contracted methods.
2. Remove unused internal forwarding methods.
3. Extract shared policies into collaborators if the facade has too many responsibilities.
4. Let internal callers use the appropriate component without breaking public paths.
5. Plan deprecation for old public methods if needed.

Select targets by **per-method responsibility**, not because over half the class consists of one-line methods.

## 15. Remove Middle Man and Hide Delegate Do Not Conflict

Among common refactoring techniques:

- **Hide Delegate:** have a class provide a method hiding dependency details callers should not know.
- **Remove Middle Man:** let callers use the dependency directly when the forwarding class has grown too large or no longer protects a boundary.

The same structure may suit one technique at one stage and the other later.

For example, a single interface class provides:

```java
String shippingZoneCode() {
    return customer.address().shippingZone().code();
}
```

If callers need a meaningful concept “shipping zone code” and the internal structure changes frequently, such a method can protect the boundary.

Yet if dozens of methods like `getA()`, `getB()`, `getC()` merely mirror the getter tree without a clear contract, `Customer` can become a **Middle Man**.

**Do not solve dot-counting by creating endless wrappers.** Look at actual responsibilities, stability, and how much internal knowledge leaks.

## 16. Decision Table: Keep, Improve, or Remove?

| Evidence | Leaning action | Reason |
| --- | --- | --- |
| Has an API committed to external consumers or other modules | **Keep boundary, evaluate internal design** | Changing implementation should not force callers to change |
| Has shared validation/error-formatting policy across entry paths | **Keep or extract policy to proper owner** | Prevents duplicated logic and drift |
| Has adapter isolating SDK/vendor from domain | **Keep** | Restricts wrong-layer dependencies |
| Enforces authZ, transaction, or audit at boundary | **Keep until new path is proven safe** | Improper removal can create bypasses |
| Pure forwarding within same module, protecting no contract | **Remove Middle Man** | Reduces navigation layers that add no value |
| Facade has hundreds of methods copying SDK 1:1 | **Redesign boundary API** | Facade does not genuinely hide or stabilize contracts |
| One class accumulates unrelated policies | **Extract Class / policy** | Avoids Large Class and multiple reasons to change |
| Has a public method needing compatibility yet unused internally | **Keep temporary adapter/deprecate on plan** | Do not drop APIs without managing consumers |
| Intermediary exists only because “we may have multiple implementations later” | **Revisit Premature Generalization** | Future value is unproven |
| Thin wrapper with low LOC yet independent contract tests | **Do not deem redundant from LOC alone** | Value sits in the boundary, not body length |
| Intermediary meant to hide dependency yet callers call underneath directly | **Check wiring/enforcement** | Boundary may be bypassed |

This table is not an automatic algorithm. **A single safety or compatibility constraint** can outweigh many small signals.

## 17. Relationship to Other Code Smells

Middle Man can appear alongside other design issues in the Code Smell module.

| Code smell | Relationship to intermediary class |
| --- | --- |
| **Long Method** | A facade contains an entire business workflow instead of just coordinating the boundary; extract responsibilities |
| **Large Class** | An API gateway/facade gathers too many use cases, gaining multiple reasons to change |
| **Duplicate Code** | Identical validation, error mapping, or policies get rewritten in each controller |
| **Feature Envy** | Facade reads deeply into entity fields to enforce invariants belonging to the entity |
| **Shotgun Surgery** | Editing one rule requires updating many consumers due to lacking a shared owner |
| **Middle Man** | Forwarding wrapper with no independent responsibility |
| **Inappropriate Intimacy** | Adapter knows SDK/domain structure too deeply, forcing multi-place edits when implementations change |
| **Primitive Obsession** | Public API uses ambiguous strings/codes/unit numbers; facade can convert to meaningful internal types |
| **Data Clumps / Long Parameter List** | Wrapper copies long parameter lists instead of defining a contracted request |
| **Global Data / Mutable Data** | Policies/limits live in mutable statics or shared singletons without an owner |
| **Premature Generalization** | Building registries/hierarchies for nonexistent backends just to “protect” wrappers |
| **Comments masking problems** | Comments like “remember to call facade first for permission checks” warn that bypasses are easy |

Key point: **a valuable intermediary class does not rule out having other smells inside it**. You can keep the boundary while improving its internal responsibilities, API, and policies.

## 18. Key Checks Before Deciding to Remove

### 18.1. Which Callers Actually Use the Class?

List:

- HTTP endpoints, batch jobs, message consumers, schedulers.
- Internal modules.
- Dynamically loaded plugins or extensions.
- Clients of published libraries.
- Tests and DI frameworks.
- Reflection, annotations, serialization, and class-name-based configs.

A class with few static call sites may still be loaded by a framework. Do not delete because a source search shows no direct callers.

### 18.2. Which Contract Is Being Protected?

Specify:

- Signatures and data units.
- Error codes, fallbacks, and validation.
- Versioning and config effective timing.
- Access permissions and auditing.
- Transactions and idempotency if any.
- Level of stability committed by the team.

If **you cannot point to a single distinct contract or responsibility**, that is evidence leaning toward Remove Middle Man, though runtime and history still need review.

### 18.3. If Callers Call the Dependency Directly, What Happens?

A design thought experiment:

> “Suppose we delete the facade and replace `api.quoteShippingVnd("STANDARD", amount)` with `engine.calculate(command)` at every site. Which checks, mappings, errors, or configs would have to be copied into every caller?”

If every consumer starts parsing strings, handling nulls, and checking public limits itself, removing the facade can create **Duplicate Code and Shotgun Surgery**.

If nothing has to be copied and no boundary needs hiding, the wrapper may be redundant.

### 18.4. When a Policy Changes, How Many Places Must Be Edited?

A concrete test:

- Public limit increases from 20 million to 25 million per confirmed requirement.
- STANDARD rate changes in the engine; public contract stays unchanged.
- HTTP channel changes error format while batch keeps internal Java errors.
- A new fee-calculation backend is deployed without changing caller interfaces.

Note **where changes are needed and why**. If a public channel change forces editing the same rule in multiple controllers, the boundary has not centralized policy effectively. If swapping the engine only edits the composition root and engine, interface stability has stronger evidence.

**There is no “must edit only one file” threshold.** A valid change may need updates to API docs, tests, schemas, and deployment. What matters is **rules are not pointlessly duplicated**.

## 19. Evidence from Tests and Change History

### 19.1. Characterization Tests Before Refactoring

If an old facade is already running, first record observable behavior:

- Exact codes accepted currently.
- Fees at boundaries.
- Null, blank, unsupported codes, negatives, large values.
- Error types and throwing timing.
- Whether logging, auditing, or external services are called.
- Whether results differ if configuration changes at runtime.

If current behavior **differs** from the desired contract, separate **behavior-preserving refactoring** from **bugfixes or policy changes**.

For example, the old parser accepted `"express"` while the new parser accepts only `"EXPRESS"`. Do not treat that difference as “just cleaning up code” and tweak test expected values to match the new implementation.

### 19.2. Contract Tests After Refactoring

Testing the facade at the contract level is stronger evidence than tests merely asserting a mock engine was called once.

Mocks can still be used when verifying:

- Authorization runs **before** side effects execute.
- Retries do not occur on non-retryable errors.
- Auditing is called on specified success/failure paths.
- One request uses a single consistent configuration version.

Yet **interaction-only tests** can miss wrong business results. For quotes, include concrete numeric tests like in section 8.

### 19.3. Change History

Inspect commits/PRs and incidents:

- Why was the facade added? To hide a vendor, protect an API, or serve a temporary refactoring?
- How many times did the engine change without changing callers thanks to the facade?
- Were there bugs because batch and HTTP validated differently?
- Did a previous wrapper removal drop auditing/transactions?
- Are external consumers promised compatibility?
- Were forwarding methods added out of habit that nobody uses?

History **may be incomplete** due to squashes or terse commit messages; do not rely solely on change count to judge a class's value.

## 20. Quantitative Metrics Support, Never Replace, Decisions

| Signal/metric | What it may suggest | Limitations |
| --- | --- | --- |
| Ratio of one-line forwarding methods | Class may have lots of forwarding behavior | A stable boundary may legitimately mostly forward |
| Caller and dependent module count | Compatibility scope on edit or deletion | Few callers yet external systems remain critical |
| Count of policies enforced at boundary | Has independent responsibility | Many policies can turn facade into a Large Class |
| Count of duplicated validation logic in adapters | Risk of drift | Some protocol-specific validation is legitimate |
| Engine changes without caller edits | Suggests API stability | Must check whether engine changed substantially |
| Bugs from bypass or policy inconsistency | Real impact evidence | Must find root cause, not just blame wrappers |
| Public APIs exposing concrete classes | Breaking change risk on removal | Static analysis may miss external consumers |
| Call chain depth / forwarding layers | Navigation cost | A few justified boundary layers remain valid |
| Complexity/cognitive complexity/LOC | Areas needing careful reading | Does not decide whether a facade should stay |
| Latency/allocations of intermediary layer | Performance trade-off needing measurement | Do not assume delegation is always noticeably slow |
| Independent contract test count | Contract clarity | Many tests do not prove policies are right |

**Do not use metrics to impose rules:** “70% forwarding methods means delete” or “more than two consumers means keep.” Numbers only help **prioritize investigation**.

## 21. Refactoring Options by Root Cause

| Confirmed issue | Technique to consider | What must be preserved |
| --- | --- | --- |
| Internal wrapper only forwards with no boundary | **Remove Middle Man** | Callers and actual behavior |
| One-line forwarding method no longer needed | **Inline Method** | Do not break public methods still having consumers |
| Callers depend too deeply on internal delegates | **Hide Delegate / Facade** | Caller semantics and contracts |
| Adapter converts external inputs to domain types | **Keep Adapter**, clarify mappers/validation | Input codes, errors, compatibility |
| Multiple controllers duplicate a public policy | **Extract Policy / Facade boundary** | Single enforcement point for all relevant entry points |
| Facade hoards unrelated use cases | **Extract Class / split use-case services** | Do not make domain depend on external protocols |
| Pricing policy sits inside controller | **Move Method / Extract Domain Policy** | Do not scatter fee rules across adapters |
| Old public contract still needs support | **Compatibility Adapter / Deprecation** | Source/binary/wire contracts within scope |
| Facade has too many redundant proxies/decorators | **Reduce layers, merge meaningful boundaries** | Auditing, transactions, authZ are not dropped |
| Truly independent backends/variants exist | **Introduce Strategy/Port** when appropriate | Avoid speculative plugin registries |
| Wrapper has proper boundary, is testable and stable | **Keep as-is** | Do not edit just because a “code smell list” says so |

**Do not mix two goals:** removing redundant forwarding is a structural change; changing validation, pricing, or access policies is a behavior change. If both are needed, document and verify them separately.

## 22. Safe Transition Roadmap

If you suspect an intermediary class is redundant, follow this sequence:

1. **Pick the right class and target.** E.g., `ShippingQuoteFacade` between two consumers and the pricing engine.
2. **List consumers/entry points.** Include static calls, DI, plugins, reflection, and public contracts if any.
3. **Record the existing contract.** Signatures, types, semantics, errors, validation, versioning, side effects, and permissions.
4. **Identify the class's distinct duty.** Interface stability, type mapping, shared policy, authZ, auditing, or pure forwarding?
5. **Assess bypass risk.** If removed, can callers go directly to places that do not enforce mandatory policies?
6. **Add contract and characterization tests.** Especially test invalid inputs, default branches, and business boundaries.
7. **Trial changing the underlying implementation.** Do callers preserve identical signatures and behavior?
8. **Pick the smallest refactoring.** Keep boundary, extract policy, trim forwarding methods, or remove class if no value remains.
9. **Migrate callers under control.** Use compatibility adapters when needed; update wiring, docs, and tests.
10. **Verify runtime/integration.** Security, transactions, auditing, serialization, historical data, and performance if impacted.
11. **Recheck for new smells.** Did we create Long Parameter List, Large Class, another Middle Man, or Premature Generalization?
12. **Stop when boundaries are clear and costs fit.** Do not keep optimizing just because a one-line method exists.

### Decision Flowchart

```mermaid
flowchart TD
    A["Encounter class mostly forwarding calls"] --> B{"Contract/callers needing a stable interface?"}
    B -->|"Yes"| C["Record contract, keep boundary when justified"]
    B -->|"No"| D{"Enforces shared policy or isolates dependency?"}
    D -->|"Yes"| E["Identify owner, check bypass and side effects"]
    D -->|"No"| F["Consider Remove Middle Man"]
    C --> G["Write contract tests and check migration"]
    E --> G
    F --> G
    G --> H{"Does new change path preserve behavior and safety?"}
    H -->|"No"| I["Revisit policy/compatibility, do not delete hastily"]
    H -->|"Yes"| J{"Does class retain clear value at reasonable cost?"}
    J -->|"Yes"| K["Keep or streamline intermediary class"]
    J -->|"No"| L["Remove unnecessary forwarding"]
```

The diagram deliberately allows **keeping** the intermediary class: a code smell is a signal to verify, not a mandatory directive to delete.

## 23. Common Misconceptions

1. **“A class with one-line methods is useless.”** An adapter preserving an API or domain port may only need a single line of delegation.
2. **“Every Facade should be kept.”** Without a boundary and policy, a facade can still be a redundant Middle Man.
3. **“Having an interface means the interface is already stabilized.”** Changing semantics, errors, units, or constructors can still break consumers.
4. **“Putting validation in the facade is enough to protect the whole system.”** Domain invariants and bypass paths must be controlled at the proper owner.
5. **“Having a permission check in a wrapper makes it safe.”** You must verify all untrusted entry points pass through enforcement.
6. **“Keeping shared policy means putting every kind of policy in one class.”** Can create a Large Class and wrong responsibility boundaries.
7. **“HTTP and batch take the same input so every error must look identical.”** Domain rules can be shared while protocol-level error representations differ.
8. **“If the engine changes, just keep the facade name.”** Tests must also protect boundary behavior, fallbacks, and compatibility.
9. **“Default unknown codes to STANDARD so it won't error.”** Can mask bad data, causing wrong fees or wrong shipping.
10. **“No direct callers found means the class is unused.”** Reflection, DI, plugins, or external consumers may use it.
11. **“Moving all transactions into the facade is always right.”** Transactions belong on the appropriate use case owner, not automatically tied to a pattern name.
12. **“Retrying in a wrapper always improves reliability.”** Without idempotency it can cause double charges.
13. **“Caching in a facade always boosts performance.”** Caching with wrong version/key can return stale prices or leak data across tenants.
14. **“We can delete the public API and recompile everything internally.”** External consumers, binary ABI, and wire contracts still remain.
15. **“Many classes means the system is overcomplicated.”** A few meaningful boundaries can reduce coupling more than the cost of extra classes.
16. **“Fewer classes means easier maintenance.”** Callers may be forced to know SDKs and duplicate the same policies without a facade.
17. **“Many adapter layers means more flexibility.”** May just be Premature Generalization without demand.
18. **“Tests with mocks verifying the right call are enough.”** Contract tests must protect real outputs and invalid data.
19. **“A limit enforced everywhere should always live on the public facade.”** Universal limits must be protected at domain/core boundaries so they cannot be bypassed.
20. **“A Middle Man without business logic has no responsibility.”** API stabilization, conversion, and policy enforcement can be critical architectural responsibilities.

## 24. Applied Exercises

### Scenario A — Forwarding-Only Class That Is a Library API

A public library:

```java
public interface CatalogLookup {
    ProductSummary findBySku(String sku);
}

final class CatalogAdapter implements CatalogLookup {
    private final VendorCatalogClient vendor;

    @Override
    public ProductSummary findBySku(String sku) {
        return vendor.findBySku(sku);
    }
}
```

In this sketch, dependencies and constructors are assumed provided via the composition root.

**Questions:**

1. If `CatalogAdapter` is removed and callers call `VendorCatalogClient`, which dependencies are exposed?
2. If the vendor changes its SDK, who has to edit code?
3. Is `ProductSummary` a real domain type or just a renamed vendor DTO?
4. Which contract tests are needed to prove stability?
5. When could this adapter still be a redundant Middle Man?

**Hint:** the vendor-isolation role must be **verified against real dependencies and consumers**, not merely by the Adapter name.

### Scenario B — Two Controllers Each Enforce a Limit

HTTP quote and batch quote both contain:

```java
if (subtotalVnd > 20_000_000L) {
    throw new IllegalArgumentException("Public limit exceeded");
}
```

Then both call the fee engine.

**Questions:**

1. Do both entry paths belong to **the same policy channel**?
2. If the public limit increases, which places must be edited?
3. Should we extract `PublicQuotePolicy` and require both to go through one facade?
4. If an internal job is allowed to calculate larger amounts, should this limit apply to the job?
5. Which test proves an entry path does not accidentally skip the limit?

### Scenario C — Wrapper That Only Forwards

```java
final class StatusFacade {
    private final StatusService service;

    StatusFacade(StatusService service) {
        this.service = service;
    }

    String get(String id) {
        return service.get(id);
    }

    void update(String id, String value) {
        service.update(id, value);
    }
}
```

Both classes are in the same module, with no external consumers and no separate policy.

**Questions:**

1. What needs checking before concluding Remove Middle Man?
2. If DI configures `StatusFacade` as a public bean, what constraints must be checked?
3. After removal, which callers may need updates?
4. Are there service methods exposing too many details that the facade genuinely ought to hide?
5. What is the stopping point once forwarding layers are reduced?

### Scenario D — Facade Holds Permission Checks

An `AccountFacade.transfer()` checks caller permissions and then calls `TransferService.transfer()`. Yet another message consumer can call `TransferService` directly.

**Questions:**

1. Does the permission rule apply to **every transfer** or only user requests?
2. Which entry paths are trusted, and which are untrusted?
3. Where should enforcement sit so no bypass exists?
4. If transfers have side effects and retries, where is idempotency protected?
5. Which integration/security tests are needed when changing boundaries?

**Hint:** do not keep or delete a facade based on a single `checkPermission()` line; evaluate **the completeness of policy enforcement points**.

### Scenario E — Replacing the Engine While Keeping the Old Interface

The old API takes `quoteShippingVnd(String mode, long subtotalVnd)`. The new engine takes `ShippingQuoteCommand` with a `DeliveryMode` enum and a versioned rate schedule.

**Questions:**

1. Which data must the adapter convert?
2. Which invalid inputs were previously accepted or rejected?
3. If a new mode is added, may old callers automatically fall back to STANDARD?
4. If a price is finalized for an order, what must be saved so it is not recalculated with new rate schedules?
5. Which contract tests prove old callers keep working when the engine is replaced?

### Scenario F — Wrapper Holds Cache and Retry

A `QuoteFacade` caches results for 5 minutes and retries all errors from a pricing service.

**Questions:**

1. Does the cache key need tenant, rate-schedule version, and request factors?
2. When the pricing policy changes, which cached entries must be invalidated?
3. What side effects could retrying every error cause?
4. If the quote engine is a pure function, where should caching sit for testability?
5. Which measurements and tests prove the wrapper truly brings value?

### Capstone Exercise — Decision Dossier for Keeping or Removing an Intermediary Class

Pick a forwarding class in a hypothetical system and complete the table:

| Investigation item | What to record |
| --- | --- |
| Intermediary class | Name, methods, constructor, dependencies |
| Consumers | HTTP, batch, modules, library clients, plugins |
| Protected contract | Signatures, types, units, errors, semantics, versioning |
| Shared policies | Validation, authZ, audit, quota, mapping... |
| Bypasses | Which paths can call underlying dependencies directly? |
| Policy owner | Public channel, domain, application service, or infrastructure? |
| Code evidence | Callers, wiring, reflection, private/public API |
| Test evidence | Characterization, contract, policy, integration |
| History evidence | Reason wrapper was created, bugs, engine changes |
| Supporting metrics | Forwarding ratio, coupling, consumer count, latency |
| Choice | Keep, streamline, Extract Policy, Remove Middle Man |
| Migration risks | Source/binary compatibility, data, security, transactions |
| Stop condition | Contract preserved, policy has owner, no redundant layers created |

Issue one of four conclusions:

- **KEEP INTERMEDIARY CLASS** because a confirmed boundary or policy exists.
- **KEEP BUT SPLIT RESPONSIBILITIES** because the facade has value yet hoards too many policies.
- **REMOVE MIDDLE MAN** because forwarding has no independent value and no contract to preserve.
- **INSUFFICIENT EVIDENCE** because consumers, runtime hooks, or contracts remain unverified.

Justify using **a testable change scenario**, such as swapping the engine, changing the public limit, or changing vendors. A good option is one that lowers change cost **without breaking committed behavior**.

## Remember

**Do not eliminate an intermediary class simply because its methods are short or mostly forward calls.** If that class protects a **stable interface**, isolates an external dependency, or **enforces shared policy at the right boundary**, it can be an important design element. Yet a facade only has value when callers actually go through it, contracts are verified, and no bypass paths exist for mandatory policies. Cross-check consumers, policy ownership, tests, history, and metrics; then choose **keep, streamline, extract policy, or Remove Middle Man** based on evidence. The goal is **an interface easy to change internally, rules applied consistently, and intermediary overhead that earns its keep**, not mechanically minimizing class count.
