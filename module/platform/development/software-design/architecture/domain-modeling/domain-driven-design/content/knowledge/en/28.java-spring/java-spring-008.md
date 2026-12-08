# Controlling Configuration, Time, and External Dependencies When Initializing Models

In a DDD application using Java and Spring, the domain model must be initialized with valid data and policies to protect invariants. However, environment configuration, the system clock, databases, HTTP clients, and external services belong to application or infrastructure boundaries. Placing these dependencies directly inside Entities or Aggregates makes the model hard to test, hard to reuse, and tightly coupled to frameworks.

Spring provides Dependency Injection (DI), configuration binding, and bean lifecycle management to connect components. Good design clearly separates where configuration is read, where domain objects are created, how time is passed, and how external services are called. The application's **composition root** wires adapters and use cases; Application Services orchestrate behavior; Aggregates receive explicit business data and protect their own invariants.

This lesson covers managing configuration with Spring Boot, validating configuration at startup, injecting `Clock`, designing ports/adapters for external dependencies, creating Aggregates through factories, handling persistence lifecycles, and testing boundaries. The goal is for the domain model to stay independent while the application leverages the Spring ecosystem.

## 1. Distinguishing Application Configuration, Domain Policies, and Aggregate Data

Not every configurable value carries the same meaning. Before deciding where to store or inject a value, determine which category it belongs to.

| Information Kind | Example | Typical Owner |
|---|---|---|
| Deployment configuration | Database URL, broker address, API endpoint, pool size | Infrastructure/configuration |
| Security configuration | Secrets, API keys, certificates, credentials | Secret manager/environment, adapters |
| Business policy | Default reservation hold duration, approval threshold, max extension limit | Domain policy or application config converted into a domain type |
| Instance data | `expiresAt`, locked-in price, credit limit granted to an account | Aggregate/Entity/Value Object |
| Current time | `Instant` when handling a command | Application boundary read from `Clock` |
| External dependencies | Payment provider, email gateway, shipping system | Port defined on application/domain side and adapter in infrastructure |

For example, `payment.api-url` is infrastructure configuration. A default 15-minute reservation hold is a business policy that might vary by product or sales channel. The `expiresAt` of a specific reservation is data established when that reservation was created. Do not use a `reservation.ttl` property to recompute expiration every time an Aggregate is read.

### 1.1. Configuration Is Not Always Part of the Domain Model

The domain model should not read environment variables, YAML files, Spring `Environment`, or `@Value` directly. Those sources describe the deployment environment. The application layer can read, validate, and convert them into appropriate data types before calling domain behavior.

If a value directly governs a business decision, name and represent it with a semantic type. For example, `ReservationPolicy`, `ApprovalThreshold`, or `MaximumExtensionCount` is far clearer than an uncontextualized `int`.

## 2. Composition Root: Where the Application Is Wired

The composition root is where the application instantiates and connects concrete dependencies. In Spring Boot, the container typically fills this role via `@Configuration`, `@Bean`, component scanning, and constructor injection.

A responsibility diagram:

```mermaid
flowchart TD
    CFG[Spring Configuration / Environment] --> ROOT[Composition Root]
    ROOT --> APP[Application Services]
    ROOT --> PORTS[Ports / Interfaces]
    ROOT --> ADAPTERS[Infrastructure Adapters]
    ADAPTERS --> DB[(Database)]
    ADAPTERS --> EXT[External APIs / Broker]
    APP --> DOMAIN[Domain Model]
    APP --> PORTS
    APP --> TIME[Clock]
```

The composition root knows concrete implementations such as `JpaOrderRepository`, `HttpPaymentGateway`, or `Clock.systemUTC()`. The domain model does not need to know how Spring created those objects.

### 2.1. Constructor Injection Makes Dependencies Explicit

```java
@Service
public class SubmitOrderHandler {
    private final OrderRepository orders;
    private final InventoryGateway inventory;
    private final Clock clock;

    public SubmitOrderHandler(
            OrderRepository orders,
            InventoryGateway inventory,
            Clock clock) {
        this.orders = orders;
        this.inventory = inventory;
        this.clock = clock;
    }
}
```

Readers immediately see which repositories, gateways, and time source the use case requires. Constructor injection also lets tests pass fakes or a fixed clock directly.

When a class has a single constructor, Spring automatically uses it without `@Autowired` in modern Spring versions. If there are multiple constructors, specify explicitly which constructor the container must use.

### 2.2. Avoid Field Injection

```java
@Service
public class SubmitOrderHandler {
    @Autowired
    private OrderRepository orders;
}
```

Field injection hides dependencies from constructors and makes instantiating objects outside Spring harder. Unit tests have to use reflection or spin up a Spring context just to populate dependencies. Constructor injection guarantees an object cannot be created missing required dependencies.

## 3. Managing Configuration with `@ConfigurationProperties`

Spring Boot supports binding a group of properties into a Java type. This is generally cleaner and easier to validate than scattering `@Value` across many classes.

Example configuration:

```yaml
sales:
  reservation:
    default-ttl: 15m
    max-extension-count: 2
    allow-extension: true
```

A configuration type can use a record:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

@Validated
@ConfigurationProperties(prefix = "sales.reservation")
public record ReservationProperties(
        @NotNull Duration defaultTtl,
        @Min(0) int maxExtensionCount,
        boolean allowExtension
) {}
```

Registering the configuration type:

```java
@Configuration
@EnableConfigurationProperties(ReservationProperties.class)
public class ReservationConfiguration {
}
```

Alternatively, the application can use `@ConfigurationPropertiesScan` on the startup class to scan configuration types within appropriate packages.

### 3.1. Validate Configuration at Startup

A bad configuration such as a zero or negative TTL can cause use cases to misbehave. Errors should be caught at startup rather than waiting for the first request.

```java
@Validated
@ConfigurationProperties(prefix = "sales.reservation")
public record ReservationProperties(
        @NotNull Duration defaultTtl,
        @Min(0) int maxExtensionCount,
        boolean allowExtension
) {
    public ReservationProperties {
        if (defaultTtl == null || defaultTtl.isZero() || defaultTtl.isNegative()) {
            throw new IllegalArgumentException("defaultTtl must be positive");
        }
    }
}
```

Constructor validation protects even when the properties type is instantiated directly in tests or configuration code. Bean Validation annotations remain useful for structured binding errors; ensure the validation dependency is present so they execute. Exact record binding and constructor binding behavior depends on the Spring Boot version in use.

### 3.2. Use Meaningful Data Types

Prefer `Duration` for TTLs, `URI` for endpoints, `ZoneId` for time zones, and enums for constrained modes. These types catch misconfigurations earlier than arbitrary strings or integers.

Example:

```java
@ConfigurationProperties(prefix = "integration.payment")
public record PaymentProperties(
        URI baseUrl,
        Duration connectTimeout,
        Duration readTimeout
) {}
```

Factories or configuration beans can verify endpoints use permitted schemes and timeouts are positive before building HTTP clients.

## 4. Converting Configuration into Domain Policies

Do not make Aggregates depend directly on `ReservationProperties`. Properties belong to Spring Boot and may carry field names tied to deployment structure. Instead, convert required values into a domain type with clear semantics.

```java
import java.time.Duration;

public record ReservationPolicy(
        Duration defaultTtl,
        int maxExtensionCount,
        boolean extensionAllowed
) {
    public ReservationPolicy {
        if (defaultTtl == null || defaultTtl.isZero() || defaultTtl.isNegative()) {
            throw new IllegalArgumentException("defaultTtl must be positive");
        }
        if (maxExtensionCount < 0) {
            throw new IllegalArgumentException("maxExtensionCount must not be negative");
        }
    }
}
```

Convert at the composition/configuration boundary:

```java
@Configuration
public class DomainPolicyConfiguration {
    @Bean
    ReservationPolicy reservationPolicy(ReservationProperties properties) {
        return new ReservationPolicy(
                properties.defaultTtl(),
                properties.maxExtensionCount(),
                properties.allowExtension()
        );
    }
}
```

Application Services can receive `ReservationPolicy` and pass needed values into factories or Aggregate behavior. The domain model knows only the policy, not whether its source was YAML, environment variables, or a secret/configuration service.

### 4.1. Configuration Changing Over Time

If a policy changes while the application is running, decide whether existing Aggregates follow the policy from creation time or the latest policy. For example, an already-created reservation with an explicit `expiresAt` normally should not change its TTL simply because a property changed. New reservations can use the updated policy.

If business requirements demand versioned policies, store `policyVersion` or snapshot the values needed to reconstruct decisions. Do not rely on current configuration to reinterpret history without explicit rules.

## 5. Separating Technical Configuration from Business Policies

Suppose a system has:

- `payment.base-url`: where requests are sent.
- `payment.read-timeout`: technical wait limit.
- `payment.api-key`: credential.
- `payment.capture-window`: business window within which capture is allowed.

The first three belong to infrastructure. `capture-window` may be a domain policy or application policy depending on decision ownership. Do not lump everything into a single `AppConfig` and pass that object to every class.

A manageable structure:

```text
configuration/
  PaymentClientProperties.java
  ReservationProperties.java
  PaymentClientConfiguration.java
  DomainPolicyConfiguration.java

payment/
  application/
  domain/
  infrastructure/

inventory/
  application/
  domain/
  infrastructure/
```

This layout is illustrative. In large systems, integration configurations may live near their owning adapters, while business policies sit near their corresponding domain modules.

## 6. Managing Time with `Clock`

Current time is an external dependency. Do not let Entities or Aggregates call `Instant.now()` across multiple places, as that ties tests to the machine clock and can produce inconsistent timestamps within the same use case.

Register a `Clock`:

```java
@Configuration
public class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

The Application Service captures a timestamp:

```java
@Service
public class CreateReservationHandler {
    private final ReservationRepository reservations;
    private final ReservationPolicy policy;
    private final Clock clock;

    public CreateReservationHandler(
            ReservationRepository reservations,
            ReservationPolicy policy,
            Clock clock) {
        this.reservations = reservations;
        this.policy = policy;
        this.clock = clock;
    }

    public ReservationId handle(CreateReservationCommand command) {
        Instant now = clock.instant();
        Reservation reservation = Reservation.create(
                command.reservationId(),
                command.items(),
                now,
                policy.defaultTtl()
        );
        reservations.save(reservation);
        return reservation.id();
    }
}
```

The Aggregate receives `Instant now` and `Duration ttl` as explicit data. It can validate positive TTL, compute `expiresAt`, and protect invariants without knowing Spring.

### 6.1. One Timestamp for One Decision

If the same command checks a deadline, updates state, and records a Domain Event, consider reading `Clock` once and passing that same `Instant` into each step. Avoid calling `clock.instant()` multiple times when semantics demand a single consistent decision point.

### 6.2. Business Dates and Time Zones

For absolute timestamps, use `Instant`. For the current date at a branch location, use `LocalDate.now(clock.withZone(branchZone))`. Do not rely on the host server's default time zone. A calendar day is not always 24 hours; distinguish `Duration` from `Period`.

## 7. Testing Time with `Clock.fixed`

`Clock.fixed` enables testing exact time conditions without waiting on real wall-clock time:

```java
Instant fixedNow = Instant.parse("2026-06-30T09:00:00Z");
Clock testClock = Clock.fixed(fixedNow, ZoneOffset.UTC);
```

In Spring integration tests, you can supply a test `Clock` bean in test configuration. In unit tests for Aggregates accepting `Instant`, neither `Clock` nor a Spring context is needed; pass fixed values directly.

Cases worth testing:

- Immediately before the deadline.
- Exactly at the deadline.
- Immediately after the deadline.
- Valid and expired reservations.
- Month boundaries, leap years, and business time zones.
- Extensions succeeding only in permitted states.

Never use `Thread.sleep()` to wait for time to pass when `Clock` can be controlled. Tests with fixed time are faster and far less flaky.

## 8. External Dependencies Should Go Through Ports/Adapters

The domain model should not instantiate HTTP clients directly, call payment SDKs, send emails, or access Spring's `ApplicationContext`. External interactions should pass through contracts used by the application; infrastructure supplies concrete adapters.

Example:

```java
public interface PaymentGateway {
    PaymentResult authorize(AuthorizePayment request);
    RefundResult refund(RefundPayment request);
}
```

An adapter implements the contract using an HTTP client or SDK:

```java
@Component
public class HttpPaymentGateway implements PaymentGateway {
    private final PaymentHttpClient client;
    private final PaymentResponseMapper mapper;

    public HttpPaymentGateway(
            PaymentHttpClient client,
            PaymentResponseMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public PaymentResult authorize(AuthorizePayment request) {
        ProviderPaymentResponse response = client.authorize(request);
        return mapper.toDomainResult(response);
    }

    @Override
    public RefundResult refund(RefundPayment request) {
        ProviderRefundResponse response = client.refund(request);
        return mapper.toDomainResult(response);
    }
}
```

The Application Service depends on `PaymentGateway`. The Domain Aggregate does not need to know HTTP status codes, JSON fields, or which SDK the provider uses.

### 8.1. Do Not Call External Services in Aggregate Constructors

An Aggregate constructor or factory should establish valid state from already-available data. If a constructor calls a Payment Provider or loads data over the network, object creation becomes an operation with side effects that can fail due to infrastructure issues.

Instead:

1. The Application Service calls the gateway when the use case needs external data or outcomes.
2. The adapter converts responses into appropriate data types.
3. The Application Service invokes Aggregate behavior with the received data.
4. The Aggregate checks invariants and updates state.

If the process takes significant time, model a `PENDING` state and coordinate asynchronously instead of holding constructors or transactions open waiting for providers.

## 9. Translating External Models with Adapters/ACLs

Providers may use statuses, units, or terminology different from your internal domain. An Adapter or Anti-Corruption Layer translates that contract.

For example, the provider returns:

```json
{
  "transaction_state": "CAPTURED_OK",
  "provider_reference": "PX-77821"
}
```

The adapter translates it into:

```java
public enum PaymentStatus {
    AUTHORIZED,
    CAPTURED,
    DECLINED,
    REFUNDED,
    UNKNOWN
}
```

Do not let `CAPTURED_OK` spread throughout the domain model. If the provider changes its schema, mapping inside the adapter is the primary place requiring updates. Unrecognized statuses must be handled explicitly as `UNKNOWN` or contract errors—never inferred as success.

## 10. Configuring HTTP Clients and Timeouts

Connection timeouts and response read timeouts are technical configurations, not Aggregate invariants. They can be bound as `Duration` and applied when building the HTTP client.

```java
@ConfigurationProperties(prefix = "integration.payment")
public record PaymentHttpProperties(
        URI baseUrl,
        Duration connectTimeout,
        Duration responseTimeout
) {}
```

A client configuration can build the bean:

```java
@Configuration
@EnableConfigurationProperties(PaymentHttpProperties.class)
public class PaymentHttpConfiguration {
    @Bean
    WebClient paymentWebClient(
            WebClient.Builder builder,
            PaymentHttpProperties properties) {
        return builder
                .baseUrl(properties.baseUrl().toString())
                .build();
    }
}
```

The snippet above illustrates supplying the base URL. Actual timeouts must be configured on the underlying connector/client implementation (such as Reactor Netty or the chosen HTTP client); merely declaring properties does not make the client enforce timeouts.

### 10.1. Categorizing Adapter Errors

Adapters should translate technical failures into results or exceptions with clear semantics:

- Business rejection by provider.
- Authentication/authorization failure.
- Timeout or connection loss.
- Invalid response schema.
- Provider overloaded or temporarily unavailable.
- Undetermined outcome after the request may already have executed.

The Application Service decides whether to retry, reject, transition to pending, or schedule reconciliation. Do not force the domain model to catch `WebClientResponseException` or external SDK exceptions.

## 11. Idempotency When Calling External Systems

A request can time out after the provider has already applied the side effect. For payments, unprotected retries can charge twice. Applications must pass a stable idempotency key or business reference if supported by the provider.

```java
public record AuthorizePayment(
        PaymentId paymentId,
        Money amount,
        String idempotencyKey
) {}
```

The key must stay stable across retries of the same intent. Do not generate a fresh key on each retry attempt. If the provider does not support idempotency, use a merchant-reference lookup, reconciliation, or an `UNKNOWN` status check before sending a new command.

A database transaction cannot roll back money already captured by an external provider. For multi-step processes, use outbox/workers, store operation state, and coordinate with sagas.

## 12. Creating Aggregates with Factories Instead of Spring Beans

Aggregates typically have per-use-case lifecycles or are loaded from Repositories. They should not be Spring singleton beans. Spring manages stateless services and adapters; Repositories create/load Aggregates from persistence state.

A domain factory can construct new Aggregates:

```java
import java.util.Objects;

public final class Reservation {
    private final ReservationId id;
    private final List<ReservationLine> lines;
    private final Instant createdAt;
    private final Instant expiresAt;
    private ReservationStatus status;

    private Reservation(
            ReservationId id,
            List<ReservationLine> lines,
            Instant createdAt,
            Instant expiresAt) {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(createdAt, "createdAt");
        Objects.requireNonNull(expiresAt, "expiresAt");
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Reservation needs at least one line");
        }
        if (!expiresAt.isAfter(createdAt)) {
            throw new IllegalArgumentException("Expiry must be after creation");
        }
        this.id = id;
        this.lines = List.copyOf(lines);
        this.createdAt = createdAt;
        this.expiresAt = expiresAt;
        this.status = ReservationStatus.ACTIVE;
    }

    public static Reservation create(
            ReservationId id,
            List<ReservationLine> lines,
            Instant now,
            Duration ttl) {
        Objects.requireNonNull(now, "now");
        if (ttl == null || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        return new Reservation(id, lines, now, now.plus(ttl));
    }
}
```

The factory accepts required data and enforces invariants. The Application Service decides timing and applicable policy, then calls the factory. The Aggregate does not need `@Component`, `@Autowired`, or access to `Environment`.

### 12.1. When Is a Domain Factory Needed?

Use a factory when object creation involves complex rules, requires building multiple related objects, or must establish initial invariants. If a constructor is simple and clear, do not add a factory class solely for the sake of a pattern.

### 12.2. Do Not Put External Data Fetching into Factories

Domain factories should not query other Repositories, make HTTP calls, or read config files. If data is needed before creating an Aggregate, the Application Service gathers that data through ports and passes the required values to the factory.

## 13. Persistence Lifecycle and JPA

JPA has its own Entity instantiation rules. Depending on design, you can separate the domain model from persistence entities or map JPA directly onto certain domain classes.

If separated:

- Domain Aggregates use constructors/factories to enforce invariants.
- Persistence Entities serve the ORM and can have constructors meeting JPA requirements.
- Mappers translate between persistence state and domain state.
- Repositories coordinate loading, mapping, and saving.

Example layout:

```text
reservation/
  domain/
    Reservation.java
    ReservationLine.java
    ReservationRepository.java
  application/
    CreateReservationHandler.java
  infrastructure/
    JpaReservationEntity.java
    JpaReservationRepository.java
    ReservationMapper.java
```

Do not let Application Services mutate persistence fields directly while bypassing Aggregate behavior. When loading existing data, mappers or reconstitution paths must restore saved state without re-triggering creation side effects.

### 13.1. JPA Constructors Are Not Business Factories

JPA typically requires a no-arg constructor with appropriate visibility for the provider. That constructor serves hydration and should not be a public API for applications to create new Aggregates. When sharing the same class between domain and JPA, understand the provider lifecycle and avoid letting objects be used before full state is restored.

### 13.2. Do Not Emit Events or Call External Services During ORM Hydration

Loading an Aggregate from the database is not a new business action. Constructors or ORM callbacks must not send emails, call providers, or emit `OrderCreated` as if a user just created the Order. Events must be raised by business behaviors or intentional rehydration processes.

## 14. Bean Lifecycle and Startup Side Effects

Spring creates beans at startup or according to scope/lazy policies. Constructors and `@PostConstruct` should focus on setting up state and validating local configuration.

Avoid:

- Bean constructors calling external APIs to perform business transactions.
- `@PostConstruct` creating business records without idempotency.
- Application startup sending emails or charging payments.
- Singleton beans holding per-request or per-Aggregate state.
- Calling `ApplicationContext.getBean()` arbitrarily inside domain code to obtain dependencies.

If connectivity checks at startup are needed, separate health/readiness checks cleanly and account for startup behavior when dependencies are temporarily unavailable. Health checks must not trigger business side effects.

## 15. Spring Bean Scopes and Business State

Services and adapters are usually singletons because they do not retain request-specific business state. Aggregates are stateful objects typically created or loaded within a use case.

Do not mark an Aggregate as a `@Component` singleton:

```java
@Component
public class Order {
    private OrderStatus status;
}
```

Spring manages bean lifecycles by scope; multiple requests could share the same instance, causing state leaks or race conditions.

Instead, create Aggregates via factories or Repositories:

```java
Order order = Order.create(command, now, policy);
```

Prototype beans are not automatically the right way to manage Aggregate persistence either. Repositories and transactions must still explicitly govern which instance each use case loads, mutates, and persists.

## 16. Avoiding Circular Dependencies in Spring

Circular dependencies such as A needing B and B needing A are usually a sign of mixed responsibilities or misplaced orchestration.

Example:

```text
OrderService -> PaymentService -> OrderService
```

Do not solve this by default with `@Lazy` or field injection. Identify which use case orchestrates the workflow and separate responsibilities:

- Application Services coordinate steps.
- Domain Services hold rules spanning multiple domain objects.
- Events/Process Managers drive subsequent steps asynchronously when feasible.
- Ports/Adapters invert dependencies onto meaningful contracts.

If `Order` needs payment outcomes, Payment can publish an event or return a result through a contract; Payment does not need to call back into `OrderService` to mutate Order state.

## 17. Managing Secrets and Environment Configuration

URLs, timeouts, feature flags, and secrets have distinct lifecycles. Never place credentials in domain objects or commit real secrets into source config files.

Guidelines:

- Use environment variables, secret managers, or platform security mechanisms to supply credentials.
- Never log API keys, passwords, tokens, or full sensitive requests.
- Separate local, test, staging, and production configurations.
- Use safe defaults; avoid defaults that could cause production to accidentally call sandboxes or vice versa.
- Validate endpoints, timeouts, time zones, and required values at startup.
- Never let the domain model depend on Spring `Environment` or profiles.

Spring profiles are useful for selecting deployment configuration, yet should not silently alter business semantics. When business behavior differs by tenant, product, or contract, model policies explicitly.

## 18. Dynamic Configuration and Decision Consistency

Some systems allow updating configuration while running. Determine:

- Which commands after the update time receive the new configuration?
- Should an in-flight use case continue using the configuration snapshot from when it started?
- Should existing Aggregates have their deadlines/policies altered?
- Does the policy version applied need to be audited?
- Can application instances pick up updated configs at slightly different times?

For important decisions, read a policy snapshot at the start of the use case and pass it through consistently. If policies must be reconstructible later, store the version or applied values alongside the business result.

Avoid reading properties multiple times across steps of a single use case if a mid-flight config update could cause steps to apply two different policies.

## 19. Testing Configuration and Dependency Boundaries

### 19.1. Domain Model Unit Tests Without Spring

```java
@Test
void reservationUsesExplicitTtl() {
    Instant now = Instant.parse("2026-06-30T09:00:00Z");
    Reservation reservation = Reservation.create(
            reservationId(),
            List.of(aReservationLine()),
            now,
            Duration.ofMinutes(15)
    );

    assertEquals(now.plus(Duration.ofMinutes(15)), reservation.expiresAt());
}
```

Domain tests pass data and policies explicitly. `@SpringBootTest` is not needed to verify Aggregate invariants.

### 19.2. Testing Configuration Binding

Spring Boot supports testing property binding and validation. Use `ApplicationContextRunner` or a minimal test context to confirm valid configs bind properly and invalid configs prevent context startup per contract.

Cases to check:

- Missing required properties.
- Zero or negative `Duration`.
- Malformed URIs or disallowed schemes.
- Timeouts above/below operational policy limits.
- Unsupported enum/config modes.

### 19.3. Testing Application Services with Fake Ports and `Clock.fixed`

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-06-30T09:00:00Z"),
        ZoneOffset.UTC
);
PaymentGateway fakeGateway = new SuccessfulPaymentGateway();
```

Tests verify the application calls the right ports, passes idempotency keys, handles results, and persists Aggregate changes—without calling real providers.

### 19.4. Adapter Integration Tests

Test adapters separately against mock servers or appropriate sandboxes to verify:

- Request/response mapping.
- Timeouts and HTTP errors.
- Authentication headers.
- Proper idempotency key transmission.
- Explicit handling of invalid responses.
- No secrets leaking into logs.

### 19.5. Spring Context Tests

Some tests need to verify the composition root:

- Required beans are registered.
- No unintended circular dependencies exist.
- Configuration validation works.
- Test profiles supply appropriate `Clock`/adapters.
- Creating the context triggers no business side effects.

## 20. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Domain reads `Environment` or `@Value` | Domain couples to Spring and deployment environment | Bind at configuration boundary, pass domain policies/values |
| Scattering `@Value` across services | Fragmented config and hard to validate | Group with `@ConfigurationProperties` |
| Not validating config at startup | Errors surface only when requests execute | Use validation and factories with invariants |
| Aggregate as a Spring singleton | State is shared across requests | Create via factories/Repositories per use case |
| Aggregate constructor calls HTTP | Object creation has side effects and network coupling | Application calls ports first, passes results to domain |
| Aggregate calls `Instant.now()` itself | Flaky tests and inconsistent timestamps | Inject `Clock` at boundary, pass `Instant` |
| Using current config to recompute historical data | Business history mutates unexpectedly | Store applied values or policy version |
| Application depends on provider SDK | Coupled to vendor and external schema | Use ports and adapters/ACL |
| Retrying every external system failure | Duplicate side effects or amplified load | Categorize errors, use idempotency, backoff, and reconciliation |
| `@PostConstruct` executing business transactions | Startups/restarts create duplicate side effects | Use dedicated idempotent use cases/jobs |
| Using `@Lazy` to hide circular dependencies | Dependency cycle still exists | Separate orchestration and ownership |
| Unit tests always booting Spring | Slow tests and hidden coupling | Test domain/application purely; test Spring at boundaries |

## 21. Workflow for Designing a Use Case with Config and External Dependencies

1. **Identify business decisions:** which invariants must the Aggregate protect?
2. **Classify inputs:** deployment config, policy, or persisted data?
3. **Identify ownership:** which context owns policies and data?
4. **Bind and validate configuration:** use proper types and validate early.
5. **Define ports:** describe external actions with semantic contracts.
6. **Build adapters:** implement using Spring/HTTP/SDK in infrastructure.
7. **Inject dependencies:** use constructor injection at application/composition root.
8. **Capture time:** read `Clock` once when a consistent decision timestamp is needed.
9. **Create or load Aggregates:** use factories/Repositories; never let Spring manage Aggregates as singletons.
10. **Execute behavior:** pass data/policies/time explicitly so Aggregates enforce invariants.
11. **Persist results:** inside an appropriate transaction; use an outbox if events must be emitted.
12. **Test:** domain unit tests, application tests, configuration tests, and adapter integration tests.

## 22. Pre-Production Checklist

- [ ] Domain model does not read Spring `Environment`, YAML, or system properties directly.
- [ ] Configuration is grouped by purpose with `@ConfigurationProperties` where appropriate.
- [ ] Required properties and boundary values are validated at startup.
- [ ] Technical configuration is separated from business policies.
- [ ] Policies are converted into domain types with clear invariants.
- [ ] Applied values on Aggregates are persisted when history reconstruction is required.
- [ ] `Clock` is supplied via DI and uses UTC for absolute timestamps when appropriate.
- [ ] A single command uses a consistent timestamp across related decisions.
- [ ] Aggregates receive time/data explicitly and do not call the system clock.
- [ ] External dependencies pass through ports and adapters/ACLs.
- [ ] Aggregate constructors/factories do not make network calls or trigger external side effects.
- [ ] Aggregates are not managed as Spring singleton beans.
- [ ] Persistence hydration does not emit events or call external services unexpectedly.
- [ ] Timeouts, retries, idempotency, and unknown outcomes are defined for integrations.
- [ ] Secrets are managed securely and never appear in logs.
- [ ] Bean lifecycles do not execute repeated business transactions on startup.
- [ ] Domain unit tests run without a Spring context.
- [ ] Configuration, adapter, and composition root tests exist at the right boundaries.

## 23. Connecting with Other DDD Concepts

Aggregates and Value Objects protect invariants; Application Services orchestrate use cases; Repositories load and save Aggregates; Domain Services hold rules that do not naturally belong to an Entity; Domain Events record what happened. Spring supplies the wiring mechanism for components via DI, yet should not become a mandatory part of the domain model.

Configuration Properties supply deployment values. Application boundaries convert business-meaningful values into policies or Value Objects. `Clock` supplies a controllable time source. Ports/Adapters shield the model from SDKs, HTTP, and external systems. Factories instantiate Aggregates from valid data, while Repositories restore saved state.

When these responsibilities are separated, Spring can change how beans, HTTP clients, or persistence are configured without forcing the domain model to change. Conversely, when business policies evolve, the team can edit and test right inside the owning module. That is how to combine DDD with Spring to keep the domain model clear, initialization controlled, and the system easy to evolve.
