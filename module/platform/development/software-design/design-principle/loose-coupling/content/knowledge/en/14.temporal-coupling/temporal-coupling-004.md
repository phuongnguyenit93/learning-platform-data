# Reducing Rigid System-Wide Initialization Ordering

**Chapter:** Temporal Coupling  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

An application typically has many components that need initialization before serving work: database connections, caches, message consumers, notification senders, schedulers, HTTP servers, and clients to external systems. If the entire application must initialize in a fixed linear sequence, a single slow or unavailable component can block the whole system from starting, even for features that do not depend on it.

This is a form of system-level temporal coupling. Components become bound by a shared startup order, readiness timing, and bootstrap error handling. Merely changing the order of `initialize()` calls or adding a new step can force changes across multiple modules. An optional dependency such as email or reporting can accidentally become a prerequisite for the order API to function.

Reducing temporal coupling does not mean ignoring genuinely required ordering. A database must be ready before repositories run queries; configuration and secrets must be validated before clients use them. The goal is to represent real dependencies accurately, initialize independently where possible, publish readiness per capability, and contain blast radius when one component is not yet ready.

## 1. What Problems Does a Rigid Initialization Order Create?

Suppose an e-commerce application has the following components:

- an orders database;
- a product catalog cache;
- a customer-facing HTTP API;
- an email sender for order confirmations;
- a nightly report worker;
- telemetry for metrics and traces.

A naive bootstrap might be written as:

```python
async def start_application(app):
    await app.database.initialize()
    await app.catalog_cache.initialize()
    await app.email_sender.initialize()
    await app.report_worker.initialize()
    await app.telemetry.initialize()
    await app.http_server.start()
```

This chain carries several implicit assumptions:

1. Every component must be ready before the HTTP server accepts requests.
2. The current order is the only valid order.
3. If the email sender or report worker fails, the entire application must abort startup.
4. Initialization steps cannot run concurrently.
5. Returning from `initialize()` guarantees the component is ready for every operation.

Those assumptions may be false. The cache may depend on the database, yet telemetry can initialize independently. Email may affect only notification delivery while the order lookup API continues operating normally. The report worker may start after the HTTP API is already serving.

Sequential initialization also makes startup time equal to the sum of all steps, even unrelated ones. A slow external service can prolong total startup time and trigger deployment platform health-check failures.

## 2. Separating Mandatory Ordering from Organizationally Imposed Ordering

Not every temporal dependency can be eliminated. Classify them before changing bootstrap logic.

### 2.1. Genuine Dependencies

A component must wait until its dependency satisfies its required precondition. For example:

- a repository needs a connected database connection pool;
- a cache populated from database records needs a working repository;
- an HTTP route invoking a use case needs its required dependencies wired;
- a consumer needs valid configuration, credentials, and subscriptions before receiving messages.

These are meaningful edges in the dependency graph. If A requires B to initialize, B must be ready before A starts the work that depends on B.

### 2.2. Independent Steps

Two components with no data or lifecycle dependency between them can initialize concurrently. For instance, a database pool and a telemetry exporter can be set up independently; two clients targeting separate external providers can also be prepared in parallel.

If a component is used only by an optional feature, it can initialize after the main application has started serving core features. In that case, unready state should be exposed at the scope of that corresponding feature.

### 2.3. Ordering Accidentally Imposed by Bootstrap

Some ordering exists solely because all calls were placed sequentially inside the same function. For example, telemetry is initialized after the report worker merely due to line order, even though neither depends on the other.

To spot this kind of coupling, ask: if we swap the order of these two steps, does it violate any data, contract, or lifecycle constraint? If not, they are independent branches and need not be locked into a single global sequence.

## 3. Modeling Initialization as a Dependency Graph

Instead of treating bootstrap as a linear list, describe components and the readiness conditions they require.

Example:

```mermaid
flowchart TD
    CFG["Load and validate config"]
    DB["Database pool"]
    TEL["Telemetry exporter"]
    REPO["Repository"]
    CACHE["Catalog cache"]
    API["HTTP API"]
    EMAIL["Email sender"]
    REPORT["Report worker"]
    CFG --> DB
    CFG --> TEL
    DB --> REPO
    REPO --> CACHE
    REPO --> API
    CACHE --> API
    DB --> REPORT
    CFG --> EMAIL
```

The diagram shows that config is a shared prerequisite, the database must be ready before the repository, while telemetry and email can initialize independently of the repository branch. The HTTP API requires the core dependencies used by its routes. The report worker can be launched afterward or on its own lifecycle.

A dependency graph answers three questions:

- Which components actually depend on which others?
- Which branches can initialize in parallel?
- Which components are required for the application to serve, and which are needed only for a single feature?

If the graph contains a cycle—for instance, A needs B to be ready and B needs A to be ready—either responsibility boundaries or initialization contracts are poorly drawn. Extract shared configuration, use a factory, or split initialization phases to break cyclic dependencies rather than inventing an arbitrary call order.

## 4. Publishing Readiness per Component

A single `initialize()` method rarely communicates which stages a component has completed. Distinguish among starting, completing initialization, and being able to accept work.

### 4.1. Lifecycle States

| State | Meaning | Appropriate behavior |
|---|---|---|
| `NEW` | Not yet started | Does not accept requests |
| `STARTING` | Creating resources or connecting dependencies | Does not advertise readiness |
| `READY` | Required conditions for the capability are met | Can accept corresponding work |
| `DEGRADED` | An auxiliary capability is down while others continue serving | Restricts only the affected feature |
| `STOPPING` | Draining work and releasing resources | Rejects new work, finishes in-flight work per policy |
| `STOPPED` | Stopped | Accepts no work |
| `FAILED` | Cannot continue under recovery policy | Reports clear failure and awaits intervention or restart |

Not every component needs all of these states. What matters is that the lifecycle contract specifies which states are observable and which operations are valid in each state.

### 4.2. `start()` Does Not Always Mean `ready`

A worker might launch a background task and return immediately while still connecting to a broker. If callers assume `start()` returning means the worker can already receive messages, requests may be sent prematurely.

Specify one of these contracts clearly:

- `start()` only launches the process or background task;
- `wait_until_ready(timeout)` waits for a specific readiness condition;
- `start_and_wait_ready(timeout)` returns only once the component is ready;
- optional components publish their own readiness and do not block unrelated features.

Never use a fixed `sleep()` duration to guess readiness. Readiness signals must rely on verifiable conditions such as a confirmed connection, registered subscription, or loaded required data.

### 4.3. Application-Level vs. Capability-Level Readiness

An application may be ready to serve the order lookup API even while email sending is not yet ready. If a single health endpoint marks the whole system unready because of email, the orchestrator may stop routing all traffic to the instance.

Distinguish among:

- **Liveness:** whether the process is still alive or deadlocked and needs a restart.
- **Startup:** whether the initial startup phase has completed.
- **Overall readiness:** whether the application can accept core traffic.
- **Capability readiness:** whether a specific feature such as email, reporting, or search can operate.

Overall readiness should reflect the dependencies genuinely needed to serve traffic routed to the process. Optional capability states should be tracked separately so callers can respond within the proper scope.

## 5. Organizing Bootstrap into Independent Phases

A clear initialization workflow can follow these phases:

1. Load and validate configuration, secrets, and deployment parameters.
2. Concurrently initialize independent required dependencies.
3. Initialize components that depend on results from the previous phase.
4. Publish readiness for core capabilities.
5. Start workers or optional capabilities under their own lifecycles.
6. Monitor status, apply bounded retries, and support graceful shutdown.

Python example using `asyncio.TaskGroup` to initialize database and telemetry concurrently before creating the repository and cache:

```python
import asyncio


async def start_core(database, telemetry, config):
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(database.start())
            group.create_task(telemetry.start())

        await database.wait_until_ready(timeout=10)
        await telemetry.wait_until_ready(timeout=5)

        repository = OrderRepository(database)
        catalog_cache = CatalogCache(repository)
        await catalog_cache.load_initial_data()

        return repository, catalog_cache
    except BaseException:
        await asyncio.gather(
            database.close(),
            telemetry.close(),
            return_exceptions=True,
        )
        raise
```

Here, `TaskGroup` runs the two independent initialization steps concurrently and cancels the remaining task if either fails. Once both finish, the application waits for readiness before building database-dependent components. If core initialization fails, already-opened resources are closed in the cleanup path.

In production code, distinguish `CancelledError` from startup errors, ensure `close()` is safe when a component has only partially started, and enforce timeouts on steps that could hang. If compatibility with Python versions older than 3.11 is needed, use the runtime's equivalent task-management primitives.

### 5.1. Block Only What Genuinely Needs Blocking

Once core services are ready, the HTTP server can begin serving. The email sender is an optional capability that can initialize separately:

```python
async def initialize_optional_email(email_sender, capability_status):
    try:
        await email_sender.start()
        await email_sender.wait_until_ready(timeout=5)
        capability_status.mark_ready("email")
    except Exception as exc:
        capability_status.mark_degraded("email", reason=str(exc))
```

The application can run this in the background and retain the task handle for shutdown management:

```python
email_startup_task = asyncio.create_task(
    initialize_optional_email(email_sender, capability_status)
)
await http_server.start()
```

In a real system, store and monitor background tasks, handle cancellation, avoid swallowing unexpected exceptions, and define a retry policy. If email is not ready, the email-sending use case should return a capability-unavailable error or enqueue the notification in an outbox for later delivery, depending on the business contract. APIs that do not require email continue operating normally.

### 5.2. Do Not Turn Every Dependency into Optional

Decoupling startup does not mean allowing the system to serve when a mandatory dependency is broken. If the database is the primary data store for the orders API, that API cannot claim to be ready when the database is down.

Classify dependencies per capability. The orders API may require the database; the report-viewing API may need the report store; notifications may need the email provider or an outbox. A dependency may be mandatory for one capability while unnecessary for another.

## 6. Lazy Initialization and On-Demand Initialization

One way to reduce system-wide initialization requirements is to create certain dependencies only when a feature actually needs them. This is *lazy initialization*.

For example, a heavy report-export client is created only when a report is requested:

```python
class ReportService:
    def __init__(self, report_client_factory):
        self._factory = report_client_factory
        self._client = None

    def _get_client(self):
        if self._client is None:
            self._client = self._factory.create()
        return self._client

    def generate(self, report_request):
        return self._get_client().generate(report_request)
```

Lazy initialization can reduce startup time and avoid allocating unused resources. However, the first call pays the initialization cost and may hit connection errors. If a feature requires predictable latency, warm it up beforehand or initialize the dependency in its own lifecycle before marking the capability ready.

In concurrent environments, `_get_client()` must guard initialization to avoid creating duplicate clients unintentionally. If the client holds resources requiring cleanup, manage its lifecycle and close it on shutdown. Never use lazy initialization to conceal a mandatory dependency or bypass readiness checks.

## 7. Reducing Cyclic Dependencies During Initialization

A rigid startup sequence is sometimes a symptom of a dependency cycle:

- `OrderService` needs `NotificationService` to send confirmations;
- `NotificationService` needs `OrderService` to read order details;
- both services seem to require the other to finish construction first.

Arbitrarily ordering initialization or passing an incomplete object only hides the issue. Identify what each side truly needs and split contracts accordingly.

For example, `OrderService` can depend on `OrderRepository` and `NotificationPort`; `NotificationService` receives the payload to send via a command rather than calling back into all of `OrderService`. Or the application publishes `OrderConfirmed` for an independent handler to send notifications. The right choice depends on synchronous requirements, consistency, and event-delivery guarantees.

Common remedies include:

- moving creation and wiring to the composition root;
- using factories to construct groups of objects once foundational dependencies are ready;
- extracting small focused contracts matching actual needs instead of injecting an entire service;
- converting reverse calls into events when asynchronous semantics fit;
- eliminating overlapping responsibilities that force two modules to know about each other.

Do not introduce events merely to break a dependency cycle if the caller needs an immediate synchronous result and cannot tolerate eventual consistency. Choose the mechanism according to the business contract.

## 8. Handling Initialization Failures and Recovery

A bootstrap involving multiple components can fail partway through. For example, the database is open and telemetry is initialized, yet the cache fails to load required data. A clear policy is needed for opened resources and application state.

### 8.1. Cleanup in Reverse Order

If B was initialized on top of A, stopping typically requires stopping B before releasing A. This follows the reverse order of the dependency graph. A lifecycle coordinator can track successfully started components and close them in the appropriate order.

Cleanup should be idempotent, or at least safe to call after partial initialization. Never assume every component finished `start()` if one step in a startup group failed.

### 8.2. Bounded Timeouts and Retries

Waiting for readiness must not be unbounded. Every mandatory dependency needs an appropriate timeout and deterministic error reporting. Retries should be bounded and use backoff and jitter when multiple processes may retry concurrently.

Initialization retries are safe only when the operation is repeatable or can recognize prior attempts. If a step created an external resource and the response was lost, retrying might create duplicate resources. Adapters must handle idempotency or reconciliation.

### 8.3. Distinguishing Mandatory Failures from Optional Capability Failures

If the database is unavailable, the application should not serve APIs that depend on it. If the email provider is unavailable, the system can mark the email capability degraded, persist outgoing messages to an outbox, or reject direct-send operations specifically.

Never catch all errors and proceed with startup silently without reporting state. Callers need to know which capabilities are operational in order to make sound decisions.

## 9. Shutdown Also Needs to Avoid Rigid System-Wide Sequencing

Temporal coupling appears not only at startup. During shutdown, one component may still be using another dependency. For example, a worker needs the database to finish an in-flight message; closing the database first can prevent the worker from committing or acknowledging work.

A typical shutdown sequence includes:

1. Stop accepting new work at the HTTP server and message consumers.
2. Wait for in-flight requests or messages to finish within a grace period.
3. Stop workers and schedulers that depend on the database or broker.
4. Flush telemetry, outboxes, or buffers according to contract.
5. Close clients, connection pools, and background resources.

Shutdown order is usually the reverse of dependency direction: consumers stop before broker clients; repositories stop running queries before the database pool closes. If a task does not finish within the grace period, define a cancellation or post-restart recovery policy.

Do not maintain a separate shutdown list disconnected from the dependency graph. Trace who uses which resource and ensure consumers stop before releasing the resource.

## 10. Testing Bootstrap Independence

Tests can verify that the system no longer depends on an unnecessary linear sequence.

### 10.1. Testing Parallel Initialization of Independent Components

Use fakes equipped with events or barriers to verify that two independent steps start before either completes. Never use `sleep()` to infer execution scheduling.

### 10.2. Testing Capability-Level Readiness

Simulate an email sender failure while the database and API remain ready. Verify that overall API readiness stays healthy, the email capability reports degraded, and email-sending operations behave according to contract.

### 10.3. Testing Mandatory Dependencies

Simulate an unreachable database. Verify that the application does not advertise API readiness and refuses database-dependent requests. Check that startup failure reports sufficient diagnostics for operators.

### 10.4. Testing Cleanup After Partial Initialization

Force one component to fail after other components have already opened resources. Verify that opened resources are closed in the right order without leaking background tasks or connections.

### 10.5. Testing Shutdown During In-Flight Work

Hold an in-flight request or message, initiate shutdown, and verify that the system stops accepting new work, allows current work to complete within the deadline, and only then closes dependencies.

## 11. Process for Designing Loosely Coupled Bootstrap

When an application currently has a long initialization chain, follow these steps:

1. **List components and resources.** Inventory databases, caches, workers, servers, external clients, and background tasks.
2. **Identify real dependencies.** For each component, state the prerequisites required before it can operate.
3. **Classify criticality.** Determine which dependencies are required for the whole app, for one capability, or only for optional tasks.
4. **Draw the dependency graph.** Identify independent branches that can initialize concurrently and cycles that must be resolved.
5. **Define lifecycles and readiness.** Specify the meaning of `start`, `ready`, `degraded`, `stop`, timeouts, and errors.
6. **Organize the composition root/coordinator.** Initialize by dependency layers; run independent steps concurrently; manage background tasks and cleanup.
7. **Expose appropriate readiness.** Overall readiness reflects core features; optional capabilities expose separate status.
8. **Test failures and shutdown.** Cover partial initialization, timeouts, retries, cleanup, and in-flight work.

During reviews, ask: which component actually has to wait for which, and which exact features are affected when a dependency is unavailable? If the answer is "the entire application" for every dependency, check whether bootstrap is imposing an overly broad wait scope.

## 12. Conclusion

A rigid system-wide initialization sequence creates temporal coupling among components even when they have no data or functional dependency on each other. It slows startup, widens failure blast radius, and causes lifecycle changes in one module to ripple across others.

Model the dependency graph, separate mandatory prerequisites from independent steps, publish capability-level readiness, and manage initialization, recovery, and shutdown in an explicit lifecycle coordinator. Initialize concurrently when safe, defer optional dependencies where appropriate, and keep core dependencies mandatory. This structure eliminates reliance on a single global sequence while ensuring each component receives work only after its actual prerequisites are satisfied.
