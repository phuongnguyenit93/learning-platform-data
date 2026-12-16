# Temporal Coupling Through Call Order and Readiness Timing

**Chapter:** Coupling Types  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

One component can depend on another even when they communicate through a very small interface or API. If the caller must invoke operations in an implicit order, or may only call when the receiver has finished initialization, the two sides share **temporal coupling**. Correct behavior depends on when and in what sequence operations occur.

Temporal coupling commonly appears in object lifecycles, application startup, database connections, asynchronous processing, event subscriptions, and inter-service communication. It can cause failures even when data types and method signatures are completely valid: calling `send()` before `connect()`, emitting events before consumers subscribe, or accepting requests before a service is ready.

Loose-coupling design must make ordering and timing preconditions explicit. When an operation depends on prior state, the contract should express that condition, manage lifecycle in a single clearly responsible place, or provide a reliable readiness signal. Not every ordering constraint can be eliminated; what matters is preventing required sequences from becoming implicit knowledge every caller must memorize.

## 1. Two Common Forms of Temporal Coupling

### 1.1. Dependency on Call Order

One operation only makes sense after another operation has occurred. For example:

```python
client = ReportClient()
client.load_schema()
client.connect()
client.run_report("monthly-sales")
```

This snippet can fail if `load_schema()` requires an open connection, or `run_report()` works only after both schema and connection are ready. The caller must know the exact sequence. If another caller skips a step or swaps the order, errors surface only at runtime.

This remains temporal coupling even when `ReportClient` is passed via dependency injection. DI clarifies who supplies the object, yet does not automatically clarify what state the object is in or which methods the caller must invoke beforehand.

### 1.2. Dependency on Readiness Timing

An operation succeeds only when a resource or service is ready. For instance:

- An application accepts HTTP requests before database connections finish establishing.
- A consumer processes messages before configuration and credentials finish loading.
- A module emits an event before subscribers are registered.
- A background job reads from a cache while initial data preloading is still running.

Here, the intended sequence may be right, yet execution timing is premature. Without a readiness signal, callers often guess using arbitrary wait times or retries.

### 1.3. Race Windows Between Operations

In concurrent environments, two operations can interleave. For example, one thread checks `is_ready == True`, while another thread begins closing the connection immediately afterward. The first operation passes the check only to discover the resource was closed.

This is a timing and synchronization issue, not merely a missing status check. Lifecycle contracts must specify how active work coordinates with shutdown, rather than relying on an isolated status flag check.

## 2. Why Temporal Coupling Increases Risk

Temporal coupling introduces assumptions that are invisible in API signatures:

- **Callers must memorize sequences.** Documentation or examples may show `initialize()` then `execute()`, yet compilers usually cannot prevent out-of-order calls.
- **Internal state leaks outward.** Callers have to know whether an object is newly constructed, connected, loaded, or closing.
- **A change in one place affects many callers.** If initialization order changes, every place coordinating the lifecycle itself may need updates.
- **Failures depend on environment and load.** Fast startups can hide race conditions; slower machines or delayed external services expose the bugs.
- **Tests easily become nondeterministic.** Tests relying on `sleep()` may pass or fail intermittently depending on OS scheduling and machine load.
- **Hard to recover from partial failures.** One initialization step succeeds, the next fails, leaving resources or state half-built.

An interface can decouple a caller from an implementation without removing timing assumptions. If a contract merely lists `connect()`, `load()`, and `execute()` without stating preconditions, actual coupling remains high.

## 3. Example: An Object Requiring Callers to Manage Initialization Order

Suppose a search service uses an index loaded from disk:

```python
class SearchService:
    def __init__(self, index):
        self._index = index
        self._ready = False

    async def initialize(self):
        await self._index.open()
        await self._index.load_metadata()
        self._ready = True

    async def search(self, query):
        if not self._ready:
            raise RuntimeError("SearchService is not ready")
        return await self._index.search(query)
```

Every caller must remember to call `await service.initialize()` before `search()`. A caller that forgets initialization receives a runtime error. If two callers call `initialize()` concurrently, the index may be opened or metadata loaded twice. If initialization fails midway, the object still exists without a clear contract on retrying or releasing resources.

One improvement is moving the required sequence into an asynchronous factory. The factory returns the service only after mandatory initialization steps finish:

```python
class SearchService:
    def __init__(self, index):
        self._index = index

    @classmethod
    async def create(cls, index):
        await index.open()
        await index.load_metadata()
        return cls(index)

    async def search(self, query):
        return await self._index.search(query)
```

Caller usage:

```python
service = await SearchService.create(index)
results = await service.search("loose coupling")
```

The factory gathers initialization order into a single point and publishes the object only once ready. This is a form of lifecycle encapsulation: callers need a usable `SearchService`, without knowing each step of opening the index and loading metadata.

In a real application, the factory must also handle initialization failures. If `open()` succeeds but `load_metadata()` fails, it must close the index or transfer resource ownership to an explicit cleanup mechanism. If the object can transition to a stopped state while in use, methods must also define behavior in that state.

## 4. Making Readiness Preconditions Explicit

### 4.1. Expose Components Only After Initialization Completes

For mandatory dependencies, the composition root (where application components are created and wired) can initialize them in order before accepting work:

```python
async def build_application(config):
    database = Database(config.database_url)
    await database.connect()

    await database.run_migrations()

    repository = UserRepository(database)
    service = UserService(repository)
    return Application(service)


app = await build_application(config)
await app.serve()
```

Here, the application begins serving requests only after the database connects and migrations complete. Ordering is centralized at startup instead of requiring every request to check and wait on dependencies itself.

Not every dependency needs to block the entire startup process. An optional feature can be tracked as separately unready and return an appropriate status when invoked. The decision depends on business requirements: which features are mandatory for safe operation, and which can be temporarily unavailable.

### 4.2. Use Readiness Signals Instead of Time Guessing

When initialization runs concurrently or components run in the background, callers may need an explicit readiness signal. Signals can be futures/promises, events, condition variables, state-machine states, or health-endpoint responses.

Example with `asyncio.Event`:

```python
import asyncio


class MessageWorker:
    def __init__(self, broker):
        self._broker = broker
        self._ready = asyncio.Event()

    async def run(self):
        await self._broker.connect()
        await self._broker.subscribe("orders")
        self._ready.set()
        await self._consume_messages()

    async def wait_until_ready(self, timeout=5):
        await asyncio.wait_for(self._ready.wait(), timeout=timeout)
```

An orchestrator can await `wait_until_ready()` before dispatching work to the worker. This signal represents a specific condition: the connection is open and the subscription is confirmed. It is far more meaningful than waiting a fixed two seconds and assuming the worker is ready.

In a complete implementation, tie readiness to the entire lifecycle. If the worker errors or begins shutting down, readiness must be revoked; if the connection is re-established, readiness is published only after the subscription is active again. Also define timeouts, task cancellation, and startup failures so callers do not wait forever.

### 4.3. Distinguish Startup, Ready, and Serving States

A simple boolean flag is sometimes insufficient. A component may have states such as:

| State | Meaning | Appropriate Behavior |
|---|---|---|
| `NEW` | Initialization has not started | Not yet accepting business requests |
| `STARTING` | Connecting or loading resources | Report not ready; allow bounded waiting |
| `READY` | Mandatory preconditions satisfied | Accept and process requests |
| `STOPPING` | Stopping intake and releasing resources | Reject new requests; finish or cancel in-flight work per policy |
| `STOPPED` | Stopped | Reject all requests |
| `FAILED` | Unrecoverable startup or runtime failure | Report failure and await recovery or restart |

A state machine helps the contract express valid transitions. For example, `STARTING` can transition to `READY` or `FAILED`; `READY` can transition to `STOPPING`; a `STOPPED` object should not silently revert to `READY` unless a defined restart workflow exists.

Across multiple threads or coroutines, checking state and starting an operation must coordinate with shutdown. Merely checking `READY` and executing afterward allows state to change between the two steps. Locks, semaphores, request-draining mechanisms, or a lifecycle-management abstraction may be needed to avoid closing resources while operations still use them.

## 5. Handling Temporal Coupling in Common Scenarios

### 5.1. Initialization and Dependency Injection

Constructors should receive dependencies already created in a valid state. Avoid launching background tasks, performing lengthy I/O, or implicitly opening connections inside synchronous constructors, since callers cannot easily tell when the object is truly usable.

If initialization requires I/O, use an asynchronous factory or a centralized bootstrap step. The dependency assembly point must wait for mandatory dependencies to become ready before passing them to business components or serving requests.

DI clarifies where dependencies come from; factories or lifecycle managers clarify when dependencies can be used. The two mechanisms solve different parts of the problem.

### 5.2. Event Subscription and Emission

For in-memory internal events, the order of subscriber registration and event emission can decide whether a subscriber receives an event. If a producer emits a transient event before a subscriber registers, the event may be lost.

If business requirements demand guaranteed event delivery, use acknowledged subscriptions or persistent event storage. With message brokers, consumers typically create subscriptions, confirm readiness, and manage offsets/acknowledgments. For events that must be emitted alongside data writes, a transactional outbox avoids cases where data commits while the event is never emitted.

Do not treat "waiting for consumers to start" with a `sleep()` interval as a delivery guarantee. Startup duration varies by load and environment; contracts must rely on explicit acknowledgments or appropriate durable storage.

### 5.3. Calling Services Over a Network

A service may have opened its TCP or HTTP port without being ready to execute business logic. For example, the process is running but has not yet connected to the database, loaded models, or completed migrations.

Distinguish operational probes:

- **Liveness:** whether the process is still alive or hung; used to decide whether to restart.
- **Readiness:** whether the process can accept the requested type of work yet; used to route traffic.
- **Startup:** whether the application has finished initial startup; useful when startup can take a long time.

Readiness should reflect dependencies genuinely required for serving. If every optional dependency makes the endpoint report unready, the application may be pulled from traffic even while most features still work. Conversely, reporting ready too early sends requests while the system cannot yet process them.

On the caller side, set bounded timeouts and handle transient errors intentionally. Retries should use backoff and attempt limits; for operations that might be re-sent, require idempotency keys or duplicate-prevention mechanisms. Retries do not replace readiness checks and do not make unsafe operations safe.

### 5.4. Transactions and Scoped-Lifecycle Resources

Some operations inherently have a required sequence, such as starting a transaction before reading/writing and committing or rolling back before returning a resource to a pool. Rather than forcing callers to manually invoke `begin()`, `commit()`, and `close()` across many branches, a context manager can encapsulate the lifecycle:

```python
async with database.transaction() as transaction:
    await transaction.execute(
        "UPDATE accounts SET balance = balance - ? WHERE id = ?",
        (amount, source_account_id),
    )
    await transaction.execute(
        "UPDATE accounts SET balance = balance + ? WHERE id = ?",
        (amount, destination_account_id),
    )
```

A context manager clarifies transaction scope and ensures both normal and error exits pass through proper completion logic. Callers still decide transaction contents without having to manage every resource-cleanup step manually.

## 6. Do Not Use Fixed Delays to Mask Readiness Conditions

A common workaround is adding a fixed wait:

```python
await start_worker()
await asyncio.sleep(2)
await worker.process_next()
```

This assumes the worker is always ready within two seconds. On a developer machine, that assumption may hold; under heavy load or slow dependencies, it fails. When the worker starts quickly, the program wastes time.

Fixed delays are suitable for rate throttling in certain cases, not as a readiness confirmation signal. Wait on an observable condition, with a timeout to bound waiting time:

```python
await worker.wait_until_ready(timeout=5)
await worker.process_next()
```

If time expires, the caller must receive an explicit error and decide whether to retry, reject the request, or halt startup. Do not proceed as if the dependency were ready.

## 7. Testing Temporal Coupling

Tests must cover valid ordering, premature calls, and state transitions during operation:

1. **Test initialization order:** verify that factories return only after all mandatory steps finish.
2. **Test readiness:** verify that early requests wait boundedly or are rejected according to the contract.
3. **Test mid-startup failures:** simulate a failed initialization step and verify opened resources are released.
4. **Test shutdown:** verify the system stops accepting new requests, drains or cancels in-flight work per policy, and only then closes dependencies.
5. **Test concurrency:** run two concurrent operations to ensure no unintended double initialization or use-after-close occurs.

Use fakes, futures, events, or barriers to control exact timing in tests. Avoid relying on `sleep()` in hopes that a task has reached the desired step.

For instance, a test can block the connect step with an event, assert the worker does not yet report ready, then release the event and assert the worker reports ready only after subscription completes. This tests ordering relationships deterministically regardless of machine speed.

Alongside unit tests, include integration tests where readiness depends on real systems, such as confirming the database accepts queries or the broker confirms subscriptions. Test doubles can verify application sequencing, yet cannot prove an external service is ready in the deployment environment.

## 8. When Should Ordering Be Kept vs. Removed?

Not every sequence is poor design. A transaction must begin before data operations; a file must be opened before reading; a consumer must have a subscription before expecting messages. These relationships stem from the semantics of the work.

Keep a sequence when it reflects a real rule and cannot be replaced by an atomic operation or different contract. In that case, make it visible via APIs, state machines, context managers, factories, or readiness signals. Centralize coordination in the lifecycle-owning component rather than forcing multiple callers to coordinate themselves.

Re-examine the design when:

- callers must invoke multiple methods in an order not expressed in the contract;
- the same initialization sequence is duplicated in many places;
- an operation only works within an unclear, narrow timing window;
- callers use `sleep()` or arbitrary polling to guess state;
- changing one module's startup order breaks unrelated components;
- objects enter half-initialized states without APIs specifying how to recover or release resources.

Ask: **If a new caller looks only at the public contract, can they tell when an operation is valid and what to do if the dependency is not ready?** If the answer is no, the boundary is exposing an unmanaged temporal dependency.

## 9. Process for Designing Boundaries with Temporal Preconditions

When a component depends on order or readiness, follow these steps:

1. **List states and preconditions.** Identify which operations require connections, configuration, subscriptions, or data to be ready.
2. **Identify lifecycle ownership.** Pick a factory, composition root, or lifecycle manager responsible for initialization, publishing readiness, and shutting down resources.
3. **Encode preconditions into the contract.** Use factories returning ready objects, readiness-wait APIs with timeouts, context managers, or suitable state machines.
4. **Specify failure behavior.** Define timeouts, retries, cancellation, cleanup, and re-initialization capability.
5. **Coordinate with concurrent access.** Ensure state checks, work intake, and resource teardown do not introduce race conditions.
6. **Test with deterministic synchronization.** Control ordering via events or barriers, testing both success paths and mid-flight failures.

## 10. Conclusion

Temporal coupling arises when a component's behavior depends on call order, lifecycle state, or when dependencies become ready. It can exist even when components are separated behind interfaces and dependency injection, because contracts may still leave callers guessing the sequence.

Make temporal conditions explicit by encapsulating initialization, managing lifecycles in one place, publishing readiness with verifiable signals, and defining behavior on timeouts or failures. Keep inherent business sequences in the contract and test them deterministically. Callers can then rely on clear collaboration conditions, while the system suffers fewer bugs from premature startup, out-of-order calls, and timing races.
