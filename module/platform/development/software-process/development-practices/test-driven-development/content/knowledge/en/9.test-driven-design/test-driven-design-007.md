# Balancing Evolutionary Design with Early Architectural Decisions

Test-Driven Development (TDD) helps software design evolve from small, verified behaviors. Each Red–Green–Refactor cycle adds a requirement, clarifies responsibilities, and enables improving structure as new evidence emerges. This approach reduces the need to predict every detail upfront.

However, not every decision can be deferred until a small test forces a choice. Some architectural decisions affect many components, data, security, operability, or the future cost of change. Ignoring them can lead a team to build many features on a foundation that is hard to replace.

Good design requires combining two cadences: **letting internal details evolve through TDD while identifying early architectural constraints that carry high reversal costs**. Deciding early does not mean designing the entire system upfront; evolutionary design does not mean postponing every important choice.

## 1. Evolutionary Design and Architectural Decisions Solve Two Different Kinds of Problems

Evolutionary design focuses on organizing code and responsibilities within a scope that can be tested quickly. For example:

- Should a method be split into two smaller methods?
- Should pricing rules live inside Cart or a separate Pricing object?
- Should a duplicated block of code be extracted into a shared function?
- Which class names and internal APIs best express domain meaning?

These choices can usually be changed with a small refactor, provided the interface that must stay stable is identified and tests protect behavior.

Architectural decisions impact larger structures or boundaries between components:

- Which service or module owns which data?
- Do components communicate synchronously or via messages?
- At which boundary are transactions and consistency guaranteed?
- Is the system deployed as one application or multiple independent units?
- How are authentication, authorization, auditing, and data protection applied?
- What latency, load, availability, and recovery requirements must the system meet?

These decisions can affect multiple teams, stored data, integration contracts, and operational procedures. Changing them after the system is running in production is usually far costlier than renaming a method.

The two approaches are not mutually exclusive. An architecture can define modules, data boundaries, and dependency rules while each module still develops its internal design using TDD.

## 2. Not Every Decision Needs to Be Locked In Early

Decision timing should depend on impact and reversibility, not merely on whether an option sounds important or popular.

| Decision type | Example | Usually suitable handling |
|---|---|---|
| Easily reversible, local impact | Method names, extracting a class, internal collection structure | Defer until tests and code demonstrate the need |
| Easily reversible, broad impact | Code formatting conventions, test organization, module naming rules | Agree early if it helps collaboration, while keeping room to adjust |
| Hard to reverse, local impact | Long-term persisted data format of a single component | Check migration and compatibility requirements before choosing |
| Hard to reverse, broad impact | Data ownership, public integration protocols, security model, deployment topology | Analyze and decide before many components depend on the choice |

Two questions can guide you:

1. If we choose wrong, how large is the blast radius?
2. Once the choice is widely used or data has been created, how costly is switching to another option?

A high-impact yet easily reversible decision can be tried out early. A hard-to-reverse decision that lacks sufficient evidence should be investigated with a time-boxed prototype or spike before committing.

You do not need to decide everything at project kickoff. Just identify choices that create long-term constraints, determine when they must be resolved, and record what remains unknown.

## 3. Identifying Architectural Decisions Needed Early

Several groups of questions should be examined before building many features that depend on them.

### Boundaries and data ownership

If two modules mutate the same data source without clear rules, future changes easily cause conflicts. Define which module owns the data, which interface other modules use to access it, and who is responsible for validity.

This boundary does not automatically demand splitting into microservices. A monolithic application with clear modules can still enforce data ownership and dependency direction.

### Consistency and transactions

Operations such as deducting inventory, reserving stock, recording payment, or creating an order may require multiple changes to succeed or roll back together. Understand atomic boundaries and the level of consistency the business requires.

If a process spans multiple systems, a local database transaction does not automatically guarantee all steps succeed together. Compensation mechanisms, intermediate states, an outbox, or an orchestration workflow may be needed. Pick a solution after understanding consistency requirements and failure modes, not simply because an architectural pattern is trendy.

### Security and sensitive data

Authentication, authorization, tenant isolation, encryption, access auditing, and data retention periods often affect data models and APIs. Waiting until features are finished to add these constraints can force the team to rewrite many layers and stored data.

Identify data classifications, authorized actors, intended usage, and retention requirements as soon as the domain model takes shape.

### Integrations and external contracts

A public API, event schema, or partner protocol can have many external dependents. Agree on identification, versioning, error handling, timeouts, retries, and compatibility before broad release.

Inside a module, method names can change more freely. At integration boundaries, every change must consider the impact on callers.

### Quality and operational requirements

Latency, throughput, availability, resilience, observability, and operational cost can dictate architecture. An internal tool for dozens of users may have very different suitable choices from a high-load public transaction system.

Describe requirements with measurable scenarios, such as target response time at expected load, recovery time after an incident, or data volume to retain. Unconfirmed numbers should be marked as assumptions to verify, not treated as facts.

## 4. Using TDD to Develop Inside Architectural Boundaries

Once key boundaries are defined, TDD helps develop internals without locking in the entire design upfront.

A common organization:

- **Domain:** contains business rules and core models.
- **Application:** orchestrates use cases and calls dependency ports.
- **Infrastructure:** implements ports using databases, queues, or external services.
- **Interface/API:** receives requests, validates inputs, and returns results to callers.

This is only one reference layering style. A project can use a different structure as long as responsibilities and dependency direction are clear.

TDD can drive design layer by layer:

1. Write tests for independent business rules.
2. Build the minimal implementation so tests pass.
3. Use fakes or stubs to isolate dependencies.
4. Refactor inside the module while tests protect behavior.
5. Write integration tests for boundaries needing verification against real infrastructure.

For example, the rule "cannot reserve more stock than available inventory" can be verified quickly with unit tests on a domain object. However, guaranteeing two concurrent requests do not both reserve the last remaining unit requires integration tests with the data store's real locking or conditional update mechanism. Each test layer answers a different question.

## 5. Example: Designing a Stock Reservation Feature

Suppose the product needs to let customers reserve stock before paying. Several business rules are already clear:

- Requested quantity must be a positive integer.
- Stock must not reserve beyond available quantity.
- Successful reservation must record the reservation and reduce available quantity.
- Rejected requests must not alter stock.

TDD can start with a test for a simple reservation request:

~~~java
@Test
void reservesRequestedQuantityWhenStockIsAvailable() {
    Stock stock = new Stock(8);

    boolean accepted = stock.reserve(3);

    assertAll(
        () -> assertTrue(accepted),
        () -> assertEquals(5, stock.available())
    );
}
~~~

This test helps evolve the Stock object's API and in-memory rules. Subsequent cases can check reserving all remaining stock, insufficient stock, and invalid inputs.

Before implementing the full feature, however, the team needs to answer several architectural questions:

- Which authoritative data source holds inventory?
- If two requests arrive concurrently, how is the reservation operation kept atomic?
- Through what mechanism are expired reservations released?
- When the order or payment service does not respond, how is reservation state handled?
- Does an event need to be published to other systems after a successful reservation?
- If so, how is event emission guaranteed together with the stock change?

These questions affect data, transactions, and cross-component interactions. They must be analyzed before many features rely on an unsuitable model.

### A good-enough initial option

For a small product, the team might choose a modular monolith application:

- The Inventory module owns inventory data.
- The Order module sends requests through Inventory's public interface.
- Updating quantities and creating reservation records occur inside one appropriate transaction.
- Business rules live in the domain and are tested with JUnit.
- Integration tests verify atomicity and update contention against a real database.

This structure creates clear boundaries without operating multiple independent services yet. If there is later a reason to extract Inventory into its own service, module interfaces and data ownership already provide a starting point.

This is an illustrative option, not a default architecture for every product. If requirements for load, independent deployment, fault isolation, or team ownership differ, the team should re-evaluate the choice.

## 6. Recording Decisions with ADRs

Important architectural decisions should be documented so the team understands context and consequences when revisiting them later. A concise Architecture Decision Record (ADR) can be used.

An ADR typically includes:

- **Title and status:** names which decision, and whether it is proposed, accepted, or superseded.
- **Context:** the problem, quality requirements, constraints, and assumptions.
- **Options:** realistic alternatives considered.
- **Decision:** chosen option and rationale.
- **Consequences:** benefits, costs, risks, and accepted trade-offs.
- **Evidence or verification:** prototypes, benchmarks, integration tests, or operational data.
- **Revisit conditions:** what events would prompt the team to reopen the decision.

Condensed ADR example:

~~~text
Title: Keep the inventory module inside a modular monolith application

Status: Accepted

Context:
The product currently has one development team and one inventory data source.
Business logic requires updating quantities and recording reservations in the
same transaction. There is no requirement for independent deployment of this module yet.

Options:
1. Modular monolith with the Inventory module owning its data.
2. Extract Inventory into a separate service from the start.

Decision:
Choose a modular monolith and define a public interface for Inventory.

Consequences:
Reduces initial deployment and operational overhead; requires enforcing module
dependency discipline and preventing other modules from writing Inventory data directly.

Verification:
Unit tests for reservation rules; integration tests for transactions
and two concurrent update requests.

Revisit when:
Independent deployment, load, or fault-isolation needs
exceed the capabilities of the current structure.
~~~

An ADR is not a document to defend one choice forever. It records why the team chose an option at that point in time, what trade-offs were made, and what signals indicate it should be revisited.

## 7. Verifying Architectural Constraints with Tests

Architecture should not live only in documentation. Rules that can be checked automatically should be protected by tests at the right level.

### Unit tests for domain rules

Verify small, fast business conditions, such as reserved quantity needing to be positive and not exceeding available capacity. These tests let domain design evolve with behavior.

### Integration tests for technical boundaries

Verify transactions, atomicity, data constraints, connection error handling, and adapter behavior with real systems. Using a fake repository cannot prove that a database enforces locks or transaction isolation levels properly.

### Contract tests for communication

If two modules or services communicate via APIs or events, contract tests help verify schema, status codes, versioning, and error handling compatibility between provider and consumer.

### Architecture tests for dependency direction

Tools like ArchUnit in Java can enforce package rules. For example, domain must not depend directly on infrastructure:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example")
class ArchitectureTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");
}
~~~

Specific rules must match the project's package layout. Architecture tests prevent a small change from accidentally introducing cross-layer dependencies. Only check meaningful constraints; too many mechanical rules can hinder reasonable changes.

### Performance and resilience testing

If quality requirements specify concrete thresholds, add benchmarks or load tests in a suitable environment. Test timeouts, retries, circuit breakers, and data recovery when dependencies fail. Unit tests alone cannot prove the system handles real load.

## 8. Preserving Changeability with Clear Seams

Even decisions needed early should be designed so they can be revisited. Several techniques help keep options open:

- Use interfaces or ports at boundaries that genuinely need substitution, without creating abstractions for every class.
- Establish clear data ownership so other modules do not directly access internal structures.
- Use adapters to isolate external libraries or services.
- Version API and event contracts when multiple consumers depend on them.
- Separate environment configuration from business logic.
- Maintain migrations and compatibility strategies for schema changes.
- Place observability and logging at boundaries to gather evidence when evaluating architecture.

The goal is to reduce the blast radius when a decision needs to change. A good seam lets you swap implementations without forcing modules to know each other's internals.

However, every interface, adapter, or abstraction also carries a cost. Only create seams when there is a real axis of change, a testing need, or a dependency isolation need. Do not build an extension framework for every hypothetical possibility.

## 9. Using Spikes to Reduce Uncertainty Before Committing

When a decision is important but the team lacks sufficient data, run a time-boxed spike. A spike is an experiment aimed at answering a concrete technical question; its code may be just a prototype and does not necessarily go into production.

Examples:

- Measure whether a query meets target response time at expected load.
- Try a transaction mechanism to confirm two concurrent reservations cannot push stock negative.
- Check whether a provider supports webhooks and required retry mechanisms.
- Test a migration on a data copy to estimate duration and risk.
- Evaluate how authentication and authorization fit a multi-tenant model.

A good spike must have a question, scope, time limit, and exit criteria. Do not turn a spike into a long-running parallel project or use an unverified prototype as a production foundation.

After the spike, record findings, update the ADR, and decide whether to proceed, switch approaches, or accept remaining risks.

## 10. Process for Balancing Evolutionary Design and Architecture

You can apply the following process in each development phase:

1. **Clarify behavior and quality requirements.** Write business examples, identify relevant data, load, latency, security, and operational conditions.
2. **Identify decisions with high reversal costs.** Examine data ownership, transactions, module boundaries, APIs, security, and deployment.
3. **Separate assumptions from confirmed decisions.** Record what remains unknown and use spikes when evidence is needed.
4. **Choose minimal boundaries sufficient to protect the system.** Define required modules, interfaces, and dependency directions.
5. **Develop internals with TDD.** Write small tests, run Red, implement Green, and refactor.
6. **Verify boundaries at the right layers.** Use unit, integration, contract, architecture, and performance tests matching the question to answer.
7. **Monitor real evidence.** As load, data, or requirements shift, revisit ADRs and adjust architecture intentionally.

~~~mermaid
flowchart TD
    A["Business requirements and examples"] --> B["Identify architectural decisions"]
    B --> C{"High reversal cost?"}
    C -- "No" --> D["Let design evolve via TDD"]
    C -- "Yes" --> E["Analyze options or run a spike"]
    E --> F["Record ADR and boundaries to protect"]
    F --> D
    D --> G["Red - Green - Refactor"]
    G --> H["Unit / Integration / Contract / Architecture tests"]
    H --> I{"Requirements or evidence changed?"}
    I -- "No" --> G
    I -- "Yes" --> B
~~~

This process is not a heavy approval gate for every change. Renaming a variable does not need an ADR. A decision on data ownership or a public protocol may warrant analysis and documentation because its impact reaches far beyond one class.

## 11. Extremes to Avoid

**Designing the entire system upfront.** When a team tries to predict every future class, interface, service, and scenario, many decisions are made without evidence. The outcome can be redundant abstractions and rigid design. Limit initial architecture to constraints needed to satisfy known requirements.

**Deciding nothing until a test fails.** TDD cannot by itself surface every risk around data ownership, compliance, deployment, recovery, or partner contracts. Those issues require system-level analysis.

**Splitting into microservices just to get boundaries.** A module can have clear boundaries right inside one application. Splitting services brings network communication, deployment, observability, security, and distributed failure handling. Choose it only when concrete benefits justify the cost.

**Using interfaces for every class.** Abstraction does not automatically make code easy to change. An interface with no multiple implementations or real substitution boundary can just add indirection.

**Writing ADRs without verification.** Documentation does not guarantee architecture is enforced. Turn checkable rules into architecture tests, contract tests, or CI checks.

**Treating architectural decisions as immutable.** Requirements, load, and operating environments change. ADRs need statuses and revisit triggers; architecture must adjust when new evidence is strong enough.

**Using TDD to replace system testing.** Unit tests protect small rules, but they do not prove transactions, security, performance, or resilience in a real environment. Select test levels according to risk.

## 12. Checklist Before Locking In an Architectural Decision

Before making a choice part of the foundation for many features, ask:

1. What real problem makes this decision necessary for the team?
2. Which quality requirements or constraints drive the choice?
3. Who owns the related data and contracts?
4. If the choice is wrong, what is the blast radius and cost of change?
5. Can the decision be deferred while keeping options open?
6. Is a spike, benchmark, or prototype needed to reduce uncertainty?
7. Have consequences and alternatives been recorded in an ADR?
8. Which unit, integration, contract, or architecture tests can protect the boundary?
9. What future signals will prompt the team to revisit the decision?

For local, easily reversible changes, let TDD and refactoring drive design. For broad-impact decisions with high replacement cost, clarify requirements, gather evidence, and record the choice before many components depend on it. Then continue developing small behaviors with TDD and use appropriate tests to guard the chosen boundaries. This combination gives architecture enough direction for today while preserving the ability to evolve as the product learns new things.
