# Turning Dependency Rules into Testable Conditions

## Lesson Objectives

Architecture rules are often written in documentation or communicated through reviews: the domain must not depend on frameworks, the application module must not call infrastructure adapters directly, features must not form dependency cycles, and concrete implementations must not leak into public APIs. If these rules only exist as reminders, they are easily forgotten as a project grows or when someone new adds a convenience class.

A dependency rule has value when the team can define precisely what is allowed, what is forbidden, and how violations are detected. We can turn that rule into an automated check that runs during tests or builds, so that every change is evaluated against the same standard.

In loose coupling design, architectural checks protect dependency direction, module boundaries, encapsulation, and collaboration contracts before unwanted coupling spreads. After this lesson, you will be able to:

- Write a dependency rule as a clear condition with defined scope and exceptions.
- Choose the appropriate check type: architecture test, compile-time module boundary, dependency graph, or contract test.
- Use ArchUnit to verify packages, layers, dependency direction, and cycles.
- Use package visibility or the Java Platform Module System (JPMS) to restrict access.
- Integrate architectural checks into Maven/Gradle and CI.
- Handle intentional violations, avoid unbounded allowlists, and avoid overly brittle rules.

## 1. Why Do Architecture Rules Need to Be Enforced?

Suppose a team agrees that `domain` must not depend on Spring or database adapters. At first, everyone complies. Later, a developer adds a Spring annotation to an entity to take advantage of a built-in utility. Another change imports a JPA repository directly into a domain service to save time.

Each individual change may work. Gradually, however, the domain becomes tied to the framework and infrastructure. When changing the ORM, framework, or deployment approach, many business classes are affected.

An architecture rule should be turned from a general statement into an evaluable condition:

> Any class in package `..domain..` must not depend on packages `..adapter..`, `org.springframework..`, or `jakarta.persistence..`.

This condition specifies:

- **Subject under check:** classes belonging to the domain.
- **Relationship to detect:** a dependency from the domain to another type.
- **Forbidden scope:** adapters, Spring, and JPA.
- **Expected outcome:** build/test failure if a forbidden dependency exists.

Once the rule is clear, tools can check it against source code or bytecode after every change.

### 1.1. Architecture Rules vs. Conventions

Conventions keep code consistent, such as naming classes with a `Service` suffix. Architecture rules protect an important structural invariant, such as the domain not calling adapters.

Not every convention needs a test. Prioritize automating rules whose violation increases coupling, introduces cycles, breaks encapsulation, or alters a critical boundary.

### 1.2. Architecture Fitness Function

An automated, continuously running architectural check is often called an *architecture fitness function*. It evaluates an architectural property against measurable or testable criteria.

Examples:

- no reverse dependencies from domain to infrastructure;
- no cycles between feature packages;
- controllers do not access database adapters directly;
- a module's public API does not expose types from vendor SDKs;
- internal packages are not imported by other modules;
- only a composition root is allowed to instantiate infrastructure implementations.

A fitness function does not replace design thinking. It protects the decisions agreed upon by the team and detects early when code drifts away from those decisions.

## 2. Turning Principle Statements into Testable Conditions

A good rule needs to be specific enough that someone else can write the same check without having to guess the intent.

### 2.1. Conversion Template

Describe the rule using the following parts:

1. **Subject:** which component is governed by the rule? For example, the domain package or the `orders-api` module.
2. **Relation:** which relationship is examined? For example, import, method call, inheritance, annotation, field access, or declared dependency.
3. **Target:** which component is allowed or forbidden? For example, adapters, frameworks, or vendor SDKs.
4. **Direction:** what is the allowed dependency direction?
5. **Scope:** does the rule apply at the module, package, source set, or repository-wide level?
6. **Exception:** which exceptions are truly necessary, who approves them, and when are they reviewed?
7. **Failure behavior:** does a violation fail the test, fail the build, or only emit a warning?

Examples:

| Principle Statement | Testable Condition |
|---|---|
| Domain is independent of frameworks | Classes in `..domain..` do not depend on `org.springframework..` or `jakarta.persistence..` |
| Application calls through ports | Classes in `..application..` do not depend on `..adapter..` |
| Features do not form cycles | Feature slices in `com.acme..` have no dependency cycles |
| Controllers do not access persistence | Classes in `..web..` do not depend on `..persistence..` |
| Vendor SDK stays only in the adapter | Only package `..adapter.payment..` may depend on `com.vendor.payment..` |
| Implementation does not leak into API | Public signatures of the contract module do not reference implementation packages |

### 2.2. Writing Rules as Allowlists

Negative rules like "must not depend arbitrarily" are hard to test. An allowlist can be easier to understand:

- Domain may depend on domain and approved standard libraries.
- Application may depend on domain and application ports.
- Adapter may depend on application ports and required vendor libraries.
- Web entry points may call application use cases.

An allowlist must be kept sufficiently small. If every package is added to the allowed list just to make tests pass, the check loses its meaning.

### 2.3. Identifying the Dependency Types to Check

Not every relationship is an import. A class can depend on another type through:

- a field or constructor parameter;
- a method parameter or return type;
- a method call or static call;
- `extends`/`implements`;
- annotations and generic types;
- reflection, service loader, or runtime configuration;
- dependencies declared in Maven/Gradle;
- modules loaded by plugins or classloaders.

Choose the tool based on the relationship type. Bytecode checks can detect many static relationships but do not necessarily see every dependency created via reflection or external configuration.

## 3. Choosing the Appropriate Enforcement Mechanism

There are multiple layers of protection. You do not need to use one tool for everything.

| Mechanism | What It Checks | Detection Time | Best Suited When |
|---|---|---|---|
| Java visibility/package-private | Who can access a class/member | Compile time | You want to hide implementations inside a package/module |
| JPMS `module-info.java` | Which modules are read or which packages are exported | Compile/link/runtime module resolution | The application is split into true Java modules |
| ArchUnit | Dependencies between classes/packages/layers/slices | Test/build | You want to test architecture on existing code |
| Maven/Gradle dependency constraints | Which artifacts a module declares as dependencies | Dependency resolution/build | You want to prevent out-of-scope dependencies or incompatible versions |
| Contract/API test | Behavior and schema at collaboration boundaries | Test/CI | You want to protect the contract between consumer and provider |
| Static analysis/custom rule | Specific source patterns or structures | Analysis/build | You need to check rules not directly supported by architecture tools |

These mechanisms complement one another. For example, ArchUnit can detect invalid dependencies in bytecode; package-private can prevent classes in other packages from accessing directly; JPMS can block unread modules or unexported packages.

## 4. Checking Dependency Direction with ArchUnit

ArchUnit is a Java library that lets you write architectural tests based on compiled bytecode. It can check packages, layers, annotations, inheritance, dependencies, and slices.

### 4.1. Adding ArchUnit to Test Scope

With Gradle:

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:${archunitVersion}")
}
```

With Maven:

```xml
<dependency>
  <groupId>com.tngtech.archunit</groupId>
  <artifactId>archunit-junit5</artifactId>
  <version>${archunit.version}</version>
  <scope>test</scope>
</dependency>
```

ArchUnit is a structural verification tool for tests. Do not include it in the production runtime dependencies of the application just to run architecture tests.

### 4.2. Forbidding Domain Dependencies on Infrastructure and Frameworks

Suppose the application's package structure is:

```text
com.acme.orders
  domain
  application
  adapter
  web
```

You can write:

```java
package com.acme.orders;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.orders")
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnAdaptersOrFrameworks =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..adapter..",
                "..web..",
                "org.springframework..",
                "jakarta.persistence.."
            );
}
```

The rule reads directly: no class in the domain may depend on adapter, web, Spring, or JPA. If someone adds an import, field, method call, or type relationship that introduces a forbidden dependency, the architecture test will report a violation.

`@AnalyzeClasses` defines the scope of bytecode to analyze. Set the root package broad enough to include all classes belonging to the module under protection, but not so broad that it pulls external libraries into the analysis scope unintentionally.

### 4.3. Preventing Application from Calling Adapters Directly

```java
@ArchTest
static final ArchRule applicationMustUsePorts =
    noClasses()
        .that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter..");
```

If the application needs to save an order, it should call a port such as `OrderRepository`. The JPA adapter implements that port and is wired in the composition root. This rule protects dependency direction: application knows the abstraction, and the adapter knows the application contract.

### 4.4. Forbidding One Feature from Depending on Another Feature Outside Public APIs

Example feature packages:

```text
com.acme.shop
  catalog
  ordering
  payment
```

A rule can forbid `ordering` from depending directly on `payment`'s internal implementation:

```java
@ArchTest
static final ArchRule orderingMustNotUsePaymentInternals =
    noClasses()
        .that().resideInAPackage("..ordering..")
        .should().dependOnClassesThat()
        .resideInAPackage("..payment.internal..");
```

If `ordering` needs payment functionality, it should depend on a public contract such as `PaymentPort` or `PaymentServiceApi`. It should not import helper classes, repositories, or SDK implementations located in internal packages.

## 5. Checking Dependency Cycles

A cycle between packages or features makes components difficult to change independently. If A depends on B and B depends on A, splitting modules or testing one side in isolation becomes harder.

### 5.1. Cycle-Free Slices Rule

ArchUnit can split packages into slices and verify that they do not form cycles:

```java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule featureSlicesMustBeAcyclic =
    slices()
        .matching("com.acme.shop.(*)..")
        .should().beFreeOfCycles();
```

The `(*)` pattern names each slice after the first subpackage under `com.acme.shop`. Adjust the pattern to match the actual structure. If the pattern is too broad or too narrow, the test may group packages incorrectly or miss features.

### 5.2. Understanding Root Causes Instead of Just Deleting Imports

When a test detects that A depends on B and B depends on A, look for the business reason:

- two modules are sharing an abstraction, but the abstraction was placed in the wrong location;
- one module calls back to fetch data that it actually needs via a port;
- two features share ownership of a single concept;
- one package contains both public API and internal implementation;
- the dependency exists merely for the convenience of calling a helper.

Common ways to resolve this:

1. Extract the shared contract into a small module with clear ownership.
2. Move the interface/port toward the consumer that needs the abstraction.
3. Use events when two features need to react to changes without direct calls.
4. Merge the two parts if they genuinely belong to the same responsibility and have no stable boundary.
5. Hide the implementation and export only the necessary API.

Do not create a catch-all `common` or `shared` package containing every type just to turn the test green. That package easily becomes a new centralized dependency hub.

## 6. Checking Layers and Access Control

A layered architecture typically has a clear dependency direction:

```mermaid
flowchart TD
    W[Web / Entry Point] --> A[Application Use Cases]
    A --> D[Domain Model and Ports]
    I[Infrastructure Adapters] --> D
    I --> A
```

For example, web calls application; application coordinates domain and ports; infrastructure implements ports. Domain knows neither web nor infrastructure.

### 6.1. Turning Layers into Rules

You can check small, readable conditions:

```java
@ArchTest
static final ArchRule domainMustNotDependOnWeb =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat().resideInAPackage("..web..");

@ArchTest
static final ArchRule applicationMustNotDependOnWeb =
    noClasses()
        .that().resideInAPackage("..application..")
        .should().dependOnClassesThat().resideInAPackage("..web..");
```

Some teams prefer using `layeredArchitecture()` to declare all layers in a single rule. Whichever API you use, state access directions clearly and avoid letting layer names obscure actual relationships.

### 6.2. Checking That Controllers Do Not Access Persistence

```java
@ArchTest
static final ArchRule webMustCallApplicationInsteadOfPersistence =
    noClasses()
        .that().resideInAPackage("..web..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..persistence..", "..adapter.repository..");
```

This rule keeps controllers focused on HTTP mapping and forwarding requests to application use cases. If a controller builds queries itself or calls a repository, the transport layer becomes coupled to persistence details.

## 7. Checking That Implementations Do Not Leak Through Public Boundaries

A module can have an API package and an implementation package:

```text
com.acme.payment
  api
    PaymentPort.java
    PaymentResult.java
  internal
    StripePaymentAdapter.java
    StripeResponseMapper.java
```

Consumers should only know `PaymentPort` and `PaymentResult`. If a public method returns `StripeResponse`, vendor details have leaked across the boundary even though the implementation class lives in the `internal` package.

### 7.1. Checking Dependencies into the Internal Package

```java
@ArchTest
static final ArchRule consumersMustNotDependOnPaymentInternals =
    noClasses()
        .that().resideOutsideOfPackage("..payment.internal..")
        .should().dependOnClassesThat()
        .resideInAPackage("..payment.internal..");
```

The idea is that no consumer outside the implementation may depend on the internal package. Verify that the package pattern matches the real structure and does not accidentally forbid the valid API package itself.

### 7.2. Visibility as an Additional Guardrail

If a class is only needed within the same package, use package-private instead of `public`:

```java
package com.acme.payment.internal;

final class StripeResponseMapper {
    PaymentResult toResult(StripeResponse response) {
        // Convert vendor type into internal contract.
        return new PaymentResult(response.reference(), response.approved());
    }
}
```

Package-private lets the compiler prevent classes from other packages from calling the mapper directly. You do not have to rely entirely on the `internal` naming convention.

### 7.3. Checking APIs via Dependency Rules and API Reviews

Architecture tests can check package dependencies, but an API review still needs to examine public signatures, generic types, annotations, exceptions, and serialized schemas. An internal class might not be imported directly yet still be exposed through a public return type or reflection metadata.

## 8. Using JPMS to Protect Module Boundaries at Compile Time

The Java Platform Module System (JPMS) provides `module-info.java` to declare which modules a module reads and which packages are exported. It adds a module-level guardrail in addition to package-based rules.

Example domain module:

```java
module com.acme.orders.domain {
    exports com.acme.orders.domain.model;
    exports com.acme.orders.domain.port;
}
```

Application module reads domain:

```java
module com.acme.orders.application {
    requires com.acme.orders.domain;
    exports com.acme.orders.application.api;
}
```

Infrastructure module implements ports:

```java
module com.acme.orders.infrastructure {
    requires com.acme.orders.domain;
    requires com.acme.orders.application;
}
```

Only packages listed in `exports` form the regular module API for other modules. Unexported packages remain encapsulated at the module level, aside from separately configured opening/reflection mechanisms.

### 8.1. Difference Between `exports` and `opens`

- `exports` allows other modules to access public types in the package under module system rules.
- `opens` allows deep reflection into the package in configured cases.

Frameworks like Spring may need reflection to create beans, proxies, or bind data. When using JPMS, open only the exact packages to the exact modules that need them rather than opening an entire module broadly.

### 8.2. When Is JPMS Suitable?

JPMS is useful when the system is genuinely organized into Java modules and the team wants compile-time enforcement at module boundaries. For Spring Boot applications or legacy systems not yet using JPMS, migrating may require more complex reflection configuration, test runtime setup, and packaging. ArchUnit can be a less intrusive starting point.

## 9. Checking Dependencies in the Build Graph

A rule may involve artifacts rather than just packages. For example, the domain module must not declare Spring Data or a database driver as a direct dependency.

### 9.1. Gradle Dependency Configuration

ArchUnit can run in test scope. However, to forbid artifacts in the dependency graph, you need to inspect build configuration or use appropriate dependency constraints/verification.

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:${archunitVersion}")
}
```

You can add tasks to inspect the dependency graph or plugins to enforce dependencies per organizational policy. Do not assume architecture tests automatically detect every library that has been resolved but is not yet referenced in bytecode.

### 9.2. Maven Dependency Tree

```bash
mvn -pl orders-domain dependency:tree
```

This command lets you inspect a module's direct and transitive dependencies. It can be combined with Maven Enforcer or internal rules to forbid disallowed groups/artifacts in the domain module.

For example, a policy might state: module `orders-domain` must not depend on `org.springframework:*`, `org.hibernate:*`, or database drivers. When checking, include transitive dependencies if the goal is to keep the runtime graph independent.

### 9.3. Do Not Equate the Dependency Graph with Code Dependencies

A dependency may sit in the graph without being referenced in code; conversely, a class loaded via reflection or SPI may not be fully recognized by static dependency tools. Use dependency graphs, architecture tests, and integration tests together when runtime boundaries need protection.

## 10. Checking Contracts at Collaboration Boundaries

Some rules are not just about dependency direction, but about the behavior promised between two components.

Examples:

- `PaymentPort` must return a clear, meaningful status when the provider declines payment.
- consumers must not depend on internal fields of provider DTOs.
- published events must maintain schema compatibility with supported consumers.
- adapters must map infrastructure errors to defined application/domain errors.

Architecture tests check structure. Contract tests check how provider and consumer understand the same protocol or API. The two test types do not replace each other.

### 10.1. Example Contract Test for a Port

```java
class PaymentGatewayContractTest {

    static void verifyDeclinedPayment(PaymentPort gateway) {
        PaymentResult result = gateway.authorize(
            new PaymentCommand("order-1", Money.vnd(100_000)));

        assertEquals(PaymentStatus.DECLINED, result.status());
        assertNotNull(result.reference());
    }
}
```

Each adapter implementation can run the shared contract test with an appropriate fixture. Thus, swapping SDKs or providers does not alter the semantics that the application relies upon.

### 10.2. Distinguishing Structure and Behavior

| Question | Appropriate Check Type |
|---|---|
| Does domain import Spring? | Architecture test |
| Do features have cyclic dependencies? | Slice/cycle rule |
| Does the module declare a forbidden driver? | Dependency graph/build rule |
| Does the adapter return the right domain error when the provider times out? | Contract/integration test |
| Does the JSON event preserve the consumer-supported schema? | Schema/contract compatibility test |
| Is the implementation package accessed by another module? | Visibility, JPMS, and architecture test |

## 11. Organizing Rules for Maintainability

If all rules live in one huge test class with scattered package strings, understanding and modifying them becomes hard. Organize rules by boundary or architectural property.

Example:

```text
src/test/java/com/acme/architecture/
  DependencyDirectionTest.java
  LayerAccessTest.java
  FeatureCycleTest.java
  PublicApiBoundaryTest.java
```

Each test class should have a name describing the invariant it protects. Use helpers or constants for repeated package patterns, but avoid building a generalized checking framework more complex than the rules being protected.

### 11.1. Writing Actionable Violation Messages

When a test fails, developers need to know:

- the violating source class;
- the depended-upon target class;
- which rule was broken;
- why this boundary exists;
- common ways to fix it.

Good messages help developers fix the architecture instead of just adding an exception to make CI green.

### 11.2. Exceptions Need an Owner and Expiration

Sometimes a temporary dependency is necessary during a migration. An allowlist can be created, but each exception should record:

- the technical/business reason;
- the exempted class/module scope;
- the responsible owner;
- the removal condition or review date.

Avoid broad exceptions like "the entire `..legacy..` package may depend everywhere." Overly broad exceptions strip the rule of value and turn old coupling into the default.

## 12. Integrating Architecture Tests into Maven, Gradle, and CI

Architectural checks only protect the system if they run regularly and their results affect whether changes are accepted.

### 12.1. Maven

Place ArchUnit in test scope and run it along with the standard test suite:

```bash
mvn test
```

If the project has a dedicated test profile, ensure the CI pipeline activates that profile. Do not place architecture tests in an optional profile that developers might accidentally skip in the main pipeline.

### 12.2. Gradle

Place ArchUnit in `testImplementation`; JUnit tests run with the `test` task:

```bash
./gradlew test
```

If using a dedicated source set or architecture task, configure CI so that the task is a required dependency of verification/check.

### 12.3. CI Pipeline

```mermaid
flowchart TD
    C[Commit / Pull Request] --> B[Compile]
    B --> U[Unit Tests]
    U --> A[Architecture Tests]
    A --> D[Dependency Policy Checks]
    D --> I[Integration / Contract Tests]
    I --> P[Package Artifact]
    P --> R[Reviewable Build Result]
```

If an architecture rule fails, the pipeline should display the violating classes/packages and block merging according to team policy. For large repositories, a fast set of rules can run on pull requests with deeper checks in the full pipeline, but do not leave critical rules as manual-only.

### 12.4. Avoiding Overly Slow Builds

- Analyze only packages/modules within the scope that needs checking.
- Use caching or the tool's import cache where appropriate.
- Avoid scanning all dependency libraries if only project code needs analysis.
- Split rules by module so failures surface close to where they originate.
- Place architecture tests in a clear verification task.

## 13. Process for Turning a Rule into an Automated Check

### Step 1: Record the Architectural Decision

Describe the boundary to protect and why. For example: the domain holds business rules, so it must not depend on frameworks or persistence adapters.

### Step 2: Choose the Subject and Target

Identify which packages/modules/classes are checked and which packages/artifacts are forbidden or allowed.

### Step 3: Choose the Relationship Type

Does the rule examine imports, method calls, field types, inheritance, annotations, the dependency graph, reflection, or runtime behavior?

### Step 4: Write the Rule in a Testable Form

Turn the principle statement into a concrete predicate. Prefer small rules with one clear reason.

### Step 5: Run the Rule Against Existing Code

Inspect actual violations. If there are many legacy violations, triage them rather than relaxing the rule immediately.

### Step 6: Fix or Record Controlled Exceptions

Move dependencies back to the proper adapter/port, hide implementations, or create a contract module. Only allow exceptions with a reason, owner, and expiration.

### Step 7: Integrate into Required Builds

Ensure tests run in Maven/Gradle and CI for all relevant changes.

### Step 8: Maintain Rules Alongside the Architecture

When packages are renamed or modules split, update rules together with structural changes. Review rule changes as architectural decisions, not just test fixes.

## 14. Common Pitfalls

- **Vague rules:** statements like "domain should be independent" do not specify packages, dependencies, or exceptions.
- **Overly broad rules:** forbidding all dependencies between packages forces workarounds or unnecessary abstractions.
- **Overly narrow rules:** checking only imports while missing method signatures, inheritance, or transitive dependencies.
- **Wrong root package analysis:** ArchUnit fails to scan the protected module or scans out-of-scope libraries.
- **Unbounded allowlists:** adding exceptions just to turn tests green renders rules ineffective.
- **Testing structure instead of behavior:** architecture tests pass, yet adapters still return wrong semantics.
- **Using architecture tests instead of visibility:** internal packages remain `public` and accessible to consumers.
- **Ignoring reflection/SPI:** static analysis cannot see every dynamically configured runtime dependency.
- **Not running in CI:** rules exist but do not prevent new violations.
- **Checking only system-wide:** failures are hard to attribute to an owning module and test time increases.
- **Not explaining why a rule exists:** developers do not understand the boundary and find ways to bypass the check.
- **Creating a common module to break cycles:** dependency cycles get turned into centralized coupling in a shared module.
- **Never reviewing old exceptions:** temporary exceptions become permanent structure.

## 15. Self-Assessment Checklist

- [ ] Does every rule have a clear subject, relation, target, direction, and scope?
- [ ] Can the rule be expressed as a pass/fail condition?
- [ ] Are source/bytecode dependencies, build graph dependencies, and runtime behavior distinguished?
- [ ] Is the domain protected from frameworks and adapters?
- [ ] Does the application depend on ports/abstractions rather than infrastructure implementations?
- [ ] Are features/modules checked for cycles?
- [ ] Are internal packages protected by visibility or module boundaries?
- [ ] Does the public API avoid leaking implementation/vendor types?
- [ ] Is ArchUnit or the appropriate tool scanning the right scope?
- [ ] Is dependency policy checked in build/CI?
- [ ] Do contract tests protect semantics at collaboration boundaries?
- [ ] Do exceptions have an owner, reason, and review date?
- [ ] Do violation messages provide enough information to fix the root cause?
- [ ] Are rules updated alongside architectural changes and reviewed?

## 16. Conclusion

A dependency rule only protects architecture when it can be verified consistently. Clearly define the governed components, relationship types, dependency direction, scope, and exceptions; then choose appropriate mechanisms such as ArchUnit, package visibility, JPMS, dependency policies, or contract tests. Put critical checks into builds and CI so violations are caught in the very change that introduces them. When that happens, loose coupling is no longer just a goal in documentation—it becomes an observable property maintained across every iteration.
