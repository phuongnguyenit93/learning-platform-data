# Designing the Composition Root and Bean Configuration in Spring

Dependency Injection (DI) enables a component to receive its required dependencies from outside rather than creating them itself. In a Java application using Spring, the container creates objects, manages lifecycles, and wires dependencies through beans. DI is only effective when wiring is placed in an intentional location and beans are configured along proper responsibility boundaries.

**A composition root is the centralized point where the application is assembled: concrete implementations are created, configured, and wired to the abstractions used by business code.** In Spring, the composition root is typically expressed via **@Configuration** classes, **@Bean** methods, component scanning, and application context startup configuration.

If every service instantiates SDKs, repositories, or clients in its constructor, implementation dependencies leak into business code. If a business class calls **ApplicationContext.getBean()** to look up dependencies itself, the container becomes a Service Locator and collaboration relationships are hidden. If bean configuration is scattered without conventions, swapping implementations, testing, or running per environment also becomes hard to control.

This lesson presents how to design a composition root in Spring, choose between **@Component** and **@Bean**, wire ports to adapters, configure properties and profiles, handle multiple implementations, manage bean lifecycles, avoid Service Locator, and test configuration to protect loose coupling.

## 1. What Is a Composition Root?

A composition root is the point at the edge of an application where concrete objects are combined into a complete dependency graph. It knows which implementations are used, what configuration is required, and which component receives which component.

For example, a payment application has:

- **CheckoutService:** orchestrates the checkout workflow.
- **PaymentPort:** the contract Checkout needs.
- **ProviderPaymentAdapter:** implementation calling the provider API.
- **ProviderClient:** specific SDK or HTTP client.
- **PaymentProperties:** endpoint, timeout, and secret reference configuration.

CheckoutService needs only PaymentPort. The composition root decides to use ProviderPaymentAdapter and how ProviderClient is configured.

~~~mermaid
flowchart TD
    A["Spring Application"]
    B["Composition Root / Configuration"]
    C["CheckoutService"]
    D["PaymentPort"]
    E["ProviderPaymentAdapter"]
    F["ProviderClient"]
    G["External Payment API"]
    A --> B
    B --> C
    B --> E
    B --> F
    C --> D
    D -. "implemented by" .-> E
    E --> F
    F --> G
~~~

The composition root is the legitimate place to know about concrete implementations. If CheckoutService instantiates ProviderPaymentAdapter itself, assembly details have entered business code and reduced substitutability.

### 1.1. Why Do We Need a Single Assembly Point?

An application has many mutually dependent objects. If each class creates its own dependencies, the object graph becomes fragmented:

~~~java
public class CheckoutService {
    private final PaymentPort paymentPort =
        new ProviderPaymentAdapter(new ProviderClient("https://pay.example"));
}
~~~

This class knows the concrete adapter, concrete client, endpoint, initialization details, and possibly credentials or timeouts. When changing providers or environment settings, Checkout code must change even though checkout policy has not changed.

With a composition root, Checkout simply declares its need:

~~~java
public class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }
}
~~~

A configuration at the edge creates ProviderPaymentAdapter and passes it into CheckoutService. Business policy does not need to know which implementation is chosen.

### 1.2. The Composition Root Is Not for Business Logic

The composition root is responsible for:

- selecting implementations;
- creating and configuring clients;
- connecting ports to adapters;
- managing bean scopes and lifecycles;
- selecting configuration by environment;
- setting up infrastructure decorators or proxies.

It should not decide which order is confirmed, whether a customer qualifies for a refund, what price applies, or how a business workflow transitions states. Those decisions belong to domain or application services.

### 1.3. Spring ApplicationContext Is a Container, Not a Business API

The Spring IoC container manages beans and the dependency graph. Application classes should receive dependencies via constructors or abstractions. They do not need to know ApplicationContext exists.

When a service receives PaymentPort via its constructor, the dependency is visible in the signature and easy to test. When the service calls context.getBean(PaymentPort.class), the dependency is hidden inside the method body and the class becomes a component-lookup site.

## 2. How Does Spring Manage Beans?

A bean is an object instantiated, configured, and managed by the Spring IoC container. The container builds the dependency graph based on metadata from component scanning, **@Configuration**, **@Bean**, auto-configuration, and other bean registration mechanisms.

### 2.1. Constructor Injection

Constructor injection passes required dependencies through the constructor:

~~~java
@Service
public class CheckoutService {
    private final PaymentPort paymentPort;
    private final OrderRepository orderRepository;

    public CheckoutService(
            PaymentPort paymentPort,
            OrderRepository orderRepository) {
        this.paymentPort = paymentPort;
        this.orderRepository = orderRepository;
    }
}
~~~

Advantages:

- required dependencies are immediately visible in the object creation API;
- fields can be final;
- objects cannot be created in a state missing dependencies;
- unit tests can pass fakes directly;
- reduces the risk of dependencies changing after initialization.

With a single constructor, Spring can automatically use that constructor without needing **@Autowired** on the constructor in modern Spring versions.

### 2.2. @Component and Stereotype Annotations

Spring can discover classes via component scanning:

~~~java
@Service
public class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }
}
~~~

Common stereotypes:

- **@Component:** general-purpose Spring component;
- **@Service:** component belonging to the application/service layer;
- **@Repository:** data access component, eligible to participate in exception translation;
- **@Controller** or **@RestController:** component receiving HTTP requests.

These annotations mark classes for Spring discovery. They do not solve dependency design on their own. A class annotated with @Service can still tightly depend on an SDK, static singleton, or another module's database schema.

### 2.3. @Configuration and @Bean

When control over object creation is needed, use explicit configuration:

~~~java
@Configuration(proxyBeanMethods = false)
public class PaymentConfiguration {

    @Bean
    ProviderClient providerClient(PaymentProperties properties) {
        return new ProviderClient(
            properties.baseUrl(),
            properties.connectTimeout(),
            properties.readTimeout()
        );
    }

    @Bean
    PaymentPort paymentPort(
            ProviderClient providerClient,
            PaymentProperties properties) {
        return new ProviderPaymentAdapter(
            providerClient,
            properties.merchantAccount()
        );
    }
}
~~~

A @Bean method describes how to create a bean and can receive dependencies from the container via parameters. This fits third-party libraries without @Component, implementations needing special constructors, adapters requiring explicit configuration, multiple implementations chosen by environment, or cases where you want the composition root to show the dependency graph directly.

**@Configuration(proxyBeanMethods = false)** is suitable when bean methods receive dependencies via parameters instead of calling other @Bean methods directly. This avoids relying on proxy mechanisms to guarantee the same instance.

### 2.4. Choosing @Component vs. @Bean

| Case | Usually suitable choice |
|---|---|
| Application-owned, simple, self-describing class | @Component, @Service, @Repository |
| Third-party library class | @Bean |
| Needs configuration or a special factory passed in | @Bean |
| Needs implementation chosen by profile/condition | @Bean or conditional configuration |
| Want wiring clearly visible at the composition root | @Configuration + @Bean |
| Business class needing dependencies | Constructor injection, without self-creating beans |

There is no requirement to use a single style across the entire application. What matters is knowing where beans are registered and keeping dependency instantiation from leaking into business logic.

## 3. Wiring Ports and Adapters

In a ports-and-adapters architecture, the application layer defines the abstractions it needs; adapters at the edge implement those abstractions using specific technologies.

### 3.1. Defining Ports at the Application/Domain Boundary

~~~java
public interface PaymentPort {
    AuthorizationResult authorize(PaymentAuthorization request);
    CaptureResult capture(AuthorizationId authorizationId, Money amount);
}
~~~

Types like PaymentAuthorization, AuthorizationResult, AuthorizationId, and Money belong to the application contract. Request or response types from a provider's SDK should not appear in this signature.

### 3.2. Implementation in the Adapter

~~~java
public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;
    private final ProviderCustomerMapper customerMapper;

    public ProviderPaymentAdapter(
            ProviderClient client,
            ProviderCustomerMapper customerMapper) {
        this.client = client;
        this.customerMapper = customerMapper;
    }

    @Override
    public AuthorizationResult authorize(PaymentAuthorization request) {
        ProviderRequest providerRequest = new ProviderRequest(
            customerMapper.toProviderId(request.customerId()),
            toMinorUnits(request.amount()),
            request.amount().currency()
        );

        ProviderResponse response = client.authorize(providerRequest);
        return ProviderPaymentMapper.toApplicationResult(response);
    }
}
~~~

The adapter knows ProviderClient and provider types. CheckoutService does not know them.

### 3.3. Wiring in the Composition Root

~~~java
@Configuration(proxyBeanMethods = false)
public class PaymentConfiguration {

    @Bean
    ProviderCustomerMapper providerCustomerMapper(
            CustomerReferenceRepository references) {
        return new ProviderCustomerMapper(references);
    }

    @Bean
    PaymentPort paymentPort(
            ProviderClient client,
            ProviderCustomerMapper mapper) {
        return new ProviderPaymentAdapter(client, mapper);
    }
}
~~~

The container supplies the PaymentPort implementation to CheckoutService. If switching to SandboxPaymentAdapter or another provider is needed, changes stay concentrated in configuration or the integration module.

### 3.4. Dependency Direction

~~~mermaid
flowchart LR
    A["Application Service"]
    P["PaymentPort"]
    D["Provider Adapter"]
    S["Provider SDK"]
    A --> P
    D -. "implements" .-> P
    D --> S
~~~

The application depends on the abstraction. The adapter depends on the abstraction and external technology. The composition root knows both in order to wire them together.

### 3.5. Do Not Place Ports in SDK Packages

If PaymentPort is defined inside the provider adapter package, the application must import the implementation package to obtain the abstraction. That inverts the dependency direction.

Place ports near the consuming side or inside an application module that owns the contract. Adapters import the port and supply implementations. Package placement should reflect ownership and dependency direction.

## 4. Clear and Readable Bean Configuration

A good composition root makes it clear which implementations are used and how dependencies are constructed.

### 4.1. One Configuration per Area of Responsibility

Configuration can be split by adapter or module:

~~~text
configuration/
    ApplicationConfiguration.java
    PaymentConfiguration.java
    PersistenceConfiguration.java
    MessagingConfiguration.java
    SecurityConfiguration.java
~~~

PaymentConfiguration should assemble only payment components. It does not need to know how every repository is created or how application-wide security is configured.

Separating by responsibility helps review changes and test contexts within a focused scope.

### 4.2. Avoid Scattered Bean Configuration Without Conventions

If beans are simultaneously registered via component scan, @Import, factories, and auto-configuration without clarity, multiple beans of the same type may appear, unintended implementations may be chosen, environment configs may override one another, test contexts may diverge from production contexts, and it becomes hard to trace where beans originate.

Establish conventions: which beans use component scanning, which beans are created in configuration classes, which packages are scanned, and where implementations are selected.

### 4.3. Do Not Call @Bean Methods Like Arbitrary Factories

In default proxied @Configuration, calls between @Bean methods are intercepted by the container to return the managed bean instance. With proxyBeanMethods = false, calling a Java method directly can create a new instance.

A clearer design receives dependencies via parameters:

~~~java
@Configuration(proxyBeanMethods = false)
class AppConfiguration {
    @Bean
    ProviderClient providerClient(PaymentProperties properties) {
        return new ProviderClient(properties.baseUrl());
    }

    @Bean
    PaymentPort paymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

Do not manually call providerClient(properties) from the paymentPort method. Let the container resolve the dependency.

### 4.4. Avoid Oversized Configuration Classes

A single configuration class declaring hundreds of beans from multiple bounded contexts becomes hard to read and turns into a bottleneck for every change. Split it into small configuration classes, then import them at the application entry point.

However, do not create one configuration file per bean. Split by groups of responsibility and deployment boundaries.

## 5. Binding Configuration with @ConfigurationProperties

Values that vary by environment such as endpoints, timeouts, secret names, or retry limits should not be hard-coded inside application services.

### 5.1. Defining Typed Properties

Example using a record:

~~~java
@ConfigurationProperties(prefix = "app.payment")
public record PaymentProperties(
    URI baseUrl,
    Duration connectTimeout,
    Duration readTimeout,
    String merchantAccount,
    String apiKeySecretName
) {}
~~~

Enable binding:

~~~java
@Configuration
@EnableConfigurationProperties(PaymentProperties.class)
public class PaymentConfiguration {
    // bean definitions
}
~~~

Or use @ConfigurationPropertiesScan at the application entry point if the project organizes scanning by convention.

### 5.2. Configuration in application.yml

~~~yaml
app:
  payment:
    base-url: https://sandbox.payment.example
    connect-timeout: 500ms
    read-timeout: 2s
    merchant-account: demo-merchant
    api-key-secret-name: payment/api-key
~~~

The values above are illustrative. Real secrets should be retrieved from a secret manager or environment security mechanism; never store real credentials in the repository.

### 5.3. Validate Configuration at Startup

Misconfiguration should cause the application to fail fast before receiving traffic:

~~~java
@ConfigurationProperties(prefix = "app.payment")
@Validated
public record PaymentProperties(
    @NotNull URI baseUrl,
    @NotNull Duration connectTimeout,
    @NotNull Duration readTimeout,
    @NotBlank String merchantAccount,
    @NotBlank String apiKeySecretName
) {
    @AssertTrue(message = "timeouts must be positive")
    public boolean isTimeoutsPositive() {
        return connectTimeout != null
            && readTimeout != null
            && !connectTimeout.isNegative()
            && !connectTimeout.isZero()
            && !readTimeout.isNegative()
            && !readTimeout.isZero();
    }
}
~~~

Depending on the Spring Boot version and validation provider, add the appropriate validation dependency. Validation should check both individual values and relationships between values.

### 5.4. Separate Configuration from Secrets

Do not store real API keys in application.yml. Instead, configure secret names or use secret manager integrations. Adapters obtain credentials from a responsible infrastructure component and never leak secrets into business DTOs, logs, or public exceptions.

### 5.5. Configuration Is Not Arbitrary Business Policy

Timeouts, endpoints, and pool sizes are operational configuration. Business thresholds such as maximum payment attempts or refund limits may be domain policies, even if adjustable via configuration. Determine who owns the meaning and validation rules of each value.

## 6. Profiles and Selecting Implementations by Environment

Spring Profiles allow registering beans or configurations only in certain environments. This is commonly used to choose real, sandbox, or fake adapters in tests.

### 6.1. @Profile for Implementations

~~~java
@Configuration(proxyBeanMethods = false)
@Profile("payment-sandbox")
class SandboxPaymentConfiguration {
    @Bean
    PaymentPort paymentPort(SandboxPaymentClient client) {
        return new SandboxPaymentAdapter(client);
    }
}
~~~

Production may have a different configuration:

~~~java
@Configuration(proxyBeanMethods = false)
@Profile("payment-provider")
class ProviderPaymentConfiguration {
    @Bean
    PaymentPort paymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

Only one active configuration should supply PaymentPort in a given context. If no profile matches or multiple profiles register the same bean indiscriminately, the application may fail to start or select the wrong implementation.

### 6.2. Profiles Are Not Authorization Mechanisms

Profiles select configuration at startup; they do not replace authorization. Do not rely on a profile being inactive to protect endpoints or sensitive data.

### 6.3. Do Not Default to Fakes in Production

A fake or no-op adapter can be useful in tests, demos, or local development. Production configuration should fail fast when a required implementation is missing rather than silently using a fake that leaves payments or persistence unexecuted.

### 6.4. Use Properties or Conditions When Selecting by Configuration

@ConditionalOnProperty can register a bean based on a property:

~~~java
@Configuration(proxyBeanMethods = false)
class PaymentAdapterConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "app.payment",
        name = "provider",
        havingValue = "acme"
    )
    PaymentPort acmePaymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

The value of app.payment.provider should be validated and restricted to supported values. Do not use arbitrary strings to load classes or instantiate implementations via uncontrolled reflection.

## 7. Multiple Beans for the Same Interface: @Qualifier and @Primary

An application may have multiple implementations of the same port: live provider, sandbox, fake, or multiple regional adapters.

### 7.1. The Multiple-Candidate Problem

~~~java
@Component
class CardPaymentAdapter implements PaymentPort { ... }

@Component
class WalletPaymentAdapter implements PaymentPort { ... }
~~~

If a service accepts PaymentPort, Spring does not know which bean to pick without a disambiguation rule. The context can fail with NoUniqueBeanDefinitionException.

### 7.2. Using @Qualifier

~~~java
@Configuration(proxyBeanMethods = false)
class PaymentConfiguration {
    @Bean
    @Qualifier("card")
    PaymentPort cardPaymentPort(CardProviderClient client) {
        return new CardPaymentAdapter(client);
    }

    @Bean
    @Qualifier("wallet")
    PaymentPort walletPaymentPort(WalletClient client) {
        return new WalletPaymentAdapter(client);
    }
}
~~~

Callers specify the selection explicitly:

~~~java
public CheckoutService(@Qualifier("card") PaymentPort paymentPort) {
    this.paymentPort = paymentPort;
}
~~~

If selecting the provider is a runtime business decision, do not inject a single fixed bean and let the service probe the container itself. Inject a well-defined registry or factory with an API matching the need, or design a port responsible for routing.

### 7.3. Using @Primary

@Primary marks a preferred bean when multiple candidates of the same type exist:

~~~java
@Bean
@Primary
PaymentPort defaultPaymentPort(ProviderClient client) {
    return new ProviderPaymentAdapter(client);
}
~~~

This is appropriate when there is a clear default implementation. Do not use @Primary to hide the fact that the system has multiple implementations that callers must distinguish semantically.

### 7.4. Avoid Cryptic Bean Names Based on Unclear Details

Qualifier names should reflect meaningful roles or choices, such as primaryPayment, regionalPayment, or sandboxPayment. Avoid generic names like service1 or impl2.

If an interface has multiple implementations because they serve different capabilities, consider splitting the port by role instead of bundling everything into one large interface.

## 8. Factories and Strategies for Runtime Implementation Selection

Some systems choose adapters based on tenant, payment method type, or region. Selection should be expressed through a meaningful abstraction rather than a Service Locator.

### 8.1. Factory with an Explicit Contract

~~~java
public interface PaymentPortResolver {
    PaymentPort forAccount(PaymentAccountId accountId);
}
~~~

The resolver implementation can receive a set of adapters injected by Spring:

~~~java
@Component
public class DefaultPaymentPortResolver implements PaymentPortResolver {
    private final Map<String, PaymentPort> providers;
    private final PaymentAccountRegistry accounts;

    public DefaultPaymentPortResolver(
            Map<String, PaymentPort> providers,
            PaymentAccountRegistry accounts) {
        this.providers = providers;
        this.accounts = accounts;
    }

    @Override
    public PaymentPort forAccount(PaymentAccountId accountId) {
        String provider = accounts.providerFor(accountId);
        PaymentPort port = providers.get(provider);
        if (port == null) {
            throw new UnsupportedPaymentProvider(provider);
        }
        return port;
    }
}
~~~

This example illustrates a contract-backed factory. In a real application, map keys should be managed explicitly, provider names must be validated, and returning a port with suitable state/lifecycle considerations must be accounted for. For stateless singleton adapters, the registry can hold singleton beans.

### 8.2. Do Not Turn a Factory into a Generic Service Locator

A good factory provides one specific decision: selecting a PaymentPort for a PaymentAccountId. A generic Service Locator lets callers request any bean by type or name, hiding dependencies and widening access to the container.

An API like getBean(Class<T>) should not appear in application services.

### 8.3. When to Use Strategy?

Strategy fits when multiple algorithms or providers fulfill the same contract and choosing among them is a meaningful part of the use case. Spring can instantiate strategies as multiple beans and a selector chooses the implementation based on input data.

There is no need for Strategy when there is only one implementation and no reason to vary. Avoid creating abstractions merely to wrap a single class without creating a useful boundary.

## 9. Bean Scopes and Lifecycles

Spring creates beans as singletons within an ApplicationContext by default. A singleton is one shared instance per context, not one instance across the entire cluster or every JVM.

### 9.1. Singleton

Suitable for stateless services, adapters, and thread-safe clients:

~~~java
@Service
public class CheckoutService {
    private final PaymentPort paymentPort;
    // immutable dependencies and stateless behavior
}
~~~

Singleton beans should not hold per-request data or per-user mutable state if multiple requests can access them concurrently.

### 9.2. Prototype

Prototype creates a new instance each time the container resolves the bean under the corresponding mechanism. However, injecting a prototype directly into a singleton typically retrieves only one instance when the singleton is created. If a fresh instance is needed per operation, use ObjectProvider, a factory, or an intentional provider abstraction.

### 9.3. Request and Session Scopes

Web applications can use request/session scope for data tied to an HTTP request or session lifecycle. Do not pass a request-scoped object into a singleton in a way that retains it past its lifecycle. Spring offers proxies or providers for some cases, but the design must account for concurrency and boundaries.

### 9.4. Lifecycle Callbacks

Spring supports callbacks such as @PostConstruct, @PreDestroy, InitializingBean, DisposableBean, or configured destroy methods.

Example:

~~~java
@Bean(destroyMethod = "close")
ProviderClient providerClient(PaymentProperties properties) {
    return new ProviderClient(properties.baseUrl());
}
~~~

If a client manages connection pools or threads, it must close properly when the application context shuts down. Do not let application services manage the lifecycle of SDK clients when they only use PaymentPort.

### 9.5. Avoid Mutable Singletons

Dangerous example:

~~~java
@Component
class CurrentTenantContext {
    private String tenantId;

    void setTenant(String tenantId) {
        this.tenantId = tenantId;
    }
}
~~~

If concurrent requests share the same singleton, one request's tenant can overwrite another's. Pass context via parameters, use a request-safe context abstraction, or apply appropriate context propagation mechanisms.

## 10. Avoiding Service Locator and ApplicationContext in Business Logic

A Service Locator is an object that components call to look up dependencies when needed. It hides dependencies instead of declaring them explicitly.

### 10.1. Service Locator Example

~~~java
@Service
public class CheckoutService {
    private final ApplicationContext context;

    public CheckoutService(ApplicationContext context) {
        this.context = context;
    }

    public void checkout(OrderId orderId) {
        PaymentPort payment = context.getBean(PaymentPort.class);
        // business operation
    }
}
~~~

CheckoutService's signature shows only that it depends on ApplicationContext. Readers cannot tell it needs PaymentPort, and it might look up several other beans depending on execution branches.

### 10.2. Constructor Injection Makes Dependencies Visible

~~~java
@Service
public class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }
}
~~~

The dependency is visible right in the constructor. Unit tests can pass a fake without starting Spring.

### 10.3. When Is ApplicationContext Acceptable?

Some infrastructure integrations, framework extensions, plugin loaders, or bootstrap code may need to interact with the container. When necessary, keep it at the edge and wrap it in a narrow abstraction. Do not pass ApplicationContext into domain objects or application services so they can look up dependencies themselves.

### 10.4. Avoid Static Access to Beans

A utility class storing a static ApplicationContext and exposing getBean() is still a Service Locator, even with shorter syntax. It creates hidden dependencies, makes tests hard to isolate, and ties objects to global state.

## 11. Environment-Specific Configuration Without Leaking Policy

An application may run in local, test, staging, and production environments. Infrastructure configuration can differ while business contracts stay the same.

### 11.1. Separating Base and Profile Configuration

~~~yaml
# application.yml
app:
  payment:
    connect-timeout: 500ms
    read-timeout: 2s
~~~

~~~yaml
# application-local.yml
app:
  payment:
    base-url: http://localhost:9090
    merchant-account: local
~~~

~~~yaml
# application-prod.yml
app:
  payment:
    base-url: https://payment.example
    merchant-account: production
~~~

Production secrets should be injected from a secret manager or secure environment.

### 11.2. Avoid Unclear Mutually Exclusive Profiles

If payment-sandbox and payment-prod are both active, two PaymentPort beans may appear together. Define mutually exclusive profiles, validate configuration, use conditions on a single clear property, test contexts for each critical profile, and fail fast if there is not exactly one implementation.

### 11.3. Do Not Put Business Modes Only in Profiles

Profiles are startup configuration choices. If one tenant has a different payment policy from another tenant, profiles do not fit because a single process can serve multiple tenants. Express policy or account selection through a contracted domain/configuration registry, and keep provider details in adapters.

## 12. Auto-Configuration and Module Boundaries

Spring Boot auto-configuration can create beans based on classpath, properties, and conditions. It makes library integration convenient, yet can also make the composition root harder to observe if it is unclear which beans are registered.

### 12.1. When to Use Auto-Configuration?

Suitable for integration libraries wanting to provide defaults, starters reused across applications, beans created only when needed classes or properties are present, and configuration meant to be intentionally overridable.

### 12.2. Explicit Conditions

Annotations such as @ConditionalOnClass, @ConditionalOnMissingBean, and @ConditionalOnProperty help constrain when configuration applies.

Example:

~~~java
@Configuration(proxyBeanMethods = false)
@ConditionalOnClass(ProviderClient.class)
@ConditionalOnProperty(
    prefix = "app.payment",
    name = "enabled",
    havingValue = "true"
)
class ProviderPaymentAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean(PaymentPort.class)
    PaymentPort paymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

This is an illustrative example. In a real starter, clearly specify packages, auto-configuration metadata per Spring Boot version, and how users override beans.

### 12.3. Do Not Let Auto-Configuration Replace Architecture

Auto-configuration can create beans technically correctly, but it cannot decide which port belongs to which module or which policy must be protected. Applications still need a composition root and ownership rules.

### 12.4. Module Configuration

A module can provide its own configuration class:

~~~java
@Configuration(proxyBeanMethods = false)
public class PaymentModuleConfiguration {
    // beans owned by payment integration module
}
~~~

The application entry point imports module configurations:

~~~java
@SpringBootApplication
@Import({
    PaymentModuleConfiguration.class,
    PersistenceModuleConfiguration.class
})
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
~~~

This makes the composition root explicitly show the assembled modules. In projects using component scanning, control base packages to avoid accidentally scanning wrong adapters or test configurations.

## 13. Testing the Composition Root and Bean Configuration

Unit tests and Spring context tests verify different aspects.

### 13.1. Unit Testing Application Services Without Spring

~~~java
class CheckoutServiceTest {
    @Test
    void authorizesPaymentThroughPort() {
        FakePaymentPort payment = new FakePaymentPort();
        CheckoutService service = new CheckoutService(payment);

        service.checkout(sampleOrder());

        assertThat(payment.authorizedOrders())
            .contains(sampleOrder().id());
    }
}
~~~

This test proves CheckoutService depends on PaymentPort and can run with a fake. It does not check whether Spring registered the right bean.

### 13.2. Context Tests for Wiring

~~~java
@SpringBootTest
class PaymentConfigurationTest {
    @Autowired
    ApplicationContext context;

    @Test
    void registersPaymentPort() {
        assertThat(context.getBean(PaymentPort.class))
            .isInstanceOf(ProviderPaymentAdapter.class);
    }
}
~~~

Tests should use suitable test configuration and avoid calling real APIs. ProviderClient can be replaced with a fake or test bean.

### 13.3. Profile-Based Tests

~~~java
@SpringBootTest
@ActiveProfiles("payment-sandbox")
class SandboxPaymentConfigurationTest {
    @Autowired
    PaymentPort paymentPort;

    @Test
    void usesSandboxAdapter() {
        assertThat(paymentPort)
            .isInstanceOf(SandboxPaymentAdapter.class);
    }
}
~~~

Add production configuration tests or context runner tests to catch missing beans or multiple beans of the same type.

### 13.4. Testing Properties Validation

Start the context with a negative timeout, missing endpoint, or unsupported provider and verify that the application fails fast. Do not wait until the first request to discover misconfiguration.

### 13.5. Architecture Tests

ArchUnit or equivalent tools can verify that the domain does not import Spring, the application does not import provider SDKs, adapters can depend on application ports, and the domain does not depend on infrastructure.

Illustrative example with ArchUnit:

~~~java
@AnalyzeClasses(packages = "com.example")
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule domainMustNotDependOnSpring =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("org.springframework..");
}
~~~

Specific rules must match the project's packages and architecture.

### 13.6. Context Tests Do Not Replace Unit Tests

@SpringBootTest starts a full context, which can be slow and tie tests to many configurations. Use unit tests for logic, context tests for wiring, slice tests for a specific framework area, and integration tests for external boundaries.

## 14. Common Mistakes

### 14.1. Creating Dependencies Inside Services

new ProviderClient() inside an application service leaks implementation and configuration. Create clients at the composition root and inject via ports.

### 14.2. Injecting ApplicationContext into Business Logic

A service calling getBean() hides dependencies and turns the container into a Service Locator. Use constructor injection or a factory with a concrete contract.

### 14.3. Using Field Injection That Hides Dependencies

~~~java
@Autowired
private PaymentPort paymentPort;
~~~

Field injection allows objects to exist before fields are populated and forces unit tests to use reflection or Spring. Prefer constructor injection for required dependencies.

### 14.4. Using @Primary to Hide Ambiguity

When multiple implementations carry different semantics, picking a default can mask design flaws. Use explicit qualifiers or a contracted resolver, or split the port.

### 14.5. Production Configuration Silently Using Fakes

A no-op or sandbox adapter can cause the system to report success while performing no real work. Production requires mandatory configuration and must fail fast if missing.

### 14.6. Putting Infrastructure Configuration into the Domain

The domain should not receive URLs, API keys, SDK clients, or connection pools. Infrastructure configuration belongs to adapters and the composition root.

### 14.7. Singletons Holding Per-Request State

Mutable singleton beans can cause race conditions and data leaks between requests. Use immutable dependencies, pass context via parameters, or use an appropriate scope.

### 14.8. Overusing Profiles

Profiles fit startup selection, not per-tenant or per-request decisions. Use contracted policies/factories when selection happens at runtime.

### 14.9. Overly Fragmented Bean Configuration

Registering beans without conventions makes it hard to know which implementation is used. Group configuration by module and test the context.

### 14.10. Letting Application Services Depend Unnecessarily on Spring Annotations

Some applications accept @Service in the application layer for component scanning. However, domain models and core logic should avoid framework dependencies when unnecessary. Plain Java classes can be registered via @Bean when greater module independence is needed.

## 15. Process for Designing a Composition Root

When adding an adapter or swapping an implementation in a Spring application:

1. **Identify callers and needs:** what capability does the application service require?
2. **Define the port:** use application-owned types and semantics.
3. **Create the adapter:** implement the port and isolate SDKs/protocols.
4. **Determine bean ownership:** which classes use component scanning, and which need @Bean.
5. **Create configuration properties:** endpoints, timeouts, limits, and secret references.
6. **Validate configuration:** fail fast when values are missing or invalid.
7. **Wire at the composition root:** create clients, mappers, adapters, and inject ports.
8. **Select implementations:** profiles, conditions, qualifiers, or resolvers per real need.
9. **Define lifecycle/scope:** stateless singletons, resource cleanup, and appropriate contexts.
10. **Test:** unit tests, context tests, profile tests, property validation, and architecture tests.
11. **Observe startup:** confirm beans register properly with no ambiguous dependencies.
12. **Review changes:** application/domain layers need not know about the new implementation.

## 16. Review Checklist

Before approving a Spring configuration, ask:

- [ ] Does the composition root clearly show where implementations are selected?
- [ ] Do application services receive dependencies via constructors?
- [ ] Do ports belong to application contracts without using SDK types?
- [ ] Are adapters the only place that knows provider details?
- [ ] Are beans registered clearly via component scan or @Bean?
- [ ] Are configuration classes grouped by responsibility?
- [ ] Are properties typed, validated, and free of real secrets in the repository?
- [ ] Do profiles/conditions select exactly one required implementation?
- [ ] Are multiple beans of the same type resolved using qualifiers or clear rules?
- [ ] Does runtime selection use a specific factory/resolver instead of a Service Locator?
- [ ] Do bean scopes and lifecycles match thread-safety and resource requirements?
- [ ] Is business code free of ApplicationContext or static bean lookups?
- [ ] Are there context tests for wiring and architecture tests for dependency direction?
- [ ] Does production fail fast when configuration or implementations are missing?

## 17. Key Takeaways

- The composition root is the centralized place that assembles concrete implementations into the application's dependency graph.
- The Spring IoC container manages beans; application services should receive abstractions via constructors rather than looking up beans themselves.
- @Component fits scanned application classes; @Bean fits explicit object creation and configuration, especially for external libraries.
- Ports belong to application contracts; adapters implement ports and keep SDK/protocol details at the edge.
- @ConfigurationProperties provides typed, validated configuration; secrets must be managed by security mechanisms.
- @Profile, conditions, @Qualifier, and @Primary are bean-selection tools requiring clear rules and tests.
- Contract-backed factories can select implementations at runtime; ApplicationContext lookup in business logic is a Service Locator.
- Bean scopes and lifecycles affect concurrency safety and resource management.
- Unit tests verify logic; context tests verify wiring; architecture tests protect dependency direction.

When the composition root keeps instantiation and implementation selection at the edge of the application, business components only need to know collaboration contracts. Teams can swap adapters, SDKs, or deployment configurations without pushing wiring decisions into individual services.
