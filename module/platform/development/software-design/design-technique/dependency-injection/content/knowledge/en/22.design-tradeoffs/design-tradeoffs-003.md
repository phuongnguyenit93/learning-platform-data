# Manual DI vs. Container DI by Scale and Team Capability

> **Chapter:** Design Tradeoffs  
> **Context:** Dependency Injection (DI) and Inversion of Control (IoC) separate using dependencies from creating, selecting, and assembling objects. This lesson compares **manual wiring in plain Java** with **letting a DI container manage assembly**, across object graph scale, scopes/lifecycles, testing, operational cost, and team capability.

## 1. Learning objectives

After this lesson, you will be able to:

1. State accurately: **DI does not equal a DI container**; constructor injection and a composition root can both be implemented in plain Java.
2. Compare the benefits, limits, and hidden costs of both approaches by **object graph complexity**, not merely lines of code or developer headcount.
3. Identify factors in **team capability, debugging experience, configuration conventions, operations, and testing** that influence the decision.
4. Implement an application with **manual DI** and understand its corresponding configuration in a DI container.
5. Design **constructor injection, resource ownership, scopes, and lifecycles** without confusing container responsibilities with application responsibilities.
6. Plan an incremental migration from manual DI to a container when real needs emerge, while avoiding Service Locator and annotation overuse.
7. Use an evaluation framework suitable for code reviews or architecture decisions instead of following trends.

## 2. Asking the right question: using DI vs. using a container

In a service:

```java
final class CheckoutService {
    private final NotificationChannel channel;

    CheckoutService(NotificationChannel channel) {
        this.channel = java.util.Objects.requireNonNull(channel);
    }

    void confirm(String orderId) {
        channel.send(orderId, "confirmed");
    }
}
```

`CheckoutService` does not pick `ConsoleChannel`, `HttpChannel`, or call `new` to construct its collaborator. It receives a contract through its constructor. **That is already Dependency Injection.**

A DI container does not invent this principle; it provides a **mechanism to execute and manage assembly**. Both approaches can use that exact same constructor:

- **Manual DI:** `Main` or a bootstrap class instantiates implementations with `new`, passes dependencies, and manages lifecycles.
- **Container DI:** The application registers/declares bindings, letting the container instantiate, resolve, and inject instances per configuration and scope.

```mermaid
flowchart TB
    Contract["CheckoutService(NotificationChannel)"]
    Manual["Manual composition root<br/>Plain Java"]
    Container["DI container<br/>config/bindings"]
    Impl["ConsoleChannel / HttpChannel"]

    Manual -->|"selects, creates, and passes"| Contract
    Container -->|"resolves, creates, and injects"| Contract
    Manual -->|"knows implementation"| Impl
    Container -->|"knows implementation"| Impl
```

**Both can adhere to DI and IoC.** What you are choosing is **who executes the wiring work, and with what level of automation and complexity**, not "which approach is inherently more principled."

## 3. Quick tradeoff comparison

| Criterion | Manual DI | DI container |
| --- | --- | --- |
| **Wiring visibility** | Creation/passing statements sit directly in code, easy to trace via IDE/debugger. | Wiring can be spread across configs, annotations, and framework rules; requires tooling and knowledge to trace. |
| **Upfront cost** | Minimal library dependencies; fits small programs. | Requires configuration, dependencies, and learning container mechanics; lower cost if the project already uses that framework. |
| **Large object graphs** | Bootstrap and factories can grow long with repetitive branches. | Container helps resolve/register many dependencies via conventions and bindings. |
| **Multiple implementations** | Root chooses explicitly using `if`, factories, or configuration. | Bindings, qualifiers, and profile/conditional configs aid selection; can also introduce ambiguity. |
| **Scopes and lifecycle** | You define where objects are created, shared, and closed; often via `try-with-resources` and lifecycle managers. | Built-in scopes and destruction callbacks exist, yet still require configuration and clear ownership. |
| **Business testing** | Pass fakes directly without any context. | Should still pass fakes directly in unit tests; adds wiring/context tests. |
| **Misconfiguration detection** | Depends on how bootstrap and validation are written. | Can report errors on context startup; some errors only surface on lazy/scoped resolution. |
| **Startup and footprint** | Fewer background mechanisms, though not automatically faster for every app. | Adds initialization/metadata/proxy overhead depending on container; must be measured in real environments. |
| **Framework integration** | Must bridge manually with web frameworks, lifecycles, and interceptors. | Container integrates natively with the corresponding framework ecosystem. |
| **Team skill demands** | Knowing Java, constructors, and object graphs suffices to start. | Requires understanding scopes, bindings, qualifiers, proxies, lifecycles, and debugging tools. |

Do not decide based on a single row. A batch job with many components that needs no request scope may work very comfortably with manual DI. Conversely, a modest web app already using Spring for HTTP, transactions, and security can leverage the existing container rather than rebuilding a wiring layer.

## 4. Manual DI: when explicitness is an advantage

### 4.1. Advantages

**Easy to trace the object graph.** To see which channel `CheckoutService` receives, look directly at the constructor call site. An IDE takes you straight from `new CheckoutService(channel)` to where `channel` was created—no need to understand annotation or container rules.

**Minimal infrastructure dependencies.** A CLI tool, standalone job, or small Java library can use DI without pulling in a framework just to wire a few objects.

**Fast, isolated testing.** Tests construct `new CheckoutService(fake)` without booting an entire application context. This also holds when production uses a container; manual DI shows that **good testing principles** do not depend on a framework.

**Clear resource ownership.** `try-with-resources` at the root clarifies who creates, who uses, and who closes connections/clients/streams. No guessing whether a bean destruction callback runs in that scope.

**Fits teams building DI fundamentals.** Newcomers can grasp constructor injection, composition roots, lifecycles, and testing in plain Java before tackling annotations, qualifiers, or scoped proxies.

### 4.2. Costs and limitations

As the system grows, the root may need to manage:

- Multiple adapter and service creation paths per environment.
- Multiple implementations with varying selection conditions.
- Factories creating dependencies per request, transaction, job, or tenant.
- Resources requiring ordered initialization and shutdown, including when a startup step fails.
- Multiple entry points: HTTP server, scheduler, message queue consumer, command line.
- Repetitive configuration and validation across modules.

Dumping all `new` calls into a single 500-line `main` still causes maintenance trouble. Manual DI must be structured with **bootstrap factories, wiring modules, and clear scope owners**. That code belongs to your team and must be designed and tested like any other software.

**Do not hand-roll a general-purpose container unnecessarily.** If your code starts accumulating a `Map<Class<?>, Object>` registry, reflection to auto-discover constructors, dynamic scopes, proxies, and custom annotations, your team may be reinventing a DI container with higher maintenance cost than expected.

## 5. Container DI: when standardizing wiring pays off

A container like Spring, Guice, or another framework's DI mechanism helps **declare how to construct the object graph**, resolve dependencies, choose implementations, and manage certain scope/lifecycle features.

### 5.1. Common advantages

**Less repetitive wiring.** When many services use straightforward constructor injection, bean definitions or module bindings can reduce `new` calls and glue code.

**Ecosystem integration.** Applications that already need HTTP controllers, configuration, transactions, schedulers, and interceptors benefit from consistent framework initialization and lifecycle support.

**Rich scope policies.** Some containers offer application, request, or custom scopes alongside providers/factories to resolve objects by context.

**Consistent configuration and startup rules.** Containers can detect certain missing bindings, ambiguous candidates, or constructor cycles when building the context, rather than leaving each assembly site to check manually.

**Extension points for modules.** Modules can contribute bindings via centrally coordinated configuration, useful when multiple teams develop a large codebase.

### 5.2. Often underestimated costs

**Wiring can be harder to see.** A constructor only displays contracts; finding the actual runtime instance may require tracing configs, qualifiers, profiles, conditional bindings, or component scanning.

**Debugging demands framework knowledge.** Errors like "multiple qualifying beans," unscanned beans, uninitialized contexts, scoped proxies used outside a request, or bypassed proxy invocations require understanding container internals.

**Startup and runtime behavior need measurement.** Building contexts, processing metadata, proxies, validation, and bean instantiation all have costs. Magnitude depends on the container, config, app, and environment; there is no universal rule that containers are "slow" or manual DI is "always fast."

**Resource ownership does not vanish.** A container managing a factory does not necessarily manage every object returned by that factory. Prototypes may require caller cleanup; async tasks may outlive the context; shared clients still need ordered shutdown.

**Risk of hiding dependencies.** If services call `applicationContext.getBean(...)` or a generic resolver themselves, the design can degenerate into a **Service Locator**, losing explicitness despite using a container.

**Knowledge and change cost.** The team must agree on configuration styles, scope usage, and testing conventions. Adding an unfamiliar framework can increase onboarding time and upgrade overhead for an otherwise small project.

> A container **automates assembly work**; it does not automatically fix weak business contracts, awkward dependency cycles, or a singleton storing per-user data.

## 6. Plain Java example: wiring, selection, and lifecycle at the root

To compare fairly, keep **business logic framework-free**. An order confirmation app needs a `NotificationChannel`; `plain` mode prints the notice, while `audited` adds an audit line. Simulated adapters make no real network calls.

Create `Main.java` with the complete code:

```java
import java.util.Objects;

interface NotificationChannel {
    void send(String orderId, String message);
}

// Simulated adapter representing an application-scoped resource.
final class ConsoleChannel implements NotificationChannel, AutoCloseable {
    private boolean closed;

    @Override
    public void send(String orderId, String message) {
        if (closed) {
            throw new IllegalStateException("Channel already closed");
        }
        System.out.println("SEND " + orderId + ": " + message);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            System.out.println("CLOSE channel");
        }
    }
}

// Decorator: does not own the delegate created by the root.
final class AuditedChannel implements NotificationChannel {
    private final NotificationChannel delegate;

    AuditedChannel(NotificationChannel delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public void send(String orderId, String message) {
        delegate.send(orderId, message);
        System.out.println("AUDIT " + orderId);
    }
}

// Business service only uses the contract; does not select implementation.
final class CheckoutService {
    private final NotificationChannel channel;

    CheckoutService(NotificationChannel channel) {
        this.channel = Objects.requireNonNull(channel, "channel");
    }

    String confirm(String orderId) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId is required");
        }
        channel.send(orderId, "confirmed");
        return "CONFIRMED:" + orderId;
    }
}

public class Main {
    public static void main(String[] args) {
        String mode = args.length == 0 ? "plain" : args[0];

        // Composition root owns ConsoleChannel.
        try (ConsoleChannel transport = new ConsoleChannel()) {
            NotificationChannel selected = chooseChannel(mode, transport);
            CheckoutService checkout = new CheckoutService(selected);

            System.out.println(checkout.confirm("ORD-101"));
        } // Only the owner closes transport, even on exceptions.
    }

    private static NotificationChannel chooseChannel(
            String mode, ConsoleChannel transport) {
        if ("plain".equals(mode)) {
            return transport;
        }
        if ("audited".equals(mode)) {
            return new AuditedChannel(transport);
        }
        throw new IllegalArgumentException(
                "Unsupported mode: " + mode);
    }
}
```

Compile and run using only the JDK:

```bash
javac -encoding UTF-8 Main.java
java Main plain
java Main audited
```

Output of `java Main plain`:

```text
SEND ORD-101: confirmed
CONFIRMED:ORD-101
CLOSE channel
```

Output of `java Main audited`:

```text
SEND ORD-101: confirmed
AUDIT ORD-101
CONFIRMED:ORD-101
CLOSE channel
```

Points to observe:

1. `CheckoutService` has a constructor taking `NotificationChannel`. This is **DI**, without any library.
2. `Main` chooses `ConsoleChannel` or `AuditedChannel`, keeping concrete implementation decisions near the startup boundary.
3. `ConsoleChannel` is a **root-owned resource**. `CheckoutService` and the decorator only borrow access and never call `close()`.
4. `try-with-resources` cleans up the resource on both normal and failure paths, such as an unsupported mode.
5. With only a few classes in the graph, manual wiring is easy to follow. If layers, scopes, and choices expand sharply, bootstrap maintenance costs should be evaluated.

**Example limitations:** The adapter uses the console and runs sequentially. In production, a singleton channel holding real connections needs clear thread-safety and shutdown contracts. Implementing `AutoCloseable` alone does not guarantee every container will auto-close an instance unless registered and managed properly.

## 7. The same service with container configuration

The following example illustrates how **Spring** replaces part of manual wiring using Java configuration. This snippet **depends on Spring Context**; it cannot run with a bare JDK. Assume `NotificationChannel`, `ConsoleChannel`, and `CheckoutService` are defined as in Section 6 in the same package.

Create `SpringMain.java` in a project with the appropriate Spring dependencies:

```java
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

public class SpringMain {
    @Configuration(proxyBeanMethods = false)
    static class Wiring {
        @Bean(destroyMethod = "close")
        ConsoleChannel consoleChannel() {
            return new ConsoleChannel();
        }

        @Bean
        CheckoutService checkoutService(ConsoleChannel channel) {
            return new CheckoutService(channel);
        }
    }

    public static void main(String[] args) {
        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext(Wiring.class)) {
            CheckoutService checkout = context.getBean(CheckoutService.class);
            System.out.println(checkout.confirm("ORD-101"));
        }
    }
}
```

`SpringMain` implements the **equivalent of `plain` mode**. To select `audited` based on configuration, add appropriate bindings/`@Qualifier` or a factory method making that decision at bootstrap; do not add container lookups into `CheckoutService`.

Comparison:

| Responsibility | Manual DI in `Main` | DI container in `SpringMain` |
| --- | --- | --- |
| Select concrete adapter | `new ConsoleChannel()` | `@Bean ConsoleChannel consoleChannel()` |
| Supply dependency | `new CheckoutService(selected)` | Container supplies the `ConsoleChannel channel` parameter to the `@Bean` method |
| Keep service independent | `CheckoutService(NotificationChannel)` constructor | **The exact same constructor** |
| Decide adapter cleanup | `try-with-resources` at root | Bean with `destroyMethod = "close"`, context manages teardown |
| Launch application | Call constructed service directly | Retrieve service from context at bootstrap and invoke |

**Important equivalence:** `CheckoutService` code **does not change** between the two approaches. The container does not require business classes to extend a special "base service" just to receive constructor injection.

### 7.1. Do not draw speed conclusions from a tiny example

The manual example has fewer classes and startup steps, so it looks shorter and simpler. In a real application that already uses Spring web/transactions/security, registering two more beans adds minimal cost. Conversely, adding an entire container to a CLI with three services may not be worthwhile.

There is no reliable conclusion from **a single sample snippet** that containers are always slower, always faster, or always reduce lines of code. Measure **startup time, memory usage, debuggability, and actual change effort** on your own system.

### 7.2. Note that "being managed" does not automatically propagate to child objects

A `@Bean` method may return `new CheckoutService(channel)` and let the container manage that registered instance. Yet if `CheckoutService` calls `new SomeTask(...)` internally inside a method, that task is **not automatically** managed by the container with destruction callbacks or proxies. Objects outside container scope still need explicit owners and scopes.

## 8. Plain Java testing: protecting the design before picking tools

Create `CheckoutServiceTest.java` in the same directory as `Main.java`. The test requires no Spring:

```java
final class RecordingChannel implements NotificationChannel {
    int calls;
    String lastOrderId;
    String lastMessage;

    @Override
    public void send(String orderId, String message) {
        calls++;
        lastOrderId = orderId;
        lastMessage = message;
    }
}

public class CheckoutServiceTest {
    public static void main(String[] args) {
        RecordingChannel fake = new RecordingChannel();
        CheckoutService checkout = new CheckoutService(fake);

        String result = checkout.confirm("ORD-TEST");
        check("CONFIRMED:ORD-TEST".equals(result),
                "Wrong result");
        check(fake.calls == 1,
                "Expected exactly one send");
        check("ORD-TEST".equals(fake.lastOrderId),
                "Wrong order ID");
        check("confirmed".equals(fake.lastMessage),
                "Wrong message");

        boolean invalidRejected = false;
        try {
            checkout.confirm(" ");
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "Blank order ID must be rejected");
        check(fake.calls == 1,
                "Invalid order must not trigger extra send");

        boolean missingDependencyRejected = false;
        try {
            new CheckoutService(null);
        } catch (NullPointerException expected) {
            missingDependencyRejected = true;
        }
        check(missingDependencyRejected,
                "Required dependency must not be null");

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
javac -encoding UTF-8 Main.java CheckoutServiceTest.java
java CheckoutServiceTest
```

Expected output:

```text
PASS
```

**This unit test is necessary in both architectures.** It verifies that the service invokes its contract properly and validates inputs; it does not test a real network adapter or container bindings.

If production uses a container, you also need **integration/wiring tests** to verify:

- Context starts successfully under supported environment configurations.
- Each consumer receives the intended implementation/qualifier.
- Dependency scopes match guarantees: singleton, request, prototype, or custom scope.
- Resources are closed at the right time, never while consumers are still active.
- No constructor cycles or missing bindings occur at startup or lazy resolution.

If manual DI uses multiple factories, you still need **wiring/smoke tests** for the composition root. Having no container does not mean wiring is automatically valid across every branch.

## 9. What scale actually makes manual DI hard to maintain?

Avoid rules of thumb like "over 20 services means use a container." Class count is only an **indirect signal**; two applications with the same number of classes can differ vastly in assembly complexity.

Evaluate specific axes:

| Axis | Manual DI stays easy to manage when… | A container becomes more worth considering when… |
| --- | --- | --- |
| **Object graph depth and branching** | A few clear bootstrap modules with stable dependencies. | Deep layers with many interdependent instantiation and selection points. |
| **Environment variations** | A few clear modes testable with switches/factories. | Many profiles/modules with complex conditional bindings. |
| **Scope diversity** | Mostly application scope plus `try-with-resources` per operation. | Many request/job/custom scopes needing resolution synced with a framework. |
| **Lifecycle** | Simple owners and shutdown order, easy to express. | Many resources, init/destroy callbacks, web scheduler/pool integrations. |
| **Number of entry points** | One `main` or a standalone job. | HTTP, queues, schedulers, and CLIs all needing consistent wiring and lifecycles. |
| **Framework integration** | Standalone library where plain Java is the goal. | System already relies heavily on a web/security/transaction framework's container. |
| **Rate of change** | Dependencies added rarely; wiring changes little. | Teams frequently add modules/bindings, risking duplicated assembly code. |
| **Governance** | Small root with one clearly responsible team. | Need standardized module configs so multiple teams can contribute safely. |

**Measure complexity by decision points and lifecycles, not by counting `new` statements.** A root with 80 uniform instantiations can still be easier to understand than 15 beans wrapped in unpredictable proxies, scopes, and conditional bindings.

### 9.1. Signs you should improve manual composition before switching tools

- `main` is too long only because bootstrap factories have not been extracted.
- Services look up env/config themselves instead of receiving values or pre-selected adapters.
- A `GlobalRegistry` singleton holds all dependencies for services to pull at will.
- Resource closing logic is duplicated without clear ownership.
- Tests cannot inject fakes because constructors/services still instantiate dependencies via `new`.

These are usually **design organization** issues. They can be improved with constructor injection, wiring modules, and explicit scope owners **before needing a container**. Switching to a framework before fixing responsibility boundaries may just move the complexity into annotations.

### 9.2. Signs a container offers clear benefits

- The application already has a container, yet parts of the code duplicate wiring/lifecycle management manually.
- Many modules need shared selection and scope policies with startup validation.
- Official framework integrations require container-managed beans/lifecycles.
- The team has solid conventions for constructor injection, qualifiers, conditional configs, and context tests.
- The cost of maintaining custom factories, scope managers, or manual registrations is **measured**, not merely a vague feeling of "too much boilerplate."

## 10. Team capability can outweigh codebase size

A small team fluent in plain Java can keep manual DI transparent and reliable. A team that has operated many Spring projects can write container wiring faster and with fewer errors. Conversely, introducing an unfamiliar framework into a time-pressured project can increase risk.

### 10.1. Capabilities required for manual DI

The team should agree on:

1. **Constructor injection** for required dependencies; avoid partially initialized states.
2. **Clear composition root:** Implementations are chosen at bootstrap, not by scattering `new HttpClient(...)` inside business logic.
3. **Scopes and ownership:** Who creates, who uses, who closes, and who manages resources on error paths.
4. **Narrow factory contracts** when fresh objects are needed per request/job.
5. **Unit tests with fakes** and root smoke tests; avoid relying on global mutable state.
6. **Clear debugging paths** for missing configs, constructor cycles, and shutdown.

Without these habits, manual DI can just as easily turn into scattered `new` calls and unmanageable global singletons.

### 10.2. Additional capabilities required for a container

Beyond the fundamentals above, the team must understand:

- How the container registers/discovers beans; differences between component scanning, `@Bean`, module bindings, and factories.
- Resolving multiple candidates via qualifiers/names/priorities in that framework.
- What scopes actually mean, including request, prototype, and proxies.
- Bean lifecycles and destruction callback limits, especially for unmanaged objects.
- Context startup failures, dependency cycles, lazy/providers, and when errors trigger.
- Self-invocation/proxies/interceptors if using transactions, caching, or security.
- Writing container-free tests for business logic and knowing when context/integration tests are required.
- Upgrading dependencies/frameworks, configuring environments, and observing behavior in production.

Not every team member needs to memorize the entire framework internals, but there must be **consistent usage conventions**, onboarding docs, and engineers capable of diagnosing scope/wiring failures in operations.

### 10.3. Questions for team leads

Instead of asking "Which technology is more popular?", ask:

- Who will debug a missing-dependency error during a live deployment?
- How many people understand the difference between prototype, singleton, and request scope?
- How long does it take a newcomer to trace how `CheckoutService` is created?
- Can use cases be tested without booting the entire application?
- Who owns configuration, framework upgrades, and reviewing binding changes?
- Which environments must the system support long-term (CLI, server, plugins, constrained runtimes)?

A good decision is one **the team can maintain and operate**, not one with more annotations or fewer bootstrap lines.

## 11. Total cost of ownership: looking across the project lifecycle

Comparing only "lines of wiring code" misses many costs.

You can frame it as:

\[
\text{TCO} \approx \text{initial cost} + \text{change cost} + \text{testing cost} + \text{operational cost} + \text{training/upgrade cost}
\]

This is a **questioning framework**, not a fixed numerical prediction formula. Each item must be measured or assessed in your organization's context.

| Item | What to observe in practice |
| --- | --- |
| Adding a new use case | How many files change, wiring time, new conditional branches? |
| Swapping an implementation | Must business code change? When do config errors surface? |
| Unit testing | Can plain Java tests with fakes run quickly? |
| Integration testing | How much effort to boot contexts and resources? |
| Production debugging | Can wrong beans/instances/scopes be diagnosed from logs and stack traces? |
| Startup and memory | What are the measured numbers in the target deployment environment? |
| Training and handoff | How soon does a newcomer understand the composition root and lifecycle? |
| Upgrades | Do API, container config, or transitive dependency breaks happen frequently? |

**Avoid unmeasured quantitative claims.** There is no universal "30% savings" or "2x speed" applying to every application. A prototype comparing identical functionality, lifecycle requirements, and test suites is far more trustworthy than impressions from demo code.

## 12. A decision framework for review sessions

Rate each criterion as **low / medium / high** using concrete evidence, then discuss; **do not mechanically sum points to automate a decision**.

| Criterion | Evidence-based question | Direction it favors |
| --- | --- | --- |
| Graph complexity | How many wiring modules, binding branches, and factories change regularly? | Simple → manual; complex → consider container. |
| Scope/lifecycle | Are there many request/custom scopes, resource callbacks, and coordinated shutdowns? | Few → manual; many with good framework support → container. |
| Existing ecosystem | Does the project already use a framework with a container? | Deeply used → prefer leveraging existing container. |
| Team capability | Which tools can the team debug proficiently? Are guidelines and tests in place? | Favor tools the team operates reliably. |
| Runtime constraints | Are there strict startup, footprint, or packaging constraints? | Measure in real environment; may favor simpler design. |
| Frequency of change | Do bindings/implementations change often? | Frequent → automation benefit increases. |
| Failure risk | What is the blast radius of scope/wiring bugs, and are they caught early? | Favor testable, observable, controllable architecture. |

Sample interpretations:

**Scenario A — A command-line tool.** One entry point, three to ten collaborators mostly living for one run, no request scope. Plain Java with a composition root and `try-with-resources` works well; adding a container just to skip a few `new` lines may not pay off.

**Scenario B — A web app already using Spring.** Many controllers, services, repositories, request scopes, and transaction/security mechanics. If the team knows the framework, using the built-in container usually beats building a parallel wiring layer.

**Scenario C — A modest-sized service with complex plugins/configs.** Few classes, yet implementations vary by module and environment and lifecycles change constantly. Evaluate a container or explicit module bindings rather than assuming "small always means manual."

**Scenario D — A legacy system full of singletons and Service Locators.** Do not move every object into a container at once. First extract contracts, move dependencies to constructors, and write tests. A container only helps once the dependency graph is clear and no longer tied tightly to global state.

## 13. The middle path: using a container while keeping a clear composition root

The two choices are not strictly "all or nothing." A system can:

- Let the container manage application-scoped beans and framework-integrated adapters.
- Use **constructor injection** for business services, avoiding container API calls inside methods.
- Use **dedicated factories** to create short-lived sessions/jobs with explicit ownership.
- Use plain Java for value objects, DTOs, and domain models that need no container.
- Configure complex adapters explicitly in Java config rather than creating them implicitly via component scanning.
- Keep service unit tests independent of any context; use context tests for actual wiring.

```mermaid
flowchart TD
    Bootstrap["Bootstrap / container configuration"]
    Managed["Managed adapters & services"]
    Factory["Typed job/session factory"]
    Job["Short-lived job<br/>outside container if needed"]
    Domain["Domain objects / DTOs"]

    Bootstrap -->|"creates & owns"| Managed
    Bootstrap -->|"wires"| Factory
    Factory -->|"creates instance, clear contract"| Job
    Managed -->|"processes"| Domain
    Job -->|"uses injected dependencies"| Managed
```

**The composition root still exists as a responsibility**, even when a container executes it. Bean configuration and application startup form the composition root of the architecture; do not turn services into places calling `getBean(...)` on every request.

### 13.1. Watch out when a container creates a factory whose products are unmanaged

If a `JobFactory` bean has a `create()` method calling `new Job(dependency)`, that plain `Job` object does not automatically become a managed bean with full destruction callbacks and proxies. The factory can inject the right dependencies into the job, yet you must specify **who owns the job and its resources**.

This illustrates why container conveniences do not eliminate the scope and lifecycle decisions developers must understand from plain Java.

## 14. Migrating incrementally from manual DI to a container

A low-risk roadmap:

1. **Document the current state:** List entry points, dependencies, implementations, and where resources are created; sketch the key object graph.
2. **Separate business logic from concrete class selection:** Move required dependencies into constructors; do not start by blanket-scanning annotations everywhere.
3. **Write plain Java tests:** Use fakes/spies to verify behavior, error cases, and null dependencies; protect contracts.
4. **Centralize wiring into a composition root:** Even before adopting a container, remove scattered `new HttpClient(...)` and global lookups from services.
5. **Select a slice of wiring to migrate:** Often application-scoped adapters or framework-managed modules.
6. **Make bindings and scopes explicit:** Use qualifiers/configs when multiple implementations exist, and define resource owners and shutdown.
7. **Add wiring tests:** Boot the context with real config; verify implementations, lifecycles, scopes, and startup failures.
8. **Migrate entry points gradually:** HTTP/CLI/jobs as needed, ensuring two composition roots never compete to close the same resource.
9. **Observe and measure:** Startup time, memory, configuration errors, development time, and debugging effort.
10. **Preserve business service contracts:** If the container is ever replaced later, the core can still be instantiated and tested via constructor injection.

### 14.1. Rollback and API compatibility

For code used by other modules, do not rush to delete old public constructors or factory APIs simply because the container now knows how to instantiate the bean. External callers may still call `new LegacyService()`. If compatibility must be kept, add the new DI constructor alongside a planned bridge path, and test source/binary/behavioral compatibility before removing old APIs.

Do not let the bridge silently fall back to `GlobalContainer.get(...)`: that introduces a hidden Service Locator and couples non-framework callers to container initialization order. When legacy behavior cannot be safely preserved (especially with closable resources), treat it as a planned breaking change under your release policy rather than promising compatibility without guaranteeing it.

## 15. Common misconceptions

**"Without a container, there is no DI."** False. Passing dependencies via constructors at a composition root is DI.

**"Using a container automatically produces good design."** False. Constructor cycles, poor abstractions, unsafe shared state, and scope mismatches can still exist.

**"Manual DI always fits small projects; containers always fit large projects."** Oversimplified. Costs depend on selection branches, scopes, lifecycles, integration environment, and team capability—not class count alone.

**"Containers reduce boilerplate, so they are definitely cheaper."** You must factor in debugging, context tests, training time, and framework upgrades.

**"Manual DI means putting every `new` in one giant method."** No. You can split wiring modules/factories inside the bootstrap layer, as long as instantiation decisions are not pushed into business services.

**"Singleton beans are thread-safe by default."** False. The container shares the instance; developers must design collaborators and concurrent data access safely.

**"Containers automatically close every object created in the app."** False. Destruction depends on whether the object is managed, its scope, and framework contracts. Resources created externally need their own owners.

**"Just injecting `ApplicationContext` into a service makes it flexible."** That can become a hidden Service Locator, keeping real dependencies out of the constructor.

**"There must be one choice across the entire codebase."** Not required. A container can manage the parts where it helps; plain Java objects can still be constructed normally.

## 16. Practice exercises and discussion

**Exercise 1 — Principle or tool?** A CLI creates `NotificationChannel` and injects it into `CheckoutService` via its constructor. Is this DI? Is a container needed to demonstrate IoC?

**Exercise 2 — Cost evaluation:** One app has 60 classes, one entry point, one deployment mode, and mostly resource-free services. Another app has 18 classes yet multiple request scopes and background jobs. Can class count alone determine the tooling choice? Name three metrics to gather first.

**Exercise 3 — Team capability:** A team already has Spring in its stack, yet developers frequently run into bean scope and qualifier bugs. Propose three improvements in guidelines/tests/onboarding before expanding automatic wiring.

**Exercise 4 — Lifetime:** Two services share one HTTP client. If one service closes the client after each request, can a container fix that automatically? How should owner and shutdown location be defined?

**Exercise 5 — Testing:** Add a smoke test for `Main` in Section 6: try mode `unknown` and verify adapter selection is rejected; explain why unit testing `CheckoutService` does not automatically cover that mode branch.

**Exercise 6 — Incremental migration:** Part of an application uses manual DI while the web part uses a container. How do you avoid creating the same pool twice or having both sides claim the right to close it?

**Exercise 7 — Challenging the choice:** When might fast startup or low footprint make manual DI a strong candidate? Why must you still benchmark in the target environment rather than concluding from a toy example?

**Comparison hints:**

1. Yes; passing dependencies from outside is DI. A container only automates it.
2. No. Inspect graph branching, scopes/lifecycles, current wiring/debugging effort, and operational constraints.
3. Standardize constructor injection and qualifiers, write context tests for key configs, train on scopes/proxies/lifecycles, and document how to read startup errors.
4. No. A service using a borrowed dependency must not close it; the root/container lifecycle owner closes it after all consumers finish.
5. Wiring tests at the root verify mode selection; service unit tests assume a valid `NotificationChannel` is already supplied.
6. Designate one composition boundary to own the pool; the container can manage the pool and pass it to manual factories via injection instead of both sides instantiating and closing it independently.
7. Manual DI can reduce background mechanisms, yet real results depend on framework configuration, adapters, bean count, and runtime. Measure startup/footprint on the target workload and deployment.

## 17. Conclusion

**Manual DI and container DI are not opposed in principle:** both should keep business classes depending on contracts and receiving collaborators via constructors, while implementation selection and graph construction live in the composition root.

Choose **manual DI** when explicitness, few scopes, and wiring maintenance cost are better than automation overhead. Choose a **container** when framework integration, complex graphs/lifecycles, and team capability support configuring, debugging, and testing reliably. When unsure, keep the **plain Java core**, measure real pain points, and evolve wiring as needed rather than picking a tool first and warping your design around it.
