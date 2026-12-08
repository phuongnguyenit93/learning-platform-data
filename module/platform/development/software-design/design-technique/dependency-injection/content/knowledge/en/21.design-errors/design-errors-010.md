# Construction with uncontrolled side effects or leaking `this`

## 1. Constructors should establish valid state, not silently run the system

In **Dependency Injection (DI)**, dependencies are supplied to an object from the outside, typically via **constructor injection**. The **composition root** chooses implementations, creates and wires the object graph, determines scopes, and manages resources. This expresses **Inversion of Control (IoC)**: separating the responsibility of *using* collaborators from *creating and wiring* them.

A major design error occurs when **a constructor performs uncontrolled side effects**, or **exposes the `this` reference externally before initialization finishes**. Examples include:

- Connecting to a database, making HTTP calls, writing files, or sending emails right inside a constructor.
- Subscribing itself as a listener on a global event bus.
- Starting a thread, scheduled job, or async task and passing `this` into the callback.
- Calling a method that subclasses can override from inside a constructor.
- Inserting `this` into a registry, static field, shared collection, or active collaborator.
- Publishing an event that causes a callback to re-enter the still-constructing object.

These actions can let an instance be used **while its state is incomplete**, create resources with unclear owners, trigger mid-construction failures, and hamper testing.

The point is not "a constructor must never call any method or use `new`." Constructors still need to **validate parameters**, compute derived values, establish invariants, make defensive copies, and optionally create internal data objects. The mistake is introducing **external side effects** or **uncontrolled control flow** while the object is not yet ready.

**After this lesson, you will be able to:**

1. Distinguish pure state initialization from initialization with side effects outside the object's boundary.
2. Explain `this` escape, including synchronous-callback cases before multiple threads are even involved.
3. Recognize calling overridable methods from constructors and the risk of observing incomplete state.
4. Separate **construct → assemble → start/subscribe → serve → stop/close** in plain Java.
5. Write fake-based tests to detect premature callbacks, leftover registrations, and unrolled-back startup failures.
6. Identify limits around thread safety, safe publication, scope, and lifecycle before using a DI container.

## 2. Which side effects should be avoided in constructors?

### 2.1. Categorizing by impact

| Action | Reasonable in constructor? | Reason |
| --- | --- | --- |
| Assigning `final` fields, `Objects.requireNonNull`, validating invariants | **Usually reasonable** | Establishes valid state without handing control to external systems. |
| Copying an input `List`, building value objects, creating internal collections | **Usually reasonable** | Data owned by the object itself; check cost and size. |
| Reading already-passed config, computing derived values | **Usually reasonable** if side-effect-free | Does not make construction depend unnecessarily on external services. |
| Opening sockets, connecting to DB, calling REST APIs, fetching network secrets | **Strongly reconsider** | Can be slow, fail mid-way, involve retries/timeouts, and resources must be closed. |
| Sending emails, charging payments, writing audits, updating external state | **Usually inappropriate** | Business behavior with side effects occurs merely by calling `new`. |
| Registering event listeners, timers, or shutdown hooks | **Risky** | Publishes `this` and creates subscriptions outliving the constructor. |
| Calling `Thread.start()` or submitting tasks capturing `this` | **High risk** | Thread/callback may run before all fields are initialized. |
| Calling an overridable method inside a constructor | **High risk** | Subclass field initializers/constructors have not run when the override executes. |

**Deliberate exception:** a type directly representing a resource—such as a stream or client whose constructor opens a resource per library API—may allocate during creation. Even then, **the composition root or factory must manage ownership**, and the constructor/factory itself must clean up allocated resources if construction fails. Do not extrapolate from that to allow arbitrary business classes to open resources implicitly.

### 2.2. Three hidden costs

1. **Time cost:** `new Service(...)` can unexpectedly block waiting on connections or timeouts; startup and test times depend on the network.
2. **Resource cost:** a constructor can open thread pools, sockets, listeners, or file handles; a failure mid-way loses any handle on which to call `close()`.
3. **Behavioral cost:** subscribing to events or running jobs is an observable side effect; tests constructing the object just to check one simple method inadvertently trigger other systems.

Constructor injection moves **selecting dependencies** out of the consuming class. Still, if a dependency implementation itself starts threads or registers callbacks inside its constructor, DI **does not automatically fix that lifecycle bug**. Inspect concrete adapter construction and bootstrap policies too.

## 3. What is `this` escape really?

**`this` escape** happens when **a reference to the object under construction** becomes accessible to external code before the constructor completes. "External" does not require another thread; a collaborator can invoke a callback **synchronously right during registration**, causing the object to be used prematurely.

Dangerous example:

```java
final class PriceListener implements EventListener {
    private final String label;

    PriceListener(EventBus bus) {
        bus.subscribe(this);       // Exposes this externally too early.
        this.label = "READY";      // Field not yet assigned during subscribe.
    }

    @Override
    public void onEvent(String event) {
        System.out.println(label); // May observe null.
    }
}
```

`EventBus` and `EventListener` here are illustrative contracts; the complete version appears in Section 5. If `subscribe` calls `onEvent` before returning, `label` **has not yet been assigned**, and the callback sees the default `null`. Java does not forbid calling instance methods or passing `this` from a constructor, so the code compiles cleanly despite causing runtime bugs.

### 3.1. Common reference-escape paths

```java
// Standalone conceptual snippets, not a complete runnable file.

// 1. Inserting into a registry accessed elsewhere.
globalRegistry.add(this);

// 2. Registering a callback referencing the object directly.
eventBus.subscribe(this);

// 3. Lambda capturing this implicitly via an instance method.
executor.execute(() -> this.process());

// 4. Giving a thread access to this before the constructor finishes.
new Thread(this::runLoop).start();

// 5. Passing this to a collaborator that may store it or call back.
otherComponent.bind(this);
```

These examples carry varying risk depending on whether the collaborator stores the reference or invokes callbacks right away. However, **a constructor cannot control everything done by code receiving `this`**, especially when collaborators own separate threads or queues.

A lambda need not contain the keyword `this` to capture the instance:

```java
executor.execute(() -> handleEvent());
```

Because `handleEvent()` is an instance method, the lambda captures a reference to the current object. Deferring execution to an executor **does not guarantee** it runs after the constructor finishes: the executor can schedule it immediately.

### 3.2. This is not purely a multi-threading issue

Suppose an event bus delivers a `SUBSCRIBED` event to subscribers **immediately upon registration**. Timeline:

```text
new Listener(bus)
     |
     v
constructor begins
     |
     v
bus.subscribe(this) ------> bus calls onEvent("SUBSCRIBED")
     |                               |
     |                               v
     |                       reads unassigned field
     |
     v
remaining fields assigned
     |
     v
constructor returns
```

The failure occurs on **the exact same thread**. No race condition is needed to observe `null` state or unestablished invariants.

### 3.3. Across multiple threads: relation to the Java Memory Model

When `this` escapes before the object is fully constructed, other threads can observe uninitialized state, stale values, or unsafe publication without proper synchronization. Special guarantees for `final` fields apply only to **properly constructed objects** (where no reference escapes during construction). Once `this` escapes early, you can no longer rely on those guarantees for safe publication.

Not every `this` leak is guaranteed to trigger a visible bug on every run; the danger is that **initialization contracts and safe-publication guarantees no longer hold**. Marking fields `volatile` or adding `synchronized` in one place does not solve callbacks firing before valid data even exists.

## 4. Calling overridable methods in constructors: a related risk

Another pattern—without necessarily leaking `this` into a registry—that **lets incomplete object logic run too early** is calling an overridable method from a superclass constructor.

```java
import java.util.ArrayList;
import java.util.List;

abstract class BaseWorker {
    BaseWorker() {
        onReady(); // Virtual dispatch to subclass override.
    }

    abstract void onReady();
}

final class ChildWorker extends BaseWorker {
    private final List<String> messages = new ArrayList<>();

    @Override
    void onReady() {
        // Inside BaseWorker's constructor, ChildWorker's initializer
        // has not run yet, so messages can still be null.
        System.out.println(messages == null ? "NOT_READY" : "READY");
    }
}
```

Running `new ChildWorker()` prints `NOT_READY`. Initialization order matters here: the superclass constructor runs before subclass instance-field initializers and constructor bodies.

**How to avoid:** never call overridable methods in a constructor to "finish configuration" or "signal readiness." Keep invariant setup in appropriate `private`/`final` methods or constructors; move behavioral extension to a `start()` step invoked by the composition root **after** the object graph has finished constructing.

Distinguish clearly: **calling overridable methods in a constructor** is a bug of dispatching into an uninitialized subclass; **`this` escape** is publishing a reference to an incomplete object. The two are related yet not identical.

## 5. Runnable example: listener registered before constructor finishes

To observe the bug deterministically, let us create a **simulated, synchronous** event bus that invokes listeners immediately inside `subscribe`. Then compare:

- **`UnsafeReceiver`** registers `this` inside its constructor before assigning `name`.
- **`SafeReceiver`** receives dependencies and finishes establishing state inside its constructor.
- **`SafeAssembly`** sits at the assembly boundary: instantiates the receiver, subscribes **after the constructor returns**, holds the registration token, and closes it at scope end.

Save everything into `ConstructorEscapeDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

interface EventListener {
    void onEvent(String event);
}

interface Registration extends AutoCloseable {
    @Override
    void close();
}

// Simulated bus: subscribe invokes callback synchronously with "SUBSCRIBED".
// Sequential use only; not a thread-safe production bus.
final class DemoEventBus {
    private final List<EventListener> listeners = new ArrayList<>();

    Registration subscribe(EventListener listener) {
        Objects.requireNonNull(listener, "listener");
        listeners.add(listener);

        try {
            // Callback may run before subscribe returns.
            listener.onEvent("SUBSCRIBED");
        } catch (RuntimeException | Error failure) {
            listeners.remove(listener);
            throw failure;
        }

        // A registration token owning the right to cancel this subscription.
        return new Registration() {
            private boolean closed;

            @Override
            public void close() {
                if (!closed) {
                    closed = true;
                    listeners.remove(listener);
                }
            }
        };
    }

    void publish(String event) {
        Objects.requireNonNull(event, "event");
        // Snapshot ensures example does not break on list modification during callbacks.
        for (EventListener listener : new ArrayList<>(listeners)) {
            listener.onEvent(event);
        }
    }

    int listenerCount() {
        return listeners.size();
    }
}

// Recording contract so tests can easily swap in a fake.
interface EventRecorder {
    void record(String entry);
}

final class ListEventRecorder implements EventRecorder {
    private final List<String> events = new ArrayList<>();

    @Override
    public void record(String entry) {
        events.add(entry);
    }

    List<String> snapshot() {
        return new ArrayList<>(events);
    }
}

// COUNTER-EXAMPLE: constructor registers this before assigning name.
// Also drops the registration token, preventing clean unsubscription.
final class UnsafeReceiver implements EventListener {
    private final EventRecorder recorder;
    private final String name;

    UnsafeReceiver(DemoEventBus bus, EventRecorder recorder) {
        this.recorder = Objects.requireNonNull(recorder, "recorder");
        Objects.requireNonNull(bus, "bus").subscribe(this);
        this.name = "UNSAFE";
    }

    @Override
    public void onEvent(String event) {
        recorder.record(String.valueOf(name) + ":" + event);
    }
}

// RIGHT DIRECTION: constructor only accepts dependencies and builds invariants.
final class SafeReceiver implements EventListener {
    private final String name;
    private final EventRecorder recorder;

    SafeReceiver(String name, EventRecorder recorder) {
        if (name == null || name.trim().isEmpty()) {
            throw new IllegalArgumentException("INVALID_NAME");
        }
        this.name = name;
        this.recorder = Objects.requireNonNull(recorder, "recorder");
    }

    @Override
    public void onEvent(String event) {
        recorder.record(name + ":" + event);
    }
}

// Assembly/lifecycle boundary: publishes receiver only after new completes.
final class SafeAssembly implements AutoCloseable {
    private final DemoEventBus bus;
    private final Registration registration;
    private boolean closed;

    private SafeAssembly(DemoEventBus bus, Registration registration) {
        this.bus = bus;
        this.registration = registration;
    }

    static SafeAssembly start(DemoEventBus bus, EventRecorder recorder,
                              String name) {
        Objects.requireNonNull(bus, "bus");
        SafeReceiver receiver = new SafeReceiver(name, recorder);
        Registration registration = bus.subscribe(receiver);
        return new SafeAssembly(bus, registration);
    }

    void publish(String event) {
        if (closed) {
            throw new IllegalStateException("APP_ALREADY_STOPPED");
        }
        bus.publish(event);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            registration.close();
        }
    }
}

public class ConstructorEscapeDemo {
    public static void main(String[] args) {
        DemoEventBus unsafeBus = new DemoEventBus();
        ListEventRecorder unsafeEvents = new ListEventRecorder();

        new UnsafeReceiver(unsafeBus, unsafeEvents);
        unsafeBus.publish("RUN");

        System.out.println("UNSAFE=" + unsafeEvents.snapshot());
        System.out.println("UNSAFE_LISTENERS="
                + unsafeBus.listenerCount());

        DemoEventBus safeBus = new DemoEventBus();
        ListEventRecorder safeEvents = new ListEventRecorder();

        try (SafeAssembly app =
                     SafeAssembly.start(safeBus, safeEvents, "SAFE")) {
            app.publish("RUN");
        }

        // After closing registration, callback no longer receives events.
        safeBus.publish("AFTER_CLOSE");

        System.out.println("SAFE=" + safeEvents.snapshot());
        System.out.println("SAFE_LISTENERS=" + safeBus.listenerCount());
    }
}
```

Compile and run:

```bash
javac ConstructorEscapeDemo.java
java ConstructorEscapeDemo
```

Expected output:

```text
UNSAFE=[null:SUBSCRIBED, UNSAFE:RUN]
UNSAFE_LISTENERS=1
SAFE=[SAFE:SUBSCRIBED, SAFE:RUN]
SAFE_LISTENERS=0
```

### 5.1. Why does the `UNSAFE` branch print `null`?

When `UnsafeReceiver`'s constructor calls `bus.subscribe(this)`, the event bus invokes `onEvent("SUBSCRIBED")` **immediately**. `recorder` is already assigned, yet `name` **is not yet assigned**. Consequently `String.valueOf(name)` logs `"null"`.

After the constructor finishes, `name` becomes `"UNSAFE"`; the `RUN` event works normally. That makes the bug deceptive: subsequent calls all succeed while only early callbacks leave corrupted traces.

`UNSAFE_LISTENERS=1` also highlights a separate issue: the constructor **discarded the registration token**, leaving the caller no clean handle to unsubscribe. The bus continues retaining the listener and everything the listener references.

### 5.2. Why is the `SAFE` branch better?

`SafeReceiver` finishes initializing **completely** before `bus.subscribe(receiver)` executes. Even the synchronous `SUBSCRIBED` callback observes a valid `name`. `SafeAssembly` retains the registration token and cancels it via `close()`; once closed, the bus no longer holds the listener.

`SafeAssembly` represents a **composition/lifecycle boundary**. In real applications, the composition root might manage registration tokens itself or delegate to another bootstrap class; the class name is unimportant. What matters is that **subscription, starting service, and unsubscription live outside the business object's constructor**.

### 5.3. Intentional limitations of the example

- The bus and `SafeAssembly` are **not thread-safe**; `closed`, `ArrayList`, and callbacks run sequentially.
- `DemoEventBus.subscribe` explicitly rolls back adding the listener if the callback throws `RuntimeException` or `Error`. That is **a contract of the simulated bus**, not a guarantee of every event bus.
- After a subscriber unsubscribes, a callback already running on another thread (in a real system) can still continue executing. `unsubscribe` does not automatically equal **draining all in-flight callbacks**.
- The simulated bus omits duplicate registration handling, retries, queues, timeouts, and durability found in production infrastructure.
- The example demonstrates a constructor pitfall; never copy `UnsafeReceiver` into production code.

## 6. Testing with fakes: early callbacks, rollback, and cleanup

No mock framework or DI container is needed to catch `this` escape. We use an event bus with known synchronous behavior and an in-memory recorder to verify **initialization and subscription order**.

Save `ConstructorEscapeTest.java` beside the demo file:

```java
import java.util.Arrays;
import java.util.List;

public class ConstructorEscapeTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void checkEvents(List<String> actual, String... expected) {
        if (!actual.equals(Arrays.asList(expected))) {
            throw new AssertionError("Events: " + actual);
        }
    }

    public static void main(String[] args) {
        // Counter-example: listener receives callback before name is assigned.
        DemoEventBus badBus = new DemoEventBus();
        ListEventRecorder badLog = new ListEventRecorder();

        new UnsafeReceiver(badBus, badLog);

        checkEvents(badLog.snapshot(), "null:SUBSCRIBED");
        check(badBus.listenerCount() == 1,
                "Phản ví dụ chưa cho thấy đăng ký bị giữ lại");

        // Fixed version: new finishes completely before subscribe.
        DemoEventBus bus = new DemoEventBus();
        ListEventRecorder log = new ListEventRecorder();
        SafeAssembly app = SafeAssembly.start(bus, log, "GOOD");

        checkEvents(log.snapshot(), "GOOD:SUBSCRIBED");
        check(bus.listenerCount() == 1, "Chưa đăng ký subscriber");

        app.publish("NEXT");
        checkEvents(log.snapshot(),
                "GOOD:SUBSCRIBED", "GOOD:NEXT");

        app.close();
        app.close(); // Per example contract, close is idempotent.

        check(bus.listenerCount() == 0, "Chưa hủy registration");
        bus.publish("AFTER");
        checkEvents(log.snapshot(),
                "GOOD:SUBSCRIBED", "GOOD:NEXT");

        boolean rejectedAfterStop = false;
        try {
            app.publish("LATE");
        } catch (IllegalStateException expected) {
            rejectedAfterStop = true;
        }
        check(rejectedAfterStop, "Đã dừng nhưng vẫn phục vụ");

        // Invalid constructor args must fail before registration.
        DemoEventBus invalidBus = new DemoEventBus();
        boolean invalidRejected = false;
        try {
            SafeAssembly.start(invalidBus, new ListEventRecorder(), " ");
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected && invalidBus.listenerCount() == 0,
                "Khởi tạo sai vẫn giữ registration");

        // subscribe calls callback synchronously; if callback fails,
        // the demo bus must roll back the registration it just added.
        DemoEventBus failingBus = new DemoEventBus();
        EventRecorder failingRecorder = entry -> {
            throw new IllegalStateException("SIMULATED_FAILURE");
        };

        boolean callbackFailureObserved = false;
        try {
            SafeAssembly.start(failingBus, failingRecorder, "GOOD");
        } catch (IllegalStateException expected) {
            callbackFailureObserved = true;
        }
        check(callbackFailureObserved, "Đã nuốt lỗi callback");
        check(failingBus.listenerCount() == 0,
                "Startup lỗi nhưng bus còn giữ listener");

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac ConstructorEscapeDemo.java ConstructorEscapeTest.java
java ConstructorEscapeTest
```

Expected output: `PASS`.

This test verifies:

1. The bus's `SUBSCRIBED` callback runs **inside the constructor** in the flawed branch and reads `name == null`.
2. The proper setup publishes the receiver only after its constructor finishes.
3. `close()` cancels registration so new events do not reach the callback after closing in the sequential model.
4. Invalid arguments fail before any subscription happens.
5. When a callback throws inside `subscribe`, the simulated bus rolls back registration rather than keeping an unowned listener.

This test **does not prove** thread safety, safe shutdown while callbacks run concurrently, or the behavior of a production event bus. Verifying those properties requires **integration/concurrency tests** against the real event library's contract.

## 7. How to separate `construct`, `start`, and `close`

A clean design flow can be represented as:

```text
              COMPOSITION ROOT
                    |
                    v
            Construct dependencies
                    |
                    v
           Construct application
             services/handlers
                    |
                    v
            Connect listeners
             and start worker
                    |
                    v
               Mark READY
                    |
                    v
                Serve work
                    |
                    v
           Stop accepting work
                    |
                    v
             Drain/cancel work
                    |
                    v
           Close registrations
             and resources
```

**Pure initialization** establishes valid invariants. The **start/registration phase** touches infrastructure once the graph is complete. The **close/stop phase** releases everything registered or created by the assembly boundary.

Not every class needs `start()` and `close()`. Pure calculation classes owning no resources or callbacks usually need only constructors and business methods. Only components that **genuinely have a lifecycle** should carry lifecycle APIs.

### 7.1. If a service needs `start()`

You can design a controlled lifecycle:

```java
// Illustrative pseudocode, not a standalone file.
final class MessagePoller implements AutoCloseable {
    private State state = State.NEW;

    MessagePoller(Client client, Handler handler) {
        this.client = Objects.requireNonNull(client);
        this.handler = Objects.requireNonNull(handler);
    }

    void start() {
        // Only NEW -> STARTING -> READY when listener opens successfully.
        // Roll back registration if the open step fails.
    }

    @Override
    public void close() {
        // Stop accepting work -> drain -> close resources owned by the class.
    }
}
```

`State`, `Client`, and `Handler` are omitted because this snippet only shows structure. In a real implementation, specify **whether calling `start` twice is allowed**, **what `close` before `start` does**, **what `close` during `start` does**, and **how cleanup errors are reported**.

Having a `start()` method **does not create thread safety by itself**. A sound state machine requires synchronization or coordination when multiple threads can call start/stop concurrently.

### 7.2. Do not publish READY too early

Every constructor returning **does not prove** databases, listeners, queues, or HTTP clients are ready. If bootstrap requires live dependencies, the root can perform readiness checks after assembling the graph before accepting traffic.

If `start()` triggers callbacks immediately, receivers must already be complete; if callbacks handle live requests, the graph's other dependencies must be ready too. **Ready is a defined operational condition**, not just a label attached after `new`.

## 8. Side effects in constructors and mid-startup failures

Consider a class that opens a connection and subscribes a listener itself:

```java
// Illustrative anti-pattern; classes are not real Java APIs.
final class UnsafePaymentWatcher {
    UnsafePaymentWatcher(Config config, EventBus bus) {
        Connection connection = connect(config);
        bus.subscribe(this);
        // If subscribe throws an exception, who closes connection?
    }
}
```

If the constructor throws after opening `connection`, **the caller never receives an instance** to close. Either the constructor/factory must clean up allocated resources itself, or better yet, move creation and subscription to a composition root/lifecycle manager capable of explicit rollback.

### 8.1. Startup with rollback at the composition root

```java
// Plain Java structural code;
// ManagedClient, EventBus, Handler, and Registration are hypothetical types.
try (ManagedClient client = createClient(config)) {
    Handler handler = new Handler(client);  // Only assigns dependency.

    try (Registration listener = bus.subscribe(handler)) {
        // Serve only when both client and registration are valid.
        runApplication(handler);
    } // Close listener before closing client.
} // Close client even if subscribe/runApplication fails.
```

If `subscribe` throws, `ManagedClient` is still closed via `try-with-resources`. If `subscribe` partially registers before throwing, **the `subscribe` API itself must have a rollback policy**, because the caller does not yet hold a registration token to close. In Section 5, `DemoEventBus` explicitly removed the listener when the callback threw.

**Note:** `try-with-resources` applies directly only to `AutoCloseable`/`Closeable` types; it does not automatically close arbitrary resources. Nor does it ensure async callbacks have finished. Concurrent systems must **stop/drain** before closing a client that callbacks are still using.

### 8.2. Why do side effects in constructors make rollback hard?

| Scenario | When side effect is inside constructor | When managed at bootstrap/lifecycle |
| --- | --- | --- |
| Opening resource A succeeds; creating B fails | Caller may never receive an instance owning A. | Root holds ownership of A and can close A if B fails. |
| Registering an event listener | Unclear who holds the token; callbacks may fire immediately. | Root subscribes after receiver is complete and retains the token. |
| Starting a thread | Thread may read unassigned fields; hard to stop if constructor fails. | Root starts after wiring finishes and defines stop/join. |
| Instantiating in unit tests | Constructing the object may hit network or emit events, slowing tests. | Tests create pure objects, inject fakes, and control whether to start. |
| Shutdown | Unclear who must cancel listeners/resources. | Explicit owner closes in contract order. |

The key is that **ownership is tied to creation and registration**, never hidden inside a service constructor that ought to merely accept dependencies.

## 9. Subtler `this`-escape patterns in real systems

### 9.1. Registering with a global registry or event dispatcher

A registry/static collection can keep a listener alive longer than the request or component. If the listener retains references to user/session context, the leak can also retain prior request data after the request ends.

Define the **subscription scope**: application, request, session, or task. When the scope ends, the owner must unsubscribe; in-flight callbacks may need to finish before releasing dependencies.

### 9.2. `Thread.start()` and executors in constructors

```java
// Anti-pattern: worker may invoke run() before the constructor finishes.
final class UnsafeWorker implements Runnable {
    private final String workerId;

    UnsafeWorker() {
        new Thread(this).start();
        workerId = loadWorkerId();
    }

    @Override
    public void run() {
        // workerId is not guaranteed to be assigned yet here.
    }
}
```

`loadWorkerId()` is an illustrative helper. The thread might happen to start after the constructor on many runs, making the bug hard to reproduce, yet **there is no guarantee** of that ordering. Moreover, an implicitly spawned thread has no clear owner to shut down, join, or handle exceptions.

The fix is constructing the worker completely and letting a lifecycle-managed composition root/executor run it explicitly. If the task needs per-request state, pass the necessary data as a controlled snapshot rather than capturing an entire expiring `RequestContext`.

### 9.3. Registering callbacks in a superclass constructor

If a superclass registers `this` before the subclass constructor executes, callbacks can invoke subclass overrides while subclass state still holds default values. Avoid this by **never publishing `this` in superclass constructors** and avoiding virtual method dispatch during construction.

### 9.4. Passing `this` to a factory/collaborator with unclear semantics

A constructor might call `factory.attach(this)`. Even though it is named "factory," if it caches the object globally or registers a callback, the reference has escaped. **An interface name does not prove an API is safe**; inspect the contract for whether the collaborator retains or immediately invokes the reference.

### 9.5. Beware DI container lifecycle hooks

A DI container may provide post-construction callbacks, bean lifecycle hooks, or event-publishing mechanisms. These help move side effects out of constructors, yet you still must verify **when hooks execute relative to the entire graph, start ordering, scopes, concurrent callbacks, and destroy hooks**.

If a hook starts accepting requests before required dependencies are ready, a lifecycle bug persists even after removing `this` from constructors. The container does not automatically ensure shutdown drains properly, nor close application-created resources unless ownership is declared.

## 10. When can significant work happen in a constructor?

Distinguish **internal computation** from **external side effects**, and weigh costs:

- Making defensive copies of `List`s, normalizing pure configuration, building immutable values, or validating parameters is generally appropriate.
- Building a large internal lookup table may consume CPU/memory without external side effects; measure startup cost and consider a factory/lazy loading if needed.
- A resource adapter's constructor may open a connection if that is its public contract, provided it cleans up on constructor failure and has a clear owner.
- An internal in-memory cache can be allocated in a constructor, provided it never publishes `this`, starts no background threads, and has clear size/scope bounds.
- Whenever an operation depends on time, network, filesystem, schedulers, or external systems, consider **separating it into a start/open step** so callers control failures and ownership.

A practical rule: **a constructor should establish the minimal state for an object to be valid; actions that trigger external work should have explicitly named entry points and lifecycles**.

## 11. Design-error review checklist

| Review question | How to check |
| --- | --- |
| Does the constructor call network, file, queue, or database APIs? | Move resource opening to factory/root where fitting; define mid-failure rollback. |
| Are there calls like `register(this)`, `bind(this)`, or `addListener(this)`? | Check if callbacks can fire immediately; move registration after construction and retain the token. |
| Does a lambda/method reference capture the instance in the constructor? | Check whether the executor can run immediately and see unassigned fields. |
| Does a superclass constructor call an overridable method? | Avoid virtual dispatch before subclass initialization completes. |
| If the constructor fails mid-way, which resources were already created? | Write a startup-failure test verifying rollback/close. |
| Who owns subscriptions, threads, timers, and clients? | Ensure a specific owner, proper scope, and cleanup in `close`/lifecycle. |
| Can requests be processed before READY state? | Define readiness after wiring/start succeeds. |
| Can `close` run concurrently with active callbacks? | Design stop/drain, synchronization, and timeouts as required. |
| Do tests catch early callbacks and leftover registrations? | Use a fake that fires callbacks **immediately inside subscribe**, logs events, and counts listeners. |
| Are you assuming `final` alone guarantees thread safety? | Check whether the object escapes during construction and how it is safely published. |

## 12. Practice exercise: refactor an event-consuming worker

**Context:** an ordering app has `ShipmentListener`, `ShipmentService`, and `MessageConsumer`. The current constructor creates the client, registers the callback, and starts the worker itself:

```java
// Anti-pattern pseudocode: dependent classes are undefined.
final class UnsafeShipmentListener {
    private final ShipmentService service;
    private final MessageConsumer consumer;

    UnsafeShipmentListener(Config config) {
        consumer = new MessageConsumer(config);
        consumer.onMessage(msg -> handle(msg)); // Lambda captures this.
        consumer.start();
        service = new ShipmentService();       // Assigned after start!
    }

    void handle(Message message) {
        service.process(message); // May still be unassigned.
    }
}
```

Complete the following:

1. **Identify side effects:** list operations in the constructor that perform I/O or hand control outside.
2. **Analyze `this` escape:** which lambda captures the instance, what state `service` can be in when a callback arrives, and why a single thread can still fail if `onMessage` dispatches synchronously?
3. **Design explicit dependencies:** write `ShipmentListener(ShipmentService service)` or a pure handler receiving only the service; do not create consumers or clients inside business logic.
4. **Write the composition root:** instantiate `ShipmentService` and needed adapters, then create the listener; register the callback and call `consumer.start()` only once the graph is ready.
5. **Design ownership:** who retains the registration token, who closes `MessageConsumer`, and who stops the worker on shutdown?
6. **Handle startup failure:** if starting the consumer fails after opening the client, state the rollback order, preserve the original exception, and clean up created resources.
7. **Write a synchronous fake test:** right on registration, the fake consumer delivers a test message; assert the handler already has a valid service and throws no unassigned-field error.
8. **Test closing:** after cancelling registration/stopping, the consumer delivers no new messages to the handler; if a callback is already mid-execution, what extra guarantee is needed so shutdown does not close dependencies prematurely?
9. **Analyze scope:** should a shared handler keep the `RequestContext` of the request that enqueued a job? Propose a task-specific payload and how to construct the task graph.
10. **Moving to a DI container:** how would you verify lifecycle hooks, READY ordering, and consumer ownership rather than assuming the framework gets it right?

**Self-check hints:** the service and handler must finish initializing completely before callbacks can see them; client creation, registration, start, and close belong to the composition root/lifecycle manager. A fake test firing callbacks right inside subscribe exposes bugs missed by tests that only emit events after construction. Protecting `this` in constructors does not replace concurrency testing, in-flight draining, and proper shutdown in real systems.

**Key takeaway:** Constructor injection makes dependencies explicit, yet **a constructor with side effects or early `this` escape can still produce an unsafe object graph**. Keep constructors focused on invariants, publish objects only once complete, subscribe/start at lifecycle boundaries with clear owners and rollback, and verify ordering in plain Java. This is the foundation before delegating wiring and lifecycle management to a DI container.
