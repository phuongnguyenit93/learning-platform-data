# Using Functional Types for Simple Strategies When Appropriate

## Lesson Objectives

A system often has multiple ways to perform the same business step: calculating a discount, choosing how to normalize data, determining eligibility conditions, or transforming a value. If every variation is written as a class with a single method, the design can become heavy even for very small behaviors.

In Java, functional interfaces and lambda expressions allow representing behavior as a value that can be passed, stored, or replaced. This approach can produce lightweight strategies, reduce boilerplate classes, and keep dependencies clear. However, generic functional types are not always the best contract; when behavior carries state, involves multiple operations, or has distinct domain semantics, a named interface with explicit implementations is usually easier to understand.

In the Loose Coupling module, learners need to pick the right level of abstraction to swap algorithms without forcing consumers to know implementations. After this lesson, you can:

- Identify simple strategies that can be represented with functional interfaces.
- Choose `Function`, `Predicate`, `Consumer`, `Supplier`, or a named functional interface.
- Use lambdas and method references to swap implementations without changing consumers.
- Combine strategies with constructor injection and Spring configuration.
- Recognize when a full strategy class fits better than a functional type.
- Test strategies and consumers independently while avoiding hidden mutable state in lambdas.

## 1. A Strategy Is Substitutable Behavior

The Strategy pattern separates an algorithm or policy that can vary from the component that uses it. The consumer works through a contract; each strategy provides one way to fulfill that contract.

For example, a pricing service may apply different discount policies:

```java
public interface DiscountStrategy {
    BigDecimal discountFor(Order order);
}

public final class SeasonalDiscountStrategy implements DiscountStrategy {
    @Override
    public BigDecimal discountFor(Order order) {
        return order.subtotal().multiply(new BigDecimal("0.10"));
    }
}

public final class LoyaltyDiscountStrategy implements DiscountStrategy {
    @Override
    public BigDecimal discountFor(Order order) {
        return order.loyaltyPoints() >= 1000
            ? order.subtotal().multiply(new BigDecimal("0.05"))
            : BigDecimal.ZERO;
    }
}
```

The consumer depends on the abstraction:

```java
public final class PricingService {
    private final DiscountStrategy discountStrategy;

    public PricingService(DiscountStrategy discountStrategy) {
        this.discountStrategy = discountStrategy;
    }

    public BigDecimal discountFor(Order order) {
        return discountStrategy.discountFor(order);
    }
}
```

This design decouples the discount policy from `PricingService`. Yet if each strategy only performs a simple operation and holds no state of its own, creating an interface plus a class per calculation can introduce many files and boilerplate.

## 2. A Functional Interface Is a Contract for a Single Behavior

A functional interface is an interface with exactly one abstract method (SAM – Single Abstract Method). It can be implemented using a lambda expression or method reference.

```java
@FunctionalInterface
public interface DiscountPolicy {
    BigDecimal discountFor(Order order);
}
```

The `@FunctionalInterface` annotation is not required for the compiler to treat the interface as functional, but it instructs the compiler to check the intent and signals to readers that the contract has only one abstract behavior.

Strategies can be written as lambdas:

```java
DiscountPolicy seasonal = order ->
    order.subtotal().multiply(new BigDecimal("0.10"));

DiscountPolicy loyalty = order -> order.loyaltyPoints() >= 1000
    ? order.subtotal().multiply(new BigDecimal("0.05"))
    : BigDecimal.ZERO;
```

The consumer still accepts the `DiscountPolicy` contract; it does not need to know whether the strategy is a lambda, method reference, or concrete class.

### 2.1. Lambdas and Method References

A lambda expresses behavior inline:

```java
DiscountPolicy noDiscount = order -> BigDecimal.ZERO;
```

A method reference points to a method with a matching signature:

```java
DiscountPolicy memberDiscount = Order::memberDiscount;
```

The example above assumes `Order` has an instance method `BigDecimal memberDiscount()` taking `Order` as the receiver. The compiler checks whether the method reference signature matches the abstract method.

Lambdas fit when the logic is short and easy to read on the spot. Method references fit when the behavior already has a name and calling it makes the intent clearer. If a lambda has multiple branches, multiple steps, or hard-to-read business rules, place the logic in a named method or class.

## 3. Choosing Java's Standard Functional Types

The `java.util.function` package provides common functional interfaces. Choose the type that expresses the exact intent rather than using one generic type for every situation.

| Functional type | General signature | Meaning | Example |
|---|---|---|---|
| `Function<T, R>` | `R apply(T value)` | Transforms an input into an output | `Order -> InvoiceDraft` |
| `Predicate<T>` | `boolean test(T value)` | Evaluates a condition | `Order -> eligible for shipping` |
| `Consumer<T>` | `void accept(T value)` | Accepts input and performs an action | Record audit for `Order` |
| `Supplier<T>` | `T get()` | Supplies a value when invoked | Generate correlation ID |
| `UnaryOperator<T>` | `T apply(T value)` | Transforms within the same input/output type | Normalize string |
| `BiFunction<T, U, R>` | `R apply(T, U)` | Combines two inputs into a result | Calculate fee from order and region |
| `BiPredicate<T, U>` | `boolean test(T, U)` | Evaluates a condition on two inputs | Check permission by user and resource |
| `Comparator<T>` | `int compare(T, T)` | Defines ordering | Sort orders by date |

Examples:

```java
Predicate<Order> isLargeOrder = order ->
    order.subtotal().compareTo(new BigDecimal("5000000")) >= 0;

Function<Order, InvoiceDraft> toInvoice = InvoiceDraft::from;

Consumer<Order> auditOrder = order ->
    auditLog.record("ORDER_CHECKED", order.id());

Supplier<String> correlationId = idGenerator::next;

UnaryOperator<String> normalizeCode = code ->
    code.trim().toUpperCase(Locale.ROOT);
```

The function signature helps readers see the arity and direction of data. However, `Function<Order, Boolean>` is usually less clear than `Predicate<Order>` because the intent is evaluating a condition rather than an arbitrary transformation.

### 3.1. Primitive Specializations

If a function frequently processes primitive types, specializations such as `IntPredicate`, `ToIntFunction<T>`, `LongSupplier`, or `IntUnaryOperator` can be used to avoid unnecessary boxing/unboxing.

Do not optimize prematurely. Use specializations when the API or profiling shows boxing cost is significant; for typical business logic, prioritize readability.

## 4. Example: Using Function as a Transformation Strategy

Suppose a pipeline needs to convert an `Order` into structures used by different channels. A transformation function can be passed into the consumer:

```java
public final class OrderExportService {
    public <T> T export(Order order, Function<Order, T> mapper) {
        return mapper.apply(order);
    }
}
```

Transformations:

```java
Function<Order, InvoiceView> invoiceMapper = order ->
    new InvoiceView(order.id(), order.subtotal(), order.customerName());

Function<Order, ShippingLabel> shippingMapper = order ->
    new ShippingLabel(order.id(), order.shippingAddress());

InvoiceView invoice = exportService.export(order, invoiceMapper);
ShippingLabel label = exportService.export(order, shippingMapper);
```

`OrderExportService` only needs to know that the input is `Order` and the output is produced by the mapper. It does not need to import each mapper implementation.

However, if a mapper needs multiple dependencies, validation, error mapping, or complex configuration, an injected `InvoiceMapper` class can express responsibilities and lifecycle better than a long lambda.

## 5. Composing Simple Functions

One benefit of functional types is composing small behaviors into larger ones. Java provides methods such as `andThen`, `compose`, `and`, `or`, and `negate`.

### 5.1. Composing Functions

```java
Function<String, String> trim = String::trim;
Function<String, String> uppercase = value -> value.toUpperCase(Locale.ROOT);

Function<String, String> normalize = trim.andThen(uppercase);
String code = normalize.apply("  vn-hcm  ");
```

`andThen` runs the current function first and passes its result to the next function. `compose` runs the passed-in function before the current function.

### 5.2. Composing Predicates

```java
Predicate<Order> isPaid = order -> order.status() == OrderStatus.PAID;
Predicate<Order> isDomestic = order -> order.shippingCountry().equals("VN");

Predicate<Order> canUseLocalPromotion = isPaid.and(isDomestic);
```

Small conditions can be reused and combined. Note short-circuiting: `and()` does not invoke the second predicate if the first returns `false`; `or()` does not invoke the second predicate if the first returns `true`.

### 5.3. Do Not Turn Composition into Unreadable Chains

```java
Predicate<Order> eligible = isPaid
    .and(isDomestic)
    .and(order -> order.subtotal().compareTo(minimumSpend) >= 0)
    .and(order -> !order.isFraudSuspected());
```

This snippet remains readable because each condition is simple. If a chain becomes long or ordering carries business significance, name each rule or create a named policy to clarify intent.

## 6. Use Functional Types When Appropriate, Not for Every Strategy

Functional types are especially suitable when a strategy has a single operation, minimal state, and can be expressed with a simple signature.

### 6.1. Signs to Use a Functional Type

- The behavior requires only one clear operation.
- The logic is short, pure, or has minimal side effects.
- No separate lifecycle management is needed.
- Multiple related methods are not required in the same contract.
- The consumer only needs to invoke the behavior and does not need to know the implementation's identity.
- Implementations can be expressed concisely as lambdas or method references.

Examples: `Predicate<Order>` for condition checks, `Function<Order, InvoiceView>` for conversion, or `Comparator<Order>` for sorting.

### 6.2. Signs to Use a Named Interface/Class

- The behavior consists of multiple operations that must stay consistent with one another.
- Implementations hold state or need an explicit lifecycle.
- Dedicated configuration, dependencies, or resources are required.
- The contract carries important business domain semantics needing a specific name.
- Metadata such as strategy name, version, capability, or priority is needed.
- Business errors, outcomes, and side effects need to be distinguished across multiple methods.
- Logic is long, multi-branched, or needs to be documented independently.

For example, `PaymentGateway` with `authorize`, `capture`, `refund`, and `queryStatus` should not be forced into a single `Function<PaymentCommand, PaymentResult>`. Those operations have distinct semantics and need a named contract.

### 6.3. Comparing the Two Design Approaches

| Criterion | Functional type | Interface/class strategy |
|---|---|---|
| Number of behaviors | One primary behavior | Can have multiple related behaviors |
| Boilerplate | Minimal; lambdas can be used | More structural code |
| Semantics | Can feel generic if using `Function` | Can be named after the domain |
| State | Lambdas can capture state, but easily hide it | Fields and lifecycle are more explicit |
| Dependencies | Can capture or be supplied via beans | Constructors make dependencies explicit |
| Metadata | Often requires extra wrapper/record | Can be methods/fields on the strategy |
| Extensibility | Good for small, single-purpose behaviors | Good for rich collaboration protocols |

Do not create an interface class just to replace a one-line lambda if the name and semantics of the functional type are already clear. Conversely, do not use `Function<String, Object>` for a critical policy when a domain name makes the contract easier to understand and more stable.

## 7. Named Functional Types Are Often a Balanced Choice

Java allows defining custom functional interfaces. This is often a good choice when you want the conciseness of lambdas while preserving a business-meaningful name.

```java
@FunctionalInterface
public interface ShippingCostPolicy {
    Money calculate(Shipment shipment);
}
```

The consumer can inject `ShippingCostPolicy` instead of `Function<Shipment, Money>`:

```java
public final class ShippingService {
    private final ShippingCostPolicy costPolicy;

    public ShippingService(ShippingCostPolicy costPolicy) {
        this.costPolicy = costPolicy;
    }

    public Money quote(Shipment shipment) {
        return costPolicy.calculate(shipment);
    }
}
```

The implementation can still be a lambda:

```java
ShippingCostPolicy flatRate = shipment -> Money.of("VND", 30000);
```

`ShippingCostPolicy` clearly describes the purpose, while the lambda keeps the implementation brief. If the policy later needs additional behaviors, it can evolve into a regular interface and update consumers under an already-named contract.

### 7.1. Name by Role, Not by Implementation

Names such as `ShippingCostPolicy`, `OrderEligibility`, or `InvoiceMapper` describe responsibilities. Avoid names such as `Lambda1`, `FunctionImpl`, or `DefaultFunction` because they do not convey collaboration meaning.

### 7.2. Avoid Overly Generic Functional Types at Public Boundaries

`Function<Order, BigDecimal>` may be clear enough inside an internal method. But in an API shared across modules, `DiscountPolicy` can be better because it:

- publishes business meaning;
- enables documenting rules and preconditions;
- creates an extension point if the contract needs to grow;
- helps code reviews recognize a policy change rather than an arbitrary transformation.

## 8. Using Functional Strategies with Spring

Spring can manage a functional interface like any regular bean. The composition root is expressed through bean configuration; the service receives the strategy via constructor injection.

### 8.1. Registering a Strategy Bean

```java
@Configuration
public class PricingConfiguration {
    @Bean
    DiscountPolicy seasonalDiscountPolicy() {
        return order -> order.subtotal().multiply(new BigDecimal("0.10"));
    }
}
```

Inject into the service:

```java
@Service
public class PricingService {
    private final DiscountPolicy discountPolicy;

    public PricingService(DiscountPolicy discountPolicy) {
        this.discountPolicy = discountPolicy;
    }

    public BigDecimal discountFor(Order order) {
        return discountPolicy.discountFor(order);
    }
}
```

Spring creates the bean and passes it into the constructor. `PricingService` depends only on `DiscountPolicy`; it does not call `new SeasonalDiscountPolicy()`.

### 8.2. Having Multiple Strategy Beans

If there are multiple beans of the same type, injecting a single bean can fail due to an ambiguous candidate. `@Qualifier` can be used:

```java
@Configuration
public class DiscountConfiguration {
    @Bean
    @Qualifier("seasonal")
    DiscountPolicy seasonal() {
        return order -> order.subtotal().multiply(new BigDecimal("0.10"));
    }

    @Bean
    @Qualifier("loyalty")
    DiscountPolicy loyalty() {
        return order -> order.loyaltyPoints() >= 1000
            ? order.subtotal().multiply(new BigDecimal("0.05"))
            : BigDecimal.ZERO;
    }
}
```

Select a specific policy using the qualifier:

```java
@Service
public class SeasonalPricingService {
    private final DiscountPolicy policy;

    public SeasonalPricingService(@Qualifier("seasonal") DiscountPolicy policy) {
        this.policy = policy;
    }
}
```

Qualifier names are part of wiring configuration. If policy selection depends on runtime business data, do not try to use qualifiers to replace selection logic; create a resolver/registry with a clear contract.

### 8.3. Selecting Strategies by Runtime Context

Spring can inject a collection of beans of the same type, such as `Map<String, DiscountPolicy>` or `List<DiscountPolicy>`. This is a way to build a simple registry:

```java
@Service
public class DiscountPolicyRegistry {
    private final Map<String, DiscountPolicy> policies;

    public DiscountPolicyRegistry(Map<String, DiscountPolicy> policies) {
        this.policies = Map.copyOf(policies);
    }

    public DiscountPolicy require(String code) {
        DiscountPolicy policy = policies.get(code);
        if (policy == null) {
            throw new UnknownDiscountPolicy(code);
        }
        return policy;
    }
}
```

Spring uses bean names as keys in this kind of map injection. Keep bean names stable, validate keys, and avoid letting consumers arbitrarily look up any dependency in the application context. A registry should manage only a group of strategies sharing the same contract.

If selection is just two simple branches, an explicit `switch` can be easier to read than a dynamic registry. If selection rules are complex, encapsulate them in a resolver instead of scattering `Map.get()` calls across consumers.

### 8.4. Functional Beans and State

Default Spring beans usually have singleton scope. If a lambda captures a mutable object and multiple requests share it, thread-safety must be ensured.

Unsafe example:

```java
AtomicInteger counter = new AtomicInteger();
DiscountPolicy policy = order -> {
    int call = counter.incrementAndGet();
    return call % 2 == 0 ? order.subtotal().multiply(new BigDecimal("0.1")) : BigDecimal.ZERO;
};
```

Discount outcomes depend on request order and shared state, making behavior unpredictable. If state is part of the business domain, model it explicitly in a responsible service, or pass the required data into the function instead of capturing mutable state.

## 9. Dependency Injection and Function Parameters

Not every strategy needs to be registered as a bean. If a behavior applies only to a single call and is decided by the caller, passing a function as a parameter may suffice:

```java
public <T> List<T> select(
        List<T> values,
        Predicate<T> condition) {
    return values.stream().filter(condition).toList();
}
```

The caller supplies the condition:

```java
List<Order> urgent = selector.select(
    orders,
    order -> order.priority() == Priority.URGENT
);
```

In this case, the function is an input to the operation, not necessarily a long-lived dependency of a service. If a strategy is used across multiple use cases or has its own configuration/lifecycle, constructor injection and beans may be more appropriate.

## 10. Handling Exceptions and Side Effects in Functional Interfaces

Standard functional interfaces like `Function` and `Consumer` do not declare checked exceptions. If the behavior needs to call an API with checked exceptions, there are several options:

1. Handle the exception inside the lambda and translate it into an appropriate domain exception.
2. Use a custom functional interface declaring `throws`.
3. Keep the called method outside functional composition if error handling needs to be more explicit.

Example of a functional interface with a checked exception:

```java
@FunctionalInterface
public interface CheckedFunction<T, R> {
    R apply(T value) throws IOException;
}
```

Do not build a full library of `CheckedFunction`, `CheckedConsumer`, `CheckedPredicate`, and wrappers for every type when there is only one simple case. Consider where errors should be handled and keep the API small.

### 10.1. Pure Functions and Consumers with Side Effects

`Function<T, R>` is usually easy to test when it simply transforms input to output. `Consumer<T>` usually expresses an action and may produce side effects such as logging, sending messages, or persisting data.

Do not use `Function<Order, Order>` to disguise a database write action if the return value carries no transformation meaning. Use a clear action name or an interface with a method like `OrderPersister.save()`.

## 11. Limitations to Consider

Functional types reduce boilerplate, but they can make contracts less clear if misused.

- **Overly generic semantics:** `Function<A, B>` does not indicate whether it is a policy, mapper, validator, or factory.
- **Long lambdas:** multi-branch logic with side effects is hard to read when embedded in configuration.
- **State capture:** lambdas holding references to external variables/objects create hidden dependencies or thread-safety issues.
- **Hidden dependencies:** lambdas capturing repositories or clients from an outer scope instead of receiving them through a clear collaborator's constructor.
- **Checked exceptions:** standard functional types do not support checked exceptions in their signatures.
- **Lack of metadata:** needing a name, priority, version, or capability cannot be expressed by a bare function alone.
- **Harder debugging:** stack traces may display synthetic lambda or generated names; named methods/classes make breakpoints and logging clearer.
- **Overusing composition:** overly long `andThen`/`compose` chains make data flow hard to follow.

When hitting these limitations, promote the strategy to a named class, or wrap the function in a record/configuration carrying the required metadata.

## 12. Comparative Example: Calculating Shipping Fees

Suppose there are three ways to calculate fees:

- flat fee;
- free when the order reaches a threshold;
- distance-based fee.

### 12.1. Using a Functional Interface

```java
@FunctionalInterface
public interface ShippingFeePolicy {
    Money calculate(Shipment shipment);
}

ShippingFeePolicy flat = shipment -> Money.vnd(30000);

ShippingFeePolicy freeOverThreshold = shipment ->
    shipment.orderTotal().compareTo(Money.vnd(500000)) >= 0
        ? Money.vnd(0)
        : Money.vnd(30000);

ShippingFeePolicy distanceBased = shipment ->
    Money.vnd(15000 + shipment.distanceKm() * 2000);
```

The service uses a policy:

```java
public final class ShippingService {
    private final ShippingFeePolicy policy;

    public ShippingService(ShippingFeePolicy policy) {
        this.policy = policy;
    }

    public Money quote(Shipment shipment) {
        return policy.calculate(shipment);
    }
}
```

This is a good choice when each calculation has one input and one output, needs no separate state, and the logic is concise.

### 12.2. When a Strategy Class Is Needed

Suppose the distance-based fee needs to call a mapping service, cache rate tables, apply delivery zones, handle provider errors, and record metrics. Then an implementation with constructor dependencies and private helpers is easier to manage:

```java
public final class DistanceBasedShippingPolicy implements ShippingFeePolicy {
    private final DistanceClient distanceClient;
    private final ShippingRateRepository rates;

    public DistanceBasedShippingPolicy(
            DistanceClient distanceClient,
            ShippingRateRepository rates) {
        this.distanceClient = distanceClient;
        this.rates = rates;
    }

    @Override
    public Money calculate(Shipment shipment) {
        int distance = distanceClient.distanceKm(
            shipment.origin(), shipment.destination());
        ShippingRate rate = rates.findFor(shipment.region());
        return rate.baseFee().plus(rate.perKm().multiply(distance));
    }
}
```

This class still implements the same `ShippingFeePolicy`, so the consumer does not change. Lambdas are used for simple variants and classes for variants with structure, dependencies, or dedicated logic.

## 13. Testing Functional Strategies and Consumers

A functional strategy can be tested like a function: pass input and assert output. Consumers can be tested using a fake lambda or a real strategy depending on the test goal.

### 13.1. Unit Testing a Policy

```java
class FreeOverThresholdPolicyTest {
    private final ShippingFeePolicy policy = shipment ->
        shipment.orderTotal().compareTo(Money.vnd(500000)) >= 0
            ? Money.vnd(0)
            : Money.vnd(30000);

    @Test
    void waivesFeeAtThreshold() {
        Shipment shipment = shipmentWithTotal(Money.vnd(500000));

        assertEquals(Money.vnd(0), policy.calculate(shipment));
    }
}
```

Tests should cover boundary conditions, invalid data, and critical business cases. For monetary calculations, use decimal/value object types rather than `double` to avoid representation rounding errors.

### 13.2. Testing a Consumer with a Fake Strategy

```java
@Test
void usesInjectedPolicy() {
    ShippingFeePolicy fixed = shipment -> Money.vnd(42000);
    ShippingService service = new ShippingService(fixed);

    assertEquals(Money.vnd(42000), service.quote(sampleShipment()));
}
```

This test confirms `ShippingService` uses the injected contract and does not select a concrete implementation on its own.

### 13.3. Spring Context Tests

If strategies are registered as beans, verify:

- required beans are created;
- qualifiers or bean names select the right implementation;
- when multiple candidates exist, configuration is unambiguous;
- singleton strategies do not hold per-request mutable state;
- registries fail clearly when a policy code does not exist.

There is no need to test Spring container internals. Focus on the wiring and strategy selection that the application relies on.

## 14. Decision Process

1. **Identify what can vary:** which algorithm, rule, or transformation needs to be independently replaceable?
2. **Count behaviors in the contract:** if there is only one operation, a functional interface is a candidate; if multiple related operations exist, consider a full interface.
3. **Check state and dependencies:** does the strategy need fields, resources, configuration, or a lifecycle?
4. **Select the functional type:** use `Predicate`, `Function`, `Consumer`, `Supplier`, or a specialized type matching the semantics.
5. **Name it if needed:** use a domain-named functional interface when standard types are too generic.
6. **Decide how it is supplied:** method parameter for per-call behavior; constructor injection for stable dependencies; Spring bean for configured and reused strategies.
7. **Keep implementation selection in the composition root:** use explicit qualifiers or registries when multiple strategies exist.
8. **Check state capture:** ensure lambdas do not unintentionally retain shared mutable state.
9. **Test separately:** test strategy behavior and test consumers with fake strategies.
10. **Re-evaluate as it grows:** promote to a strategy class when multiple behaviors, metadata, state, or lifecycles emerge.

## 15. Common Mistakes

- **Using `Function` for everything:** the contract loses semantics; choose `Predicate`, `Consumer`, or a domain type instead.
- **Using long lambdas like hidden classes:** logic becomes hard to read, hard to name, and hard to test in isolation.
- **Capturing mutable state in singleton beans:** concurrent requests can corrupt one another's results.
- **Creating a class for every one-line lambda:** increases boilerplate without adding a meaningful contract.
- **Injecting concrete implementations directly:** the consumer stays coupled to one way of doing things and is hard to substitute.
- **Omitting `@Qualifier` when multiple beans share a type:** Spring cannot select a unique candidate.
- **Using qualifiers for runtime logic decisions:** configuration wiring gets mixed with business decisions.
- **Letting consumers query `ApplicationContext`:** turns the container into a Service Locator and hides dependencies.
- **Confusing function composition with major business workflows:** long function chains should be named or encapsulated.
- **Ignoring checked exceptions and side effects:** standard functional types may fail to express errors or responsibilities completely.
- **Not testing the boundary:** testing only the lambda without confirming the consumer actually uses the injected strategy.

## 16. Self-Assessment Checklist

- [ ] Does the strategy have exactly one primary behavior and a simple signature?
- [ ] Does a standard functional interface express the intent accurately?
- [ ] If using `Function<T, R>`, are the semantics clear enough, or would a domain-specific functional interface be better?
- [ ] Is the lambda short, readable, and free of dangerous mutable state capture?
- [ ] Does the behavior need dedicated dependencies, a lifecycle, or metadata?
- [ ] If there are multiple related operations, would a full strategy interface/class be more appropriate?
- [ ] Does the consumer receive the strategy via constructor or method rather than creating the implementation itself?
- [ ] Does Spring wiring use clear bean names/qualifiers when multiple strategies exist?
- [ ] Is runtime data-driven strategy selection encapsulated in a suitable resolver/registry?
- [ ] Do unit tests cover both the strategy and the consumer independently?
- [ ] Has thread-safety been checked if a functional bean is shared?

Functional types are a concise way to represent strategies when behavior is simple, has a single operation, and needs no dedicated structure. Choose a standard type with matching semantics or define a domain-named functional interface, then supply it via constructor injection, method parameter, or Spring bean depending on its lifecycle. When a strategy needs state, multiple behaviors, dependencies, or metadata, moving to a named class makes the contract clearer. The goal is to keep consumers depending only on required behavior so implementation changes do not trigger unrelated changes.
