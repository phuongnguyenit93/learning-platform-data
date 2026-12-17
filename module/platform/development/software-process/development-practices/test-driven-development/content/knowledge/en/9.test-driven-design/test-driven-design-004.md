# Reducing Coupling and Injecting Collaborators from Outside

In Test-Driven Development (TDD), a component is easy to test when you can control the conditions affecting its behavior. If a service creates database connections itself, calls real APIs, reads the system clock, or accesses a global singleton inside its methods, tests often have to set up heavy resources and struggle to reproduce results. You can reduce coupling by passing collaborating components from outside across an explicit boundary.

This technique is commonly called **Dependency Injection (DI)**—injecting or passing dependencies. The component receives the objects it needs rather than finding or constructing them itself. As a result, business code focuses on its decisions; the outer application layer handles wiring real implementations; tests can pass stubs, fakes, or mocks suited to the scenario.

The goal is not to eliminate all dependencies or create an interface for every class. The goal is to make clear which collaborators influence behavior, place boundaries where there is a reason to substitute or control them, and keep object initialization easy to understand.

## Learning Objectives

After this lesson, you will be able to:

- Identify dependencies that make a component hard to test or hard to change.
- Distinguish business dependencies, infrastructure dependencies, and ordinary input data.
- Pass collaborators from outside using constructor injection.
- Use interfaces or abstractions at appropriate boundaries to separate business logic from I/O.
- Write JUnit tests with fakes and stubs in place of external services.
- Centralize creating and wiring real implementations at the composition root.
- Avoid DI patterns that hide structure, create unnecessary abstractions, or couple tests to internal details.

## 1. What Is a Dependency?

Component A depends on B when A needs B to do its work. For example, a checkout service may need an order repository to persist state, a payment gateway to collect funds, and a clock to determine the transaction timestamp. A dependency can be:

- Another domain object or service.
- A repository or data access object accessing data.
- A client communicating over HTTP, a message broker, or an external system.
- A source of time, random numbers, or a file system.
- Configuration or a policy influencing business decisions.

Not every parameter is a dependency in the sense of needing injection. `orderId` or `amount` is typically per-call data. `PaymentGateway` is a collaborator with its own lifecycle and behavior, used by the service across multiple calls. This distinction keeps constructors from turning into lists of every possible input value.

### Direct dependencies and hidden dependencies

Direct dependencies appear in constructor or method parameters. A reader can look at the class signature to see what the class requires.

Hidden dependencies are obtained internally or from global state, for example:

- Calling `new JdbcOrderRepository()` directly inside a business service.
- Calling `DriverManager.getConnection(...)` in every operation.
- Reading `Instant.now()` directly when deciding whether a transaction has expired.
- Accessing `ApplicationContext`, a service locator, or a static singleton to look up a service.
- Reading environment variables or configuration files directly from many classes.

Hidden dependencies make a component hard to understand and hard to control. A method looks as if it only takes one input, yet in reality it also requires a network, database, configuration, and system time. Tests must find ways to replace those resources or accept real side effects.

## 2. Why Does Reducing Coupling Help TDD?

TDD needs fast, repeatable feedback. If a test for a business rule has to start multiple real services, run time increases and environment errors can obscure logic errors. If every run sends emails or creates real transactions, tests can cause unwanted effects.

Passing collaborators from outside provides the following benefits:

| Benefit | Significance in development and testing |
|---|---|
| Behavior isolation | Tests can replace a real payment gateway with a stub or fake |
| Condition control | Tests decide whether a dependency returns approved, declined, or error |
| Fast feedback | Logic tests do not need to start a real network or database |
| Repeatability | Data, time, and dependency outcomes can be fixed |
| Clear responsibilities | Business class coordinates rules; adapters handle technical communication |
| Replaceability | Providers or infrastructure implementations can change with minimal impact on business logic |

Dependency injection does not automatically make tests good. Tests still need assertions on observable behavior, and adapter implementations still need integration tests against real systems. DI provides controllability; the test author must use that capability purposefully.

## 3. Identifying Boundaries to Separate

Do not start by creating an interface for every class. Look for places where business logic touches an external factor or a replaceable policy.

For example, in checkout:

| Component | Responsibility | Should it be replaced in logic tests? |
|---|---|---|
| `CheckoutService` | Orchestrates payment rules and updates the order | This is the component under test |
| `PaymentGateway` | Sends charge requests and receives results | Yes, because it is an external boundary |
| `OrderRepository` | Persists order state | Yes, to test logic without a database |
| `Order` | Represents order state and data | Usually use the real object since it is a simple domain model |
| `amountInCents` | Amount for this checkout call | No injection needed; this is input data |

A good boundary usually has a small, stable contract describing the result the caller needs. For example, the checkout service only needs to know whether the gateway approves or declines the charge; it does not need to know whether the gateway uses HTTP, a vendor SDK, or which protocol.

### Dependency direction

Business logic should depend on contracts that are meaningful to it. Infrastructure components implement those contracts. This organization is often called Dependency Inversion: technical details are structured to conform to the application's policies, rather than letting business rules depend directly on external libraries or systems.

```mermaid
flowchart TB
    App[Composition root / application config]
    Service[CheckoutService - business logic]
    PaymentPort[PaymentGateway - contract]
    RepoPort[OrderRepository - contract]
    PaymentAdapter[HttpPaymentGateway - adapter]
    RepoAdapter[JdbcOrderRepository - adapter]
    App --> Service
    App --> PaymentAdapter
    App --> RepoAdapter
    Service --> PaymentPort
    Service --> RepoPort
    PaymentAdapter -. implements .-> PaymentPort
    RepoAdapter -. implements .-> RepoPort
```

The diagram shows two distinct roles: the service calls the contracts it needs; the composition root creates concrete implementations and passes them into the service. Adapters know communication details, while the service does not need to know how connections are created.

## 4. Example: From Internally Created Dependencies to Constructor Injection

Suppose checkout needs to collect payment and mark the order paid when the payment gateway approves.

### Hard-to-test implementation

```java
public class CheckoutService {
    public boolean checkout(String orderId, long amountInCents) {
        PaymentGateway gateway = new HttpPaymentGateway();
        OrderRepository repository = new JdbcOrderRepository();

        PaymentResult result = gateway.charge(orderId, amountInCents);
        if (result == PaymentResult.APPROVED) {
            repository.markPaid(orderId);
            return true;
        }

        return false;
    }
}
```

This class creates two concrete dependencies itself. When a test calls `checkout`, it may open real network and database connections. There is no clear way to supply a simulated payment result or verify state persistence without touching infrastructure.

The problem is that the service both executes checkout rules and decides how to construct technical components. Move object creation responsibility outside.

### Declaring contracts for collaborators

```java
public interface PaymentGateway {
    PaymentResult charge(String orderId, long amountInCents);
}

public interface OrderRepository {
    void markPaid(String orderId);
}

public enum PaymentResult {
    APPROVED,
    DECLINED
}
```

These interfaces express what the service needs to know. They do not expose HTTP or SQL details. In a project, these types can live in the application or domain package depending on architecture.

### Passing dependencies via constructor

```java
import java.util.Objects;

public class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    public CheckoutService(
            PaymentGateway paymentGateway,
            OrderRepository orderRepository) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.orderRepository = Objects.requireNonNull(orderRepository);
    }

    public boolean checkout(String orderId, long amountInCents) {
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        PaymentResult result = paymentGateway.charge(orderId, amountInCents);
        if (result != PaymentResult.APPROVED) {
            return false;
        }

        orderRepository.markPaid(orderId);
        return true;
    }
}
```

`CheckoutService` no longer creates adapters itself. Both collaborators are supplied when creating the service and stored in `final` fields, because they are mandatory dependencies throughout the object's lifecycle. The constructor also rejects `null` values so configuration errors are caught immediately upon initialization.

Behaviors tested here include:

- Invalid amounts are rejected before calling the gateway.
- When the gateway approves, the service marks the order paid and returns `true`.
- When the gateway declines, the service returns `false` and does not mark the order paid.

These are the rules of the example. A real system may need to handle timeouts, indeterminate payment states, idempotency keys, or repository save failures after charging. Those behaviors should be clarified and tested separately under the real contract.

## 5. Writing Tests with Fakes and Stubs

When a service receives dependencies from outside, tests can provide small implementations to control outcomes and record effects.

### Fake gateway and fake repository

```java
import java.util.ArrayList;
import java.util.List;

final class FakePaymentGateway implements PaymentGateway {
    private final PaymentResult nextResult;
    private String chargedOrderId;
    private long chargedAmount;

    FakePaymentGateway(PaymentResult nextResult) {
        this.nextResult = nextResult;
    }

    @Override
    public PaymentResult charge(String orderId, long amountInCents) {
        this.chargedOrderId = orderId;
        this.chargedAmount = amountInCents;
        return nextResult;
    }

    String chargedOrderId() {
        return chargedOrderId;
    }

    long chargedAmount() {
        return chargedAmount;
    }
}

final class FakeOrderRepository implements OrderRepository {
    private final List<String> paidOrderIds = new ArrayList<>();

    @Override
    public void markPaid(String orderId) {
        paidOrderIds.add(orderId);
    }

    List<String> paidOrderIds() {
        return List.copyOf(paidOrderIds);
    }
}
```

The fake gateway acts as a simple controllable version. It returns the configured result and records charge details. The fake repository stores paid order IDs in memory. Because each test creates new fakes, one test's data does not leak into another.

### Testing successful payment

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void marksOrderPaidWhenGatewayApprovesCharge() {
        FakePaymentGateway gateway = new FakePaymentGateway(PaymentResult.APPROVED);
        FakeOrderRepository repository = new FakeOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        boolean completed = service.checkout("ORD-42", 12500);

        assertTrue(completed);
        assertEquals("ORD-42", gateway.chargedOrderId());
        assertEquals(12500, gateway.chargedAmount());
        assertEquals(List.of("ORD-42"), repository.paidOrderIds());
    }
}
```

The test creates all required collaborators, invokes one behavior, and asserts the outcome along with meaningful effects. Verifying that the gateway received the right order ID and amount is appropriate because that is the data of the external charge request. Verifying that the repository recorded the order as paid is appropriate because that is the required business outcome.

Code snippets are split for learning purposes; in a real project, place fake classes in the test source set and import the corresponding types.

### Testing when the gateway declines

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CheckoutDeclinedTest {
    @Test
    void leavesOrderUnpaidWhenGatewayDeclinesCharge() {
        FakePaymentGateway gateway = new FakePaymentGateway(PaymentResult.DECLINED);
        FakeOrderRepository repository = new FakeOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        boolean completed = service.checkout("ORD-43", 12500);

        assertFalse(completed);
        assertTrue(repository.paidOrderIds().isEmpty());
    }
}
```

This test proves the declined branch does not produce a paid state. To avoid repeating setup, you can group tests into the same class or use a helper method to construct the service. Keep fixtures simple and isolated per test.

### Testing invalid input

```java
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CheckoutValidationTest {
    @Test
    void rejectsZeroAmountBeforeCallingGateway() {
        FakePaymentGateway gateway = new FakePaymentGateway(PaymentResult.APPROVED);
        FakeOrderRepository repository = new FakeOrderRepository();
        CheckoutService service = new CheckoutService(gateway, repository);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout("ORD-44", 0));

        assertNull(gateway.chargedOrderId());
        assertTrue(repository.paidOrderIds().isEmpty());
    }
}
```

This test verifies that input errors happen before external side effects. `assertNull` makes clear that the gateway has not recorded any order ID, meaning the payment call never occurred. The example also shows that fakes can provide evidence that the gateway was not called.

## 6. Forms of Dependency Injection

There are several common ways to pass collaborators. Choose the form that fits the lifecycle and requirement of the dependency.

| Injection form | How it works | When it fits |
|---|---|---|
| Constructor injection | Pass dependencies via constructor | Required dependencies that live for the entire object lifecycle |
| Setter injection | Construct object first, then pass dependency via setter | Optional dependencies or those reconfigurable after creation |
| Method injection | Pass dependency into each method call | Dependencies needed only for a specific operation or varying per call |
| Field injection | Framework assigns directly to fields | May appear in some frameworks, but makes dependencies harder to see and plain objects harder to instantiate in tests |

### Constructor injection

This is usually the default choice for required dependencies:

```java
import java.util.Objects;

public class ReportService {
    private final ReportRepository repository;

    public ReportService(ReportRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }
}
```

The class cannot be validly constructed without a repository. The constructor signature expresses the requirement explicitly, the `final` field prevents unintended reassignment, and tests can instantiate the object directly.

### Method injection

If a value or collaborator is only needed for one operation, pass it into the method:

```java
import java.io.OutputStream;

public class InvoiceExporter {
    public void export(Invoice invoice, OutputStream destination) {
        // Write invoice to destination.
    }
}
```

`OutputStream` is passed in because the output destination can differ on each export. There is no need to keep it as object state if it only serves a single call.

### Setter injection

Setters can suit optional dependencies, but avoid leaving an object in an unready state:

```java
import java.util.Objects;

public class NotificationService {
    private AuditLogger auditLogger = AuditLogger.noOp();

    public void setAuditLogger(AuditLogger auditLogger) {
        this.auditLogger = Objects.requireNonNull(auditLogger);
    }
}
```

In the example, the logger has a default no-op implementation so the service can operate without extra configuration. If a dependency is truly required, constructor injection is generally safer because the object cannot be used before having all collaborators.

### Field injection and hidden dependencies

Some frameworks support field injection via annotations. This approach can look concise, but dependencies do not show up in the constructor and objects are harder to construct with `new` in unit tests. If a project uses a framework, understand the framework's lifecycle and injection mechanism; for pure business logic, constructor injection typically makes structure easier to read and test.

## 7. Composition Root: Where Real Implementations Are Wired

When a service does not create its own dependencies, the application still needs one place that decides which implementations to use. This place is commonly called the **composition root**: the application startup point where concrete objects are created and wired together.

The illustrative example below focuses on where objects are wired. Config readers and adapter classes depend on the specific application and should be supplied in the real startup code:

```java
import java.net.http.HttpClient;
import javax.sql.DataSource;

public class Application {
    public static void main(String[] args) {
        HttpClient httpClient = HttpClient.newHttpClient();
        DataSource dataSource = createDataSourceFromConfig();
        PaymentGateway paymentGateway = new HttpPaymentGateway(httpClient, paymentConfig());
        OrderRepository orderRepository = new JdbcOrderRepository(dataSource);

        CheckoutService checkoutService =
                new CheckoutService(paymentGateway, orderRepository);

        // Pass checkoutService to controllers or request handlers.
    }
}
```

This initialization belongs in the outer layer of the application. The checkout service only receives the contracts it needs. When running tests, the test's composition root constructs fakes instead of real adapters. When running in production, application configuration constructs adapters appropriate for the environment.

In applications using Spring or another DI container, the framework may take over the composition root via bean configuration. A DI container automates creating and wiring objects; it does not change design principles: dependencies should be explicit, contracts should be meaningful, and business logic should not arbitrarily look up services from the container.

## 8. Distinguishing DI, IoC, and Dependency Inversion

These terms are related but not synonymous:

- **Dependency Injection:** the technique of providing a dependency to an object from outside, such as passing it through a constructor.
- **Inversion of Control (IoC):** the principle of shifting coordination or object creation authority out of the component using them. DI is one way to implement IoC.
- **Dependency Inversion Principle (DIP):** the design principle in which high-level policies do not depend directly on low-level details; both rely on appropriate abstractions.

A class can use constructor injection with a concrete class without any interface. In that case, you have passed dependencies from outside, but you have not necessarily inverted dependency direction at the architectural level. Conversely, creating interfaces while the service still looks up implementations via a service locator still leaves dependencies hidden.

## 9. Choosing Just-Enough Abstraction

An interface is useful when it creates a meaningful boundary: a provider may change, a resource needs substitution in tests, or multiple implementations share a contract. An interface is not useful when it merely mirrors every method of one class without enabling substitutability or clarifying responsibilities.

### When should you create an interface?

- A component communicates with external systems such as payments, email, storage, or message brokers.
- Multiple valid implementations exist, such as an in-memory repository and a database-backed repository.
- Tests need to control the results or failures of a collaborator.
- The contract needs to remain stable while technical details may change.

### When is it not needed yet?

- A small, pure domain class that is easy to instantiate directly.
- A calculation method with no I/O or external state.
- An interface with only one implementation that does not create a meaningful boundary and does not improve tests or clarity.
- An abstraction created solely because "every class must have an interface."

Do not split a class into so many small interfaces that a reader must trace across many files to understand one behavior. Name abstractions after what the consumer needs, such as `PaymentGateway`, rather than generic technical names like `IService` or `ManagerInterface`.

## 10. Practices That Keep Dependencies Hard to Control

### Service locator

A service locator is an object or container that a class calls to find dependencies when needed:

```java
public class CheckoutService {
    public boolean checkout(String orderId, long amountInCents) {
        PaymentGateway gateway = ServiceLocator.get(PaymentGateway.class);
        // ...
        return true;
    }
}
```

The class signature does not show that it needs `PaymentGateway`. Tests must configure a global locator or mutate container state. This makes dependencies hard to see and easily introduces cross-test interference. Pass collaborators via constructor or method so the contract is clear.

### Global singletons and static state

A singleton may seem convenient for accessing a logger or client, but if business services read mutable state from a singleton, tests can interfere with each other. Prefer passing collaborators explicitly. Pure, immutable utilities such as stateless conversion functions can remain static if that keeps the design simple.

### Creating new dependencies inside every method

Calling `new HttpClient()` or instantiating a repository inside every operation makes it hard to reuse configuration, manage lifecycles, and substitute in tests. Create long-lived objects in the composition root or an appropriate factory, and pass them to the components that need them.

### Injecting too many dependencies

A constructor with too many collaborators can signal that a class holds too many responsibilities. Do not simply accept a long constructor by moving everything into a container. Consider splitting responsibilities by behavior, grouping meaningful dependencies, or moving part of the workflow to an appropriate service. Do not split classes solely to reduce parameter counts if the result makes the business flow harder to follow.

## 11. Managing Lifecycle and Immutability

Injected dependencies need lifecycles compatible with the object receiving them. For instance, a repository can be shared if it is safe for concurrent access and manages connections properly; an object holding per-request state may need to be created separately for each request.

Practical guidelines:

- Use `final` for required dependencies that do not change after initialization.
- Do not share stateful fakes or mocks across tests if they can interfere with one another.
- Let the composition root or container manage resource lifecycles such as connection pools and clients.
- Close resources by their proper owner; a service should not close a shared collaborator after each call if it does not own that lifecycle.
- Do not store per-request data in a shared singleton collaborator.
- Clarify optional dependencies with meaningful defaults or dedicated configuration APIs.

If an injected object has mutable state, determine who owns the state and who is responsible for synchronization. Constructor injection makes dependencies clearer but does not automatically solve thread safety or lifecycle issues.

## 12. Testing Adapters and External Contracts

Tests using fakes verify `CheckoutService`'s logic against the `PaymentGateway` contract. They do not prove that `HttpPaymentGateway` builds the right HTTP request, handles timeouts properly, or maps responses accurately. Those aspects require separate adapter tests.

A reasonable split:

| Test | Real component | Substituted component | What is verified |
|---|---|---|---|
| Checkout unit tests | `CheckoutService` | `PaymentGateway`, `OrderRepository` | Payment orchestration rules and order updates |
| Payment adapter tests | `HttpPaymentGateway` | Fake HTTP server or stub transport | Paths, payloads, status codes, errors, and timeouts |
| Repository integration tests | `JdbcOrderRepository` and test database | Do not replace repository; can use a database container | Real SQL, mapping, and transactions |
| End-to-end tests | Application flow across components | Can use staging or sandbox environment | Components are configured and wired properly |

Test doubles must reflect the contract the test cares about. If a fake returns results that could never occur in the real system, the test may verify an artificial scenario. Keep adapters tested against real protocols or systems at an appropriate scope.

## 13. Workflow for Applying DI in a TDD Cycle

When a behavior is hard to test due to external dependencies, follow these steps:

1. Write a test for observable behavior and identify which dependency is blocking control over inputs or outcomes.
2. Create a small boundary expressing what the component needs from the dependency, such as `PaymentGateway`.
3. Pass the collaborator via a constructor or suitable method.
4. Write a fake or stub in the test to control outcomes and verify effects.
5. Configure the real implementation at the composition root.
6. Run unit tests to verify logic; run adapter or integration tests to verify real wiring.
7. Refactor names, responsibilities, and structure if needed, keeping relevant tests green.

If you only need to control time, you can inject `Clock` instead of creating a custom time abstraction:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public class ExpirationService {
    private final Clock clock;

    public ExpirationService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

In tests, pass `Clock.fixed(...)` so timestamps do not vary across runs. This example illustrates that the standard library already provides a suitable abstraction; do not create a custom interface when an existing type satisfies the contract.

## 14. Common Mistakes

- **Injecting everything:** creating an interface for every class despite having no boundary or substitution need. Only abstract where there is a clear reason.
- **Using a service locator:** dependencies remain hidden behind a global container. Pass collaborators directly.
- **Using field injection for pure logic:** makes objects hard to instantiate and dependencies hard to notice. Prefer constructor injection for required dependencies.
- **Letting business classes create adapters themselves:** logic tests may call real networks or databases. Move initialization out to the composition root.
- **Mocking every object:** tests couple to implementation and break easily during refactoring. Use real objects for value objects and pure collaborators; use fakes/stubs at boundaries that need control.
- **Verifying too many internal calls:** tests check helper call order instead of meaningful outcomes. Only verify interactions belonging to the contract.
- **Skipping integration tests:** unit tests with fakes do not prove real adapters work. Add tests at necessary boundaries.
- **Failing to manage lifecycles:** sharing stateful collaborators across requests or tests causes race conditions. Define scope and resource ownership.
- **Overly long constructors:** may indicate the class has too many responsibilities. Re-evaluate structure rather than moving everything into a container.

## 15. Checklist for Designing Testable Dependencies

Before completing a change, check:

- [ ] Collaborators that influence behavior are explicit in the class or method signature.
- [ ] Business logic does not instantiate or look up infrastructure services inside operations.
- [ ] Required dependencies are passed via constructor and kept immutable when appropriate.
- [ ] Abstractions are placed at meaningful boundaries, without creating interfaces merely as a formality.
- [ ] Tests can pass fakes or stubs to control external outcomes.
- [ ] Tests assert meaningful outcomes and effects under the contract.
- [ ] Each test creates its own stateful collaborators or manages shared state explicitly.
- [ ] The composition root is responsible for wiring real implementations.
- [ ] Adapters and repositories have appropriate integration tests.
- [ ] Resource lifecycle, ownership, and concurrency have been considered.
- [ ] The relevant test suite remains green after structural changes.

Reducing coupling and passing collaborators from outside make business code easier to understand, isolate, and test. When a component declares clearly what it needs, tests can control those collaborators to verify behavior quickly and repeatably. Combining constructor injection, just-enough abstractions, and a clear composition root helps TDD deliver reliable feedback without overcomplicating the design.
