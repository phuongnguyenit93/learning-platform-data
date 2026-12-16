# Decorator for Adding Behavior Around a Stable Contract

## Objectives

Decorator is a structural design pattern that uses composition to add behavior to an object without modifying its underlying implementation class. A decorator typically implements the same contract as the wrapped object, holds a reference to that object, and decides how to handle the call before or after delegating.

In loosely coupled design, the core value of Decorator is **adding a policy around a stable contract**. Consumers continue calling the same operations and receiving results matching published semantics. Behaviors such as timing, logging, caching, rate limiting, or retries can be composed at the composition root without coupling business code to individual implementation details.

A decorator is only useful when it respects the contract and has a clear added responsibility. A class that simply forwards every call without adding policy is usually unnecessary. A decorator that silently alters results, swallows errors, or breaks contract guarantees makes consumers harder to predict.

After this lesson, you can:

- Explain the structure and purpose of the Decorator pattern.
- Identify the stable contract a decorator must implement.
- Add behavior via composition without modifying consumers or the wrapped object.
- Distinguish Decorator from Adapter, Proxy, and Facade.
- Evaluate decorator stacking order and its effects on errors, retries, caching, and security.
- Test decorators to ensure added behavior does not break the contract.

## 1. What Is a Decorator?

A Decorator wraps an object through the same abstraction or a compatible contract. It receives calls from consumers, performs additional behavior if needed, and delegates to the inner object. After the inner object returns, the decorator may record metrics, transform outcomes within contract bounds, or run post-call actions.

General structure:

~~~mermaid
classDiagram
    class Component {
        <<interface>>
        +operation()
    }
    class ConcreteComponent {
        +operation()
    }
    class Decorator {
        <<abstract>>
        -Component next
        +operation()
    }
    class LoggingDecorator {
        +operation()
    }
    Component <|.. ConcreteComponent
    Component <|.. Decorator
    Decorator o--> Component
    Decorator <|-- LoggingDecorator
~~~

Roles:

- **Component:** the contract used by consumers.
- **ConcreteComponent:** the object performing core behavior.
- **Decorator:** holds a reference to another Component and forwards calls per contract.
- **ConcreteDecorator:** adds a specific behavior such as metrics, caching, or permission checks.

For example, an application needs to send notifications. The public contract may be:

~~~java
public interface NotificationPort {
    DeliveryResult send(Notification notification);
}
~~~

Base implementation sending via an email provider:

~~~java
final class EmailNotificationAdapter implements NotificationPort {
    private final EmailClient client;

    EmailNotificationAdapter(EmailClient client) {
        this.client = client;
    }

    @Override
    public DeliveryResult send(Notification notification) {
        EmailResponse response = client.send(
            notification.recipient(),
            notification.subject(),
            notification.body()
        );

        return mapResponse(response);
    }
}
~~~

A decorator can record send duration without editing the adapter or consumers:

~~~java
final class TimedNotificationDecorator implements NotificationPort {
    private final NotificationPort next;
    private final Metrics metrics;

    TimedNotificationDecorator(
        NotificationPort next,
        Metrics metrics
    ) {
        this.next = next;
        this.metrics = metrics;
    }

    @Override
    public DeliveryResult send(Notification notification) {
        long started = System.nanoTime();
        try {
            return next.send(notification);
        } finally {
            metrics.recordSendDuration(
                System.nanoTime() - started
            );
        }
    }
}
~~~

Consumers still depend only on `NotificationPort`. They do not need to know whether the actual instance is `EmailNotificationAdapter` or `TimedNotificationDecorator`.

## 2. Why Does Decorator Support Loose Coupling?

If logging or metrics are added directly inside the adapter, integration code must handle both provider protocols and observability policies simultaneously. If caching or retries are added inside consumers, every call site may have to reimplement the same rules. Decorator separates behaviors that apply around a contract.

Common benefits:

1. **Isolate cross-cutting policies:** logging, metrics, tracing, caching, or retries reside in dedicated components.
2. **Keep consumers stable:** contract signatures and usage stay unchanged when adding decorators.
3. **Compose by configuration:** different decorators can be stacked at the composition root.
4. **Favor composition:** behaviors are assembled from objects instead of creating subclasses for every combination.
5. **Easy to test individually:** each decorator can be tested against a fake component.

For instance, a system can use the same `NotificationPort` in two ways:

- In development, use a mock adapter so no real emails are sent.
- In production, use the email adapter wrapped by metrics and tracing decorators.

The use case does not need to know about this configuration difference. That keeps implementation details at the edge while keeping collaboration contracts stable for consumers.

Decorator does not create a stable contract on its own. If an interface exposes provider-specific types or unclear semantics, a decorator merely wraps an already tightly coupled contract. Design an appropriate abstraction first, then add decorators.

## 3. Contracts Must Remain Semantically Intact

A decorator typically implements the same interface as the inner component. This lets consumers swap the component for a decorator without changing call sites. However, identical method signatures alone do not guarantee substitutability.

A decorator must respect the contract's guarantees:

- **Preconditions:** valid inputs and validation rules must stay consistent.
- **Postconditions:** returned results must carry the same meaning consumers expect.
- **Errors:** exceptions or error states must propagate or map according to published rules.
- **Side effects:** do not silently repeat operations, skip operations, or introduce out-of-contract business mutations.
- **Ordering:** if the contract guarantees processing order, the decorator must preserve it.
- **Concurrency:** if the component allows concurrent calls, the decorator must not introduce unsafe shared state.
- **Lifecycle:** the decorator must manage resources and close inner components according to ownership policies.

For example, `TimedNotificationDecorator` above uses `finally` to record duration both when the call succeeds and when it throws. It does not catch exceptions to fake success, nor does it alter `DeliveryResult`.

A decorator may alter behavior in ways allowed by the contract. For instance, a cache may return stored results if the contract permits stale data within a time window. In that case, freshness and expiration rules must be documented clearly. If consumers require the latest data, a cache must not silently serve stale results.

## 4. How Does Decorator Differ from Adapter, Proxy, and Facade?

These patterns can all sit between a consumer and another object, but their purposes differ.

| Pattern | Primary Purpose | Relationship to Contract |
|---|---|---|
| Decorator | Add behavior around a component | Usually keeps the same contract so it can substitute for the component |
| Adapter | Convert one interface or model into another | Exposes target contract and maps to source contract |
| Proxy | Control access or object lifecycle | Usually keeps the same contract as the represented object |
| Facade | Simplify usage of a subsystem | Exposes a more convenient API, potentially combining multiple contracts |

Examples:

- `MetricsNotificationDecorator` measures duration while still implementing `NotificationPort`.
- `VendorNotificationAdapter` translates `NotificationPort` to a provider's proprietary API.
- `AuthorizedNotificationProxy` checks send permissions before delegating.
- `CampaignFacade` coordinates multiple operations to send a campaign.

The line between Decorator and Proxy sometimes depends more on design intent than code shape. Both can keep the same interface and hold a reference to an inner object. Name roles by responsibility: a decorator adds behavior; a proxy controls access or stands in for an object; an adapter translates contracts.

## 5. Adding Logging and Metrics with Decorator

Logging and metrics are often simple starting examples because they observe calls without altering business outcomes.

Example controlled logging decorator:

~~~java
final class LoggingNotificationDecorator implements NotificationPort {
    private final NotificationPort next;
    private final Logger logger;

    LoggingNotificationDecorator(
        NotificationPort next,
        Logger logger
    ) {
        this.next = next;
        this.logger = logger;
    }

    @Override
    public DeliveryResult send(Notification notification) {
        logger.info(
            "Sending notification, type={}",
            notification.type()
        );

        try {
            DeliveryResult result = next.send(notification);
            logger.info(
                "Notification completed, status={}",
                result.status()
            );
            return result;
        } catch (RuntimeException error) {
            logger.warn(
                "Notification failed, type={}",
                notification.type()
            );
            throw error;
        }
    }
}
~~~

The decorator avoids logging notification body contents or recipient addresses if those fields are sensitive. Logging should pick fields useful for diagnostics while obeying system data policies.

Metrics can track call counts, success rates, error rates, and latency. Metric names and labels must have bounded cardinality; never use user IDs or notification IDs as unbounded metric labels.

Two decorators can be composed together:

~~~java
NotificationPort notifications =
    new LoggingNotificationDecorator(
        new TimedNotificationDecorator(
            new EmailNotificationAdapter(emailClient),
            metrics
        ),
        logger
    );
~~~

This ordering means logging wraps the timed call. If the outermost logging decorator records the final result, it observes completion after the metrics decorator finishes.

## 6. Cache Decorator and Freshness Requirements

A decorator can cache results of a read contract. For example, a catalog providing product views:

~~~java
public interface ProductCatalog {
    Optional<ProductView> find(ProductId id);
}
~~~

A cache decorator checks the cache first and calls the inner component on a miss:

~~~java
final class CachedProductCatalog implements ProductCatalog {
    private final ProductCatalog next;
    private final ProductCache cache;

    CachedProductCatalog(ProductCatalog next, ProductCache cache) {
        this.next = next;
        this.cache = cache;
    }

    @Override
    public Optional<ProductView> find(ProductId id) {
        Optional<ProductView> cached = cache.get(id);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<ProductView> loaded = next.find(id);
        cache.put(id, loaded);
        return loaded;
    }
}
~~~

This is a simplified example. A real implementation must determine:

- Time-to-live (TTL) and refresh strategy.
- Whether "not found" results are cached.
- How entries are invalidated when products change.
- How concurrent requests loading the same key are handled.
- Whether data is sensitive or scoped by user permissions.
- How much staleness the contract tolerates.

If `ProductCatalog.find` guarantees the latest data, caching either needs an invalidation mechanism upholding that guarantee or should not be used at this boundary. If the contract tolerates bounded staleness, TTL and invalidation policies must align with that limit.

Caching must also handle `Optional.empty()` consistently. Never cache "not found" indefinitely if a product can be created shortly afterward. Every caching behavior must be evaluated against contract semantics, not solely by how many calls it eliminates.

## 7. Retry Decorator and Safety of Repeating Operations

A retry decorator can retry a call on transient errors. However, retrying is only safe when both the contract and target system support repeating the operation without duplicate business effects.

For instance, a payment charge may already have been processed by the provider while the response was lost to a timeout. If a retry creates a new charge, the customer could be billed twice.

Before using retries, determine:

- Which error types qualify as transient and retryable.
- Timeout durations and maximum attempt counts.
- Whether exponential backoff and jitter are used.
- Whether the operation is idempotent.
- Whether an idempotency key identifies the same logical request.
- Whether a timeout indicates definite failure or an unknown outcome.
- Which error is surfaced to the consumer after attempts are exhausted.

Example contract with an idempotency key:

~~~java
public interface PaymentPort {
    PaymentResult charge(
        Money amount,
        PaymentMethod method,
        IdempotencyKey key
    );
}
~~~

A retry decorator must resend the exact same key for the same logical operation. Generating a fresh key on each attempt breaks duplicate detection.

Do not write one generic retry decorator and apply it blindly to every interface. A read operation may be safe to retry, whereas a write operation with side effects needs specific rules. Retry policies should match operation type and concrete contract semantics.

## 8. Decorator Composition Order Changes Behavior

Decorators can stack because each decorator wraps a component sharing the same contract. However, stacking order alters the meaning of metrics, logging, caching, retries, and security.

Example:

~~~java
PaymentPort payments =
    new MetricsPaymentDecorator(
        new RetryPaymentDecorator(
            new LoggingPaymentDecorator(
                new VendorPaymentAdapter(client),
                logger
            ),
            retryPolicy
        ),
        metrics
    );
~~~

In this structure:

1. Metrics measures total duration of the call including all retries.
2. Retry calls the inner component multiple times per policy.
3. Logging observes each attempt sent to the adapter.
4. The adapter translates the contract and communicates with the provider.

Moving metrics inside retry causes metrics to record per-attempt duration rather than total operation duration. Placing logging outside retry causes logs to record only a single final outcome.

Key ordering considerations:

| Combination | What to Consider |
|---|---|
| Metrics + Retry | Measure total duration or per-attempt duration? |
| Logging + Retry | Log once per logical operation or once per attempt? |
| Cache + Authorization | Check permissions before returning cached data; cache keys must match permission scope |
| Transaction + Retry | Does each attempt get a fresh transaction; when do rollback and commit happen? |
| Timeout + Retry | Does timeout apply to each attempt or the whole operation? |
| Circuit breaker + Retry | Does the circuit breaker count each attempt or each logical operation? |

There is no single order right for every system. Choose an order matching desired semantics, document it clearly at the composition root, and test important combinations.

## 9. Building Decorators with Composition and Dependency Injection

Decorators are typically assembled at the composition root, where the application connects concrete implementations with cross-cutting policies.

Example:

~~~java
NotificationPort base =
    new EmailNotificationAdapter(emailClient);

NotificationPort measured =
    new TimedNotificationDecorator(base, metrics);

NotificationPort notifications =
    new LoggingNotificationDecorator(measured, logger);

SendWelcomeMessage useCase =
    new SendWelcomeMessage(notifications);
~~~

`SendWelcomeMessage` only receives `NotificationPort`. It does not construct the adapter, logger, or metrics decorator.

This assembly style supports:

- Selecting decorators per environment.
- Disabling or swapping a supporting behavior without modifying the use case.
- Testing consumers with fakes.
- Swapping providers via a different adapter if it satisfies the same contract.
- Inspecting the entire dependency chain at one configuration point.

If using a dependency injection framework, bean or provider configuration can wire the chain automatically. Whether using a framework or manual wiring, keep ordering explicit and avoid accidentally registering the same decorator twice.

Do not let a decorator query a global container to locate its inner component. Passing `next` via constructor keeps dependencies explicit and makes the structure testable.

## 10. Managing State and Lifecycle Inside Decorators

Decorators do not have to be stateless. A cache decorator holds a cache; a circuit-breaker decorator holds open/closed state; a rate limiter holds counters; a metrics decorator may hold a registry reference.

When a decorator is stateful, determine:

- **Lifecycle:** is the decorator created per request, per session, or shared application-wide?
- **Thread safety:** can multiple threads call the same decorator concurrently?
- **Resource ownership:** who closes connections, clients, or schedulers?
- **Memory bounds:** can caches or counters grow unbounded?
- **Tenant isolation:** is state safely isolated across users or tenants?
- **Resetting in tests:** could state cause tests to depend on execution order?

A decorator shared across requests requires thread-safe data structures and explicit state policies. Do not store per-request data in instance fields if the instance can be called concurrently.

If a decorator owns closeable resources, specify clearly whether closing the decorator closes the inner component. Avoid having multiple wrappers close the same resource in ways that fail or close prematurely.

## 11. Designing Decorators Without Leaking Implementation Details

Consumers should only know the contract they need. If a decorator exposes implementation-specific methods or returns provider-specific types, isolation degrades.

For example, `PaymentPort` should use application `Money`, `PaymentMethod`, and `PaymentResult`. Both `VendorPaymentAdapter` and decorators can implement this contract without letting `VendorResponse` appear in public signatures.

Decorators should also avoid expanding the interface with utility methods known to only one consumer. If administrative operations are needed, place them in an appropriate administrative contract or manage them at the composition root.

Keeping interfaces small makes decorators easy to swap and reduces the risk that a supporting change forces edits across every implementation.

## 12. Testing Decorators for Added Behavior and Contract Compliance

Decorators must be tested to confirm new behavior applies properly and calls still obey the contract.

A simple testing approach uses a fake component recording calls:

~~~java
final class RecordingNotificationPort implements NotificationPort {
    int calls;

    @Override
    public DeliveryResult send(Notification notification) {
        calls++;
        return DeliveryResult.accepted();
    }
}
~~~

A metrics decorator test verifies the inner component is called and the result is preserved:

~~~java
@Test
void recordsDurationAndReturnsTheDelegatedResult() {
    RecordingNotificationPort next =
        new RecordingNotificationPort();
    Metrics metrics = new InMemoryMetrics();

    NotificationPort decorated =
        new TimedNotificationDecorator(next, metrics);

    DeliveryResult result = decorated.send(sampleNotification());

    assertTrue(result.accepted());
    assertEquals(1, next.calls);
    assertEquals(1, metrics.recordedCount());
}
~~~

Useful test categories:

- **Delegation:** calls reach the inner component with the right data.
- **Result preservation:** returned values match contract expectations.
- **Exception propagation:** errors propagate or map per defined rules.
- **Additional behavior:** metrics, logging, caching, authorization, or retries apply properly.
- **Ordering:** stacked decorators produce the intended semantics.
- **Concurrency:** stateful decorators operate safely under concurrent calls.
- **Contract tests:** all implementations and decorators satisfy identical preconditions, postconditions, and error rules.

Do not test only that a decorator called an inner method. Verify the added behavior it owns and confirm consumers still observe the expected contract.

## 13. When Should You Avoid Decorator?

Decorators carry costs: extra objects, constructors, configuration, composition ordering, and tests. Do not use them merely because you can wrap a class.

Consider alternatives when:

- Behavior is used only once and naturally belongs inside the use case.
- There is no need to combine or toggle behaviors independently.
- A pure function or small helper expresses a simple policy more clearly.
- The framework already provides interceptors or middleware with clear lifecycles.
- The decorator would alter core semantics to the point of breaking the contract.
- Wrapper chains grow too deep to explain each layer's responsibility.

If there is only one supporting behavior, a single adapter class may suffice. If the behavior belongs to business policy, place it in the component owning that policy instead of hiding it inside a technical decorator.

## 14. Common Mistakes

**A decorator that forwards calls without adding behavior.** That class adds indirection without a clear responsibility. Either define the added behavior or remove the layer.

**Altering results without updating the contract.** Consumers may receive stale data, lose errors, or see unexpected states. Publish semantics explicitly and test substitutability.

**Retrying all errors.** Retrying authentication or business errors accomplishes nothing; retrying non-idempotent operations can cause duplicate side effects.

**Caching without defining freshness.** Caches can serve stale data or leak data across users if cache keys are insufficiently scoped. Define TTL, invalidation, and access rules.

**Leaving decorator ordering unspecified.** Ordering across metrics, retries, transactions, and authorization alters behavior. Document and test stacking order.

**Exposing provider-specific types.** Decorators cannot shield consumers if the contract already contains SDK requests, responses, or exceptions.

**Ignoring thread safety and lifecycle.** Shared decorators can cause race conditions, memory leaks, or premature resource closure.

**Creating too many tiny decorators without clear boundaries.** Each class adds a concept to track. Group closely related responsibilities when it clarifies structure, while avoiding lumping unrelated semantic policies into one generic class.

## Conclusion

Decorator adds behavior around a stable contract using composition. It separates supporting policies from consumers and core implementations, allowing logging, metrics, caching, retries, or access control to be composed without modifying business code. A decorator's value depends on preserving contract semantics and managing ordering, errors, state, and lifecycles. Create decorators when added behavior has a distinct, testable responsibility; avoid pass-through layers or silent changes to guarantees consumers rely on.
