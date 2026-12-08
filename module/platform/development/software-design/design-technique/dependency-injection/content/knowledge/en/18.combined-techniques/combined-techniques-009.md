# Choosing Techniques by Problem Instead of Mechanically Combining Patterns

In a Java application, **Dependency Injection (DI)** can be used alongside *Strategy*, *Factory*, *Provider*, *Decorator*, *Adapter*, *Composition Root*, scope management, and a DI container. These techniques reinforce each other, yet **combining more patterns does not mean a better design**. Every extra class, interface, and configuration point carries costs in readability, testing, and lifecycle management.

For instance, when the requirement is simply “calculate shipping fees with one standard formula,” you can just pass a `FeePolicy` via constructor. Immediately adding a `PolicyRegistry`, `PolicySelector`, `PolicyFactory`, `PolicyDecoratorChain`, and container makes wiring more complex than the business logic without solving any real problem.

The guiding principle of this lesson in the **Combined Techniques** chapter:

> **Choose techniques according to real variation: what can change, when it changes, who decides, who owns resources, and which constraints must hold.**

We will evolve a Java 17 example across growing requirements, starting from constructor injection and a plain-Java composition root, then introducing Strategy/selector, decorator, or factory only when a clear need arises.

## 1. Different Techniques Solve Different Problems

| Technique | Core question | Does not solve automatically |
|---|---|---|
| **Constructor injection** | Where does an object receive required collaborators? | Choosing implementations, scopes, releasing resources |
| **Composition root** | Where is the graph selected, created, and wired? | Per-request variation or all runtime errors |
| **Strategy** | Are there interchangeable algorithms behind the same contract? | Where strategies are chosen and instantiated |
| **Selector** | Given a criterion, which implementation should be retrieved? | Creating new resources or managing transactions |
| **Factory/provider** | When do we need to issue a fresh instance? | Guaranteeing the owner closes the resource |
| **Adapter** | How do we convert an external API into the contract the app needs? | Guaranteeing semantic parity of the external API |
| **Decorator** | Need to wrap behavior without modifying the original implementation? | Deciding wrapping order, retries, or error handling |
| **Scope/lifecycle** | How broadly is an instance shared and when does it close? | Making arbitrary mutable state thread-safe |
| **DI container** | How do we automate wiring a large object graph? | Defining proper business boundaries or ownership |

Having two implementations of an interface does not mandate a selector. If configuration picks one implementation **at startup**, the composition root can instantiate that object and inject it directly. Conversely, a system with only **one kind of transaction session** may still need a factory because sessions must be opened and closed per unit of work.

Therefore, separate three questions:

1. **Which implementation kind?** E.g., `STANDARD` vs. `EXPRESS`.
2. **Which instance?** Share one object or create a fresh instance?
3. **When is it used and retired?** Per request, per transaction, or application-wide?

Confusing these three questions commonly leads to generic registries, shared objects retaining request data, or factories recreating completely immutable policies.

## 2. From Requirements to Technical Decisions

A classification table helps justify adding abstractions:

| Confirmed requirement | Real need | Simplest approach to try first |
|---|---|---|
| Whole app uses one fee formula | One stable collaborator | Constructor injection; select at root |
| Choose STANDARD or EXPRESS via startup config | Swap implementation at startup | Parse config, then `new` appropriate implementation at root |
| Customer picks mode per order | Per-request Strategy | Inject selector; method receives mode |
| Partner supplies an SDK with mismatched API | API translation | Adapter |
| Every partner call needs metrics | Cross-cutting behavior | Decorator or instrumentation at appropriate boundary |
| Each transaction needs its own connection/session | Create and close per scope | Inject factory, use `try-with-resources` |
| Many modules with complex graphs and lifecycles | Automate composition | Consider a DI container |
| No new variation or risk yet | No extra problem | Do not add patterns just in case |

Having an `if` statement does not automatically call for Strategy. A branch checking data or business rules may belong directly in the service's responsibilities. Separate **selecting/creating collaborators with distinct configs, implementations, or lifecycles** only when mixing them makes the service hard to change or test.

## 3. Counter-Example: Stacking Patterns Without Need

Suppose the only requirement is “calculate the standard fee.” A premature design might build this graph:

```text
ShippingService
      │
      ▼
PolicyFacade
      │
      ▼
PolicyFactory
      │
      ▼
PolicyRegistry
      │
      ▼
PolicyProvider
      │
      ▼
PolicyDecoratorChain
      │
      ▼
StandardFeePolicy
```

None of those names is wrong in isolation. The problem is being unable to explain **which boundary each layer protects or what variation it solves**. Consequences:

- Reading quote logic requires tracing through multiple pass-through layers.
- Tests must configure dependencies unrelated to the behavior under test.
- When a factory owns resources, you must also track owners and cleanup paths.
- Every registration introduces risks of missing bindings, wrong scopes, or picking the wrong implementation.
- Code reviews risk checking for “enough design patterns” instead of business correctness.

Conversely, do not delete every intermediate layer solely to minimize class count. A short adapter can shield business logic from a shifting SDK; a small decorator can eliminate duplicated metrics code. **Complexity cost must be weighed against real benefit.**

## 4. Starting Point: Constructor Injection Is Enough

First requirement: “Every order uses the same standard fee policy.”

```java
interface FeePolicy {
    long calculate(Shipment shipment);
}

final class FixedQuoteService {
    private final FeePolicy policy;

    FixedQuoteService(FeePolicy policy) {
        this.policy = Objects.requireNonNull(policy);
    }

    long quote(Shipment shipment) {
        return policy.calculate(shipment);
    }
}
```

*This snippet illustrates structure; `Shipment` and the `Objects` import are defined in the complete example in section 6.*

The composition root needs only:

```java
FeePolicy standard = new StandardFeePolicy();
FixedQuoteService service = new FixedQuoteService(standard);
```

This already achieves the key goals:

- The service does not select or create its collaborator.
- The constructor explicitly declares required dependencies.
- Unit tests can inject a fake `FeePolicy`.
- Instantiation timing and implementation choice live in the composition root.
- No container, selector, factory, or reflection is needed.

This is valid manual DI. **DI does not require interfaces**: if a concrete collaborator has a clean boundary, receiving it via constructor is still DI. An interface is used here because we are about to illustrate a real algorithm-swapping requirement.

## 5. New Requirement: Mode Varies Per Request

Next, the system needs: “Customers can choose `STANDARD` or `EXPRESS` for **each order**.”

The axis of variation has changed:

```text
Before:
  Composition root ── chooses STANDARD ──► FixedQuoteService
                                               │
                                               └── quote(shipment)

After:
  Composition root ──► FeePolicySelector
                           │
                           ▼
                     MultiModeQuoteService
                           │
                     quote(shipment, mode)
                           │
                           ▼
                  Selects right FeePolicy
```

Two error-prone approaches:

**Approach 1: a singleton with `setPolicy(...)` called before each quote.** When two concurrent requests swap the policy, request A can be quoted using request B's selection.

**Approach 2: the service calls `new StandardFeePolicy()` or `new ExpressFeePolicy()` itself.** The business service handles both the use case and choosing/instantiating implementations, easily becoming coupled to infrastructure configuration as policies grow.

We can inject `FeePolicySelector` via constructor and pass `ServiceLevel` per call. That makes **mode per-call data**, not mutable singleton state. Immutable policies can continue to be shared without recreating policies on every request.

## 6. Java 17 Example: Adding Techniques Only as Requirements Demand

The program below demonstrates three stages:

1. Only one `FeePolicy`: `FixedQuoteService`.
2. Need per-request mode selection: `MultiModeQuoteService` + `FeePolicySelector`.
3. Need to count EXPRESS calls: add `CountingFeePolicy` as a decorator, **without modifying the use case**.

Save everything in `TechniqueChoiceDemo.java`:

```java
import java.util.EnumSet;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

public final class TechniqueChoiceDemo {

    enum ServiceLevel {
        STANDARD, EXPRESS
    }

    record Shipment(String orderId, int weightKg) {
        Shipment {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException(
                    "orderId must not be blank");
            }
            if (weightKg <= 0) {
                throw new IllegalArgumentException(
                    "weightKg must be positive");
            }
        }
    }

    @FunctionalInterface
    interface FeePolicy {
        long calculate(Shipment shipment);
    }

    static final class StandardFeePolicy implements FeePolicy {
        @Override
        public long calculate(Shipment shipment) {
            Objects.requireNonNull(shipment, "shipment");
            return Math.addExact(
                12_000L,
                Math.multiplyExact(shipment.weightKg(), 2_000L));
        }
    }

    static final class ExpressFeePolicy implements FeePolicy {
        @Override
        public long calculate(Shipment shipment) {
            Objects.requireNonNull(shipment, "shipment");
            return Math.addExact(
                27_000L,
                Math.multiplyExact(shipment.weightKg(), 5_000L));
        }
    }

    // Uses a single implementation chosen during graph assembly.
    static final class FixedQuoteService {
        private final FeePolicy policy;

        FixedQuoteService(FeePolicy policy) {
            this.policy = Objects.requireNonNull(policy, "policy");
        }

        long quote(Shipment shipment) {
            return policy.calculate(
                Objects.requireNonNull(shipment, "shipment"));
        }
    }

    @FunctionalInterface
    interface FeePolicySelector {
        FeePolicy select(ServiceLevel level);
    }

    // Selector needed only when mode varies per request.
    static final class MapBasedSelector
            implements FeePolicySelector {

        private final Map<ServiceLevel, FeePolicy> policies;

        MapBasedSelector(Map<ServiceLevel, FeePolicy> policies) {
            this.policies = Map.copyOf(
                Objects.requireNonNull(policies, "policies"));

            if (!this.policies.keySet().containsAll(
                    EnumSet.allOf(ServiceLevel.class))) {
                throw new IllegalArgumentException(
                    "Missing a required delivery policy");
            }
        }

        @Override
        public FeePolicy select(ServiceLevel level) {
            Objects.requireNonNull(level, "level");
            FeePolicy selected = policies.get(level);
            if (selected == null) {
                throw new IllegalArgumentException(
                    "No policy for " + level);
            }
            return selected;
        }
    }

    static final class MultiModeQuoteService {
        private final FeePolicySelector selector;

        MultiModeQuoteService(FeePolicySelector selector) {
            this.selector = Objects.requireNonNull(
                selector, "selector");
        }

        long quote(Shipment shipment, ServiceLevel level) {
            Objects.requireNonNull(shipment, "shipment");
            Objects.requireNonNull(level, "level");

            FeePolicy selected = Objects.requireNonNull(
                selector.select(level),
                "selector must return a policy");

            return selected.calculate(shipment);
        }
    }

    // Decorator added only when call counts need observation.
    static final class CountingFeePolicy implements FeePolicy {
        private final FeePolicy delegate;
        private final AtomicInteger calls = new AtomicInteger();

        CountingFeePolicy(FeePolicy delegate) {
            this.delegate = Objects.requireNonNull(
                delegate, "delegate");
        }

        @Override
        public long calculate(Shipment shipment) {
            calls.incrementAndGet();
            return delegate.calculate(shipment);
        }

        int calls() {
            return calls.get();
        }
    }

    public static void main(String[] args) {
        Shipment shipment = new Shipment("ORD-100", 3);

        // Stage 1: no selector or container needed.
        FeePolicy standard = new StandardFeePolicy();
        FixedQuoteService fixed =
            new FixedQuoteService(standard);

        System.out.println(
            "fixed=" + fixed.quote(shipment));

        // Stage 2: selection per request.
        CountingFeePolicy countedExpress =
            new CountingFeePolicy(new ExpressFeePolicy());

        FeePolicySelector selector = new MapBasedSelector(
            Map.of(
                ServiceLevel.STANDARD, standard,
                ServiceLevel.EXPRESS, countedExpress
            )
        );
        MultiModeQuoteService multiple =
            new MultiModeQuoteService(selector);

        System.out.println(
            "standard=" + multiple.quote(
                shipment, ServiceLevel.STANDARD));
        System.out.println(
            "express=" + multiple.quote(
                shipment, ServiceLevel.EXPRESS));

        // Stage 3: decorator tracks only the EXPRESS branch.
        System.out.println(
            "express-calls=" + countedExpress.calls());
    }
}
```

Run with JDK 17 or later:

```bash
javac TechniqueChoiceDemo.java
java TechniqueChoiceDemo
```

Expected output:

```text
fixed=18000
standard=18000
express=42000
express-calls=1
```

### Why Does This Example Capture “Add Only When Needed”?

In stage 1, only `FixedQuoteService` and one policy are needed. Adding a selector when no runtime choice exists lengthens the graph without improving behavior.

By stage 2, users genuinely select `ServiceLevel` per request. The selector takes on a new job: mapping mode to policy, rejecting missing mappings, and keeping the service decoupled from concrete classes. `MapBasedSelector` uses `Map.copyOf(...)` to freeze configuration. Both policies are stateless/immutable and store no request data, making sharing sensible here.

By stage 3, observability is required only for EXPRESS. The composition root wraps `ExpressFeePolicy` with `CountingFeePolicy` without touching `MultiModeQuoteService`. When metrics are no longer needed, you can remove the decorator without altering the quoting API.

`CountingFeePolicy` increments the counter **before** calling its delegate, so it measures **invocation attempts**, even if the delegate throws. To count **successful computations**, increment after the call returns. This demonstrates that a structurally valid decorator is not automatically semantically accurate.

In the example, fees use `long` in whole VND units with `Math.multiplyExact` and `Math.addExact` to catch overflow. Real monetary systems may have specific requirements for taxes, rounding, and domain bounds.

## 7. Testing with Fakes: Proving Each Technique's Value

Save `TechniqueChoiceCheck.java` next to the program above:

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public final class TechniqueChoiceCheck {
    public static void main(String[] args) {
        var shipment =
            new TechniqueChoiceDemo.Shipment("TEST-1", 2);

        // 1. Simple service is already easy to test with a fake.
        AtomicInteger directCalls = new AtomicInteger();

        TechniqueChoiceDemo.FeePolicy fake = request -> {
            directCalls.incrementAndGet();
            if (!"TEST-1".equals(request.orderId())
                    || request.weightKg() != 2) {
                throw new AssertionError("Wrong shipment");
            }
            return 777L;
        };

        var fixed =
            new TechniqueChoiceDemo.FixedQuoteService(fake);

        if (fixed.quote(shipment) != 777L
                || directCalls.get() != 1) {
            throw new AssertionError(
                "Fixed service ignored injected policy");
        }

        // 2. Select between two implementations per call.
        AtomicInteger standardCalls = new AtomicInteger();
        AtomicInteger expressCalls = new AtomicInteger();

        TechniqueChoiceDemo.FeePolicy standard = request -> {
            standardCalls.incrementAndGet();
            return 100L;
        };
        TechniqueChoiceDemo.FeePolicy express = request -> {
            expressCalls.incrementAndGet();
            return 200L;
        };

        var selector = new TechniqueChoiceDemo.MapBasedSelector(
            Map.of(
                TechniqueChoiceDemo.ServiceLevel.STANDARD, standard,
                TechniqueChoiceDemo.ServiceLevel.EXPRESS, express
            )
        );
        var multiple =
            new TechniqueChoiceDemo.MultiModeQuoteService(selector);

        if (multiple.quote(
                shipment,
                TechniqueChoiceDemo.ServiceLevel.EXPRESS) != 200L
                || multiple.quote(
                    shipment,
                    TechniqueChoiceDemo.ServiceLevel.STANDARD) != 100L
                || expressCalls.get() != 1
                || standardCalls.get() != 1) {
            throw new AssertionError(
                "Per-request selection was incorrect");
        }

        // 3. Decorator delegates and adds measurement behavior.
        var counted =
            new TechniqueChoiceDemo.CountingFeePolicy(fake);

        if (counted.calculate(shipment) != 777L
                || counted.calculate(shipment) != 777L
                || counted.calls() != 2
                || directCalls.get() != 3) {
            throw new AssertionError(
                "Decorator did not delegate and count");
        }

        // 4. Configuration missing a branch must be rejected early.
        boolean rejected = false;
        try {
            new TechniqueChoiceDemo.MapBasedSelector(
                Map.of(
                    TechniqueChoiceDemo.ServiceLevel.STANDARD,
                    standard)
            );
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                "Missing EXPRESS mapping was accepted");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac TechniqueChoiceDemo.java TechniqueChoiceCheck.java
java TechniqueChoiceCheck
```

Expected output: `PASS`.

The checks demonstrate:

- Constructor injection was already enough to test the initial service.
- The selector genuinely switches algorithms based on per-call data.
- The decorator adds behavior without changing the underlying value.
- Missing mappings are caught during graph assembly, before any request runs.

In applications using real infrastructure, these tests do not replace HTTP/database integration tests; they prove composition and orchestration decisions.

## 8. Factory/Provider Should Appear Only When Creation Timing Needs Control

In the quoting example, policies own no external resources, so they do not need fresh instances per call. However, if a new requirement says: “Each inventory reservation must open its own session and close it after processing,” then **lifetime is the issue**.

```text
Composition root
     │
     ▼
ReservationSessionFactory
     │ inject
     ▼
StockReservationService
     │
     └── reserve(orderId, sku)
           ├── factory.open()
           ├── session.reserve(...)
           └── session.close()
```

Design example:

```java
interface ReservationSession extends AutoCloseable {
    void reserve(String orderId, String sku);

    @Override
    void close();
}

@FunctionalInterface
interface ReservationSessionFactory {
    ReservationSession open();
}

final class StockReservationService {
    private final ReservationSessionFactory factory;

    StockReservationService(ReservationSessionFactory factory) {
        this.factory = Objects.requireNonNull(
            factory, "factory");
    }

    void reserve(String orderId, String sku) {
        try (ReservationSession session = factory.open()) {
            session.reserve(orderId, sku);
        }
    }
}
```

*This is a standalone architectural snippet assuming `import java.util.Objects;` and provided implementations. With real transactions, specify commit/rollback and exception handling; never infer transaction success merely from `close()`.*

`ReservationSessionFactory` solves **opening a resource per operation**, not selecting a shipping-fee algorithm. Sessions are short-lived resources, while an underlying connection pool may be owned and shared by the composition root.

Conversely, if a use case creates `new QuoteResult(...)` or `new ShippingRequest(...)` as per-call data, constructing those data objects does not violate DI. **You do not need a factory for every `new`.**

## 9. Adapter Is Needed Only When APIs or Semantics Differ Between Sides

Suppose the application's internal contract is:

```java
interface FeePolicy {
    long calculate(Shipment shipment);
}
```

Yet an external SDK exposes:

```java
long priceFor(String destinationCode, int weightGrams);
```

If the business service must know the SDK's error types, zone codes, and gram units, coupling to the partner increases. An **Adapter** can convert the API:

```java
final class PartnerFeeAdapter implements FeePolicy {
    private final PartnerShippingSdk partner;

    PartnerFeeAdapter(PartnerShippingSdk partner) {
        this.partner = Objects.requireNonNull(partner);
    }

    @Override
    public long calculate(Shipment shipment) {
        String destination = lookupDestination(shipment.orderId());
        int grams = Math.multiplyExact(
            shipment.weightKg(), 1_000);
        return partner.priceFor(destination, grams);
    }
}
```

*This is integration-boundary pseudocode: `PartnerShippingSdk` and `lookupDestination(...)` are undefined. Real systems must supply the proper destination code rather than deriving it from an order ID unless the domain permits.*

An adapter is worthwhile when it **keeps SDK details out of the use case**. Yet simply having an interface does not by itself prove an Adapter is needed. A plain `FeePolicy` implementation may already be an adequate boundary.

When an adapter accesses the network, specify timeouts, permitted retries, data errors, shared clients, and resource closing ownership. Those decisions are not automatic consequences of naming something “Adapter.”

## 10. Decorator: Wrap Only Behaviors with Explicit Contracts

Decorator fits when adding behaviors like metrics or tracing without modifying logic inside each implementation.

```text
QuoteService
     │
     ▼
CountingFeePolicy
     │
     ▼
ExpressFeePolicy
```

However, not every behavior belongs in a wrapper:

| Requirement | Where to consider placing it |
|---|---|
| Discount rules as part of domain logic | A concrete `FeePolicy` or use case |
| Counting calls to a policy | Decorator or instrumentation |
| Translating an external SDK to internal API | Adapter |
| Choosing STANDARD/EXPRESS per request | Selector |
| Opening a short-lived resource each time | Factory and scope |
| Authorizing access to an order | Business boundary or defined security mechanism |
| HTTP timeouts | Client/transport adapter |
| Consistent transactions | Transaction boundary |

**Wrapping order can change meaning.** For example:

```text
Measured(Retrying(RemoteGateway))
```

measures one logical call including multiple attempts. Meanwhile:

```text
Retrying(Measured(RemoteGateway))
```

measures each individual remote call. Both graphs use the same decorators yet report different metrics. Retrying operations with side effects also needs idempotency policies, attempt limits, and total timeouts; never wrap merely for “fault tolerance.”

If logging/metrics can fail, decide whether measurement failures fail the business action. For optional telemetry, policy usually differs from a legally or business-mandated audit step.

## 11. Scope and Lifecycle Must Be Chosen Per Object

Once factories, adapters, or external clients enter the picture, consider **scope**:

```text
ApplicationRoot
   ├── Immutable FeePolicy         (shared)
   ├── Thread-safe ClientPool      (shared per contract)
   │
   └── RequestScope
         ├── RequestContext        (per request)
         └── UnitOfWork            (per transaction)
                └── borrows client from pool
```

An immutable policy does not need per-request recreation. A short-lived transaction session should not be injected directly into a singleton and held long-term. A shared client should not be closed by one request merely because that request received a reference to it.

Questions that must be answered:

- Who **creates** the resource and who **closes** it?
- Can consumers still use the resource after its scope ends?
- Is the resource thread-safe to share?
- On shutdown, do we stop accepting requests and drain active work before closing pools?
- If startup fails midway, who cleans up already-opened resources?

For simple object graphs, the composition root can manage lifecycles directly with Java `AutoCloseable` and `try-with-resources`. A DI container can assist with scopes, yet **never fixes a broken design where a singleton holds a request-scoped dependency**.

## 12. When Combining Multiple Techniques Is the Right Choice

Suppose a mature system has all of these confirmed requirements:

- Customers select STANDARD or EXPRESS per request.
- One mode uses a partner SDK with a different API.
- Each order write transaction requires its own session.
- Partner calls require metrics.
- The SDK client is shared and closed cleanly on shutdown.

The resulting graph might be:

```text
Composition Root
   │
   ├── StandardFeePolicy
   ├── PartnerShippingClient             (shared)
   │        │
   │        ▼
   │   PartnerFeeAdapter
   │        │
   │        ▼
   │   MeasuredFeePolicy
   │
   ├── FeePolicySelector
   │       ├── STANDARD → StandardFeePolicy
   │       └── EXPRESS  → MeasuredFeePolicy
   │
   ├── UnitOfWorkFactory
   │       └── creates UnitOfWork per transaction
   │
   └── CheckoutService
           ├── FeePolicySelector
           └── UnitOfWorkFactory
```

Here each technique has a clear justification:

1. **DI** supplies the selector and factory to `CheckoutService` via constructor.
2. **Strategy/selector** chooses the algorithm matching the caller's requested mode.
3. **Adapter** shields business logic from the partner's API.
4. **Decorator** measures integration calls specifically.
5. **Factory** issues per-transaction sessions.
6. **Composition root/lifecycle** owns the long-lived client and closes it after consumers stop using it.

This graph is more complex than `FixedQuoteService`, yet **the complexity comes from confirmed, independent requirements**. There is no reason to use the whole graph for an application computing fees with one formula.

During review, ask: “Class X was added because requirement Y varies at time Z; which parts does it prevent changes from spreading to?” If you cannot answer clearly, the new abstraction may not be needed yet.

## 13. Decision Workflow Before Adding a Pattern

### Step 1 — Write a Testable Requirement

Example: “The same service must quote STANDARD and EXPRESS per request without one request's mode affecting another.”

That is a requirement. “Must use Strategy + Factory + Container” is merely a proposed solution.

### Step 2 — Identify the Point of Variation

- Does the **implementation** vary or only **input data**?
- Does selection happen at **startup**, **request**, or **transaction** time?
- Do we need to **select among existing instances** or **create fresh resources**?
- Is the variation an algorithm, an SDK interface, or an ownership concern?
- Are there specific thread-safety, retry, audit, or shutdown requirements?

If only per-call data varies, adding a method parameter may suffice instead of Strategy or Factory.

### Step 3 — Establish a Simple Baseline Design

```java
FeePolicy policy = new StandardFeePolicy();
FixedQuoteService service = new FixedQuoteService(policy);
```

Test this path first. You do not need to wait for a DI container to use constructor injection.

### Step 4 — Expand Only the Unmet Part of the Requirement

When per-request selection appears, add a selector. When short-lived sessions appear, add a factory. When using an SDK with a different contract, add an adapter. When measurement truly needs separation from business code, add a decorator.

Do not add every layer simultaneously “just in case the future needs them,” unless current product or platform contracts already demand them.

### Step 5 — Check Constraints Outside the Class Diagram

A design-pattern diagram does not prove on its own:

- Is request state held in a singleton?
- Is a shared client safe across concurrent threads?
- Who closes sessions and pools?
- If a constructor or startup fails, are opened resources cleaned up?
- Can retries after timeouts repeat side effects?
- When adding a new mode, is missing configuration caught early?

These constraints often matter more than naming patterns correctly.

### Step 6 — Measure the Cost of Change

To add a new mode, how many classes must change? When testing infrastructure errors, can fakes be injected? When debugging, how many forwarding layers must you step through? When adding an abstraction, how much do registration and test costs grow?

**An abstraction has value when it limits change propagation, eliminates duplication, or protects invariants**, not merely because it resembles a textbook diagram.

## 14. When to Consider a DI Container?

A DI container can help when:

- The object graph is large and many modules maintain separate registrations.
- Multiple implementations require qualifiers, configuration, and validation.
- Scopes/lifecycles are complex or the framework already integrates a container.
- Writing repetitive manual wiring becomes error-prone.
- You want to automate graph construction while preserving constructor injection.

A container is not mandatory simply because class counts pass a threshold. Check:

| Question | Reason |
|---|---|
| Do services still declare collaborators via constructors? | Avoid drifting into Service Locator |
| With multiple implementations, which binding wins? | Prevent ambiguity or wrong defaults |
| Are dependency scopes compatible? | Prevent retaining per-request resources too long |
| Who owns beans with `close()`? | Avoid leaks and double closes |
| If startup fails, how is the partially built graph cleaned up? | Ensure reliable lifecycle handling |
| Do use-case unit tests still run with plain-Java fakes? | Keep business logic framework-independent |

A container automates **composition**; it does not decide whether you need Strategy, Adapter, or Decorator. An application using a container may need none of those patterns at all.

## 15. Signs of Mechanically Combining Techniques

| Sign | Question to ask again | When it can be acceptable |
|---|---|---|
| One policy wrapped in multiple selector/factory layers | Is there real variation? | Mandated by a framework/plugin contract |
| A façade forwarding every method verbatim | What boundary does it protect? | Stable public boundary serving distinct APIs |
| Business service injects `GlobalRegistry` | Can collaborators be injected directly? | Plugin host genuinely needs dynamic discovery, bounded to host |
| Every dependency wrapped with retry/cache | Do they have distinct SLOs and error rules? | Policies are measured, controlled, and tested |
| Per-request DTOs placed inside the container | Can they be passed as method parameters? | Framework-managed request context with clear responsibility |
| Every object goes through a factory | Are there meaningful creation/ownership rules? | Complex resource creation with key invariants |
| Container introduced only to eliminate four `new` calls | What problem was manual wiring causing? | Project already uses a framework requiring the container |
| Zero interfaces anywhere “for less code” | Is business logic instantiating infrastructure directly? | Concrete dependency is genuinely stable and appropriate |

**Simplicity does not mean minimizing class count at all costs.** One class that handles business rules, opens network connections, picks implementations, and closes pools may be a single file yet very hard to change. The goal is **less unnecessary complexity while still separating responsibilities cleanly**, not eliminating every abstraction.

## 16. Hands-On Exercises

**Exercise 1 — Start simple.** A CLI program only calculates STANDARD fees. Write `FixedQuoteService` accepting `FeePolicy` via constructor, instantiate `StandardFeePolicy` in `main`, and test with a fake returning 999 VND. Explain why neither a selector nor a DI container is needed yet.

**Exercise 2 — Per-request selection.** Update the use case to handle alternating EXPRESS, STANDARD, EXPRESS calls. No `setPolicy(...)` allowed on a singleton. Use `FeePolicySelector`, assert all three results, and prove selection does not depend on call order.

**Exercise 3 — Wrap only the branch that needs measurement.** Use `CountingFeePolicy` for EXPRESS, leaving STANDARD unwrapped. Verify base prices stay unchanged and the counter increments only for EXPRESS. If requirements change to count *successful calculations*, which line must move?

**Exercise 4 — Factory or per-call data?** Compare `Shipment` (DTO containing order ID and weight) with `PaymentSession` (holding a connection that must close after each transaction). Which needs a factory? Which should be created/passed directly? Explain in terms of ownership rather than class names.

**Exercise 5 — Spot overengineering.** A `Service → Registry → Factory → Provider → Policy` graph is used for a single fixed policy. Propose a constructor-injection + composition-root version; list which behaviors must be tested before and after refactoring to ensure business logic stays intact.

**Exercise 6 — When multiple patterns are genuinely needed.** A system has STANDARD/EXPRESS, an external SDK, timeouts, metrics, and short-lived transactions. Draw a graph containing only the components solving those exact problems. Identify who selects implementations, who creates transactions, who owns the HTTP client, and the closing order.

**Exercise 7 — Evaluate two extremes.** Option A uses 15 factory/registry classes for a 20-line formula; Option B puts fee calculation, networking, and resource cleanup inside one service that `new`s everything. Propose a third option that cleanly separates boundaries without creating pointless pass-through layers.

### Self-Check Questions

1. If there is one fixed implementation, is a selector mandatory for DI?
2. How do Strategy and Factory differ in the problems they solve?
3. When a singleton serves many requests, why shouldn't you mutate a `currentPolicy` field on each request?
4. Does creating a DTO with `new` violate DI?
5. Is a decorator counting invocations automatically equivalent to a decorator counting successes?
6. Should a transaction-scoped session be injected directly into a singleton?
7. Why is having an interface not enough to conclude you need an Adapter?
8. Can you use a DI container without Decorators or Selectors?
9. When can a graph using five combined techniques be justified?
10. What criteria help decide whether to keep or remove an abstraction?

**Hints:** (1) No; (2) Strategy represents interchangeable algorithms, Factory manages issuing instances; (3) concurrent requests can overwrite each other's choice; (4) no, DTOs are per-call data; (5) no, measurement timing differs; (6) usually no, use proper scope/factory; (7) Adapter matters when API/semantic translation is needed; (8) yes; (9) when each technique addresses an independent requirement; (10) responsibilities, cost of change, testability, lifetime, and ownership.

## Key Takeaways

- **Start from the problem, not a pattern checklist.** Identify what varies, when selection occurs, and who owns resources.
- **Constructor injection and a composition root** are usually a clear enough starting point for wiring an object graph in plain Java.
- **Strategy/selector** fits multiple algorithms with selection criteria; **factory/provider** fits controlling creation timing and instance lifecycles.
- **Adapter** shields application contracts from external APIs; **Decorator** adds wrapping behavior with clear semantics. Add them only for real requirements.
- **Scope and lifecycle** must be driven by state, thread safety, and ownership—not by how many patterns are used.
- **A DI container automates wiring**, not architectural quality. Fake-based unit tests should remain simple.
- **Good design is complex enough to be right, and no more complex than necessary.**
