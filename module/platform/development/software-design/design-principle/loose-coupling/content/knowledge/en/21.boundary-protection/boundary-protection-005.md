# Checking Dependency Direction Between Business Logic and Infrastructure

An application typically has two groups of components with different reasons to change. **Business logic** describes the policies, rules, and use cases the product must fulfill. **Infrastructure** connects business logic to databases, message brokers, HTTP APIs, filesystems, frameworks, or external providers. If business code depends directly on infrastructure details, a change in database, framework, or SDK can force business rules to be modified and retested.

Dependency direction is the relationship between modules at the source-code and build level: which module needs to know the types, packages, or artifacts of which module to compile and run. Loose coupling design generally places collaboration contracts inward, near the policies that use them; infrastructure adapters implement those contracts. The composition root at the edge of the application may know both sides in order to wire them together.

Checking dependency direction helps detect wrong-way imports, dependency cycles, infrastructure types leaking into business signatures, and build configurations that expose implementations. Learners must distinguish source-code dependency direction from runtime call direction, identify ports/adapters, organize modules, and automate architectural rules in tests.

## 1. Distinguishing Business Logic and Infrastructure

The boundary does not necessarily align with a single class or directory. It represents where stable policies live versus where changeable technical details live.

| Component | Responsibility | Examples |
|---|---|---|
| Domain / core business logic | Conceptual models, invariants, and domain rules | `Order`, `Money`, `CreditPolicy` |
| Application / use case | Coordinates a business action and required ports | `PlaceOrderService`, `ApproveOrderUseCase` |
| Inbound adapter | Translates external requests into use-case calls | REST controller, CLI handler, message consumer |
| Outbound adapter | Implements ports to access external resources | JDBC repository, payment HTTP client, broker publisher |
| Composition root | Creates and wires the object graph per environment | `main`, application bootstrap/configuration |

Business logic and application usually form the inner part. Adapters and the composition root belong to the region integrating with the outside world. A small application might not need splitting into multiple physical modules yet, but should still preserve dependency boundaries across packages and contracts.

## 2. Source-Code Dependencies Must Point Toward Policy

Suppose an order placement use case needs to save the order and charge payment. If `PlaceOrderService` imports `JdbcOrderRepository` and `VendorPaymentClient`, business code depends on concrete infrastructure choices. The code below illustrates wrong-way dependencies; adapter constructors are simplified to focus on imports and ownership.

```java
package com.example.orders.application;

import com.example.orders.infrastructure.jdbc.JdbcOrderRepository;
import com.vendor.payment.VendorPaymentClient;

final class PlaceOrderService {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();
    private final VendorPaymentClient payments = new VendorPaymentClient();
}
```

This relationship causes changes in JDBC or the payment provider to ripple into the application service. Testing the use case also requires instantiating or mocking concrete infrastructure classes.

Dependency direction can be inverted by having the application define the contracts it needs:

The `public` declarations in the snippet represent separate files within the same package.

```java
package com.example.orders.application;

import com.example.orders.domain.Order;
import com.example.orders.domain.OrderId;
import com.example.orders.domain.Money;

public interface OrderRepository {
    void save(Order order);
}

public interface PaymentPort {
    PaymentResult authorize(OrderId orderId, Money amount);
}

public record PaymentResult(boolean approved, String reference) {}
```

Adapters in infrastructure depend on those contracts to implement them:

```java
package com.example.orders.infrastructure.jdbc;

import com.example.orders.application.OrderRepository;

final class JdbcOrderRepository implements OrderRepository {
    // JDBC implementation
}
```

Now the application does not need to know JDBC. The adapter needs to know the application contract to implement it. This source-code dependency direction is commonly called Dependency Inversion.

## 3. Distinguishing Source-Code Dependency Direction from Runtime Call Direction

This is a common point of confusion. When the use case calls `orders.save(order)`, the runtime call goes from the application to the injected JDBC adapter object. However, the application's source code depends only on the `OrderRepository` interface; the adapter's source code depends on that interface to implement it.

```mermaid
flowchart LR
    subgraph Source[Source-code dependency direction]
        I[Infrastructure Adapter] -->|implements / imports| P[Application Port]
        P --> D[Domain Model]
    end
```

In the source diagram, the adapter knows the port; the application owns the port and uses domain types. Infrastructure may depend on inner modules.

```mermaid
sequenceDiagram
    participant C as Composition Root
    participant U as PlaceOrderService
    participant R as JdbcOrderRepository
    C->>U: inject repository port
    C->>R: create adapter
    U->>R: save(order) via interface
    R-->>U: result
```

At runtime, the call is dispatched to the adapter. The two diagrams describe two different relationships; do not use runtime call arrows to infer import direction or module dependency direction.

## 4. Placing Ports on the Consumer Side

Ports should be defined around the needs of the collaborating policy or use case, not around the full capabilities of an infrastructure library.

For example, the use case only needs to save and look up orders:

```java
package com.example.orders.application;

import java.util.Optional;
import com.example.orders.domain.Order;
import com.example.orders.domain.OrderId;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Do not put `Connection`, `JdbcTemplate`, `EntityManager`, `ResultSet`, or ORM entity types into this port. Those types belong to the persistence implementation mechanism. The adapter is responsible for mapping them to the business model.

Similarly, if the use case only needs to authorize a payment, the port should not expose the payment SDK's entire API. It should accept business values like order ID and amount, and return meaningful results such as approved, declined, or pending.

Not every interface has to reside in application. An abstraction can belong to the domain if it represents a genuine domain concept. The key rule is that whoever owns the contract must be independent of the infrastructure details the contract is isolating.

## 5. Complete Example: Use Case Depending on Ports

Simple domain types:

```java
package com.example.orders.domain;

public record OrderId(String value) {}

public record Money(long amountInMinorUnits, String currency) {
    public Money {
        if (amountInMinorUnits < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }
}

public record Order(OrderId id, Money total) {}
```

Application defines ports and the use case:

The snippet combines multiple files to clarify relationships between types; each public top-level type goes into its own `.java` file named after the type.

```java
package com.example.orders.application;

import java.util.Objects;
import com.example.orders.domain.Order;
import com.example.orders.domain.OrderId;
import com.example.orders.domain.Money;

public interface OrderRepository {
    void save(Order order);
}

public final class OrderStoreUnavailable extends RuntimeException {
    public OrderStoreUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}

public interface PaymentPort {
    PaymentResult authorize(OrderId orderId, Money amount);
}

public record PaymentResult(boolean approved, String reference) {}

public final class PlaceOrderService {
    private final OrderRepository orders;
    private final PaymentPort payments;

    public PlaceOrderService(
        OrderRepository orders,
        PaymentPort payments
    ) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
    }

    public boolean place(Order order) {
        PaymentResult result = payments.authorize(order.id(), order.total());
        if (!result.approved()) {
            return false;
        }
        orders.save(order);
        return true;
    }
}
```

The snippet illustrates dependency direction. A real system must define transactions and handle cases where authorization succeeds but saving the order fails, such as using a workflow/compensation or designing a flow appropriate for the payment provider.

## 6. Infrastructure Adapters Implementing Ports

The JDBC adapter knows the database and JDBC API:

```java
package com.example.orders.infrastructure.jdbc;

import com.example.orders.application.OrderRepository;
import com.example.orders.application.OrderStoreUnavailable;
import com.example.orders.domain.Order;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Order order) {
        String sql = "insert into orders (id, amount, currency) values (?, ?, ?)";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, order.id().value());
            statement.setLong(2, order.total().amountInMinorUnits());
            statement.setString(3, order.total().currency());
            statement.executeUpdate();
        } catch (SQLException ex) {
            throw new OrderStoreUnavailable("Cannot save order", ex);
        }
    }
}
```

The payment adapter knows the vendor SDK:

```java
package com.example.orders.infrastructure.payment;

import com.example.orders.application.PaymentPort;
import com.example.orders.application.PaymentResult;
import com.example.orders.domain.OrderId;
import com.example.orders.domain.Money;
import com.vendor.payment.VendorPaymentClient;
import com.vendor.payment.VendorResponse;

public final class VendorPaymentAdapter implements PaymentPort {
    private final VendorPaymentClient client;

    private VendorPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    public static VendorPaymentAdapter connect(String apiKey) {
        return new VendorPaymentAdapter(new VendorPaymentClient(apiKey));
    }

    @Override
    public PaymentResult authorize(OrderId orderId, Money amount) {
        VendorResponse response = client.authorize(
            orderId.value(), amount.amountInMinorUnits(), amount.currency()
        );
        return new PaymentResult(response.approved(), response.reference());
    }
}
```

Types `VendorPaymentClient` and `VendorResponse` are adapter details. The adapter translates SQL errors into `OrderStoreUnavailable`, an error belonging to the application contract, so consumers do not need to catch JDBC exceptions. Vendor types do not appear in the signatures of `PlaceOrderService` or application ports. If the provider changes, conversion logic stays localized within the adapter.

## 7. The Composition Root Is Allowed to Know Both Business Logic and Infrastructure

One place needs to know both concrete implementations and use cases: the composition root. It creates adapters, creates services, and injects ports:

```java
package com.example.orders.bootstrap;

import javax.sql.DataSource;
import com.example.orders.application.OrderRepository;
import com.example.orders.application.PaymentPort;
import com.example.orders.application.PlaceOrderService;
import com.example.orders.infrastructure.jdbc.JdbcOrderRepository;
import com.example.orders.infrastructure.payment.VendorPaymentAdapter;

final class OrdersApplication {
    static PlaceOrderService create(DataSource dataSource, String paymentApiKey) {
        OrderRepository orders = new JdbcOrderRepository(dataSource);
        PaymentPort payments = VendorPaymentAdapter.connect(paymentApiKey);
        return new PlaceOrderService(orders, payments);
    }
}
```

The composition root may depend on application, domain, infrastructure, and bootstrap frameworks. This does not violate inward dependency direction because its exact job is wiring the parts together. Do not pass the composition root or DI container into services for them to look up dependencies at runtime; doing so hides contracts and introduces a Service Locator.

## 8. Organizing Packages to Make Boundaries Visible

A package structure can express boundaries as follows:

```text
com.example.orders
  domain
    Order.java
    OrderId.java
    Money.java
  application
    PlaceOrderService.java
    OrderRepository.java
    PaymentPort.java
  infrastructure
    jdbc
      JdbcOrderRepository.java
    payment
      VendorPaymentAdapter.java
    web
      OrderController.java
  bootstrap
    OrdersApplication.java
```

Package names do not protect the architecture by themselves. A class in `application` can still import `infrastructure.jdbc.JdbcOrderRepository`. Therefore, combine package conventions with architecture tests or build-system module boundaries.

## 9. Organizing Build Modules to Prevent Reverse Dependencies

When a project grows large enough, it can be split into physical modules:

```text
orders-core
  domain + application ports/use cases

orders-adapters
  JDBC, payment, web, broker adapters

orders-bootstrap
  application entry point and wiring
```

Dependency direction in Gradle can look like:

```kotlin
// orders-core/build.gradle.kts
plugins {
    `java-library`
}
// Core declares no dependency on orders-adapters.
```

```kotlin
// orders-adapters/build.gradle.kts
dependencies {
    implementation(project(":orders-core"))
    implementation("org.postgresql:postgresql:42.7.4")
    implementation("com.vendor:payment-sdk:1.0.0")
}
```

```kotlin
// orders-bootstrap/build.gradle.kts
dependencies {
    implementation(project(":orders-core"))
    implementation(project(":orders-adapters"))
}
```

The adapters module depends on core to implement ports. Bootstrap depends on both to build the object graph. Core declares no reverse dependency on adapters, so the compiler/build graph prevents core from importing adapters directly unless another dependency path is introduced.

Do not make `orders-adapters` a dependency of `orders-core` merely for convenience when instantiating objects. Wiring belongs in bootstrap. If core needs adapters to run tests, use test fixtures or test implementations in the test source set rather than adding a reverse production dependency.

## 10. Protecting Boundaries with the Java Platform Module System

The Java Platform Module System (JPMS) lets modules declare exported packages and required modules. Example:

```java
// orders-core/src/main/java/module-info.java
module com.example.orders.core {
    exports com.example.orders.domain;
    exports com.example.orders.application;
}
```

```java
// orders-adapters/src/main/java/module-info.java
module com.example.orders.adapters {
    requires com.example.orders.core;
    requires java.sql;
    requires com.vendor.payment;
    exports com.example.orders.infrastructure.jdbc to com.example.orders.bootstrap;
    exports com.example.orders.infrastructure.payment to com.example.orders.bootstrap;
}
```

```java
// orders-bootstrap/src/main/java/module-info.java
module com.example.orders.bootstrap {
    requires com.example.orders.core;
    requires com.example.orders.adapters;
    requires java.sql;
}
```

Core does not `requires` the adapters module. Internal implementation packages can remain unexported. JPMS helps restrict access at the module level, though it does not replace contract design and module graph checks. Applications not using JPMS can still protect dependency direction via build module layout and architecture tests.

The module name `com.vendor.payment` is illustrative; in real projects, `requires` must use the exact module name published by the SDK.

## 11. Automating Dependency Direction Checks with ArchUnit

Architectural conventions should be checked automatically so a wrong import does not quietly become the new norm. ArchUnit can read compiled bytecode and verify dependencies between packages/classes.

JUnit example with ArchUnit:

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class DependencyDirectionTest {
    private final JavaClasses classes = new ClassFileImporter()
        .importPackages("com.example.orders");

    @Test
    void businessCodeMustNotDependOnInfrastructure() {
        noClasses()
            .that().resideInAnyPackage(
                "com.example.orders.domain..",
                "com.example.orders.application.."
            )
            .should().dependOnClassesThat()
            .resideInAPackage("com.example.orders.infrastructure..")
            .check(classes);
    }

    @Test
    void domainMustNotDependOnApplication() {
        noClasses()
            .that().resideInAPackage("com.example.orders.domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.example.orders.application..")
            .check(classes);
    }
}
```

The first rule ensures neither domain nor application imports infrastructure. The second rule keeps domain independent of application. If the project architecture allows specific intentional exceptions, write targeted rules for those packages/classes and document the reason rather than skipping the entire check.

### 11.1. Additional Useful Rules to Check

You can expand architecture tests to verify:

- Domain does not depend on Spring, Jakarta Persistence, JDBC, or vendor SDKs.
- Application does not depend on controllers, web frameworks, or broker clients.
- Adapters implement ports declared inward.
- The `bootstrap` package is allowed to depend on both core and adapters.
- There are no dependency cycles among packages/modules.
- Internal packages are not accessed by unauthorized consumer modules.

For example, if domain must not use Spring annotations, write a rule forbidding dependencies into Spring packages:

```java
noClasses()
    .that().resideInAPackage("com.example.orders.domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage("org.springframework..", "jakarta.persistence..")
    .check(classes);
```

Forbid frameworks only where intended. An application may accept framework annotations in adapters or bootstrap. Rules should reflect real boundaries, not an arbitrary denylist.

## 12. Reverse-Dependency Signs to Look For

| Sign in Business Code | Why It Is Concerning | Fix |
|---|---|---|
| Importing `JdbcTemplate`, `EntityManager`, or `DataSource` in domain/application | Policy knows storage technology | Define repository port and move JDBC/JPA into adapter |
| Use case accepts `HttpServletRequest` or `ResponseEntity` | Business logic depends on web protocol | Convert HTTP request into command in inbound adapter |
| Domain imports payment or cloud vendor SDK | Provider changes can ripple into models and policies | Define business port and translation adapter |
| Domain entity carries ORM annotations | Business model is tied to persistence mapping | Use separate persistence model when coupling causes significant impact |
| Application service creates adapter via `new` | Infrastructure choice sits inside policy | Instantiate adapter in composition root and inject port |
| Core imports `infrastructure` or `impl` package | Implementation detail becomes compile-time contract | Invert dependency or move instantiation to bootstrap |
| Core module declares build dependency on adapters | Build graph allows reverse dependency | Split core/adapters/bootstrap with inward direction |
| Dependency cycle between packages | Small changes can force edits in multiple modules | Split contracts, move ownership, or divide modules |

A dependency is not automatically wrong just because its package name contains `framework`. Examine whether it exposes infrastructure details into policy, belongs to a supported contract, or makes independent change harder.

## 13. Where Can Frameworks Participate?

Frameworks commonly provide routing, dependency injection, transactions, serialization, or lifecycle management. Those mechanisms can sit at the edges to keep core independent.

Example with Spring:

- `@RestController` belongs to the inbound adapter.
- `JdbcTemplate` or Spring Data repository adapters belong to persistence infrastructure.
- `@Configuration` classes create adapters and use cases in bootstrap.
- Application services can be plain Java classes wired via constructor injection.
- Transactions can be applied via adapters/decorators or suitable framework mechanisms without forcing the domain to import Spring.

A project may intentionally accept `@Transactional` or `@Service` in application if the trade-off is clear. However, if the goal is keeping application runnable and testable independently, framework annotations and types should be confined to appropriate places. Do not let HTTP, ORM, or vendor types appear in the domain merely because framework support is convenient.

## 14. Checking Dependency Direction with Multiple Layers of Defense

No single tool catches every violation. You can combine:

1. **Package/import review:** spot infrastructure types appearing in business code.
2. **Module build graph:** prevent core from declaring dependencies on adapters.
3. **JPMS exports/requires:** restrict accessible packages and modules.
4. **Architecture tests:** inspect dependencies in bytecode and catch violations during test runs.
5. **API review:** examine public signatures, exceptions, annotations, and exposed data types.
6. **Integration tests:** verify adapters truly implement ports properly and translate errors/data accurately.

Architecture tests check dependency structure; they do not prove all runtime behavior is correct. Integration tests verify wiring and conversions, but do not guarantee core avoids importing frameworks. Both test types complement one another.

## 15. Considerations Before Inverting a Dependency

Do not create ports for every class or split modules just to achieve an idealized diagram. Stable, pure dependencies carrying no infrastructure details can be used directly if they do not blur ownership.

Consider:

- A standard Java library such as `java.time` is usually a stable and suitable dependency in core.
- Pure value objects or utilities can be used directly if they do not pull in infrastructure frameworks/runtimes.
- A small module with no current need to swap adapters can keep packages in the same artifact while still using ports and architecture rules.
- Overly broad abstractions or abstractions without concrete consumers increase indirection and maintenance cost.
- If framework annotations are an intentional choice, record the trade-off and check whether they make core depend on unwanted lifecycles/runtimes.

The goal is protecting policy from likely, high-impact infrastructure changes. Invert dependencies only at boundaries where it adds value.

## 16. Process for Checking Dependency Direction

When evaluating a module or pull request, follow these steps:

1. **Identify business parts.** Locate domain models, policies, use cases, and ports.
2. **Identify infrastructure parts.** Locate controllers, persistence, HTTP clients, brokers, SDKs, and framework bootstrap.
3. **Inspect imports and signatures.** Look for infrastructure types in core fields, constructors, parameters, return types, exceptions, and annotations.
4. **Draw the dependency graph.** Distinguish compile-time dependencies from runtime calls.
5. **Verify abstraction ownership.** Do ports sit near the policies that need them?
6. **Inspect the build graph.** Does core declare dependencies on adapters or vendor implementations?
7. **Check module/package visibility.** Can exports or package access be narrowed?
8. **Run architecture tests.** Verify rules against infrastructure dependencies and dependency cycles.
9. **Check the composition root.** Are adapters created at the edge and injected into use cases?
10. **Test adapters.** Verify mapping, errors, transactions, and protocols with integration/contract tests.
11. **Evaluate exceptions.** Record the rationale for accepted dependencies and the owner of that decision.

## 17. Self-Assessment Checklist

- Does the domain import infrastructure packages, frameworks, or vendor SDKs?
- Do application services depend on `JdbcTemplate`, `EntityManager`, HTTP requests/responses, or broker clients?
- Are ports defined around use-case needs or vendor APIs?
- Do adapters implement inward ports and perform mapping at the boundary?
- Is source-code dependency direction distinguished from runtime call direction?
- Is the composition root the only place that needs to know both implementations and use cases?
- Does the build graph prevent core from depending back on adapters?
- Are there architecture tests verifying package/module dependencies?
- Are there dependency cycles or public signatures exposing infrastructure types?
- Are framework/dependency exceptions documented with specific rationales?
- Do integration tests verify adapters actually honor ports?

## Conclusion

Good dependency direction keeps domain and application independent of infrastructure details. Business logic owns the collaboration contracts it needs; infrastructure adapters depend on those contracts to implement them. The composition root is allowed to know both sides to wire the object graph. Distinguish source-code dependency direction from runtime call direction, then protect the rules with build modules, package visibility, JPMS, and architecture tests. When imports, signatures, and build graphs all keep the right direction, databases, frameworks, or vendors can change within adapter boundaries with minimal rippling edits to business policies.
