# DI with Strategy to Swap Algorithms or Policies

## 1. Two Techniques Solving Different Questions

In software design, the **Strategy Pattern** encapsulates interchangeable algorithms or policies behind a common contract. **Dependency Injection (DI)** provides a dependency from the outside instead of letting the consuming class instantiate and choose it itself.

The two techniques complement each other:

- **Strategy answers:** “What are the ways to perform the same responsibility, and how can one be swapped for another without modifying the consumer class?”
- **DI answers:** “Who chooses, creates, and provides that implementation to the consumer class?”
- **The composition root answers:** “At the application assembly point, which policy is applied, with what configuration and what lifecycle?”

For example, consider an ordering service that calculates shipping fees. The `ShippingPolicy` contract can have two implementations:

- `FlatFeePolicy`: charges a fixed fee for every valid order.
- `FreeFromThresholdPolicy`: charges nothing if the order subtotal reaches a threshold; otherwise, it charges a base fee.

`CheckoutService` only needs **a policy that can calculate a fee**. It does not need to know the concrete class, read environment variables to choose a policy, or contain multiple `if` branches handling each fee type.

~~~mermaid
flowchart TB
    Root["Composition root / App.main"]
    Flat["FlatFeePolicy"]
    Threshold["FreeFromThresholdPolicy"]
    Checkout["CheckoutService"]
    Contract["ShippingPolicy"]
    Repo["OrderRepository"]
    Root -->|"chooses a policy and injects"| Checkout
    Root -->|"creates if chosen"| Flat
    Root -->|"creates if chosen"| Threshold
    Root -->|"creates and injects"| Repo
    Checkout -->|"uses contract"| Contract
    Checkout -->|"persists result"| Repo
    Flat -.->|"implements"| Contract
    Threshold -.->|"implements"| Contract
~~~

In the **DEPENDENCY_INJECTION** module, this combined technique helps teach **constructor injection**, how to build an **object graph** at the composition root, and how to test with **plain Java** before introducing a DI container. **Strategy does not require a framework**, and DI does not require every class to have an interface. An interface has value here because there truly are **multiple interchangeable behaviors**.

## 2. When Is Strategy Worth More Than a Conditional Branch?

Consider a version that forces the service to know every variant:

~~~java
// Sketch of a design that bloats easily when policies change.
long fee(long subtotalVnd, String mode) {
    if ("flat".equals(mode)) {
        return 15_000;
    }
    if ("threshold".equals(mode)) {
        return subtotalVnd >= 200_000 ? 0 : 25_000;
    }
    throw new IllegalArgumentException("Unsupported mode");
}
~~~

With just two simple branches, placing a conditional in one deliberate spot is **not necessarily wrong**. However, if each shipping type has its own rules, its own owning team, or needs independent tests/variants, the service will have to change every time a new policy is added.

Strategy moves the rules into components with separate responsibilities:

~~~java
interface ShippingPolicy {
    long feeFor(long subtotalVnd);
}
~~~

Benefits typically appear when:

1. Alternatives **perform the same behavior** with different logic.
2. The algorithm/policy **changes independently** of the business flow that uses it.
3. Each alternative needs to be tested independently, especially at boundary values.
4. The policy needs to be selected by deployment environment, customer segment, contract, or validated configuration.
5. Conditionals begin producing deeply nested branches inside a service.

Conversely, **do not create a Strategy just to replace a rarely changing `if` with multiple files and classes**. If the difference is merely two configuration parameters for the same algorithm, a single class with a clear constructor may suffice.

## 3. Roles in a DI + Strategy Design

| Component | Responsibility | Example |
| --- | --- | --- |
| **Strategy contract** | Defines the behavior needed by the consumer | `ShippingPolicy.feeFor(long)` |
| **Concrete strategies** | Implement specific algorithms/policies | `FlatFeePolicy`, `FreeFromThresholdPolicy` |
| **Context / consumer** | Executes the use case, calls Strategy through the contract | `CheckoutService` |
| **Composition root** | Selects, creates, configures, and injects the Strategy | `App.main()` |
| **Other adapter/port** | Handles side effects separate from fee calculation | `OrderRepository` |

**On dependency direction:** `CheckoutService` depends on `ShippingPolicy`, not on `FlatFeePolicy` or `FreeFromThresholdPolicy`. The composition root knows the concrete implementations in order to wire them; that is the appropriate place for selection details.

**On control:** `CheckoutService` decides *when* the fee needs to be calculated in the checkout flow; the Strategy decides *how* it is calculated. Choosing the implementation is moved outside the service.

**On invariants:** the service must still verify that required dependencies are non-`null`, input data is valid, and the calculated fee satisfies the contract. DI does not replace checking those conditions.

## 4. Complete Plain-Java Example: Swapping Policies via the Composition Root

The following example uses **Java 11 or later**, without Spring, JUnit, or a DI container. All classes are placed in a single file **`ShippingStrategyDemo.java`** for easy compilation.

The program demonstrates:

- Two interchangeable Strategies.
- `CheckoutService` receiving its Strategy through constructor injection.
- `OrderRepository` as a port for persisting results, separated from the fee calculation algorithm.
- Policy selection based on command-line arguments located in the **composition root**, not inside `CheckoutService`.
- Monetary values represented as `long` in VND units in the example; addition uses `Math.addExact` to avoid silent integer overflow.

~~~java
import java.util.Objects;

public final class ShippingStrategyDemo {

    // 1. Contract used by CheckoutService.
    public interface ShippingPolicy {
        long feeFor(long subtotalVnd);
    }

    // 2. Strategy A: flat fee.
    public static final class FlatFeePolicy implements ShippingPolicy {
        private final long feeVnd;

        public FlatFeePolicy(long feeVnd) {
            if (feeVnd < 0) {
                throw new IllegalArgumentException("feeVnd must not be negative");
            }
            this.feeVnd = feeVnd;
        }

        @Override
        public long feeFor(long subtotalVnd) {
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException("subtotalVnd must be positive");
            }
            return feeVnd;
        }
    }

    // 3. Strategy B: free shipping if threshold is met.
    public static final class FreeFromThresholdPolicy
            implements ShippingPolicy {
        private final long feeVnd;
        private final long freeFromVnd;

        public FreeFromThresholdPolicy(long feeVnd, long freeFromVnd) {
            if (feeVnd < 0 || freeFromVnd <= 0) {
                throw new IllegalArgumentException(
                        "Invalid fee/threshold configuration");
            }
            this.feeVnd = feeVnd;
            this.freeFromVnd = freeFromVnd;
        }

        @Override
        public long feeFor(long subtotalVnd) {
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException("subtotalVnd must be positive");
            }
            return subtotalVnd >= freeFromVnd ? 0 : feeVnd;
        }
    }

    // Framework-independent business result.
    public static final class OrderSummary {
        private final String orderId;
        private final long subtotalVnd;
        private final long shippingFeeVnd;
        private final long totalVnd;

        public OrderSummary(
                String orderId, long subtotalVnd,
                long shippingFeeVnd, long totalVnd) {
            this.orderId = Objects.requireNonNull(orderId, "orderId");
            this.subtotalVnd = subtotalVnd;
            this.shippingFeeVnd = shippingFeeVnd;
            this.totalVnd = totalVnd;
        }

        public String orderId() {
            return orderId;
        }

        public long subtotalVnd() {
            return subtotalVnd;
        }

        public long shippingFeeVnd() {
            return shippingFeeVnd;
        }

        public long totalVnd() {
            return totalVnd;
        }
    }

    public interface OrderRepository {
        void save(OrderSummary order);
    }

    // Demo adapter, does not connect to a database.
    public static final class ConsoleOrderRepository
            implements OrderRepository {
        @Override
        public void save(OrderSummary order) {
            System.out.println(
                    "SAVE " + order.orderId()
                    + ": shipping=" + order.shippingFeeVnd()
                    + ", total=" + order.totalVnd());
        }
    }

    // 4. Context: depends only on the contract, unaware of Strategy names.
    public static final class CheckoutService {
        private final ShippingPolicy shippingPolicy;
        private final OrderRepository orders;

        public CheckoutService(
                ShippingPolicy shippingPolicy, OrderRepository orders) {
            this.shippingPolicy =
                    Objects.requireNonNull(shippingPolicy, "shippingPolicy");
            this.orders = Objects.requireNonNull(orders, "orders");
        }

        public OrderSummary checkout(String orderId, long subtotalVnd) {
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid orderId");
            }
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException("subtotalVnd must be positive");
            }

            // Service knows when to calculate the fee; Strategy knows how.
            long shippingFeeVnd = shippingPolicy.feeFor(subtotalVnd);

            // Guard the contract against a buggy Strategy.
            if (shippingFeeVnd < 0) {
                throw new IllegalStateException(
                        "ShippingPolicy must not return a negative fee");
            }

            long totalVnd = Math.addExact(subtotalVnd, shippingFeeVnd);
            OrderSummary summary = new OrderSummary(
                    orderId, subtotalVnd, shippingFeeVnd, totalVnd);
            orders.save(summary);
            return summary;
        }
    }

    // 5. Implementation selection at the composition root.
    public static ShippingPolicy choosePolicy(String name) {
        if ("flat".equals(name)) {
            return new FlatFeePolicy(15_000);
        }
        if ("threshold".equals(name)) {
            return new FreeFromThresholdPolicy(25_000, 200_000);
        }
        throw new IllegalArgumentException(
                "Unsupported policy: " + name);
    }

    public static void main(String[] args) {
        String policyName = args.length == 0 ? "threshold" : args[0];

        ShippingPolicy policy = choosePolicy(policyName);
        OrderRepository repository = new ConsoleOrderRepository();
        CheckoutService checkout = new CheckoutService(policy, repository);

        checkout.checkout("ORDER-001", 150_000);
    }
}
~~~

Compile:

~~~bash
javac ShippingStrategyDemo.java
~~~

Run with the default policy:

~~~bash
java ShippingStrategyDemo threshold
~~~

Output:

~~~text
SAVE ORDER-001: shipping=25000, total=175000
~~~

Swap the policy **without modifying `CheckoutService`**:

~~~bash
java ShippingStrategyDemo flat
~~~

Output:

~~~text
SAVE ORDER-001: shipping=15000, total=165000
~~~

### Reading What Changed

When `threshold` is selected, the composition root creates `FreeFromThresholdPolicy` and injects it into `CheckoutService`. When `flat` is selected, the composition root creates `FlatFeePolicy` instead. `CheckoutService` invokes the same `feeFor(subtotalVnd)` method, so it **contains no `if` branches distinguishing the two policy types**.

This swap requires no DI container. When scaling up to a container, selection and instantiation can be declared via beans/factories/qualifiers; the business logic retains the same constructor and behavior.

### Policies Are Not Magic for Business Correctness

If `shippingPolicy.feeFor(...)` returns a negative value, the service rejects it. If the sum overflows `long`, `Math.addExact` throws `ArithmeticException` before calling the repository. However, these checks only protect a subset of invariants. In a real system, currency units, amount limits, and domain rounding rules must also be consistent; `BigDecimal` or a dedicated money type can be used where needed.

## 5. Testing Strategy and Context Without a Framework

Tests should separate two levels:

1. **Test each Strategy:** fee values for normal inputs, boundary conditions, and invalid configurations.
2. **Test the Context:** the service calls the Strategy, computes the total, and saves the result; it does not save when inputs are invalid, the Strategy throws, or overflow occurs.

Not every class needs to be mocked. **Real Strategies** can be used because they are pure, cheap, and deterministic; only a fake repository is needed to observe side effects.

Save as **`ShippingStrategyDemoTest.java`** next to the main file:

~~~java
public final class ShippingStrategyDemoTest {

    static final class RecordingRepository
            implements ShippingStrategyDemo.OrderRepository {
        int saves;
        ShippingStrategyDemo.OrderSummary last;

        @Override
        public void save(ShippingStrategyDemo.OrderSummary order) {
            saves++;
            last = order;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expect(
            Class<? extends RuntimeException> expected, Runnable action) {
        try {
            action.run();
        } catch (RuntimeException failure) {
            if (expected.isInstance(failure)) {
                return;
            }
            throw new AssertionError(
                    "Wrong exception: " + failure.getClass(), failure);
        }
        throw new AssertionError("Missing exception " + expected.getName());
    }

    public static void main(String[] args) {
        ShippingStrategyDemo.ShippingPolicy flat =
                new ShippingStrategyDemo.FlatFeePolicy(15_000);
        ShippingStrategyDemo.ShippingPolicy threshold =
                new ShippingStrategyDemo.FreeFromThresholdPolicy(
                        25_000, 200_000);

        // Strategies work independently of the service.
        check(flat.feeFor(150_000) == 15_000, "Wrong flat fee");
        check(threshold.feeFor(150_000) == 25_000,
                "Order below threshold must pay fee");
        check(threshold.feeFor(200_000) == 0,
                "Order at threshold must be free");
        check(threshold.feeFor(250_000) == 0,
                "Order above threshold must be free");

        expect(IllegalArgumentException.class,
                () -> new ShippingStrategyDemo.FlatFeePolicy(-1));
        expect(IllegalArgumentException.class,
                () -> new ShippingStrategyDemo.FreeFromThresholdPolicy(
                        25_000, 0));
        expect(IllegalArgumentException.class,
                () -> flat.feeFor(0));

        // Same Context, only swapping the injected Strategy.
        RecordingRepository flatRepo = new RecordingRepository();
        ShippingStrategyDemo.CheckoutService flatCheckout =
                new ShippingStrategyDemo.CheckoutService(flat, flatRepo);

        ShippingStrategyDemo.OrderSummary flatOrder =
                flatCheckout.checkout("ORDER-001", 150_000);
        check(flatOrder.shippingFeeVnd() == 15_000,
                "Wrong fee from flat Strategy");
        check(flatOrder.totalVnd() == 165_000, "Wrong flat total");
        check(flatRepo.saves == 1 && flatRepo.last == flatOrder,
                "Must save flat result exactly once");

        RecordingRepository thresholdRepo = new RecordingRepository();
        ShippingStrategyDemo.CheckoutService thresholdCheckout =
                new ShippingStrategyDemo.CheckoutService(
                        threshold, thresholdRepo);

        ShippingStrategyDemo.OrderSummary freeOrder =
                thresholdCheckout.checkout("ORDER-002", 200_000);
        check(freeOrder.shippingFeeVnd() == 0, "Wrong threshold free fee");
        check(freeOrder.totalVnd() == 200_000, "Wrong threshold total");
        check(thresholdRepo.saves == 1, "Must save one threshold order");

        // Fail fast before persisting data.
        expect(IllegalArgumentException.class,
                () -> flatCheckout.checkout("bad id", 150_000));
        expect(IllegalArgumentException.class,
                () -> flatCheckout.checkout("ORDER-003", -1));
        check(flatRepo.saves == 1, "Invalid input must not save");

        // A Strategy violating the contract must be caught.
        ShippingStrategyDemo.CheckoutService broken =
                new ShippingStrategyDemo.CheckoutService(
                        subtotal -> -1, flatRepo);
        expect(IllegalStateException.class,
                () -> broken.checkout("ORDER-004", 1_000));
        check(flatRepo.saves == 1, "Negative fee must not be saved");

        // Total overflow must be rejected before side effects.
        expect(ArithmeticException.class,
                () -> flatCheckout.checkout("ORDER-005", Long.MAX_VALUE));
        check(flatRepo.saves == 1, "Overflow must not be saved");

        expect(NullPointerException.class,
                () -> new ShippingStrategyDemo.CheckoutService(
                        null, flatRepo));

        System.out.println("All tests passed.");
    }
}
~~~

Run:

~~~bash
javac ShippingStrategyDemo.java ShippingStrategyDemoTest.java
java ShippingStrategyDemoTest
~~~

The tests need no Spring context, real connection, or mock framework. Testability comes from the **injectable contract** and separating pure computation from persistence side effects.

## 6. Choose Strategy at Startup or Per Request?

**Constructor-injecting a fixed Strategy** is a good choice when the policy is decided at startup or for a specific service instance.

For example, the application selects the `threshold` policy from validated configuration and builds a single `CheckoutService`. Every call on that service uses the same policy until a new service is created.

However, there are cases where **the policy varies per call**: sales channel, promotional campaign, contract tier, or a tenant's validated policy. In that case, do not mutate a singleton's `shippingPolicy` field before each request. That turns a per-request choice into **shared mutable state**, making it easy for request A to accidentally use request B's policy.

One approach is to pre-build multiple services per configuration and route at the input boundary:

~~~java
// Java 11 example; place in CheckoutRouter.java in the same demo directory.
import java.util.Map;
import java.util.Objects;

enum ShippingMode {
    STANDARD,
    PROMOTION
}

final class CheckoutRouter {
    private final Map<ShippingMode, ShippingStrategyDemo.CheckoutService>
            services;

    CheckoutRouter(ShippingStrategyDemo.OrderRepository repository) {
        Objects.requireNonNull(repository, "repository");
        this.services = Map.of(
                ShippingMode.STANDARD,
                new ShippingStrategyDemo.CheckoutService(
                        new ShippingStrategyDemo.FlatFeePolicy(15_000),
                        repository),
                ShippingMode.PROMOTION,
                new ShippingStrategyDemo.CheckoutService(
                        new ShippingStrategyDemo.FreeFromThresholdPolicy(
                                25_000, 200_000),
                        repository));
    }

    ShippingStrategyDemo.OrderSummary checkout(
            ShippingMode mode, String orderId, long subtotalVnd) {
        Objects.requireNonNull(mode, "mode");
        ShippingStrategyDemo.CheckoutService service = services.get(mode);
        if (service == null) {
            throw new IllegalArgumentException("Unsupported mode");
        }
        return service.checkout(orderId, subtotalVnd);
    }
}
~~~

Here, `Map<ShippingMode, CheckoutService>` has the job of **routing by a typed business key**. This differs from letting business code call a general-purpose container's `getBean(String)` for arbitrary dependencies.

Another option is **method injection**: passing the selected `ShippingPolicy` into each service call. This option fits when the policy is genuinely per-operation data and the caller is already authorized to decide; in exchange, the use-case API must clearly express selection authority and responsibility.

**Security and correctness note:** Do not trust a client-supplied string by default to enable a promotional policy or lower shipping fee. If the mode depends on permissions, contracts, or customer segments, select it from authenticated/validated data and domain policy. Strategy is a way to execute a policy, not a replacement for determining **who is allowed to use which policy**.

## 7. How Should Strategy, Factory, and Provider Combine?

**Strategy** describes how to execute an algorithm. **Factory** creates objects on demand. **Provider** supplies a dependency at the time of use (either creating a new one or returning a scoped instance). **DI** connects these roles.

| Need | Combination approach | Example |
| --- | --- | --- |
| One shared immutable policy | Create Strategy in composition root, constructor-inject into service | `FreeFromThresholdPolicy` |
| Choose one of several pre-built policies | Inject a typed registry/router or build multiple services | `CheckoutRouter` by `ShippingMode` |
| Policy parameters known only when operation starts | Inject a dedicated factory creating Strategy/config for the operation | `policyFactory.forContract(contractId)` |
| Strategy holds mutable state private to one task | Factory creates a fresh Strategy per task, manages scope | Calculation session with its own buffer |
| Strategy uses a short-lived session while service is long-lived | Inject properly scoped factory/provider, do not retain session long-term | Strategy accessing per-request resources |

Do not use `Supplier<ShippingPolicy>` expecting by default that every `get()` creates a new instance; the `Supplier<T>` interface specifies neither caching, scope, nor ownership. When lifecycle matters, **explicitly document the contract**: does `createForTask(...)` create a new instance, does the product need closing, and who manages it?

### Stateful Policies: Distinguish Configuration from Request State

The two Strategies in the example hold `final` integer fields, unmodified after construction. They are candidates to be shared across many calls (when their other dependencies are also suitable).

Conversely, a Strategy storing `currentUserId`, the cart being calculated, or a transaction in a field cannot safely be shared across requests by default. In such cases, a better design is usually to:

- Pass request data into `feeFor(...)` as a parameter or value object.
- Or instantiate a Strategy per request/task if it genuinely needs dedicated state.
- Never mutate a shared singleton field per request hoping `volatile` will bind the right data to each request.

**Scope** is a decision independent of the Strategy algorithm, yet it directly affects correctness when using DI.

## 8. Contract Conditions for Strategies to Truly Be Interchangeable

For one Strategy to substitute for another, matching method signatures are **not enough**. The following conditions must have consistent meaning:

| Aspect | Example contract for `ShippingPolicy` |
| --- | --- |
| Input | `subtotalVnd` represents merchandise amount in VND, must be positive |
| Output | Shipping fee in VND, non-negative |
| Behavior | Only calculates fee, does not save orders or send notifications |
| Side effects | None in this example |
| Exceptions | Invalid inputs rejected with `IllegalArgumentException` |
| Scope | Reusable if the implementation holds no per-request mutable state |
| Domain constraints | Does not grant discounts violating validated rules |

If a new Strategy returns a percentage as `0.1` while the service interprets it as **10 VND**, substitution will fail despite identical interfaces. If a Strategy writes to the database inside `feeFor`, the service may accidentally trigger duplicate side effects when estimating fees. Express these expectations in API documentation and contract tests.

A suite of **contract tests** can be applied to all implementations—for example, non-positive inputs must be rejected, results must be non-negative, and no side effects occur. Strategy-specific tests then verify concrete fee values and boundaries.

The **Open/Closed Principle** is often cited with Strategy: a new algorithm can be added without modifying the consumer. However, adding a new policy still requires **registering/selecting** it in the composition root, registry, or configuration. “Not modifying the consumer” does not mean “not modifying any code or config at all.”

## 9. Where Should the Policy Selection Decision Live?

Three common locations:

**(1) Composition root:** selection based on environment, profile, or deployment configuration. This is a good place if the entire application uses one fixed policy. Do not let use cases read environment variables directly.

**(2) Application service/coordinator:** selection based on business rules that may vary per request. The selection step must validate inputs and permissions appropriately, then invoke the routed Strategy or service.

**(3) Dedicated factory/registry:** if selection is complex, it can be encapsulated in a contract such as `ShippingPolicySelector` accepting `ContractType` or `ShippingMode`. The registry should be scoped strictly to the needed domain rather than becoming a service locator for fetching arbitrary beans.

~~~mermaid
flowchart TD
    Start["Receive policy selection requirement"] --> Decision{"Fixed policy per instance?"}
    Decision -->|"Yes"| Root["Composition root selects Strategy"]
    Decision -->|"No"| Runtime{"Depends on per-task data?"}
    Runtime -->|"Yes"| Select["Coordinator/registry selects from valid data"]
    Runtime -->|"Unclear"| Simplify["Revisit: are multiple Strategies really needed?"]
    Root --> Inject["Constructor injection into Context"]
    Select --> Route["Choose properly scoped service/Strategy"]
    Inject --> Execute["Invoke behavior via contract"]
    Route --> Execute
~~~

What to avoid is not every `if`, but **placing algorithm variation in the wrong place**. A short `if` branch in the composition root to select a Strategy does not undermine the pattern's benefits; on the contrary, it makes the choice explicit.

## 10. What Can a DI Container Automate?

Suppose you later adopt Spring. You can define Strategies as `@Bean` methods and use `@Qualifier` to specify which implementation gets injected into `CheckoutService`.

The following example **only illustrates Spring configuration** and requires the corresponding Spring libraries and environment; the plain-Java example above does not need these dependencies:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ShippingWiring {

    @Bean("flatShipping")
    ShippingStrategyDemo.ShippingPolicy flatShipping() {
        return new ShippingStrategyDemo.FlatFeePolicy(15_000);
    }

    @Bean("thresholdShipping")
    ShippingStrategyDemo.ShippingPolicy thresholdShipping() {
        return new ShippingStrategyDemo.FreeFromThresholdPolicy(
                25_000, 200_000);
    }

    @Bean
    ShippingStrategyDemo.OrderRepository orderRepository() {
        return new ShippingStrategyDemo.ConsoleOrderRepository();
    }

    @Bean
    ShippingStrategyDemo.CheckoutService checkoutService(
            @Qualifier("thresholdShipping")
            ShippingStrategyDemo.ShippingPolicy shipping,
            ShippingStrategyDemo.OrderRepository repository) {
        return new ShippingStrategyDemo.CheckoutService(
                shipping, repository);
    }
}
~~~

Both beans share the type `ShippingPolicy`, so the injection point uses the `"thresholdShipping"` qualifier to identify a specific object. To change the default policy, configuration can change without editing `CheckoutService`.

A container helps **register and resolve** the right Strategy and can manage scope/lifecycle according to the framework's mechanisms. It does **not** decide on its own whether a customer qualifies for free shipping; that remains a business rule. Nor does it automatically detect a Strategy with thread-unsafe mutable state.

Do not inject `ApplicationContext` into `CheckoutService` just to call `getBean("thresholdShipping")` on every checkout. That hides dependencies and pulls container details into the core. If dynamic selection is needed, use a typed registry/factory with a clear contract or a dedicated coordinator.

## 11. Common Design Mistakes

| Symptom | Why is it risky? | Better approach |
| --- | --- | --- |
| `CheckoutService` calls `new FlatFeePolicy(...)` itself | Consumer decides creation and swapping is hard | Create in composition root, inject via constructor |
| Per-policy logic still sits inside a `switch` in the service | Strategy pattern is purely ceremonial | Move specific algorithms into concrete strategies |
| Creating an interface and 10 classes for a rarely changing formula | Increases complexity and navigation cost | Use one configurable class if no real variation exists yet |
| Strategy reads environment variables on every calculation | Unpredictable behavior and hard to test | Configure at startup and inject value object/Strategy |
| Singleton Strategy holds `currentTenant` in a field | Cross-request data leak, captive state | Pass data per call or create scoped Strategy |
| Service swaps Strategy in a mutable field before each request | Race condition under concurrent requests | Route by parameter or create properly scoped context |
| Selecting promotional policy from unvalidated client parameter | May allow unauthorized fee calculation | Select based on validated data and rules |
| Factory/provider does not state whether it creates new or reuses | Hard to control state and resources | Document scope, ownership, and `get()/create()` behavior |
| Strategy returns negative value or wrong unit | Breaks consumer invariants | Contract tests and invariant checks at boundary |
| Every test boots the DI container | Slow and hard to isolate logic | Test Strategy/Context in plain Java, test wiring separately |
| Adding a Strategy with no way to select it | Code exists but is never used | Update composition root, registry, or bindings |
| Confusing Strategy selection with I/O error handling | Choosing right policy doesn't guarantee external adapter works | Handle runtime errors, retry/timeout, and lifecycle separately |

Note that `OrderRepository.save(...)` in the example is a separate side effect. The Strategy only computes; if saving to the repository fails, choosing the right policy does not solve business consistency or transactions.

## 12. Refactoring Workflow from Conditionals to DI + Strategy

If a service currently holds multiple fee-calculation branches, you can refactor in this order:

1. **Capture current behavior with tests**: normal values, exact threshold, below/above threshold, invalid configurations, and error conditions.
2. **Identify what actually varies**: the fee calculation algorithm, not the entire checkout flow.
3. **Define a small contract** tailored to the consumer's need: `ShippingPolicy.feeFor(subtotalVnd)`.
4. **Move each branch** into a Strategy class, keeping currency units and exception semantics consistent.
5. **Switch the service to constructor injection** and check for `null` in the constructor.
6. **Move implementation selection to the composition root**, or a coordinator/registry if selection varies per call.
7. **Run tests for each Strategy and the consumer** with a fake repository, verifying no side effects occur on invalid data.
8. **Review scope and ownership**: can the Strategy be shared, and does it hold any resources that need closing?
9. **Add wiring tests** if moving assembly into a DI container later.

Most of the value comes from **clarifying the boundary of change**, not from the number of interfaces or annotations.

### Quick Checklist Before Accepting the Design

- Is there at least one well-founded reason to treat the algorithm/policy as a variation point?
- Does the consumer invoke behavior only through the contract, or does it still know concrete Strategy classes?
- Do Strategies consistently enforce input, output, and data unit rules?
- Does the composition root or coordinator clearly define who is allowed to select which policy?
- Are all required dependencies explicitly injected and checked in the constructor?
- If a Strategy has state, is it properly scoped and concurrency-safe?
- Are there independent Strategy tests and Context tests with at least two implementations?
- Can the business code be exercised in plain Java without starting a container?

## 13. Hands-On Exercises

**Exercise 1 — Add a genuinely different policy.** Write `WeightBasedShippingPolicy` that calculates fees by weight or delivery zone. Decide whether to change the contract from `feeFor(long subtotalVnd)` to accept a `ShippingQuoteRequest` containing weight/zone. Explain why a Strategy cannot keep the exact same contract if it lacks essential data, and how to evolve the contract without leaking HTTP DTOs into the core.

**Exercise 2 — Compare two selection approaches.** Run `ShippingStrategyDemo` in `flat` and then `threshold` mode. Then write a router class keyed by `ShippingMode` like the example in section 6. Contrast the timing of selection, number of `CheckoutService` instances, and testing.

**Exercise 3 — Write a contract test.** Create a list of Strategies and test `0` input, negative input, and non-negative output. Why must concrete fee value tests remain separate from shared contract tests?

**Exercise 4 — Spot the wrong scope.** Given a Strategy with a `currentCustomerId` field updated before each call on a singleton, simulate how two requests could interleave. Fix it using a parameter or per-request Strategy creation, then explain the role of a factory/provider.

**Exercise 5 — Test dynamic selection with authorization.** One user group is not allowed to use the `PROMOTION` policy. Identify where permission checking belongs before routing to the service, and write a test proving an unauthorized request does not receive the promotional policy.

**Exercise 6 — Move to a DI container.** Declare two `ShippingPolicy` beans and use a qualifier to inject the default policy. Write a plain-Java unit test for `CheckoutService` and a separate wiring test to catch missing configuration or ambiguous candidates.

Final self-check questions: **Which Strategies are interchangeable under the same contract? Who decides which Strategy to pick, and when? How does the object graph guarantee scope and lifecycle?** Once you can answer those three questions, you have combined the **Strategy Pattern** and **Dependency Injection** deliberately: algorithms are easy to swap, business classes have minimal coupling to details, and everything is testable in plain Java before scaling up to a DI container.
