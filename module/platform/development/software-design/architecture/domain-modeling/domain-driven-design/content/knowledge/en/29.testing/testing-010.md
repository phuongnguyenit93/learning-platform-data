# Architecture Testing to Detect Boundary-Violating Dependencies

In Domain-Driven Design (DDD), a model can be divided into multiple Aggregates, modules, and Bounded Contexts so each part protects its own business rules. Yet architecture diagrams capture intent only at a single point in time. As multiple developers contribute, a convenient import, a cross-module repository call, or an inverted dependency can silently erode boundaries.

**Architecture Testing** turns structural rules into automated checks running alongside the project's test suite. It helps catch wrong-way dependencies, dependency cycles, accesses into another Bounded Context's internals, and framework leakage into the domain model early.

In DDD, this kind of testing safeguards decisions such as: Domain does not depend on Infrastructure; Application orchestrates use cases via abstractions; each Bounded Context owns its internal model; contexts communicate through published contracts. It does not replace business behavior testing, yet keeps agreed architectural boundaries intact as code evolves.

## 1. Why Is Architecture Testing Needed?

### 1.1. Code Still Runs Even When Architecture Is Broken

Suppose a project has this structure:

~~~text
ordering/
  domain/
  application/
  adapter/
    web/
    persistence/
billing/
  domain/
  application/
  adapter/
~~~

The design intent is:

- Domain holds the business model and rules.
- Application orchestrates use cases.
- Adapters connect REST, databases, message brokers, and external systems.
- Ordering and Billing are two Bounded Contexts with separate models.

A code change might introduce a dependency such as:

~~~java
// Inside ordering/domain
import billing.adapter.persistence.BillingJpaRepository;
~~~

Or:

~~~java
// Inside ordering/application
import billing.domain.InternalInvoice;
~~~

The application can still compile and run. Yet Ordering now knows Billing's storage details or internal model. When Billing changes its schema or invoice calculation, Ordering may have to change too.

Without automated checks, violations like this often go unnoticed until widespread changes span multiple modules.

### 1.2. Architecture Documentation Does Not Enforce Rules Automatically

A document might state "Domain does not depend on Infrastructure". Yet the compiler does not treat that as an enforceable rule unless the code uses module boundaries or corresponding checks.

Architecture tests bring rules into CI. When a commit introduces an inverted dependency, the test fails and points out exactly which class depends on which class.

### 1.3. Architecture Must Be Continuously Protected

During development, architectural decisions frequently erode due to:

- Importing an internal class for quick reuse.
- Calling a concrete implementation directly instead of using a port.
- Placing ORM annotations directly onto domain models.
- Introducing cyclic dependencies across packages.
- Using another context's Entity as an API data type.
- Letting controllers access repositories directly.

Architecture testing makes these rules part of the Definition of Done.

## 2. What Is an Architecture Test?

An architecture test is an automated test verifying code structure and dependency relationships against chosen architectural rules.

It typically analyzes:

- Packages and modules containing classes.
- Which classes depend on which classes.
- Dependency direction across layers.
- Dependency cycles across packages or slices.
- Access restrictions on internal packages.
- Annotations, interfaces, or types permitted in specific regions.
- Boundaries between Bounded Contexts.

### 2.1. Architecture Fitness Functions

An Architecture Fitness Function is a repeatable check evaluating an architectural characteristic. Examples:

- Bounded Contexts have no cyclic dependencies.
- Domain imports neither Spring nor JPA.
- Web adapters do not invoke persistence adapters directly.
- Ordering does not reference Billing's internal model.
- Modules depend only on published APIs.

A useful fitness function produces clear pass/fail outcomes, runs in pipelines, and ties back to a meaningful architectural decision.

### 2.2. Distinguishing from Other Test Types

| Test Type | Primary Question | Example |
|---|---|---|
| Unit test | Is a small rule right? | Order rejects submit when no lines exist |
| Integration test | Do real components work together? | Repository saves and loads Order properly |
| Contract test | Do both sides understand the same contract? | Consumer handles `OrderSubmitted` schema properly |
| Architecture test | Do structure and dependencies match design? | Domain does not depend on JPA |
| End-to-end test | Does a complete user workflow succeed? | Place order, pay, and ship |

These test types complement one another. A passing integration test does not prove Bounded Contexts are properly decoupled. Likewise, a passing architecture test does not prove billing math is accurate.

## 3. Translating DDD Decisions into Testable Rules

Before writing tests, identify the boundaries the architecture intends to protect. Avoid starting from a generic list of boilerplate rules.

### 3.1. Layer Rules

A common structure:

~~~mermaid
flowchart TD
    A["Inbound Adapter<br/>REST / Message / Job"] --> B["Application<br/>Use Case"]
    B --> C["Domain<br/>Entity / Value Object / Domain Service"]
    B --> D["Ports"]
    E["Outbound Adapter<br/>JPA / Broker / HTTP"] --> D
~~~

Desired dependency direction:

- Domain depends only on domain code and strictly necessary core libraries.
- Application can depend on Domain and ports used by use cases.
- Adapters can depend on Application contracts and required Domain types.
- Domain never directly invokes databases, brokers, or HTTP clients.
- Adapters must not become the home of core business rules.

For instance, the `OrderRepository` interface can reside in application or domain depending on project layout. Its JPA implementation resides in the persistence adapter and depends on that interface. Exact placement should stay consistent with the chosen architecture.

### 3.2. Bounded Context Rules

Each Bounded Context owns its own model and ubiquitous language. Ordering should not import `billing.domain.Invoice` just to read an invoice's status.

Instead, two contexts coordinate through:

- Published Integration Events.
- Stable APIs/contracts.
- Published Language.
- Anti-Corruption Layers to translate external models.

Architecture tests can forbid depending on another context's internal packages while permitting dependencies on published contract packages.

### 3.3. Aggregate Rules

The Aggregate Root is the entry point for changing state inside an aggregate. If a project organizes packages per aggregate, internal packages can be guarded so external code does not directly modify child Entities.

Example:

~~~text
ordering/
  order/
    api/
      OrderId.java
      OrderSummary.java
    internal/
      Order.java
      OrderLine.java
      OrderRepository.java
~~~

This convention is meaningful only if code keeps internal types inside the package and exposes only necessary APIs. Architecture tests detect dependencies into `internal`, while compile-time accessibility should be reinforced via package visibility or the Java Module System when appropriate.

Package names alone do not guarantee proper aggregate boundaries. Aggregate boundaries must still be determined by invariants and business rules.

### 3.4. Domain Model Rules

If a project chooses a framework-independent domain model, rules can state:

- Domain does not depend on Spring.
- Domain does not depend on JPA/Hibernate.
- Domain does not depend on servlet, REST, or message brokers.
- Domain does not call repository implementations.

A project might intentionally place persistence annotations on domain Entities. In that case, do not blindly enforce a "ban all JPA annotations" rule; test the actual committed boundary.

## 4. Using ArchUnit to Test Java Structure

ArchUnit is a library for writing tests verifying dependencies and structure in Java code. Rules are written in Java and execute with JUnit.

### 4.1. Adding the Dependency

With Gradle Kotlin DSL:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<version>")
}
~~~

Replace `<version>` with the ArchUnit version chosen and centrally managed by the project. Ensure JUnit 5 is configured like other tests.

### 4.2. Example Package Layout

~~~text
com.acme.shop/
  ordering/
    domain/
    application/
    adapter/
      web/
      persistence/
  billing/
    domain/
    application/
    adapter/
      web/
      persistence/
  contracts/
    billing/
    ordering/
~~~

Package patterns in subsequent examples must be adapted to your project's actual package structure.

### 4.3. Checking That Domain Does Not Depend on Infrastructure

~~~java
package com.acme.shop.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.shop",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class DomainDependencyTest {

    @ArchTest
    static final ArchRule domain_must_not_depend_on_outer_layers =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..application..",
                "..adapter..",
                "..infrastructure..",
                "org.springframework..",
                "jakarta.persistence..",
                "javax.persistence.."
            );
}
~~~

This rule inspects static dependencies originating from classes inside domain packages. If a domain class imports a repository implementation or annotation from forbidden packages, the test fails.

`ImportOption.DoNotIncludeTests` excludes test classes from analysis. If the project has test fixture packages or generated code, configure appropriate import options.

The following `@ArchTest` snippets are fields you can add to a test class configured with `@AnalyzeClasses`. Place static imports at the top of the test file and adapt package patterns to your project.

### 4.4. Checking Dependency Direction Across Layers

ArchUnit provides `layeredArchitecture()` to express layer relationships:

~~~java
import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@ArchTest
static final ArchRule layers_must_follow_dependency_direction =
    layeredArchitecture()
        .consideringAllDependencies()
        .layer("Domain").definedBy("..domain..")
        .layer("Application").definedBy("..application..")
        .layer("Adapters").definedBy("..adapter..", "..infrastructure..")
        .whereLayer("Domain")
            .mayOnlyBeAccessedByLayers("Application", "Adapters")
        .whereLayer("Application")
            .mayOnlyBeAccessedByLayers("Adapters")
        .whereLayer("Adapters")
            .mayNotBeAccessedByAnyLayer();
~~~

This rule enforces dependencies flowing from adapters to application to domain. It controls which layers may access which layers.

To prevent Domain from depending outward on Application/Adapters, pair it with `domain_must_not_depend_on_outer_layers` above. Some projects include extra layers or shared packages; declare them explicitly instead of ignoring unmatched dependencies.

### 4.5. Checking Packages for Dependency Cycles

Dependency cycles cause changes in one module to cascade into another and blur boundaries:

~~~java
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@ArchTest
static final ArchRule bounded_context_packages_must_be_acyclic =
    slices()
        .matching("com.acme.shop.(*)..")
        .should()
        .beFreeOfCycles();
~~~

With this package pattern, `(*)` captures top-level slices directly under `com.acme.shop`, such as `ordering`, `billing`, or `contracts`.

If Ordering depends on Billing and Billing also depends on Ordering, the test flags the cycle. Revisit contracts or orchestration direction. An application-level workflow can coordinate both contexts via events/ports without letting the two domains depend directly on each other.

### 4.6. Forbidding One Bounded Context from Accessing Another's Internals

Suppose Billing publishes contracts in `billing.api` and keeps its internal model in `billing.domain` and `billing.adapter.persistence`.

~~~java
@ArchTest
static final ArchRule ordering_must_not_depend_on_billing_internals =
    noClasses()
        .that().resideInAPackage("com.acme.shop.ordering..")
        .should().dependOnClassesThat().resideInAnyPackage(
            "com.acme.shop.billing.domain..",
            "com.acme.shop.billing.application..",
            "com.acme.shop.billing.adapter.."
        );
~~~

Ordering may still depend on published contracts, such as `com.acme.shop.billing.api..` or `com.acme.shop.contracts.billing..`, depending on design. Crucially, the rule bans internal packages while leaving legal communication channels explicit.

Do not open up the entire `billing..` package merely to reuse one DTO. Doing so defeats the boundary the test aims to protect.

## 5. Testing Access Control for Aggregates and Internal Modules

### 5.1. Encapsulating Internal Packages

If Order's internal components live in `ordering.order.internal`, other packages should not depend directly on them.

A rule can restrict dependencies:

~~~java
@ArchTest
static final ArchRule other_modules_must_not_use_order_internals =
    noClasses()
        .that().resideInAnyPackage(
            "com.acme.shop.billing..",
            "com.acme.shop.fulfillment..",
            "com.acme.shop.support.."
        )
        .should().dependOnClassesThat()
        .resideInAPackage("com.acme.shop.ordering.order.internal..");
~~~

Consumers needing Order data should use published APIs/read models. State-changing commands must pass through the Aggregate Root's behavior or corresponding use cases.

### 5.2. Leveraging Java Language Features for Stronger Protection

Architecture tests provide automated guardrails, while Java visibility and the module system prevent violations at compile time:

- Keep classes/constructors package-private when only that package should use them.
- Make public only the APIs strictly needed.
- Use JPMS `exports` to publish packages and `requires` to declare module dependencies when using the Java Module System.
- Split into separate build modules when Bounded Contexts need stronger compile-time boundaries.

If internal classes remain `public` and packages are exported broadly, tests can catch bad dependencies yet the compiler still permits them. Combining multiple layers of protection works best.

### 5.3. Do Not Force Every Aggregate into Its Own Package If Unfitting

Package-per-aggregate is an organizational option, not a mandatory DDD requirement. Modules or packages can be structured by business capability. Write rules only when conventions reflect real system boundaries.

## 6. Checking Adapter and Persistence Boundaries

### 6.1. Web Adapters Must Not Call Persistence Adapters Directly

A controller should accept requests, call an application use case, and map results to responses. It should not directly invoke JPA repository implementations.

~~~java
@ArchTest
static final ArchRule web_adapters_must_not_access_persistence_adapters =
    noClasses()
        .that().resideInAPackage("..adapter.web..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter.persistence..");
~~~

This rule prevents controllers from bypassing the application layer and calling database adapters directly. Adjust patterns if your project uses different package names.

### 6.2. Persistence Implementations Depend on Ports

Application or domain layers can declare repository ports:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

The persistence adapter implements the port:

~~~java
public final class JpaOrderRepository implements OrderRepository {
    // Converts between domain model and persistence model.
}
~~~

Architecture tests can ensure domain/application never depends directly on `JpaOrderRepository`. To validate implementations, write rules requiring adapter classes to implement ports or reside in the right infrastructure package.

### 6.3. Check ORM Annotations According to Design Choices

For a pure Java domain model, forbid JPA annotations inside domain:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;

import jakarta.persistence.Entity;

@ArchTest
static final ArchRule jpa_entities_must_stay_in_persistence =
    classes()
        .that().areAnnotatedWith(Entity.class)
        .should().resideInAPackage("..adapter.persistence..");
~~~

This rule fits projects separating persistence models from domain models. If domain Entities are intentionally JPA Entities, this rule is inappropriate and should be replaced with other checks.

## 7. Testing Contracts and Isolation Between Bounded Contexts

### 7.1. Publish Only Necessary Data Types

An integration contract can look like:

~~~java
public record OrderSubmittedIntegrationEvent(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        List<SubmittedOrderLine> lines) {
}

public record SubmittedOrderLine(
        String productCode,
        BigDecimal quantity,
        BigDecimal agreedUnitPrice,
        String currency) {
}
~~~

Billing or Inventory needs only data relevant to its use cases. Never send internal `Order` Entities or `OrderLine`s across a message broker.

### 7.2. Architecture Tests Checking Contract Placement

Verify contracts reside in public packages/modules:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;

@ArchTest
static final ArchRule integration_events_must_live_in_contract_packages =
    classes()
        .that().haveSimpleNameEndingWith("IntegrationEvent")
        .should().resideInAPackage("..contracts..");
~~~

This rule illustrates a project convention: Integration Events live in contract packages. If contracts use Avro/Protobuf schemas or generated types, pick rules better suited to that setup.

Another rule can prevent consumers from depending on internal domain events:

~~~java
@ArchTest
static final ArchRule external_contexts_must_not_use_ordering_domain_events =
    noClasses()
        .that().resideInAPackage("..billing..")
        .should().dependOnClassesThat()
        .resideInAPackage("..ordering.domain.event..");
~~~

Domain Events usually serve a domain model internally. Integration Events are published contracts for other contexts to consume. Separating the two prevents accidentally turning internal structures into public APIs.

### 7.3. Architecture Tests Do Not Replace Contract Tests

Architecture tests check that consumer code does not import internal types. They do not verify that actual JSON payloads match the schema emitted by producers.

Verifying payloads and compatibility requires dedicated contract tests or schema compatibility tests.

## 8. Checking Naming Conventions and Component Placement

Certain naming conventions can be checked automatically:

- Classes ending with `Controller` reside in web adapters.
- Classes ending with `JpaRepository` reside in persistence adapters.
- Application use cases have clear suffixes or packages.
- Domain Events reside in domain packages.
- Integration Events reside in contract packages.

Example:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;

@ArchTest
static final ArchRule controllers_must_live_in_web_adapter =
    classes()
        .that().haveSimpleNameEndingWith("Controller")
        .should().resideInAPackage("..adapter.web..");
~~~

Naming rules are useful when names reflect real conventions. If a project uses functional endpoints, handlers, or different names, do not force every component into a single suffix.

## 9. Writing Useful and Maintainable Tests

### 9.1. Start from Key Architectural Decisions

Do not write hundreds of rules up front. Pick a few high-value boundaries:

1. Domain does not depend on frameworks or infrastructure.
2. Bounded Contexts do not depend on each other's internal packages.
3. Packages/modules have no dependency cycles.
4. Adapters do not bypass the application layer.

As the system grows, add rules for modules, aggregate packages, event contracts, and persistence mappings.

### 9.2. Name Every Rule After Its Intent

Names like `rule1` or `architectureTest` fail to explain violations. Names like `ordering_must_not_depend_on_billing_internals` immediately convey the protected boundary.

Test failure messages should help answer:

- Which class violated the rule?
- Which class/package did it depend on?
- Which rule broke?
- What is the intended fix direction?

ArchUnit prints specific dependency paths. You can add descriptions using `as("...")` to make messages even clearer.

### 9.3. Do Not Ignore Uncomfortable Dependencies

When a rule fails, do not immediately add broad ignores or whitelists. Determine:

- Is the dependency genuinely needed?
- Can it be inverted via a port or contract?
- Is the package pattern overly broad or wrong?
- Is this a new violation or legacy technical debt?

When exceptions are truly needed, scope them by class and clear rationale, noting an owner and a removal plan when appropriate.

### 9.4. Control the Scope of Analyzed Classes

`@AnalyzeClasses` analyzes only classes within its import scope present on the test classpath. In multi-module projects, a test inside the Ordering module might not see Billing's bytecode unless dependencies/classpath include it.

Verify:

- Root packages cover all modules needing inspection.
- The test build classpath includes relevant modules.
- Generated code and test fixtures are excluded or included intentionally.
- Rules do not inadvertently inspect only a subset of the codebase.

A passing test over an incomplete class set does not prove the whole system respects its boundaries.

## 10. Integrating Architecture Tests into CI

Architecture tests should run regularly just like unit tests:

~~~mermaid
flowchart TD
    A["Developer creates commit / Pull Request"] --> B["Compile"]
    B --> C["Unit Tests"]
    C --> D["Architecture Tests"]
    D --> E["Integration / Contract Tests"]
    E --> F["Build and report"]
    D -->|Boundary violation| G["Fail pipeline + dependency path"]
~~~

Implementation tips:

- Place architecture tests in the appropriate module's test source set.
- Run them with the standard test task locally and in CI.
- Ensure pull requests receive readable violation messages.
- Do not rely on developers remembering to run a manual command.
- When rules change, require review of the architectural decision and rationale.

In multi-module projects, maintain module-level architecture tests and an application-wide suite. Module-level tests guard internal boundaries; application-wide tests guard cross-module dependencies.

## 11. Introducing Architecture Tests into Legacy Systems

Legacy systems often already have dependency cycles and package violations. Enabling broad rules immediately can produce hundreds of errors at once, making adoption difficult for the team.

### 11.1. Start with a Baseline

Record the current state and bound existing violations. The initial goal can be preventing any new violations from entering.

### 11.2. Use a Ratchet

A ratchet ensures standards only move in one direction—for the better:

- Retain controlled records of existing exceptions.
- Disallow PRs from introducing new dependency cycles.
- As a package is refactored, remove its associated exceptions.
- Narrow whitelists in batches.

Do not turn baselines into permanent ignore lists. Each exception needs a reason and concrete scope.

### 11.3. Refactor by Slices

Priorities can include:

1. Prevent new dependencies from domain into infrastructure.
2. Block new contexts from accessing internal packages.
3. Break dependency cycles between frequently changing modules.
4. Separate adapters from application/domain.
5. Shrink overly broad shared packages.

Base the roadmap on system risk and rate of change.

## 12. What Architecture Tests Cannot Prove

Architecture tests are powerful, yet have clear limits.

### 12.1. Cannot Determine Whether Bounded Contexts Make Business Sense

Tests can verify package `ordering` does not import `billing`. They cannot judge whether "Ordering" and "Billing" are the right Bounded Contexts. That requires domain exploration, ubiquitous language, subdomains, and business ownership.

### 12.2. Cannot Prove Aggregate Invariants

A rule can ensure every Order modification goes through `order.internal`. It does not prove `Order.submit()` validates business conditions accurately.

Invariants require unit/domain tests and model reviews.

### 12.3. Cannot Prove Runtime Behavior

Architecture tests analyze static dependencies. They do not prove:

- Message brokers deliver the right events.
- Retries avoid duplicates.
- Transactions commit at the right boundary.
- Sagas execute compensation properly.
- HTTP calls configure appropriate timeouts or circuit breakers.

Those behaviors need integration, contract, component, or end-to-end tests.

### 12.4. Cannot Catch Every Dynamic Dependency

Reflection, service locators, runtime configuration, name-based dependency injection, and string-based resource lookups may not appear as ordinary static dependencies. Inspect configurations, runtime behavior, and integration tests when these mechanisms are used.

### 12.5. Do Not Turn Every Convention into a Rigid Law

Some dependencies are intentional exceptions. For example, a context may share a tiny Shared Kernel or a module may need a foundational library. Overly strict rules can make architecture harder to evolve.

Protect core decisions while leaving room for justified change.

## 13. Common Mistakes

**Checking package names only.** Correct package names do not guarantee clean dependencies. Verify class-level dependencies and access directions.

**Banning all dependencies between modules.** Some modules must depend on public APIs or contracts. Distinguish published APIs from internal implementations.

**Opening an entire context's package to fix a failing test.** This invalidates the boundary. Allow only the needed contract package.

**Using architecture tests instead of unit tests.** Structural checks do not verify business behavior. Maintain tests for Entities, Value Objects, Aggregates, and policies.

**Enabling all rules on legacy code without a roadmap.** Hundreds of pre-existing failures blind teams to new violations. Use baselines and ratchets.

**Suppressing errors with broad whitelists.** Wide exceptions become backdoors for new dependencies. Scope by class, package, and reason.

**Running architecture tests on a single module only.** Cross-module dependencies slip past if the classpath is incomplete. Verify import coverage.

**Treating green architecture tests as proof of perfect architecture.** Tests verify only the properties codified. Domain model quality still requires domain expert and team review.

## 14. Process for Building an Architecture Test Suite

1. Map existing modules, layers, and Bounded Contexts.
2. Document allowed and forbidden dependency directions.
3. Identify each module's public API/contracts.
4. Pick a few high-risk architectural properties to protect first.
5. Choose an appropriate tool, such as ArchUnit for Java.
6. Write rules with names and error messages expressing the decision.
7. Run tests and confirm the classpath covers all target code.
8. Add to CI so every change is checked.
9. For legacy systems, establish a baseline and ratchet instead of suppressing everything.
10. Review exceptions and update rules when architecture evolves intentionally.

~~~mermaid
flowchart TD
    A["DDD Architectural Decision"] --> B["Express as Dependency Rules"]
    B --> C["Write Architecture Tests"]
    C --> D["Run on Full Classpath"]
    D --> E{"Rules pass?"}
    E -->|No| F["Inspect dependency path and fix code or rule"]
    F --> C
    E -->|Yes| G["Integrate into CI"]
    G --> H["Track new violations across changes"]
~~~

## 15. DDD Architecture Testing Checklist

**Layers and dependencies**

- Does Domain avoid depending on adapters and infrastructure?
- Does Application orchestrate use cases through appropriate ports/contracts?
- Do web adapters avoid calling persistence adapters directly?
- Are layers/packages free of dependency cycles?

**Bounded Contexts**

- Do contexts avoid importing another context's internal domain model?
- Do integration contracts reside in explicitly published locations?
- Are internal Domain Events prevented from being used as Integration Events?
- Do contexts avoid cyclic dependencies or accessing each other's databases?

**Aggregates and modules**

- Are internal packages protected from external consumers?
- Do aggregate mutations route through the Aggregate Root/corresponding use cases?
- Do domain/application layers avoid directly depending on repository implementations?
- Are public APIs restricted to necessary types?

**Domain independence**

- Is Domain free of unintended framework annotations?
- Do ORM mappings avoid leaking persistence details to other modules?
- Are business rules kept out of adapters/controllers?

**Test suite quality**

- Are rule names and failure messages easy to understand?
- Do tests run in CI?
- Does the classpath cover all modules under check?
- Do exceptions have clear scopes and reasons?
- Do legacy baselines block new violations?
- Are invariants and runtime behaviors still verified by appropriate test types?

Architecture testing helps DDD preserve agreed boundaries throughout development. When dependencies are checked automatically, teams catch creeping violations across layers, Aggregates, and Bounded Contexts early—keeping models understandable and lowering the cost of change. The greatest value of the suite lies not in the sheer count of rules, but in protecting the architectural decisions that matter to the business.
