# Container Limitations for Self-Created Objects Outside Managed Scope

> **Chapter:** DI Containers  
> **Scope:** Dependency Injection (DI), Inversion of Control (IoC), constructor injection, composition root, object scope and lifecycle in plain Java; from there, accurately understanding the role of a DI container.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between objects **managed by a DI container** and objects **created outside the container**, even when they share the same Java type.
2. Explain why calling `new` directly outside the container's creation/registration mechanism typically does not trigger automatic injection, lifecycle callbacks, or framework proxies.
3. Recognize that **being passed dependencies** does not mean **having the entire lifecycle managed by the container**.
4. Choose how to integrate objects created by schedulers, parsers, ORMs, callback libraries, or business code with dependencies prepared at bootstrap.
5. Write **factories with explicit contracts**, use constructor injection, and test in **plain Java** without depending on a framework.
6. Identify who owns shared dependencies, who closes resources, and which scope fits when objects are created by external components.

## 2. What Does a Container Manage?

**Dependency Injection (DI)** is the technique of supplying the collaborators an object needs from outside, rather than letting it look up or instantiate all dependencies itself. **Inversion of Control (IoC)** is the broader idea of shifting control responsibilities, including wiring, out of the consuming object.

A **DI container** helps automate wiring: reading configuration/bindings, creating instances, resolving declared dependencies, and managing the scope and lifecycle policies supported by the framework. However, a container can only do those things for **objects inside its management mechanism**, in the specific way defined by the framework.

To understand the boundary, distinguish:

| Role | Question | Example |
| --- | --- | --- |
| **Container-managed** | Which lifecycle did the container create/register and process this instance under? | A bean created by Spring from component configuration or a `@Bean` method. |
| **Self-created object** | Who called `new` or a library API to create this instance? | An `ImportTask` created by a scheduler, test, or application factory. |
| **Injected dependency** | How did this instance receive its collaborators? | Constructor `ImportTask(AuditSink sink)`. |
| **Resource owner** | Who is responsible for calling `close()`/`shutdown()`? | The composition root owns the shared HTTP client; the task merely uses it. |

These questions are **related but not equivalent**. An object created outside the container can still use **valid constructor injection**. Conversely, an object created with `new` inside a configuration method and then **returned and registered** as a bean can become a container-managed object.

> **Core takeaway:** The `new` keyword does not determine managed status on its own. What decides it is **whether the instance passes through the container's creation/registration and lifecycle mechanism**.

## 3. Common Scenario: Calling `new` and Expecting the Framework to Inject Automatically

Suppose an application has a class receiving dependencies via field injection. The snippet below uses **Spring-style illustrative syntax** and requires the corresponding libraries to compile:

```java
// Spring illustrative example, not a standalone plain Java example.
@Component
class ReportJob {
    @Autowired
    private ReportRepository repository;

    void run() {
        repository.saveReport();
    }
}

// Code outside the container:
ReportJob job = new ReportJob();
job.run(); // repository typically remains null -> NullPointerException.
```

Declaring `@Component` on the **type `ReportJob`** does not turn every `new ReportJob()` instance into a Spring bean. Injection annotations are typically processed for instances that the container **actually constructs or receives through its configured mechanism**.

In the example above, `new` is called directly by the caller; that instance **is not registered** and does not go through the normal injection pipeline. Therefore `repository` is not populated merely because the field carries `@Autowired`.

A similar misconception:

```java
// Illustrating a job class instantiated directly.
ReportJob job = new ReportJob();
// Suppose a container is running in the same JVM.
// The container's existence does not automatically detect and manage this job.
```

**There is no universal mechanism in Java that automatically applies DI to every object allocated on the heap.** Frameworks may provide supplemental APIs to inject into existing instances, bytecode weaving, or integrated factories, yet those capabilities must be **actively used and configured**. Never assume they automatically operate on every `new` expression.

## 4. Common Management Boundaries

| Instance Creation Source | Belongs to DI Container? | What to Understand |
| --- | --- | --- |
| Bean discovered and created by the container per valid config | **Usually yes** | Constructor/member injection and lifecycle depend on framework, config, and scope. |
| Object created with `new` and **returned from a `@Bean` method** in Spring config | **Yes, for the instance registered as that bean** | Using `new` does not prevent Spring from managing the returned value under the bean contract. |
| Object created with `new` inside a business method, unregistered | **Normally no** | Does not automatically receive member injection, interceptors, or destroy callbacks from the container. |
| A factory is a bean, yet its `create()` method calls `new Task(...)` itself | **Factory: yes; returned Task: usually no** | Managing a factory does not automatically mean managing every product of that factory. |
| A scheduler or external library constructs its own callback/task | **Not by default** | The external framework may manage the task's lifetime, yet the DI container does not automatically own that instance. |
| Existing instance registered/passed via a container integration API | **Depends on API and config** | Must verify injection, post-processing, proxies, and destruction; do not assume full support by default. |
| Container provides a short-scoped or prototype bean | **Can be created by the container** | Does not mean every instance is automatically cleaned up when unused; destruction rules vary by scope and framework. |

For instance, in Spring, a `prototype`-scoped bean can be created and have its dependencies initialized by the container on each request, yet the container **does not automatically manage full destruction of each prototype instance after handing it to the caller**. Therefore, do not equate "created by the container" with "every resource is always closed automatically by the container."

## 5. Which Capabilities Are Missing on Unmanaged Objects?

When an instance is created outside the management mechanism, the following capabilities **do not appear automatically**:

### 5.1. Automatic Wiring

A field or setter expecting an injector to assign a value will not be populated automatically if the object never goes through the injection mechanism. **Constructor injection** prevents missing-dependency states by requiring dependencies at creation time:

```java
final class ReportJob {
    private final ReportRepository repository;

    ReportJob(ReportRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }
}
```

`ReportRepository` here is a hypothetical application contract. Regardless of who creates `ReportJob`, the constructor forces them to provide a valid dependency without relying on annotation injection.

### 5.2. Initialization and Destruction Callbacks

Annotations such as `@PostConstruct` or `@PreDestroy`, or framework-provided init/destroy hooks, require the object to pass through the **appropriate lifecycle**. A standalone created instance usually does not have those hooks invoked by the container.

In particular, if a task created outside the container receives a container-managed client, **the task should not close the client itself** just because the task is unmanaged. Both sides have separate ownership:

- The container or composition root may own the client.
- The task borrows the client to finish its work.
- The component that created the task manages the task's lifetime, including canceling the task if necessary.

### 5.3. Proxies and Interceptors

Some framework features such as transactions, caching, security, or method interception are applied via **proxies or special processing mechanisms**. An object created manually outside the container is not automatically wrapped in a properly configured proxy, even if annotations sit on the class or method.

For example, putting `@Transactional` on a method **does not guarantee** every call to an instance created with `new` passes through a transaction-managing interceptor. Exact behavior depends on the framework, proxy creation, and actual call path.

### 5.4. Scope

A container can provide objects per application, request, or custom scope. A task running after a request finishes may retain a reference to a dependency valid only during the old request, or access a provider when the scope is no longer active.

Creating the task outside the container does not erase the scope constraints of container-supplied dependencies. You must check **each side's lifetime** and when resolution occurs.

## 6. Plain Java Example: Jobs Created by an External System

We simulate a scheduler managed by an external library. The scheduler only knows the `Runnable` interface and is configured with a task-creating callback/factory. The `AuditSink` dependency is prepared at the composition root and passed into the task via its constructor.

`ImportTask` instances created by the factory **are not DI container beans**; this plain Java example shows the objects still receive dependencies properly.

Create `Main.java`:

```java
import java.util.Objects;

// Consumer only needs audit recording capability, not permission to close the sink.
interface AuditSink {
    void record(String taskId, String event);
}

// Resource adapter owned by the composition root.
final class ConsoleAuditSink implements AuditSink, AutoCloseable {
    private boolean closed;

    @Override
    public void record(String taskId, String event) {
        if (closed) {
            throw new IllegalStateException("AuditSink is closed");
        }
        System.out.println(taskId + " | " + event);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.println("CLOSE audit sink");
        }
    }
}

// A task unaware of any container; required dependency is injected.
final class ImportTask implements Runnable {
    private final String taskId;
    private final AuditSink auditSink;

    ImportTask(String taskId, AuditSink auditSink) {
        if (taskId == null || taskId.trim().isEmpty()) {
            throw new IllegalArgumentException("taskId is required");
        }
        this.taskId = taskId;
        this.auditSink = Objects.requireNonNull(auditSink, "auditSink");
    }

    @Override
    public void run() {
        auditSink.record(taskId, "import started");
        auditSink.record(taskId, "import completed");
    }
}

// Narrow contract: the scheduler only asks to create a Runnable by taskId.
interface ImportTaskFactory {
    Runnable create(String taskId);
}

final class DefaultImportTaskFactory implements ImportTaskFactory {
    private final AuditSink auditSink;

    DefaultImportTaskFactory(AuditSink auditSink) {
        this.auditSink = Objects.requireNonNull(auditSink, "auditSink");
    }

    @Override
    public Runnable create(String taskId) {
        return new ImportTask(taskId, auditSink);
    }
}

// Simulates an external system: knows the task-creation callback, unaware of DI.
final class ExternalScheduler {
    void execute(String taskId, ImportTaskFactory taskFactory) {
        Runnable task = taskFactory.create(taskId);
        task.run();
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root creates, wires, and owns AuditSink.
        try (ConsoleAuditSink auditSink = new ConsoleAuditSink()) {
            ImportTaskFactory taskFactory =
                    new DefaultImportTaskFactory(auditSink);
            ExternalScheduler scheduler = new ExternalScheduler();

            scheduler.execute("TASK-101", taskFactory);
            scheduler.execute("TASK-102", taskFactory);
        }
    }
}
```

Compile and run with the JDK (no DI library required):

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
TASK-101 | import started
TASK-101 | import completed
TASK-102 | import started
TASK-102 | import completed
CLOSE audit sink
```

### 6.1. Why Does This Example Resolve the Boundary Properly?

```mermaid
flowchart TD
    Root["Main.main<br/>composition root"]
    Sink["ConsoleAuditSink<br/>owner: root"]
    Factory["DefaultImportTaskFactory"]
    Scheduler["ExternalScheduler"]
    Task1["ImportTask #101"]
    Task2["ImportTask #102"]

    Root -->|"creates and owns"| Sink
    Root -->|"constructor injection"| Factory
    Sink -->|"borrowed by factory"| Factory
    Root -->|"creates"| Scheduler
    Scheduler -->|"calls create(taskId)"| Factory
    Factory -->|"new, passes AuditSink"| Task1
    Factory -->|"new, passes AuditSink"| Task2
    Task1 -->|"record(...)"| Sink
    Task2 -->|"record(...)"| Sink
    Root -.->|"close() when no tasks remain running"| Sink
```

Each task is created by the factory via `new ImportTask(taskId, auditSink)`. **The container does not need to "know about" the task instance** for the task to use the right dependency. The constructor states the requirement clearly; the factory supplies the exact object wired by the composition root.

The task does not call `close()` because `AuditSink` belongs to the root and can be shared. In this example, the scheduler runs **synchronously**, so all work finishes before `try-with-resources` closes the sink. If using an asynchronous scheduler, the root must wait for or stop tasks still using the sink **before closing it**.

### 6.2. Does a Factory Bean Automatically Make Every Product a Bean?

**Not by default.** Suppose `DefaultImportTaskFactory` is registered as a Spring bean. Inside `create(...)`, it still calls `new ImportTask(...)` like ordinary Java. The returned task instance does not automatically gain full Spring bean lifecycle or proxies merely because the factory is a bean.

Some frameworks support **assisted injection**, container-generated factories, scoped proxies, or manual registration of products. Those are specific mechanisms requiring knowledge of the framework's contract. They do not eliminate the principle: **you must know which party manages which instance**.

## 7. What If an External Library Does Not Accept a Factory?

A library might invoke an empty constructor itself to create callbacks, entities, or listeners. When you **do not control where the object is instantiated**, design options still exist:

1. **Prefer official extension points:** check whether the library supports a factory, initialization callback, service injection hook, or externally supplied adapter.
2. **Place real logic inside an injected service:** the library-created object simply forwards data into a prepared service when the integration API allows passing a service to the adapter.
3. **Pass dependencies explicitly via methods or context:** sensible if dependencies are only needed at processing time and the API provides a suitable context.
4. **Use member injection on existing instances if the framework genuinely supports it:** this is a conditional option requiring verification of callback scope, proxies, and destruction; do not assume parity with managed beans.
5. **Design a dedicated integration boundary:** when instance creation cannot be changed, isolate container access (if genuinely required) inside the integration adapter rather than scattering it across business logic.

For example, a parser may invoke `onRecord(String line)` on an object it instantiates. If the parser supports registering a **caller-supplied** listener, the composition root can construct the listener using constructor injection and register it. If the parser insists on instantiating the listener itself, look for a proper integration mechanism instead of expecting field-injection annotations to work automatically.

**Do not** pass `ApplicationContext` or a general `ServiceLocator` into every entity/task so they call `getBean(...)` at runtime. That obscures real dependencies and binds business logic to the container.

## 8. Testing in Plain Java

Keep `Main.java` from section 6; create `ImportTaskTest.java`:

```java
final class RecordingAuditSink implements AuditSink, AutoCloseable {
    int recordCount;
    int closeCount;
    String lastTaskId;
    boolean closed;

    @Override
    public void record(String taskId, String event) {
        if (closed) {
            throw new IllegalStateException("Sink already closed");
        }
        recordCount++;
        lastTaskId = taskId;
    }

    @Override
    public void close() {
        closeCount++;
        closed = true;
    }
}

public class ImportTaskTest {
    public static void main(String[] args) {
        RecordingAuditSink sink = new RecordingAuditSink();

        try (sink) {
            ImportTaskFactory factory = new DefaultImportTaskFactory(sink);
            ExternalScheduler scheduler = new ExternalScheduler();

            scheduler.execute("TASK-A", factory);
            scheduler.execute("TASK-B", factory);

            check(sink.recordCount == 4, "Each task records twice");
            check("TASK-B".equals(sink.lastTaskId), "Wrong last task");
            check(sink.closeCount == 0, "Task must not close shared sink");

            boolean invalidRejected = false;
            try {
                factory.create(" ");
            } catch (IllegalArgumentException expected) {
                invalidRejected = true;
            }
            check(invalidRejected, "Invalid task ID must be rejected");
            check(sink.recordCount == 4, "Invalid task must not run");
        }

        check(sink.closeCount == 1, "Owner must close once");
        check(sink.closed, "Sink must be closed after scope");

        boolean afterCloseRejected = false;
        try {
            new ImportTask("TASK-LATE", sink).run();
        } catch (IllegalStateException expected) {
            afterCloseRejected = true;
        }
        check(afterCloseRejected, "Use after close must fail");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

```bash
javac -encoding UTF-8 Main.java ImportTaskTest.java
java ImportTaskTest
```

Expected output: `PASS`. The test uses `try (sink)`, valid since **Java 9** when `sink` is final or effectively final. For Java 8, declare the resource inside `try` and use the resource variable within the block.

The test proves the task receives dependencies passed by the factory, runs independently of any container, **does not close** shared dependencies itself, and the root closes the sink after processing finishes. It does not prove Spring lifecycle hooks or a production scheduler will work; those parts require framework-appropriate integration tests.

## 9. Scope: What Happens When Lifetimes Do Not Match?

The managed/unmanaged boundary makes scoping bugs easy to overlook:

| Scenario | Risk | How to Design |
| --- | --- | --- |
| Task created outside the container holds a shared **singleton** bean | May be safe or unsafe depending on thread-safety and shutdown contracts. | Verify shareability; stop tasks before closing the bean. |
| Task outlives the request while holding a **request-scoped** bean | After the request, the dependency may become invalid or the scope inactive. | Pass needed data, create an explicit scope, or use a factory with an appropriate lifecycle. |
| Factory bean returns a **new object** with resources each time | Container may not know to close each individual product. | Document caller or factory as owner; use `try-with-resources`/lifecycle manager. |
| Tasks execute concurrently while holding a mutable collaborator | Race conditions, overwritten data. | Use thread-safe dependencies, create per-task instances, or synchronize. |
| Application shuts down while scheduler still has running tasks | Tasks use already-closed beans. | Stop accepting work, wait/cancel running jobs, then close underlying dependencies. |

**Injecting a dependency is not enough to use it in the right scope.** For example, a provider returning a request-scoped bean may only work when a request scope is active. Asynchronous workers do not automatically inherit full request context merely because they were spawned inside that request.

### 9.1. Difference Between "Supplied" and "Owned"

If a factory creates a short-lived `ReportSession` and the contract states the caller must close it, the code might look like:

```java
// ReportSessionFactory and ReportSession are illustrative contracts.
try (ReportSession session = sessionFactory.open()) {
    session.export(reportId);
}
```

The caller owns the **returned session**, while merely borrowing the injected `sessionFactory`. A container managing the factory does not necessarily manage each session. Similarly, a caller receiving a `Connection` from a pool usually must call `close()` to return the lease to the pool; the pool's owner is responsible for shutting down the pool via its API.

### 9.2. Destroy Callbacks Do Not Replace Cleanup Responsibility

A bean having a destroy hook does not guarantee every object it ever created gets cleaned up. If a factory spawns tasks, sockets, or sessions with independent lifecycles, the factory or caller must have a closing strategy. Cleanup responsibility must be stated explicitly in the API design, even for container-created instances in scopes with special destruction policies.

## 10. Constructor Injection Reduces Coupling to the Creation Mechanism

For required dependencies, constructor injection provides two major benefits:

- **Object is valid immediately upon construction:** no gap waiting for a framework to assign fields. `Objects.requireNonNull` catches missing configuration early.
- **Easy to test and use across environments:** tasks can be instantiated by a composition root, external library factory, test, or container, provided the caller passes valid dependencies.

This **does not mean every object must be managed by a container**. Value objects, DTOs, or short-lived objects can use `new` normally. For key collaborators, clear constructors keep the application's DI structure from depending entirely on annotations.

Conversely, **constructor injection does not automatically add container proxies or callbacks**. If an object requires transaction interceptors or special resource scopes, ensure it is created/used through the appropriate framework mechanism or delegate that work to a managed service called from the unmanaged object.

## 11. How to Verify Whether an Object Is Truly Managed

Do not guess from annotations or class names. When investigating injection/lifecycle bugs, trace:

1. **Who calls the constructor or factory?** Container, composition root, scheduler, ORM, parser, or test?
2. **Which instance is registered?** A bean returned by `@Bean` differs from auxiliary objects `new`-ed inside that method.
3. **Who injects dependencies?** Code calling the constructor, container performing member injection, or an API injecting into an existing instance?
4. **Does the caller receive the raw bean or a proxy?** Do interception features go through the actual call path?
5. **Is the scope still active?** Does the task run during the current request or after the request ends?
6. **Who closes resources?** Container, task factory, scheduler, or caller per contract?
7. **Were failure paths tested?** Missing-binding construction, tasks running after shutdown, duplicate closes, and mid-creation failures.

If an instance created outside the container still operates properly because its dependencies were passed via constructor, that is a valid design. If code expects `@Autowired` to apply to every instance or `@PreDestroy` to run on an unmanaged object, fix the assumption about boundaries.

## 12. Common Misconceptions

**"If a class has `@Component`, any `new` call gets injected."** False under standard bean mechanisms. The annotation lets the framework discover/register the type; it does not register every manually constructed instance.

**"Seeing `new` means the object is definitely outside the container."** Inaccurate. A `@Bean` method can return an object created with `new` and register it as a bean; or a container API may adopt an existing instance per its contract.

**"If a factory is container-managed, its products are always managed too."** No. Returning `new SomeTask(...)` from a factory bean does not automatically register the task in the container.

**"Just assigning dependencies manually makes every other annotation work."** No. Manual injection may suffice for business logic, yet transactions, proxies, lifecycle callbacks, or interceptors require specific framework mechanisms.

**"The container will close every object it ever provided."** You cannot draw that conclusion for all scopes, APIs, and externally created objects. Specific ownership and destruction semantics must be determined.

**"Every object should be turned into a bean."** Unnecessary. Data, DTOs, value objects, and short-lived tasks usually have natural lifecycles outside the container; DI's job is to establish clear dependency boundaries.

**"If dependencies are needed, just pass the whole `ApplicationContext` into the task."** This easily turns the task into a Service Locator client and obscures real dependencies. Prefer constructor injection or a factory with a narrow contract.

## 13. Self-Practice Exercises

**Scenario A — Two instances of the same class.** Spring manages an `EmailService` bean. Elsewhere, code calls `new EmailService()` to create a second instance. Will the second instance automatically receive field injection and destroy callbacks like the bean? What could make the answer differ?

**Scenario B — Bean factory creates tasks.** An `ImportTaskFactory` bean has `create(id)` returning `new ImportTask(id, auditSink)`. The task uses `auditSink` normally. Does that prove the task is container-managed? Who is responsible for closing `auditSink`?

**Scenario C — Request scope.** A task is created during an HTTP request and submitted to an executor that runs after the response is sent. The task holds a dependency valid only during the request. Name two risks and one way to redesign it.

**Scenario D — Transactions.** A class has `@Transactional` on a method, yet is instantiated manually without going through a framework proxy. Why does manually populating all dependency fields not guarantee the method runs in a transaction?

**Scenario E — Refactoring.** A library accepts a `Supplier<Runnable>` to create jobs. Using the idea from section 6, write a factory accepting `AuditSink` via constructor that supplies tasks without calling `container.getBean(...)` inside each task.

**Comparison Hints:**

1. A: Not automatically under standard bean mechanisms; differs only if the instance is passed through a specifically configured integration/injection/lifecycle API.
2. B: No. The task is explicitly constructor-injected yet not automatically a bean; the owner of `auditSink` (typically the root/container managing the adapter) closes it when the scope ends.
3. C: The dependency expires and the worker may lack request context; pass the needed data into the task or create appropriately scoped resources inside the worker with clear closing management.
4. D: Interceptors/proxies require a framework-managed call path; assigning fields does not alter method-invocation dispatch.
5. E: The composition root creates `AuditSink` and injects it into the factory; the supplier/factory returns `new ImportTask(id, sink)`, while the task only uses the sink.

## 14. Takeaways

**A container only injects dependencies and handles lifecycles automatically for objects passing through its corresponding management mechanism.** An object created via `new` in external code can still apply Dependency Injection properly through constructors, yet does not automatically gain field injection, lifecycle callbacks, proxies, or framework scopes. When integrating with schedulers, ORMs, parsers, or external libraries, use explicit factories/adapters at the composition root and define resource ownership.

Grasping this boundary from **plain Java** helps you use a DI container accurately: knowing **who creates, who wires, who uses, who closes**, and knowing when an object needs to be registered as a bean versus simply passed the dependencies it requires.
