# CLI, Web, Background Processing, and Their Corresponding Entry Points

In the **Composition Root** chapter of the **Dependency Injection (DI)** module, we have a central idea: business objects should **receive** their dependencies rather than deciding how to create and connect them on their own. But who creates all the objects when the program actually runs? The answer depends on how the application starts: a CLI command, a web server, or a background worker process.

The central place for choosing implementations, creating objects, and connecting components is called the **composition root**. It helps realize **Inversion of Control (IoC)**: business code uses supplied collaborators, while startup code handles assembly. We can do this entirely in plain Java before letting a DI container automate it.

A common source of confusion is that **"entry point"** has two meanings: **the application startup point** and **the point where a single request or task enters**. In a short-lived CLI, these two points may nearly coincide. In long-running web servers and workers, they are often separated by a long span of time.

After this lesson, you will be able to:

- Identify the composition root and task-intake entry point of CLI, web, and background worker applications.
- Explain why building an object graph at startup differs from creating data per request or job.
- Assemble the same use case using **constructor injection** across three types of entry points, using plain Java without a DI container.
- Decide where to create, reuse, and close resources according to the **scope** and **lifecycle** of the process, request, and job.
- Test business logic without starting an HTTP server, scheduler, or database.

## 1. Distinguish Three Concepts Before Writing Code

### 1.1. Process Startup Point

This is where the runtime environment starts the program or application component. In standalone Java, this is usually `public static void main(String[] args)`. In a web servlet, the container may invoke an initialization callback; in a framework, a bootstrap function or container configuration handles startup.

In the startup area, the program typically reads and validates configuration, creates infrastructure adapters, chooses implementations for interfaces, wires use cases, and starts the component that receives work.

### 1.2. Composition Root

This is the **organizational boundary for assembling the object graph**. It typically lives in or near startup code; it may be a function, a configuration class, or a set of container configurations. The word "root" refers to **responsibility**, not a rule forcing every system to have literally one `new` method.

The composition root needs to know both interfaces and implementation classes. For example:

```java
ActionStore store = new InMemoryActionStore();
ActionNotifier notifier = new ConsoleActionNotifier();
ActionService service = new ActionService(store, notifier);
```

Conversely, `ActionService` only declares what it needs to execute business logic; it does not create `InMemoryActionStore` itself or look up `ActionNotifier` from a global variable.

### 1.3. Task-Intake Entry Point

This is where **data for a single unit of work** arrives and invokes the use case:

- CLI: the function handling arguments for one command invocation.
- Web: the HTTP handler/controller invoked when a request arrives.
- Worker: the callback handling a scheduled tick, queue message, or specific job.

An HTTP handler being called thousands of times **does not mean** the composition root must run thousands of times. The handler can be created once, receive `ActionService` through its constructor, and reuse it for every request if the components have appropriate scopes.

## 2. Comparing CLI, Web, and Background Worker

| Aspect | CLI | Web | Background processing |
| --- | --- | --- | --- |
| **Execution input** | Command-line arguments, stdin, files | HTTP request, headers, body, route | Schedule, queue message, event, job payload |
| **Startup point** | `main(args)` | Web server `main`/bootstrap or container startup callback | Worker `main`/bootstrap or job system startup callback |
| **Per-task entry point** | `CliCommand.run(...)` | `HttpHandler.handle(...)` / controller method | `Runnable.run()`, message handler, job executor |
| **Composition root** | Near `main`; assembles graph before handling the command | Inside server bootstrap or DI container configuration | Inside worker bootstrap or DI container configuration |
| **Typical lifecycle** | One command, then the process exits | Process serves many requests | Process serves many runs or many messages |
| **Short-lived state** | Command arguments, resources opened for the run | Request ID, user context, transaction, request body | Payload, retry count, deadline, transaction for one job |
| **Long-lived resources** | Often needed only for a single command run | HTTP clients, pools, services with multi-request-safe state | Connection pools, consumers/schedulers, shared services |
| **Closing resources** | When the command finishes, even on error | When the server stops; per-request resources close earlier | When the worker stops; per-job resources close after each job |

**Common thread:** Even though inputs differ, the application service can maintain **a protocol-independent business API**. Boundary adapters translate CLI arguments, HTTP requests, or job payloads into the data the use case needs, and convert results/errors back into the appropriate format.

## 3. Same Use Case, Three Input Adapters

Suppose we need to process an action by recording an event and publishing a notification. Business logic uses two contracts:

```java
interface ActionStore {
    void append(Action action);
}

interface ActionNotifier {
    void published(Action action);
}
```

`ActionService` receives both via its constructor. We attach three input adapters to it:

```mermaid
flowchart TB
    Boot["Process startup"]
    Root["Composition root: choose, create, and wire"]
    Cli["CLI adapter: receives args"]
    Web["HTTP adapter: receives request"]
    Job["Worker adapter: receives execution tick"]
    Service["ActionService: use case"]
    Store["ActionStore: port"]
    Notify["ActionNotifier: port"]
    StoreImpl["InMemory/JDBC adapter"]
    NotifyImpl["Console/queue adapter"]

    Boot --> Root
    Root --> Cli
    Root --> Web
    Root --> Job
    Root --> StoreImpl
    Root --> NotifyImpl
    Cli -->|calls| Service
    Web -->|calls| Service
    Job -->|calls| Service
    Service --> Store
    Service --> Notify
    StoreImpl -.->|implements| Store
    NotifyImpl -.->|implements| Notify
    Root -->|supplies dependencies| Service
```

Here, **CLI, web, and worker are input adapters**: they know the protocol they receive and are permitted to call the use case. `ActionStore` and `ActionNotifier` are **output ports**: the use case knows the behavior it needs without knowing the concrete storage or sending mechanism. The composition root knows all adapters and decides which instances to wire together.

In a real deployment, each execution mode may be **a separate deployed process** with its own object graph. The diagram illustrates the shared structural design and does not imply that a single JVM runs all three modes simultaneously.

## 4. Runnable Plain Java Example in Three Modes

The following example uses **Java 17 or later** and the built-in HTTP server in the JDK (`com.sun.net.httpserver.HttpServer`). No Spring, CDI, or DI library is needed. The program accepts `cli`, `web`, or `worker` as the run mode; each run builds an object graph and starts the corresponding adapter.

Put this in `EntryPointsDemo.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public class EntryPointsDemo {
    record Action(String source, String id) { }

    @FunctionalInterface
    interface ActionStore {
        void append(Action action);
    }

    @FunctionalInterface
    interface ActionNotifier {
        void published(Action action);
    }

    static final class InMemoryActionStore implements ActionStore {
        // Demo may receive multiple HTTP requests from different threads.
        private final Queue<Action> entries = new ConcurrentLinkedQueue<>();

        @Override
        public void append(Action action) {
            entries.add(action);
        }
    }

    static final class ConsoleActionNotifier implements ActionNotifier {
        @Override
        public void published(Action action) {
            System.out.println(
                    "Saved " + action.source() + ":" + action.id());
        }
    }

    // Use case does not know CLI, HTTP, scheduler, or concrete implementations.
    static final class ActionService {
        private final ActionStore store;
        private final ActionNotifier notifier;

        ActionService(ActionStore store, ActionNotifier notifier) {
            this.store = Objects.requireNonNull(store, "store");
            this.notifier = Objects.requireNonNull(notifier, "notifier");
        }

        Action execute(String source, String id) {
            if (id == null || !id.matches("[A-Za-z0-9_-]{1,40}")) {
                throw new IllegalArgumentException("Invalid action id");
            }
            Action action = new Action(source, id);
            store.append(action);
            notifier.published(action);
            return action;
        }
    }

    // CLI entry: translates command-line arguments into a use case call.
    static final class CliEntry {
        private final ActionService service;

        CliEntry(ActionService service) {
            this.service = Objects.requireNonNull(service);
        }

        void run(String[] args) {
            if (args.length < 2) {
                throw new IllegalArgumentException(
                        "Usage: java EntryPointsDemo cli ACTION_ID");
            }
            service.execute("cli", args[1]);
        }
    }

    // HTTP entry: POST /actions/A-1.
    static final class WebEntry implements HttpHandler {
        private final ActionService service;

        WebEntry(ActionService service) {
            this.service = Objects.requireNonNull(service);
        }

        @Override
        public void handle(HttpExchange exchange) throws IOException {
            try {
                if (!"POST".equals(exchange.getRequestMethod())) {
                    respond(exchange, 405, "Method not allowed");
                    return;
                }
                String path = exchange.getRequestURI().getPath();
                String prefix = "/actions/";
                if (!path.startsWith(prefix)) {
                    respond(exchange, 404, "Not found");
                    return;
                }
                String actionId = path.substring(prefix.length());
                try {
                    service.execute("web", actionId);
                    respond(exchange, 200, "Processed: " + actionId);
                } catch (IllegalArgumentException invalid) {
                    respond(exchange, 400, "Invalid action id");
                } catch (RuntimeException unexpected) {
                    // Do not leak internal error details into HTTP response.
                    respond(exchange, 500, "Internal error");
                }
            } finally {
                exchange.close();
            }
        }

        private static void respond(
                HttpExchange exchange, int status, String message)
                throws IOException {
            byte[] content = message.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(status, content.length);
            try (OutputStream body = exchange.getResponseBody()) {
                body.write(content);
            }
        }
    }

    // Background entry: scheduler invokes on each interval.
    static final class WorkerEntry implements Runnable {
        private final ActionService service;
        private final Clock clock;

        WorkerEntry(ActionService service, Clock clock) {
            this.service = Objects.requireNonNull(service);
            this.clock = Objects.requireNonNull(clock);
        }

        @Override
        public void run() {
            service.execute("worker", "tick_" + clock.millis());
        }
    }

    record Graph(CliEntry cli, WebEntry web, WorkerEntry worker) { }

    // Composition root: creates one object graph for the process.
    static Graph compose(Clock clock) {
        ActionStore store = new InMemoryActionStore();
        ActionNotifier notifier = new ConsoleActionNotifier();
        ActionService service = new ActionService(store, notifier);

        return new Graph(
                new CliEntry(service),
                new WebEntry(service),
                new WorkerEntry(service, clock));
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            System.out.println("Usage: cli ACTION_ID | web | worker");
            return;
        }

        Graph graph = compose(Clock.systemUTC());
        switch (args[0]) {
            case "cli" -> graph.cli().run(args);
            case "web" -> serveHttp(graph.web());
            case "worker" -> schedule(graph.worker());
            default -> System.out.println("Unknown mode: " + args[0]);
        }
    }

    static void serveHttp(WebEntry endpoint) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        ExecutorService executor = Executors.newFixedThreadPool(4);
        server.createContext("/actions/", endpoint);
        server.setExecutor(executor);
        server.start();
        System.out.println(
                "POST http://127.0.0.1:8080/actions/A-1");
        System.out.println("Press Enter to stop");
        try {
            System.in.read();
        } finally {
            server.stop(1);
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }

    static void schedule(WorkerEntry worker) throws Exception {
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();
        scheduler.scheduleWithFixedDelay(() -> {
            try {
                worker.run();
            } catch (RuntimeException error) {
                // Prevent exceptions from cancelling subsequent scheduled runs.
                System.err.println(
                        "Worker failed: " + error.getClass().getSimpleName());
            }
        }, 0, 5, TimeUnit.SECONDS);

        System.out.println("Worker runs every 5 seconds.");
        System.out.println("Press Enter to stop");
        try {
            System.in.read();
        } finally {
            scheduler.shutdown();
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }
}
```

Compile:

```bash
javac EntryPointsDemo.java
```

Three independent ways to run:

```bash
# A single CLI command:
java EntryPointsDemo cli A-1

# Start web server at 127.0.0.1:8080:
java EntryPointsDemo web

# Start worker running every 5 seconds:
java EntryPointsDemo worker
```

For web mode, open another terminal to send a request:

```bash
curl -X POST http://127.0.0.1:8080/actions/A-1
```

In PowerShell on Windows, you can use `curl.exe -X POST http://127.0.0.1:8080/actions/A-1` to invoke the actual curl tool. In this interactive example, press **Enter** in the terminal running web or worker to stop. When stdin is already closed, the program may exit immediately; this is a simple stop mechanism for learning purposes, not how a production service is operated.

Expected CLI output:

```text
Saved cli:A-1
```

With a valid HTTP POST, the server console prints `Saved web:A-1` and the HTTP response is `Processed: A-1`. The worker prints lines such as `Saved worker:tick_...`, where the suffix depends on the execution timestamp.

The example **does not persist data durably**: each process creates its own `InMemoryActionStore`. If you run the three modes in three terminals, they **do not share** the in-memory store; in a real system, processes need to connect to the same durable storage system or an appropriate messaging mechanism.

## 5. Reading the Example Through Startup and Execution Lifecycles

### 5.1. CLI: Run One Command and Exit

```text
main(args)
  -> compose(clock)
     -> new store, notifier, ActionService, CliEntry
  -> CliEntry.run(args)
     -> ActionService.execute("cli", actionId)
  -> process exits
```

A CLI handling a single command usually does not need to keep services alive across multiple requests. Therefore, `main` is both the startup point and where the command execution flow begins. Still, separating `CliEntry` from `ActionService` remains useful: parsing arguments and displaying errors belong to the CLI adapter, while business logic neither accepts `String[] args` nor calls `System.exit` itself.

If a CLI processes thousands of lines in a batch, build the stable graph **once** at batch startup, then feed each line's data into the use case. If each line needs its own transaction/connection, only those short-lived resources should be created within the scope of each line.

### 5.2. Web: Bootstrap Once, Handle Many Requests

```text
main("web")
  -> compose(clock)
  -> create HttpServer, executor
  -> register one WebEntry that received ActionService
  -> server.start()

request 1 -> WebEntry.handle(...) -> ActionService.execute(...)
request 2 -> WebEntry.handle(...) -> ActionService.execute(...)
request N -> WebEntry.handle(...) -> ActionService.execute(...)

stop server -> stop server, shutdown executor
```

`WebEntry` is the **per-request entry point**, not the composition root. It receives `ActionService` via its constructor at bootstrap and translates requests into use case calls. If the service holds no per-user state and its dependencies are safe to share, many requests can share one instance. Data like the action ID is passed as **method parameters**, not stored in shared fields on the handler.

In the example, `ConcurrentLinkedQueue` helps the in-memory adapter support writes from multiple threads. However, a thread-safe queue does not mean the **entire workflow** is atomic or satisfies transactional requirements; when replacing it with a database, you must design transactions, constraints, and error behavior.

In a web framework, the bootstrap point may be `main` starting Spring Boot, a dependency configuration module, or a callback invoked by a servlet container. The **controller/handler** remains where requests enter. Even if the framework creates controllers automatically, the container configuration still acts as the composition root; controllers should not call `new JdbcActionStore(...)` or `container.get(...)` per request just to fetch their own dependencies.

### 5.3. Worker: Bootstrap Once, Handle Many Runs

```text
main("worker")
  -> compose(clock)
  -> create ScheduledExecutorService
  -> register WorkerEntry
  -> scheduler wakes up on each interval

tick 1 -> WorkerEntry.run() -> ActionService.execute(...)
tick 2 -> WorkerEntry.run() -> ActionService.execute(...)
...

stop worker -> scheduler.shutdown(), wait for task completion
```

`WorkerEntry` is the **entry point for a single run**, while `schedule` is responsible for scheduling and managing the scheduler. `Clock` is a dependency supplied at the composition root; as a result, tests can pass `Clock.fixed(...)` to avoid relying on system time.

In practice, a worker may be triggered by a message broker, cron, queue task, or batch runner. In those cases, the input adapter is responsible for **reading the payload, acknowledging/acking, retrying according to policy, and calling the use case**. The use case should not depend directly on concepts like Kafka offsets or queue receipt handles unless business policy requires them.

`scheduleWithFixedDelay` places a pause between **when one run finishes** and **when the next starts**; it does not guarantee a fixed wall-clock schedule. If the task throws an unhandled exception, future runs of that periodic task may stop. The example catches `RuntimeException` at the scheduler boundary to illustrate error detection, but a real system also needs full logging, alerting, bounded retries, and graceful shutdown.

## 6. Is There One Composition Root or Many?

The question "does every application have exactly one composition root?" must be considered across **process/host boundaries**.

- **One CLI process:** typically has one root at command startup.
- **One web server:** typically has one root for the host/server process, which creates the graph and supplies dependencies to handlers/controllers. Smaller scopes may be created underneath the root when requests arrive.
- **A separate worker:** has a root for the worker process, even if it shares business code with the web app.
- **A system consisting of web + multiple workers:** can have multiple independent roots, each building the graph for its own process. They may share configuration functions/classes, but **never share the same object instances across process boundaries**.

Do not turn the "composition root" into a **global service locator** that every class calls to fetch dependencies. If `ActionService` has to query a registry/DI container inside `execute`, its real dependencies are hidden and plain Java testing becomes harder.

Nor must every `new` statement sit on a single line in `main`. Creating a new `Action` from per-request data is a **normal business operation**. Creating an HTTP client, repository adapter, or choosing an implementation policy belongs to assembly. For short-lived objects or objects whose arguments are only known at runtime, the root can inject a **factory/provider** into the consumer and let the factory create objects when needed.

## 7. Choosing Scope and Resource Ownership

A type-valid object graph is not enough. The composition root must also decide whether objects are **reused or newly created**, who closes resources, and what happens when multiple threads use them concurrently.

| Object category | Common scope | Who should be responsible? | Risks to avoid |
| --- | --- | --- | --- |
| Application service without per-request state | Shared within a process if dependencies are safe | Composition root creates/provides | Storing user ID, request body, or transaction in shared fields |
| HTTP handler adapter | Per server or per request depending on framework | Web bootstrap/container | Treating the constructor as a place to process request data |
| CLI command adapter | Per CLI run or per batch | CLI bootstrap | Rebuilding expensive clients on every input line unnecessarily |
| Scheduler/consumer and thread pool | Lifetime of the worker process | Worker bootstrap | Failing to shut down, leaving tasks abandoned or non-daemon threads keeping JVM alive |
| Connection/transaction | Per operation, request, or unit of work | Adapter / transaction manager by convention | Sharing a single JDBC `Connection` across requests or using it after close |
| HTTP client / connection pool | Usually long-lived and reusable if design permits | Composition root or container | Recreating clients per request (wasteful), or failing to close at shutdown |
| Request/job data | Per invocation | Caller/adapter and use case | Data leaking across users or runs |

The example `ActionService` uses two `final` fields: these are **stable references**, which do not prove the two dependencies are immutable or thread-safe. `InMemoryActionStore` uses a queue suitable for a multi-request example, whereas an adapter using an unsynchronized `ArrayList` or holding a single `Connection` may not be suitable for sharing.

If the root creates an `AutoCloseable` resource such as a client, pool, or file, the root/container should manage closing it when the process stops. If an adapter creates a resource for just one operation, the adapter usually closes it via `try-with-resources`. If a caller passes a `Writer` for a single export, the contract must clearly state whether the caller or callee owns and closes that writer.

When catching errors in adapters, do not lose business semantics. For example, an HTTP adapter maps input errors to `400` and infrastructure errors to `500`. A worker adapter may retry, but **retries can re-run the same task**; the use case needs idempotency or stable task identifiers if duplicate execution causes side effects. DI does not automatically guarantee idempotency, transactions, or "exactly once" semantics.

## 8. Testing Independently of Entry Points and DI Containers

Because `ActionService` only knows `ActionStore` and `ActionNotifier`, we can test it in plain Java without starting a server or scheduler. In the same directory as `EntryPointsDemo.java`, create the example file `EntryPointsDemoTest.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class EntryPointsDemoTest {
    public static void main(String[] args) {
        List<EntryPointsDemo.Action> stored = new ArrayList<>();
        List<EntryPointsDemo.Action> published = new ArrayList<>();

        EntryPointsDemo.ActionService service =
                new EntryPointsDemo.ActionService(
                        stored::add,
                        published::add);

        EntryPointsDemo.Action result =
                service.execute("test", "A-9");

        if (!stored.equals(List.of(result))
                || !published.equals(List.of(result))) {
            throw new AssertionError("Use case did not invoke ports");
        }

        boolean rejected = false;
        try {
            service.execute("test", "bad/id");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected || stored.size() != 1 || published.size() != 1) {
            throw new AssertionError("Invalid input was not rejected");
        }

        System.out.println("Pure Java test: PASS");
    }
}
```

```bash
javac EntryPointsDemo.java EntryPointsDemoTest.java
java EntryPointsDemoTest
```

Expected output: `Pure Java test: PASS`.

To test adapters, you can write additional tests verifying CLI argument parsing, HTTP method/path/status mapping, and job payload parsing. Those tests live at the **protocol boundary**; there is no need to repeat all business tests for every entry point. In larger applications, you can use JUnit, fake adapters, or integration tests against real databases/servers when verifying infrastructure contracts.

### Testing Worker Timing

`WorkerEntry` receives `Clock` via its constructor, so it can be constructed with `Clock.fixed(...)` and fake store/notifier implementations. Calling `worker.run()` directly verifies the exact `tick_...` ID and port calls without waiting 5 seconds or running a scheduler. The **scheduler** has its own tests for cadence, error handling, and shutdown; the **use case** still does not need to know how the clock is supplied.

## 9. Common Design Mistakes

| Mistake | Why it is a problem | How to fix |
| --- | --- | --- |
| Creating `new JdbcRepository(...)` in every HTTP handler method | Couples infrastructure choice to requests, hard to test, easily opens too many resources | Create/supply appropriately scoped adapters from web bootstrap or container |
| Treating every HTTP request as a composition root | Repeats application-wide configuration, unclear ownership | Distinguish the startup root from per-request objects created under it |
| Calling `static ApplicationContext.get(...)` inside a use case | Dependencies are hidden, business code depends on the container | Use constructor injection for the ports actually needed |
| Storing request ID or user state in a singleton service field | Concurrent requests can overwrite each other's data | Pass data via parameters or request types with short scope |
| Worker creates its own scheduler and client inside `run()` | Resources are recreated on every tick; hard to close and measure | Create scheduler and client in bootstrap; worker adapter only receives payload and calls use case |
| Root does not manage `close()/shutdown()` | Resource leaks, unclean process shutdown | Design ownership and lifecycle-aligned closing |
| Using `Clock.systemUTC()` or reading environment variables throughout business code | Tests depend on environment and system time | Read configuration and create clock at the composition root, then inject |
| Worker retries multiple times without idempotent use case | May record or send duplicates | Design idempotency, task identifiers, and appropriate transactional mechanisms |

## 10. Step-by-Step Practice Exercises

1. **Trace the entry points:** Using `EntryPointsDemo.java`, point out the startup point for each mode, where `ActionService` is created, and the method that receives **a single request/task**. Explain why `WebEntry.handle` is not the composition root.
2. **Swap an adapter:** Create a `RecordingActionNotifier` that stores notifications in a collection. Change only the wiring in `compose` and verify that `ActionService` needs no changes.
3. **Test CLI and web separately:** Run CLI mode with `A-1`, then web mode with HTTP `POST /actions/A-1`, and try `GET` plus an invalid ID. Identify which layer must translate each error into a CLI exit code or HTTP status.
4. **Test background execution with a fixed clock:** Construct `WorkerEntry` with `Clock.fixed(...)` and fake ports, and call `run()` directly. Verify the task ID and recorded content; do not use `Thread.sleep`.
5. **Design scopes:** Suppose a JDBC database is used and each request carries customer information. Diagram which components live for the application lifetime, per request, and per transaction. Specify who closes the pool, who closes the connection, and why customer info must not be stored on a singleton service.
6. **Split processes:** Suppose web and worker are deployed separately but need to see the same data. Explain why `InMemoryActionStore` in two JVMs does not share state and which components must be replaced with durable adapters.

### Self-Check Questions

- Should an HTTP request always re-run the entire composition root? Why or why not?
- When running `java EntryPointsDemo cli A-1`, which objects are created at bootstrap and which data belongs only to that CLI invocation?
- Why must a worker handle errors at the scheduler boundary instead of letting any exception break the periodic schedule?
- Is a service with a `final ActionStore` field automatically safe when multiple HTTP requests invoke it concurrently?
- If Spring or CDI is used to create beans, do the responsibilities of designing scopes, contracts, and lifecycles disappear?

When moving from CLI to web or background processing, the **input mechanism and host lifecycle** change; use case code can remain unchanged thanks to constructor injection and clear ports. The composition root keeps creation and wiring at the application boundary, input adapters translate runtime environment inputs into business calls, and scopes along with resource ownership determine how long that graph operates safely. Mastering these steps in plain Java is the foundation for using a DI container effectively rather than letting a framework obscure how the application is wired together.
