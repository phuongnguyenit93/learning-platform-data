# Choosing Dependency Lifetimes Appropriate for the Consumer

## Learning Objectives

After this lesson, you will be able to:

- Explain the lifetime of a dependency and how its lifetime relates to the consumer.
- Distinguish transient, scoped, and singleton lifetimes in common DI containers.
- Identify captive dependencies, unsafe state sharing, and resource disposal bugs.
- Choose lifetimes based on usage patterns, consistency requirements, concurrency capability, and resource ownership.
- Create appropriate scopes for requests, messages, or background work.
- Test creation, sharing, and disposal of dependencies according to the chosen lifetime.

## 1. What is a dependency lifetime?

Dependency Injection (DI) allows a component to receive its dependencies from outside rather than creating them itself. When registering a dependency in a container, we must also decide **when the object is created, within what scope it is shared, and when it is released**. This set of decisions is called the **dependency lifetime**.

Lifetime directly affects consumer behavior. The same interface may be implemented by a new object on every use, an object shared within a single request, or an object that lives for the entire application lifetime. Choosing the wrong lifetime can lead to:

- State being shared across unrelated requests.
- Stale or inconsistent data because an object lives too long.
- Creating too many connections, clients, or parsers, wasting resources.
- A short-lived object being held onto by a longer-lived consumer.
- Resources not being released on time.
- Race conditions when multiple consumers concurrently use an instance that is not safe for concurrent access.

Therefore, do not choose a lifetime solely based on whether an object is "lightweight" or "heavyweight." Look at **how the consumer uses it, what data it holds, whether it can be called concurrently, and who is responsible for ending its lifecycle**.

## 2. Three common DI lifetimes

Names and execution details vary across frameworks, but the three common categories are transient, scoped, and singleton.

### 2.1. Transient: creating a new instance when requested

Transient usually means the container creates a new instance each time the dependency is resolved. If a consumer receives a transient dependency through its constructor, that instance is created when the consumer is created. It continues to be held by the consumer until the consumer has no remaining references or its enclosing lifetime ends.

Appropriate when:

- The object is lightweight and cheap to initialize.
- State does not need to be shared across consumers.
- The object holds temporary data for a single operation.
- Each usage needs an independent instance.

For example, a stateless formatter can be registered as transient:

~~~csharp
services.AddTransient<IInvoiceFormatter, InvoiceFormatter>();
~~~

Transient does not mean the object disappears immediately after a single method call. If a singleton receives a transient dependency in its constructor, the singleton will hold that reference for its entire lifetime. The transient instance then has an effective lifetime as long as the consumer holding it.

### 2.2. Scoped: shared within a scope

Scoped means the container creates one instance per scope and reuses that instance within that scope. A scope may correspond to an HTTP request in a web application, though not necessarily. Background applications may create a scope per message, per job, or per unit of work.

Appropriate when:

- Multiple components in the same unit of work need to share a context.
- The object holds state meaningful only within one request or transaction.
- A unit of work, identity context, or data loaded within an operation needs to be shared.
- Related dependencies need to be disposed when the scope ends.

Example in a .NET web application:

~~~csharp
services.AddScoped<IOrderRepository, OrderRepository>();
services.AddScoped<CheckoutService>();
~~~

Within one HTTP request, `CheckoutService` and other components resolving `IOrderRepository` from the same scope receive the same instance. The next request receives a new scope and a different instance.

Scoped does not automatically guarantee that all operations within the scope run sequentially. If the same scoped object is called concurrently from multiple tasks, it still needs to be concurrency-safe or used in a way that avoids concurrent access.

### 2.3. Singleton: one shared instance in the container or application

Singleton usually means the container creates one instance and shares it across all consumers within the scope of the container or host. The instance lives until the container is disposed or the application shuts down.

Appropriate when:

- The object does not hold per-request state, or its state is safely protected.
- Shared data needs to be cached or managed centrally.
- Initialization cost is high and sharing makes sense.
- The object is designed to serve multiple concurrent consumers.

For example:

~~~csharp
services.AddSingleton<IClock, SystemClock>();
services.AddSingleton<CurrencyMetadata>();
~~~

A stateless clock or immutable metadata can usually be shared. By contrast, a singleton holding `CurrentUserId`, `CurrentOrder`, or a `DbContext` shared across requests creates serious risk.

Singleton does not mean "only one object exists across the entire system." Multiple containers, processes, or hosts can each have their own singleton. In multi-instance environments, an in-memory singleton is not a distributed state synchronization mechanism.

## 3. Comparing and choosing an initial lifetime

| Lifetime | Common creation rule | Sharing scope | Suitable example |
| --- | --- | --- | --- |
| Transient | New instance each time resolved. | The consumer receiving that instance and objects holding a reference to it. | Stateless formatter, validator. |
| Scoped | One instance per scope. | Consumers resolved within the same scope. | Unit of work, repository tied to request context. |
| Singleton | One instance within the container/host. | All consumers within the container scope. | Clock, immutable metadata, synchronized cache. |

This is a starting point, not a rigid rule. Actual lifetime also depends on the container, how scopes are created, how references are held, and disposal mechanics. Read your framework's contract before relying on details such as lazy initialization timing or disposal order.

## 4. Choosing lifetime from how the consumer uses the dependency

Start with the consumer, not the class kind or interface name. For each dependency, answer the following questions.

### 4.1. How long does the consumer need the state?

- Only during one calculation or small operation: transient may fit.
- Throughout one request, message, or transaction: scoped usually fits.
- Across multiple requests or the entire application runtime: singleton fits only if the state is designed for sharing.

If a dependency holds current user information, that information usually belongs to the request or execution context. Storing it in a singleton can leak one user's data into another user's request.

### 4.2. Which consumers need the same instance?

If multiple components in the same use case need the same unit of work, scoped can help them share context and transactions. If each call needs its own state, transient may fit better.

Do not share a single instance just because multiple consumers use the same interface. They may need the same capability while having different state and lifetime requirements.

### 4.3. Is the dependency safe when called concurrently?

A singleton can be called by many requests at the same time. If the object has mutable state without proper synchronization, requests can overwrite each other's data.

Transient reduces instance sharing across resolutions, but does not strictly guarantee no concurrent access. A transient instance can still be passed to multiple tasks or held by a long-lived consumer.

Scoped also does not mean single-threaded. Within a single request, an application can run multiple tasks in parallel that share the same scoped dependency. For example, multiple operations sharing a database context that is unsafe for concurrent operations can fail even though the context is registered as scoped.

### 4.4. Does the dependency own resources that need releasing?

An object may open files, hold connections, register callbacks, create timers, or hold system handles. Identify who owns the resource and who is responsible for disposing it.

A container typically disposes objects it creates and manages according to framework rules. If the application creates dependencies manually with a factory or `new`, clearly establish where disposal happens. Never leave multiple parties assuming the other will dispose the resource.

### 4.5. Is initialization expensive or does it have side effects?

If every resolution opens a new connection or loads large configuration, transient can incur high cost. However, do not turn every expensive object into a singleton if it holds unsafe state. Consider connection pools, factories, caches, or an abstraction designed for safe resource reuse.

## 5. Captive dependency: when a consumer holds a dependency longer than expected

A **captive dependency** occurs when a consumer with a longer lifetime holds a dependency registered with a shorter lifetime, causing the short-lived dependency to be retained beyond its intended scope.

For example, a singleton receiving a scoped repository:

~~~csharp
services.AddScoped<IOrderRepository, OrderRepository>();
services.AddSingleton<DailySummaryJob>();

public sealed class DailySummaryJob
{
    private readonly IOrderRepository _orders;

    public DailySummaryJob(IOrderRepository orders)
    {
        _orders = orders;
    }
}
~~~

`DailySummaryJob` lives long, while `IOrderRepository` is designed to exist within a single scope. If the container allows resolving this structure, the repository may be retained and reused across multiple job runs, exceeding the scope it was designed for. If the repository relies on a scoped context, state or transactions may be misused.

Some containers detect and reject certain forms of captive dependencies; other configurations may allow them. Do not rely on whether the container raises an error. Inspect the application's lifetime graph.

### 5.1. General rule

A consumer generally should not hold a dependency with a shorter lifetime than itself, unless there is an explicit mechanism to create and end a scope or a factory creating new instances per use.

For example:

- A singleton may use a singleton.
- A scoped component may use an appropriate scoped or transient dependency.
- A transient component may receive dependencies with longer lifetimes, if the contract and ownership fit.
- A singleton needing a scoped dependency should create a scope per unit of work instead of holding the scoped object in its constructor.

This is a common practical guideline; check the specifics of your container and scoping mechanism.

### 5.2. Using a scope factory in a background service

A worker running for the lifetime of the application should not hold a scoped repository from startup. Instead, create a scope for each message or processing cycle:

~~~csharp
public sealed class InvoiceWorker : BackgroundService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IMessageQueue _queue;

    public InvoiceWorker(
        IServiceScopeFactory scopeFactory,
        IMessageQueue queue)
    {
        _scopeFactory = scopeFactory;
        _queue = queue;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            var message = await _queue.ReceiveAsync(stoppingToken);
            if (message is null)
                continue;

            await using var scope = _scopeFactory.CreateAsyncScope();
            var handler = scope.ServiceProvider
                .GetRequiredService<IInvoiceMessageHandler>();

            await handler.HandleAsync(message, stoppingToken);
        }
    }
}
~~~

Each message is processed in its own scope. When processing finishes, the scope is disposed and scoped dependencies belonging to that scope are released according to the container's mechanism. In a real system, add queue acknowledgement, retries, and error handling according to the message contract.

If a worker processes multiple messages concurrently, each message should have its own scope. Do not share the same scoped handler or database context across concurrent messages unless they are explicitly designed to support it.

## 6. Consumer and dependency lifetimes must match the unit of work

A unit of work is the scope within which operations must coordinate around a shared context or consistent set of rules. It can be:

- An HTTP request.
- A processed message.
- A scheduled job execution.
- A business command.
- A transaction or batch with clear boundaries.

If multiple repositories need to share a transaction, they typically need to share the same database context or unit of work within that scope. If each repository creates its own context, operations may not fall within the same transaction.

Conversely, if one request invokes two independent use cases and each needs its own transaction, sharing an overly broad scope can prolong transactions and hold resources longer than needed. Define consistency boundaries by business logic, not merely by HTTP boundaries.

### 6.1. Request scope

In web applications, request scope is often convenient for:

- The authenticated current user context for the request.
- Repositories and unit of work used during the request.
- Application services with temporary per-request state.
- Request collectors or correlation contexts.

Do not put request-specific information into a singleton. If a singleton needs to read context information, pass the needed data into the method or use a context abstraction backed safely by execution context storage while understanding framework limits.

### 6.2. Message scope

For message consumers, each message is usually an independent unit of work. Creating a scope per message allows repositories, handlers, and units of work to be released once processing completes.

If a message is reprocessed, a fresh scope prevents carrying over state from the previous attempt. However, a fresh scope does not by itself guarantee idempotent processing; the consumer still needs business keys, deduplication, or an appropriate idempotency mechanism.

### 6.3. Job scope

A scheduled job may run for a long time and process many records. If the entire job uses one scope, scoped dependencies may hold connections or tracking state for too long. Consider creating scopes per batch or per record depending on transaction, performance, and consistency needs.

Do not make scopes too small if doing so breaks required transactions. For example, if a batch must commit all or roll back all, the scope and transaction must cover that entire batch.

## 7. Singletons and shared state

Singletons are often a source of contention because many consumers access the same instance. Before registering a singleton, inspect its internal state.

### 7.1. Stateless or immutable singletons

A pure formatter, clock, or immutable metadata store is usually easy to share. If the object only reads immutable configuration and does not mutate state after initialization, race risk is lower.

### 7.2. Singletons with mutable state

Caches, registries, metrics collectors, or schedulers may need mutable state. They must have clear synchronization policies:

- Use concurrency-safe data structures.
- Limit the surface area of state updates.
- Do not return internal mutable references to callers if callers can mutate them arbitrarily.
- Define cache expiration, invalidation, and size limits.
- Monitor contention and behavior when many consumers update concurrently.

For example, a singleton storing `CurrentCustomerId` is a broken design if this value changes per request. Meanwhile, a `CurrencyMetadataCache` singleton can make sense if data is loaded and updated safely and all consumers only read valid snapshots.

### 7.3. Singletons are not a place for all shared state

Registering an object as a singleton does not turn it into a distributed storage system. Each process can have its own instance, and data is lost on process restart without persistence. If multiple instances need the same state, use an appropriate data store or coordination mechanism.

## 8. Factories and on-demand dependency creation

In some cases, a consumer needs a new dependency per operation or must pick an implementation based on input. Direct constructor injection may not fit if it forces the consumer to hold a long-lived instance.

A factory lets the consumer request an instance at the moment it is needed:

~~~ts
interface ExportSession {
  export(report: Report): Promise<ExportResult>;
  close(): Promise<void>;
}

interface ExportSessionFactory {
  create(format: ExportFormat): Promise<ExportSession>;
}

class ExportService {
  constructor(private readonly sessions: ExportSessionFactory) {}

  async run(report: Report, format: ExportFormat): Promise<ExportResult> {
    const session = await this.sessions.create(format);
    try {
      return await session.export(report);
    } finally {
      await session.close();
    }
  }
}
~~~

The factory can create a dedicated session by format or by operation. The consumer is responsible for closing the session per the contract. If the container owns the object, avoid manually disposing an instance the container still manages; ownership rules must be clear.

Factories are also useful when:

- The dependency requires runtime parameters unknown to the container upfront.
- One operation needs multiple independent instances.
- Resources must be created and released within a specific block.
- The consumer needs to choose among multiple implementations by policy.

Do not use a factory merely to hide a simple constructor. A factory has value when it clarifies ownership, creation timing, or implementation selection.

## 9. Object lifetime and resource pooling are two separate decisions

Some resources have high creation cost but should not be shared directly as a mutable object. In such cases, pooling may be appropriate.

For example, a connection pool reuses physical connections while each operation borrows a connection and returns it to the pool upon completion. Consumers should not hold a connection indefinitely or assume a single connection can be used concurrently by multiple operations.

Distinguish:

- **Object lifetime:** how long an instance is held and shared.
- **Resource lifetime:** how long an underlying resource is created, borrowed, used, and returned.
- **Pool lifetime:** how long the pool exists and manages reusable resources.

A scoped repository can borrow a connection from the pool during each transaction. When the repository's scope ends, the transaction closes and the connection returns to the pool; the pool continues to outlive the request.

Do not turn stateful connections or sessions into singletons just because creating them is expensive. Use pooling or a factory designed to manage safe reuse.

## 10. Disposal and resource ownership

Lifetime also determines who is responsible for releasing resources. For objects implementing `IDisposable` or `IAsyncDisposable` in .NET, the container can track and dispose instances it creates when the scope or container ends.

A few principles:

- If the container creates and owns the instance, let the container release it according to the registered lifetime.
- If the application creates objects via a factory, the factory or caller must have a clear contract on ownership and disposal.
- Use `using` or `await using` for resources with deterministic scopes.
- Do not return an already disposed object to another consumer.
- Do not hold scoped resources in a singleton or cache after the scope has ended.
- Ensure task cancellation and resource cleanup happen when a request or job is canceled.

A common bug is resolving a scoped service inside a scope, storing it in a static variable or singleton, and using it after the scope is disposed. The reference still exists in memory, but the underlying resource may already be closed, leading to unpredictable errors.

## 11. Example of choosing lifetimes for an ordering application

Suppose an application has these components:

- `OrderService` handling the order placement use case.
- `OrderRepository` reading and writing orders.
- `CurrentUserContext` holding the identity of the current request.
- `CurrencyMetadata` holding immutable currency metadata.
- `OrderNumberGenerator` generating order numbers.
- `NotificationClient` sending notifications via an external service.

An initial assessment:

| Dependency | Potentially suitable lifetime | Rationale and conditions |
| --- | --- | --- |
| `OrderService` | Scoped or transient | Depends on the unit of work and how the container instantiates use cases. |
| `OrderRepository` | Scoped | Usually shares a database context/transaction within a unit of work. |
| `CurrentUserContext` | Scoped or execution-context-aware | Values vary per request/message and must not leak between consumers. |
| `CurrencyMetadata` | Singleton | Can be shared if data is immutable or cache is safely synchronized. |
| `OrderNumberGenerator` | Depends on design | A stateless generator can be singleton; a generator holding state or sequences needs a safe allocation mechanism. |
| `NotificationClient` | Depends on library/client factory | Client can be reused if designed thread-safe; connection resources are usually managed via a pool. |

There is no absolute answer from the class name alone. For instance, `OrderNumberGenerator` calling a remote allocation service can be a stateless singleton client; if it increments an in-memory counter itself, multi-instance scope and durability must be examined before choosing a lifetime.

## 12. Testing dependency lifetimes

Testing does not just verify that a service can be constructed successfully. It needs to verify sharing and disposal match the contract.

### 12.1. Checking identity within the same and different scopes

For a scoped service, two resolutions in the same scope should return the same instance; different scopes should receive different instances. For transient, two resolutions normally create different instances. For singleton, scopes within the same container normally receive the same instance.

Pseudocode:

~~~csharp
using var scopeA = provider.CreateScope();
var firstA = scopeA.ServiceProvider.GetRequiredService<RequestContext>();
var secondA = scopeA.ServiceProvider.GetRequiredService<RequestContext>();

using var scopeB = provider.CreateScope();
var firstB = scopeB.ServiceProvider.GetRequiredService<RequestContext>();

Assert.Same(firstA, secondA);
Assert.NotSame(firstA, firstB);
~~~

This example assumes `RequestContext` is registered as scoped. Exact syntax and inspection capabilities depend on the actual container.

### 12.2. Checking disposal

Create a fake that records when `Dispose` or `DisposeAsync` is called. End the scope and verify that the scoped dependency is disposed. Also test exception or cancellation cases to ensure the scope still ends cleanly.

### 12.3. Checking for no state leakage across consumers

Create two scopes with two different user contexts. Verify request A does not see request B's user ID. If there is a singleton cache, check that cache keys and data do not mix per-user information.

### 12.4. Checking concurrency

If a singleton has mutable state, run multiple concurrent tasks and verify its invariants. For a scoped dependency, check whether a single scope can be used in parallel and whether the implementation supports that case.

### 12.5. Checking the lifetime graph

Boot the container in configuration tests to catch singletons holding scoped dependencies or unresolvable dependencies. Enable scope validation if the framework supports it. Test construction paths via factories, property injection, or service locators too—not just constructors.

## 13. Process for choosing an appropriate lifetime

When registering a new dependency, follow this sequence:

1. **Identify the consumer:** which component uses the dependency and how long does it live?
2. **Identify the unit of work:** request, message, job, transaction, or entire application?
3. **Check state:** does the dependency hold per-consumer data, shared mutable state, or only immutable data?
4. **Check concurrency:** can multiple tasks or requests call the same instance simultaneously?
5. **Check resources:** are there connections, files, timers, or handles needing disposal? Who owns them?
6. **Choose an initial lifetime:** transient for independent instances, scoped for a unit of work, singleton for safely designed shared state.
7. **Inspect the lifetime graph:** does a consumer hold a short-lived dependency longer than intended? Are there captive dependencies?
8. **Create scopes or factories as needed:** especially for background workers, message handlers, and per-operation resources.
9. **Test identity, disposal, and concurrency:** verify actual container behavior.
10. **Measure cost:** monitor instance allocation counts, startup time, connection usage, contention, and memory.

When uncertain, starting with a shorter lifetime and clear ownership is usually easier to reason about than sharing global state. Then measure costs and extend lifetimes only when there is evidence that reuse provides benefits while remaining safe.

## 14. Common mistakes

**Registering every service as singleton to reduce allocations.** This can share request state and cause race conditions. Only use singleton for objects that can be shared safely.

**Assuming transient is always short-lived.** A long-lived consumer can retain a transient instance for a very long time. Look at the effective lifetime of the reference graph.

**Injecting a scoped dependency into a singleton.** This is a captive dependency. Use a scope factory to create a scope per unit of work.

**Assuming a request scope has no concurrency.** A single request can run multiple tasks in parallel. Do not share a non-thread-safe dependency across concurrent tasks.

**Making scopes too granular for each step.** Repositories may lose the ability to share the same unit of work or transaction. Scopes must match business consistency boundaries.

**Keeping a scoped object after its scope ends.** The object may already be disposed or hold invalid resources. Do not store scoped references in static fields, singletons, or long-lived callbacks.

**Using singleton instead of pooling.** A stateful connection or session is not necessarily safe to share. Use a pool or dedicated factory to manage the resource.

**Testing DI configuration only by resolving successfully.** You need to verify identity, scope isolation, disposal, and concurrent access.

## 15. Review checklist

- Is the lifetime chosen based on how the consumer uses the dependency?
- Are the unit of work and sharing scope clearly defined?
- Does the dependency hold per-request or per-message state?
- Is a singleton safe when multiple consumers call it concurrently?
- Does a long-lived consumer unexpectedly hold a scoped or transient dependency?
- Do background workers create scopes appropriately per message or job?
- Do components needing a shared transaction use the same unit of work?
- Are resource ownership and disposal clear?
- Should a factory or pool be used instead of holding a long-lived instance?
- Do tests verify identity, scope isolation, disposal, and concurrency?
- Is the lifetime graph validated at application startup?
- Are there metrics on allocations, memory, connection usage, and contention to evaluate the choice?

Choosing the right dependency lifetime ensures the consumer receives the proper scope of state and resources it needs. Transient, scoped, and singleton are tools for managing instance creation and sharing; they work effectively only when aligned with the unit of work, concurrency, and ownership. When the lifetime graph is clear, scopes end on time, and shared dependencies are safely designed, the system reduces state leakage, captive dependencies, and resource contention.
