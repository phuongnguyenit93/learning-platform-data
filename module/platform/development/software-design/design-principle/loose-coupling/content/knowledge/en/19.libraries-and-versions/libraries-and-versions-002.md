# Preventing External Library Types from Leaking Across Layers

**Chapter:** Libraries and Versions  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

External libraries help applications move faster: payment SDKs provide clients and request/response types; storage libraries provide object keys and streams; web frameworks provide requests, responses, and pagination types; ORMs provide entities, proxies, and transaction APIs. Problems arise when these types cross multiple layers and become part of internal contracts.

For example, if a use case accepts `StripePaymentIntent`, a controller returns `S3Object`, or a domain method throws `WebClientResponseException`, multiple layers already know provider or framework details. When upgrading the SDK version, swapping providers, or changing frameworks, changes can cascade from adapters to the application layer, domain, controllers, and tests. Classes must also understand library-specific states, exceptions, enums, and conventions.

To reduce coupling, place a boundary around the library. The module that owns the need defines ports and data types in the application's language; the adapter is the only place that knows SDK types and translates them. This approach is often called an **anti-corruption layer** when the adapter also protects the internal model from the model and semantics of an external system.

This lesson presents how to identify leaked library types, design application-owned contracts, translate data and errors at the adapter, manage asynchrony and configuration, upgrade dependencies, and test to protect the boundary. The goal is to allow swapping libraries or versions with a controllable blast radius while avoiding pointless wrapper layers.

## 1. How Do Library Types Leak Across Layers?

Suppose an application needs to collect payment for an order. An implementation tightly coupled to the SDK might look like this:

```java
@Service
public class CheckoutService {
    private final StripeClient stripeClient;

    public CheckoutService(StripeClient stripeClient) {
        this.stripeClient = stripeClient;
    }

    public PaymentIntent pay(Order order) throws StripeException {
        var params = PaymentIntentCreateParams.builder()
            .setAmount(order.totalMinorUnits())
            .setCurrency(order.currency().toLowerCase())
            .putMetadata("order_id", order.id().toString())
            .build();

        return stripeClient.paymentIntents().create(params);
    }
}
```

Controllers might return `PaymentIntent` directly; the domain might store `PaymentIntent.Status`; other classes might catch `StripeException`. In that case:

- the use case knows the SDK's client name, builder, and unit conventions;
- the domain depends on the provider's status enum;
- the API inadvertently exposes external response structures;
- tests must construct or mock many SDK types;
- swapping providers or SDK versions forces changes across multiple layers.

This is **dependency leakage**: details of a library cross the boundary where they are needed and become dependencies of components that have no responsibility for that library.

### 1.1. Types That Commonly Leak

| Type category | Examples | Risk when leaking outside the adapter |
|---|---|---|
| Clients and builders | `StripeClient`, `S3Client`, `WebClient` | Callers must know how to instantiate and invoke the SDK |
| Request/response | `PaymentIntent`, `PutObjectRequest`, `JsonNode` | Internal contracts are dictated by external schemas |
| Exceptions | `SdkException`, `WebClientResponseException`, `SQLException` | Callers must understand library errors to make decisions |
| Enums and constants | `ProviderStatus`, `S3StorageClass` | Business semantics depend on provider names and values |
| Resources and streams | `ResponseInputStream`, `EntityManager`, `Session` | Resource lifecycles and transactions leak across layers |
| Framework abstractions | `Page<T>`, `MultipartFile`, `ResponseEntity<T>` | Application/domain becomes tied to a web or data framework |
| Annotations | `@JsonProperty`, `@Type`, `@Entity` | Internal models are bound to serialization or ORM |
| Async types | `Mono<T>`, `Flux<T>`, `SdkPublisher<T>` | One library's execution model forces all callers to follow it |

Not every external type needs to be wrapped. Standard, stable types that are already part of the language platform, such as `UUID`, `Instant`, or `BigDecimal`, can usually be used directly. Focus on types carrying library-specific semantics, lifecycles, or rate of change.

## 2. Defining Type Ownership Boundaries

Before creating an adapter, determine which module needs the behavior and which types should belong to that module.

For example, Checkout needs a capability to "collect payment for an order". It does not need to know whether the provider calls that operation a Payment Intent, Charge, or Transaction. Therefore, the application module can own:

- `PaymentGateway`: the port describing the payment capability;
- `PaymentRequest`: the data required to request payment;
- `PaymentOutcome`: the result in application semantics;
- `PaymentStatus`: statuses understood by the use case;
- public errors such as `PaymentDeclined`, `PaymentTemporarilyUnavailable`, or `PaymentOutcomeUnknown`.

An external adapter implements the port using a concrete SDK. When the provider renames fields, money types, or status codes, the adapter performs mapping without the use case needing to know.

### 2.1. Contracts Should Express Needs, Not Mirror the SDK

An interface like this does not necessarily establish a good boundary:

```java
interface PaymentClient {
    PaymentIntent createPaymentIntent(PaymentIntentCreateParams params)
        throws StripeException;
}
```

This interface only renames the client; it still exposes all SDK types and exceptions. Callers must still know how to build `PaymentIntentCreateParams` and interpret `PaymentIntent`.

A more meaningful contract:

```java
public interface PaymentGateway {
    PaymentOutcome charge(PaymentRequest request);
}
```

Callers only know the business behavior they need. The contract does not need to reflect every feature of the provider; expose only the capabilities the application actually uses.

### 2.2. Place the Port on the Side That Needs Behavior

If the application layer needs payment, `PaymentGateway` should reside in the application package or module (or domain if it represents a domain policy). The SDK adapter depends on and implements this port.

Avoid placing the interface in a `stripe`, `aws`, or adapter package and requiring use cases to import it. Doing so still points the high-level module's dependency direction toward details.

## 3. Java Example: Isolating a Payment SDK in an Adapter

### 3.1. Application-Owned Data Types

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.UUID;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (currency == null) {
            throw new IllegalArgumentException("currency is required");
        }
    }
}

public record PaymentRequest(
    UUID orderId,
    Money amount,
    String idempotencyKey
) {}

public enum PaymentStatus {
    CAPTURED,
    AUTHORIZED,
    ACTION_REQUIRED,
    PAYMENT_METHOD_REQUIRED,
    DECLINED,
    CANCELED,
    PENDING,
    UNKNOWN
}

public record PaymentOutcome(
    PaymentStatus status,
    String transactionReference
) {}
```

`Money` represents an amount paired with its currency; `PaymentRequest` represents a payment intent; `PaymentStatus` uses the application's language. Do not use `double` for money because binary floating-point representation can introduce rounding errors. Rounding rules and decimal precision must be based on the currency and application policy.

### 3.2. Defining the Port and Public Errors

```java
public interface PaymentGateway {
    PaymentOutcome charge(PaymentRequest request);
}

public abstract class PaymentFailure extends RuntimeException {
    protected PaymentFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class PaymentDeclined extends PaymentFailure {
    public PaymentDeclined() {
        super("payment was declined", null);
    }
}

public final class PaymentTemporarilyUnavailable extends PaymentFailure {
    private final Duration retryAfter;

    public PaymentTemporarilyUnavailable(Duration retryAfter, Throwable cause) {
        super("payment provider is temporarily unavailable", cause);
        this.retryAfter = retryAfter;
    }

    public Duration retryAfter() {
        return retryAfter;
    }
}

public final class PaymentOutcomeUnknown extends PaymentFailure {
    private final String idempotencyKey;

    public PaymentOutcomeUnknown(String idempotencyKey, Throwable cause) {
        super("payment outcome is not yet known", cause);
        this.idempotencyKey = idempotencyKey;
    }

    public String idempotencyKey() {
        return idempotencyKey;
    }
}
```

These types belong to the application contract. Callers can decide to reject payment, perform bounded retries, or look up an unknown outcome without catching provider exceptions.

### 3.3. The Adapter Knows the SDK and Translates in One Place

```java
@Component
final class StripePaymentGateway implements PaymentGateway {
    private final StripeClient client;

    StripePaymentGateway(StripeClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome charge(PaymentRequest request) {
        var params = PaymentIntentCreateParams.builder()
            .setAmount(toMinorUnits(request.amount()))
            .setCurrency(request.amount().currency().getCurrencyCode().toLowerCase())
            .putMetadata("order_id", request.orderId().toString())
            .setConfirm(true)
            .build();

        var options = RequestOptions.builder()
            .setIdempotencyKey(request.idempotencyKey())
            .build();

        try {
            var intent = client.v1().paymentIntents().create(params, options);
            return mapOutcome(intent);
        } catch (StripeException ex) {
            throw mapFailure(ex, request.idempotencyKey());
        }
    }

    private PaymentOutcome mapOutcome(PaymentIntent intent) {
        return switch (intent.getStatus()) {
            case "succeeded" -> new PaymentOutcome(
                PaymentStatus.CAPTURED, intent.getId());
            case "requires_capture" -> new PaymentOutcome(
                PaymentStatus.AUTHORIZED, intent.getId());
            case "requires_action" -> new PaymentOutcome(
                PaymentStatus.ACTION_REQUIRED, intent.getId());
            case "processing" -> new PaymentOutcome(
                PaymentStatus.PENDING, intent.getId());
            case "requires_payment_method" -> new PaymentOutcome(
                PaymentStatus.PAYMENT_METHOD_REQUIRED, intent.getId());
            case "canceled" -> new PaymentOutcome(
                PaymentStatus.CANCELED, intent.getId());
            default -> new PaymentOutcome(PaymentStatus.UNKNOWN, intent.getId());
        };
    }

    private PaymentFailure mapFailure(StripeException ex, String key) {
        if (isDefinitiveDecline(ex)) {
            return new PaymentDeclined();
        }
        if (mayHaveReachedProvider(ex)) {
            return new PaymentOutcomeUnknown(key, ex);
        }
        return new PaymentTemporarilyUnavailable(null, ex);
    }
}
```

This code illustrates the adapter structure; exact API names and exception types must be verified against the SDK version in use. The helper functions `toMinorUnits`, `isDefinitiveDecline`, and `mayHaveReachedProvider` must be implemented according to the currency and provider contracts, not guessed solely from exception names.

Key points in mapping:

- `succeeded` is mapped to `CAPTURED` in application semantics;
- `requires_capture` is kept distinct as `AUTHORIZED`, not collapsed into captured payment;
- `requires_action`, `requires_payment_method`, and `canceled` keep their distinct meanings rather than being merged into a single decline;
- processing states are not treated as declines;
- new or unknown SDK statuses are never silently treated as success;
- timeout errors after the request may have reached the provider are represented as `PaymentOutcomeUnknown`;
- the idempotency key is passed through the adapter so retries of the same intent do not create duplicate transactions.

If business requirements need to distinguish additional states such as extra authentication, refunds, or chargebacks, extend the contract based on real needs. Do not import the provider's entire state machine into the application model.

### 3.4. Use Case Depends Only on the Port

```java
@Service
public class CheckoutService {
    private final PaymentGateway payments;

    public CheckoutService(PaymentGateway payments) {
        this.payments = payments;
    }

    public CheckoutResult checkout(Order order) {
        var request = new PaymentRequest(
            order.id(),
            order.total(),
            order.paymentAttemptKey()
        );

        try {
            var outcome = payments.charge(request);
            return switch (outcome.status()) {
                case CAPTURED -> CheckoutResult.paid(outcome.transactionReference());
                case AUTHORIZED -> CheckoutResult.paymentAuthorized(
                    outcome.transactionReference());
                case ACTION_REQUIRED -> CheckoutResult.customerActionRequired(
                    outcome.transactionReference());
                case PAYMENT_METHOD_REQUIRED -> CheckoutResult.paymentMethodRequired();
                case PENDING -> CheckoutResult.paymentPending();
                case UNKNOWN -> CheckoutResult.paymentPendingForReconciliation(
                    request.idempotencyKey());
                case DECLINED -> CheckoutResult.paymentDeclined();
                case CANCELED -> CheckoutResult.paymentCanceled();
            };
        } catch (PaymentOutcomeUnknown ex) {
            return CheckoutResult.paymentPendingForReconciliation(
                ex.idempotencyKey());
        } catch (PaymentTemporarilyUnavailable ex) {
            return CheckoutResult.temporarilyUnavailable();
        }
    }
}
```

Checkout does not import the Stripe SDK, know builders, or depend on provider status names. If replacing Stripe with another provider, the use case only needs the new implementation to satisfy `PaymentGateway`.

In a real system, catching `PaymentOutcomeUnknown` should not mark the order as failed. Keep it in a pending state, look it up by idempotency key, or route it to a reconciliation workflow. The example above condenses that to `paymentPending()` to highlight the difference between an unknown outcome and a decline.

`order.paymentAttemptKey()` represents the key generated when starting a payment attempt. The key must remain unchanged across retries of the same intent, whereas a new attempt after a user changes payment method or explicitly retries may require a new key per provider policy. Do not generate a new key merely because the previous request timed out.

## 4. Other Library Types That Also Need Isolation

The same principle applies across many dependency categories.

### 4.1. Object Storage SDK

If an application port returns `S3Object` or `ResponseInputStream<GetObjectResponse>`, the domain/use case learns about the AWS SDK and how to manage its streams. Instead, you can define:

```java
public record ObjectKey(String value) {}

public record StoredObject(
    ObjectKey key,
    String mediaType,
    long sizeBytes
) {}

public interface DocumentStorage {
    StoredObject store(DocumentContent content);
    DocumentContent load(ObjectKey key);
}
```

`S3DocumentStorageAdapter` uses `S3Client`, `PutObjectRequest`, `GetObjectRequest`, and response streams inside the adapter. It translates S3 errors into application storage errors, manages stream closing, and does not force the domain to know buckets, regions, or SDK models.

If documents are large and require streaming, the internal contract can expose an application-owned stream abstraction or a callback with a clear lifecycle. Do not pass SDK `ResponseInputStream` directly across multiple layers.

### 4.2. HTTP Clients and Serialization

Do not let `WebClientResponseException`, `ClientResponse`, `JsonNode`, or `ObjectMapper` appear in domain/application contracts unnecessarily. The HTTP adapter receives the response, parses and validates the payload, and converts it into internal types.

If the application layer needs asynchronous calls, choose an intentional async contract. `CompletionStage<T>` can be used if it is an accepted application abstraction, or a dedicated port describing callbacks/streams. Do not let `Mono<T>` and `Flux<T>` spread across every module merely because an adapter uses WebFlux. Nor should `.block()` be called arbitrarily to force reactive code into synchronous execution; that changes thread and backpressure semantics.

### 4.3. Web Frameworks and Pagination

`MultipartFile`, `HttpServletRequest`, `ResponseEntity`, `Page<T>`, and `Pageable` are Spring types. Controllers can use them at the web boundary, but application contracts should use dedicated types such as `UploadContent`, `PageRequest`, and `PageSlice<T>` if they need to remain independent of Spring.

For example:

```java
public record ProductPageRequest(int page, int size, String sortBy) {}

public record PageSlice<T>(
    List<T> items,
    int page,
    int size,
    long totalItems
) {}
```

Controllers translate `Pageable` into `ProductPageRequest`; persistence adapters or query services translate Spring Data results into `PageSlice`. Not every API needs custom pagination types if the module does not require independence, but Spring Data's `Page<Entity>` should not become a domain contract.

### 4.4. ORM and Transactions

`EntityManager`, Hibernate `Session`, proxies, and ORM-specific collections belong in persistence adapters. The application layer can define repository ports and appropriate transaction boundaries. The domain should not require callers to open a Hibernate session or call `flush()` for business rules to work.

In a simple CRUD application, using JPA entities as the domain model can be an intentional choice. Even if you choose that path, understand that the domain now depends on the ORM; at minimum keep API DTOs separate and do not let Hibernate proxies or Spring Data repositories leak across other modules.

## 5. Isolating Exceptions, Enums, Annotations, and Configuration

Library leakage is not limited to parameters and return types. The following details can also create hidden dependencies.

### 5.1. Exceptions

Adapters should catch library exceptions and translate them into error categories aligned with application semantics. Callers need to know whether an error is a business decline, temporary unavailability, configuration error, or unknown outcome; callers generally do not need the SDK exception class.

Do not catch all errors and turn them into one generic exception if doing so loses decision-making capability. Nor should transient errors be turned into business errors, or timeouts treated as definitive failures.

### 5.2. Enums and Constants

Avoid persisting provider enums directly into domain entities or databases if their meaning belongs externally. Adapters map them to application enums. When the provider adds a new status, the adapter can handle it via an `UNKNOWN` policy, reject the response, or emit a warning rather than letting an unfamiliar enum leak to callers.

### 5.3. Annotations

Annotations are compile-time dependencies as well. If a domain class carries `@JsonProperty`, `@Entity`, `@JsonDeserialize`, or SDK annotations, the domain knows about the framework. This may be acceptable in simple applications, but if independence is desired, place annotations on the corresponding DTOs, JPA models, or adapters.

### 5.4. Configuration and Builders

Do not let application services instantiate `StripeClient`, `S3Client`, or read `StripeOptions` across multiple places. Provider-specific configuration belongs in a configuration module or composition root. Adapters receive initialized clients injected via DI.

Application contracts may accept neutral policies such as business timeouts or size limits if callers genuinely need control. Do not expose an entire SDK configuration object.

## 6. Organizing Packages so Boundaries Are Recognizable

A package structure might look like this:

```text
com.example.checkout
  domain/
    Order.java
    Money.java
  application/
    CheckoutService.java
    PaymentGateway.java
    PaymentRequest.java
    PaymentOutcome.java
    PaymentFailure.java
  adapter/
    payment/
      stripe/
        StripePaymentGateway.java
        StripePaymentConfiguration.java
    persistence/
      JpaOrderRepository.java
  web/
    CheckoutController.java
    CheckoutRequest.java
    CheckoutResponse.java
```

This is just one way to organize; projects may use different modules or packages. What matters is the dependency direction:

- domain does not import SDKs, Spring Web, or persistence frameworks;
- application defines ports and use-case-owned types;
- adapters depend on application contracts and concrete libraries;
- web adapters convert HTTP DTOs to commands and results to responses;
- the composition root configures and wires implementations via DI.

Do not rely solely on folder names to guarantee architecture. Module boundaries or architecture tests can verify actual imports.

## 7. Managing Library Versions and Reducing Upgrade Scope

When library types appear only inside adapters, version upgrades usually stay localized to one area of code. However, isolating types does not automatically guarantee every upgrade is compatible. An SDK can change semantics, default retries, timeouts, serialization, or authentication behavior.

### 7.1. Pin and Manage Versions Intentionally

With Gradle, versions can be declared centrally:

```kotlin
dependencies {
    implementation("com.stripe:stripe-java:PINNED_VERSION")
}
```

`PINNED_VERSION` is a placeholder to be replaced with a version evaluated by the project; do not use this literal string as an actual version. Projects can use a version catalog, platform/BOM, or dependency constraints so modules share controlled versions.

Avoid letting each module pick its own version of the same SDK. Transitive dependency conflicts can cause runtime errors even when source code compiles.

### 7.2. Upgrade Process

When upgrading an SDK:

1. Read release notes and migration guides to identify API, exception, status, and default behavior changes.
2. Update the dependency in the centralized version management location.
3. Update adapters and configuration to match the new API.
4. Run adapter unit/contract tests and integration tests against a sandbox or test environment.
5. Verify timeouts, retries, idempotency, serialization, and resource lifecycles.
6. Run application/domain tests to verify internal contracts have not changed unexpectedly.
7. Monitor metrics and errors after deployment according to an appropriate rollout plan.

If an adapter needs to change an internal contract because the new provider cannot satisfy old semantics, that is a design change requiring review with consumers. Do not silently alter semantics just to match the SDK.

### 7.3. Do Not Create Abstractions for Every Dependency

Not every library needs a dedicated adapter. A stable, small dependency accepted as a common platform baseline can be used directly if it does not expose unsuitable semantics. Prioritize isolating a library when:

- the SDK changes rapidly or carries provider-replacement risk;
- the library's types carry rich library-specific semantics;
- multiple layers are importing the same SDK;
- provider errors and statuses affect business decisions;
- the library manages complex resources, threads, streams, or lifecycles;
- implementations need to be swapped in tests or different environments.

If a wrapper merely forwards every method and returns SDK types unchanged, it creates no useful boundary. Abstractions must express the capabilities the application needs and hide details callers should not know.

## 8. Testing to Prevent Dependency Leakage

Testing must verify both behavior and dependency direction.

### 8.1. Unit Testing Use Cases with Fake Ports

Use case tests only need a fake `PaymentGateway`:

```java
final class FakePaymentGateway implements PaymentGateway {
    private PaymentOutcome nextOutcome;
    private PaymentFailure nextFailure;
    private PaymentRequest lastRequest;

    @Override
    public PaymentOutcome charge(PaymentRequest request) {
        lastRequest = request;
        if (nextFailure != null) {
            throw nextFailure;
        }
        return nextOutcome;
    }
}
```

Tests can verify that Checkout sends the right amount, currency, and idempotency key, and handles `DECLINED`, `PENDING`, and `UNKNOWN` according to rules. It does not need to instantiate `StripeClient`, mock `PaymentIntent`, or start a Spring context.

### 8.2. Adapter Mapping Tests

Adapter tests verify:

- `Money` is converted to minor units accurately per currency;
- metadata and idempotency keys are passed properly;
- SDK statuses map to the appropriate `PaymentStatus`;
- provider exceptions translate to the right public errors;
- unknown timeouts are not turned into declines;
- new SDK statuses are handled safely;
- responses missing required fields become contract errors.

These tests can use a fake SDK client or HTTP stub. A few integration tests against a sandbox verify real request/response handling and actual configuration.

### 8.3. Architecture Tests

ArchUnit can be used to prevent SDKs from leaking out of adapter packages:

```java
@AnalyzeClasses(packages = "com.example.checkout")
class DependencyBoundaryTest {
    @ArchTest
    static final ArchRule domain_must_not_depend_on_stripe =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("com.stripe..", "software.amazon.awssdk..", "org.springframework..");

    @ArchTest
    static final ArchRule application_must_not_depend_on_provider_sdk =
        noClasses().that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("com.stripe..", "software.amazon.awssdk..");
}
```

This is an ArchUnit example; static imports, test dependencies, and package names must be adapted to the project. Rules can be added for API DTOs, Spring Data, and other SDKs. If the project intentionally permits a dependency in the application layer, record a specific exception with its rationale and scope.

### 8.4. Checking the Build Dependency Graph

Beyond source imports, inspect the dependency tree to see if an SDK is pulled into modules that do not need it via transitive dependencies. Pure Java domain modules should avoid runtime dependencies on SDKs simply because an adapter module shares an artifact.

## 9. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Creating an interface whose methods still accept/return SDK types | Dependency leakage still exists | Use application-owned types and semantics |
| Wrapper duplicating every SDK method | Adds an indirection layer without reducing coupling | Expose only capabilities the application actually needs |
| Domain using provider status enums | SDK upgrades may force domain changes | Map to internal enums at the adapter |
| Propagating raw SDK exceptions across layers | Callers depend on the library and lose stability | Map to the error contract |
| Using provider DTOs as API responses | API becomes tied to external schemas | Create public response DTOs |
| Passing builders and clients into use cases | Application knows how to configure the SDK | Instantiate at the composition root and inject ports |
| Swallowing unknown provider statuses | May falsely report success | Use `UNKNOWN`, contract errors, or safe policies |
| Testing only with fakes, never testing real adapters | Misses mapping bugs and provider discrepancies | Add contract/integration tests |
| Separating every type where there is no volatility boundary | Increases boilerplate and maintenance cost | Weigh the value of each abstraction |

## 10. Process for Isolating a Library Leaking Across a Codebase

When discovering multiple layers importing the same SDK, follow these steps:

1. **Find all usage sites.** List the library's clients, DTOs, exceptions, enums, annotations, and resource types.
2. **Identify the behavior the application needs.** Write it in business language rather than SDK method names.
3. **Define internal ports and types.** Include in the contract only the parameters, outcomes, statuses, and errors callers actually need.
4. **Create boundary adapters.** Translate requests/responses, exceptions, enums, configuration, and lifecycle in one place.
5. **Wire via DI.** Have the composition root instantiate clients and inject implementations.
6. **Migrate callers in batches.** Move use cases and controllers to the port; remove SDK imports from layers that no longer need them.
7. **Write protective tests.** Fake ports for use cases, contract tests for adapters, and architecture tests for import boundaries.
8. **Manage versions.** Pin dependencies, read migration guides, and check transitive dependencies.
9. **Evaluate remaining abstractions.** Remove wrappers that hide no details or have no real consumers.

During reviews, ask: *If we swap this library tomorrow, which files outside the adapter must change?* If the answer includes domain, use cases, or multiple controllers, identify which types or semantics are leaking across the boundary.

## 11. Conclusion

External library types leaking across layers force an application to depend on provider APIs, exceptions, enums, resource lifecycles, and conventions. Upgrading or swapping the library then creates cascading impacts on components that do not own the dependency.

Let the module needing the behavior define ports and data types in application semantics. Adapters use concrete SDKs, translate data and errors, and manage configuration and resources; the composition root wires implementations via DI. Combine contract tests, integration tests, and architecture rules to prevent library types from leaking back in. Create abstractions only when they protect a meaningful boundary; a small, stable contract allows the rest of the layers to evolve without following every change in the SDK.
