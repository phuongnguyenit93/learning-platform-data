# One Contract with Multiple Implementations and Where Selection Is Decided

A Java application can define **one contract** while providing **multiple implementations**. For example, the same shipping fee calculation contract may have **standard** and **express** policies. Both calculate a fee from a delivery request, but apply different rules.

In **Dependency Injection (DI)**, the issue is not just writing an interface and passing it into a constructor. We also need to answer: **which component has the authority to choose the concrete implementation, when is it chosen, and does that choice change between invocations?**

This is the core focus of the **Component Selection** chapter. By separating *choosing dependencies* from *using dependencies*, we practice **Inversion of Control (IoC)** and keep the business layer easy to test with plain Java. Later, a DI container can automate part of the wiring while still adhering to the same design decisions.

## 1. What is one contract, multiple implementations?

Suppose the application needs to calculate shipping fees from a pickup zone and weight:

```java
interface DeliveryFeePolicy {
    long calculate(Shipment shipment);
}
```

Two implementations can satisfy this same contract:

```text
                  DeliveryFeePolicy
                calculate(Shipment)
                    ▲         ▲
                    │         │
          implements│         │implements
                    │         │
       StandardDelivery   ExpressDelivery
           FeePolicy          FeePolicy
                    ▲         ▲
                    │         │
                Selected at the composition root
                    │
                    ▼
              ShippingService
              receives DeliveryFeePolicy
              via constructor
```

`ShippingService` needs **the ability to calculate fees**, without needing to know the implementation code of the standard or express policy. When the service calls `policy.calculate(request)`, Java dispatches to the implementation that was passed to it.

There are three distinct roles:

| Role | Responsibility | Example |
|---|---|---|
| **Contract / abstraction** | Specifies the behavior the consumer needs | `DeliveryFeePolicy.calculate(...)` |
| **Implementation** | Provides a specific algorithm or integration according to the contract | `StandardDeliveryFeePolicy`, `ExpressDeliveryFeePolicy` |
| **Selection / composition** | Decides which implementation is supplied to the consumer in the current context | `main`, configuration factory, composition root |

Having one contract with multiple implementations **is not automatically DI**. If `ShippingService` itself writes `new ExpressDeliveryFeePolicy()` inside its constructor or method, the service is still choosing its own implementation. DI appears when collaborators are **provided from the outside**, letting the service focus on using the behavior.

## 2. Distinguishing startup selection from per-request selection

Two questions must be answered before writing code:

1. **Who holds the information to make the choice?** Deployment configuration, runtime environment, tenant, per-request data, or a business policy?
2. **How long is the choice stable?** Across the service's lifetime, within a single request, a single transaction, or changing on every call?

If the delivery policy is chosen **when the application starts**, the composition root can read `DELIVERY_MODE=STANDARD`, create a `StandardDeliveryFeePolicy`, and inject it into `ShippingService`. All subsequent calls on the service use that policy, until a new graph is assembled with a different configuration.

If **the customer chooses standard or express per order**, the choice must rely on data from the **current invocation**. In that case, it is usually better to provide a dedicated `DeliveryFeePolicySelector` or factory and pass `deliveryMode` as a method parameter. A fixed mode should not be bound into a singleton if business requirements vary per execution.

| Selection condition | When to select? | Usually suitable structure |
|---|---|---|
| Fixed deployment configuration for an application instance | At composition time | Composition root creates one implementation and injects it |
| Running tests replacing infrastructure implementations with fakes | When constructing test objects | Test injects fake via constructor |
| Each request carries a delivery choice | When handling the request | Inject selector/factory; method takes the request's mode |
| Plugin looked up by key at runtime | When the host loads or selects the plugin | Registry/factory at the plugin boundary, keeping a specialized API |
| A use case needs **all** compatible handlers | When building the graph or running a pipeline | Inject a collection of handlers with clear ordering and responsibility rules |

The Java interface or type name does not determine the selection scope. Two implementations might both be thread-safe, yet still need to be chosen per request due to **business rules**; conversely, a stateful implementation might need a factory to create new instances instead of sharing one.

## 3. Designs that force the consumer to decide the implementation

The following approach places the selection decision inside the business class:

```java
// Counter-example sketch, assuming the types already exist.
final class ShippingService {
    ShippingQuote quote(Shipment shipment, String mode) {
        DeliveryFeePolicy policy;

        if ("EXPRESS".equals(mode)) {
            policy = new ExpressDeliveryFeePolicy();
        } else {
            policy = new StandardDeliveryFeePolicy();
        }

        return new ShippingQuote(
            shipment.zone(), shipment.weightKg(),
            policy.calculate(shipment)
        );
    }
}
```

This class both handles the use case and knows about the two implementations, creating them itself. It also silently selects standard for **any value other than `EXPRESS`**, including misspelled configuration. Common consequences include:

- Adding a new implementation forces modifying `ShippingService` and its selection branches.
- Tests cannot simply pass a fake into the constructor to control the fee calculation algorithm.
- If each implementation requires its own configuration, client, or resources, the business service gradually takes on infrastructure initialization responsibilities.
- Silent fallback selection can cause business errors; in sensitive domains, choosing the wrong payment gateway or data source can even impact access control.
- If branching logic appears in multiple services, different places can end up selecting implementations inconsistently.

Not **every `if` statement in business logic** is a DI violation. A branch that classifies orders, calculates taxes, or applies rules based on data can be valid business logic. The specific problem here is that the use-case orchestrator simultaneously **selects and creates collaborators with their own lifecycles/configurations**. Creation and selection responsibilities should be separated to the appropriate place.

## 4. Java 17 example: selecting an implementation at the composition root

This example supports two delivery fee policies, while `ShippingService` only knows `DeliveryFeePolicy`. A `compose(...)` method acts as the composition root: parsing configuration, rejecting invalid modes, choosing the implementation, and supplying it to the constructor.

Save the **entire** code into `ComponentSelectionDemo.java`:

```java
import java.util.Locale;
import java.util.Objects;

public final class ComponentSelectionDemo {

    enum DeliveryMode {
        STANDARD, EXPRESS;

        static DeliveryMode parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new IllegalArgumentException(
                    "DELIVERY_MODE is required");
            }
            try {
                return DeliveryMode.valueOf(
                    raw.strip().toUpperCase(Locale.ROOT));
            } catch (IllegalArgumentException cause) {
                throw new IllegalArgumentException(
                    "Unsupported DELIVERY_MODE: " + raw, cause);
            }
        }
    }

    // Per-quote call data.
    record Shipment(String zone, int weightKg) {
        Shipment {
            if (!"LOCAL".equals(zone) && !"REMOTE".equals(zone)) {
                throw new IllegalArgumentException("Unknown zone");
            }
            if (weightKg <= 0) {
                throw new IllegalArgumentException(
                    "weightKg must be positive");
            }
        }
    }

    record ShippingQuote(
        String zone, int weightKg, long amountVnd) {}

    // Contract that the use case actually needs.
    @FunctionalInterface
    interface DeliveryFeePolicy {
        long calculate(Shipment shipment);
    }

    static final class StandardDeliveryFeePolicy
            implements DeliveryFeePolicy {

        @Override
        public long calculate(Shipment shipment) {
            Objects.requireNonNull(shipment, "shipment");

            long base = "LOCAL".equals(shipment.zone())
                ? 10_000L : 20_000L;

            return Math.addExact(
                base, Math.multiplyExact(shipment.weightKg(), 2_000L));
        }
    }

    static final class ExpressDeliveryFeePolicy
            implements DeliveryFeePolicy {

        @Override
        public long calculate(Shipment shipment) {
            Objects.requireNonNull(shipment, "shipment");

            long base = "LOCAL".equals(shipment.zone())
                ? 25_000L : 40_000L;

            return Math.addExact(
                base, Math.multiplyExact(shipment.weightKg(), 5_000L));
        }
    }

    static final class ShippingService {
        private final DeliveryFeePolicy policy;

        // Constructor injection: concrete implementation is chosen by the caller.
        ShippingService(DeliveryFeePolicy policy) {
            this.policy = Objects.requireNonNull(policy, "policy");
        }

        ShippingQuote quote(Shipment shipment) {
            Objects.requireNonNull(shipment, "shipment");
            long amount = policy.calculate(shipment);

            return new ShippingQuote(
                shipment.zone(), shipment.weightKg(), amount);
        }
    }

    // Minimal composition root, no DI container required.
    static ShippingService compose(String rawMode) {
        DeliveryMode mode = DeliveryMode.parse(rawMode);

        DeliveryFeePolicy selected = switch (mode) {
            case STANDARD -> new StandardDeliveryFeePolicy();
            case EXPRESS -> new ExpressDeliveryFeePolicy();
        };

        return new ShippingService(selected);
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                "Usage: java ComponentSelectionDemo [STANDARD|EXPRESS]");
        }

        // Default in the demo when no argument is passed.
        String mode = args.length == 0 ? "STANDARD" : args[0];

        ShippingService service = compose(mode);
        System.out.println(
            service.quote(new Shipment("LOCAL", 3)));
        System.out.println(
            service.quote(new Shipment("REMOTE", 2)));
    }
}
```

Run with JDK 17 or later:

```bash
javac ComponentSelectionDemo.java
java ComponentSelectionDemo STANDARD
```

Output:

```text
ShippingQuote[zone=LOCAL, weightKg=3, amountVnd=16000]
ShippingQuote[zone=REMOTE, weightKg=2, amountVnd=24000]
```

Change the selection configuration:

```bash
java ComponentSelectionDemo EXPRESS
```

Output:

```text
ShippingQuote[zone=LOCAL, weightKg=3, amountVnd=40000]
ShippingQuote[zone=REMOTE, weightKg=2, amountVnd=50000]
```

In this example, `Shipment` and `ShippingQuote` are per-call input and output data. VND amounts use `long` because fees are modeled as integers; real billing systems must define units, rounding policies, and other limits. `Math.multiplyExact` and `Math.addExact` make arithmetic overflow errors explicit.

### Reading where the decision lives

The `switch` statement appears inside `compose(...)`, where the graph is created:

```java
DeliveryMode mode = DeliveryMode.parse(rawMode);

DeliveryFeePolicy selected = switch (mode) {
    case STANDARD -> new StandardDeliveryFeePolicy();
    case EXPRESS -> new ExpressDeliveryFeePolicy();
};

return new ShippingService(selected);
```

`compose(...)` knows the concrete classes. `ShippingService` only stores a `DeliveryFeePolicy` and calls `calculate(...)`. When adding `EconomyDeliveryFeePolicy`, we update the selection and configuration at the composition root; provided the `calculate` contract remains unchanged, the `quote(...)` logic does not need modification.

The line `return new ShippingService(selected)` is **constructor injection**. Someone reading the constructor clearly sees the service needs a policy; the object graph is intentionally wired in plain Java.

### How long does the demo's choice stay stable?

Each call to `compose("STANDARD")` creates a `ShippingService` using the standard policy; each call to `compose("EXPRESS")` creates another service using the express policy. Once a service is created, the example **does not change the policy of an existing instance**.

This fits when the mode is a **configuration for an application or an operating session**, and all work performed by that service follows the selected policy. If the mode is actually chosen by the user on every call, we must adjust the design as in Section 7 instead of mutating the policy field of a shared service.

### Why fail on an unknown mode?

`DeliveryMode.parse(...)` rejects invalid values. The example provides an **explicitly documented default** when run without arguments, but does not silently turn `"EXPRSES"` into `STANDARD`.

For production configuration, whether a default is allowed is a system decision. If a choice affects access permissions, payment processing, or data environments, configuration keys should be explicitly validated and **fail fast** when a safe selection cannot be made.

## 5. Testing: swapping implementations without modifying the use case

DI proves its value when orchestration logic can be tested independently of real algorithms. For `ShippingService`, a test can pass a fake policy:

```java
DeliveryFeePolicy fake = shipment -> 7_000L;
ShippingService service = new ShippingService(fake);
ShippingQuote quote = service.quote(new Shipment("LOCAL", 3));
```

*This is a sketch using nested types from `ComponentSelectionDemo`; the full test program is below.*

Save `ComponentSelectionCheck.java` next to `ComponentSelectionDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class ComponentSelectionCheck {
    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();
        AtomicReference<String> lastInput = new AtomicReference<>();

        ComponentSelectionDemo.DeliveryFeePolicy fake = shipment -> {
            calls.incrementAndGet();
            lastInput.set(
                shipment.zone() + ":" + shipment.weightKg());
            return 7_000L;
        };

        var service = new ComponentSelectionDemo.ShippingService(fake);
        var result = service.quote(
            new ComponentSelectionDemo.Shipment("LOCAL", 3));

        if (calls.get() != 1
                || !"LOCAL:3".equals(lastInput.get())
                || result.amountVnd() != 7_000L) {
            throw new AssertionError(
                "ShippingService did not use injected policy");
        }

        // Same contract, different config -> different behavior.
        var standard = ComponentSelectionDemo.compose("STANDARD");
        var express = ComponentSelectionDemo.compose("EXPRESS");
        var request = new ComponentSelectionDemo.Shipment("LOCAL", 3);

        if (standard.quote(request).amountVnd() != 16_000L) {
            throw new AssertionError("Wrong standard selection");
        }
        if (express.quote(request).amountVnd() != 40_000L) {
            throw new AssertionError("Wrong express selection");
        }

        boolean rejected = false;
        try {
            ComponentSelectionDemo.compose("EXPRSES");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError(
                "Unknown configuration must be rejected");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac ComponentSelectionDemo.java ComponentSelectionCheck.java
java ComponentSelectionCheck
```

Expected output: `PASS`.

The program clearly separates two kinds of checks:

1. **Consumer testing:** `ShippingService` uses the exact collaborator passed in, forwards the right `Shipment`, and returns the expected result. The fake controls the price, avoiding any dependency on real implementation formulas.
2. **Composition testing:** `STANDARD` and `EXPRESS` select the right implementations, while unrecognized configuration is rejected.

Testing each algorithm (`StandardDeliveryFeePolicy` and `ExpressDeliveryFeePolicy`) is a separate responsibility. For implementations that connect to databases, HTTP, or brokers, integration tests and contract checks for those resources are still required.

## 6. Adding a new implementation without bloating service responsibilities

Suppose we want to support an **economy** mode with a new pricing policy. An extensible design can proceed as follows:

1. Add `ECONOMY` to `DeliveryMode`.
2. Write `EconomyDeliveryFeePolicy implements DeliveryFeePolicy`.
3. Add the `ECONOMY` branch in the composition root.
4. Test the new formula and the configuration mapping to the new implementation.

`ShippingService` does not need an extra `if` or an import for `EconomyDeliveryFeePolicy`. It still calls `policy.calculate(shipment)`.

However, it is important to understand the **Open/Closed Principle (OCP)** accurately: a module can be designed to be extended via a contract without modifying consumer logic, yet **selection decision code at the composition boundary may still need updates** when a new configuration or option is introduced. Not every `switch` statement at the composition root violates OCP.

When the number of implementations grows large and comes from plugins, the composition root can use a **registration map, factory, or plugin discovery** to replace a long `switch`. Using dynamic mechanisms brings its own costs regarding validation, priority ordering, contract compatibility, initialization, and resource cleanup.

## 7. When each request is allowed to choose an implementation

In the main example, `compose(...)` picks one policy when creating the service. Now suppose customers choose `STANDARD` or `EXPRESS` for **each order**. If a shared `ShippingService` serves multiple customers, we should not mutate a shared `policy` field before every quote:

```java
// Counter-example: shared service with global selection state.
final class MutableShippingService {
    private DeliveryFeePolicy currentPolicy;

    void setPolicy(DeliveryFeePolicy policy) {
        currentPolicy = policy;
    }

    ShippingQuote quote(Shipment shipment) {
        long amount = currentPolicy.calculate(shipment);
        return new ShippingQuote(
            shipment.zone(), shipment.weightKg(), amount);
    }
}
```

If two concurrent requests call `setPolicy(...)` and then `quote(...)`, request A may calculate its fee using the policy just overwritten by request B. Even in a sequential program, this API depends on a prior call and makes testing harder.

A clearer approach is to move **runtime selection** into a narrowly scoped collaborator:

```java
interface DeliveryFeePolicySelector {
    DeliveryFeePolicy select(DeliveryMode mode);
}

final class RequestBasedShippingService {
    private final DeliveryFeePolicySelector selector;

    RequestBasedShippingService(DeliveryFeePolicySelector selector) {
        this.selector = Objects.requireNonNull(selector);
    }

    ShippingQuote quote(Shipment shipment, DeliveryMode requestedMode) {
        Objects.requireNonNull(shipment);
        Objects.requireNonNull(requestedMode);

        DeliveryFeePolicy policy = selector.select(requestedMode);
        long amount = policy.calculate(shipment);

        return new ShippingQuote(
            shipment.zone(), shipment.weightKg(), amount);
    }
}
```

*This snippet illustrates a variant assuming `DeliveryMode`, `Shipment`, `ShippingQuote`, and `DeliveryFeePolicy` are already defined as in the main example. If placing classes in separate files, add appropriate imports and type names.*

The composition root can implement the selector with an immutable map:

```java
Map<DeliveryMode, DeliveryFeePolicy> policies = Map.of(
    DeliveryMode.STANDARD, new StandardDeliveryFeePolicy(),
    DeliveryMode.EXPRESS, new ExpressDeliveryFeePolicy()
);

DeliveryFeePolicySelector selector = requestedMode -> {
    DeliveryFeePolicy selected = policies.get(
        Objects.requireNonNull(requestedMode));
    if (selected == null) {
        throw new IllegalArgumentException(
            "No policy registered for " + requestedMode);
    }
    return selected;
};

RequestBasedShippingService service =
    new RequestBasedShippingService(selector);
```

In this variant, **constructor injection** supplies the selector to the service; the **`requestedMode` parameter** is call-specific data; and the selector performs the implementation lookup. This is an intentional form of **strategy selection**. Because no shared field is mutated, requests can select independently, provided the policies are safe to share under their contract.

A selector that knows all implementations for a single business group is much narrower in scope than `GlobalServices.get(Class<?>)` or passing an entire `ApplicationContext` into a service. When a service fetches all kinds of dependencies from a general registry, the code drifts toward a **Service Locator** and obscures true dependencies.

### Does per-request selection always require creating new instances?

No. Two decisions must be separated:

- **Which implementation to choose:** `STANDARD` or `EXPRESS`.
- **How to create/share instances:** one shared immutable policy, one instance per request, or a new instance on every use.

If both policies are immutable and thread-safe algorithms, the selector can return pre-wired instances. If a policy needs transaction state or short-lived resources, the selector/factory must follow the appropriate scope and ownership. **Changing selection per request does not mean re-allocating the entire dependency graph per request.**

## 8. When to use a factory instead of a selector?

A **selector** typically returns an appropriate component from existing choices. A **factory** can create a new instance, configure it, or allocate scoped resources. Both can be represented by a specialized interface; the name matters less than the contract.

| Need | Illustrative API | Meaning |
|---|---|---|
| Choose an existing policy | `selector.select(mode)` | Look up the implementation matching the mode |
| Create a new processor | `factory.create(requestConfig)` | Each call can yield a distinct instance |
| Borrow a transactional resource | `unitOfWorkFactory.open()` | Caller must end the scope and return/close the resource |
| Startup selection | `compose(settings)` | Select and wire the graph, then return the configured service |

If a factory creates an `AutoCloseable` on every call, you must specify whether the caller is responsible for calling `close()` or if a container manages it. Never inject a transaction-scoped instance into an application-scoped service and hold onto it long-term. When using a per-call provider, understand both **resolution time** and **release time**.

## 9. Multiple implementations in one graph: pick one or need all?

"One interface with multiple implementations" does not always mean **picking exactly one implementation**. For example, a system may need to run all validation rules on an order, or dispatch the same event to multiple destinations.

If the use case needs **a single handler**, the selection policy should return one handler:

```text
PaymentMethod
    │
    ▼
GatewaySelector ──► one concrete PaymentGateway
    │
    ▼
ChargeService
```

If the use case needs **multiple handlers to participate**, you can inject a collection:

```java
interface OrderRule {
    void validate(OrderRequest request);
}

final class OrderValidator {
    private final List<OrderRule> rules;

    OrderValidator(List<OrderRule> rules) {
        this.rules = List.copyOf(Objects.requireNonNull(rules));
    }

    void validate(OrderRequest request) {
        for (OrderRule rule : rules) {
            rule.validate(request);
        }
    }
}
```

*This is a standalone architectural example, assuming `OrderRequest` and imports for `List` and `Objects` exist.*

With collections, you must define the **execution order**, error short-circuit rules, how duplicate registrations are handled, and whether each handler runs exactly once. If order affects the outcome, do not rely on unspecified map iteration order or accidental registration order.

Sometimes a behavior must execute as a **decorator chain**, such as `LoggingPaymentGateway` wrapping `RetryingPaymentGateway` wrapping `HttpPaymentGateway`. This is a problem of **assembling a collaborator chain**, not finding one out of many gateways. The composition root is responsible for defining the wrapping order and ownership for the entire chain.

## 10. What does a DI container do when there are multiple implementations?

In plain Java, the composition root writes explicitly:

```java
DeliveryFeePolicy policy = new ExpressDeliveryFeePolicy();
ShippingService service = new ShippingService(policy);
```

With a DI container, we register implementations and configure how the container **selects the matching dependency**. Many containers provide mechanisms such as *qualifier/name*, *primary/default registration*, keys, profiles, or factory bindings. Exact syntax and precedence vary across frameworks and versions; do not assume any framework will automatically pick the right implementation when multiple objects satisfy the same interface.

Questions to answer:

1. If there are **two registrations of the same type**, does the framework throw an ambiguity error, choose a default, or take the last registration? Is that policy explicitly documented?
2. If using a **qualifier or name**, are names validated and managed centrally, or scattered throughout business code?
3. If selecting by **profile/config**, is missing or invalid configuration detected at startup or only when the dependency is resolved?
4. If using a collection, are the **order and count** of implementations controlled?
5. If an implementation has a shorter scope than its consumer, does the container detect it or support an appropriate provider/proxy?
6. If an implementation holds closeable resources, **who owns and closes them** when the scope ends or on shutdown?

The architectural mindset stays the same:

```text
Plain Java:
  settings → composition root → selected implementation
                           → consumer constructor

DI container:
  settings/bindings → container composition → selected implementation
                                          → consumer constructor
```

**The container automates wiring**, while **the right selection rules** must be defined by the designer. Calling `container.getBean(...)` or `resolve(...)` directly from a business service to look up every dependency is a lookup pattern close to Service Locator. If lookup APIs are only used inside the composition root to obtain a collaborator and pass it to a constructor, the service still retains an explicit DI contract.

## 11. When configuration changes while the application is running

A selection may be updated by a feature flag, tenant configuration, or release policy. You must then define **when the change takes effect**:

- **Once at startup:** build a graph from a configuration snapshot. Changes apply after restarting or constructing a new graph.
- **At the start of each request:** a selector reads a safely updated policy snapshot and keeps that choice stable for that request.
- **At each small operation:** a factory/selector is called per operation, but must maintain consistency within a transaction if business rules require it.

A payment request should not accidentally switch gateways mid-flow just because a feature flag updated between two steps. You may need to pin a **selection snapshot** for the entire unit of work, record the implementation ID in an audit log, or ensure retries use a compatible policy.

If switching implementations that hold resources (pools, HTTP clients, workers), do not close the old instance immediately upon new configuration if in-flight requests are still using it. A lifecycle replacement plan is needed: create the new instance, verify readiness, route new traffic, wait for old calls to drain, and then close the old resources according to ownership rules.

This is a separate runtime-update and concurrency problem, not solved simply by adding a DI annotation.

## 12. Common mistakes in component selection

| Symptom | Why it is problematic | How to improve |
|---|---|---|
| Business service calls `new` on an implementation based on config | Couples use-case logic with composition | Select at the root or inject a selector/factory with a clear role |
| Multiple implementations exist without specifying which is needed | Can pick the wrong one or cause ambiguity errors at resolution | Configure explicit keys, qualifiers, or registrations |
| Every invalid value falls back to default | Easily masks config errors or causes business mistakes | Validate allowed values; fall back only under an explicit policy |
| Reading environment variables inside every service | Selection logic is scattered and hard to test | Parse typed config at the composition boundary |
| A singleton has `setStrategy(...)` for each request | State can leak across concurrent requests | Pass mode per method and inject an immutable selector |
| Injecting a general container into all business classes | Hides collaborator lists and makes mocking hard | Inject only the contracts actually needed |
| A selector creates a new resource every time without defining ownership | Resource leaks or closing shared resources prematurely | Define explicit allocation/close contracts and manage scope |
| Choosing implementations based on unstable map iteration order | Outcomes can change unpredictably | Use explicit keys and priority order, with composition tests |
| Not testing each configuration branch | An implementation exists but is never wired properly | Test mappings between configuration and implementations |
| Assuming the interface alone guarantees equivalent behavior | Preconditions, side effects, and semantics may differ | Document a shared contract and write contract tests for implementations |
| Reloading config and closing old clients immediately | In-flight requests still use the old client | Swap graphs/snapshots safely and drain before closing |

## 13. A step-by-step decision process

When a contract has multiple implementations, answer in order:

1. **Who actually holds selection authority?** Deployment infrastructure, composition root, use-case caller, tenant, or a policy selector?
2. **In what scope must the choice remain stable?** Whole application, a single request, a transaction, or each execution?
3. **Do we need exactly one implementation, multiple running together, or a decorator chain?**
4. **Do we need new instances or can instances be shared?** Consider state, thread safety, and creation cost.
5. **Who owns the resources?** Especially when an implementation opens network connections, sessions, or threads.
6. **How should invalid configuration fail?** Fail fast or use a defined fallback, and should choices be audited?
7. **What tests prove correctness?** Configuration mapping, consumer behavior with fakes, implementation contracts, scope, and cleanup paths.

A clean design puts **the selection decision where sufficient information exists**, while other classes only receive an appropriate contract. When the selection condition is genuinely per-call data, keeping it explicit on the method API and delegating selection to a narrow collaborator makes it easy to observe and test.

## 14. Practice exercises

**Exercise 1 — Add ECONOMY mode.** Extend `ComponentSelectionDemo` with `EconomyDeliveryFeePolicy` using a base fee of 8,000 VND for `LOCAL`, 16,000 VND for `REMOTE`, and 1,500 VND/kg. Add `ECONOMY` to `DeliveryMode` and map it in `compose(...)`. Run `java ComponentSelectionDemo ECONOMY`; predict the output for `LOCAL` 3 kg and `REMOTE` 2 kg. The expected answers are 12,500 VND and 19,000 VND.

**Exercise 2 — Test without modifying the use case.** Write a fake `DeliveryFeePolicy` returning 999 VND and recording the call count. Create `ShippingService(fake)`, invoke two requests, and verify the fake was called twice. Do not modify `ShippingService` or `compose(...)`.

**Exercise 3 — Per-request selection.** Implement `DeliveryFeePolicySelector` backed by a map of shared policies. Have a single `RequestBasedShippingService` handle two requests with different modes. Explain why mutating a singleton's policy field is unnecessary.

**Exercise 4 — Runtime swap with resources.** Replace the fee policy with two `RemoteRateClient` instances that each own an HTTP client. Describe how to create, health-check, shift new requests to the new implementation, drain old requests, and close the old client; state clearly who the owner is.

**Exercise 5 — Multiple implementations where all are needed.** Design an `OrderValidator` that runs `InventoryRule` and `AddressRule` in a chosen order. Clarify whether subsequent rules run when one rule throws an exception, and write a test for execution order.

### Self-check questions

1. Does having two implementations of an interface automatically mean the system uses DI?
2. Why shouldn't `ShippingService` instantiate `ExpressDeliveryFeePolicy` itself if we want to swap policies via configuration?
3. When the mode is fixed at startup, do we need to call a selector on every request?
4. When the mode is chosen by the customer on each order, what is the problem with passing that choice into a singleton's constructor?
5. Do DI container qualifiers or primary markings replace business analysis and scope design?
6. If all validators must run, why does selecting a single implementation violate the requirement?
7. If a selector creates an `AutoCloseable` on every call, who must close that resource?

**Hints:** (1) No, DI requires dependencies to be supplied from outside; (2) implementation decisions belong at the composition boundary or selector; (3) no, the chosen policy can be injected directly; (4) lack of flexibility or race conditions if mutated; (5) no; (6) the use case requires a collection/pipeline; (7) the owner defined by the factory/scope contract, not inferred from the interface alone.

## Key takeaways

- **One contract can have multiple implementations**, but the class using the contract should only know the behaviors it needs.
- **The composition root is the right place to choose an implementation from stable configuration** and inject the selected object via constructor.
- **If the choice changes per request**, pass the selection data via method parameters and inject a selector/factory with a clear contract; avoid mutating shared state.
- **Choosing an implementation and choosing a lifetime are two separate decisions.** Consider thread safety, scope, ownership, and cleanup timing.
- **A DI container helps with registration and resolution**, but selection policies, config error handling, and mapping tests remain application design responsibilities.
- **Plain Java is enough to verify component selection decisions:** run implementations, inject fakes, test configuration mappings, and observe that the consumer stays unchanged when implementations change.
