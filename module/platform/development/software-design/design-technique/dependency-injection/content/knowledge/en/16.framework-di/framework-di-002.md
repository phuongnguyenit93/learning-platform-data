# Constructor Injection and Component Configuration in Spring

## 1. From Manual DI to Spring

With **Dependency Injection (DI)** in plain Java, high-level components receive dependencies via their constructor, while the **composition root** creates and wires the objects:

```java
OrderStore store = new InMemoryOrderStore();
ReceiptSender sender = new ConsoleReceiptSender();
Clock clock = Clock.systemUTC();

OrderService service = new OrderService(store, sender, clock);
```

When a system has dozens or hundreds of components, those wiring statements can become long and interdependent. **Spring** provides an *IoC container* to register, create, and resolve objects, and invoke constructors with the appropriate dependencies. However, the design principle remains unchanged: **the service declares what it needs; the startup/configuration point decides what to supply**.

This lesson belongs to the **DI in Frameworks** chapter of the **Dependency Injection** module. We continue building on **Inversion of Control (IoC)**, constructor injection, composition root, scope, and lifecycle, while preserving the ability to **test with plain Java**. The examples use Spring Boot 3.x with Java 17 or later for illustration; the ideas of constructor injection, component scanning, and `@Bean` also apply in Spring Framework without Boot. Different Spring versions and modules may have additional rules, so design principles must be distinguished from API details.

After this lesson, you will be able to:

1. Explain the difference between manual constructor injection and Spring auto-wiring beans.
2. Use `@Service`, `@Repository`, `@Configuration`, and `@Bean` according to their proper roles.
3. Identify and fix missing bean errors, multiple beans of the same type, circular dependencies, and incorrect scan scopes.
4. Choose among type-based resolution, `@Qualifier`, `@Primary`, and environment-specific configuration.
5. Determine ownership/scope and test services independently of the Spring context before testing real configuration.

## 2. Spring Beans and Injected Dependencies

A **bean** is an object managed by the Spring IoC container inside an `ApplicationContext`. A bean can be registered via:

- **Component scanning:** Spring locates classes annotated with `@Component` or specialized annotations such as `@Service`, `@Repository`, and `@Controller` within the scanned scope.
- **Java configuration:** `@Bean` methods construct and return the object to register, typically placed in a `@Configuration` class.
- **Other registration mechanisms:** configuration imports, library/framework mechanisms, or programmatic registration. This lesson focuses on the first two options.

A bean is not synonymous with a global singleton. By default, regular beans in Spring have **singleton scope per container**, though other scopes such as prototype or request (in web environments) can be used. Nor does a bean have to be an interface; Spring can manage concrete classes and existing objects from third-party libraries.

### 2.1. Constructor injection is still ordinary Java

```java
@Service
public class OrderService {
    private final OrderStore store;
    private final ReceiptSender sender;

    public OrderService(OrderStore store, ReceiptSender sender) {
        this.store = java.util.Objects.requireNonNull(store, "store");
        this.sender = java.util.Objects.requireNonNull(sender, "sender");
    }
}
```

The core point is that **the constructor publicly declares required dependencies**. When Spring creates the `OrderService` bean, the container looks up beans compatible with `OrderStore` and `ReceiptSender` and invokes the constructor.

In modern Spring, if a bean has only **one constructor**, **`@Autowired` is normally not needed on that constructor**. You may write `@Autowired` to express intent, but it is optional. When there are multiple constructors, constructor selection rules are more complex; read the Spring contract and specify which constructor to use if needed. Do not create ambiguous overloads just for tests.

### 2.2. Avoid field injection for required dependencies

```java
// Not preferred for required dependencies:
@Service
class BadOrderService {
    @Autowired
    private OrderStore store;
}
```

In the example above, the empty constructor allows creating `new BadOrderService()` even though `store` has not been assigned. Plain-Java unit tests have to start a container, use reflection, or add setters to populate the field. With constructor injection, the object receives all dependencies upon creation, can use `final` fields, and can be tested with fakes without Spring.

**Distinction:** `@Autowired` is Spring's mechanism for requesting injection; **constructor injection** is a way of designing dependency boundaries. An annotation does not replace the duty of designing a sound constructor.

## 3. Complete Example: `@Service`, `@Repository`, `@Configuration`, and `@Bean`

Let us build a single-run application: create an order, save it to an in-memory store, and send a confirmation line. `OrderService` knows only the business contracts; Spring is responsible for wiring:

```mermaid
flowchart TD
    Boot["SpringApplication.run"]
    Context["Spring ApplicationContext"]
    Store["InMemoryOrderStore<br/>@Repository"]
    Config["InfrastructureConfig<br/>@Configuration"]
    Sender["ConsoleReceiptSender<br/>@Bean ReceiptSender"]
    Clock["Clock.systemUTC()<br/>@Bean Clock"]
    Service["OrderService<br/>@Service"]
    Runner["CommandLineRunner<br/>@Bean"]

    Boot --> Context
    Context --> Store
    Context --> Config
    Config --> Sender
    Config --> Clock
    Context -->|"constructor injection"| Service
    Service -.->|"OrderStore"| Store
    Service -.->|"ReceiptSender"| Sender
    Service -.->|"Clock"| Clock
    Context --> Runner
    Runner -->|"place(orderId)"| Service
```

Create a Spring Boot project with `spring-boot-starter` (and optionally `spring-boot-starter-test` for writing JUnit tests), using Java 17 or later. The code snippets below reside in the same package `example.di` under `src/main/java/example/di/`. If organized into another package, update the `package` declarations consistently and ensure they fall within the component-scanning scope.

### 3.1. Model and contracts

**`Order.java`**

```java
package example.di;

import java.time.Instant;

public record Order(String id, Instant createdAt) {}
```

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

public interface ReceiptSender {
    void sendReceipt(String orderId);
}
```

These two interfaces are the contracts required by the business logic. `OrderStore` says nothing about a database, and `ReceiptSender` requires no specific delivery protocol.

### 3.2. Adapters and infrastructure beans

**`InMemoryOrderStore.java`**

```java
package example.di;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Repository;

@Repository
public final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Order> orders = new ConcurrentHashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }
}
```

`@Repository` is a specialized annotation of `@Component`, indicating a data-access role and allowing component scanning to recognize the bean. The example stores data only in memory and is **not a production database repository**. `ConcurrentHashMap` supports concurrent access on the map, but does not automatically provide atomicity for multi-step business workflows.

**`ConsoleReceiptSender.java`**

```java
package example.di;

public final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void sendReceipt(String orderId) {
        System.out.println("Receipt for " + orderId);
    }
}
```

This class is **not** annotated with `@Component`. We intentionally instantiate it through a `@Bean` method in configuration. This demonstrates how to register an object via Java configuration, which also works for library classes we cannot edit to add annotations.

**`InfrastructureConfig.java`**

```java
package example.di;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InfrastructureConfig {
    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }

    @Bean
    public ReceiptSender receiptSender() {
        return new ConsoleReceiptSender();
    }
}
```

`@Configuration` marks a configuration class containing bean definitions. `@Bean` registers the method's return value as a bean in the context; by default, the bean name is the method name (`clock`, `receiptSender`), unless another name is specified. Spring knows how to supply these two objects to constructors requesting `Clock` and `ReceiptSender`.

Important: **do not simultaneously mark `ConsoleReceiptSender` with `@Component` and also register another bean for it via `@Bean` unless you intentionally want multiple `ReceiptSender` beans**. Doing so easily creates multiple candidates of the same type and resolution errors.

### 3.3. Service using constructor injection

**`OrderService.java`**

```java
package example.di;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import org.springframework.stereotype.Service;

@Service
public final class OrderService {
    private final OrderStore store;
    private final ReceiptSender receiptSender;
    private final Clock clock;

    public OrderService(
            OrderStore store,
            ReceiptSender receiptSender,
            Clock clock) {
        this.store = Objects.requireNonNull(store, "store");
        this.receiptSender = Objects.requireNonNull(
            receiptSender, "receiptSender");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public Order place(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }

        Order order = new Order(orderId, Instant.now(clock));
        store.save(order);
        receiptSender.sendReceipt(order.id());
        return order;
    }
}
```

`@Service` helps Spring register `OrderService` via component scanning, yet **the service does not import `ApplicationContext` and does not call `getBean()`**. Business code can operate with objects created via `new` in tests. The constructor does not call `new InMemoryOrderStore()`, does not read configuration, and does not send a receipt simply upon construction.

### 3.4. Spring Boot entry point

**`DiApplication.java`**

```java
package example.di;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class DiApplication {
    public static void main(String[] args) {
        SpringApplication.run(DiApplication.class, args);
    }

    @Bean
    public CommandLineRunner demo(OrderService orders) {
        return args -> {
            Order order = orders.place("O-101");
            System.out.println("Created: " + order.createdAt());
        };
    }
}
```

`@SpringBootApplication` combines application configuration, auto-configuration, and component scanning. In the example, `DiApplication` is placed in the same package as the other classes, so they fall within the default scan scope. `CommandLineRunner` is a demo runner executed after Spring creates the context; the `demo(OrderService)` method itself also receives a bean parameter supplied by the container.

The application runs in the following conceptual order:

1. Spring initializes `ApplicationContext` and collects bean definitions from scanning and `@Bean` methods.
2. The container determines that `OrderService` needs `OrderStore`, `ReceiptSender`, and `Clock`.
3. Spring creates or retrieves the three suitable dependencies according to scope, then calls the `OrderService` constructor.
4. `CommandLineRunner` receives the constructed `OrderService` and calls `place("O-101")`.
5. Business logic saves the `Order` and calls `sendReceipt` on the injected dependency.

With a properly created Spring Boot Maven project, learners can run it from the project directory using `./mvnw spring-boot:run` on Linux/macOS or `.\mvnw.cmd spring-boot:run` on Windows PowerShell. Output includes `Receipt for O-101` and the order creation timestamp. The example uses the real clock, so the timestamp varies across runs.

**Note:** `CommandLineRunner` here intentionally creates a sample order on every startup. In a real service, the entry point is typically a controller, message consumer, or scheduler; do not leave a runner with business side effects in place if it was only meant for demonstration.

## 4. Component Scanning vs. `@Bean` Configuration: When to Choose Which?

Both approaches create **Spring beans**, but they differ in where instantiation rules are expressed.

| Criterion | Component scanning | `@Configuration` + `@Bean` |
| --- | --- | --- |
| How declared | Annotate classes with `@Component`, `@Service`, `@Repository`, etc. | Methods returning an object, annotated with `@Bean` |
| Best suited for | Application-owned classes that are stable managed components | Third-party classes, items needing config parameters or special creation/selection logic |
| Constructor | Spring calls the constructor when creating the bean | `@Bean` methods usually call `new` themselves and can accept other beans as parameters |
| Common pitfalls | Package outside scan scope, accidentally scanning extra implementations | Duplicate registration, multiple methods producing the same interface without distinction |
| Where config decisions live | Annotations on the class and conditions if any | Explicit creation rules inside the configuration class |

There is no rule saying "everything must be annotated with `@Component`". `java.time.Clock` is a JDK class, so we create it via `@Bean`; `OrderService` is an application-owned business class, so `@Service` is a natural fit.

### 4.1. `@Bean` can also accept dependencies as parameters

If you prefer not to mark `OrderService` with `@Service`, you can **replace** its registration with:

```java
@Configuration
class ServiceConfig {
    @Bean
    OrderService orderService(
            OrderStore store,
            ReceiptSender sender,
            Clock clock) {
        return new OrderService(store, sender, clock);
    }
}
```

Spring injects `@Bean` method parameters as well. **This is an alternative to `@Service` in the main example**, not code to add simultaneously: registering both can create two `OrderService` beans and cause ambiguity when a consumer requests a single instance.

With this Java configuration, the business class can remain unaware of Spring. Choosing between annotations and separated configuration depends on the desired level of framework independence and the project's architectural conventions.

### 4.2. Component scanning scope

`@SpringBootApplication` typically scans the package containing the application class and its subpackages. For example, if `DiApplication` is placed in `example.di.app` while `OrderService` is in `example.di.service`, they are in separate branches and the service may not be scanned. Place the bootstrap class in a common parent package or configure the scan scope explicitly when needed.

Do not indiscriminately broaden scanning across all libraries: overly wide scanning can register unintended components and produce multiple beans of the same type.

## 5. When Multiple Implementations Exist: `@Qualifier` and `@Primary`

The main example had only one `ReceiptSender`. Suppose we need two ways to send receipts, such as email and SMS:

```java
interface ReceiptSender {
    void sendReceipt(String orderId);
}

final class EmailReceiptSender implements ReceiptSender {
    public void sendReceipt(String orderId) {
        System.out.println("Email receipt: " + orderId);
    }
}

final class SmsReceiptSender implements ReceiptSender {
    public void sendReceipt(String orderId) {
        System.out.println("SMS receipt: " + orderId);
    }
}
```

**This is an alternative** to `ReceiptSender`/`ConsoleReceiptSender` in section 3. If both beans of the same interface are registered:

```java
@Configuration
class ReceiptConfig {
    @Bean("emailReceipt")
    ReceiptSender emailReceipt() {
        return new EmailReceiptSender();
    }

    @Bean("smsReceipt")
    ReceiptSender smsReceipt() {
        return new SmsReceiptSender();
    }
}
```

a constructor that accepts only `ReceiptSender` will not express the desired choice. When two matching candidates exist without another resolution rule, Spring reports a multiple-bean error (commonly seen as `NoUniqueBeanDefinitionException` or a wrapping bean-creation failure).

We can request an explicit role at the **injection point**:

```java
import org.springframework.beans.factory.annotation.Qualifier;

public OrderService(
        OrderStore store,
        @Qualifier("emailReceipt") ReceiptSender receiptSender,
        Clock clock) {
    this.store = Objects.requireNonNull(store);
    this.receiptSender = Objects.requireNonNull(receiptSender);
    this.clock = Objects.requireNonNull(clock);
}
```

`@Qualifier("emailReceipt")` helps Spring narrow down the candidates. Another approach is marking one bean as `@Primary` to act as the general preferred choice:

```java
@Bean
@Primary
ReceiptSender defaultReceiptSender() {
    return new EmailReceiptSender();
}
```

The `@Primary` snippet illustrates a **default** choice; do not add it alongside other registrations without considering the total bean count and intent. A qualifier with business meaning is often better when different consumers need different delivery channels. Spring also has additional resolution rules such as parameter names and registration metadata, but you should not rely on accidental variable-name matching to hide an important choice.

## 6. Configuring Components by Startup Environment

Spring Boot allows reading configuration from `application.properties`/`application.yml`, environment variables, and other configuration sources. **Configuration that selects implementations** should generally live in the wiring area rather than scattering `System.getenv()` calls inside services.

### 6.1. Selecting by profile

Example of two configurations producing two alternative implementations:

```java
@Configuration
class ReceiptProfiles {
    @Bean
    @Profile("local")
    ReceiptSender localReceiptSender() {
        return new ConsoleReceiptSender();
    }

    @Bean
    @Profile("production")
    ReceiptSender productionReceiptSender() {
        return new EmailReceiptSender();
    }
}
```

This example **replaces** the `receiptSender()` bean in `InfrastructureConfig` from section 3; do not register it on top of an existing bean. If only the `local` profile is active, Spring has one `ReceiptSender` under that configuration. If **no profile** matches, the bean may be missing. If **both** are active, multiple candidates of the same type may appear. Profile activation rules must be clearly defined and verified at startup.

With Spring Boot, profiles can be enabled via `spring.profiles.active=local` in configuration or the command-line option `--spring.profiles.active=local`. Default values and configuration loading also depend on the deployment environment.

### 6.2. Selecting by configuration property

When the requirement is "choose the channel via a property," Spring Boot provides `@ConditionalOnProperty`:

```java
@Configuration
class ReceiptSelectionConfig {
    @Bean
    @ConditionalOnProperty(
        prefix = "app.receipt",
        name = "mode",
        havingValue = "console")
    ReceiptSender consoleReceiptSender() {
        return new ConsoleReceiptSender();
    }

    @Bean
    @ConditionalOnProperty(
        prefix = "app.receipt",
        name = "mode",
        havingValue = "email")
    ReceiptSender emailReceiptSender() {
        return new EmailReceiptSender();
    }
}
```

With `application.yml`:

```yaml
app:
  receipt:
    mode: console
```

This snippet is also **an alternative configuration option** for illustration, not stacked on top of other `ReceiptSender` beans. `@ConditionalOnProperty` belongs to Spring Boot, not core Spring Framework annotations. If the mode value is invalid or missing without a suitable fallback, configuration will not produce a `ReceiptSender` bean and the service's required dependency will cause context initialization to fail. That **fail-fast** behavior is often better than silently choosing a different channel.

Multiple related configuration values should be mapped into a strongly typed configuration object (for example using `@ConfigurationProperties`) and validated at the configuration boundary. Each time a business service runs, it should not re-read environment variables to choose an adapter itself.

## 7. Scope and Lifecycle: Creating the Right Bean Is Not Enough

### 7.1. Singleton, prototype, and request beans

In Spring, **singleton** is usually the default scope: each bean definition has one shared instance within its corresponding `ApplicationContext`. Do not equate this with *a single instance across the entire JVM*.

| Scope | General meaning | What to watch out for |
| --- | --- | --- |
| Singleton | The same instance is shared across requests within the context | Must ensure safety when multiple consumers/threads use it concurrently |
| Prototype | Container creates a new instance each time the bean is requested | Container does not automatically track full destruction steps for a prototype after handing it out |
| Request (web environment) | Instance bound to a single HTTP request | Do not retain an expired request dependency directly inside a long-lived singleton |
| Session (web environment) | Instance bound to an HTTP session | Requires managing state and resources per session |

If a singleton `OrderService` injects a prototype `Helper` **directly in its constructor**, it normally receives **one instance when the singleton is constructed**, rather than automatically receiving a new `Helper` on every call. When per-operation creation is genuinely needed, consider a factory or `ObjectProvider<Helper>` with clear boundaries; do not call the container arbitrarily from every business branch to fetch beans.

### 7.2. Who owns resources with `close()`?

A service that only uses a dependency's business API typically **borrows** a container-owned bean. For example:

```java
interface AuditLog {
    void record(String text);
}

final class FileAuditLog implements AuditLog, AutoCloseable {
    // Implementation opens/writes/closes file; details omitted
    public void record(String text) { /* write to file */ }
    public void close() { /* close file */ }
}

@Configuration
class AuditConfig {
    @Bean(destroyMethod = "close")
    FileAuditLog auditLog() {
        return new FileAuditLog();
    }
}
```

In this **sketch** example, Spring manages the lifecycle of the `FileAuditLog` singleton and knows to call `close()` during normal context shutdown. Consumers inject `AuditLog` to call `record`; they do not close the shared bean themselves. `@Bean(destroyMethod = "close")` explicitly declares the lifecycle hook. Even in cases where Spring can infer a `close`/`shutdown` method, you should understand and control the actual destruction contract.

For prototype beans, Spring normally only creates, configures, and hands out the instance; cleanup after the bean is handed to the consumer requires separate design. For factories that open resources outside context management, the container also does not automatically know to close them.

### 7.3. Shutdown ordering and concurrency

If `OrderService` or workers are processing asynchronously when the context begins closing, work must be coordinated to stop before closing infrastructure beans. A Java reference may still exist after `close()` yet no longer be valid for use. The container has lifecycle callbacks, but the application must still define operational boundaries, shutdown order, and sharing rules for each resource.

**Singleton does not mean thread-safe.** A `HashMap` or `BufferedWriter` inside a singleton bean does not become safe merely because of an annotation. State, synchronization, or scope limits must be designed for concurrent load.

## 8. Test with Plain Java First, Check Wiring Afterward

### 8.1. Unit tests without a Spring context

Thanks to constructor injection, tests can directly instantiate `OrderService` with fakes. No `@SpringBootTest`, component scanning, database, or mocking annotations are needed:

**`OrderServicePlainTest.java`** (placed in the same package `example.di`):

```java
package example.di;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

public final class OrderServicePlainTest {
    public static void main(String[] args) {
        List<Order> saved = new ArrayList<>();
        List<String> receipts = new ArrayList<>();

        OrderStore fakeStore = order -> saved.add(order);
        ReceiptSender fakeSender = orderId -> receipts.add(orderId);
        Instant fixed = Instant.parse("2025-01-01T00:00:00Z");
        Clock fixedClock = Clock.fixed(fixed, ZoneOffset.UTC);

        // The same constructor Spring will call in the application.
        OrderService service =
            new OrderService(fakeStore, fakeSender, fixedClock);
        Order result = service.place("O-test");

        check(saved.equals(List.of(result)), "order was not saved");
        check(result.createdAt().equals(fixed), "incorrect time");
        check(receipts.equals(List.of("O-test")), "receipt missing");

        try {
            service.place(" ");
            throw new AssertionError("expected invalid order ID");
        } catch (IllegalArgumentException expected) {
            // Invalid input must be rejected before calling dependencies.
        }
        check(saved.size() == 1, "invalid order was saved");
        check(receipts.size() == 1, "invalid order sent receipt");
        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

This is a **plain-Java unit test of the service's wiring and behavior**. Although `OrderService` has the `@Service` annotation in source and needs Spring on the compile classpath, the test does not start a Spring container. JUnit can be used to run assertions automatically in the build; the principle of constructing with fakes via the constructor stays the same.

### 8.2. When is a Spring context test needed?

The unit test above **does not prove that Spring scanned and registered the right beans**. Therefore, a separate configuration/wiring test should exist, especially when using multiple qualifiers, profiles, or conditional beans:

```java
package example.di;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
class WiringTest {
    @Autowired
    OrderService orderService;

    @Test
    void contextProvidesOrderService() {
        assertNotNull(orderService);
    }
}
```

This example requires `spring-boot-starter-test` and the corresponding JUnit runner. `@SpringBootTest` starts the Spring Boot context and verifies graph creation. Because the demo contains a `CommandLineRunner`, that runner **may also execute when starting the test context**, producing print/log side effects or sample processing. In real projects, separate demo behavior from production/test startup or use a specific test configuration. Context tests are more expensive than plain unit tests, so use them only to verify wiring points that truly require it.

### 8.3. Layered testing strategy

| Part to verify | Appropriate test approach |
| --- | --- |
| Service business rules | Construct the service via constructor with fakes/`Clock.fixed` |
| Single adapter implementation | Dedicated unit/integration test for the adapter |
| Whether beans/qualifiers/profiles form a valid graph | Spring context test or configuration test |
| Real DB, API, file, or messaging connections | Integration test with explicit resources and cleanup |
| Scope/shutdown of resource-holding beans | Lifecycle test when ownership is an important part of the contract |

Keeping unit tests fast and independent helps catch logic bugs early. Context tests provide evidence about container configuration, but do not replace tests of business cases.

## 9. Diagnosing Common Spring Wiring Errors

| Symptom | Common cause | What to check |
| --- | --- | --- |
| Missing `OrderStore` bean | No `@Repository`/`@Bean`, outside scan scope, or excluded by profile/condition | Check bootstrap class package and bean definitions |
| Multiple `ReceiptSender` beans | Both scanning and `@Bean` registered, or multiple implementations exist | Identify roles; use `@Qualifier`, `@Primary`, or limit registration |
| `@Autowired` field is null when using `new` | Object created outside Spring, so container did not inject it | Use constructor injection and create via root/container at the right place |
| Config value changed but behavior didn't | Bean was created at startup without reload mechanism | Check effective configuration at context creation; restart/rebuild intentionally |
| Constructor circular dependency | `A` needs `B`, `B` needs `A` | Review responsibility boundaries; break the circular dependency |
| Bean exists but has wrong scope | Singleton holds request/prototype bean unexpectedly | Identify lifetime, consider an appropriate provider/factory/proxy |
| Service calls `getBean()` in every method | Service locator hides dependencies | Inject an abstraction or router/factory |
| Shared bean closed while consumer still runs | Unclear ownership/shutdown responsibility | Let owner/container close after consumers stop |
| Hard to instantiate service in plain tests without Spring | Field injection or container-dependent initialization logic | Use constructor injection with explicit dependencies |
| Annotation present but class not registered | Spring scans only a specific scope or imports are incomplete | Check root package, component scan, and bean conditions |

### 9.1. Missing and ambiguous errors should be caught early

Do not "fix" a missing bean by letting the service instantiate a concrete adapter with `new` itself. That makes the test appear to pass while breaking DI separation. Similarly, if two adapters share an interface, avoid picking by accidentally matching a field name to a bean name; express the selection in configuration or a meaningful qualifier.

### 9.2. Do not inject the container into every service

`ApplicationContext.getBean(...)` has its place in administrative utilities, bootstrap code, or specific dynamic boundaries. However, using it widely in business logic creates a **service locator**: the real dependency list disappears from the constructor, logic becomes directly coupled to Spring, and plain-Java testing becomes difficult. Prefer injecting an interface or a factory/router designed for runtime selection.

## 10. Returning from Spring to DI and IoC Principles

A useful question when reading Spring annotations is: "If we removed the container, could we wire the graph in plain Java?"

For the example in section 3, the answer is yes:

```java
OrderStore store = new InMemoryOrderStore();
ReceiptSender sender = new ConsoleReceiptSender();
Clock clock = Clock.systemUTC();
OrderService service = new OrderService(store, sender, clock);
service.place("O-101");
```

Spring performs the runtime equivalent of registration, selection, creation, and injection, while managing certain lifecycles by bean scope. **IoC does not mean business objects are tied to container APIs**; on the contrary, services should keep receiving collaborators via constructors and focus on using them.

Differences among the three designs:

| Approach | Where dependencies are decided | Consequence |
| --- | --- | --- |
| Service `new`s adapters itself | Inside the service | Coupled to infrastructure details, hard to swap in tests |
| Manual DI | Plain-Java composition root | Explicit, suitable for small systems or learning |
| Spring constructor injection | Spring configuration and `ApplicationContext` | Automatic graph assembly with rich configuration and scoping mechanisms |

**A DI container does not eliminate architectural decisions.** You still have to answer: which beans are registered, which candidate is selected, can an instance be shared, who manages resources with `close()`, and which tests prove the business contract?

## 11. Practice Exercises

**Exercise 1 — Fixing field injection.** A `PaymentService` has a field `@Autowired PaymentGateway gateway` and an empty constructor. Replace it with constructor injection using a `final` field. Write a test that supplies a fake gateway via `new PaymentService(fake)` without starting Spring.

*Hint:* the constructor only accepts required dependencies; a single constructor in modern Spring normally does not need `@Autowired`.

**Exercise 2 — Choosing registration mechanisms.** A system has a project-owned `PricingService`, `Clock` from the JDK, and a `ThirdPartyClient` requiring an endpoint and token. Should each be registered with `@Component` or `@Bean`?

*Hint:* `PricingService` can be `@Service`; `Clock` and the third-party client are typically created in a `@Configuration` class via bean factory methods. Keep configuration and secrets at the infrastructure boundary, not inside pricing logic.

**Exercise 3 — Two beans with the same interface.** `NotificationService` needs a transactional sender, while `CampaignService` needs a marketing sender. Both implement `MessageSender`. Propose meaningful qualifiers and a context initialization test to verify the selection.

*Hint:* avoid infrastructure names like `smtpV1`/`smtpV2` if the business role is what should remain stable. Pick clear qualifiers, then test the wiring.

**Exercise 4 — Wrong profile.** Configuration registers `ReceiptSender` for profiles `local` and `production`, but when running tests neither profile is active. What happens? What if both profiles are active?

*Hint:* a missing bean can occur in the first case and multiple beans in the second; the specific configuration and container selection rules determine the final error.

**Exercise 5 — Scope.** A singleton bean directly injects a request-scoped `RequestContext`. Explain why the design needs review, and when to use a provider/proxy or pass data via method parameters.

*Hint:* request lifetime is shorter than singleton lifetime; do not directly use an out-of-scope reference in long-lived work.

**Exercise 6 — Reading startup code.** A project has `@SpringBootApplication` in package `app.api`, while repositories are in `app.persistence`. The container reports the repository cannot be found. Propose package organization or scanning configuration so the bean is discovered.

*Hint:* place the main class in the parent package `app` to scan both branches, or configure controlled explicit scanning.

## 12. Checklist for Constructor Injection in Spring

1. **Are all required dependencies present in the constructor?** Is field injection or a service locator hiding true needs?
2. **Are beans registered properly?** Are classes scanned or created via `@Bean` while avoiding duplicate registration?
3. **Can Spring resolve every parameter?** No missing beans, no multiple ambiguous candidates?
4. **When multiple implementations exist, is selection clearly expressed?** Do qualifiers, primary, profiles, or property conditions accurately reflect business intent?
5. **Is configuration kept at the boundary?** Does the service avoid reading environment variables or selecting adapters itself?
6. **Are scopes appropriate?** Does any singleton hold short-lived dependencies or unsafe mutable state?
7. **Is ownership of resource-holding beans clear?** Do consumers avoid closing container-owned resources themselves?
8. **Can unit tests run in plain Java?** Are fakes, a fixed clock, and the same constructor as the application used?
9. **Are critical wiring tests in place?** Are profiles/conditions/qualifiers verified by necessary context tests?

## 13. Summary

**Constructor injection in Spring still rests on a simple Java contract:** a class receives the collaborators it needs via its constructor. `@Service`/`@Repository` help component scanning discover classes; `@Configuration` and `@Bean` declare objects to be built via configuration code. The Spring container resolves dependencies and invokes constructors, performing the assembly that a plain-Java composition root would do manually.

Let business logic depend on meaningful abstractions, use Spring configuration to select implementations and manage bean scopes, and keep constructors clear enough to **test with fakes without starting a context**. Applied properly, Spring supports IoC and manages larger graphs without losing the goal of DI: **separating the use of dependencies from object creation, configuration, and assembly**.
