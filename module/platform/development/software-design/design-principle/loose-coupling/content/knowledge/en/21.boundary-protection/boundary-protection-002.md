# Checking Imports Between Packages and Modules

In a long-lived codebase, packages and modules need clear responsibility boundaries. One package may own business rules, while another provides database adapters, HTTP clients, or user interfaces. If any package can import any other package, dependencies spread over time: the domain learns about frameworks, the application calls vendor SDKs directly, adapters access internal classes of other modules, and packages form dependency cycles.

Checking imports between packages and modules is how architectural rules become automatically verifiable conditions. Instead of relying solely on reviews or conventions in documentation, a team can verify that the domain package does not depend on infrastructure, modules only use published APIs, and the dependency graph has no cycles. These checks protect encapsulation, Dependency Inversion, and the ability to change implementations without rippling across many parts of the system.

Checking imports is not merely searching for `import` statements in Java files. A dependency can appear via parameter types, return types, inheritance, annotations, generics, fields, method calls, or dependencies declared in the build. You must choose the right level of verification: package-level, module-level, and build-level dependency graph.

After this lesson, you will be able to:

- Identify valid dependency directions among domain, application, and adapters.
- Distinguish source-code `import` statements from actual dependencies between packages/modules.
- Detect package cycles and module cycles.
- Write architecture tests to forbid unwanted dependencies.
- Use JPMS or build configuration to restrict allowed APIs.
- Integrate architectural rules into CI and handle exceptions in a controlled manner.

## 1. Why Check Imports?

Suppose an e-commerce application has the following areas:

- `domain`: Order, Customer, Money, and business rules.
- `application`: order placement use cases, repository ports, and payment gateway ports.
- `adapter`: SQL repository implementations, calling payment providers, or handling HTTP requests.
- `bootstrap`: configuring and wiring concrete implementations.

A dependency direction can be organized as follows:

```mermaid
flowchart TD
    Bootstrap[Bootstrap / Composition root] --> Application[Application use cases]
    Bootstrap --> Adapters[Infrastructure adapters]
    Adapters --> Application
    Adapters --> Domain[Domain model]
    Application --> Domain
```

Domain does not need to know Spring, JDBC, REST, or vendor SDKs. Application defines the ports that use cases need. Adapters implement those ports and depend on the contracts owned by application/domain. Bootstrap wires the concrete implementations.

If `domain.Order` imports `org.springframework.stereotype.Component`, the domain now knows the framework. If `application.PlaceOrder` directly imports `com.vendor.payment.PaymentSdk`, the use case now knows vendor details. If `domain` imports `adapter.persistence.SqlOrderRepository`, the dependency direction is inverted and the domain is no longer independent.

These dependencies may still compile and pass normal functional tests. The problem surfaces when switching frameworks, changing databases, or reusing the domain in another application: changes ripple across packages that have imported one another.

## 2. Distinguishing Import Statements from Actual Dependencies

In Java, the `import` statement primarily enables referencing shorter type names. Having an `import` in a file does not always create a runtime dependency; conversely, code can use fully qualified names without any import line and still depend on that type.

Relationships that create dependencies between packages typically arise when a class:

- Declares a field or parameter whose type belongs to another package.
- Returns a type from another package.
- Extends a class or implements an interface in another package.
- Uses an annotation or generic type belonging to another package.
- Calls a method or accesses a member of another class.
- Instantiates a concrete class or references a static member.

For example, both snippets below depend on `com.vendor.payment.PaymentClient`:

```java
import com.vendor.payment.PaymentClient;

final class CheckoutService {
    private final PaymentClient client;
}
```

```java
final class CheckoutService {
    private final com.vendor.payment.PaymentClient client;
}
```

The second snippet has no `import` statement yet still has the dependency. Therefore, architectural checks should analyze bytecode or the dependency graph rather than just grepping for the `import` keyword.

Beyond dependencies represented directly in bytecode, there are dynamic dependencies via reflection, class names in configuration, service loading, resource files, framework expressions, or bean names. Static analysis tools may not fully detect these relationships; they require supplementary rules or integration tests.

## 3. Defining Dependency Rules Before Writing Tests

Do not start with an arbitrary list of forbidden imports. First, determine which package/module owns which responsibility and which dependency directions are allowed.

An example for an application following ports and adapters architecture:

| Component | May Depend On | Should Not Depend On |
|---|---|---|
| Domain | Java platform and related domain types | Spring, web frameworks, database drivers, vendor SDKs, adapters |
| Application | Domain and application ports | Controllers, database implementations, framework-specific clients |
| Inbound adapter | Application use cases/ports and request-handling frameworks | Unpublished internal details of other adapters |
| Outbound adapter | Ports owned by application/domain and required infrastructure libraries | Controllers or UI layer |
| Bootstrap/configuration | Modules needed to wire the application | Should not contain core business rules |

Rules must match the actual architecture. One project may allow application to use certain framework annotations; another requires application to be completely independent. What matters is that the choice is intentional and checked consistently.

## 4. Detecting Package Cycles

A package cycle occurs when dependencies form a loop. For example:

```mermaid
flowchart LR
    Order[orders] --> Customer[customers]
    Customer --> Billing[billing]
    Billing --> Order
```

`orders` needs `customers`, `customers` needs `billing`, and `billing` in turn needs `orders`. When one package changes, the remaining packages may have to change along with it. The build graph becomes hard to layer, unit tests need many components simultaneously, and extracting modules becomes harder.

A dependency cycle usually points to one of the following issues:

- Responsibilities are placed in the wrong package.
- Two business concepts are closely related but lack an appropriate shared contract.
- An abstraction needs to be moved toward the side that uses it.
- An orchestrating use case is split across packages.
- Packages share overly broad entities or utilities.

Do not break a cycle by moving every class into a `common` package. Identify which relationship is truly needed and place the contract where ownership belongs.

## 5. Checking Rules with ArchUnit

ArchUnit is a Java library used to check architecture via bytecode. It lets you write rules about packages, layers, cycles, annotations, and dependencies as tests running in the build.

For example, forbidding domain from depending on adapters and Spring:

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..adapter..",
                "..infrastructure..",
                "org.springframework..",
                "jakarta.persistence.."
            );
}
```

This rule checks dependencies in the bytecode of imported classes. If a class in domain references a forbidden adapter or framework package, the test will fail and report the dependency path causing the violation.

`ImportOption.DoNotIncludeTests` keeps the rule focused on production code. If the project has generated code or special packages, explicitly decide whether to include them in the analysis scope.

## 6. Checking Dependency Direction Between Layers

In addition to denylists, you can describe layers and specify which layer is allowed to depend on which.

Example:

```java
import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@ArchTest
static final ArchRule applicationLayersFollowDependencyDirection =
    layeredArchitecture()
        .consideringAllDependencies()
        .layer("Domain").definedBy("..domain..")
        .layer("Application").definedBy("..application..")
        .layer("Adapter").definedBy("..adapter..")
        .whereLayer("Domain").mayNotAccessAnyLayer()
        .whereLayer("Application").mayOnlyAccessLayers("Domain")
        .whereLayer("Adapter").mayOnlyAccessLayers("Application", "Domain");
```

This rule expresses a specific model: domain is independent; application only calls domain; adapters may call application ports and domain models. If the project has `bootstrap` or `shared-kernel`, add the corresponding layers and rules rather than loosening everything.

A rule must reflect compile-time dependency direction. Under Dependency Inversion, runtime control flow may travel from application to adapter through an interface/port, but compile-time dependencies still point toward the abstraction owned by the application.

## 7. Checking Package Cycles with Slices

ArchUnit can group packages into slices and check that there are no cycles:

```java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule featurePackagesMustBeAcyclic =
    slices()
        .matching("com.acme.(*)..")
        .should()
        .beFreeOfCycles();
```

The pattern `com.acme.(*)..` splits direct subpackages under `com.acme` into slices. For instance, `com.acme.orders.service` and `com.acme.billing.model` are different groups. If the package structure has multiple levels or groups unexpectedly, adjust the pattern to check the intended boundary.

When the rule detects a cycle, the report typically identifies the classes forming the dependency edges. Trace the loop and decide:

- Move the abstraction toward the caller that needs it.
- Extract an orchestrating use case out of the packages calling each other.
- Place genuinely shared concepts into a small module with clear ownership.
- Replace dependencies on implementations with interfaces/ports.
- Merge two packages if they have no reason to exist as two independent boundaries.

Do not merely rename packages or add a nominal interface if the implementation still creates a dependency cycle elsewhere.

## 8. Forbidding Access to Internal Packages of Other Modules

A module should expose a small API. Consumers should only depend on designated public packages; internal packages are not a stable contract.

For example, module `orders` has:

```text
com.acme.orders.api
com.acme.orders.domain
com.acme.orders.internal.persistence
com.acme.orders.internal.mapping
```

Other consumers may use `com.acme.orders.api`, but should not import `internal.persistence` or `internal.mapping`. If consumers use internal classes, schema or ORM changes can force edits in consumers.

A rule can forbid internal packages:

```java
@ArchTest
static final ArchRule otherModulesMustNotUseOrdersInternals =
    noClasses()
        .that().resideOutsideOfPackage("com.acme.orders..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "com.acme.orders.internal.."
        );
```

At the same time, the public API should be sufficient for consumers to fulfill legitimate needs. If every consumer has to import `internal` to get work done, the module API may be missing a needed capability or the boundary was drawn poorly.

## 9. Checking Annotations and Framework Leakage

Framework annotations are also dependencies. For instance, `@Entity`, `@Autowired`, `@Transactional`, or `@RestController` can pull frameworks into packages that should not know about them.

Some projects accept Spring annotations in the application layer to simplify configuration; others require pure Java domain/application layers. Rules should state precisely which annotations or packages are forbidden in which layers.

For example, forbidding domain from using persistence annotations:

```java
@ArchTest
static final ArchRule domainMustNotUsePersistenceAnnotations =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().beAnnotatedWith("jakarta.persistence.Entity");
```

For annotations on fields/methods or meta-annotations, choose the appropriate ArchUnit API to check the exact location. Do not assume forbidding class-level annotations automatically checks all forms of framework usage.

Another approach is writing custom rules or checking package dependencies on framework namespaces. That is broader, though it may forbid allowed APIs as well. Choose the narrowest level that reflects the architectural rule.

## 10. Checking at the Module Level with the Java Platform Module System

Package conventions and ArchUnit check class/package relationships. The Java Platform Module System (JPMS) adds module-level boundaries with `module-info.java`.

For example, the domain module exports only its public model package:

```java
module com.acme.orders.domain {
    exports com.acme.orders.domain.model;
}
```

The application module declares its need for domain and exports ports:

```java
module com.acme.orders.application {
    requires com.acme.orders.domain;
    exports com.acme.orders.application.port;
}
```

The persistence adapter module depends on application ports and domain:

```java
module com.acme.orders.persistence {
    requires com.acme.orders.domain;
    requires com.acme.orders.application;
}
```

JPMS helps control which modules read which modules and which packages are exported. Unexported packages cannot be accessed by other modules through normal means, even if classes are `public`.

JPMS does not replace all architecture tests. It cannot fully express rules for internal packages within the same module, business semantics, or dynamic dependencies via reflection/configuration. An application can use JPMS alongside ArchUnit to protect both module boundaries and package boundaries.

## 11. `exports`, `opens`, and Reflection Access

In `module-info.java`:

- `exports` exposes a package so other modules can access public types in that package.
- `opens` allows frameworks/reflection deep access into a package, often needed for serialization, dependency injection, or ORM.
- `requires` declares a module dependency.
- `requires transitive` propagates module readability to consumers; use it only when the module's public API genuinely exposes types from the required module.

Do not export an entire package just so one consumer can access an internal class. Create a small API and export only the necessary packages. Also do not open an entire module with `open module` if only a few packages need reflection; opening a narrow scope preserves encapsulation.

If a framework needs reflection into entities or constructors, configuring `opens` can be a valid exception in the adapter/persistence module. Document the reason and keep the open access where infrastructure is owned, without letting it spread into the domain unless necessary.

## 12. Checking the Build Tool's Dependency Graph

Package boundaries may look right while build modules still depend in the wrong direction. For example, module `orders-domain` declares a dependency on `orders-adapter-jpa` in Gradle even though current code does not import adapter classes yet. That dependency still allows the domain module to use the adapter in the future and puts the build graph in the wrong direction.

With a Gradle multi-project setup, the structure may be:

```text
settings.gradle
orders-domain/
orders-application/
orders-adapter-persistence/
orders-bootstrap/
```

Dependencies should be declared in the following direction:

```kotlin
// orders-application/build.gradle.kts
dependencies {
    implementation(project(":orders-domain"))
}

// orders-adapter-persistence/build.gradle.kts
dependencies {
    implementation(project(":orders-domain"))
    implementation(project(":orders-application"))
}

// orders-bootstrap/build.gradle.kts
dependencies {
    implementation(project(":orders-application"))
    implementation(project(":orders-adapter-persistence"))
}
```

The domain module does not declare dependencies on application or adapters. Bootstrap wires the modules together. If using Maven multi-module, the same principle applies to declared dependencies between artifacts/modules.

Distinguishing `api` and `implementation` in Gradle also matters. `api` makes a dependency part of the compile API visible to consumers; `implementation` keeps the dependency more internal. Do not default to `api` for every library, as it increases transitive coupling.

## 13. Package Boundaries and Module Boundaries Are Not the Same

A package is a namespace grouping of classes. A build-level or JPMS module can contain multiple packages and control dependencies between larger groups.

| Scope | Verification Question | Tool/Mechanism |
|---|---|---|
| Class | Which class references which class? | Bytecode analysis, IDE dependency graph |
| Package | Which package depends on which package? Are there cycles? | ArchUnit, package rules |
| Build module | Which project/artifact declares a dependency on which project? | Gradle/Maven dependency graph and build rules |
| JPMS module | Which module `requires` which module, which package is `exports`ed? | `module-info.java`, compiler/module runtime |
| Runtime dynamic | Which components are loaded by reflection, plugins, or config? | Integration tests, startup validation, runtime diagnostics |

A project may have one Gradle project containing many packages, or one Gradle project corresponding to one JPMS module. Do not use the word "module" without specifying whether you mean a build module, JPMS module, or business module.

## 14. Allowing Dependencies Through Abstractions, Not Implementations

An application package may need to save orders. If it imports `JpaOrderRepository`, the application is bound to JPA. Instead, the application owns a port:

```java
package com.acme.orders.application.port;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

The adapter implements the port:

```java
package com.acme.orders.adapter.persistence;

final class JpaOrderRepository implements OrderRepository {
    // Convert between domain objects and persistence entities.
}
```

Architecture rules allow the adapter to depend on the application port, while forbidding the application from depending on the adapter. This is how Dependency Inversion is verified at the package level.

Do not create interfaces for every single class just to satisfy a rule. An abstraction has value when it expresses a capability the caller needs, hides variations, or protects a boundary that has an independent reason to change.

## 15. Handling Shared Packages and Shared Kernels

A `common` or `shared` package often grows into a dumping ground for all kinds of classes. When every package imports it, a change in `common` can affect the entire system.

Before allowing imports of a shared package, check:

- Does it contain stable, genuinely shared concepts, or is it just a place to put classes without a clear home?
- Does it depend on a specific framework or adapter?
- Is the API small and does it have an owner?
- Are there hidden dependency cycles running through the shared package?
- Could it be replaced by a value object/domain concept inside the appropriate owning module?

A shared kernel can make sense when multiple bounded contexts genuinely share a few concepts and jointly manage that contract. It needs an owner, versioning rules, and its own tests. Do not allow every package to import everything from `common` as a blanket exception.

## 16. Architectural Exceptions Must Be Managed

In real projects, exceptional dependencies may exist: a migration module needs to know database schemas, an adapter needs framework annotations, generated sources need a runtime library. Do not turn off the entire architecture rule because of one exception.

A good exception must:

- Have a specific package/class scope.
- Have a clear technical or business reason.
- Have an accountable owner.
- Have an expiration or review condition if it is a temporary solution.
- Not broaden import permissions for other packages.
- Have tests proving the exception does not break critical boundaries.

For example, allowing `com.acme.orders.adapter.persistence` to use `jakarta.persistence` is reasonable; allowing all of `com.acme.orders..` to use any `org.springframework..` package may be overly broad if domain and application must stay framework-independent.

If using ignore patterns in ArchUnit, restrict them to the exact classes/packages and explain them in code. An ownerless ignore list will gradually become an escape hatch that renders rules useless.

## 17. Avoiding False Positives and Overly Broad Rules

Architecture tests must balance boundary protection with evolvability. An overly broad rule can:

- Forbid essential standard dependencies like `java.time` or `java.util`.
- Forbid all framework annotations even when certain annotations are permitted by the architecture.
- Scan generated code or test fixtures outside the intended scope.
- Treat every subpackage as a separate slice even when they belong to the same feature.
- Flag harmless dependencies in public APIs without distinguishing implementations.

To reduce false positives:

- Start with one specific rule for the most critical boundary.
- Specify explicitly which production packages are analyzed.
- Use small allowlists for permitted namespaces.
- Run the rule against the current codebase and read every violation before enabling enforcement.
- Do not ignore an entire package just because one class violates the rule.
- Separate rules for dependencies, annotations, naming, and cycles so reports stay easy to understand.

A good architecture rule explains why a dependency is forbidden and suggests how to fix it, rather than simply producing a cryptic build error.

## 18. Integrating Architecture Tests into CI

Import rules only work when run automatically during the build process. You can place ArchUnit tests in the test source set and run them alongside unit tests:

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<version>")
}
```

The version in the example must be managed via a version catalog/BOM or the project's dependency policy. Do not copy the `<version>` placeholder into a build without replacing it with a chosen version.

In CI, architecture tests should run on pull requests and main branches. When a rule fails:

1. Read the dependency path to identify the violating class.
2. Confirm whether the rule reflects the agreed-upon boundary.
3. Fix the dependency direction, move the abstraction, or replace the implementation with a port.
4. If an exception is needed, document the scope and reason clearly.
5. Re-run tests and check that no new cycles were created in other packages.

Do not simply update the rule to accept newly added code without evaluating architectural impact. Rules are part of design decisions and must be reviewed like production code.

## 19. Comprehensive Example: Preventing Domain from Importing Spring and JPA

Suppose the domain package contains:

```java
package com.acme.orders.domain;

import jakarta.persistence.Entity;
import org.springframework.stereotype.Component;

@Entity
@Component
public class Order {
    // Domain state and behavior.
}
```

This class depends directly on JPA and Spring. If the goal is a pure domain, you can separate the persistence entity in the adapter and map between the entity and the domain object:

```java
package com.acme.orders.adapter.persistence;

@Entity
class OrderEntity {
    // Database-specific mapping.
}
```

The domain model needs no framework annotations:

```java
package com.acme.orders.domain;

public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
        this.status = OrderStatus.DRAFT;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

After separating them, architecture tests can forbid domain from referencing `jakarta.persistence..`, `org.springframework..`, and `..adapter..`. The adapter handles mapping; the domain owns business invariants. Changing JPA or Spring will not force the domain to change along with it.

## 20. Process for Building an Import Verification Suite

When starting to protect boundaries in a module, follow these steps:

1. **Draw a package/module map.** List domain, application, inbound/outbound adapters, bootstrap, and shared code.
2. **Record valid dependency directions.** Define which package may know which package and why.
3. **Choose the check scope.** Distinguish package rules, build module dependencies, and JPMS modules.
4. **Write small rules first.** Start by forbidding domain from depending on adapters/frameworks and forbidding package cycles.
5. **Run on current code.** Read every violation, distinguishing real bugs from valid exceptions.
6. **Fix root dependencies.** Pull ports toward the caller, move adapters, or split orchestrating use cases.
7. **Add module encapsulation.** Use Gradle/Maven dependency direction or JPMS exports/requires where appropriate.
8. **Manage exceptions.** Clearly record owner, scope, and review conditions.
9. **Run in CI.** Ensure every pull request verifies architectural rules.
10. **Maintain rules.** When the architecture changes, update diagrams, rules, and tests together; do not relax rules merely to turn builds green.

## Key Takeaways

Checking imports between packages and modules turns dependency direction into automatically verifiable rules. Distinguish `import` statements from actual dependencies in bytecode, determine which package/module owns the contract, and verify that domain/application do not depend on adapters or frameworks outside permitted scope. ArchUnit can verify layers, package cycles, annotations, and internal package access; Gradle/Maven control dependencies between build modules; JPMS controls `requires`, `exports`, and `opens`. These mechanisms complement one another and do not automatically detect all dynamic dependencies via reflection/configuration. Rules need to be specific enough, have managed exceptions, and run in CI. When violations are found, fix the dependency direction at the root using ports, adapters, or proper responsibility splits to keep boundaries clear and reduce cascading impact during changes.
