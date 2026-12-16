# Adding Architecture Checks for Dependency Direction and Internal Access

In this hands-on exercise, you will add architecture checks to a Java project to catch two categories of violations that commonly erode a loosely coupled design:

1. **Wrong-direction dependencies:** domain or application directly imports frameworks, SDKs, or infrastructure implementations.
2. **Accessing another module's internals:** one module uses internal repositories, entities, or services of another module instead of published contracts.

You will use ArchUnit to express the rules as tests, introduce an intentional violation to observe a test failure, fix the dependency with an abstraction, and re-verify. At the end, you will integrate the tests into the build and CI so every change is checked automatically.

This exercise belongs to the **Loose Coupling Design Principle** module. The goal is to keep dependency direction clean, protect module encapsulation, and reduce ripple effects when implementations change.

## 1. Learning Outcomes

Upon completion, you will be able to:

- identify packages representing domain, application, infrastructure, and composition root;
- write ArchUnit rules forbidding dependencies from inner layers to outer details;
- prevent consumer modules from accessing internal packages of provider modules;
- distinguish public contracts from implementation details;
- create a test proving the rule catches an invalid dependency;
- fix code using a port or published API;
- run architecture tests in Gradle and add them as a required CI check;
- explain the limitations of static analysis for dependencies wired via reflection, configuration, or runtime communication.

## 2. Exercise Context

Suppose an e-commerce application is organized into packages within a single Java repository. The team wants to cleanly separate Orders, Payments, and Inventory so modules can evolve independently.

Initial structure:

~~~text
com.acme
├── orders
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
├── payments
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
├── inventory
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
├── integration
│   └── payment
└── bootstrap
~~~

Meaning of the packages:

| Package | Responsibility |
|---|---|
| `orders.domain` | Order business rules and domain model |
| `orders.application` | Use cases, orchestration, and ports needed by Orders |
| `orders.api` | Public contract published to other consumers, if any |
| `orders.infrastructure` | Repository implementations and technical integrations of Orders |
| `payments.*` | Corresponding parts owned by Payments |
| `inventory.*` | Corresponding parts owned by Inventory |
| `integration.payment` | Adapter connecting application ports to the payment provider |
| `bootstrap` | Composition root, where concrete implementations are wired |

A key principle of this exercise: consumers depend only on published contracts or consumer-owned abstractions. Consumers must not import internal packages of providers.

### 2.1. Desired Dependency Direction

~~~mermaid
flowchart TD
    B["Bootstrap / Composition Root"]
    I["Infrastructure and Integration"]
    A["Application"]
    D["Domain"]
    X["Frameworks / SDK / Database"]
    B --> I
    B --> A
    I --> A
    I --> D
    I --> X
    A --> D
~~~

Domain does not depend on application, infrastructure, or frameworks. Application uses domain and its own ports. Infrastructure implements ports and communicates with external technologies. Bootstrap knows implementations to assemble the object graph.

### 2.2. Inter-Module Access Rules

Orders may use public contracts of Payments, such as a query API published by Payments. Orders must never directly use:

- Payments domain aggregates;
- internal Payments application services;
- Payments repository implementations;
- Payments ORM entities;
- Payments provider SDK clients.

If Orders needs to authorize a payment, a port belonging to Orders's use case can describe the required capability. An integration adapter implements that port and is wired by bootstrap.

## 3. Project Preparation

The steps below assume Java, JUnit 5, and Gradle. If your repository uses Maven or a different Java version, keep the principles intact and adapt configuration to the current build.

### 3.1. Verify source layout

Ensure source code lives under the chosen root package, for example:

~~~text
src/main/java/com/acme/...
src/test/java/com/acme/architecture/...
~~~

ArchUnit inspects compiled bytecode. Package scanning must cover all modules under check, not just one service's package.

### 3.2. Add ArchUnit

In `build.gradle.kts`:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<approved-version>")
}
~~~

Replace the placeholder with a version approved by the repository. If the project manages dependencies via a version catalog, place the version in the catalog instead of scattering declarations.

Verify the JUnit 5 test engine is configured. With Gradle:

~~~kotlin
tasks.test {
    useJUnitPlatform()
}
~~~

Do not add a second test engine dependency if the project already has equivalent configuration.

### 3.3. Run existing tests before making changes

Run:

~~~bash
./gradlew test
~~~

Record the baseline result. If tests already fail before adding architecture rules, triage existing failures so they are not confused with violations reported by new rules.

## 4. Step 1 — Define and Document the Rules

Before writing code, express rules as verifiable statements.

| ID | Rule | Violation Example |
|---|---|---|
| AR-01 | Domain must not depend on application, infrastructure, or frameworks | Order domain imports Spring Data |
| AR-02 | Application must not depend on infrastructure implementations | Order use case directly creates a JPA repository |
| AR-03 | Application must not import provider SDKs | Payment use case imports vendor SDK |
| AR-04 | External modules must not access internal Payments packages | Orders calls Payments internal repository |
| AR-05 | Modules depend only on published public APIs | Inventory imports Payments domain aggregate |
| AR-06 | Composition root is where concrete implementations are wired | Controller calls `new` on provider client |

Not every rule needs a separate test. A single rule can cover multiple packages, provided its name and failure message pinpoint the exact violation.

### 4.1. Distinguish valid and invalid dependencies

| Declared Dependency | Allowed? | Reason |
|---|---:|---|
| `orders.application` → `orders.domain` | Yes | Use case uses domain rules |
| `orders.domain` → Spring/JPA | No | Domain becomes coupled to frameworks |
| `orders.application` → `orders.infrastructure` | No | Application knows implementations |
| `orders.application` → `payments.infrastructure` | No | Consumer crosses module boundary |
| `integration.payment` → `orders.application.port` | Yes | Adapter implements consumer-owned port |
| `bootstrap` → `integration.payment` | Yes | Composition root wires implementations |
| `orders` → `payments.api` | Conditional | Only when that API is a published contract and genuinely needed |

### 4.2. Choose concrete package patterns

In the example, patterns look like:

- `..domain..`;
- `..application..`;
- `..infrastructure..`;
- `com.acme.payments.api..`;
- `com.acme.payments.application..`;
- `com.acme.payments.domain..`;
- `com.acme.payments.infrastructure..`.

Adjust patterns to match real packages. A pattern that is too broad may miss packages; a pattern that is too narrow may accidentally allow new packages through.

## 5. Step 2 — Create `ArchitectureRulesTest`

Create the file:

~~~text
src/test/java/com/acme/architecture/ArchitectureRulesTest.java
~~~

Contents:

~~~java
package com.acme.architecture;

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
    static final ArchRule domainMustNotDependOnOuterLayers =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..application..",
                "..infrastructure..",
                "..bootstrap.."
            );

    @ArchTest
    static final ArchRule domainMustNotDependOnFrameworks =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "javax.persistence.."
            );

    @ArchTest
    static final ArchRule applicationMustNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");

    @ArchTest
    static final ArchRule applicationMustNotDependOnProviderSdk =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.vendor.payment..",
                "com.vendor.inventory.."
            );

    @ArchTest
    static final ArchRule otherModulesMustNotAccessPaymentInternals =
        noClasses()
            .that().resideInAnyPackage(
                "com.acme.orders..",
                "com.acme.inventory.."
            )
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.acme.payments.application..",
                "com.acme.payments.domain..",
                "com.acme.payments.infrastructure.."
            );
}
~~~

ArchUnit imports can be auto-added by your IDE. If the repository uses different package patterns, update the patterns in the rules before running.

### 5.1. Why use `noClasses`?

`noClasses` describes what must not occur. The rule selects source classes with `that()`, then selects forbidden target classes with `dependOnClassesThat()`. When at least one matching dependency exists, the rule fails and ArchUnit reports both the source class and the target class.

### 5.2. Why exclude test classes from scanning?

Tests sometimes intentionally create violating dependencies or fixtures to prove rules work. `ImportOption.DoNotIncludeTests` ensures rules evaluate production classes. If test fixtures live in a separate source set, configure scanning explicitly instead of accidentally scanning test output.

### 5.3. Why have a separate rule for frameworks?

The `infrastructure` package may not contain every framework dependency. Domain must be protected from Spring, JPA, or technical libraries even when those dependencies reside outside the application's internal packages.

The forbidden framework list should match project architecture. Do not blindly forbid packages if domain legitimately relies on an approved neutral abstraction or annotation.

### 5.4. Why forbid accessing Payments internals?

The last rule permits Orders and Inventory to depend only on what Payments publishes. If a consumer imports a class from Payments `application`, `domain`, or `infrastructure`, the test fails.

This is a package-level dependency check. It helps protect encapsulation, though it should be paired with visibility modifiers, module systems, and contract reviews to fully safeguard public APIs.

## 6. Step 3 — Run Tests and Read Output

Run only the architecture tests:

~~~bash
./gradlew test --tests '*ArchitectureRulesTest'
~~~

If the current codebase already has violations, tests may fail immediately. Read the source and target classes listed in the report.

Example illustrative message:

~~~text
Architecture Violation:
Class com.acme.orders.application.CheckoutService
depends on class
com.acme.payments.infrastructure.PaymentRepository
Rule:
otherModulesMustNotAccessPaymentInternals
~~~

Exact output formatting depends on the ArchUnit version and test runner. What to identify is:

1. which class creates the dependency;
2. which package the target class belongs to;
3. which rule was violated;
4. whether the dependency comes from a field, method signature, annotation, inheritance, or method call.

Do not simply tweak the test to pass. Identify why the consumer needed internal details and convert that need into an appropriate contract.

## 7. Step 4 — Create an Intentional Violation

Suppose `CheckoutService` needs to authorize payment. An incorrect implementation imports an internal repository or application service of Payments.

~~~java
package com.acme.orders.application;

import com.acme.payments.infrastructure.PaymentRepository;

public class CheckoutService {
    private final PaymentRepository payments;

    public CheckoutService(PaymentRepository payments) {
        this.payments = payments;
    }

    public void checkout(OrderId orderId) {
        payments.createAuthorization(orderId.value());
    }
}
~~~

This code violates the architecture because:

- Orders knows how Payments stores data;
- the consumer directly calls an internal implementation;
- `PaymentRepository` can change when Payments switches databases;
- payment invariants can be bypassed;
- Orders tests must know Payments persistence details.

Even if `PaymentRepository` is a `public` class in Java, that only means the compiler allows access. It does not mean the class is a module's public contract.

### 7.1. Confirm the rule detects the violation

Temporarily keep the violating code and run `ArchitectureRulesTest`. The rule `otherModulesMustNotAccessPaymentInternals` must fail.

If the test still passes, check:

- whether package declarations in source match the pattern;
- whether ArchUnit scanning covers that class;
- whether the class compiled into the scanned source set;
- whether the import actually produces a bytecode dependency;
- whether the test is excluded or skipped by the Gradle task.

Once you confirm the rule catches the violation, proceed to fixing the code.

## 8. Step 5 — Fix the Dependency with an Abstraction

Checkout needs the capability to authorize payment, not knowledge of which repository Payments uses to store data. Declare a port tailored to the use case's needs.

### 8.1. Create the port on the Orders side

~~~java
package com.acme.orders.application.port;

public interface PaymentAuthorizer {
    AuthorizationOutcome authorize(AuthorizationRequest request);
}
~~~

The types `AuthorizationRequest` and `AuthorizationOutcome` belong to the contract Orders needs. They should not contain ORM entities or provider SDK types.

### 8.2. Inject the port into the use case

~~~java
package com.acme.orders.application;

import com.acme.orders.application.port.PaymentAuthorizer;
import com.acme.orders.application.port.AuthorizationRequest;
import com.acme.orders.application.port.AuthorizationOutcome;

public class CheckoutService {
    private final PaymentAuthorizer paymentAuthorizer;

    public CheckoutService(PaymentAuthorizer paymentAuthorizer) {
        this.paymentAuthorizer = paymentAuthorizer;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        AuthorizationOutcome outcome =
            paymentAuthorizer.authorize(command.toAuthorizationRequest());

        return CheckoutResult.from(outcome);
    }
}
~~~

`CheckoutService` knows only the capability and application-owned data types. It does not instantiate an SDK client, access a Payments repository, or query a dependency container.

### 8.3. Create an adapter at the integration boundary

~~~java
package com.acme.integration.payment;

import com.acme.orders.application.port.PaymentAuthorizer;
import com.acme.orders.application.port.AuthorizationRequest;
import com.acme.orders.application.port.AuthorizationOutcome;
import com.vendor.payment.ProviderClient;
import com.vendor.payment.ProviderRequest;
import com.vendor.payment.ProviderResponse;

public final class ProviderPaymentAdapter implements PaymentAuthorizer {
    private final ProviderClient providerClient;

    public ProviderPaymentAdapter(ProviderClient providerClient) {
        this.providerClient = providerClient;
    }

    @Override
    public AuthorizationOutcome authorize(AuthorizationRequest request) {
        ProviderRequest providerRequest =
            ProviderMapper.toProviderRequest(request);

        ProviderResponse response = providerClient.authorize(providerRequest);

        return ProviderMapper.toApplicationOutcome(response);
    }
}
~~~

The adapter depends on the consumer's port and the provider's SDK. If the provider changes its SDK or schema, mapping changes inside the integration boundary. Orders continues using the same contract.

In a large project, the port can live in a separate application module and the adapter in a separate integration module. What matters is that dependency direction is visible in the build graph.

### 8.4. Wire at the composition root

~~~java
package com.acme.bootstrap;

import com.acme.orders.application.port.PaymentAuthorizer;
import com.acme.integration.payment.ProviderPaymentAdapter;
import com.vendor.payment.ProviderClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PaymentIntegrationConfiguration {
    @Bean
    PaymentAuthorizer paymentAuthorizer(ProviderClient providerClient) {
        return new ProviderPaymentAdapter(providerClient);
    }
}
~~~

Bootstrap knows both the abstraction and the implementation and connects them via dependency injection. Domain and use cases do not need to know the concrete provider.

### 8.5. Re-run architecture tests

After replacing the dependency:

~~~bash
./gradlew test --tests '*ArchitectureRulesTest'
~~~

The expected result is all rules passing. If `applicationMustNotDependOnProviderSdk` fails, check whether the SDK still appears in an application package or public signature.

## 9. Step 6 — Protect Public APIs and Internal Packages

Package-level rules catch consumers accessing implementations. Clarity can be further improved by organizing public APIs and internal packages by convention.

### 9.1. Example Payments module structure

~~~text
com.acme.payments
├── api
│   ├── PaymentStatusQuery.java
│   └── PaymentStatus.java
├── application
│   ├── AuthorizePaymentHandler.java
│   └── port
├── domain
│   ├── Payment.java
│   └── PaymentPolicy.java
└── infrastructure
    ├── PaymentRepositoryJpa.java
    └── ProviderClientConfiguration.java
~~~

Only `api` is the published surface for other modules. The remaining packages are internal to Payments by team convention.

### 9.2. Rule protecting the public API itself

Besides forbidding consumers from accessing internal packages, you can ensure the public API does not depend on implementations or SDKs. For example:

~~~java
@ArchTest
static final ArchRule paymentApiMustNotDependOnInfrastructure =
    noClasses()
        .that().resideInAPackage("com.acme.payments.api..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "com.acme.payments.infrastructure..",
            "com.vendor.payment.."
        );
~~~

This rule prevents SDK or infrastructure types from leaking through the public API. When adding a new internal package to a module, update both the forbidden package list and consumer access rules to protect the new package from day one.

### 9.3. Verify public APIs do not expose internal types

An API can reside in the `api` package while still returning `PaymentEntity` or `ProviderResponse`. In that case, the package location rule passes yet the abstraction still leaks.

Review public method signatures and consider adding rules that inspect dependency types. Public contracts should use API-owned types or explicitly managed shared contracts, never exposing persistence entities or SDK types.

### 9.4. Use the Java Module System when appropriate

In projects using JPMS, `module-info.java` can export API packages while hiding internal packages:

~~~java
module com.acme.payments {
    exports com.acme.payments.api;
}
~~~

JPMS strengthens visibility control at the module level. It does not replace architecture tests for dependency direction, module graphs, or systems still running on the classpath.

## 10. Step 7 — Add Dependency Cycle Checks

Dependency cycles between modules increase coupling and make changes hard to isolate. ArchUnit can check slices by package.

~~~java
import com.tngtech.archunit.library.dependencies.SlicesRuleDefinition;

@ArchTest
static final ArchRule modulesShouldBeFreeOfCycles =
    SlicesRuleDefinition.slices()
        .matching("com.acme.(*)..")
        .should().beFreeOfCycles();
~~~

The pattern must match package structure. If the root package contains groups that are not business modules, narrow the pattern or write separate rules for the modules under check.

When a cycle appears, do not simply move an interface into another package to make the graph acyclic. Inspect which consumer owns the abstraction, which capability needs to be published, and whether two modules are sharing a single responsibility.

## 11. Step 8 — Run Tests in Gradle and CI

Architecture tests protect boundaries only when they run regularly and act as merge gates.

### 11.1. Run locally

Run the entire test suite:

~~~bash
./gradlew test
~~~

Or run only the architecture test group:

~~~bash
./gradlew test --tests '*ArchitectureRulesTest'
~~~

If multiple architecture test classes exist, adopt a consistent naming convention or create a dedicated task wired into verification lifecycle checks.

### 11.2. GitHub Actions example

~~~yaml
name: Build and architecture checks

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run tests and architecture rules
        run: ./gradlew test
~~~

Adjust Java versions, action versions, and build commands to fit the repository. In branch protection settings, mark the `verify` job as a required status check before merging.

### 11.3. When should tasks be split?

If architecture tests are fast, running them alongside unit tests is straightforward. If tests scan many modules and take noticeable time, a separate task can be created, provided it is still invoked by `check`/verification or a required CI workflow.

Never leave important rules running only on developer machines without a CI gate.

### 11.4. Keep CI deterministic

Architecture tests should not call the network, production databases, or external services. They analyze compiled classes. The same commit and toolchain should always yield consistent results.

## 12. Step 9 — Handle Legacy Violations Without Disabling Rules

An existing codebase may already contain wrong dependencies. Turning every rule into a hard failure immediately could block every pull request in CI.

### 12.1. Capture a baseline

Run the rules on the main branch and record existing violations. Classify them:

- critical violations to fix first;
- legacy violations scheduled for planned cleanup;
- accepted architectural exceptions;
- false positives caused by inaccurate package patterns.

### 12.2. Block new violations

Use a baseline or diff-checking mechanism to prevent pull requests from introducing new violations. Simultaneously create tracked issues with owners and milestones to burn down legacy violations.

### 12.3. Keep exceptions narrow

If a specific class needs a special dependency, document the rationale, owner, and review expiration date. Avoid excluding entire packages or disabling whole rules.

### 12.4. Never turn a baseline into a permanent exemption

Track remaining violation counts and update the baseline as violations are fixed. A baseline that never shrinks merely records architectural debt without driving progress.

## 13. Validate Rules with Negative and Positive Cases

An architecture test can pass simply because the rule matched no classes, scanned the wrong package, or wrote overly loose conditions. Verify both directions.

### 13.1. Negative case

Create a class in `application` importing an `infrastructure` class. Expect `applicationMustNotDependOnInfrastructure` to fail.

### 13.2. Positive case

Create an `application` class depending on `domain` or an `application`-owned port. Expect the rule to pass.

### 13.3. Verify package scanning

Place a fixture class inside a real module package and verify ArchUnit sees it. If tests operate on `JavaClasses` directly, ArchUnit test utilities can evaluate rules against class sets constructed inside tests.

### 13.4. Verify exceptions

If an exemption is allowed, verify only the designated class or package is exempted. Another class with the same dependency type must still be caught.

### 13.5. Check when a new package is added

Create a new module package in a fixture and verify rules apply by convention. If rules hardcode module names, they must be updated when new modules appear; if rules use general patterns, verify they do not accidentally scan unintended packages.

## 14. Self-Directed Exercises

Complete the following tasks on your practice project or a sample repository.

### Task A — Draw the Dependency Map

1. List `domain`, `application`, `infrastructure`, and `bootstrap` packages.
2. Identify each module's public API package.
3. Mark which modules are allowed to depend on which modules.
4. Record at least three existing dependencies that risk exposing implementations.

**Deliverable:** a dependency diagram and a team-agreed list of rules.

### Task B — Write Rules for Dependency Direction

1. Create `ArchitectureRulesTest`.
2. Forbid `domain` from depending on `application` and `infrastructure`.
3. Forbid `domain` from depending on chosen frameworks.
4. Forbid `application` from depending on `infrastructure` and provider SDKs.
5. Run tests and save output.

**Deliverable:** automated tests with rule names that clearly express intent.

### Task C — Protect Internal Packages

1. Choose Payments as the provider module.
2. Identify the `api` package and internal packages.
3. Write a rule forbidding Orders and Inventory from accessing Payments internals.
4. Create a violating class to prove the test fails.
5. Refactor that class to use a public contract or port.

**Deliverable:** a test that fails before refactoring and passes afterward.

### Task D — Check for Cycles

1. Add a rule detecting dependency cycles.
2. Create or identify a cycle in a fixture.
3. Inspect the cycle report.
4. Propose a fix based on abstraction ownership.

**Deliverable:** the rule and an explanation of the refactoring direction.

### Task E — Integrate into CI

1. Ensure Gradle `test` runs the architecture tests.
2. Add or update the CI workflow.
3. Mark the check as required before merge.
4. Open a test pull request containing a violating dependency.
5. Verify CI blocks merge and provides actionable messages.

**Deliverable:** a pipeline report proving rules run on pull requests.

## 15. Completion Criteria

| Criterion | Satisfactory When |
|---|---|
| Package map | Layers and modules are clearly identified |
| Dependency direction | Rules catch wrong-direction `domain`/`application` dependencies |
| Internal access | Consumers cannot import internal Payments packages |
| Negative test | Invalid dependencies fail architecture tests |
| Positive test | Valid dependencies continue passing |
| Refactoring | Consumers use ports or public contracts |
| Cycle check | Dependency cycles are detected if present |
| Build | Gradle runs architecture tests during verification |
| CI | Required check executes on pull requests |
| Ownership | Rules have documentation and maintainers |

## 16. Common Troubleshooting and Fixes

### 16.1. Tests pass despite adding an invalid dependency

Check package scanning, `importOptions`, source sets, and whether the class compiled. Confirm the rule targets the right source and target packages.

### 16.2. Rule fails on too many valid classes

Patterns may be too broad or layers inaccurately defined. Narrow package patterns, account for `bootstrap`, or distinguish integration adapters from the application layer. Do not add wholesale suppressions.

### 16.3. New modules are not checked

If rules hardcode `orders` and `payments`, new modules fall outside scope. Consider general package conventions or build-graph checks per module.

### 16.4. Application does not import infrastructure yet still invokes implementations

Dependencies may be instantiated via reflection, service locators, or class names in configuration. Bytecode-based architecture tests cannot catch every string-based dependency. Pair with configuration reviews, context tests, and runtime checks.

### 16.5. Public API still exposes ORM entities

Package location rules verify only where classes live. Inspect public signatures and add rules or API reviews to prevent entities, SDK types, or internal exceptions from entering contracts.

### 16.6. CI does not run architecture tests

Check that the test task enables JUnit Platform, test patterns are discovered, the job runs the right module, and the required status check is enabled in branch protection.

### 16.7. Tests run slowly or flakily

Limit scanned packages, avoid importing unnecessary test classes, never connect to external infrastructure, and split rules by module in large codebases.

## 17. Limitations of Static Checks

ArchUnit checks dependencies visible in bytecode such as fields, method signatures, method calls, annotations, and inheritance. It cannot independently prove every runtime dependency.

Cases requiring additional checks:

- reflection or dynamic class loading;
- Spring profiles and bean conditions;
- service locators or registries;
- class and package names in configuration files;
- SQL querying another module's schema;
- HTTP, RPC, or message brokers;
- shared caches or files;
- plugin-loaded dependencies;
- database permissions and credentials.

Combine architecture tests with context tests, contract tests, database permissions, configuration reviews, tracing, and integration tests. Static rules are one layer of defense, not the sole proof of independence.

## 18. Pre-Merge Checklist

- [ ] Domain does not import application, infrastructure, or forbidden frameworks.
- [ ] Application does not depend on infrastructure implementations or provider SDKs.
- [ ] Consumers do not access internal packages of other modules.
- [ ] Public contracts do not expose entities, repositories, or SDK types.
- [ ] Adapters implement ports and are wired at the composition root.
- [ ] Dependency cycles are checked.
- [ ] Negative cases prove rules detect violations.
- [ ] Positive cases prove valid dependencies are not blocked.
- [ ] Architecture tests run during Gradle verification.
- [ ] CI runs tests on pull requests and required checks are enabled.
- [ ] Exceptions have bounded scope, owners, and review dates.
- [ ] Dynamic dependencies and runtime data access are reviewed separately.

## 19. Key Takeaways

- Define dependency direction and package ownership before writing rules.
- Domain and application should depend on abstractions shaped around their needs.
- Consumers use public APIs or ports, never accessing providers' internal repositories, entities, or services.
- ArchUnit turns package and dependency rules into repeatable automated tests.
- Validate both negative and positive cases to avoid rules that are too loose or too broad.
- The composition root is where concrete implementations are wired.
- CI must run architecture tests and enforce them as merge gates.
- Legacy violations are handled via baselines and blocking new violations, never by disabling rules.
- Static analysis must be complemented by configuration tests, contract tests, data access permissions, and runtime observation.

Upon completing this exercise, the repository has an automated rule suite checking dependency direction and internal access. Every pull request is evaluated against the same standard, helping the team catch new coupling early and preserve implementation replaceability without exposing internal details to consumers.
