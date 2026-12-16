# Using ArchUnit to Enforce Rules in Java

Loose coupling design does not depend solely on how individual classes are written. It also depends on whether packages and modules maintain their designed boundaries. A domain service may be written very cleanly, yet if it directly imports Spring, JPA, or an HTTP client, the core remains coupled to external technology. A package may be intended to be called only through an application API, yet after a few feature additions, other packages end up calling internal implementations directly.

Architectural rules are often described in documents or diagrams, but without automated verification, they are easily violated unintentionally. **ArchUnit** is a Java library that lets you write architecture tests based on your application's bytecode. You can define rules for dependency direction, packages, layers, naming conventions, annotations, and dependency cycles, and run them alongside your test suite.

ArchUnit helps turn architectural decisions into an executable part of the codebase. It is especially useful when multiple people develop together, when modules grow, or when refactoring while preserving agreed-upon boundaries. ArchUnit does not decide on its own which architecture is right; the team still must define meaningful rules and maintain them according to product needs.

## 1. What Problems Does ArchUnit Solve?

Consider an ordering application with these packages:

~~~text
com.acme.orders
  web
  application
  domain
  infrastructure
~~~

Desired design:

- Web receives HTTP requests and calls application use cases.
- Application orchestrates business workflows and depends on domain.
- Domain holds business rules and does not depend on Spring, ORM, or HTTP.
- Infrastructure implements the ports defined by application/domain.

A developer may accidentally add an import from domain to infrastructure to use a JPA repository directly. The code still compiles and some functional tests still pass, but the dependency direction has been inverted. Without architectural checks, this violation might only be discovered when swapping databases or frameworks.

ArchUnit can check rules such as:

- Domain must not depend on web or infrastructure.
- Controllers only call application APIs.
- Feature packages do not form dependency cycles.
- Classes ending with `Controller` must reside in the `web` package.
- Persistence entities do not appear in the domain's public API.
- Modules only access published packages.

~~~mermaid
flowchart TB
    T[Architecture tests]
    T --> R1[Dependency direction]
    T --> R2[Package boundaries]
    T --> R3[Layer rules]
    T --> R4[Cycle detection]
    T --> R5[Naming and annotations]
    R1 --> C[Java bytecode dependencies]
    R2 --> C
    R3 --> C
    R4 --> C
    R5 --> C
    C --> F[Pass or fail in test build]
~~~

Rules are checked against relationships that ArchUnit can read from bytecode. This helps catch many violations right inside pull requests, before they turn into hard-to-untangle dependencies.

## 2. What Does ArchUnit Inspect?

ArchUnit imports compiled classes into an analysis model and provides an API to describe relationships among them. It can check dependencies expressed through:

- Field types and return types.
- Method and constructor parameters.
- Inheritance and interface implementation.
- Annotations and meta-annotations.
- Method calls and field accesses represented in bytecode.
- Containing packages and class names.

For example, if a domain class declares a field of type `JpaRepository` or invokes a method on a class in the infrastructure package, that dependency can be detected.

ArchUnit is not a runtime monitor. It does not observe all dynamic runtime behavior, nor does it verify every path through reflection, Spring configuration, runtime dependency injection, or message payloads. If a dependency is created solely via string configuration or dynamic loading, add appropriate tests for those paths.

### How Do Architecture Rules Differ from Unit Tests?

Unit tests verify the behavior of a piece of logic given specific inputs and state. Architecture tests verify the structure and dependency relationships across many classes:

| Test Type | What Is Verified | Example |
|---|---|---|
| Unit test | Rules of a single class or function | Order total is calculated accurately |
| Integration test | Multiple real components collaborate properly | Repository saves and reads orders |
| Contract test | Adapter complies with port | JPA adapter fulfills `OrderRepository` behavior |
| Architecture test | Code structure honors boundaries | Domain does not depend on infrastructure |

These test types complement one another. A system can pass architecture tests yet still have business logic bugs; conversely, unit tests can be green even when dependency direction has been broken.

## 3. Adding ArchUnit to a Java Project

ArchUnit is usually placed in test scope because it inspects compiled code. With Maven and JUnit 5, add the test dependency:

~~~xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>1.4.1</version>
    <scope>test</scope>
</dependency>
~~~

The example above illustrates declaring a specific version. Choose a version approved by the project that is compatible with your JDK, JUnit, and build system; do not copy a version without checking your repository's dependency policy.

With Gradle:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
}
~~~

If the project uses JUnit 4 or runs ArchUnit standalone, select the matching artifact such as the core API or corresponding integration. Do not add multiple integration modules if the project's test engine only needs one.

Place architecture tests in the test source set, for example:

~~~text
src/test/java/com/acme/architecture/
  ArchitectureRulesTest.java
~~~

Tests need to import the right scope of production classes. Avoid accidentally analyzing test fixtures or generated code if they do not belong to the scope of the rule being verified.

## 4. Writing Your First Architecture Test

With JUnit 5, ArchUnit provides the **AnalyzeClasses** annotation to specify the scope of classes to import and **ArchTest** to mark rules:

~~~java
package com.acme.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.acme.orders",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnInfrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..");
}
~~~

The rule reads as: no class residing in a package with a `domain` segment should depend on classes residing in a package with an `infrastructure` segment. In ArchUnit package patterns, two consecutive dots (`..`) represent zero or more package segments; for example, `..domain..` matches `domain` packages at varying depths.

When the test runs, ArchUnit analyzes classes within the chosen scope and evaluates the rule. If a violating dependency exists, the test fails and reports the source class, target class, and dependency type for developers to investigate.

### Choosing the Right Import Scope

An import scope that is too broad slows tests down and may pull external libraries into analysis. A scope that is too narrow misses violations. Start from the root package of the module under test:

~~~java
@AnalyzeClasses(
        packages = "com.acme.orders",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class OrdersArchitectureTest {
}
~~~

If an application has multiple independent bounded contexts, you can write separate tests per root package or a shared rule set applied to each module. The import option excluding tests keeps test classes' own dependencies from polluting results.

## 5. Controlling Dependency Direction Between Packages

A core principle of loose coupling is that dependency direction should point toward stable contracts and policies. Domain should not depend on frameworks or infrastructure details.

For example, a rule forbidding domain from depending on web, persistence, and Spring:

~~~java
@ArchTest
static final ArchRule domainMustNotDependOnOuterDetails =
        noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "..web..",
                        "..infrastructure..",
                        "org.springframework..",
                        "jakarta.persistence.."
                );
~~~

This rule fits when package patterns match the project's actual layout. If the application uses different package names or has an allowed dependency, adjust the rule intentionally instead of widening patterns excessively.

You can check the reverse direction as well, e.g., web classes must not access persistence directly:

~~~java
@ArchTest
static final ArchRule webMustNotDependOnPersistence =
        noClasses()
                .that().resideInAPackage("..web..")
                .should().dependOnClassesThat()
                .resideInAPackage("..persistence..");
~~~

Then web calls the application API; application orchestrates domain and ports; infrastructure implements ports. Rules do not merely state which package cannot import which package—they reflect the boundaries the team intends to maintain.

## 6. Checking Layers with LayeredArchitecture

When an application is organized into clear layers, ArchUnit provides the **layeredArchitecture()** DSL to declare each layer's name and package, then restrict access.

~~~java
import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@ArchTest
static final ArchRule layersMustRespectDependencyDirection =
        layeredArchitecture()
                .consideringAllDependencies()
                .layer("Web").definedBy("..web..")
                .layer("Application").definedBy("..application..")
                .layer("Domain").definedBy("..domain..")
                .layer("Persistence").definedBy("..persistence..")
                .whereLayer("Web").mayNotBeAccessedByAnyLayer()
                .whereLayer("Application").mayOnlyBeAccessedByLayers("Web")
                .whereLayer("Domain").mayOnlyBeAccessedByLayers(
                        "Application", "Persistence"
                )
                .whereLayer("Persistence").mayOnlyBeAccessedByLayers(
                        "Application"
                );
~~~

The conditions above describe which layers are allowed to access which layers. Read the semantics of **mayOnlyBeAccessedByLayers** carefully: it restricts which layers are allowed to depend on the stated layer. In this example, we are describing a traditional layered architecture: Web calls Application, Application calls Persistence, and Application and Persistence can use Domain. Verify the desired dependency direction with a sample violation to ensure the rule expresses the architecture accurately.

This is not a complete representation for all variants of Ports and Adapters. If the persistence adapter must implement a port defined on the Application side, the adapter needs to depend on the Application contract. In that case, use onion architecture or explicit dependency rules to express inward dependency direction rather than mechanically applying a traditional layered diagram. Domain still should not depend on persistence implementations.

For Hexagonal Architecture, you can use **onionArchitecture()** to describe domain models, domain services, application services, and adapters:

~~~java
import static com.tngtech.archunit.library.Architectures.onionArchitecture;

@ArchTest
static final ArchRule onionBoundaries =
        onionArchitecture()
                .domainModels("..domain.model..")
                .domainServices("..domain.service..")
                .applicationServices("..application..")
                .adapter("web", "..adapter.web..")
                .adapter("persistence", "..adapter.persistence..");
~~~

Onion architecture fits when the package structure genuinely follows inward-pointing dependency rings. If the system uses a different structure, do not force packages into a DSL merely because of a popular architecture name. A few explicit dependency rules can be clearer and easier to maintain.

## 7. Preventing Dependency Cycles Between Packages

A cycle occurs when package A depends on B, B depends on C, and C depends back on A. When that happens, a change in one package can ripple to the rest; ownership becomes hard to follow and extracting independent modules becomes difficult.

Example:

~~~text
orders -> customers
customers -> billing
billing -> orders
~~~

ArchUnit provides **slices()** to split packages into slices by pattern and verify they have no cycles:

~~~java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule featurePackagesMustBeFreeOfCycles =
        slices()
                .matching("com.acme.(*)..")
                .should()
                .beFreeOfCycles();
~~~

The pattern groups packages by the segment captured inside parentheses. With this example, feature packages such as `orders`, `customers`, and `billing` are treated as slices for dependency cycle analysis.

When the rule fails, the ArchUnit report points out the dependency paths forming the cycle. Trace the dependencies to decide:

- Place a stable contract in a package owned by the side that needs the contract.
- Introduce events or ports to eliminate reverse calls.
- Extract a genuinely shared concept that has its own ownership.
- Move classes to packages matching their reason to change.

Do not resolve every cycle by creating a new `common` package. If `common` merely gathers mutually dependent classes without a stable contract, the cycle may simply be hidden.

## 8. Checking Package Rules and Naming Conventions

ArchUnit can check class names, packages, and annotations. These rules are useful when a codebase has conventions the compiler cannot enforce.

For instance, every controller must reside in the `web` package:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;

@ArchTest
static final ArchRule controllersMustResideInWebPackage =
        classes()
                .that().haveSimpleNameEndingWith("Controller")
                .should().resideInAPackage("..web..");
~~~

Or application services must carry the `Service` suffix:

~~~java
@ArchTest
static final ArchRule applicationServicesHaveExpectedName =
        classes()
                .that().resideInAPackage("..application..")
                .and().areAnnotatedWith(ApplicationService.class)
                .should().haveSimpleNameEndingWith("Service");
~~~

Annotation rules need to import the project's actual annotation. Apply them only when the convention adds value for discoverability, ownership, or tooling. Do not create numerous naming rules just to force every class into a suffix if domain names and roles are already clear.

## 9. Checking Annotations and Limiting Frameworks in the Domain

A pure domain model may need to avoid Spring or JPA annotations. ArchUnit can verify that domain classes are not annotated with framework annotations:

~~~java
@ArchTest
static final ArchRule domainMustNotUseSpringAnnotations =
        noClasses()
                .that().resideInAPackage("..domain..")
                .should().beAnnotatedWith(
                        org.springframework.stereotype.Component.class
                );
~~~

You can check multiple annotations or package-level dependencies, but avoid forbidding an annotation solely because of its framework name if the project has a valid reason to use it in the domain. Distinguish pure business-metadata annotations from annotations that bring runtime/framework coupling.

One option is defining an internal marker annotation for application services and checking that it appears in the right package. When a rule checks annotations, decide whether to include inherited annotations, meta-annotations, or annotations on methods/fields; use the condition matching your goal.

## 10. Checking Dependencies on External Libraries

One way to reduce coupling is restricting framework-specific types from appearing in the domain and public application APIs. For example, domain should not depend on:

- Spring stereotypes and application context.
- JPA entity manager or ORM-specific annotations.
- Servlet requests/responses.
- HTTP client responses or provider SDKs.
- Framework exceptions outside the business language.

A rule can target external packages:

~~~java
@ArchTest
static final ArchRule domainMustNotDependOnFrameworks =
        noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "org.springframework..",
                        "org.hibernate..",
                        "jakarta.persistence..",
                        "jakarta.servlet.."
                );
~~~

This is an example policy for a pure domain. A project might use other libraries, such as validation annotations or time APIs. Do not mechanically ban all third-party namespaces; distinguish pure foundational libraries from frameworks that alter lifecycle and execution models.

If you only want to check public APIs, you can write targeted rules for exported/published classes or methods. A rule banning all domain dependencies can be too broad when the domain legitimately needs a value library such as money or date-time.

## 11. Detecting Classes with Misplaced Package Responsibilities

A class whose name or annotation indicates one role yet resides in the wrong package is often a sign of blurring boundaries:

- A controller sitting in domain.
- A repository implementation sitting in application.
- A JPA entity placed alongside a domain aggregate even though the team intends to separate persistence models.
- An adapter calling another adapter directly instead of using an application port.

You can use naming rules:

~~~java
@ArchTest
static final ArchRule repositoriesAreInPersistencePackage =
        classes()
                .that().haveSimpleNameEndingWith("JpaRepository")
                .should().resideInAPackage("..persistence..");
~~~

Or annotation rules:

~~~java
@ArchTest
static final ArchRule restControllersAreInWebPackage =
        classes()
                .that().areAnnotatedWith(
                        org.springframework.web.bind.annotation.RestController.class
                )
                .should().resideInAPackage("..web..");
~~~

These rules keep class placement and roles consistent. However, class names do not always reflect actual responsibilities. When packages already have clear naming, package-level rules and dependency direction are often more valuable than checking suffixes.

## 12. Writing Custom Rules When Built-in DSLs Are Insufficient

ArchUnit provides APIs to build custom conditions and predicates. Do this only when a rule has clear architectural value and cannot be expressed simply with the built-in DSL.

For example, a project might require all application services to receive dependencies via constructors and never call a static service locator. The exact rule depends on how the project structures injection. Before writing a custom condition, check whether dependency direction, package rules, or annotation rules already suffice to detect violations.

Custom rules should:

- Have a name expressing clear intent.
- Have error messages pointing to the violating class and dependency.
- Have a small test proving the rule catches a sample violation.
- Avoid inspecting low-level bytecode details when ArchUnit already provides an abstraction.
- Avoid putting application business logic into architectural rules.

Hard-to-read rules are hard to maintain. If developers cannot understand why a rule fails, they may look for ways to bypass it instead of fixing the structure.

## 13. Handling Intentional Exceptions

Some dependencies can be allowed conditionally. For example, the domain package may use a pure money library but must not use a persistence framework. Do not relax the whole rule to ignore one case.

Ways to handle this:

- Narrow the forbidden pattern to reflect the exact dependency type.
- Create a dedicated package or port for an exception with clear ownership.
- Use a separate rule for special packages.
- Document the rationale for the exception in code and architecture tests.
- Set a review date if the exception is only a transitional step.

Do not add piles of ignores without owners. Every exception is architectural debt; you need to know why it exists and the conditions for removing it.

## 14. Integrating ArchUnit into CI

Architecture tests should run alongside the test suite so every pull request gets early feedback. For example, with Maven:

~~~bash
mvn test
~~~

With Gradle:

~~~bash
./gradlew test
~~~

If the project separates integration tests or architecture tests into a dedicated task, ensure CI runs that task in the required pipeline. Do not leave architecture tests to run only on developer machines.

When a rule fails:

1. Read the source class and target class in the report.
2. Determine whether that dependency actually violates the contract.
3. Fix the dependency direction or package ownership.
4. If it is a valid exception, update the rule specifically and explain the rationale.
5. Re-run the architecture tests and related tests.

Do not edit a rule just to turn the build green without understanding the dependency. If the architecture has intentionally changed, update rules and design docs in the same change to keep them synchronized.

## 15. Handling Legacy Codebases with Many Violations

A long-lived codebase may have hundreds of dependency cycles or package boundary violations. If you turn on a strict rule immediately, all new changes get blocked and the team struggles to adopt it.

You can take a phased approach:

1. Run the rule to gather a baseline of existing violations.
2. Triage violations by risk level and scope.
3. Block new violations first while preserving the known baseline.
4. Fix old violations incrementally according to plan.
5. Remove the baseline or tighten rules as the violation count drops.

ArchUnit provides a freezing rule mechanism to record existing violations and detect new ones. You can use **FreezingArchRule** once the project understands how to store and update the baseline. Manage baseline files in version control and review changes; do not auto-update baselines to hide new violations.

A baseline is not the end goal. It is a transitional mechanism to stop architectural debt from growing while the team improves existing structure.

## 16. Avoiding False Positives and Overly Broad Rules

Architecture tests can also produce noise if patterns or import scopes are inaccurate.

Common causes:

- Package patterns match test packages or generated sources.
- A rule bans a broader namespace than intended, such as banning all of `java` or `jakarta`.
- Layer definitions fail to cover a new package.
- Package names do not reflect true responsibilities.
- Dependencies on permitted annotations or APIs were not accounted for.
- Code uses reflection or runtime configuration that bytecode dependencies do not fully show.

When a rule fails, do not rush to ignore it. Check whether the violation is real, the pattern is wrong, or the import scope is incorrect. A good architecture test needs an error message clear enough for developers to understand how to fix it.

Avoid writing generic rules like "every package may only depend on packages of the same name" if the architecture requires ports and adapters crossing boundaries. Rules should express module policy rather than enforcing a rigid folder template.

## 17. Keeping Architecture Rules Readable and Owned

Architecture rules are code with a lifecycle like the rest of the system. They need:

- Rule names describing what is protected.
- Clear import scopes.
- Understandable package patterns.
- Actionable error messages.
- An owner responsible when the architecture changes.
- Documentation explaining why the rule exists.
- Sample tests proving the rule catches violating dependencies.

Rules can be grouped by topic:

~~~java
class DomainArchitectureTest {
    @ArchTest
    static final ArchRule domainHasNoFrameworkDependencies = ...;
}

class PackageArchitectureTest {
    @ArchTest
    static final ArchRule featureSlicesHaveNoCycles = ...;
}

class NamingArchitectureTest {
    @ArchTest
    static final ArchRule controllersUseExpectedPackage = ...;
}
~~~

Grouping by topic makes reports readable and lets the right team own the right rules. You do not need dozens of test classes for every simple rule; balance organization with codebase size.

## 18. Limitations of ArchUnit

ArchUnit is very helpful, yet does not prove the entire architecture is sound:

- It inspects dependencies visible in bytecode and does not replace behavioral tests.
- Reflection, dynamic loading, dependency injection configuration, and scripts can create runtime relationships that do not appear clearly as static dependencies.
- It does not confirm that a service implements API protocols or semantics correctly.
- It does not automatically detect distributed issues like retry storms, race conditions, or cross-system transactions.
- It does not decide whether package boundaries fit the domain.
- A miswritten rule can create a false sense of security if there is no test proving the rule catches violations.

Combine ArchUnit with unit tests, contract tests, integration tests, code reviews, and runtime observability. Each tool checks a different class of risk.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Documenting architectural rules only in prose | New violations go undetected automatically | Turn critical rules into ArchUnit tests |
| Importing the entire classpath indiscriminately | Slow tests and noisy results | Limit packages and exclude test/generated code |
| Banning packages with overly broad patterns | False positives and poor usability | Write rules aligned with real boundaries |
| Creating layer rules without checking direction | Rules fail to protect expected dependency direction | Read semantics carefully and verify with a sample violation |
| Suppressing cycles using a `common` package | Hides ownership and creates a new convergence hub | Place contracts on the owning side or use ports/events |
| Adding ignores without reasons | Architectural debt grows silently | Record owner, rationale, and expiration for exceptions |
| Running ArchUnit only on local machines | CI still lets violations through | Put architecture tests into the required pipeline |
| Using ArchUnit instead of unit/integration tests | Behavioral and runtime bugs go missed | Combine testing layers |
| Keeping baselines indefinitely | Old violations never decrease | Track and retire baselines on a schedule |

## 20. Process for Adopting ArchUnit in a Module

When starting to protect boundaries in a Java module, follow these steps:

1. **Define the desired architecture.** Document packages, layers, ports, adapters, and dependency directions.
2. **Pick a few critical rules.** Start with domain not depending on infrastructure, web not accessing persistence, and packages not forming cycles.
3. **Add ArchUnit to test scope.** Select the JUnit integration matching the project.
4. **Limit the import scope.** Import only production classes belonging to the module under check.
5. **Write clearly named rules.** Use dependency rules, layered/onion architecture, slices, and naming rules where fitting.
6. **Create a sample violation.** Confirm the rule genuinely fails when a wrong dependency appears.
7. **Integrate into CI.** Ensure tests run on every pull request and release branch.
8. **Handle existing debt.** Use controlled baselines if needed; do not allow new violations to grow.
9. **Manage exceptions.** Each exception needs a reason, owner, and review date.
10. **Review when architecture evolves.** Update package patterns and rules alongside design changes.

Review checklist:

- Does the rule protect a specific architectural decision?
- Is dependency direction checked in the right direction?
- Do package patterns match the actual structure?
- Do tests exclude out-of-scope classes?
- Do violation reports give enough information to fix?
- Is there a test proving the rule catches sample violations?
- Do exceptions have reasons and owners?
- Does CI run architecture tests as required checks?
- Is there a plan to gradually reduce baselines?
- Do the rules still fit as the module grows?

## 21. Conclusion

ArchUnit helps turn Java architectural rules into automated tests. Teams can protect dependency direction, package boundaries, layers, naming conventions, and cycle-free dependencies directly inside the development pipeline.

Start with rules that directly support loose coupling goals: domain independent of frameworks, consumers accessing through contracts, feature packages free of cycles, and adapters staying on the right side of boundaries. Keep rules small, readable, owned, and running in CI. ArchUnit does not replace design judgment or behavioral testing; it helps ensure chosen architectural decisions are upheld as the codebase and team evolve.
