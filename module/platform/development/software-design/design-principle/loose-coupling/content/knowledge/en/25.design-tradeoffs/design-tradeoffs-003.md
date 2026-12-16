# Accepting Direct Dependencies on Small, Stable Components When Appropriate

**Chapter:** Design Trade-offs  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

When learning about loose coupling, a common reaction is to create an interface for every class and route every dependency through an abstraction. That approach can be useful when implementations need to be swapped, a volatile boundary must be controlled, or a side effect needs testing. However, when applied mechanically, the system ends up with many single-implementation interfaces, forwarding layers that add no semantics, and navigation hops that make code flows hard to read.

Not every direct dependency is dangerous coupling. A class can depend directly on `UUID`, `BigDecimal`, `LocalDate`, a small value object, or a pure, stable utility without meaningfully hurting maintainability. In fact, depending directly on a concrete class can be the right choice when that class is small, has a clear responsibility, changes rarely, shares ownership, and does not need to be replaced at runtime or in tests.

What must be evaluated is **the cost and risk of the dependency**, not merely the presence or absence of an interface. A direct dependency on a volatile payment SDK can cause cascading changes; a direct dependency on an immutable `Money` type can make contracts clearer. This lesson presents criteria for recognizing small, stable components, when to accept direct dependencies, when to use ports/adapters or dependency injection, and how to avoid both extremes: locking into volatile implementations and abstracting everything.

## 1. A Direct Dependency Is Not Automatically Bad Design

A direct dependency occurs when code references and uses a concrete type rather than an abstraction owned by the caller. For example:

```java
public final class InvoiceService {
    private final MoneyFormatter formatter;

    public InvoiceService(MoneyFormatter formatter) {
        this.formatter = formatter;
    }
}
```

`InvoiceService` knows the concrete `MoneyFormatter`. That can be completely reasonable if `MoneyFormatter` is a small, pure class owned by this module, with a simple contract and no need to swap implementations. Adding `MoneyFormattingPort`, `DefaultMoneyFormatterAdapter`, and an interface just to inject a single class can increase component count without reducing real risk.

Conversely:

```java
public final class PaymentService {
    private final VendorPaymentClient client;

    public PaymentService(VendorPaymentClient client) {
        this.client = client;
    }
}
```

If `VendorPaymentClient` belongs to a vendor SDK, changes frequently, and brings its own requests/responses/exceptions, a direct dependency can tie the application layer to the provider. When swapping SDKs, testing, or changing error handling, many classes may need edits. Here, an application-owned port and a concrete adapter usually provide clear value.

The difference does not lie in `new` vs. `interface` syntax; it lies in the dependency's stability, scope of change, ownership, semantics, and substitutability.

## 2. What Makes a Component Small and Stable?

"Small" and "stable" are qualities evaluated by responsibility and context, not absolute line count.

### 2.1. Small Component

A component is usually considered small when it:

- has a single, easily described responsibility;
- has a narrow public API with few methods and few dependent types;
- does not orchestrate multiple subsystems or workflows;
- does not own large mutable state;
- can be understood and tested without bootstrapping the entire application;
- does not pull in a large dependency graph.

For example, `MoneyFormatter` only converts `Money` to a string for a locale; `EmailAddress` validates and normalizes a value; `PageWindow` represents page and size; a pure fee-calculation function can be a small component.

A 20-line class may still not be small in terms of coupling if it initializes an SDK, reads global configuration, calls a database, and orchestrates multiple services. Conversely, a longer class containing a pure algorithm with no external dependencies and a clear contract can be easy to change.

### 2.2. Stable Component

A dependency can be considered relatively stable when:

- its contract and semantics rarely change;
- changes are usually backward compatible or have clear migration paths;
- it is owned by the same team/module or has a reliable owner;
- it does not heavily depend on a volatile provider or framework;
- it does not make business decisions outside the caller's control;
- it does not introduce unexpected side effects or hidden environment dependencies.

Stability does not mean "never changes". It means the probability and impact of change are acceptable compared to the benefit of adding an abstraction.

### 2.3. Narrow API and Clear Semantics

A class with few methods where each method has complex semantics, depends on global state, or performs unclear I/O is not necessarily stable. Look at the contract, error behavior, lifecycle, concurrency, and resource ownership as well.

For example, `Currency` from Java represents currency codes and standard runtime metadata. A `PaymentProviderStatus` from an SDK can change across provider versions and carry provider-specific semantics. Both are small types in a signature, but their dependency risks differ.

## 3. Examples Commonly Suited for Direct Dependencies

Several categories of dependencies can usually be used directly without creating dedicated ports.

### 3.1. Platform Types and Stable Value Objects

Types such as `UUID`, `String`, `Instant`, `LocalDate`, `BigDecimal`, `Currency`, `URI`, or collection interfaces are part of the Java platform. They have familiar contracts and are widely used.

```java
public record InvoiceId(UUID value) {
    public InvoiceId {
        Objects.requireNonNull(value, "value");
    }
}

public record InvoicePeriod(LocalDate from, LocalDate to) {
    public InvoicePeriod {
        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(to, "to");
        if (to.isBefore(from)) {
            throw new IllegalArgumentException("to must not be before from");
        }
    }
}
```

There is no need to create `UuidPort`, `LocalDateProvider`, or `BigDecimalAdapter` just to avoid depending directly on these platform types. Create an abstraction when a real need arises, such as generating IDs via a swappable strategy or controlling time in tests.

### 3.2. Pure Value Objects Owned by the Module

A module may publish `Money`, `EmailAddress`, `PostalCode`, or `Quantity` as immutable value objects. Components within the same module can depend on them directly because they form a shared language controlled by the module.

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("currency mismatch");
        }
    }
}
```

`Money` has clear semantics, no framework dependencies, and protects its own invariants. Services can use it directly instead of passing loose `BigDecimal` and `Currency` everywhere. This is a kind of dependency that increases contract consistency.

### 3.3. Pure, Stateless Utilities

A pure formatter or converter can be a concrete class:

```java
public final class InvoiceNumberFormatter {
    public String format(long sequence) {
        if (sequence <= 0) {
            throw new IllegalArgumentException("sequence must be positive");
        }
        return "INV-%08d".formatted(sequence);
    }
}
```

This class does not read a database, make network calls, use global state, and produces the same output for the same input. If the format is a stable internal rule, injecting `InvoiceNumberFormatter` directly or instantiating it at the composition point can both be reasonable.

If formatting varies by country, tenant, or customer contract, the dependency can become a configurable policy or strategy. When multiple real variants exist, an interface or factory becomes more valuable.

### 3.4. Small Library Components with Stable Contracts

A small, well-maintained library with a narrow API and infrequent changes can be used directly. However, distinguish general-purpose platform libraries from vendor-tied SDKs. A small number of classes is not enough to conclude a library is stable.

Before depending directly, inspect release history, compatibility policy, license, ownership, transitive dependencies, and how much library types appear in the module's public API.

## 4. Example: Using a Concrete Class When No Interface Is Needed

Suppose a use case needs to normalize an internal reference code. The algorithm is simple, deterministic, performs no I/O, and is owned by the module itself.

```java
public final class ReferenceCodeNormalizer {
    public String normalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("reference is required");
        }

        return raw.strip()
            .toUpperCase(Locale.ROOT)
            .replaceAll("[^A-Z0-9-]", "");
    }
}

public final class RegisterOrderService {
    private final OrderRepository orders;
    private final ReferenceCodeNormalizer normalizer;

    public RegisterOrderService(
        OrderRepository orders,
        ReferenceCodeNormalizer normalizer
    ) {
        this.orders = orders;
        this.normalizer = normalizer;
    }

    public OrderId register(RegisterOrderCommand command) {
        var reference = normalizer.normalize(command.reference());
        var order = Order.register(reference, command.lines());
        orders.save(order);
        return order.id();
    }
}
```

`RegisterOrderService` depends directly on `ReferenceCodeNormalizer`. If there is no requirement for multiple algorithms, there is no need to create `ReferenceCodeNormalizationPort` and a default adapter that simply forwards calls.

Constructor injection remains useful because it makes dependencies visible and allows tests to pass concrete instances or subclasses/test seams if the design permits. However, injection does not mean every dependency must be an interface. A `final` concrete class can be injected directly when that is an intentional choice.

### 4.1. Testing Pure Components Directly

```java
class ReferenceCodeNormalizerTest {
    private final ReferenceCodeNormalizer normalizer =
        new ReferenceCodeNormalizer();

    @Test
    void trimsAndNormalizesReference() {
        assertThat(normalizer.normalize("  ab-123 "))
            .isEqualTo("AB-123");
    }

    @Test
    void rejectsBlankReference() {
        assertThatThrownBy(() -> normalizer.normalize("  "))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

There is no need to mock a pure formatter just to test the service. The real implementation can be used because it is deterministic, fast, and free of side effects. Use case tests focus on order registration behavior; normalizer tests focus on normalization rules.

## 5. When Does a Direct Dependency Start Becoming a Risk?

A direct dependency deserves closer scrutiny when one or more of the following signs appear:

- the dependency is an SDK/framework/provider-specific library that changes on its own release cadence;
- callers must understand the dependency's exceptions, enums, builders, or lifecycle;
- the dependency performs network, database, filesystem, or other side effects;
- the dependency holds global state, hidden singletons, or reads the environment directly;
- multiple implementations must be selected per tenant, environment, or runtime;
- tests must connect to real infrastructure just to verify a use case;
- replacing the dependency forces multiple modules or consumers to change;
- a high-level module depends on an implementation package rather than a contract it owns;
- the dependency has many consumers without a clear compatibility policy or owner.

In these cases, a port/adapter, facade, dependency injection, or module boundary can reduce the scope of change. However, choose the technique based on the root cause. An interface does not automatically stabilize a dependency if its signatures still expose SDK types.

## 6. Distinguishing Stable Dependencies from Dependencies with Side Effects

A library with a stable API can still pose testing or runtime risks if it accesses the external environment. API stability is not synonymous with determinism or absence of side effects.

| Dependency | Can the API be stable? | Has side effects/environment access? | Consideration |
|---|---|---|---|
| `LocalDate` | Yes | No | Use directly |
| `BigDecimal` | Yes | No | Use directly for decimal arithmetic |
| Pure `InvoiceNumberFormatter` | Yes if contract is controlled by module | No | Concrete dependency is usually suitable |
| `Clock.systemUTC()` | Stable API | Reads current time | Inject `Clock` to control time |
| `UUID.randomUUID()` | Stable API | Generates random values | Use directly if control is not needed; inject generator when tests/replays need determinism |
| `Files`/`Path` | Stable API | Filesystem I/O | Keep in an adapter when filesystem is a swappable/testable boundary |
| `HttpClient` | Relatively stable API | Network and timeouts | Isolate if the application should not know HTTP |
| Payment SDK | May change by provider | Network, external state, and errors | Usually placed behind a payment port/adapter |

For example, there is no need to wrap `LocalDate` just to avoid a dependency. However, if a use case calls `LocalDate.now()` directly, current time becomes a hidden input. Using `Clock` lets tests fix time and makes the time dependency explicit.

```java
public final class SubscriptionExpiryPolicy {
    private final Clock clock;

    public SubscriptionExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean hasExpired(Instant expiresAt) {
        return clock.instant().isAfter(expiresAt);
    }
}
```

Here `Clock` is a standard Java abstraction, so there is no need to create a custom `TimeProvider` unless the application needs more specialized semantics. An existing, stable abstraction can be sufficient.

## 7. Dependency Injection Does Not Require Interfaces for Every Dependency

Dependency injection is a way of providing collaborators to an object instead of letting the object look up or instantiate every dependency itself. It makes dependencies explicit and supports lifecycle control. It does not mandate that every collaborator must be an interface.

For example, Spring can inject small concrete classes:

```java
@Component
public final class InvoiceNumberFormatter {
    public String format(long sequence) {
        return "INV-%08d".formatted(sequence);
    }
}

@Service
public class InvoiceService {
    private final InvoiceNumberFormatter formatter;
    private final InvoiceRepository invoices;

    public InvoiceService(
        InvoiceNumberFormatter formatter,
        InvoiceRepository invoices
    ) {
        this.formatter = formatter;
        this.invoices = invoices;
    }
}
```

`InvoiceNumberFormatter` can be injected directly because it is a small, stateless, and stable implementation. `InvoiceRepository` can remain a port because persistence is a boundary with reasons for substitution and a need to hide database details.

### 7.1. Place Interfaces Where Substitution Is Needed

Do not create an interface just so Spring can inject it. Spring can inject concrete classes. Create an interface when:

- callers need a contract independent of implementation;
- multiple valid implementations exist;
- dependency direction should point toward the module needing the capability;
- the dependency is an external boundary needing fakes/adapters;
- callers need to control varying behavior or policies.

If there is only one implementation and no need for substitution, a concrete class can be a sufficient contract. When the need arises, an interface can be extracted based on what consumers require rather than predicting prematurely.

### 7.2. Avoid Service Locators and Hidden Dependency Initialization

Accepting a concrete dependency does not mean letting a class look up beans via `ApplicationContext`, read singletons, or initialize an SDK inside a constructor. Those practices make dependencies hard to observe and control.

Constructor injection can be used with stable concrete classes or interfaces; what matters is that dependencies are explicit and lifecycles are managed at the composition root.

## 8. Evaluating the Cost of Abstraction

A useful abstraction creates a meaningful boundary. An unnecessary abstraction adds navigation and maintenance overhead.

### 8.1. Direct Costs

- additional interfaces and implementations;
- additional mappers or adapters that only forward calls;
- additional files, packages, and DI configuration;
- need to keep contracts and implementations synchronized;
- readers must trace through more classes to understand a simple operation.

### 8.2. Indirect Costs

- interfaces can become extension points with no consumers;
- premature generic abstractions can obscure domain semantics;
- tests may mock interfaces without clear behavior;
- multiple adapter layers create more places to update when contracts change;
- the wrong abstraction can become hard to remove once many modules depend on it.

### 8.3. Benefits to Weigh

An abstraction is worthwhile when it:

- isolates a dependency with a high rate of change;
- enables swapping providers or implementations;
- defines application-owned error contracts and semantics;
- allows testing use cases without infrastructure;
- reduces the number of consumers that must coordinate when implementations change;
- establishes clear module boundaries or ownership.

Compare these benefits against the cost of creating and maintaining the abstraction. If no concrete risk or changeability need is reduced, an interface may not yet be needed.

## 9. Comparing Three Design Approaches

Suppose `OrderService` needs to normalize order codes before saving.

### 9.1. Direct Dependency on a Small Class

```java
public final class OrderService {
    private final OrderRepository orders;
    private final OrderCodeNormalizer normalizer;

    public OrderService(
        OrderRepository orders,
        OrderCodeNormalizer normalizer
    ) {
        this.orders = orders;
        this.normalizer = normalizer;
    }
}
```

Suitable when the normalizer is pure, small, stable logic owned by the module. The flow is easy to read with few intermediate classes.

### 9.2. Creating an Interface Without a Real Need

```java
public interface OrderCodeNormalizerPort {
    String normalize(String value);
}

public final class DefaultOrderCodeNormalizer
        implements OrderCodeNormalizerPort {
    public String normalize(String value) {
        // the same fixed algorithm
    }
}
```

If there is only one implementation, no variants, no external boundary, and no need for replacement in tests, this interface may only add indirection. It is not syntactically wrong, but its benefit must be justified.

### 9.3. Creating a Port When the Dependency Has Variants or a Real Boundary

Suppose order codes are issued by an external numbering service, have multiple implementations per tenant, and can time out:

```java
public interface OrderNumberGenerator {
    GeneratedOrderNumber next(OrderNumberRequest request);
}
```

This port makes sense because it expresses an application capability and hides providers, retries, error mapping, and idempotency. Different adapters can implement the contract; the use case does not need to know the implementation.

### 9.4. Comparison Table

| Criterion | Small concrete class | Interface without substitution need | Port for volatile boundary |
|---|---|---|---|
| Class count | Few | More | More by intent |
| Dependency direction | Toward concrete class | Toward interface in same module | Toward contract owned by caller/module |
| Swapping implementation | Requires editing callers if type changes | Can swap implementation | Swap adapter behind contract |
| Testing | Use real class if deterministic | Can mock, though value is questionable | Fake port to test use case |
| Primary value | Simplicity and clarity | May only add indirection | Isolates volatility and external semantics |
| When appropriate | Small, stable logic, shared ownership | Only with a concrete extension reason | SDKs, I/O, providers, or swappable capabilities |

## 10. Do Not Confuse "Stable" with "Widely Used"

A class used by many modules is not automatically stable. High fan-in can turn it into a critical contract; if the class changes without a compatibility policy, the blast radius will be large.

Evaluate:

- Is the API documented?
- Is there an owner responsible for compatibility?
- Is there semantic versioning or a deprecation policy?
- Are there contract tests or API compatibility checks?
- Do multiple implementations/versions coexist?
- Do changes require simultaneous consumer releases?

A small class shared across many modules may need to become a managed module API. Direct dependencies can still be acceptable if its API is a stable contract and the owner commits to maintaining it. Without these conditions, having many places import the class simply spreads coupling.

## 11. Cases Where Direct Dependencies Should Be Kept

A direct dependency is usually reasonable when most of the following hold:

1. **Small and clear responsibility:** the class does one easily described thing.
2. **Stable contract:** semantics rarely fluctuate and changes are controllable.
3. **Clear ownership:** the module owns the dependency or the dependency is a common platform type.
4. **No substitution need:** there are no multiple valid providers/strategies and tests can use the real implementation.
5. **Minimal side effects:** no need to manage network, database, transactions, or external resources.
6. **Narrow API:** few dependent types, not exposing frameworks or SDKs unnecessarily.
7. **Does not invert dependency direction wrongly:** does not create package cycles or make domain depend on infrastructure.
8. **Abstraction cost exceeds benefit:** adding an interface/adapter does not significantly reduce risk.

A few unmet conditions do not automatically forbid a direct dependency. Evaluate holistically and document the reasoning if it is a high-impact decision.

## 12. Cases Where an Abstraction or Adapter Should Be Created

Consider a port/adapter when:

- the dependency belongs to an external system or a swappable provider;
- APIs and error semantics change across library versions;
- callers need a business contract more stable than a technical API;
- there are multiple implementations per tenant, environment, or policy;
- timeouts, retries, idempotency, or resource lifecycles must be controlled;
- use cases need to be tested independently of I/O;
- multiple modules are importing the same implementation types;
- dependency direction must be inverted so application/domain remain unaware of infrastructure.

For example, the application layer should use `PaymentGateway` with application-owned `PaymentRequest` and `PaymentOutcome`. `StripePaymentAdapter` or another provider's adapter contains SDK types and mapping. This is a valuable abstraction because it confines provider changes to the boundary.

Do not merely rename an SDK interface to `PaymentClient` while keeping `VendorPaymentRequest` and `VendorPaymentException` in the signatures. That still leaks the dependency.

## 13. How to Assess Stability Using Evidence

Do not conclude a dependency is stable based on gut feeling alone. Inspect:

| Evidence | What to check |
|---|---|
| Change history | How often APIs/semantics changed and how breaking they were |
| Release policy | Whether semantic versioning, LTS, or compatibility guarantees exist |
| Ownership | Who reviews and takes responsibility when contracts change |
| Consumer graph | How many modules depend directly and their criticality |
| Test suite | Whether unit/contract/API compatibility tests exist |
| Migration history | How many consumers needed edits in the previous upgrade |
| Runtime behavior | Whether side effects, global state, timing, or resource lifecycles exist |
| Roadmap | Whether there are plans to switch providers or deprecate support |

If a dependency is a newly created internal class without a long history, evaluate based on ownership, API surface, responsibility, and architecture. You do not need to wait years to use a simple value object directly; conversely, do not treat a new SDK as stable simply because the code compiles today.

## 14. Testing Direct Dependencies Without Unnecessary Abstractions

A common reason cited for creating interfaces is "to make mocking easy in tests". However, not every dependency needs to be mocked.

### 14.1. Use Real Implementations for Pure Logic

Formatters, normalizers, value objects, and pure calculators are usually fast, deterministic, and easy to test directly. Using the real implementation lets tests verify real behavior instead of a mock programmed to return expected results.

### 14.2. Fake or Mock at I/O Boundaries

Repositories, HTTP clients, payment gateways, message publishers, and filesystems are boundaries that may need substitution. Use fakes/stubs to control data and errors, or integration tests when infrastructure semantics are what need verification.

### 14.3. Create Seams When a Stable Dependency Has Hidden Inputs

`Clock` is a good example: its API is very stable, yet current time is a varying input. Injecting `Clock` controls time without creating a custom abstraction. Similarly, `Supplier<UUID>` can be injected if reproducible IDs are needed in tests, even though `UUID` itself is a stable type.

### 14.4. Do Not Mock to Avoid Reading Code

If a test must mock a pure class because its behavior is unclear, the contract may need clarification or responsibilities may need splitting. Over-mocking causes tests to assert interactions between mocks rather than outcomes observed by the caller.

## 15. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Creating an interface for every class | Unnecessary indirection and files | Abstract only boundaries with a reason |
| Assuming every concrete dependency violates DIP | Misunderstands the goal of dependency inversion | Look at dependency direction, ownership, and volatility |
| Using an SDK directly because its API class is small | Provider types leak into application/domain | Evaluate semantics, errors, and release volatility |
| Treating popular libraries as unconditionally stable | Ignores compatibility and ownership | Check release policies and migration history |
| Mocking every collaborator | Brittle tests that fail to verify real behavior | Use real objects for pure logic, fakes at I/O boundaries |
| Using static/global helpers for varying inputs | Hard-to-reproduce tests, hidden environment dependencies | Inject `Clock`, generators, or needed policies |
| Creating a single-method forwarding facade | Adds a layer without hiding the dependency | Give the facade a meaningful contract or remove it |
| Instantiating dependencies inside services due to no interface | Hidden dependencies and hard-to-control lifecycles | Use constructor injection even for concrete classes |
| Keeping internal concrete classes public | Consumers may depend unintentionally | Restrict package visibility or module exports |

## 16. Decision Process for Accepting a Direct Dependency

When adding a new dependency, walk through these steps:

1. **Identify purpose:** what capability does the caller need and why?
2. **Identify owner:** does the dependency belong to the current module, the platform, or an external provider?
3. **Assess scope:** does the class have a small responsibility, narrow API, and few dependencies?
4. **Assess stability:** do its contract, semantics, and release policy change frequently?
5. **Check side effects:** does it involve I/O, global state, clocks, randomness, transactions, or resource lifecycles?
6. **Check substitution needs:** are there multiple valid implementations, strategies, or providers?
7. **Assess testing:** can the real implementation be used, or is a fake needed at the boundary?
8. **Check dependency direction:** does a direct reference create cycles or expose infrastructure to domain/application?
9. **Compare costs:** which risks will an abstraction reduce and how much indirection will it add?
10. **Choose the simplest sufficient option:** use a concrete class if stable; use a port/adapter if there is a volatile boundary or semantics to protect.
11. **Document decisions when needed:** state the rationale and conditions under which the team will revisit the choice.

A brief decision note can look like this:

```text
Dependency: InvoiceNumberFormatter
Choice: Direct concrete dependency
Reason:
  - Pure, stateless formatter owned by the invoice module.
  - Narrow API and no provider/framework types.
  - No alternative implementation or runtime selection requirement.
Verification:
  - Unit tests cover formatting and invalid input.
Revisit if:
  - Formatting becomes tenant-specific or contract-specific.
  - Multiple numbering policies must be selected at runtime.
```

## 17. Conclusion

Accepting direct dependencies on small, stable components can be good design. It keeps code flows simple, avoids unnecessary interfaces and adapters, and lets modules directly use platform types, value objects, and pure utilities with clear contracts.

Create abstractions when they protect a real boundary: volatile dependencies, side effects, substitution needs, multiple consumers, or external semantics that the application should not know. Dependency Injection can inject concrete classes; Dependency Inversion focuses on dependency direction and contract ownership, not on requiring interfaces for every class. Choose just enough indirection to reduce change risk without making the system more complex than the benefit it delivers.
