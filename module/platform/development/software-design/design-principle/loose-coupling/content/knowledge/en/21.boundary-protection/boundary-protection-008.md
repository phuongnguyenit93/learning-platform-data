# Recognizing the Limits of Static Analysis for Hidden Dependencies

Static analysis detects many dependency relationships without running the application. Tools can find imports, method calls, shared data types, dependencies in build files, package dependency cycles, or architectural rule violations. These signals are very useful when evaluating coupling between components.

However, a system can depend on another component without source code showing a direct call. Dependencies can be selected through reflection, dependency injection, configuration, class names in files, service locators, plugins, runtime data, shared databases, message brokers, or assumptions about temporal ordering. Some dependencies appear only when running with specific profiles, tenants, feature flags, or data.

**Static analysis observes only relationships that can be inferred from source code and the inputs the tool understands; it does not prove all runtime behavior or eliminate hidden dependencies.** This lesson helps recognize what static analysis can and cannot conclude, understand false positives and false negatives, combine static analysis with runtime testing and observability, and build an appropriate boundary-protection workflow for loose coupling design.

## 1. What Does Static Analysis Observe?

Static analysis examines source code, bytecode, configuration, or dependency graphs without executing real business flows. Depending on the tool, it can detect:

- module A importing a package from module B;
- class A calling a method on class B;
- an interface having multiple implementations;
- direct or transitive build dependencies;
- dependency cycles between packages or modules;
- a domain class depending on a framework;
- internal data types exposed in a public API;
- package placement or layering rule violations;
- a dependency with an incompatible version or license.

For example, an architecture rule can forbid the application layer from importing a payment SDK:

~~~java
@ArchTest
static final ArchRule applicationMustNotDependOnProviderSdk =
    noClasses()
        .that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAPackage("com.vendor.payment..");
~~~

If application source code imports a class from the SDK, the rule can catch it. This is a useful check to keep SDKs at integration boundaries.

### 1.1. Static Dependency Graph

A common model is a directed graph:

- nodes represent modules, packages, classes, or artifacts;
- edges represent relationships such as imports, function calls, inheritance, implementations, or declared dependencies.

~~~mermaid
flowchart LR
    A["Checkout Application"]
    P["Payment Port"]
    D["Provider Adapter"]
    S["Provider SDK"]
    A --> P
    D --> P
    D --> S
~~~

The graph shows Checkout depending on Payment Port, while the adapter depends on the SDK. It helps check dependency direction and catch unwanted connections.

### 1.2. Static Graphs Are Not Complete Runtime Graphs

Runtime graphs can differ because:

- implementations are selected by configuration;
- classes are loaded via reflection;
- plugins are discovered from directories or registries;
- calls are routed through proxies;
- a message triggers a consumer in another process;
- data determines which module or tenant is invoked;
- an external service is only called under rare conditions.

Therefore, static analysis results are an approximate model of inferable relationships, not proof that every execution path has been found.

## 2. Explicit Dependencies and Hidden Dependencies

Explicit dependencies appear in code structure or method signatures. Hidden dependencies exist in behavior, configuration, or resources that callers need to know to function, yet cannot see directly from the API.

### 2.1. Explicit Dependencies

Example:

~~~java
public class CheckoutService {
    private final PaymentGateway paymentGateway;

    public CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }
}
~~~

The dependency is declared in the constructor. Readers and analysis tools can infer that `CheckoutService` needs `PaymentGateway`.

### 2.2. Hidden Dependencies via Service Locator

~~~java
public class CheckoutService {
    public void checkout(Order order) {
        PaymentGateway gateway =
            ServiceRegistry.get(PaymentGateway.class);
        gateway.capture(order.payment());
    }
}
~~~

The constructor does not show `PaymentGateway`. If a tool does not understand `ServiceRegistry` or cannot resolve the registry, the dependency graph will miss the edge from `CheckoutService` to `PaymentGateway`.

A rule searching for `ServiceRegistry` calls can detect the lookup point, yet still may not know which actual implementation will be returned.

### 2.3. Dependencies via Configuration

~~~yaml
payment:
  adapter-class: com.example.payment.ProviderPaymentAdapter
~~~

~~~java
Class<?> type = Class.forName(properties.adapterClass());
Object adapter = type.getDeclaredConstructor().newInstance();
~~~

The class name comes from configuration. A tool analyzing only source code may see reflection without knowing the class value in production, or know only the value in one supplied configuration file.

### 2.4. Dependencies via Data

A service may read a `provider_code` field from the database and then pick a handler:

~~~java
String provider = accountRepository.providerCode(accountId);
PaymentHandler handler = handlers.get(provider);
handler.capture(request);
~~~

The dependency depends on stored data. If the database holds an unregistered provider code or a handler present only in production, static analysis struggles to prove actual paths.

## 3. Critical Limitations of Static Analysis

Not all tools have the same capabilities. A compiler, dependency scanner, architecture test, call graph analyzer, and security analyzer observe different kinds of information. Understand the scope before interpreting results.

### 3.1. Reflection and Dynamic Class Loading

Reflection lets programs look up classes, constructors, or methods at runtime. Class names can come from:

- properties or YAML files;
- databases;
- environment variables;
- plugin descriptors;
- module names;
- user- or tenant-supplied data.

A tool may detect `Class.forName` calls, yet not know every class name that might be passed in. Call graphs can miss edges or generate too many speculative edges.

### 3.2. Dependency Injection and Containers

With Spring or another DI container, interface-to-implementation wiring can be driven by:

- component scanning;
- `@Bean` configuration;
- `@Profile`;
- `@Conditional`;
- `@Qualifier`;
- factory methods;
- auto-configuration;
- configuration imports;
- runtime properties.

An annotation-aware tool can infer many static wirings. However, the final choice may change depending on profiles, classpath, properties, or environment. If a tool analyzes only one configuration set, conclusions hold only for that set.

### 3.3. Proxies and Dynamic Dispatch

Calling through an interface does not uniquely identify one implementation:

~~~java
PaymentPort paymentPort;
paymentPort.capture(request);
~~~

The implementation could be a real adapter, fake, decorator, transactional proxy, or security proxy. Static analysis can find classes implementing the interface, yet may not always know which bean is selected in the running context.

Dynamic dispatch, inheritance, generics, and method references also complicate call graphs. Tools may miss a call path or assume many paths that never actually execute.

### 3.4. Environment Configuration and Feature Flags

A service may call Provider A in staging yet Provider B in production. Feature flags can activate code paths for only one group of tenants. Environment variables can change endpoints or toggle adapters.

Analysis on a source tree cannot know all runtime values on its own. Without actual configuration supplied, tools can only report potential choices.

### 3.5. Late-Loaded Plugins and Extensions

An application may discover plugins from a folder, `ServiceLoader`, module path, or registry. New plugins installed after build time are absent from the source tree the static analyzer scans.

Consequently, build-time dependency graphs cannot fully represent components that may participate at runtime.

### 3.6. Network Communication and Message Brokers

Static analysis of the Order repository may see code publishing `OrderConfirmed`. It may not know all consumers living in other repositories, partner systems, or separately deployed workers.

A message topic, HTTP endpoint, or webhook is a communication contract. Producer-consumer relationships generally must be traced via schema registries, API catalogs, deployment configs, tracing, or contract tests.

### 3.7. Databases and Shared Schemas

A service might not import another service's source code yet still query tables owned by that service directly. Static analysis can find SQL literals in a repository, yet struggles to see:

- dynamically built SQL;
- stored procedures or views;
- queries in migrations or jobs outside the repository;
- consumers using BI tools;
- ORM-generated queries;
- semantic dependencies on a column or status value.

Data dependencies can exist without any imports or direct code calls.

### 3.8. Temporal Ordering and Lifecycles

A component may assume:

- another job has already run;
- a cache has already been warmed;
- a message has already been processed;
- database migrations have already completed;
- a singleton has already been initialized;
- a listener has already registered;
- a state has already been updated before the call.

This is temporal coupling. Static analysis can find some initialization calls or callbacks, yet struggles to prove complete ordering in asynchronous, multithreaded, and distributed systems.

### 3.9. External Resources and State

Dependencies can reside in:

- file paths;
- network ports;
- environment variables;
- secret managers;
- cloud buckets;
- queues;
- clocks;
- random seeds;
- process singletons;
- provider rate limits.

An import-analysis tool cannot identify every shared-resource or lifecycle relationship.

### 3.10. Generated Code and Native Boundaries

Generated code, annotation processors, bytecode weaving, JNI, native libraries, and dynamically loaded code can create relationships not obvious in source files being read. Analyze built artifacts and corresponding configs when those paths matter.

## 4. False Negatives: Real Dependencies Missed by Tools

False negatives happen when a dependency or violation exists yet the tool reports nothing.

### 4.1. Externally Configured Reflection

If class names come from a production secret/config store, an analyzer lacking those values will not know the real implementation.

### 4.2. Dynamic SQL

~~~java
String sql = "select * from " + tableName
    + " where account_id = ?";
entityManager.createNativeQuery(sql);
~~~

If `tableName` comes from config or metadata, simple text search may fail to identify the depended-upon table.

### 4.3. Consumers in Other Repositories

A producer publishes an event, yet consumers reside in other repositories or are managed by partners. Analyzing one repository cannot prove there are no consumers.

### 4.4. Dependencies Through Data

A `status` or `provider_code` field can trigger behavior in another service. There is no direct call for a tool to connect the two modules.

### 4.5. Temporal Dependencies

A job works only after a cache is loaded or migrations finish. Call graphs may show two functions yet cannot prove actual operational ordering.

### 4.6. Production-Only Dependencies

A feature flag, profile, or tenant existing only in production can trigger a code path never exercised in tests. Static analysis can still miss real configurations if inputs are incomplete.

**Consequence:** zero warnings does not prove zero hidden dependencies. Clearly state the scope of code, configuration, and systems the tool actually observed.

## 5. False Positives: Reported Dependencies with Low Actual Risk

False positives happen when a tool reports an apparent violation that does not create meaningful coupling or has already been intentionally bounded.

### 5.1. Test Code Depending on Implementations

Tests may import concrete adapters to verify mapping. If an architectural rule applies identically to production and test code, it may flag tests for violating layering.

The fix is defining clear rule scopes, separating production and test source sets.

### 5.2. Generated Code or Framework Proxies

Generated code may import frameworks or infrastructure classes as required by the toolchain. If it is not team-maintained source, warnings may not reflect business boundaries.

Generated packages can be excluded intentionally, while avoiding overly broad exclusions that mask real violations.

### 5.3. Allowed One-Way Dependencies

Adapters are allowed to depend on ports owned by application. A simplistic rule might flag a dependency merely upon seeing package imports, even though that dependency direction is the intended design.

Rules must check direction and abstraction ownership, not merely import counts.

### 5.4. Dependencies Used Only in the Composition Root

The composition root is allowed to know concrete implementations for wiring. If a tool forbids the entire application package from importing infrastructure, distinguish bootstrap/configuration from business logic.

### 5.5. Do Not Suppress Warnings Without Recording Rationale

Suppressing warnings may be necessary, yet should include:

- a concrete reason;
- a narrow scope;
- an accountable person or team;
- a review expiration if temporary;
- alternative tests or evidence where appropriate.

Suppressing entire packages or modules diminishes the value of static analysis.

## 6. Distinguishing Tool Types and Their Limits

The term static analysis spans many techniques. Understand which tool measures which kind of dependency.

| Tool Type | Detects Well | Struggles to Conclude |
|---|---|---|
| Compiler/type checker | Invalid types, method/interface mismatches | Runtime behavior via dynamic config |
| Import/package analyzer | Import and package relationships | Reflection, dynamic SQL, external message consumers |
| Dependency/build analyzer | Direct and transitive dependencies in build graph | Dependencies loaded after build time |
| Call graph analyzer | Some static call paths | Dynamic dispatch, reflection, plugins, runtime conditions |
| Architecture test | Defined package/layer/module rules | Data, resource, and operational dependencies |
| Security/static code scanner | Some dangerous patterns and data flows | All real states and integration paths |
| Bytecode analyzer | Relationships inside compiled artifacts | Unloaded configurations and plugins |

### 6.1. A Compiler Is Not an Architecture Reviewer

Successful compilation only proves that type and syntax constraints checked by the compiler are satisfied. It does not prove:

- modules have proper responsibilities;
- abstractions sit on the right side;
- there is no shared database coupling;
- APIs do not leak provider details;
- tests are independent;
- services can deploy separately;
- dependency failures are isolated.

### 6.2. A Dependency Tree Is Not Dependency Semantics

Build tools show which libraries a module pulls in. They do not show which semantics of a library the application relies upon or whether a specific exception propagates into the domain, unless paired with further code analysis or rules.

### 6.3. Architecture Tests Only Check Written Rules

If a team only writes rules forbidding package imports, tools will not automatically discover shared state, event contracts, or temporal dependencies. Rules that are not written are not checked.

Treat every rule as an explicitly stated hypothesis: which boundary, scope, and dependency type does it protect?

## 7. Example: Reflection Hiding Dependency Edges

A service instantiates handlers from configuration:

~~~java
public class HandlerFactory {
    public Handler create(String className) {
        try {
            Class<?> type = Class.forName(className);
            return (Handler) type.getDeclaredConstructor().newInstance();
        } catch (ReflectiveOperationException e) {
            throw new HandlerConfigurationException(e);
        }
    }
}
~~~

A static analyzer sees `HandlerFactory` calling `Class.forName`, yet cannot tell which class name will be supplied if the value lives in the environment. The graph may lack edges to actual implementations.

### 7.1. Improving with an Explicit Registry

If the set of implementations is known beforehand, register them via constructor:

~~~java
public class HandlerRegistry {
    private final Map<HandlerType, Handler> handlers;

    public HandlerRegistry(List<Handler> candidates) {
        this.handlers = candidates.stream()
            .collect(Collectors.toUnmodifiableMap(
                Handler::type,
                Function.identity()
            ));
    }

    public Handler get(HandlerType type) {
        Handler handler = handlers.get(type);
        if (handler == null) {
            throw new UnsupportedHandlerType(type);
        }
        return handler;
    }
}
~~~

The dependency graph becomes clearer. Tools can locate `Handler` implementations and where they are registered.

### 7.2. When Reflection Remains Necessary

Plugin architectures may require loading external classes. In those cases:

- restrict allowed plugin packages or sources;
- check interfaces and capabilities at startup;
- log loaded plugins;
- verify version compatibility;
- test each plugin in an appropriate environment;
- do not treat static analysis of the core repository as complete proof.

Not all reflection is wrong. What matters is that dynamic relationships are managed and observable.

## 8. Example: DI Configuration Changing Implementations by Environment

A Spring application has:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    @Profile("sandbox")
    PaymentPort sandboxPaymentPort(SandboxClient client) {
        return new SandboxPaymentAdapter(client);
    }

    @Bean
    @Profile("production")
    PaymentPort productionPaymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

Static analysis may see both implementations and both bean definitions. It does not necessarily know which profile is active in a given deployment.

### 8.1. Configuration Is Part of the Dependency Graph

During reviews, examine:

- active profiles;
- properties and conditions;
- component scan base packages;
- `@Import` and auto-configuration;
- qualifiers and primary beans;
- bean overrides in tests;
- actual config maps or environments.

A static analysis report covering only source code while ignoring configuration cannot conclude which implementation runs in production.

### 8.2. Context Tests per Configuration

Create context tests for each critical configuration and confirm exactly one implementation is registered:

~~~java
@SpringBootTest
@ActiveProfiles("sandbox")
class SandboxPaymentWiringTest {
    @Autowired
    PaymentPort paymentPort;

    @Test
    void selectsSandboxAdapter() {
        assertThat(paymentPort)
            .isInstanceOf(SandboxPaymentAdapter.class);
    }
}
~~~

Context tests verify wiring under the selected configuration. They still do not prove every production environment has the same values; check corresponding deployment configs as well.

## 9. Database and Messaging Dependencies Absent from Call Graphs

Static call graphs usually focus on intra-process calls. In distributed architectures, many collaborations sit outside the call graph.

### 9.1. Shared Databases

Order Service might read Payment Service's `payment_transactions` table directly. There is no Java call to Payment Service, yet Order depends on:

- table names;
- columns and types;
- status meanings;
- data relationships;
- commit timing;
- migration rules.

An import analyzer cannot detect this dependency. Supplement with SQL searches, ORM mapping checks, runtime query inspection, and database permissions.

### 9.2. Message Brokers

A producer publishes `OrderConfirmed`. Consumers may live in other repositories. Producer-consumer relationships must be managed via:

- event schemas;
- topic/subscription catalogs;
- consumer registries;
- contract tests;
- telemetry or broker metrics.

Searching for a topic name inside one repository does not suffice to prove there are no other consumers.

### 9.3. HTTP and Webhooks

A service calls a URL from config or sends webhooks to partners. Call graphs may show an HTTP client without fully identifying target systems or actual contracts.

API catalogs, OpenAPI specs, deployment configs, and integration tests supply additional evidence.

### 9.4. Data Acting as a Bridge Between Modules

Two modules may share an enum or database status to coordinate. Static analysis can see the enum without understanding that one module relies on the other updating the status beforehand.

Inspect state transitions, events, and lifecycle contracts as well.

## 10. Hidden Dependencies Through State and Time

A component may not call another directly yet still depend on state produced by that component.

### 10.1. Shared Mutable State

A singleton storing `currentTenant` or `currentUser` can create coupling across requests. Static analyzers may see a mutable field, yet struggle to conclude full multithreaded impact.

Combine:

- code reviews on scope and lifecycle;
- concurrency tests;
- parallel test runs;
- runtime traces;
- thread-local or context propagation checks.

### 10.2. Temporal Coupling

A job assumes a cache was warmed before starting. A consumer assumes migrations have completed. A listener assumes subscriptions have registered.

Static analysis can find initialization and usage statements, yet cannot necessarily prove ordering in schedulers, event loops, or distributed systems.

### 10.3. Cache Dependencies

If a service works only when a cache already holds data from another service, the cache becomes an implicit collaboration channel. Determine:

- who owns the cached data;
- who writes and invalidates it;
- whether cache misses are handled;
- whether stale data is acceptable;
- whether startup depends on warm-up.

### 10.4. Clock and Random Dependencies

Logic depending on real wall-clock time or global randomness can be hard to reproduce. Static analysis can find `System.currentTimeMillis` or `Random`, yet cannot automatically prove all effects. Inject `Clock` and random sources as explicit dependencies, making tests deterministic as well.

## 11. Combining Static Analysis with Dynamic Verification

Understanding real dependencies requires multiple sources of evidence. No single tool covers every dependency type.

### 11.1. Unit Tests and Integration Tests

Unit tests verify a component's behavior with fake dependencies. Integration tests verify adapters, databases, brokers, or APIs actually interact correctly.

They complement static analysis by executing selected paths. However, tests check only covered inputs and configurations; passing tests do not prove all runtime paths are safe.

### 11.2. Contract Tests

Contract tests confirm producer and consumer share the same understanding of a contract:

- schemas and data types;
- states and semantics;
- errors;
- versions;
- idempotency;
- compatibility rules.

This provides useful evidence for HTTP or message broker dependencies that call graphs cannot connect directly.

### 11.3. Runtime Tracing

Distributed tracing shows which services a request visits, time spent per hop, and which dependencies are invoked in a concrete flow.

Tracing only observes requests that ran and were instrumented. It can miss rare paths, unexecuted jobs, or sampled telemetry.

### 11.4. Logs and Metrics

Logs, metrics, and audit records help reveal:

- which provider was actually selected;
- which events were published;
- which consumers processed them;
- retries and timeouts;
- queries or endpoints used;
- relevant feature flags or profiles.

Do not log secrets or sensitive payloads merely to increase observability.

### 11.5. Fault Injection

Fault injection slows, disconnects, or returns errors from a dependency to verify the system has proper timeouts, bulkheads, fallbacks, and recovery. This tests runtime impact that static analysis cannot prove.

Experiments must have controlled scope, hypotheses, stop conditions, and suitable environments.

### 11.6. Checking Configuration and Deployment

Read actual environment configs, manifests, secret references, feature flags, and service discovery. This complements source analysis to determine which implementations, endpoints, and dependencies are active.

## 12. Building Targeted Architecture Test Rules

Static analysis works better when rules reflect specific boundaries and have owners.

### 12.1. Forbidding Wrong-Way Dependencies

Example:

~~~text
domain -> application: allowed
application -> domain: allowed
application -> infrastructure: forbidden
infrastructure -> application ports: allowed
domain -> Spring/JPA/provider SDK: forbidden
~~~

The dependency diagram must fit the actual architecture; some projects have different layering. What matters is that dependency direction is defined and verified.

### 12.2. Checking Package Ownership

You can forbid the Order module from accessing Payment's internal repository package, or forbid other modules from importing Payment's ORM entities.

When data is needed, consumers use published APIs or event contracts.

### 12.3. Checking External Dependencies

You can verify:

- approved dependency versions;
- no duplicate or conflicting libraries;
- business modules do not depend on unneeded SDKs;
- dependencies comply with license or security policies.

These checks govern dependency artifacts, though they do not replace API semantic reviews.

### 12.4. Rules Need Clear Scope

Rules should specify:

- which source sets are analyzed;
- whether generated code is in scope;
- which exceptions apply to test packages;
- which modules may depend on which modules;
- when suppression is permitted;
- who is responsible for handling violations.

### 12.5. Avoiding Overly Broad Rules

A rule banning every framework import across the entire codebase can hinder adapters and the composition root, where framework dependencies are valid. Scope rules by layer and package ownership.

## 13. Managing Warnings and Confidence Levels

Static analysis results are signals for investigation, not automated verdicts on design quality.

### 13.1. Classifying Warnings

Warnings can be grouped into:

- dependency direction violations;
- cyclic dependencies;
- APIs exposing internal types;
- unwanted build dependencies;
- reflection or service locators;
- shared schema access;
- unmanaged dependency versions;
- rules lacking enough context to conclude.

### 13.2. Assessing Risk Levels

Prioritize by:

- scope of affected modules;
- number of consumers;
- likelihood of change;
- criticality of the capability;
- impact of runtime failure;
- sensitive data or permissions;
- reproducibility and observability.

A single import inside an adapter may be acceptable; a hidden data dependency spanning multiple services may pose higher risk even though it never appears in an import graph.

### 13.3. Recording Evidence When Accepting Exceptions

If a dependency is allowed:

- record the rationale;
- assign an owner;
- state the scope;
- specify alternative verification;
- set an expiration if temporary.

Do not suppress just to turn CI green without addressing the root cause.

## 14. Comprehensive Example: Static Analysis Missing Shared Schema Coupling

Suppose Order Service and Payment Service live in two separate repositories. Order does not import Payment packages and does not call Payment APIs. However, Order executes:

~~~sql
SELECT status, captured_at
FROM payment_transactions
WHERE order_id = :orderId
~~~

An import analyzer may report zero dependencies between the two modules. Yet Order depends directly on Payment's schema.

### 14.1. Hidden Impact

If Payment changes `status` from a string to a normalized status table, Order's query breaks. If the meaning of `captured_at` changes, Order may misjudge payment capture timing.

### 14.2. Supplementing Evidence

- search SQL and ORM mappings in repositories;
- check database permissions;
- observe runtime queries by role;
- inspect views and stored procedures;
- review Payment's migrations;
- check consumers and batch jobs.

### 14.3. Redesigning the Boundary

Payment owns transaction data and publishes `PaymentCaptured` or a query API. Order processes that contract and stores its own Order state. Reporting maintains its own read model.

Static rules can keep forbidding Order from importing Payment persistence packages, while contract tests and telemetry verify data communication.

## 15. Comprehensive Example: Dependencies via Service Locator

A static analyzer finds:

~~~java
public void createInvoice(Order order) {
    InvoiceNumberGenerator generator =
        AppBeans.get(InvoiceNumberGenerator.class);
    invoiceRepository.save(generator.generate(order));
}
~~~

If `AppBeans` is just a wrapper around `ApplicationContext`, the real dependency is hidden.

### 15.1. What Can Static Analysis Do?

- find calls to `AppBeans.get`;
- forbid the application package from using the registry;
- list classes implementing `InvoiceNumberGenerator`;
- detect static access to `ApplicationContext`.

### 15.2. What Does Static Analysis Struggle to Conclude?

- which bean is chosen under active profiles;
- whether a factory swaps implementations per tenant;
- whether production configuration overrides the bean;
- whether the call path occurs on every request or only a rare branch.

### 15.3. Making Dependencies Explicit

~~~java
public class InvoiceService {
    private final InvoiceNumberGenerator generator;
    private final InvoiceRepository invoices;

    public InvoiceService(
            InvoiceNumberGenerator generator,
            InvoiceRepository invoices) {
        this.generator = generator;
        this.invoices = invoices;
    }
}
~~~

Constructor injection makes the dependency graph clearer and easier to test. Profile-based context tests confirm which implementation is wired; runtime telemetry confirms real integration paths.

## 16. Process for Evaluating Static Analysis Limits

When reviewing results or designing boundaries:

1. **Identify tool scope:** source, bytecode, build graph, config, or just one module?
2. **Identify edge types:** imports, calls, inheritance, bean wiring, data access, or message contracts?
3. **List dynamic paths:** reflection, service locators, plugins, proxies, factories, and dynamic dispatch.
4. **Inspect configuration:** profiles, properties, environments, feature flags, and deployment manifests.
5. **Check out-of-process boundaries:** HTTP, events, queues, databases, files, and cloud resources.
6. **Check state and time:** singletons, caches, clocks, lifecycles, schedulers, and ordering.
7. **Assess false negatives:** which dependencies could tools miss?
8. **Assess false positives:** which warnings fall under valid architectural exceptions?
9. **Add tests:** architecture, contract, integration, concurrency, and fault injection.
10. **Observe runtime:** tracing, metrics, logs, and audits within appropriate scope.
11. **Record exceptions:** owner, reason, scope, and expiration.
12. **Update rules:** add targeted rules while keeping maintenance cost reasonable.

## 17. Review Checklist

Before concluding a module has no hidden dependencies, ask:

- [ ] Did the tool analyze all relevant modules and source sets?
- [ ] Is there reflection or dynamic class loading?
- [ ] Are there Service Locators or static bean lookups?
- [ ] Have DI wiring, profiles, and conditions been reviewed?
- [ ] Are there proxies, plugins, or dynamically loaded implementations?
- [ ] Are there dynamic SQL, ORM queries, views, or stored procedures?
- [ ] Is there a shared database or schema between services?
- [ ] Are there HTTP endpoints, webhooks, events, or message consumers outside the repository?
- [ ] Are there dependencies on files, caches, queues, clocks, or environments?
- [ ] Is there shared mutable state or temporal coupling?
- [ ] Do rules distinguish production code, test code, and generated code?
- [ ] Have false positives been reviewed and explained?
- [ ] Have false negatives been checked via configuration and runtime evidence?
- [ ] Are there architecture tests for critical boundaries?
- [ ] Are there contract/integration tests for external communication?
- [ ] Is there tracing or metrics for critical dependencies?
- [ ] Does the conclusion clearly state the limits of the analysis scope?

## 18. Key Takeaways

- Static analysis finds many explicit relationships yet does not prove the full runtime dependency graph.
- Reflection, DI configuration, plugins, proxies, dynamic dispatch, and environments can make dependencies hard to infer.
- Databases, message brokers, HTTP, caches, files, and temporal coupling may never appear in import graphs.
- False negatives mean real dependencies are missed; false positives mean warnings do not reflect meaningful violations.
- Compilers, dependency scanners, call graph analyzers, and architecture tests inspect different scopes.
- Architecture rules only protect what has been defined and require clear scope.
- Combine static analysis with context tests, contract tests, integration tests, tracing, metrics, and fault injection.
- Zero warnings does not mean zero hidden dependencies; conclusions must state the scope of evidence.

Static analysis is an important layer of defense for design boundaries, yet it is only part of the evidence. When teams combine code analysis with configuration, contract testing, and runtime observability, hidden dependencies stand a chance of being caught before they cause cascading impacts during changes or operations.
