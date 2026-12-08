# Distinguishing a Business Factory from Container Bean Instantiation and Management

## 1. Why Are the Two Kinds of "Factory" Easily Confused?

When learning **Abstract Factory** in *Creational Design Patterns*, we often encounter interfaces like `GUIFactory`, `PaymentFactory`, or `ShippingFactory`. In Java applications using Spring, we also encounter `BeanFactory`, `FactoryBean`, `@Bean` methods, and automatic object instantiation mechanisms. Because they all create or supply objects, these components are easily mistaken for the same design pattern.

In reality, they solve problems at **two different levels**:

- **A business/application factory** answers the question: *For a specific business request, which objects must be created so they are compatible and follow business rules?* In Abstract Factory, the factory typically provides **multiple product types belonging to the same family**.
- **A DI container** answers the question: *When assembling the application, which objects are registered, instantiated, dependency-injected, and lifecycle-managed as beans?*

A business factory **can simultaneously be a container-managed bean**. That does not turn the factory into the container itself; its responsibility remains supplying business products in accordance with its contract.

**Lesson goal:** read a Java/Spring design and identify what is a business product-creation rule, what is bean-creation/injection infrastructure, when they cooperate, and when product selection should not be pushed into the container.

## 2. Comparing Responsibilities and Lifecycles

| Criterion | Business factory per Abstract Factory | DI container |
| --- | --- | --- |
| Purpose | Supplies a **family of related products** matching business requirements. | Wires objects into an application and manages beans. |
| Contract | Methods such as `createQuoteCalculator()`, `createShippingLabel()`. | Bean registration, dependency resolution, implementation selection, scope/lifecycle management. |
| Creation timing | Can happen when handling each order, session, or task. | Usually sets up most singletons at startup; other scopes can be created on demand. |
| Selection criterion | Product family based on business data: which carrier does the order use? | Container configuration: bean type, qualifier, profile, scope, and declaration conditions. |
| Consistency | Constrains product types within one family: rate calculation and label generation must match the same carrier. | Does not inherently understand the "same carrier" business rule from bean types alone. |
| Product lifecycle | Depends on how the factory is implemented: `new`, cache, pool, or requesting from the container. | Manages the lifecycle of **beans created by the container** according to their scope and corresponding mechanism. |
| Framework dependency | Can be written in plain Java without Spring. | Tied to the API/configuration of a specific DI framework. |
| Testing | Can build real or fake factories in plain Java. | Can use integration tests to verify context and bean configuration. |

An interface named `Factory` is not necessarily a GoF **Abstract Factory**. To analyze it properly, check whether it provides **multiple related product types** and whether concrete factories can be swapped to produce **compatible product families**.

### 2.1. Spring Terminology Does Not Mean Abstract Factory

- **`BeanFactory`** is a foundational Spring container interface for accessing and managing beans. Its name includes *Factory*, but its purpose is container object management, not inherently representing a business product family.
- **`FactoryBean<T>`** is a Spring extension mechanism allowing a bean to specialize in creating or providing a single type of object `T` in a custom way; it is not inherently an Abstract Factory creating multiple related product types.
- **`@Bean`** marks a configuration method that returns an object registered with the container. A `@Bean` method returning `ShippingFactory` can create a **business factory bean**, but registering the bean and having the factory supply products are two distinct phases.
- **`ObjectProvider<T>`** retrieves beans from the container on demand. It is useful when products also need Spring management, though the provider itself does not express a business family rule.

In the example below, **Spring is the assembly layer**, **`ShippingFamilyFactory` is the business factory**, and **`ShippingService` is the client**.

## 3. Practical Problem: Creating Carrier-Specific Shipping Processors

An e-commerce system supports two shipping carriers:

| Carrier | Rate calculator | Label generator |
| --- | --- | --- |
| `FAST` | `FastQuoteCalculator` | `FastShippingLabel` |
| `ECONOMY` | `EconomyQuoteCalculator` | `EconomyShippingLabel` |

Each order carries a carrier code chosen by business logic. To prepare a shipment, the system needs **two related product types**:

1. `QuoteCalculator` calculates the shipping fee.
2. `ShippingLabel` generates the shipping label code.

If the system uses `FAST`'s rate calculator with `ECONOMY`'s label, it produces inconsistent shipping documents. Therefore, `ShippingFamilyFactory` must supply **both products belonging to the same carrier**.

Unlike selecting a profile at startup, two consecutive orders in **the same application run** may select two different carriers. The container can register **both factory beans** upfront, while the business request decides which factory to use when processing each order.

```mermaid
flowchart TD
    Spring["Spring DI container"] -->|"creates bean"| Fast["FastShippingFactory"]
    Spring -->|"creates bean"| Economy["EconomyShippingFactory"]
    Spring -->|"injects list of factories"| Registry["ShippingFactoryRegistry"]
    Spring -->|"injects registry"| Service["ShippingService (client)"]
    Order["Order: FAST or ECONOMY"] --> Service
    Service -->|"selects factory by carrier code"| Registry
    Registry -->|"returns matching factory"| Service
    Service -->|"createQuoteCalculator()"| Quote["QuoteCalculator"]
    Service -->|"createShippingLabel()"| Label["ShippingLabel"]
    Fast -.->|"supplies FAST product pair"| Quote
    Fast -.->|"supplies FAST product pair"| Label
    Economy -.->|"supplies ECONOMY product pair"| Quote
    Economy -.->|"supplies ECONOMY product pair"| Label
```

**Attention:** Here, the Registry is a class that selects a factory by the **order's carrier code**, not a class accessing `ApplicationContext`. It can receive the factories via constructor and operate without Spring. This role belongs to the application layer, while the container only supplies the configured dependencies.

## 4. Complete Java/Spring Boot Example

The following example uses Java 17+ with Spring Boot 3 and `spring-boot-starter`. It calculates rates with an illustrative formula and returns string labels, **without integrating any real carrier API**. All classes are placed in one file so the full design can be seen together. In a real project, types should be split into appropriate packages.

Save to `src/main/java/demo/shipping/DemoApplication.java`:

```java
package demo.shipping;

import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Abstract Products: each product type has its own contract.
interface QuoteCalculator {
    long calculate(int weightKg);
}

interface ShippingLabel {
    String create(String orderId);
}

// Abstract Factory: supplies both product types of the same family.
interface ShippingFamilyFactory {
    String carrierCode();
    QuoteCalculator createQuoteCalculator();
    ShippingLabel createShippingLabel();
}

// Shared configuration created and injected into factories by the container.
record ShippingPrices(long fastBase, long economyBase) {}

// Concrete Products for carrier FAST.
final class FastQuoteCalculator implements QuoteCalculator {
    private final ShippingPrices prices;

    FastQuoteCalculator(ShippingPrices prices) {
        this.prices = prices;
    }

    @Override
    public long calculate(int weightKg) {
        return prices.fastBase() + 5_000L * weightKg;
    }
}

final class FastShippingLabel implements ShippingLabel {
    @Override
    public String create(String orderId) {
        return "FAST/" + orderId;
    }
}

// Concrete Products for carrier ECONOMY.
final class EconomyQuoteCalculator implements QuoteCalculator {
    private final ShippingPrices prices;

    EconomyQuoteCalculator(ShippingPrices prices) {
        this.prices = prices;
    }

    @Override
    public long calculate(int weightKg) {
        return prices.economyBase() + 2_000L * weightKg;
    }
}

final class EconomyShippingLabel implements ShippingLabel {
    @Override
    public String create(String orderId) {
        return "ECONOMY/" + orderId;
    }
}

// Concrete Factories: create the complete set of products for one carrier.
final class FastShippingFactory implements ShippingFamilyFactory {
    private final ShippingPrices prices;

    FastShippingFactory(ShippingPrices prices) {
        this.prices = prices;
    }

    @Override
    public String carrierCode() {
        return "FAST";
    }

    @Override
    public QuoteCalculator createQuoteCalculator() {
        return new FastQuoteCalculator(prices);
    }

    @Override
    public ShippingLabel createShippingLabel() {
        return new FastShippingLabel();
    }
}

final class EconomyShippingFactory implements ShippingFamilyFactory {
    private final ShippingPrices prices;

    EconomyShippingFactory(ShippingPrices prices) {
        this.prices = prices;
    }

    @Override
    public String carrierCode() {
        return "ECONOMY";
    }

    @Override
    public QuoteCalculator createQuoteCalculator() {
        return new EconomyQuoteCalculator(prices);
    }

    @Override
    public ShippingLabel createShippingLabel() {
        return new EconomyShippingLabel();
    }
}

// Registry: selects the factory by the carrier code from the order.
final class ShippingFactoryRegistry {
    private final Map<String, ShippingFamilyFactory> factories;

    ShippingFactoryRegistry(List<ShippingFamilyFactory> candidates) {
        Map<String, ShippingFamilyFactory> found = new HashMap<>();
        for (ShippingFamilyFactory factory : candidates) {
            String code = factory.carrierCode().toUpperCase(Locale.ROOT);
            if (found.putIfAbsent(code, factory) != null) {
                throw new IllegalArgumentException(
                        "Duplicate carrier code: " + code);
            }
        }
        this.factories = Map.copyOf(found);
    }

    ShippingFamilyFactory forCarrier(String carrierCode) {
        if (carrierCode == null || carrierCode.isBlank()) {
            throw new IllegalArgumentException("Carrier code is required");
        }

        String code = carrierCode.trim().toUpperCase(Locale.ROOT);
        ShippingFamilyFactory factory = factories.get(code);
        if (factory == null) {
            throw new IllegalArgumentException(
                    "Unsupported carrier: " + carrierCode);
        }
        return factory;
    }
}

// Application client: does not depend on concrete product names.
final class ShippingService {
    private final ShippingFactoryRegistry registry;

    ShippingService(ShippingFactoryRegistry registry) {
        this.registry = registry;
    }

    String prepareShipment(String carrierCode, String orderId, int weightKg) {
        if (orderId == null || orderId.isBlank() || weightKg <= 0) {
            throw new IllegalArgumentException("Invalid shipment");
        }

        ShippingFamilyFactory factory = registry.forCarrier(carrierCode);
        QuoteCalculator calculator = factory.createQuoteCalculator();
        ShippingLabel label = factory.createShippingLabel();

        long price = calculator.calculate(weightKg);
        return orderId + " | " + factory.carrierCode()
                + " | " + price + " VND | " + label.create(orderId);
    }
}

// Spring infrastructure: registers and wires the beans.
@Configuration(proxyBeanMethods = false)
class ShippingConfiguration {
    @Bean
    ShippingPrices shippingPrices() {
        return new ShippingPrices(20_000L, 10_000L);
    }

    @Bean
    ShippingFamilyFactory fastShippingFactory(ShippingPrices prices) {
        return new FastShippingFactory(prices);
    }

    @Bean
    ShippingFamilyFactory economyShippingFactory(ShippingPrices prices) {
        return new EconomyShippingFactory(prices);
    }

    @Bean
    ShippingFactoryRegistry shippingFactoryRegistry(
            List<ShippingFamilyFactory> factories) {
        return new ShippingFactoryRegistry(factories);
    }

    @Bean
    ShippingService shippingService(ShippingFactoryRegistry registry) {
        return new ShippingService(registry);
    }
}

@SpringBootApplication
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }

    @Bean
    CommandLineRunner example(ShippingService shipping) {
        return args -> {
            System.out.println(
                    shipping.prepareShipment("FAST", "DH-001", 2));
            System.out.println(
                    shipping.prepareShipment("ECONOMY", "DH-002", 2));
        };
    }
}
```

### 4.1. Startup and Output

Place the example in a Spring Boot 3 project with JDK 17+ and the Spring Boot Maven plugin. If the project has Maven Wrapper, you can run:

```bash
./mvnw spring-boot:run
```

On Windows, use `mvnw.cmd`. Aside from Spring log lines, the program prints:

```text
DH-001 | FAST | 30000 VND | FAST/DH-001
DH-002 | ECONOMY | 14000 VND | ECONOMY/DH-002
```

Illustrative formula:

- `FAST`: base fee 20,000 VND + 5,000 VND/kg → 2 kg becomes 30,000 VND.
- `ECONOMY`: base fee 10,000 VND + 2,000 VND/kg → 2 kg becomes 14,000 VND.

This is just simulated data to illustrate **a single client handling multiple product families in one run**.

## 5. Analyzing Exactly Which Object Is Created Where

### 5.1. Which Beans Does the Container Create and Manage?

In `ShippingConfiguration`, the `@Bean` methods register:

1. One `ShippingPrices` bean holding shared pricing configuration.
2. Two `ShippingFamilyFactory` beans: `FastShippingFactory` and `EconomyShippingFactory`.
3. One `ShippingFactoryRegistry` bean, receiving a list of **both** factories injected by Spring.
4. One `ShippingService` bean, receiving the registry supplied by the container.

All are singletons by Spring default in this example. When creating the factory beans, the container also supplies the `ShippingPrices` bean to each factory's constructor. The container can do this because it knows the `@Bean` declarations and parameter types, **not because it understands the FAST/ECONOMY carrier business rules**.

### 5.2. Which Products Does the Business Factory Create?

When processing `prepareShipment("FAST", "DH-001", 2)`:

1. `ShippingService` calls `registry.forCarrier("FAST")`; the registry returns the `FastShippingFactory` bean that was already injected.
2. `ShippingService` calls `createQuoteCalculator()` and `createShippingLabel()` on **the same factory**.
3. `FastShippingFactory` uses `new` to instantiate `FastQuoteCalculator` and `FastShippingLabel`.
4. `ShippingService` only uses the `QuoteCalculator` and `ShippingLabel` interfaces to calculate the fee and create the label.

**The two products in step 3 are not Spring beans.** They are plain Java objects created directly by the factory, even though the factory and the `ShippingPrices` configuration are managed by Spring. This fact is the most important boundary between **creating business products** and **managing beans**.

```mermaid
sequenceDiagram
    participant Spring as Spring container
    participant Config as ShippingConfiguration
    participant Registry as ShippingFactoryRegistry
    participant Service as ShippingService
    participant Fast as FastShippingFactory
    participant Quote as FastQuoteCalculator
    participant Label as FastShippingLabel
    Spring->>Config: fastShippingFactory(prices)
    Config-->>Spring: FAST factory bean
    Spring->>Config: economyShippingFactory(prices)
    Config-->>Spring: ECONOMY factory bean
    Spring->>Config: shippingFactoryRegistry(factories)
    Config-->>Spring: registry bean
    Spring->>Config: shippingService(registry)
    Config-->>Spring: service bean
    Service->>Registry: forCarrier("FAST")
    Registry-->>Service: FastShippingFactory
    Service->>Fast: createQuoteCalculator()
    Fast->>Quote: new FastQuoteCalculator(prices)
    Quote-->>Service: QuoteCalculator
    Service->>Fast: createShippingLabel()
    Fast->>Label: new FastShippingLabel()
    Label-->>Service: ShippingLabel
    Service->>Quote: calculate(2)
    Service->>Label: create("DH-001")
```

In the sequence diagram, Spring's wiring step occurs **before** order processing; products created by the business factory appear only when the client calls the creation methods. Having a factory bean with singleton scope **does not require** all of its products to be singletons as well.

## 6. Difference Between Selecting Beans by Configuration and Selecting Factories by Business Data

Two types of selection are easily mixed up:

| Selection type | Example | Timing | Suitable component |
| --- | --- | --- | --- |
| **By environment configuration** | One deployment uses only a sandbox gateway or one email-sending mechanism. | Usually when creating the application context. | `@Profile`, `@Conditional...`, qualifiers, or DI configuration. |
| **By per-call business data** | Order DH-001 uses `FAST`, order DH-002 uses `ECONOMY`. | When handling each request/order. | Registry/strategy/factory selecting by business data. |

In the shipping example, registering **both** factories with Spring is intentional. Trying to pick only one factory via `@Profile("fast")` would make it hard for the application to handle both carriers within one application context. Conversely, if every order accessed `ApplicationContext.getBean("...")`, business code would be tightly coupled to Spring and bean names.

A cleaner design is: **Spring injects the list of factories into the registry at assembly time**, while **the registry uses the order's carrier code to pick the factory at runtime**. `ShippingService` does not need to know bean names, profiles, or how the container instantiated them.

In an application with many carriers, the registry can add carrier-code validation policies, duplicate detection, and clear unsupported-carrier errors. It should not become a place that duplicates the rate-calculation or label-generation logic already delegated to the products.

## 7. Product Lifecycle: A Factory Can Use the Container While Keeping Its Business Role

In the full example, the factories instantiate products with `new`. This works well when products are small objects with few dependencies and do not need Spring management.

When products need infrastructure service injection, proxies, or Spring-managed scopes, you can **delegate product instantiation to the container** while keeping the `ShippingFamilyFactory` interface in the business layer.

Here is an **alternative** way to create FAST products; this snippet is not a standalone program, but illustrates additional configuration for the interfaces/types already defined in Section 4:

```java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Scope;

@Configuration(proxyBeanMethods = false)
class FastProductBeans {
    @Bean
    @Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
    FastQuoteCalculator fastQuoteCalculator(ShippingPrices prices) {
        return new FastQuoteCalculator(prices);
    }

    @Bean
    @Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
    FastShippingLabel fastShippingLabel() {
        return new FastShippingLabel();
    }

    @Bean
    ShippingFamilyFactory fastShippingFactory(
            ObjectProvider<FastQuoteCalculator> calculators,
            ObjectProvider<FastShippingLabel> labels) {
        return new ShippingFamilyFactory() {
            @Override
            public String carrierCode() {
                return "FAST";
            }

            @Override
            public QuoteCalculator createQuoteCalculator() {
                return calculators.getObject();
            }

            @Override
            public ShippingLabel createShippingLabel() {
                return labels.getObject();
            }
        };
    }
}
```

**How to use this snippet:** replace the `fastShippingFactory(ShippingPrices prices)` bean method in the old configuration with this provider configuration; do **not** register two beans with the same role and carrier code `FAST` at the same time, because the registry will detect a duplicate code.

With this approach:

- The business factory still supplies a set of `FAST` products via the `ShippingFamilyFactory` interface.
- The container provides products with `prototype` scope when the factory calls `getObject()`; product instantiation and dependency resolution go through Spring.
- Prototype products are newly created upon request, but Spring **does not automatically perform full lifecycle destruction for prototypes after returning them to the client**. If a product owns connections, files, or closeable resources, the client or another mechanism must handle cleanup.
- `ObjectProvider<T>` is a technical bridge from the factory to the container. It does not replace the rule of selecting the right product family.

Avoid a common misconception: a singleton factory that directly receives a prototype bean via constructor **only receives the single instance created at injection time**. To get a new product on every factory call, you need an on-demand retrieval mechanism like `ObjectProvider`, not just annotating the product class with `@Scope("prototype")`.

## 8. Three Problematic Designs and How to Fix Them

### 8.1. Encoding Business Selection in Bean Names

```java
// Snippet illustrating a design that creates coupling to Spring.
class BadShippingService {
    private final org.springframework.context.ApplicationContext context;

    BadShippingService(
            org.springframework.context.ApplicationContext context) {
        this.context = context;
    }

    ShippingFamilyFactory choose(String carrierCode) {
        return (ShippingFamilyFactory)
                context.getBean(carrierCode.toLowerCase() + "ShippingFactory");
    }
}
```

This client knows about the container and bean-naming conventions. Renaming a bean or switching frameworks can force changes to business logic. Replace this with constructor injection of `ShippingFactoryRegistry` or a list of factories via a framework-independent assembly adapter.

### 8.2. Factory Creating Two Products from Different Families

```java
// Contract logic bug, even though Java types remain valid.
final class BrokenFastFactory implements ShippingFamilyFactory {
    public String carrierCode() { return "FAST"; }
    public QuoteCalculator createQuoteCalculator() {
        return new FastQuoteCalculator(new ShippingPrices(20_000L, 10_000L));
    }
    public ShippingLabel createShippingLabel() {
        return new EconomyShippingLabel(); // Wrong family.
    }
}
```

Spring cannot automatically detect that "an ECONOMY label does not go with FAST rates" from the `ShippingLabel` type alone. This is a **business invariant** of Abstract Factory, which must be upheld through design and factory contract tests.

### 8.3. Treating Every Product as a Singleton Bean

If a product stores mutable per-order data yet is registered as a singleton and reused across multiple requests, data can be accidentally shared. Conversely, not every product needs to be a prototype: immutable objects holding no per-request state can be reused safely.

**How to fix:** design products to accept per-order data via method parameters, such as `calculate(weightKg)` and `create(orderId)`; choose scopes based on actual state requirements. If separate instances are needed, the factory can use `new` or ask a provider for a fresh product.

## 9. Testing the Right Responsibilities

When proving that the design works, ask independent questions for each layer of responsibility:

| Test scope | What is verified? | Spring context needed? |
| --- | --- | --- |
| Product | `FastQuoteCalculator` computes properly per configuration; `FastShippingLabel` creates the right label code. | No. |
| Concrete Factory | The `FAST` factory always supplies both a calculator and a label of the `FAST` family. | No, if the factory uses a regular constructor. |
| Registry | `FAST`/`ECONOMY` codes resolve properly; duplicate and unsupported codes fail clearly. | No. |
| Client | `ShippingService` uses the interfaces in the right order and accepts a fake factory. | No. |
| DI Configuration | Spring creates all factory beans, injects the list into the registry, and wires the service properly. | Yes; this is an integration test. |

Conceptual test example in plain Java (no need to boot the container):

```java
ShippingPrices prices = new ShippingPrices(20_000L, 10_000L);
ShippingFactoryRegistry registry = new ShippingFactoryRegistry(List.of(
        new FastShippingFactory(prices),
        new EconomyShippingFactory(prices)
));
ShippingService service = new ShippingService(registry);

String result = service.prepareShipment("FAST", "DH-001", 2);
if (!result.equals("DH-001 | FAST | 30000 VND | FAST/DH-001")) {
    throw new AssertionError(result);
}
```

This snippet uses the classes declared in Section 4, showing that **the business factory, registry, and client do not have to depend on the container**. Spring is just one way to wire those objects. When switching frameworks or moving to plain Java, most business logic can be kept intact while replacing only the assembly configuration.

## 10. When to Choose Which Approach?

**Using only a DI container** is usually enough if the system only has a single service to select by configuration, such as one `EmailSender` implementation for test environments and another for production. Without a requirement to create a family of multiple related product types, Abstract Factory may only add unnecessary complexity.

**Using Abstract Factory standalone** fits when an application does not use a container, or when product-family creation rules are small enough to wire directly via constructors.

**Combining both** fits when the application already uses a container to manage dependencies while the business domain needs to create a suite of related products. Let the container inject the factory and shared dependencies; the factory takes responsibility for supplying the right products per family, directly or via a provider; and the client focuses on executing the task.

### Design Evaluation Checklist

1. Are there at least two product types that must be tied together **within the same family**?
2. Who selects the family per business request: startup configuration, a registry, or a domain service?
3. Which beans does the container register, and which **objects are actually instantiated by the factory itself**?
4. Does the client know bean names, `ApplicationContext`, or concrete products? If so, is that dependency truly necessary?
5. Does each concrete factory's contract prevent mixing families by design, and is it tested?
6. Do products need DI, scoping, proxies, or container lifecycle callbacks?
7. Is there any risk of holding per-request stateful products inside a singleton?
8. Can the factory, registry, and client be tested in plain Java while testing Spring configuration separately?

The key takeaway is that **"creates objects" does not mean "same design responsibility."** A DI container manages bean wiring and lifecycles; a business factory expresses the rule for supplying **product types that coordinate as a family**. By keeping these two levels distinct, we avoid turning the container into a service locator inside business code while still leveraging Spring for objects that genuinely need container management.
