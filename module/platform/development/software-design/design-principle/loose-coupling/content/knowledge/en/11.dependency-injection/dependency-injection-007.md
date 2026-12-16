# Validating Dependencies at Initialization

Dependency injection (DI) helps a component receive required collaborators from outside rather than finding or creating them itself. However, merely passing an object into a constructor does not guarantee that the object can be used safely. A dependency may be `null`, misconfigured, incompatible with the component's requirements, have an unsuitable lifetime, or be improperly wired in the application.

If an invalid dependency is only detected after a business request runs, the error often surfaces far from the configuration point and is hard to diagnose. Validating right at initialization catches errors early, clarifies the constructor contract, and prevents an object from being constructed in a state where it cannot function properly.

In loosely coupled design, validation must be placed where it belongs: the constructor protects the object's own invariants; the composition root verifies wiring of implementations; configuration is validated at the ingestion boundary; external system readiness is assessed by dedicated operational mechanisms. After this lesson, you will be able to:

- Identify required, optional, and conditional dependencies and their validity conditions.
- Validate nulls, configuration, and invariants right at initialization time.
- Distinguish validating an object from checking external service readiness.
- Identify lifetime mismatches and DI container configuration errors.
- Design tests confirming objects are not constructed when dependencies are invalid.

## 1. Why validate dependencies at initialization?

Suppose `CheckoutService` needs a payment gateway and a tax policy:

```java
final class CheckoutService {
    private final PaymentGateway payments;
    private final TaxPolicy taxPolicy;

    CheckoutService(PaymentGateway payments, TaxPolicy taxPolicy) {
        this.payments = payments;
        this.taxPolicy = taxPolicy;
    }

    Receipt checkout(Order order) {
        Money tax = taxPolicy.calculate(order);
        return payments.charge(order.total().add(tax));
    }
}
```

The constructor accepts both parameters without validating them. If the composition root passes `null` for `payments`, the object is still constructed successfully. The error appears only later when a user checks out and the program calls `payments.charge(...)`. The stack trace then points to the checkout flow, while the actual root cause lies in initialization configuration.

A constructor should guarantee that when it returns normally, the object satisfies the preconditions needed to carry out its responsibility. If preconditions are not met, reject instantiation immediately with a clear error.

```java
final class CheckoutService {
    private final PaymentGateway payments;
    private final TaxPolicy taxPolicy;

    CheckoutService(PaymentGateway payments, TaxPolicy taxPolicy) {
        this.payments = Objects.requireNonNull(payments, "payments");
        this.taxPolicy = Objects.requireNonNull(taxPolicy, "taxPolicy");
    }
}
```

This is the minimal check for two required dependencies. It does not prove the external payment gateway is up, but guarantees the object is not constructed with `null` references in required slots.

## 2. Classify dependencies before validating

Not every constructor parameter has the same requirements. Before writing validation, determine each dependency's role.

| Dependency type | Meaning | Appropriate representation |
|---|---|---|
| Required | Component cannot fulfill its responsibility without it | Non-nullable constructor parameter; null check at initialization |
| Optional | Feature can operate when dependency is absent | `Optional<T>`, optional config type, or an intentional default implementation |
| Conditional | Required only when a feature or mode is enabled | Validate configuration condition and corresponding dependency together |
| Replaceable | Multiple implementations satisfy the same contract | Inject abstraction; run contract tests per implementation |
| Lifecycle-managed resource | Must be opened, used, and closed within a defined scope | Manage lifecycle at the owning container or factory |

For example, `PaymentGateway` is required for checkout. A `MetricsReporter` may be optional if the application still works without collecting metrics. If configuration enables payment via a second provider, the corresponding adapter and credentials become required in that mode.

Do not represent a required dependency with `null` and hope callers remember to check everywhere. Data types and constructor signatures should express requirements as clearly as possible.

## 3. Validating null references and basic conditions

For required dependencies, check for null directly in the constructor:

```java
final class OrderService {
    private final OrderRepository orders;
    private final Clock clock;

    OrderService(OrderRepository orders, Clock clock) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.clock = Objects.requireNonNull(clock, "clock");
    }
}
```

`Objects.requireNonNull` catches errors right where the object is instantiated and identifies which parameter is missing. This is much more helpful than letting a `NullPointerException` surface later inside a business method.

If the language supports nullable/non-null types, declare the intent accurately in the signature. For example, Kotlin can use `Repository` for non-nullable dependencies and `Repository?` for nullable ones. Even with static checks, still guard boundaries receiving data from Java, reflection, frameworks, or external systems.

There is no need to repeat the same null check in every method if the constructor guarantees `final` fields are non-null and the object cannot be mutated afterward. Validate at entry boundaries and protect invariants where they are owned.

## 4. Validating configuration and dependency values

A dependency object may be non-null yet still invalid. For example, a payment client might be initialized with an empty URL, negative timeout, or unsupported region code. These conditions should typically be validated in the configuration constructor or client factory.

```java
record PaymentClientConfig(URI endpoint, Duration timeout, String merchantId) {
    PaymentClientConfig {
        Objects.requireNonNull(endpoint, "endpoint");
        Objects.requireNonNull(timeout, "timeout");
        Objects.requireNonNull(merchantId, "merchantId");

        if (!endpoint.isAbsolute()) {
            throw new IllegalArgumentException("endpoint must be an absolute URI");
        }
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be greater than 0");
        }
        if (merchantId.isBlank()) {
            throw new IllegalArgumentException("merchantId must not be blank");
        }
    }
}
```

The client receives already-validated configuration:

```java
final class HttpPaymentGateway implements PaymentGateway {
    private final PaymentClientConfig config;

    HttpPaymentGateway(PaymentClientConfig config) {
        this.config = Objects.requireNonNull(config, "config");
    }
}
```

Extracting checks into a configuration type ensures every site constructing `PaymentClientConfig` enforces the same rules. The gateway constructor still checks that the required configuration is provided. Do not scatter the same validation rules across multiple services because copies tend to diverge over time.

For sensitive data like credentials, verify presence and required format without logging secret values in exceptions or logs. Error messages should indicate which configuration key or source is missing without exposing tokens or passwords.

## 5. Validating contract compatibility

A dependency does not just need to exist; it must fulfill the capability the component requires. If a service needs `PaymentGateway`, the injected implementation must honor the semantics of that contract.

In statically typed languages, constructor parameter types verify partial compatibility at compile time. However, matching types do not guarantee matching semantics. An implementation may implement an interface yet return wrong results, swallow errors, or violate atomicity guarantees.

Use contract tests to verify that implementations honor the same contract:

- Success statuses are mapped properly.
- Business errors are represented according to commitments.
- Input data is transformed accurately.
- Side effects and consistency meet requirements.

Do not check concrete class types in constructors like `if (!(gateway instanceof VendorPaymentGateway))`. That pulls implementation details into the consuming module and breaks replaceability. If a capability is genuinely required, express it in the interface or a dedicated contract type.

## 6. Validating optional dependencies explicitly

Some features can operate when a collaborator is absent. Express that clearly instead of passing `null` and scattering checks.

```java
final class OrderService {
    private final OrderRepository orders;
    private final Optional<MetricsReporter> metrics;

    OrderService(
        OrderRepository orders,
        Optional<MetricsReporter> metrics
    ) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.metrics = Objects.requireNonNull(metrics, "metrics");
    }

    void save(Order order) {
        orders.save(order);
        metrics.ifPresent(reporter -> reporter.record("order.saved"));
    }
}
```

Here `orders` is required; `metrics` is optional. `Optional` itself must not be null: the caller must pass `Optional.empty()` if there is no implementation. This clearly distinguishes "no reporter" from "forgot to supply the parameter."

If the absence of a reporter causes methods to branch excessively or obscures core behavior, an intentional empty implementation such as `NoOpMetricsReporter` can be supplied. Choose between `Optional` and no-op based on domain meaning and caller simplicity; never use no-op to mask a missing required dependency.

## 7. Validating conditional dependencies by configuration

A dependency may be required in one mode and unnecessary in another. For example, when SMS sending is enabled, the system needs `SmsGateway` and a valid sender ID configuration.

```java
record NotificationConfig(boolean smsEnabled, String senderId) {
    NotificationConfig {
        if (smsEnabled && (senderId == null || senderId.isBlank())) {
            throw new IllegalArgumentException(
                "senderId is required when SMS is enabled"
            );
        }
    }
}
```

The composition root should validate configuration and wire the corresponding dependencies properly:

```java
NotificationService createNotificationService(
    NotificationConfig config,
    EmailGateway email,
    SmsGateway sms
) {
    Objects.requireNonNull(email, "email");
    if (config.smsEnabled()) {
        Objects.requireNonNull(sms, "sms when smsEnabled=true");
    }
    return new NotificationService(config, email, sms);
}
```

In larger applications, separate configurations or two implementations per mode can avoid passing a batch of nullable dependencies. Whichever approach you choose, the condition "if feature enabled, dependency must exist" should be verified before accepting traffic.

## 8. Validate in the constructor or at the composition root?

The two places have distinct, complementary responsibilities.

| Location | Should validate | Should not take on |
|---|---|---|
| Object constructor | Required dependencies present; local parameters and configuration valid; object invariants | Finding implementations itself or validating the whole system |
| Object factory | Complex creation rules; selecting implementations; coordinating multiple parameters/configs | Repeating internal checks that already have a clear owner |
| Composition root / DI container | Bindings registered; graph instantiable; scopes/lifetimes compatible; required config present | Containing business rules of individual objects |
| Configuration boundary | Parsing and validating environment values, files, or secret references | Writing raw secrets to logs |
| Health/readiness check | Connectivity and availability of external dependencies per operational policy | Running network I/O inside every object's constructor |

Constructors should remain simple, predictable, and free of hard-to-control side effects. The composition root knows the entire dependency graph, making it suitable for verifying overall wiring. Each object still protects its own local preconditions because it may be instantiated in different places.

## 9. Fail fast without performing I/O in constructors

Fail fast means detecting invalid configuration or preconditions as close to initialization as possible. It does not mean constructors must make network calls, open live connections, or execute transactions to prove every external service is running.

For example, the constructor of `HttpPaymentGateway` can verify that the endpoint, timeout, and credential reference are structurally valid. However, calling the payment endpoint inside the constructor can:

- Make application startup depend on the network or a provider's transient state.
- Introduce hard-to-control timeouts and retries.
- Produce unintended side effects or test requests.
- Force unit tests to touch the network.
- Cause repeated object instantiations to create unwanted connections or requests.

Connectivity checks belong in health checks, readiness probes, or an explicit startup step. External services can be checked before serving traffic if operational requirements demand it, yet with dedicated timeouts, failure policies, and observability.

Distinguish:

- **Valid object:** local parameters and invariants are valid; the object can perform its role per contract.
- **Configured dependency:** implementation and configuration are properly wired.
- **Ready dependency:** the external system can currently serve requests.

These three are related but not synonymous. A client can be validly constructed even if the external server is temporarily unreachable.

## 10. Validating dependency lifetimes and scopes

DI containers typically manage object lifetimes such as singleton, scoped, or transient. Misconfiguration can cause an object to hold a reference to a dependency with a shorter lifetime.

For example, a singleton service holds a request-scoped repository. If the container allows this configuration without warning, the singleton may retain a scoped instance too long or use invalid state after the request ends.

Things to verify:

- Does the dependency live long enough relative to the object holding it?
- Does a singleton object hold per-request or per-user data?
- Are resources such as connections, streams, or transactions closed at the right time?
- Can multiple instances of a dependency be created without sharing unintended state?
- Does disposal/shutdown follow ownership order?

Use DI container scope validation if the framework supports it. If wiring manually, the composition root and factories must specify clearly who creates, holds, and closes each resource.

## 11. Circular dependencies signal a design review

Suppose `OrderService` needs `NotificationService`, and `NotificationService` also needs `OrderService`:

```mermaid
flowchart LR
    Order[OrderService] --> Notification[NotificationService]
    Notification --> Order
```

The container may fail to construct this graph, or require lazy proxies or service locators to work around the cycle. However, workarounds do not fix the underlying responsibility issue. The two services may know too much about each other, or an orchestration workflow may belong in a third component.

For example, `ConfirmOrderUseCase` can orchestrate: call `OrderService` to confirm, then publish an `OrderConfirmed` event; `NotificationHandler` receives the event and sends notifications. Then `OrderService` does not need to know `NotificationService`.

```mermaid
flowchart TD
    UseCase[ConfirmOrderUseCase] --> Order[OrderService]
    UseCase --> Event[OrderConfirmed event]
    Event --> Handler[NotificationHandler]
    Handler --> Gateway[NotificationGateway]
```

Not every circular type reference is a runtime dependency cycle, yet cycles in the dependency graph usually warrant investigation. Separating responsibilities or using events clarifies ownership better than adding a hidden dependency lookup mechanism.

## 12. Testing dependency validity

Tests should verify that errors are caught at the right boundary and valid objects work according to contract.

| Test type | What to verify | Example |
|---|---|---|
| Constructor unit test | Null required dependencies are rejected immediately | Creating `CheckoutService(null, taxPolicy)` throws an error naming `payments` |
| Configuration test | Invalid configuration values are rejected | Timeout of 0 or relative endpoint |
| Factory/composition test | Required bindings are wired | Application context initializes successfully with valid configuration |
| DI scope test | No lifetime mismatches | Container catches singleton holding a scoped dependency |
| Contract test | Implementations satisfy contract semantics | Fake and real adapters handle statuses/errors consistently |
| Readiness test | Checks external availability per policy | Health check reports status when payment provider is unreachable |

Example constructor unit test:

```java
@Test
void constructorRejectsMissingPaymentGateway() {
    assertThrows(
        NullPointerException.class,
        () -> new CheckoutService(null, new StandardTaxPolicy())
    );
}

@Test
void constructorAcceptsRequiredDependencies() {
    CheckoutService service = new CheckoutService(
        new FakePaymentGateway(),
        new StandardTaxPolicy()
    );

    assertNotNull(service);
}
```

You do not need tests for every `requireNonNull` line if the project already has conventions or static analysis, yet key object and configuration preconditions should be verified. With a DI container, an integration test booting the application context can catch missing bindings or circular dependencies.

## 13. Avoiding duplicate checks and over-defensiveness

Validation should be placed at the owning boundary, avoiding re-checking the exact same condition at every layer without reason.

- Validate configuration format at the configuration-reading boundary; constructors take already-validated config types while still checking required references.
- Protect object invariants in constructors and state-mutating methods.
- Check access permissions at security boundaries; never assume creating an object means the caller is authorized to use it.
- Verify implementation semantics with contract tests instead of `instanceof` checks inside business modules.
- Do not test network connectivity in constructors when health/readiness checks are more appropriate.

If a value can change after initialization, constructor validation is not enough. For example, a token can expire or credentials can be revoked. Those need refresh mechanisms, usage-time checks, or on-demand health checks. Do not treat one-time startup validation as a permanent guarantee.

## 14. Process for validating dependencies at initialization

When creating a new service or DI configuration, follow these steps:

1. **List dependencies.** Identify which collaborators the object needs to perform its responsibility.
2. **Classify required/optional/conditional.** Express clearly through signatures and configuration.
3. **Validate local parameters.** Check null, boundary values, format, and invariants right at initialization.
4. **Validate configuration.** Parse and verify URLs, timeouts, modes, credential references, and required options at the config boundary.
5. **Verify the wiring graph.** Verify bindings, implementations, scopes, and lifetimes at the composition root or container.
6. **Separate readiness from construction.** Use health/readiness checks for network connections and external system state.
7. **Test failure and valid cases.** Verify errors surface early with helpful messages and valid objects behave properly.
8. **Review ownership.** If services need to know or instantiate each other, revisit boundaries and circular dependencies.

## Key Takeaways

DI only supplies dependencies; it does not automatically guarantee dependencies are valid. Constructors should validate local preconditions so objects are never built in an invalid state, the composition root or container validates the graph, bindings, and lifecycles, and health/readiness checks evaluate external system availability. Classify required, optional, and conditional dependencies; emit clear errors; avoid checking concrete implementations or calling the network inside constructors. Validating in the right place catches errors close to configuration, preserves invariants, and makes swapping implementations safer.
