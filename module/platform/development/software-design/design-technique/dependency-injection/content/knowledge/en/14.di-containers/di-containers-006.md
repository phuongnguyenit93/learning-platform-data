# Graph Validation, Missing Components, and Ambiguous Registrations

In the **DI Containers** chapter of the **Dependency Injection** module, moving from **constructor injection in plain Java** to a **DI container** changes how an application wires objects. Previously, the composition root called `new` and passed each dependency. With a container, we declare or register how components are created; the container handles **finding, selecting, creating, and connecting** dependencies according to its rules.

This raises an important question: **How do we know the object graph can be assembled consistently?** A service may ask for an unregistered component; an interface may have too many matching implementations; two constructors may depend on each other; or a singleton may accidentally retain a request-scoped resource.

*Dependency graph validation* is how we detect such mistakes as close to startup or configuration testing as possible. This remains a lesson on **DI and Inversion of Control (IoC)**: code using dependencies does not have to locate objects itself, yet the person configuring the graph must ensure every required dependency has a valid selection and compatible lifecycle.

After this lesson, you will be able to:

- Draw and read a dependency registration graph by **contract, implementation, qualifier, and scope**.
- Distinguish **missing components**, **ambiguous registrations**, **dependency cycles**, and **lifecycle mismatches**.
- Identify when a container can validate the graph and which errors surface only at runtime.
- Design explicit implementation selection at the **composition root** instead of relying on accidental registration order.
- Write a small graph-model validator in **plain Java 11** and test error cases without depending on a framework.
- Translate these principles to real DI container configuration without confusing configuration validation with behavioral testing.

## 1. What Does a Container Validate?

Suppose a car-rental application has `CheckoutService` depending on `PricingPolicy` and `BookingRepository`:

```java
interface PricingPolicy {
    long quote(int days);
}

interface BookingRepository {
    void save(String bookingId, long amount);
}

final class CheckoutService {
    private final PricingPolicy pricing;
    private final BookingRepository bookings;

    CheckoutService(PricingPolicy pricing, BookingRepository bookings) {
        this.pricing = java.util.Objects.requireNonNull(pricing);
        this.bookings = java.util.Objects.requireNonNull(bookings);
    }
}
```

The constructor expresses two required dependencies. A composition root written in plain Java supplies instances directly. With a container, equivalent information resides in **definitions/registrations** (*registration, binding, bean definition*) and resolution rules:

| Question | What Must Be Determined |
| --- | --- |
| Is `CheckoutService` registered? | Whether a valid instantiation path or factory exists |
| Which implementation provides `PricingPolicy`? | Whether at least one candidate matches the required contract and qualifier |
| Do multiple `PricingPolicy` beans match? | Whether an explicit selection rule avoids ambiguity |
| Can `BookingRepository` be constructed? | All dependencies **of the repository itself** must also resolve |
| Is there a cycle in the constructor chain? | Whether a valid creation order or design-approved mechanism exists |
| Are scopes compatible? | Whether a long-lived object improperly holds a per-request object |
| Are created resources closed on time? | Whether an owner and shutdown mechanism exist for pools, clients, and executors |

**Note:** there is no single validation rule across all DI containers. Containers may rely on annotations, configuration files, module registrations, reflection, or build-time generated code. Some errors are caught at compile/build time, some at startup, and some only when a specific object-creation branch is exercised. Read the behavior of your specific framework and version.

### 1.1. Two Related Graphs That Are Not Identical

- **Declaration graph:** describes which types/contracts each definition can provide and which dependencies it needs.
- **Runtime instance graph:** shows which concrete instances are created, shared, and holding references to which other instances.

A `BookingRepository` definition registered as request-scoped can produce multiple instances across different requests. A provider may not instantiate anything until invoked. Thus, validating the declaration graph catches many configuration errors, yet **does not by itself prove all runtime behavior**.

## 2. Three Common Errors: Missing, Ambiguous, and Cyclic

### 2.1. Missing Dependency

Initial graph:

```mermaid
flowchart TD
    Root["Composition root / DI container"] --> Checkout["CheckoutService"]
    Checkout --> Pricing["PricingPolicy → WeeklyPricing"]
    Checkout --> Repo["BookingRepository"]
    classDef missing stroke:#c44,stroke-width:2px,stroke-dasharray:5 3
    class Repo missing
```

`CheckoutService` requests `BookingRepository`, yet no matching definition exists. If the repository is a required dependency, the container lacks enough information to construct the service.

Items to verify:

1. **Right type and qualifier?** Was `BookingRepository` registered, or only another contract with a similar name?
2. **Within the current container's scope?** A configuration module might not have been imported/scanned/enabled.
3. **Environment conditions?** The definition may have been excluded by a profile, feature flag, or conditional config.
4. **Right generics?** `Repository<Booking>` and `Repository<Customer>` cannot casually be treated as the same binding.
5. **Using an optional dependency for required behavior?** Without a repository, the booking use case cannot save orders, so it should not quietly succeed.

Fix by **registering an appropriate adapter** or adjusting the constructor contract to reflect actual needs. Do not call `new JdbcBookingRepository(...)` inside `CheckoutService` just to work around a container error; that destroys the DI boundary.

### 2.2. Ambiguous Dependency

Suppose there are two pricing policies:

```java
final class StandardPricing implements PricingPolicy {
    @Override
    public long quote(int days) { /* ... */ return 0L; }
}

final class WeeklyPricing implements PricingPolicy {
    @Override
    public long quote(int days) { /* ... */ return 0L; }
}
```

The snippet above only illustrates two implementations; the complete runnable Java example in section 5 has actual formulas. If a constructor simply requests `PricingPolicy` and the container finds **multiple equally eligible candidates**, it cannot deduce whether the business intends standard or promotional pricing.

```mermaid
flowchart TD
    Checkout["CheckoutService<br/>needs PricingPolicy"] --> Need["PricingPolicy"]
    Need --> Standard["StandardPricing"]
    Need --> Weekly["WeeklyPricing"]
```

Intentional ways to resolve this:

- **Qualifier/identifier:** the wiring layer explicitly requests the `weekly` or `standard` policy.
- **Explicit default selection:** use primary/default mechanisms when consistent with container rules, backed by a business rationale.
- **Change the contract:** if the application needs both policies simultaneously, inject a collection or selector with a clear selection contract instead of asking for a single `PricingPolicy`.
- **Remove redundant registrations:** if only one policy is valid in the current environment, configure ineligible definitions so they do not participate in resolution.

**Do not rely on registration order** if the framework does not guarantee that order determines the candidate. Nor should you pick an arbitrary policy just to make the container boot, since this decision directly affects business results.

### 2.3. Circular Dependency

```mermaid
flowchart LR
    Booking["BookingService"] --> Payment["PaymentService"]
    Payment --> Booking
```

If `BookingService`'s constructor requires `PaymentService` and `PaymentService`'s constructor requires `BookingService`, such a mandatory constructor graph has no straightforward bottom-up creation order. Some containers detect and reject cycles, whereas proxy/lazy mechanisms or setters in other frameworks may handle certain cases. **Being able to start the program does not mean responsibility boundaries are sound.**

In a booking-with-payment flow, the root cause may be two services co-orchestrating a single workflow. A `CheckoutCoordinator` taking both services and invoking each step explicitly usually clarifies the relationship:

```text
CheckoutCoordinator
    -> BookingService -> BookingRepository
    -> PaymentService -> PaymentGateway
```

A cycle in the **required object graph** differs from a data model holding bidirectional references (such as parent/child). Identify the graph properly before drawing conclusions.

## 3. Resolution Must Inspect Both Contract and Context

When a container looks up a dependency, a simple `type → implementation` description is often insufficient. A request can involve:

| Resolution Component | Example | Why Does It Affect the Result? |
| --- | --- | --- |
| **Contract / type** | `PricingPolicy` | Only compatible candidates can supply it |
| **Qualifier / name** | `weekly` | Selects the implementation advertised for a specific purpose |
| **Condition / profile** | Enable JDBC adapter only in production | Candidate set differs between test and production environments |
| **Generics / type parameters** | `Repository<Booking>` | Distinguishes repositories of different models |
| **Scope** | Singleton, request, prototype | Affects creation timing and validity of sharing relationships |
| **Factory / provider** | Create session per request | Creation time can be deferred, yet the contract must stay clear |
| **Precedence rules** | Primary/default per framework | Meaningful only if configured and documented transparently |

Note that **qualifiers do not share the exact same semantics across all frameworks**. For instance, Spring has `@Qualifier` and `@Primary`, whereas CDI uses its own qualifier annotations and resolution rules. Frameworks can also differ in bean names, aliases, generics, and conditional registrations. Do not apply one simplistic candidate-selection rule to every system.

### 3.1. Distinguishing Two Kinds of "Duplicate Registration"

A container may encounter:

- **Multiple different definitions providing the same interface:** this can be a valid design, yet an injection point that fails to specify a choice becomes ambiguous.
- **Two definitions colliding on the same name/key:** depending on the framework, configuration may be rejected, overridden, or handled by specific rules; what matters is observing which binding actually remains effective.

Thus, an "ambiguous registration" error is not merely having two classes implementing an interface. You must examine the **injection point** and the **effective candidate set** in the exact environment.

## 4. When Are Errors Caught: Compile Time, Startup, or Runtime?

Some containers or tools can validate the graph at build/compile time. Many containers validate during context initialization; however, lazily created beans, providers, runtime conditions, or rarely invoked call paths can delay failures.

| Phase | What It Catches Well | Limitations |
| --- | --- | --- |
| **Compile / build** | Type mismatches, metadata/graphs supported by static analysis tools | Does not know all configuration conditions and runtime values |
| **Startup / context creation** | Missing bindings, ambiguous candidates, many constructor cycles, activated misconfigurations | May not instantiate all lazy beans or every scope |
| **Request creation / provider call** | Errors in lazily created dependencies, request scopes, or runtime-chosen branches | Failures may happen after the system starts serving traffic |
| **Integration test** | Database connectivity, APIs, transactions, timeouts, shutdown | Covers only the configurations and scenarios actually exercised |

**Fail fast** is a good goal for required dependencies: catch misconfigurations before accepting requests. Still, never promise "if the context starts, no DI errors remain." Failures from dynamic sources or external resources still need testing and handling.

### 4.1. Booting the Exact Environment That Needs Verification

A graph succeeding under the `test` profile does not prove the `production` profile registered all required components. For example, tests use `InMemoryBookingRepository`, while production requires `JdbcBookingRepository` and `DataSource`. Production configuration might lack the data source or have an extra conflicting bean.

Independent verification with the corresponding configuration is necessary; secrets or live network resources do not strictly have to be used in unit tests, yet the **resolution paths** of required modules must be checked under the exact configuration choices.

## 5. Plain Java 11 Example: Describing and Validating a Graph Before Wiring

The following example **does not implement a DI container**. It builds a small metadata validator to show how an injection point can be **missing**, **ambiguous**, **cyclic**, or **holding an incompatible scope**. Once the model is valid, `main` still wires objects using constructor injection to highlight the role of the composition root.

### 5.1. Conventions Specific to This Validator

To keep the example concise, we use **illustrative** conventions that do not assume exact parity with Spring or CDI:

1. A definition consists of an **ID**, published type, optional qualifier, scope, and list of required dependencies.
2. A request **without a qualifier** finds **all** definitions providing the matching type. More than one candidate triggers ambiguity.
3. A request **with a qualifier** finds only definitions having that exact qualifier.
4. For a **direct instance injection** relationship, a singleton holding a request-scoped instance is treated as a scope error in the model.
5. Only definitions **reachable from the requested root** are traversed. Unreferenced definitions may remain unchecked.

In a real container, rules for qualifiers, scoped proxies, collection injection, generics, priority, and bean conditions follow the framework's documentation. The validator below only simulates the core principles.

Save to `DiGraphValidationDemo.java`; requires **Java 11 or higher**:

```bash
javac DiGraphValidationDemo.java
java DiGraphValidationDemo
```

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class DiGraphValidationDemo {
    enum Scope { SINGLETON, REQUEST }

    // Key of an injection point: type and qualifier (if any).
    static final class Need {
        final Class<?> type;
        final String qualifier;

        private Need(Class<?> type, String qualifier) {
            this.type = Objects.requireNonNull(type);
            this.qualifier = qualifier;
        }

        static Need type(Class<?> type) {
            return new Need(type, null);
        }

        static Need named(Class<?> type, String qualifier) {
            if (qualifier == null || qualifier.isBlank()) {
                throw new IllegalArgumentException("Qualifier required");
            }
            return new Need(type, qualifier);
        }

        @Override
        public String toString() {
            return type.getSimpleName()
                    + (qualifier == null ? "" : "[" + qualifier + "]");
        }
    }

    // Declarative metadata; no real factory or instance yet.
    static final class Definition {
        final String id;
        final Class<?> provides;
        final String qualifier;
        final Scope scope;
        final List<Need> dependencies;

        Definition(String id, Class<?> provides, String qualifier,
                   Scope scope, Need... dependencies) {
            this.id = Objects.requireNonNull(id);
            this.provides = Objects.requireNonNull(provides);
            this.qualifier = qualifier;
            this.scope = Objects.requireNonNull(scope);
            this.dependencies = List.copyOf(Arrays.asList(dependencies));
        }
    }

    static final class Catalog {
        private final List<Definition> definitions = new ArrayList<>();

        Catalog add(String id, Class<?> provides, String qualifier,
                    Scope scope, Need... dependencies) {
            definitions.add(new Definition(
                    id, provides, qualifier, scope, dependencies));
            return this;
        }

        List<String> validate(Need root) {
            List<String> issues = new ArrayList<>();
            inspect(root, null, new ArrayDeque<>(), new HashSet<>(), issues);
            return issues;
        }

        private void inspect(Need need, Definition parent,
                             Deque<String> active, Set<String> completed,
                             List<String> issues) {
            List<Definition> candidates = definitions.stream()
                    .filter(def -> need.type.equals(def.provides))
                    .filter(def -> need.qualifier == null
                            || need.qualifier.equals(def.qualifier))
                    .collect(Collectors.toList());

            if (candidates.isEmpty()) {
                issues.add("MISSING: " + need);
                return;
            }
            if (candidates.size() > 1) {
                String ids = candidates.stream().map(def -> def.id)
                        .collect(Collectors.joining(", "));
                issues.add("AMBIGUOUS: " + need + " -> " + ids);
                return;
            }

            Definition selected = candidates.get(0);
            if (parent != null
                    && parent.scope == Scope.SINGLETON
                    && selected.scope == Scope.REQUEST) {
                issues.add("SCOPE: " + parent.id + " -> " + selected.id);
            }
            if (active.contains(selected.id)) {
                issues.add("CYCLE: " + String.join(" -> ", active)
                        + " -> " + selected.id);
                return;
            }
            if (completed.contains(selected.id)) {
                return;
            }

            active.addLast(selected.id);
            try {
                for (Need dependency : selected.dependencies) {
                    inspect(dependency, selected, active, completed, issues);
                }
            } finally {
                active.removeLast();
            }
            completed.add(selected.id);
        }
    }

    // Contracts and an application service.
    interface PricingPolicy {
        long quote(int days);
    }

    static final class WeeklyPricing implements PricingPolicy {
        private final long dailyRate;

        WeeklyPricing(long dailyRate) {
            if (dailyRate <= 0) {
                throw new IllegalArgumentException("Invalid daily rate");
            }
            this.dailyRate = dailyRate;
        }

        @Override
        public long quote(int days) {
            if (days < 1) {
                throw new IllegalArgumentException("Invalid days");
            }
            long gross = Math.multiplyExact(dailyRate, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    static final class StandardPricing implements PricingPolicy {
        private final long dailyRate;

        StandardPricing(long dailyRate) {
            if (dailyRate <= 0) {
                throw new IllegalArgumentException("Invalid daily rate");
            }
            this.dailyRate = dailyRate;
        }

        @Override
        public long quote(int days) {
            if (days < 1) {
                throw new IllegalArgumentException("Invalid days");
            }
            return Math.multiplyExact(dailyRate, days);
        }
    }

    interface BookingRepository {
        void save(String bookingId, long amount);
        int count();
    }

    static final class MemoryBookingRepository implements BookingRepository {
        private final List<String> ids = new ArrayList<>();

        @Override
        public void save(String bookingId, long amount) {
            if (bookingId == null || bookingId.isBlank() || amount <= 0) {
                throw new IllegalArgumentException("Invalid booking");
            }
            ids.add(bookingId);
        }

        @Override
        public int count() {
            return ids.size();
        }
    }

    static final class CheckoutService {
        private final PricingPolicy pricing;
        private final BookingRepository repository;

        CheckoutService(PricingPolicy pricing, BookingRepository repository) {
            this.pricing = Objects.requireNonNull(pricing);
            this.repository = Objects.requireNonNull(repository);
        }

        long checkout(String bookingId, int days) {
            if (bookingId == null || bookingId.isBlank()) {
                throw new IllegalArgumentException("Booking ID required");
            }
            long amount = pricing.quote(days);
            repository.save(bookingId, amount);
            return amount;
        }
    }

    // Used only to build metadata for the cycle case.
    static final class NodeA {}
    static final class NodeB {}

    private static void mustHave(List<String> issues, String prefix) {
        boolean found = issues.stream()
                .anyMatch(issue -> issue.startsWith(prefix));
        if (!found) {
            throw new AssertionError("Expected " + prefix + ", got " + issues);
        }
    }

    public static void main(String[] args) {
        Need root = Need.type(CheckoutService.class);

        // A. Missing BookingRepository.
        Catalog missing = new Catalog()
                .add("checkout", CheckoutService.class, null, Scope.SINGLETON,
                        Need.named(PricingPolicy.class, "weekly"),
                        Need.type(BookingRepository.class))
                .add("weekly", PricingPolicy.class, "weekly", Scope.SINGLETON);
        mustHave(missing.validate(root), "MISSING:");
        System.out.println("Thieu thanh phan: detected");

        // B. Two PricingPolicy candidates for an unqualified injection.
        Catalog ambiguous = new Catalog()
                .add("checkout", CheckoutService.class, null, Scope.SINGLETON,
                        Need.type(PricingPolicy.class),
                        Need.type(BookingRepository.class))
                .add("weekly", PricingPolicy.class, "weekly", Scope.SINGLETON)
                .add("standard", PricingPolicy.class, "standard", Scope.SINGLETON)
                .add("memoryRepo", BookingRepository.class, null, Scope.SINGLETON);
        mustHave(ambiguous.validate(root), "AMBIGUOUS:");
        System.out.println("Dang ky mo ho: detected");

        // C. Constructor NodeA -> NodeB -> NodeA.
        Catalog cycle = new Catalog()
                .add("a", NodeA.class, null, Scope.SINGLETON,
                        Need.type(NodeB.class))
                .add("b", NodeB.class, null, Scope.SINGLETON,
                        Need.type(NodeA.class));
        mustHave(cycle.validate(Need.type(NodeA.class)), "CYCLE:");
        System.out.println("Vong phu thuoc: detected");

        // D. Singleton directly holding a request-scoped repository.
        Catalog wrongScope = new Catalog()
                .add("checkout", CheckoutService.class, null, Scope.SINGLETON,
                        Need.named(PricingPolicy.class, "weekly"),
                        Need.type(BookingRepository.class))
                .add("weekly", PricingPolicy.class, "weekly", Scope.SINGLETON)
                .add("requestRepo", BookingRepository.class, null, Scope.REQUEST);
        mustHave(wrongScope.validate(root), "SCOPE:");
        System.out.println("Scope khong phu hop: detected");

        // E. Weekly selected explicitly, all required bindings present.
        Catalog valid = new Catalog()
                .add("checkout", CheckoutService.class, null, Scope.SINGLETON,
                        Need.named(PricingPolicy.class, "weekly"),
                        Need.type(BookingRepository.class))
                .add("weekly", PricingPolicy.class, "weekly", Scope.SINGLETON)
                .add("standard", PricingPolicy.class, "standard", Scope.SINGLETON)
                .add("memoryRepo", BookingRepository.class, null, Scope.SINGLETON);
        List<String> issues = valid.validate(root);
        if (!issues.isEmpty()) {
            throw new AssertionError("Invalid graph: " + issues);
        }

        // Actual composition root of the demo: plain Java wiring.
        PricingPolicy policy = new WeeklyPricing(100_000L);
        MemoryBookingRepository repository = new MemoryBookingRepository();
        CheckoutService checkout = new CheckoutService(policy, repository);
        long total = checkout.checkout("BK-001", 7);
        if (total != 630_000L || repository.count() != 1) {
            throw new AssertionError("Incorrect checkout result");
        }
        System.out.println("Do thi hop le: " + total + " VND");
        System.out.println("Kiem thu Java thuan: PASS");
    }
}
```

Expected output:

```text
Thieu thanh phan: detected
Dang ky mo ho: detected
Vong phu thuoc: detected
Scope khong phu hop: detected
Do thi hop le: 630000 VND
Kiem thu Java thuan: PASS
```

With a daily rate of `100_000` VND, 7 days has a base price of `700_000` VND; the 10% discount policy leaves **630_000 VND**. The error cases are checked **before building the actual service**. In a real program, a container can construct and validate these definitions in place of a hand-written validator.

### 5.2. Reading the Output Accurately

| Case | Declaration Graph | Conclusion |
| --- | --- | --- |
| A | `CheckoutService → BookingRepository` has no candidates | Missing required binding |
| B | `CheckoutService → PricingPolicy` has two equal candidates | Ambiguous selection |
| C | `NodeA → NodeB → NodeA` | Constructor cycle |
| D | Singleton checkout directly holds a request-scoped repository | Invalid lifecycle relationship per the example's rules |
| E | Checkout explicitly selects `PricingPolicy[weekly]` and has a repository | Declaration graph valid under simulated rules |

The example **does not inspect Java code via reflection**, does not instantiate from definitions, and does not replace a real container. The definitions in `Catalog` are **author-declared metadata**; forgetting to add an edge in metadata will go undetected. `Catalog.validate(...)` only traverses from the specified root, and qualifier names are simple strings under the exercise's simplified rules. Real behavior of Spring/CDI must be verified inside that container itself.

## 6. Resolving Ambiguity by Keeping Decisions at the Wiring Boundary

The principle to preserve is that **consumers do not look up components themselves**:

```java
// Good dependency direction example:
final class QuoteService {
    private final PricingPolicy pricing;

    QuoteService(PricingPolicy pricing) {
        this.pricing = java.util.Objects.requireNonNull(pricing);
    }
}
```

In a plain Java application, the composition root chooses:

```java
// Illustration: WeeklyPricing is defined in section 5.
PricingPolicy pricing = new DiGraphValidationDemo.WeeklyPricing(100_000L);
// QuoteService service = new QuoteService(pricing);
```

When moving to a container, you can explicitly define a binding named `weekly` and assign it to the matching injection point. If the policy must be selected by **customer type at request time**, instead of hardcoding one bean, you can use a **`PricingPolicySelector`** or a business factory with a specific contract. In both cases, selecting the policy is intentional, not "grab the first bean."

### 6.1. Conceptual Spring Configuration Example

The snippet below **only illustrates the meaning of framework configuration**; it requires the corresponding Spring dependencies and imports, and is not part of the standalone Java 11 file in section 5:

```java
@Configuration
class PricingConfiguration {
    @Bean("weeklyPricing")
    PricingPolicy weeklyPricing() {
        return new WeeklyPricing(100_000L);
    }

    @Bean("standardPricing")
    PricingPolicy standardPricing() {
        return new StandardPricing(100_000L);
    }

    @Bean
    CheckoutService checkoutService(
            @Qualifier("weeklyPricing") PricingPolicy pricing,
            BookingRepository repository) {
        return new CheckoutService(pricing, repository);
    }
}
```

Here, `@Qualifier("weeklyPricing")` expresses the intent of the injection point. Yet the application still needs a valid `BookingRepository` bean. If missing, the **missing dependency** issue does not disappear just because `PricingPolicy` ambiguity was solved. In production code, constructor injection and configuration scan/import scopes must also be configured properly.

With CDI, qualifier syntax and bean-selection rules differ from Spring. Do not copy Spring configuration verbatim into CDI and expect identical semantics. Consult the specific container's documentation for bean discovery, qualifiers, alternatives/priority, scopes, and lifecycles.

### 6.2. When Do You Need a Collection Instead of One Bean?

If `PromotionEngine`'s job is to **apply multiple policies**, requesting a single `PricingPolicy` is the wrong model from the start. You can use a contract for a set of policies, such as an ordered `List<DiscountRule>`. Then having multiple implementations is no longer an ambiguity error: **the consumer genuinely needs multiple candidates**. Still, application order, rule conflicts, aggregation logic, and error conditions must be defined clearly.

## 7. Scope and Lifecycle Mismatches Are Also Graph Errors

Not every error comes from missing or duplicate registrations. A graph with all bindings present can still be broken due to lifecycle:

```text
SingletonCheckoutService
    -> RequestScopedBookingContext
```

If a singleton holds **one concrete instance** from request scope, it may reuse stale request data or retain the object after the scope ends. Some DI containers provide **scoped proxies** or providers to look up the current instance per request; that mechanism can be valid when designed properly. Yet adding a proxy solely to silence a warning without understanding its semantics still causes bugs.

| Component | Typically Appropriate Scope | Points to Check |
| --- | --- | --- |
| Immutable or request-stateless `PricingPolicy` | Can be singleton | Are internal dependencies safe to share? |
| Immutable `BookingSettings` | Single startup snapshot if config is fixed | When dynamic updates are needed, define provider/snapshot |
| Request-stateless `CheckoutService` | Can be reused | Does not directly hold short-lived transaction/request contexts |
| `BookingSession` or transaction | Per operation/transaction | Caller must commit/rollback and close per contract |
| Connection pool, HTTP client, executor | Usually lives as long as the application | Has clear owner and shutdown |
| Request context | Per request | Not placed into an improperly shared scope field |

**`final` and interfaces do not guarantee thread safety.** A singleton holding an `ArrayList` or a stateful connection can still cause race conditions. Check both concurrency contracts and resource ownership.

### 7.1. Valid Registration Does Not Guarantee Healthy Operation

For example, a `JdbcBookingRepository` may be constructed successfully by the container because `DataSource` is registered, yet the real database refuses connections. A `NetworkClient` may exist yet requests time out. Those are **integration/operational** errors, not missing beans. You need integration tests, health checks, and proper error handling; do not treat dependency graph validation as proof of the entire system.

## 8. How to Verify DI Configuration in a Project

A practical workflow combines **static checks, startup, unit tests, and integration tests**:

1. **Choose key roots:** web/application entry points, background workers, schedulers, and modules with distinct lifecycles.
2. **List required contracts:** read service constructors and definitions; record types, qualifiers, generics, configuration conditions, and scopes.
3. **Check candidate sets:** for each injection point, ensure there is either exactly one selection per container semantics, or a collection/selector if the consumer needs multiple implementations.
4. **Look for constructor cycles and dangerous scope relationships:** do not treat provider/lazy as the default fix for design cycles.
5. **Boot the context in tests for main configurations:** at least test, staging, and key production paths; exercise critical lazy beans or scopes if they are mandatory components.
6. **Test behavior outside the graph:** test use cases with fakes/in-memory adapters, then test real adapters against databases/APIs, transactions, and shutdown.
7. **Keep contextual error messages:** state the root, injection point, missing type/qualifier, or list of duplicate candidates for fast diagnosis.

### 8.1. Suggested Test Matrix

| Scenario | Expected at Validation Step | Expected at Runtime / Test |
| --- | --- | --- |
| Missing `BookingRepository` | Reports missing required bean/binding | Does not build a `CheckoutService` lacking a repository |
| Two valid policies, none selected | Reports ambiguity per container rules | Does not pick a policy randomly |
| `weekly` specified explicitly | Resolves the exact policy | Calculates discount pricing correctly |
| Constructor cycle A–B–A | Reports cycle or refuses direct graph construction | Coordinator/boundaries need review |
| Singleton directly holds request instance | Tooling or review reports error/warning | No data leakage across requests |
| Lazy bean missing dependency | May surface only when instantiated | Test forces instantiation of required branch |
| Valid root but database unreachable | Graph validation may still pass | Integration test must catch I/O failure |

In **plain Java**, you can test the final flow by assembling real instances and fakes at the composition root. In a **DI container**, adding a "context starts" test is useful, yet you must verify business results and failure branches too. Avoid writing hundreds of tests solely asserting every bean can be fetched via `getBean()` if they add no meaningful checks.

## 9. Quick Fixes That Easily Hide Bugs

| Practice | Why It Is Dangerous | Better Solution |
| --- | --- | --- |
| Calling `new` on an adapter inside a consumer when container reports missing | Consumer becomes tied to infrastructure, hard to test | Register the adapter at composition root/configuration |
| Slapping `@Primary` onto an arbitrary implementation | Hides business decisions, hard to spot when adding policies | Pick the policy intentionally and document why |
| Turning a required dependency into nullable/optional so context boots | Error shifts to runtime; use case may run missing functionality | Keep required dependency if capability is mandatory |
| Scattering magic bean names/strings in many places | Prone to typos, hard to refactor | Use consistent names/qualifiers at the configuration boundary |
| Enabling circular-reference allowance without analysis | Responsibility cycle stays hidden, init invariants become unclear | Extract a coordinator or shared part |
| Injecting the container/service locator into every service | Cannot tell all dependencies by reading constructors | Constructor injection via explicit contracts |
| Trusting that context startup pass means production graph passes | Different profiles, lazy beans, runtime conditions exist | Test target environments and critical creation paths |
| Assuming singleton beans are all thread-safe | Race conditions when dependencies hold state | Analyze scopes, synchronization, and ownership |
| Uncontrolled scanning of all packages/modules | Redundant registrations, candidate collisions, hard-to-explain wiring | Organize config modules and explicitly advertise bean sets |

## 10. Self-Assessment Exercises

**Exercise 1 — Missing component.** `CheckoutService` accepts `PricingPolicy` and `BookingRepository`. The container has `WeeklyPricing`, but the module containing `JdbcBookingRepository` has not been imported. What kind of error is this and where should it be fixed?

*Hint:* Missing `BookingRepository` binding in the effective configuration. Check module discovery/imports and register the adapter. Do not add `new` JDBC repository inside the service.

**Exercise 2 — Ambiguity.** `WeeklyPricing` and `StandardPricing` can both provide `PricingPolicy`, while the constructor only declares `PricingPolicy`. How do you avoid accidental selection?

*Hint:* Specify the policy via a qualifier or an appropriate selection mechanism, or design a selector if chosen per request. Ensure all implementations uphold the contract.

**Exercise 3 — Two definitions with duplicate keys.** One module registers a bean named `bookingRepo`, and another module registers the same name. Can you tell for sure which bean will be used?

*Hint:* Not without knowing the container's rules. Some systems reject duplicates, while some have override or precedence rules. Inspect the effective configuration and eliminate unintended ambiguity.

**Exercise 4 — Cycle.** `BookingService`'s constructor accepts `PaymentService`, and `PaymentService` accepts `BookingService`. Does changing one parameter to `Supplier<BookingService>` definitely fix the problem?

*Hint:* It only defers creation/access. Responsibilities may remain cyclic and errors may shift to runtime. Consider a `CheckoutCoordinator` or splitting policies/ports to fit the use cases.

**Exercise 5 — Scope.** A singleton bean directly receives a `RequestContext` instance. The startup test passes because the framework uses a proxy. Can you conclude all requests are safe now?

*Hint:* Not yet. Verify the proxy/provider resolves the right scoped context, does not access outside requests, and does not misplace mutable state. Do not infer runtime behavior solely from the container booting.

**Exercise 6 — Lazy.** A provider is only invoked when a user requests a report download. The container boots cleanly, yet the provider lacks a required dependency. What needs to be checked?

*Hint:* Write a test that forces instantiation of the dependency along the report path and inspect the corresponding configuration. Some containers will not see this error at startup.

**Exercise 7 — Valid graph but I/O failure.** `CheckoutService`, `BookingRepository`, and `DataSource` are all injected cleanly, yet the database refuses connections. Is the graph validator wrong?

*Hint:* Not necessarily. It validates dependency configuration, not live connectivity and actual transactions. Integration tests and operational observability are needed.

## 11. Checklist Before Accepting a Container Configuration

- Does every **required constructor dependency** have a matching candidate in the **right environment**?
- Do multiple implementations match? If so, is the **selection rule** explicit and business-meaningful?
- Have qualifiers/names, generics, conditional registrations, and profiles been verified against the **actual container**?
- Are there constructor cycles or responsibility cycles masked by lazy/provider injection?
- Are singletons, request scopes, transactions, and long-lived resources wired with compatible lifetimes?
- Does the composition root/configuration retain adapter-selection authority, rather than services looking up via the container?
- Are there graph-initialization tests for key configurations, including critical lazy beans / deferred dependencies?
- Are there behavioral tests in plain Java or with fake/in-memory adapters, plus integration tests against external systems?
- Do missing/ambiguous/cyclic errors contain enough information on **type, qualifier, root, and dependency path** to diagnose?

**Dependency graph validation** turns wiring mistakes into errors visible early and fixable intentionally. **Missing components** require adding bindings in the right place; **ambiguous registrations** require transparent implementation decisions; **cycles and scope mismatches** require revisiting responsibility boundaries and lifecycles. From constructor injection and composition roots in plain Java to DI containers, the consistent goal is for business code to declare exactly what it needs while the wiring layer ensures those dependencies are constructed, selected, and managed explicitly.
