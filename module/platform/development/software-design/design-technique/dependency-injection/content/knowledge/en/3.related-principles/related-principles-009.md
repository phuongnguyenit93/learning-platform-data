# Why Using Interfaces or Annotations Is Not Enough to Prove Good Design

In Java, seeing many `interface` declarations, `@Inject`, `@Autowired`, or `@Component` annotations easily creates the impression that a system has applied **Dependency Injection (DI)** and **Inversion of Control (IoC)** properly. However, those markers only reflect **syntax or configuration mechanisms**. They do not yet answer the questions that determine design quality: does a component have the right responsibility, is its contract meaningful, do dependencies point in the right direction, are implementations safely substitutable, and how are objects wired and lifecycle-managed?

This lesson belongs to the **Related Principles** chapter of the **DEPENDENCY_INJECTION** module. The goal is to learn how to evaluate **behavior and dependency relationships** rather than judging a design by the count of interfaces or annotations. We start with plain Java, **constructor injection**, and **composition root**, then connect to DI containers, scopes, and lifecycles.

## 1. Learning outcomes

After this lesson, you will be able to:

- Distinguish a **Java language interface** from the **behavioral contract** that implementations must uphold.
- Explain why a class with `@Inject` can still depend on infrastructure details, hide dependencies, or be hard to test.
- Examine a design through related principles such as **DIP**, **SRP**, **ISP**, **contract substitutability (LSP)**, and responsibility boundaries.
- Use constructor injection in plain Java to build a clear object graph, test with test doubles, and identify the wiring site.
- Ask critical questions about scope, lifecycle, side effects, and substitutability when evaluating systems using a DI container.

## 2. Interfaces are type-expression tools, not automatic guarantees of good contracts

An `interface` tells the compiler **which methods can be called**. For example:

```java
interface ShippingRateProvider {
    long feeInCents(String destination);
}
```

The signature indicates an operation taking a destination and returning a `long`. It **does not by itself define** crucial rules, such as:

- Is `destination` a region code, full address, or postal code? Is an empty value valid?
- Must the returned amount be non-negative, or can it represent a discount?
- If a shipping zone is unsupported, does the method return a sentinel value or throw an exception?
- On network error, may the caller retry? Is the result stable within the same order?

If two implementations interpret these questions differently, they can **both compile** yet still **not be safely substitutable for each other**.

### 2.1. Identical signatures, different behaviors

```java
interface ShippingRateProvider {
    long feeInCents(String destination);
}

// Implementation A: returns the fee, or throws if destination is unsupported.
// Implementation B: returns -1 if destination is unsupported.
```

Suppose `CheckoutService` adds the returned fee directly to the order total. When switching from A to B, an order might get a **1-cent discount** instead of being rejected. Having both classes write `implements ShippingRateProvider` does not resolve the conflict in **error semantics**.

A sufficiently strong contract needs to state **operation meaning, input conditions, outputs, errors, side effects, and key guarantees**. In this example, we might adopt the convention: fee is in cents, always non-negative; unsupported destinations throw a well-defined exception. That is a **design decision** that must be documented and verified, not something derived automatically from the `interface` keyword.

### 2.2. An interface can still be tightly coupled to a provider

Look at a hypothetical contract below:

```java
// Illustrative: VendorQuote and VendorCredentials belong to an external SDK.
interface ShippingRateProvider {
    VendorQuote calculate(VendorCredentials credentials, String destination);
}
```

The business layer using this interface still must know `VendorQuote` and `VendorCredentials` from one SDK. Switching providers may force edits across classes using the contract. We added an interface yet **failed to create an infrastructure-independent boundary**.

A contract closer to the consumer's needs might be:

```java
interface ShippingRateProvider {
    long feeInCents(String destination);
}
```

The provider's adapter takes responsibility for translating between SDK types and the data the business layer needs. This example intentionally keeps the model simple; real systems might also need weight, dimensions, service tier, and a `Money` type instead of `long`.

### 2.3. Many interfaces do not guarantee low coupling

If every class has an interface copying every method of that class verbatim, the codebase gains more type names without necessarily gaining clearer **boundaries of change**. Two warning signs to check:

1. Overly broad interfaces: a service only needs `feeInCents` yet must depend on a contract containing shipment creation, label printing, warehouse management, and order cancellation. This runs counter to the **Interface Segregation Principle (ISP)**.
2. Interfaces written around implementation details: the contract contains commands, states, or data types from an external library. Swapping implementations still ripples changes into business logic.

There is no rule requiring **every class to have an interface** or **having at least two implementations before creating an interface**. A contract used by a single adapter is still valuable at a database or external-service boundary, provided it expresses real needs and limits change propagation. Conversely, value classes, pure algorithms, or stable internal components sometimes need no extra abstraction.

## 3. Annotations describe configuration, not architectural certification

In a DI framework, annotations like `@Inject` or `@Autowired` are typically used to mark injection points; `@Component` or similar annotations aid component registration. **Exact semantics depend on the API and framework.** Plain Java does not automatically construct an object graph just because a class carries annotations. Wiring code or a container is needed to process metadata, register components, and select appropriate objects.

The example below is **conceptual illustrative code**, not a standalone plain Java program:

```java
final class CheckoutService {
    @Inject
    private VendorShippingClient shippingClient;

    long total(long goodsCents, String destination) {
        return goodsCents + shippingClient.fetchFee(destination);
    }
}
```

Despite having `@Inject`, several design issues remain:

- `CheckoutService` depends directly on `VendorShippingClient`, i.e., **provider details**.
- The field dependency is populated via a mechanism outside the constructor, so calling `new CheckoutService()` leaves the field uninitialized; calling `total` can fail with `NullPointerException`.
- One cannot tell from the constructor that `CheckoutService` requires a shipping client to work.
- Addition does not check currency rules, negative values, or overflow; annotations do not fix business logic.

Annotations can be useful for asking a container to inject dependencies, manage transactions, choose qualifiers, register scopes, or manage lifecycles, yet **the presence of annotations does not prove those choices are sound**. A successfully injected field can still point to the wrong type, hold unsafe state, or conceal cyclic dependencies in the graph.

### 3.1. DI and DIP are two different questions

```java
// This is constructor DI, yet still bound to a concrete type.
final class CheckoutService {
    private final VendorShippingClient client;

    CheckoutService(VendorShippingClient client) {
        this.client = client;
    }
}
```

**Dependency Injection** answers *where an object gets its dependencies*. The example above is DI even without interfaces or annotations. **Dependency Inversion Principle (DIP)** asks *whether high-level source code depends on low-level details, or both point toward an appropriate abstraction*. To achieve both goals when provider decoupling is needed, the constructor should accept a contract like `ShippingRateProvider`, and the decision to instantiate the adapter moves to the composition root.

Conversely, a class with a field of type `ShippingRateProvider` that still assigns `new VendorShippingAdapter()` itself still decides the implementation. Having an interface **is not synonymous** with separating usage from wiring.

### 3.2. When are annotations helpful?

A properly configured container can assemble multi-layered object graphs, select implementations per environment, and manage scopes. For example, with a framework supporting constructor injection:

```java
// Illustrative with framework integration; unnecessary in plain Java examples.
@Inject
CheckoutService(ShippingRateProvider rateProvider) {
    this.rateProvider = rateProvider;
}
```

The value of this snippet lies in the **contract and supplying the dependency via constructor**; the annotation merely helps the runtime mechanism locate the injection point per framework rules. In some frameworks, a single constructor can even be injected without any annotation. What must be verified is that the constructed graph is right, objects are valid, and behavior is testable.

## 4. Evaluating design through related principles

| Lens | Question to answer | Warning signs despite interfaces/annotations |
| --- | --- | --- |
| **SRP – Single Responsibility Principle** | Does the class have one clear reason to change? | A service calculates prices, calls SDKs, sends emails, writes business logs, and configures connections. |
| **DIP – Dependency Inversion Principle** | Does business logic depend on abstractions shaped by its needs? | Interfaces expose vendor-specific data types. |
| **ISP – Interface Segregation Principle** | Are consumers forced to know unneeded operations? | A service only reads rates yet its interface also includes shipping admin APIs. |
| **LSP – Liskov Substitution Principle** | Do implementations uphold the contract's guarantees? | One adapter returns a negative fee on error while another throws an exception. |
| **Cohesion and coupling** | Are responsibilities coherently focused and dependency boundaries controlled? | A small class must take ten interfaces to run one use case. |
| **Composition root** | Where do dependency creation and selection decisions live? | Services call `new` on adapters themselves or look them up from a global registry. |
| **Lifecycle and scope** | Are objects shared, freshly created, and resources closed at the right time? | A singleton holds per-request data in a mutable field. |
| **Testability and observability** | Can behavior be verified and errors diagnosed at contract boundaries? | Tests must boot the whole framework or call live services to check a simple rule. |

These principles are **tools for evaluating trade-offs**, not checklists applied mechanically. Interface names, class counts, annotation counts, or container startup success **are not substitutes** for measuring behavior and cost of change.

## 5. Redesigning in plain Java: clear contract and clear wiring site

Suppose an order quoting system needs to add shipping fees to goods price. `CheckoutService` only needs to know the **fee for a destination**. Adapters can fetch rates from static config, a shipping API, or a data store. We separate rate retrieval from total calculation.

Illustrative contract:

> `feeInCents(destination)` takes a non-blank destination code and returns a **non-negative shipping fee**, in cents. If the fee cannot be determined, implementations must signal an error rather than silently returning a negative number as an error code.

The example below can be saved whole as **`Main.java`**, running on JDK 11 or later. It needs no DI container, makes no network calls, and uses `RecordingRateProvider` to verify coordination with its dependency.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class Main {
    interface ShippingRateProvider {
        // Returns fee in cents; must not return negative numbers.
        // Unsupported destinations must throw rather than return a negative code.
        long feeInCents(String destination);
    }

    // A simple adapter, chosen at the wiring site.
    static final class FlatRateProvider implements ShippingRateProvider {
        private final long flatFeeCents;

        FlatRateProvider(long flatFeeCents) {
            if (flatFeeCents < 0) {
                throw new IllegalArgumentException("fee must be non-negative");
            }
            this.flatFeeCents = flatFeeCents;
        }

        @Override
        public long feeInCents(String destination) {
            Objects.requireNonNull(destination, "destination");
            if (destination.isBlank()) {
                throw new IllegalArgumentException("destination is blank");
            }
            return flatFeeCents;
        }
    }

    // Application policy accepts only the contract it needs.
    static final class CheckoutService {
        private final ShippingRateProvider rateProvider;

        CheckoutService(ShippingRateProvider rateProvider) {
            this.rateProvider = Objects.requireNonNull(rateProvider, "rateProvider");
        }

        long totalInCents(long goodsCents, String destination) {
            if (goodsCents < 0) {
                throw new IllegalArgumentException("goods price must be non-negative");
            }
            Objects.requireNonNull(destination, "destination");
            if (destination.isBlank()) {
                throw new IllegalArgumentException("destination is blank");
            }

            long shippingCents = rateProvider.feeInCents(destination);
            if (shippingCents < 0) {
                throw new IllegalStateException("provider violated its contract");
            }
            return Math.addExact(goodsCents, shippingCents);
        }
    }

    // Test double: observes interaction without calling a real service.
    static final class RecordingRateProvider implements ShippingRateProvider {
        private final long feeCents;
        private final List<String> requestedDestinations = new ArrayList<>();

        RecordingRateProvider(long feeCents) {
            if (feeCents < 0) {
                throw new IllegalArgumentException("fee must be non-negative");
            }
            this.feeCents = feeCents;
        }

        @Override
        public long feeInCents(String destination) {
            requestedDestinations.add(destination);
            return feeCents;
        }

        List<String> requestedDestinations() {
            return List.copyOf(requestedDestinations);
        }
    }

    public static void main(String[] args) {
        // Composition root: creates implementation and wires service.
        ShippingRateProvider productionProvider = new FlatRateProvider(15_000);
        CheckoutService production = new CheckoutService(productionProvider);
        System.out.println("Total: " + production.totalInCents(110_000, "HCM") + " cents");

        // Verify caller using a test double in plain Java.
        RecordingRateProvider fake = new RecordingRateProvider(2_500);
        CheckoutService underTest = new CheckoutService(fake);
        long total = underTest.totalInCents(90_000, "DN");

        if (total != 92_500 || !fake.requestedDestinations().equals(List.of("DN"))) {
            throw new AssertionError("incorrect total or interaction");
        }
        System.out.println("Plain Java check: PASS");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
Total: 125000 cents
Plain Java check: PASS
```

Three design points directly observable:

1. **The contract defines needs and guarantees.** `CheckoutService` does not need to know the class or SDK fetching fees; it only requires a non-negative fee.
2. **Required dependencies are explicit in the constructor.** A valid `CheckoutService` cannot be constructed without providing a `ShippingRateProvider`; `null` checks expose configuration errors early.
3. **The composition root decides implementations.** `main` selects `FlatRateProvider` for the demo path and `RecordingRateProvider` for verification. `CheckoutService` is unaware of that choice.

The check verifies how `CheckoutService` uses the contract; it **does not prove** that a real adapter connecting to a carrier returns accurate rates, handles timeouts well, or upholds pricing policies in every scenario. Contract tests for adapters and integration tests at external-system boundaries are still required. Monetary values and region codes in the example are solely for teaching DI; real applications must standardize currency units, rounding, taxes, and input data.

## 6. Diagram: dependency direction and instantiation direction

```mermaid
flowchart TD
    Root["Composition root: Main"] -->|"creates and passes"| Service["CheckoutService"]
    Root -->|"instantiates"| Adapter["FlatRateProvider"]
    Service -->|"source-code dependency"| Contract["ShippingRateProvider"]
    Adapter -.->|"implements"| Contract
    Test["Test code"] -->|"creates and passes"| Fake["RecordingRateProvider"]
    Fake -.->|"implements"| Contract
```

Compiling `CheckoutService` only requires knowing `ShippingRateProvider`, while `FlatRateProvider` knows it must implement this contract. **The wiring site** knows both the consumer class and the implementation class to build a concrete object graph. Do not confuse **inverting source-code dependency direction** with runtime no longer using concrete classes: at runtime, a concrete implementation object always executes the call.

## 7. Why doesn't a DI container automatically guarantee good design?

A container can instantiate, locate, and supply dependencies per configuration, yet it cannot determine on its own where proper business boundaries lie or whether contract behavior makes sense.

### 7.1. Scope and lifecycle must match state

A **singleton** component can be used concurrently by multiple requests. If it holds `currentUserId`, a shopping cart, or per-request mutable state in its own fields, data can be improperly shared or cause race conditions. Conversely, objects holding connections or closeable resources need someone responsible for when they are released.

Some containers support scopes such as singleton, request, prototype/transient, and proxies/providers to bridge them. Exact names and behavior depend on the framework. Whenever a longer-lived object retains a reference to a shorter-lived object, verify whether that scope combination is valid, whether objects are created and destroyed at the right times, and whether a **captive dependency** occurs. Scope annotations do not fix mistakes in state ownership.

### 7.2. The graph can be type-valid yet semantically wrong

If two `ShippingRateProvider` adapters exist, the container may require qualifiers or bean-selection rules. Resolving a bean does not mean it suits the current environment: a test fee adapter must not be used for live quotes; an adapter quoting for another order type can break business policy. What must be verified is **configuration + business conditions + behavior**, not merely startup success.

Similarly, an injected dependency can still lead to call loops, uncontrolled retries, reading data in the wrong transaction, or mismatched error timing. Those problems lie in **collaboration and lifecycle design**, beyond what object-injection annotations can express.

### 7.3. Framework APIs can leak into business core

When a business service must know container APIs to actively fetch beans, for example:

```java
// Conceptual code, not a standard Java API:
final class CheckoutService {
    long total(long goodsCents, String destination) {
        ShippingRateProvider provider = GlobalContainer.get(ShippingRateProvider.class);
        return goodsCents + provider.feeInCents(destination);
    }
}
```

`CheckoutService`'s dependency is **hidden** in the method body. To run unit tests, testers may have to configure the global container or mutate global state. This is an example of **Service Locator**. Where appropriate, constructor injection expresses dependencies clearly in the class API and allows instantiating the class without a framework.

Not every framework annotation causes undesirable coupling: many annotations on configuration classes or adapters are reasonable choices. The question is **which decisions belong in business logic, which belong at the integration edge**, and whether swapping frameworks would force business rules to change.

## 8. Common anti-examples

| Surface appearance | Problem that may hide underneath | How to check in substance |
| --- | --- | --- |
| "Every class implements an interface" | Interfaces merely mirror concrete class APIs; no clear substitution need | Swap a hypothetical adapter: must the calling class be edited? |
| "The service already has `@Autowired`" | Service depends on SDK classes and field injection hides constructor requirements | Can you instantiate a valid service with `new` and test doubles? |
| "Using `@Inject` on every field" | Numerous dependencies spread the class's responsibility thin | Does each dependency serve one clear use case? |
| "Container boots successfully" | Selected bean may have wrong environment, wrong scope, or wrong policy | Are real configurations and key behaviors tested? |
| "We have fakes so it must be testable" | Fakes may accept behaviors real adapters do not uphold | Are adapters verified against the same contract rules? |
| "Error cases return a value" | Sentinel values like `-1` can get treated as valid data | Does the contract define errors and handle them appropriately? |
| "Singletons save resources" | Per-request state is shared or resources stay open too long | Does the object have mutable state; who owns and closes resources? |
| "Interfaces are in a separate package" | Interfaces still import infrastructure types or framework dependencies | Where do actual import arrows point? |

## 9. How to evaluate a DI design before scaling up a container

When reading a service with interfaces or annotations, you can follow this sequence:

1. **State the business need in one sentence.** For example: "Checkout needs destination shipping fees to calculate the total." If it cannot be stated clearly, review the service's responsibility scope.
2. **List required dependencies.** Inspect constructors, injected fields, `new` calls, global locators, and framework calls; ensure no important dependency is hidden.
3. **Check contracts from the consumer's perspective.** Are method names, inputs/outputs, exceptions, and behavioral guarantees enough to write code and tests without knowing adapters?
4. **Try swapping an implementation.** Switch a data source from an API to a fake or another adapter: are changes confined to the wiring site or must the service itself change?
5. **Check dependency direction.** Is business policy importing SDKs, database specifics, UI classes, or container types to execute its rules?
6. **Inspect the object graph and lifecycles.** Who creates, shares, and closes each object? Does per-request state leak into singletons? Are environment-specific implementations accurate?
7. **Verify behavior across testing levels.** Unit tests for services using test doubles, contract tests for key adapters, integration tests at external boundaries when needed.

This checklist evaluates the design's **cost of change and reliability**. A plain Java service with a clean constructor and clear contracts can satisfy these criteria without using any annotations at all.

## 10. Self-check

**Scenario A.** A team creates a `DatabaseOrderRepository` interface with method `VendorSqlRow find(...)`, then injects it into `OrderService` with `@Inject`. When switching drivers or databases, `OrderService` must change code. What is the cause?

**Hint:** The interface leaks persistence-layer types into the calling layer. The annotation injects the dependency yet does not resolve **the direction and content of coupling**. Create a contract in terms of the business data `OrderService` needs, letting the adapter translate data at the boundary.

**Scenario B.** Two `DiscountPolicy` classes both have `int discountPercent()`. One returns 20 if unconfigured, the other returns -1. Can they be considered substitutable just because both implement the interface?

**Hint:** No. Define the valid range, how "unconfigured" is interpreted, and error behavior; then verify implementations obey the shared contract. This is the **behavioral substitutability** aspect of LSP.

**Scenario C.** `CheckoutService` only receives `ShippingRateProvider` via constructor, with no annotations; `Main` creates the adapter and passes it to the service. Is this approach DI?

**Hint:** Yes. That is **constructor injection in plain Java**; DI does not require annotations or a container. Quality can be assessed via contracts, wiring placement, testing, and lifecycles.

**Scenario D.** A `@Singleton` holds `lastCustomerId` in a field and overwrites it on every request. Why is this still wrong even though the container manages the bean successfully?

**Hint:** Request data risks mixing across requests and encountering race conditions. Redesign the data flow or scope; the container creating exactly one instance does not guarantee thread safety or state isolation.

## 11. Takeaways

- **An interface is a mechanism for defining types; good contracts require clear semantics and behavioral guarantees.** Implementing matching signatures does not guarantee safe substitution.
- **Annotations are metadata for a runtime mechanism; they do not automatically prove DIP, SRP, ISP, LSP, or object-graph correctness.**
- **DI**, **DIP**, and **IoC** are related yet play different roles: supplying dependencies from outside, orienting source-code dependency relationships, and delegating wiring control.
- **Constructor injection and composition roots** allow practicing design creation and testing in plain Java before adopting a DI container.
- Good design is evaluated by **clear responsibilities, consistent contracts, controlled changeability, testability, and proper lifecycle management** — not by the count of interfaces or annotations.

When encountering a system described as "already using DI," the most useful question is not "how many `@Inject`s are there?", but **"if a dependency changes, what must change in business logic, does behavior remain correct, and who is responsible for wiring and managing objects?"**
