# Comparing the Same Design with Manual DI and a Container

## 1. Practice Goal: Swap Wiring, Keep Business Logic Unchanged

In **Dependency Injection (DI)**, the core idea is that an object **receives** dependencies from outside rather than deciding to instantiate them itself. **Inversion of Control (IoC)** moves the authority to choose and wire collaborators somewhere else. That place can be plain Java code in a **composition root**, or a **DI container** such as Spring.

What matters is: **switching from manual DI to a container does not mean rewriting business services**. If `OrderService` already accepts `OrderStore`, `ReceiptSender`, and `Clock` via its constructor, the exact same class works in both setups.

This is a **Practice** lesson in the **Dependency Injection** module. We compare two wiring paths over **the exact same model, the exact same constructor, and the exact same business test suite**, while observing impacts on configuration, lifecycle, scope, error detection, and complexity. First we run in **plain Java**, then use a minimal Spring IoC container **without Spring Boot** to isolate what the container actually does.

After this lesson, you should be able to:

1. Write a service unaware of whether it is constructed manually or by a container.
2. Wire an object graph with `new` and constructor injection at a composition root.
3. Register the exact same object graph using Spring `@Configuration` and `@Bean`, then retrieve the wired service at the application boundary.
4. Write unit tests with fakes **without starting a container**, and test container wiring separately.
5. Compare cost of change, error detection, scope, ownership, and when to consider a container.

**Success criterion:** Both applications place an order with identical values, invoke the same contracts, and produce equivalent business outcomes. Only **how objects are created/connected** differs.

## 2. Defining the Problem and Design Boundaries

Our sample ordering application needs to:

- Accept an order ID and an amount in **cents**.
- Obtain the creation timestamp from `java.time.Clock`.
- Persist the order via the `OrderStore` port.
- Send a receipt via the `ReceiptSender` port.
- Return the processed order.

To keep focus on DI, the example skips taxes, databases, HTTP servers, or real emails. Default adapters store in memory and print receipts to console. Persistence and sending remain **two external side effects** separated from the business service.

### 2.1. Shared Object Graph Diagram

```mermaid
flowchart TB
    Entry["Entry point"]
    Root["Manual composition root<br/>or Spring context/config"]
    Service["OrderService"]
    Store["OrderStore"]
    Sender["ReceiptSender"]
    Clock["Clock"]
    Mem["InMemoryOrderStore"]
    Console["ConsoleReceiptSender"]
    Utc["Clock.systemUTC()"]

    Entry --> Root
    Root -->|"creates / resolves / injects"| Service
    Service -.->|"constructor dependency"| Store
    Service -.->|"constructor dependency"| Sender
    Service -.->|"constructor dependency"| Clock
    Mem -.->|"implements"| Store
    Console -.->|"implements"| Sender
    Utc -.->|"instance"| Clock
```

The dependency graph **does not change** when moving to Spring. In manual DI, `ManualApp` calls `new` and passes references directly. In Spring, bean configuration describes the graph, and the container creates or resolves beans and invokes constructors. Both apply DI and IoC at the wiring boundary.

### 2.2. Do Not Mix Dependencies with Per-Call Data

| Category | In This Example | Supplied Where? |
| --- | --- | --- |
| Stable dependencies | `OrderStore`, `ReceiptSender`, `Clock` | Constructor `OrderService(...)` |
| Per-call business data | `orderId`, `amountCents` | Method `place(orderId, amountCents)` |
| Implementation choice config | Console vs. another adapter | Composition root or container configuration |
| Resource lifecycles | Closing client/file writer if owned by adapter | Owner at root/container per contract |

The service must not read `System.getenv()` to pick an adapter or call `new` on an HTTP client. Equally, do not put `orderId` into the constructor of a service meant to handle many orders.

## 3. Preparing a Shared Code Layout

We use Java **17 or later**. The business classes below **have zero Spring imports**, so they run unmodified in both applications.

Illustrative project layout:

```text
di-comparison/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── example/
                └── di/
                    ├── Order.java
                    ├── OrderStore.java
                    ├── ReceiptSender.java
                    ├── OrderService.java
                    ├── InMemoryOrderStore.java
                    ├── ConsoleReceiptSender.java
                    ├── ManualApp.java
                    ├── SpringWiring.java
                    ├── ContainerApp.java
                    ├── OrderServicePlainTest.java
                    └── ContainerWiringSmoke.java
```

Test files named `*Test`/`*Smoke` sit under `src/main/java` **solely so they can be run as normal Java programs without JUnit**. In a real project, move tests to `src/test/java`, use a testing framework, and exclude them from production packaging.

### 3.1. Minimal Maven Setup

The Spring IoC container comes from `spring-context`. No web server, Spring Boot, or `spring-boot-starter` is needed. Use a Maven project with **`pom.xml`**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>di-comparison</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-context</artifactId>
            <version>6.2.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The versions in `pom.xml` are **illustrative baselines** so the exercise has a concrete configuration, not a recommendation to stay on an older version forever. In real projects, choose Spring/Maven plugin versions supported by your organization and maintenance policy. Everything below uses only stable Spring Framework 6.x APIs.

## 4. Step A: Writing Business Logic in Plain Java

### 4.1. `Order.java` — Immutable Result Data

```java
package example.di;

import java.time.Instant;
import java.util.Objects;

public record Order(String id, long amountCents, Instant createdAt) {
    public Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(createdAt, "createdAt");
        if (id.isBlank()) {
            throw new IllegalArgumentException("order id must not be blank");
        }
        if (amountCents < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
    }
}
```

A `record` fits result data with immutable components. Here `String` and `Instant` are also immutable; no mutable list is stored directly.

### 4.2. Two Infrastructure Ports

**`OrderStore.java`**

```java
package example.di;

public interface OrderStore {
    void save(Order order);
}
```

**`ReceiptSender.java`**

```java
package example.di;

import java.io.IOException;

public interface ReceiptSender {
    void send(Order order) throws IOException;
}
```

Both interfaces are **ports**: the service states it needs saving and sending, without mentioning a database, SMTP, or console. `IOException` signals that a receipt-sending adapter can perform I/O and fail.

### 4.3. `OrderService.java` — Constructor Injection

```java
package example.di;

import java.io.IOException;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class OrderService {
    private final OrderStore store;
    private final ReceiptSender receipts;
    private final Clock clock;

    public OrderService(
            OrderStore store,
            ReceiptSender receipts,
            Clock clock) {
        this.store = Objects.requireNonNull(store, "store");
        this.receipts = Objects.requireNonNull(receipts, "receipts");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public Order place(String orderId, long amountCents) throws IOException {
        // Validate before causing any external side effects.
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        if (amountCents < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }

        Order order = new Order(
            orderId, amountCents, Instant.now(clock));
        store.save(order);
        receipts.send(order);
        return order;
    }
}
```

This is **the only class whose business behavior we need to unit test**. It knows nothing of Spring, registries, bean names, or startup entry points. When swapping wiring mechanisms, we **do not modify** this file.

### 4.4. Two Simple Adapters

**`InMemoryOrderStore.java`**

```java
package example.di;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Order> orders = new ConcurrentHashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    public Order find(String orderId) {
        return orders.get(orderId);
    }
}
```

**`ConsoleReceiptSender.java`**

```java
package example.di;

public final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void send(Order order) {
        System.out.println(
            "RECEIPT " + order.id() + ": " + order.amountCents() + " cents");
    }
}
```

`ConcurrentHashMap` makes basic map operations safe under concurrent access, yet **does not make saving an order and sending a receipt an atomic transaction**. `ConsoleReceiptSender` only simulates sending without sending real emails. Neither adapter holds closeable resources, so the starter example does not yet need `try-with-resources` for them.

## 5. Step B: Manual DI via a Composition Root

**`ManualApp.java`**

```java
package example.di;

import java.io.IOException;
import java.time.Clock;

public final class ManualApp {
    public static void main(String[] args) throws IOException {
        // Composition root: choose implementations and lifetimes.
        OrderStore store = new InMemoryOrderStore();
        ReceiptSender sender = new ConsoleReceiptSender();
        Clock clock = Clock.systemUTC();

        OrderService orders = new OrderService(store, sender, clock);
        Order result = orders.place("O-101", 25_000);

        System.out.println("Created: " + result.createdAt());
    }
}
```

**Where does DI happen?** The call `new OrderService(store, sender, clock)` itself is constructor injection. `ManualApp` chooses and instantiates adapters, then passes them to the business object. `OrderService` never manages dependency creation.

Run with Maven (from the directory containing `pom.xml`):

```bash
mvn -q compile exec:java -Dexec.mainClass=example.di.ManualApp
```

Or, since `Order.java` through `ManualApp.java` need no Spring, you can compile **just the plain-Java files** with `javac`:

```bash
javac -d out \
  src/main/java/example/di/Order.java \
  src/main/java/example/di/OrderStore.java \
  src/main/java/example/di/ReceiptSender.java \
  src/main/java/example/di/OrderService.java \
  src/main/java/example/di/InMemoryOrderStore.java \
  src/main/java/example/di/ConsoleReceiptSender.java \
  src/main/java/example/di/ManualApp.java
java -cp out example.di.ManualApp
```

The multiline command above uses Bash line continuation `\`. In PowerShell, use a single-line `javac -d out ...` command or PowerShell's corresponding continuation syntax. Do not compile `SpringWiring.java`/`ContainerApp.java` with bare `javac` unless Spring is provided on the classpath.

Output looks like:

```text
RECEIPT O-101: 25000 cents
Created: 2026-01-01T12:34:56Z
```

The timestamp above is a formatting example; in real runs it reflects `Clock.systemUTC()`.

### 5.1. Strengths of Manual Wiring

- **Explicit:** reading `ManualApp` reveals every implementation choice immediately.
- **Framework-free:** business code and composition root run on the JDK alone.
- **Compiler catches constructor mistakes early:** missing an argument in `new OrderService(...)` fails compilation immediately.
- **Easy to debug:** no bean scanning, qualifiers, profiles, or framework scoping rules to trace.
- **Easy to unit test:** tests simply instantiate fakes and call the same constructor.

However, as object graphs deepen across many layers, the root can accumulate lots of instantiation boilerplate, ordering code, and resource-lifecycle tracking. That is when a container or modular composition helpers can reduce repetition.

## 6. Step C: Same Design, Wired by the Spring Container

Now **keep all six files unchanged**: `Order`, `OrderStore`, `ReceiptSender`, `OrderService`, `InMemoryOrderStore`, `ConsoleReceiptSender`. Only add container configuration and an entry point.

### 6.1. `SpringWiring.java` — Registering Beans

```java
package example.di;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SpringWiring {
    @Bean
    public OrderStore orderStore() {
        return new InMemoryOrderStore();
    }

    @Bean
    public ReceiptSender receiptSender() {
        return new ConsoleReceiptSender();
    }

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }

    @Bean
    public OrderService orderService(
            OrderStore store,
            ReceiptSender sender,
            Clock clock) {
        return new OrderService(store, sender, clock);
    }
}
```

`@Bean` registers a method's return value in the Spring context. For `orderService(...)`'s parameters, Spring resolves compatible `OrderStore`, `ReceiptSender`, and `Clock` beans and passes them to the factory method. This registration style **requires zero Spring annotations on business or adapter classes**.

`@Configuration(proxyBeanMethods = false)` tells Spring this example does not need CGLIB proxying for direct inter-bean method calls. We do not call `orderStore()` inside `orderService()`; instead, Spring injects dependencies through **bean method parameters**. That makes wiring explicit and avoids confusing `@Bean` methods with ordinary factory calls.

### 6.2. `ContainerApp.java` — Starting the Context

```java
package example.di;

import java.io.IOException;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

public final class ContainerApp {
    public static void main(String[] args) throws IOException {
        // Equivalent root in the Spring run path:
        try (AnnotationConfigApplicationContext context =
                new AnnotationConfigApplicationContext(SpringWiring.class)) {

            // Retrieve the entry point wired by the container.
            OrderService orders = context.getBean(OrderService.class);
            Order result = orders.place("O-101", 25_000);

            System.out.println("Created: " + result.createdAt());
        } // Close ApplicationContext at end of example lifecycle.
    }
}
```

Run:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.di.ContainerApp
```

Output carries the same meaning:

```text
RECEIPT O-101: 25000 cents
Created: 2026-01-01T12:34:56Z
```

**Two runs are not expected to share `createdAt`** because each reads the system clock at a different moment. They are equivalent in contract, save/send ordering, and amounts; exact timestamp testing is handled separately with `Clock.fixed`.

### 6.3. What Moved From `ManualApp` to Spring?

```mermaid
sequenceDiagram
    participant Main as ContainerApp
    participant Ctx as Spring ApplicationContext
    participant Config as SpringWiring
    participant Svc as OrderService
    participant Adapters as Store / Sender / Clock

    Main->>Ctx: new AnnotationConfigApplicationContext(...)
    Ctx->>Config: read @Bean definitions
    Ctx->>Config: resolve orderStore / receiptSender / clock
    Config-->>Ctx: bean instances
    Ctx->>Config: invoke orderService(store, sender, clock)
    Config->>Svc: new OrderService(...)
    Svc-->>Ctx: service instance
    Main->>Ctx: getBean(OrderService.class)
    Ctx-->>Main: service
    Main->>Svc: place("O-101", 25000)
    Svc->>Adapters: save(order), send(order)
    Main->>Ctx: close()
```

This diagram shows a **conceptual** sequence for reading the graph, not a promise that the container constructs every bean in that exact observable order under all configurations. Spring supports eager/lazy singleton initialization depending on metadata and demand. What matters in this lesson is that **`OrderService` receives the exact registered dependencies**.

Calling `context.getBean(OrderService.class)` at the **startup boundary** is appropriate to obtain the entry point. **Never** pass `ApplicationContext` into `OrderService` and call `getBean` inside business methods; that turns DI into a service locator and hides dependencies.

## 7. Comparing the Two Composition Roots

| Aspect | Manual DI | Spring Container |
| --- | --- | --- |
| Declaring `OrderService` dependencies | Three-parameter constructor | **Exact same three-parameter constructor** |
| Selecting implementations | `new` statements in `ManualApp` | `@Bean` methods in `SpringWiring` |
| Where service is created | `new OrderService(...)` at root | `@Bean orderService(...)` invoked by container |
| Dependency resolution | Author passes references directly | Spring matches beans by type and metadata |
| Catching wiring errors | Many caught at compile time, some at runtime | Missing/ambiguous beans typically fail at context creation/resolution |
| Default scope | Determined by how root creates and holds references | Default singleton per context |
| Shutdown management | Root closes resources it created/owns | Context runs destroy callbacks for container-managed beans |
| Testing business logic | Fakes + direct constructor | **Still fakes + direct constructor** |
| Testing wiring | Test root/module composition if needed | Add context/configuration tests |
| Infrastructure overhead | Minimal machinery, more wiring lines for big graphs | Adds framework dependency, metadata, bean/lifecycle rules |

**What stayed constant:** business logic depends on `OrderStore`, `ReceiptSender`, and `Clock`, not on `ManualApp` or `AnnotationConfigApplicationContext`. That is concrete proof that **DI is a design principle; a DI container is a tool supporting that principle**.

### 7.1. Spring Does Not Replace Design Thinking

If `OrderService` has too many responsibilities, switching `new` to `@Bean` will not fix it. If a request-scoped resource is injected directly into a singleton and used after the request ends, the container will not automatically make that design right either. A container helps **register, resolve, instantiate, configure, and manage part of the lifecycle**, yet you still must design business boundaries, scopes, and ownership.

### 7.2. Annotated Constructor or Not?

The example uses `@Bean` so the core stays completely framework-free. In Spring, you can also annotate `OrderService` with `@Service` and let component scanning discover it. With a single constructor, modern Spring generally does not require `@Autowired` on the constructor. That is an **alternative option**—do not add both `@Service` and `@Bean OrderService` simultaneously in the runnable example, as that creates duplicate beans.

Choosing `@Bean` vs. `@Service` does not alter the constructor injection contract. `@Bean` fits well when centralizing wiring at the config boundary or wiring classes you do not own; component scanning is convenient for application-owned components placed in a well-scoped package.

## 8. Step D: One Unit Test Suite for Both Wiring Styles

A complete DI exercise cannot stop at "the app runs." You must prove the **service can be constructed in tests using fakes**, regardless of whether runtime uses manual wiring or a container.

Create **`OrderServicePlainTest.java`**:

```java
package example.di;

import java.io.IOException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class OrderServicePlainTest {
    public static void main(String[] args) throws IOException {
        testPlaceUsesInjectedDependencies();
        testInvalidInputDoesNotCallPorts();
        testSendFailureIsVisible();
        System.out.println("PASS");
    }

    static void testPlaceUsesInjectedDependencies() throws IOException {
        List<String> calls = new ArrayList<>();
        List<Order> saved = new ArrayList<>();
        List<Order> sent = new ArrayList<>();

        OrderStore fakeStore = order -> {
            calls.add("save:" + order.id());
            saved.add(order);
        };
        ReceiptSender fakeSender = order -> {
            calls.add("send:" + order.id());
            sent.add(order);
        };
        Instant fixed = Instant.parse("2025-05-01T00:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        // No Spring context; uses the exact same constructor as runtime.
        OrderService service =
            new OrderService(fakeStore, fakeSender, clock);
        Order result = service.place("O-test", 1000);

        check(result.amountCents() == 1000, "incorrect amount");
        check(result.createdAt().equals(fixed), "incorrect timestamp");
        check(saved.size() == 1 && saved.get(0) == result,
              "order was not saved");
        check(sent.size() == 1 && sent.get(0) == result,
              "receipt was not sent");
        check(calls.equals(List.of("save:O-test", "send:O-test")),
              "incorrect call order: " + calls);
    }

    static void testInvalidInputDoesNotCallPorts() throws IOException {
        List<String> calls = new ArrayList<>();
        OrderService service = new OrderService(
            order -> calls.add("save"),
            order -> calls.add("send"),
            Clock.systemUTC());

        try {
            service.place(" ", 100);
            throw new AssertionError("expected invalid orderId");
        } catch (IllegalArgumentException expected) {
            // Blank ID blocked before any external side effect.
        }
        try {
            service.place("O-2", -1);
            throw new AssertionError("expected invalid amount");
        } catch (IllegalArgumentException expected) {
            // Negative amount blocked.
        }
        check(calls.isEmpty(), "invalid input caused a side effect");
    }

    static void testSendFailureIsVisible() {
        List<String> calls = new ArrayList<>();
        OrderStore fakeStore = order -> calls.add("save");
        ReceiptSender failingSender = order -> {
            calls.add("send");
            throw new IOException("simulated delivery failure");
        };
        OrderService service = new OrderService(
            fakeStore, failingSender, Clock.systemUTC());

        try {
            service.place("O-error", 500);
            throw new AssertionError("expected IOException");
        } catch (IOException expected) {
            check("simulated delivery failure".equals(expected.getMessage()),
                  "incorrect exception");
        }
        check(calls.equals(List.of("save", "send")),
              "unexpected failure path: " + calls);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.di.OrderServicePlainTest
```

Expected output:

```text
PASS
```

No mocking annotations, no Spring test context, no database, and no real-clock reliance for time assertions. **`OrderService`'s constructor itself** provides the natural seam for substituting dependencies.

**Important limitation:** this test proves service behavior and that fakes can be injected. It **does not prove `SpringWiring` registered all required beans**. To verify container configuration, add a separate check.

### 8.1. Test Exposes an Unresolved Business Concern

In `testSendFailureIsVisible`, `save` executes first and then `send` fails. The exception propagates; there is **no rollback** in the example. If a caller retries the whole use case, it could re-save or re-send depending on implementations. This is a **consistency, idempotency, and outbox** problem—not a difference between manual DI and containers.

Never evaluate DI approaches based on a business gap shared equally by both wiring styles. Keep business behavior fixed for a fair comparison and address production gaps explicitly.

## 9. Step E: Dedicated Smoke Test for Spring Wiring

Create **`ContainerWiringSmoke.java`**:

```java
package example.di;

import org.springframework.context.annotation.AnnotationConfigApplicationContext;

public final class ContainerWiringSmoke {
    public static void main(String[] args) {
        try (AnnotationConfigApplicationContext context =
                new AnnotationConfigApplicationContext(SpringWiring.class)) {

            OrderService first = context.getBean(OrderService.class);
            OrderService second = context.getBean(OrderService.class);
            OrderStore store = context.getBean(OrderStore.class);
            ReceiptSender sender = context.getBean(ReceiptSender.class);

            check(first == second, "expected singleton OrderService");
            check(store instanceof InMemoryOrderStore,
                  "unexpected OrderStore binding");
            check(sender instanceof ConsoleReceiptSender,
                  "unexpected ReceiptSender binding");
        }
        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.di.ContainerWiringSmoke
```

This smoke test has a very narrow purpose:

- Verify `ApplicationContext` builds cleanly from the declared configuration.
- Verify `OrderService`, `OrderStore`, and `ReceiptSender` resolve properly.
- Verify the **default singleton** behavior for the same bean within one context.

It **does not** replace business logic tests, is not a load test, and does not check databases/networks. In real applications, use JUnit and Spring's dedicated configuration test tools; avoid booting the entire context just to test a small calculation branch.

### 9.1. Why Do You Need Both Types of Tests?

| Test | When Does It Fail? | Needs Container? |
| --- | --- | --- |
| `OrderServicePlainTest` | Broken validation rules, save/send ordering, timestamp passing, or exceptions | No |
| `ContainerWiringSmoke` | Missing bean, ambiguous beans, unexpected scope/binding | Yes |
| Adapter/integration test | Real DB saves, email sending, file closing, or queries misbehave | Depends on adapter |

Introducing a container introduces a **new class of configuration risks**; wiring tests target that risk directly without forcing all unit tests onto the framework.

## 10. Requirement Change: Adding Another `ReceiptSender` Implementation

Suppose the system needs to write receipts to a file in one environment. We add `FileReceiptSender` sharing the same contract and managing a `BufferedWriter`. Both `ManualApp` and `SpringWiring` can choose the new implementation. **`OrderService` does not change.**

### 10.1. A New Adapter

```java
package example.di;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FileReceiptSender implements ReceiptSender, AutoCloseable {
    private final BufferedWriter writer;

    public FileReceiptSender(Path path) throws IOException {
        writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND);
    }

    @Override
    public void send(Order order) throws IOException {
        writer.write("RECEIPT " + order.id()
            + ": " + order.amountCents() + " cents");
        writer.newLine();
    }

    @Override
    public void close() throws IOException {
        writer.close();
    }
}
```

This is an optional extension file **`FileReceiptSender.java`** added only for the extension exercise, not required for the baseline demo. The adapter appends to the file on each run and holds a closeable resource. Do not treat `BufferedWriter` as safe for concurrent `send`/`close` calls.

### 10.2. Manual DI: Root Owns the File Sender

An alternative wiring branch inside `ManualApp`:

```java
// Alternative sketch inside main when running in "file" mode.
try (FileReceiptSender owned = new FileReceiptSender(Path.of("receipts.log"))) {
    OrderService service = new OrderService(
        new InMemoryOrderStore(), owned, Clock.systemUTC());
    service.place("O-file", 25000);
}
```

This snippet requires importing `Path` and `Clock` when added to `ManualApp`. **The root** opens and closes the resource; `OrderService` receives `ReceiptSender` only for use and never closes it itself.

### 10.3. Spring: Register Bean and Close on Context Shutdown

In `SpringWiring`, **replace** the old `receiptSender()` method with:

```java
@Bean(destroyMethod = "close")
public ReceiptSender receiptSender() throws IOException {
    return new FileReceiptSender(Path.of("receipts.log"));
}
```

This snippet uses Spring's `@Bean` and needs `IOException` and `Path` imports; it is not a standalone class. Because the bean is created/owned by the context in this example and has `close()`, Spring can invoke the destroy method on context shutdown under this configuration. `@Bean(destroyMethod = "close")` makes ownership intent explicit.

**Limitation note:** Do not register *both* console and file beans as `ReceiptSender` simultaneously without a selection rule (qualifier, primary, profile, or conditional binding). Never edit `OrderService` to select modes itself, as that breaks the DI principle being practiced.

### 10.4. When Two Senders Coexist

Manual DI:

```java
ReceiptSender console = new ConsoleReceiptSender();
ReceiptSender file = new FileReceiptSender(Path.of("receipts.log"));
// Root must select strictly one sender for OrderService
// and close the file sender if it created one.
```

In Spring, two compatible `ReceiptSender` beans make by-type injection **ambiguous**. One option is naming beans and applying a qualifier in the config method:

```java
// Selection example only when both beans exist.
@Bean
public OrderService orderService(
        OrderStore store,
        @Qualifier("consoleSender") ReceiptSender receipts,
        Clock clock) {
    return new OrderService(store, receipts, clock);
}
```

For this snippet to work, you must **register a bean named `consoleSender`** and import `org.springframework.beans.factory.annotation.Qualifier`. This is an **alternative** to the original `orderService(...)` method—do not declare two `OrderService` beans side by side. A real system might select via profiles or config properties, backed by clear rules and tests.

**Comparison point:** manual DI makes the selection explicit via local variables/references at the root; a container needs **resolution metadata** when multiple beans share a type. Neither replaces the business decision of "which channel should be active?"

## 11. Scope, Ownership, and Lifecycle: Same Questions, Two Mechanisms

### 11.1. In Manual DI

The root constructs objects, knows which instances are shared, and knows when to close them. If two services share a client, the root passes the same reference. If a per-operation resource is needed, the root or a factory issues it within the right scope.

For `AutoCloseable`, place `try-with-resources` **where ownership actually lives**. Constructor injection does not transfer closing rights: `OrderService` merely borrows the sender.

### 11.2. In Spring

Beans default to **singleton per `ApplicationContext`**. When the container manages a bean with a destroy callback, it can close it on context shutdown. Prototypes or objects created outside the context follow different contracts; **never assume every resource closes automatically** just because the project uses Spring.

| Concern | Manual DI | Spring Container |
| --- | --- | --- |
| Share one instance | Root passes the same reference | Default singleton scope per context |
| Create fresh instance per use | Root calls `new` or a factory | Appropriate scope/prototype/provider |
| Close singleton holding resource | `try-with-resources` or shutdown in root | Destroy callback, `@Bean(destroyMethod=...)`, or equivalent |
| Resource opened per operation | Caller/factory defines ownership | Ownership contract still needed outside container |
| Coordinate workers on shutdown | Root stops tasks before closing resources | Container helps lifecycle, yet app must still coordinate tasks |

### 11.3. Short-Lived Resource Inside a Long-Lived Service

Never inject an already-opened `InputStream` into a singleton `OrderService` if the stream is valid only for one request. Instead, pass data per method or inject a factory:

```java
interface InputFactory {
    // Each open returns a fresh stream; caller must close it.
    java.io.InputStream open() throws java.io.IOException;
}

final class ImportService {
    private final InputFactory factory;

    ImportService(InputFactory factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    long countBytes() throws java.io.IOException {
        try (java.io.InputStream stream = factory.open()) {
            long count = 0;
            while (stream.read() != -1) {
                count++;
            }
            return count;
        }
    }
}
```

This applies to **both manual DI and Spring**. A container cannot rescue a design that retains a reference to a closed stream. Scope and ownership belong to the **application model**, not solely framework configuration.

### 11.4. Singletons Are Not Automatically Thread-Safe

`OrderService` stores `final` references, yet if `OrderStore`, `ReceiptSender`, or an adapter holds non-thread-safe mutable state, sharing a singleton bean across concurrent requests causes races. The demo's `InMemoryOrderStore` uses `ConcurrentHashMap` for individual map calls, which does not substitute for multi-step business guarantees. `FileReceiptSender` must also be synchronized or scoped appropriately if multiple threads send concurrently.

## 12. When the Graph Grows: What Containers Help With and What They Complicate

Imagine growing from one `OrderService` into a multi-layered graph: controllers → application services → repositories → data sources; handlers → senders → HTTP clients; workers → audit → exporters.

### Potential Benefits

- Centralized/declarative configuration reduces boilerplate `new` ordering and argument passing.
- Supports resolution by type, qualifiers, names, or other metadata.
- Assists with scope management, init/destroy callbacks, and framework integrations.
- Organizes multiple configuration modules and existing variants cleanly.

### Costs to Anticipate

- Adds framework dependencies and bean registration rules.
- **Missing bean**, **ambiguous bean**, or **circular dependency** errors can surface when building the context.
- Requires understanding actual scopes: singleton, prototype, request, and container-managed vs. unmanaged resources.
- Context tests can be slower than plain-Java unit tests.
- Debugging profile/qualifier-driven bindings can be harder than tracing an explicit `new` call.

**There is no fixed break-even point** like "over 20 services you must use a container." Decide based on object graph scale, framework integration needs, binding diversity, maintainability, and team experience.

### 12.1. Do Not Turn Spring Into a Service Locator

Bad example:

```java
// Pseudocode: avoid bringing ApplicationContext into order logic.
final class BadOrderService {
    private final ApplicationContext context;

    BadOrderService(ApplicationContext context) {
        this.context = context;
    }

    void place(String id) {
        OrderStore store = context.getBean(OrderStore.class);
        // ...
    }
}
```

This snippet intentionally omits imports and methods to illustrate the anti-pattern. The service now knows a lookup mechanism instead of declaring real dependencies in its constructor. **A DI container belongs at the composition boundary**, not inside business methods querying it to get their job done.

## 13. Comparison Across Real-World Changes

| Change Requirement | Manual DI | Container |
| --- | --- | --- |
| Swap console for file at startup | Instantiate different adapter at root | Change binding or conditional bean registration |
| Add a new dependency to service | Update constructor and `new` sites | Update constructor and add/adjust bean |
| Two implementations of one interface | Root chooses instance explicitly | Requires resolution rule when multiple beans match |
| Unit test a business rule | Fakes + `new OrderService(...)` | **Still fakes + `new OrderService(...)`** |
| Verify wiring | Test root/module composition code | Boot test context and inspect bindings |
| Resource needing close | Root tracks owner and calls `close` | Container can run destroy callbacks for beans it owns |
| Create per-request resource | Factory/method with explicit lifetime | Appropriate scope or provider; ownership still required |
| Large multi-module, multi-config graph | Split root into factory/wiring modules | Container reduces repetition at the cost of configuration |

An important rule when choosing: **do not compare by counting lines in two `main` methods**. Compare the **total cost** of construction, configuration, testing, error handling, operations, and future change.

## 14. Practice Exercises with Grading Criteria

### Exercise 1 — Prove Business Logic Stays Unchanged

Run `ManualApp` and `ContainerApp`. Then open `OrderService.java` and explain why it cannot tell which composition root is running it.

**Pass criterion:** point out the three constructor dependencies, the two `place` method arguments, and the exact spot choosing adapters in each approach. Do not modify `OrderService.java` when switching startup paths.

### Exercise 2 — Swap Adapters in Both Configurations

Add `FileReceiptSender` as outlined in Section 10. Design a startup flag for file mode in the manual root and a clear conditional/qualifier binding in Spring.

**Pass criterion:** both options run without editing the business service; the file is closed by its owner and never closed prematurely while the service still uses it.

### Exercise 3 — Test a Container Configuration Error

Intentionally delete `@Bean receiptSender()` from `SpringWiring`, then run the smoke test. Predict why the context fails to construct `OrderService`.

**Pass criterion:** identify the missing `ReceiptSender` dependency, locate and restore the binding. Do not "fix" it by writing `new ConsoleReceiptSender()` inside `OrderService`.

### Exercise 4 — Create Intentional Ambiguity

Register both `ConsoleReceiptSender` and `FileReceiptSender` as two `ReceiptSender` beans without a selection rule. Observe the resolution error and fix it using bean names/qualifiers or activating only one bean at startup.

**Pass criterion:** explain why by-type resolution is insufficient; choosing is a configuration decision, not business logic.

### Exercise 5 — Change Scope and Observe Instances

With the current setup, call `context.getBean(OrderService.class)` twice and compare references. If you switch the bean to prototype scope, predict what happens on two lookups.

**Pass criterion:** distinguish singleton per **one context** from prototype creating a fresh instance per lookup. Explain how scope also affects ownership and cleanup when a bean holds resources.

### Exercise 6 — Test a Failing Fake Sender

Write a test instantiating `OrderService` with a fake store, a fake sender throwing `IOException`, and `Clock.fixed`. Verify exact call ordering and error propagation to the caller.

**Pass criterion:** test runs without Spring and reflects that saving the order occurred before the send failure; do not claim rollback occurred.

### Exercise 7 — Decide Whether a Container Is Needed Yet

Suppose a team has five use cases, one database adapter, one sender, and virtually no environment-specific bindings. Do you choose manual DI or a container? If module count grows significantly and the system already uses Spring Web/transactions, does the choice change?

**Pass criterion:** argue in terms of wiring cost, framework integration, testability, configuration, and lifecycle—not an arbitrary class-count threshold.

## 15. Self-Check Verification Procedure

A short checklist for the practice session:

| Check | Expected |
| --- | --- |
| `ManualApp` starts | Prints `RECEIPT O-101: 25000 cents` |
| `ContainerApp` starts | Prints **same order values**, timestamp may differ |
| `OrderService.java` | Zero Spring imports, no self-instantiated adapters |
| `OrderServicePlainTest` | Prints `PASS`, no context needed |
| `ContainerWiringSmoke` | Prints `PASS`, resolves intended graph |
| Remove `ReceiptSender` bean | Spring reports missing dependency when building context |
| Register two undifferentiated senders | Reports ambiguity at resolution time |
| Switch to file adapter | Owner closes at the right time, service never self-closes |

If any criterion fails, check the **right boundary** first. Logic bugs in `OrderService` are not fixed with annotations; missing-bean errors are not fixed with `new` inside business code; closed-stream errors are not fixed merely by changing scope without checking ownership.

### 15.1. Code Review Checklist

1. **Is the exact same business class used in both execution modes?**
2. **Are required dependencies explicit in the constructor?** Any hidden static singletons or service locators?
3. **Are adapters chosen in root/config?** Or is business logic reading environment variables?
4. **Are business tests container-free?** Using fakes and `Clock.fixed`?
5. **Do wiring tests focus on bindings?** Avoiding booting the context for every arithmetic check?
6. **Are scope and ownership documented?** Which beans/files/clients have `close()`, and who calls it?
7. **Do multiple implementations have explicit selection rules?**
8. **Is heavy framework config avoided while the graph is still small?**
9. **Does moving from manual to container preserve error behavior and side-effect order?**
10. **Does the architectural explanation distinguish DI from a DI container?**

## 16. Conclusion

**Manual DI and a DI container are not opposing business designs.** Both can build the **exact same object graph** and pass dependencies through the **exact same constructor**. The difference lies in who registers, resolves, instantiates, and tracks object lifecycles.

For small applications, a **plain-Java composition root** is often simpler, more transparent, and plenty capable. As graphs grow, configuration variants multiply, or deep framework integration is needed, a **Spring container** reduces repetitive wiring and helps with scopes/lifecycles. Both require designers to understand **contracts, ownership, dependency lifetimes, configuration failures, and external side effects**.

What must be preserved as a system grows is not a specific library, but the design boundary: **services use provided dependencies; the composition root or container creates and wires them**. With that boundary in place, moving from plain Java to a DI container is primarily swapping the wiring layer—not rewriting business logic and your entire unit test suite.
