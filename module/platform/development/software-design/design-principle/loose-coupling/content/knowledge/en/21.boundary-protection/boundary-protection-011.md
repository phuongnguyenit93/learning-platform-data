# Integrating Boundary Checks into Reviews and CI

Architectural boundaries work only when a team maintains them in daily development. A module may start with clear dependency direction, consumer-owned ports, and infrastructure adapters. Yet after several pull requests, a small utility may import an SDK into application, one module may access another module's internal repository, or a service may share database tables without going through a published contract. Relying solely on memory and manual reviews allows these violations to slip into the codebase.

**Integrating boundary checks into reviews and CI means turning key architectural rules into observable, repeatable criteria that give immediate feedback on changes.** Automated tools should verify things expressible precisely, such as import direction, inter-module dependencies, public APIs, or schema contracts. Reviewers focus on intent, ownership, capabilities, and dynamic dependencies that tools cannot fully conclude.

This lesson shows how to define boundary rules, choose static checks and contract tests, structure reviews, configure CI gates, handle exceptions, adopt rules incrementally in existing codebases, and track effectiveness. The goal is protecting loose coupling design: implementation changes stay confined to the owning component while collaboration contracts remain explicit.

## 1. Why Are Continuous Boundary Checks Needed?

Architectural boundaries usually erode through small changes. A developer needs extra data and imports another module's repository. An endpoint needs another field and uses a persistence entity directly. A service needs to call a provider and adds an SDK to the application layer. Each change solves an immediate need while increasing dependencies and future blast radius.

### 1.1. Boundaries Can Break While Functional Tests Still Pass

Suppose the application layer should depend only on domain and application-owned ports. A pull request adding an SDK import to an application service may still compile and pass every unit test. Current behavior is intact, yet a future SDK upgrade may force application and multiple consumers to change.

Functional tests verify tested behavior. Architecture tests verify certain structural rules. Both types of verification complement one another.

### 1.2. Limits of Manual Reviews

Reviewers can understand an individual change yet cannot easily remember the full dependency graph, every forbidden package, schemas owned by other modules, and approved exceptions. Machine-verifiable rules repeat consistently, freeing reviewers to focus on semantic questions.

### 1.3. CI Creates a Shared Checkpoint

If every developer runs a different set of commands locally, review outcomes become inconsistent. CI runs the same verification suite on pull requests and integration branches, stores results, and blocks merging when a mandatory rule is violated.

### 1.4. Checks Do Not Replace Ownership

A rule is effective only when someone is accountable for maintaining it. Teams need to know who owns each module, who approves exceptions, who updates contracts, and who handles alerts. Tools cannot decide architectural ownership on their own.

## 2. Identifying Boundaries to Protect

Before writing rules, express boundaries in concrete terms. Avoid starting with a tool or annotation list and searching for problems afterward.

### 2.1. Dependency Direction Between Layers

A common rule set:

~~~text
domain           -> no dependencies on application, infrastructure, or frameworks
application      -> may depend on domain and application ports
infrastructure   -> may implement ports and depend on external technologies
composition root -> may know implementations to wire the dependency graph
~~~

Diagram:

~~~mermaid
flowchart TD
    C["Composition Root"]
    A["Application"]
    D["Domain"]
    I["Infrastructure Adapter"]
    X["External SDK / Database"]
    C --> A
    C --> I
    A --> D
    I --> A
    I --> X
~~~

The composition root is where concrete implementations are known. Domain and application do not need to import SDKs to execute business rules.

### 2.2. Module Boundaries

A module should expose the API consumers are permitted to use. Internal packages like repository implementations, ORM entities, internal mappers, or private configurations should not become implicit contracts for other modules.

Example:

~~~text
orders/
    api/
    application/
    domain/
    infrastructure/

payments/
    api/
    application/
    domain/
    infrastructure/
~~~

Orders can depend on the published Payments API. Orders should not import Payments infrastructure directly or access internal persistence entities if the design requires Payments to own its data.

### 2.3. Data Boundaries

Determine:

- which module owns each table or aggregate;
- which API, event, or read model other modules use to read data;
- who has write permission;
- which schemas are public contracts;
- how long schema changes must remain compatible;
- which data is replicated intentionally.

An import rule cannot detect every SQL statement or dynamic query. Combine code checks, database permissions, migration reviews, and query observability.

### 2.4. API and Event Boundaries

HTTP, messaging, and webhook contracts must specify:

- schemas and data types;
- field and status meanings;
- versioning;
- backward/forward compatibility;
- idempotency and duplicate delivery;
- ordering or consistency guarantees;
- error handling and retries.

Do not let consumers depend on unpublished implementation details.

### 2.5. Technology Boundaries

You can enforce rules such as:

- domain does not import Spring, JPA, or vendor SDKs;
- application does not use concrete HTTP clients;
- only the integration module may depend on the payment SDK;
- business modules do not access broker clients directly;
- dependency versions are managed centrally.

Rules must reflect the real architecture. Do not ban frameworks everywhere if infrastructure and the composition root legitimately need them.

## 3. Turning Principles into Verifiable Rules

A good rule has a clear scope, violation condition, and handling path. If the description is vague, automating it is hard and reviewers struggle to apply it consistently.

### 3.1. Rule Specification Template

Each rule should state:

1. **Purpose:** which boundary is protected?
2. **Scope:** which modules, packages, source sets, or artifact types?
3. **Permitted:** which dependencies or accesses are valid?
4. **Forbidden:** which relationships count as violations?
5. **Check method:** static rule, test, contract check, or review?
6. **Owner:** who is accountable for explaining and fixing?
7. **Exceptions:** which cases are acceptable and who approves them?

### 3.2. Examples of Automatable Rules

| Rule | Appropriate Check |
|---|---|
| Domain does not import Spring | Architecture test or import rule |
| Application does not import provider SDKs | Architecture test |
| Modules use only public APIs of other modules | Module/package dependency rule |
| No dependency cycles between modules | Build graph or architecture analyzer |
| Public APIs contain no ORM entities | API signature check or assisted review |
| Event schemas remain compatible | Schema compatibility check |
| API does not drop fields used by consumers | OpenAPI/contract diff |
| No dependencies with forbidden licenses | Dependency/license scanner |

### 3.3. Examples Requiring Reviewer Judgment

An adapter may import the right package yet map statuses wrongly. An event may have a compatible schema yet alter a field's meaning. A module may use a public API yet call operations in the wrong order. These are semantic issues needing tests and review.

### 3.4. Do Not Turn Every Preference into a Gate

Rules should protect an invariant or reduce an explainable risk. Do not block merges merely over a class name, line count, or package style with no clear link to design goals.

## 4. Classifying Verification Layers

A good pipeline uses multiple verification layers, each catching the right class of defects.

### 4.1. Source Structure Checks

Can verify:

- imports between packages;
- dependencies between modules;
- dependency cycles;
- unwanted inheritance or implementations;
- access to internal packages;
- framework dependencies in disallowed layers.

These checks are fast and fit every pull request.

### 4.2. Dependency and Build Graph Checks

Build tools can detect direct and transitive dependencies, version conflicts, or misconfigured module dependencies. Dependency scanners can add security and license checks.

Build graphs do not fully capture semantic dependencies. One module might not import another's code yet still depend on a shared database or message contract.

### 4.3. Architecture Tests

Architecture tests codify layer, package, and module rules. When source changes, tests re-run to catch violations.

### 4.4. Contract Tests

Contract tests confirm producers and consumers share the same understanding of APIs or events. They can check schemas, states, errors, versions, and compatibility guarantees.

### 4.5. Configuration and Wiring Checks

Context tests or config tests confirm implementations wire properly per profile, qualifier, property, and condition. These are essential when implementation selection depends on environment.

### 4.6. Integration and Runtime Checks

Integration tests verify communication with databases, brokers, or providers. Tracing and metrics help reveal actual runtime dependencies. These checks take more time and need environments, so they sit in later stages rather than running every kind on every commit.

## 5. Architecture Tests with ArchUnit

ArchUnit for Java enables writing tests that check dependencies between packages, classes, and layers. The examples below illustrate forbidding application from depending on a provider SDK.

### 5.1. Forbidding Application from Importing an SDK

~~~java
@AnalyzeClasses(packages = "com.example")
class ArchitectureTest {

    @ArchTest
    static final ArchRule applicationMustNotDependOnProviderSdk =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.vendor.payment..");
}
~~~

Rules can run inside the test task like unit tests. When a developer adds an SDK import to application, the test reports the violating class.

### 5.2. Forbidding Domain from Depending on Frameworks

~~~java
@ArchTest
static final ArchRule domainMustNotDependOnSpring =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("org.springframework..");
~~~

If the project permits certain framework annotations or packages in domain, write narrow, justified exceptions. Do not exclude all of domain just to make tests pass.

### 5.3. Checking Layer Access

~~~java
@ArchTest
static final ArchRule layersShouldRespectDirection =
    layeredArchitecture()
        .consideringAllDependencies()
        .layer("Domain").definedBy("..domain..")
        .layer("Application").definedBy("..application..")
        .layer("Infrastructure").definedBy("..infrastructure..")
        .layer("Bootstrap").definedBy("..bootstrap..")
        .whereLayer("Domain").mayOnlyBeAccessedByLayers("Application", "Infrastructure", "Bootstrap")
        .whereLayer("Application").mayOnlyBeAccessedByLayers("Infrastructure", "Bootstrap")
        .whereLayer("Infrastructure").mayOnlyBeAccessedByLayers("Bootstrap");
~~~

Examples must be adjusted to match actual dependency direction and module layout. ArchUnit APIs can vary by version; use syntax matching the version locked in the build.

### 5.4. Checking Internal Packages

You can forbid the Orders module from accessing Payments infrastructure packages:

~~~java
@ArchTest
static final ArchRule ordersMustNotDependOnPaymentsInfrastructure =
    noClasses()
        .that().resideInAPackage("com.example.orders..")
        .should().dependOnClassesThat()
        .resideInAPackage("com.example.payments.infrastructure..");
~~~

Orders may still depend on the Payments API if that is the published contract.

### 5.5. Checking Cycles

A dependency cycle between modules often causes changes to ripple and hinders independent deployment. Architecture tests or build graph analyzers can detect cycles.

When detected, do not break cycles merely by moving imports to another package. Re-examine ownership of the abstraction, event, or API that both modules need.

### 5.6. Keeping Rules Understandable

A rule should have a name expressing its purpose, such as `applicationMustNotDependOnProviderSdk`. On failure, messages should help developers see which dependency violated the rule and why.

## 6. Putting Architecture Tests into the Build

Architecture tests must run in standard builds so developers get early feedback and CI can verify automatically.

### 6.1. Gradle

For Java projects using Gradle, add ArchUnit as a test dependency per the project's version:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<approved-version>")
}
~~~

Place tests in the test source set and run them with the `test` task:

~~~bash
./gradlew test
~~~

Do not copy version placeholders into real builds. Use a team-approved, centrally managed version.

### 6.2. Maven

With Maven, add the test-scope dependency and let Surefire run the JUnit tests:

~~~xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>APPROVED_VERSION</version>
    <scope>test</scope>
</dependency>
~~~

The value `APPROVED_VERSION` is only a placeholder in the example. Real builds must use a specific verified version.

### 6.3. Separating Architecture Tests If the Suite Grows Large

If architecture tests take a long time or need grouping, create a separate task. However, core rules must run as required CI checks so they are never skipped.

Do not leave architecture-test tasks as local-only options omitted from the required pipeline.

### 6.4. Avoiding Unnecessary External Environment Dependencies

Architecture tests should generally inspect bytecode and packages during the build without connecting to production databases or external services. Keep them fast and deterministic so developers can run them frequently.

## 7. Checking Public APIs and Module Contracts

A module can obey import rules yet still expose an API that leaks internal details. Reviews and CI should inspect the contract surface too.

### 7.1. Public APIs Expose Only Needed Types

Avoid letting module APIs include:

- ORM entities;
- repository implementations;
- provider SDK types;
- framework-specific requests or responses;
- internal exceptions;
- classes used only inside a single module.

Instead, expose DTOs or abstractions owned by the contract-owning module.

### 7.2. Checking API Diffs

When public APIs change, pipelines can generate reports on:

- removed methods or fields;
- changed data types;
- changed visibility;
- changed exceptions or generic types;
- newly exposed public dependencies.

CI can require special review for breaking changes. Diff tools do not decide on their own whether a change makes business sense.

### 7.3. Semantic Versioning and Deprecation

If a module is published as a library or versioned API, establish rules for:

- compatible changes;
- deprecation notices;
- support windows;
- migration guides;
- removal timing.

Do not delete an API simply because no callers remain inside one repository if external consumers may still use it.

### 7.4. Checking Exposed Dependencies

A public method returning an SDK class makes the SDK a public dependency for consumers. Build tools help detect dependency scopes, while API signature checks locate leaked types.

### 7.5. Do Not Equate Language-Level `public` with Public Contract

A class with the `public` modifier is not necessarily permitted for other modules to use. Conversely, an event schema or endpoint may be a public contract even though it does not reside in shared source code. Define the API surface based on architecture and deployment.

## 8. Checking HTTP, Event, and Schema Contracts

Service boundaries frequently cross protocols and data formats. Checking package dependencies alone is not enough.

### 8.1. OpenAPI and HTTP Contracts

CI can compare the current branch's OpenAPI spec against the released version to find:

- removed endpoints;
- changed methods or paths;
- new required fields;
- changed data types;
- altered response statuses;
- changed authentication requirements.

A syntactically compatible schema change can still alter meaning. Reviewers must evaluate semantics and actual consumers.

### 8.2. Event Schema Compatibility

For events, check:

- whether new fields have sensible defaults or optionality;
- whether removed fields still have active consumers;
- whether new enum values break older consumers;
- whether schema versions are managed;
- whether event names and semantics stay stable;
- whether sensitive data was accidentally added.

### 8.3. Consumer-Driven Contract Tests

Consumers can publish expectations for the APIs they use. Providers run verification to confirm changes still satisfy consumers.

This is valuable when producers and consumers release independently. However, contract tests verify only declared expectations; they do not replace thorough business testing or versioning reviews.

### 8.4. Database Migration Reviews

Migrations must be checked for:

- which module owns the table/column;
- whether changes stay compatible with running app versions;
- whether expand-contract is required;
- operational impact of indexes/constraints;
- how rollbacks or forward-fixes are handled;
- whether other consumers access this schema.

A CI rule may detect migrations dropping columns or altering types, yet reviewers need knowledge of consumers and real data.

### 8.5. Checking Database Permissions

If a module should read only the Payments API, Orders' credentials should not have permission to read or write `payment_transactions` directly. Enforcing permissions in databases and deployment environments adds a layer of defense outside source analysis.

## 9. Structuring Reviews to Protect Boundaries

CI checks what can be automated. Pull request reviews inspect intent, semantics, and change risk.

### 9.1. Reviewers Need to Know the Change's Purpose

Pull requests should state:

- the problem or use case;
- affected modules and boundaries;
- which contracts change;
- new dependencies;
- testing approach;
- compatibility impact;
- migrations and rollbacks if applicable.

This helps reviewers assess impact beyond the file diff.

### 9.2. Review Questions About Dependencies

- Does this module genuinely need the new dependency?
- Which layer and owner does the dependency belong to?
- Can a published port or API be used instead?
- Are callers forced to know SDKs, schemas, or internal exceptions?
- Will swapping implementations later force consumers to change?
- Does it introduce a new dependency cycle or shared state?

### 9.3. Review Questions About Contracts

- Can the API or event be understood independently of implementation?
- Do fields and statuses have clear semantics?
- Is the change backward-compatible?
- Which consumers need coordinated releases?
- Are errors, retries, idempotency, and ordering specified?
- Is versioning or deprecation required?

### 9.4. Review Questions About Data

- Who owns the data?
- Is another module's schema accessed directly?
- Were queries, views, or stored procedures added that depend on external tables?
- Were access permissions or retention changed?
- Are migrations safe while multiple versions run concurrently?

### 9.5. Review Questions About Tests

- Are there architecture tests for new dependencies?
- Are there contract tests for APIs/events?
- Are there configuration and wiring tests?
- Are error cases and edge cases tested?
- Do tests depend on ordering or shared state?
- Does CI run the right mandatory tests?

## 10. Pull Request Templates and Checklists

Templates should help authors self-review before reviewers inspect. Avoid turning templates into lengthy forms that do not inform decisions.

Example content:

~~~markdown
## Purpose
Describe the problem and desired behavior.

## Boundary impact
- Affected modules/layers:
- Added or removed dependencies:
- API/event/schema changes:
- Data ownership:

## Compatibility
- Consumers needing updates:
- Backward compatibility:
- Migration/deprecation:

## Verification
- Architecture tests:
- Contract/integration tests:
- Error and edge cases:
- Rollback or recovery:

## Review notes
- Architectural exceptions (if any):
- Approving owner:
~~~

### 10.1. Keep Checklists Short and Valuable

Do not force authors to answer every question if a pull request only fixes typos or documentation. Conditional checklists work well: require API, schema, and migration details only when changes actually touch those boundaries.

### 10.2. Do Not Substitute Checkboxes for Evidence

A ticked checkbox does not prove tests ran. CI status and test logs are the evidence. Reviewers can ask for links to contract diffs, migration plans, or test reports when needed.

### 10.3. Assign Reviewers by Ownership

Changes to public APIs, schemas, or module boundaries should involve reviewers owning affected modules. `CODEOWNERS` or similar mechanisms can request owner reviews. No need to require the whole team to approve every minor change.

## 11. Designing Tiered CI Pipelines

CI should deliver fast feedback for common errors and reserve expensive checks for appropriate stages.

~~~mermaid
flowchart TD
    A["Pull Request"]
    B["Format / Compile / Unit Tests"]
    C["Architecture Rules"]
    D["Dependency and API Checks"]
    E["Contract / Schema Checks"]
    F["Integration Tests"]
    G["Required Checks Pass?"]
    H["Review and Merge"]
    X["Block and Report Findings"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| X
~~~

### 11.1. Fast Stage

Run:

- formatting and compilation;
- unit tests;
- architecture tests;
- dependency rules;
- lightweight API/schema diffs.

These steps should run early so developers receive feedback before spending resources on integration environments.

### 11.2. Integration Stage

Run:

- context/wiring tests;
- database migration tests;
- consumer/provider contract tests;
- broker or HTTP integration tests;
- container-based integration tests.

### 11.3. Pre-Release Stage

For high-risk changes, add:

- compatibility tests with supported consumer versions;
- performance or load tests;
- security reviews;
- deployment configuration validation;
- canary/rollback readiness.

Not every pull request needs a full load test. Pipelines must match risk and cost.

### 11.4. Required Status Checks

Checks protecting critical invariants should be required checks before merging. If a job runs yet is not enforced as a merge condition, violations can still enter the main branch.

### 11.5. Keep Pipelines Free of Uncontrolled Shared State

Tests need isolated data and resources. CI should not share mutable databases or queues across jobs without clear namespacing and cleanup. A flaky architecture gate causes developers to lose trust and seek workarounds.

## 12. GitHub Actions Example for Boundary Checks

Minimal example:

~~~yaml
name: Boundary checks

on:
  pull_request:
  push:
    branches: [main]

jobs:
  architecture:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run architecture tests
        run: ./gradlew test --tests '*ArchitectureTest'

  contracts:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Validate API and event schemas
        run: ./scripts/validate-contracts.sh
~~~

This is an illustrative example; action versions, Java versions, and commands must match the real repository. The contract validation script must exist and exit non-zero when an unapproved breaking change is detected.

### 12.1. Keeping Results Traceable

CI should archive:

- test reports;
- dependency graphs or API diffs;
- schema compatibility reports;
- commit and tool versions;
- violated rules;
- relevant files or classes.

Artifacts help reviewers understand why a gate failed and let developers reproduce locally.

### 12.2. Do Not Run Dummy Commands That Fake Verification

A CI step that merely prints "boundary checks passed" without enforcing rules adds zero value. Scripts must inspect real artifacts, return proper exit codes, and be tested whenever rules themselves change.

### 12.3. Securing Workflows

CI workflows with access to tokens or secrets must be protected. Pull requests from untrusted sources should not receive write permissions or sensitive secrets unnecessarily. Boundary checks must not introduce new paths for credential exposure.

## 13. Distinguishing Merge-Blocking Errors from Warnings

Not every finding needs to block. If every warning turns into a blocker, teams get overwhelmed and lose trust in the pipeline.

### 13.1. Block on Clear Invariant Violations

Examples:

- domain imports a forbidden provider SDK;
- a new dependency cycle is created between modules;
- a public API removes a field used by supported consumers;
- an event schema is incompatible;
- a dependency has a critical vulnerability per policy;
- application accesses forbidden internal persistence packages.

### 13.2. Warn When Contextual Evaluation Is Needed

Examples:

- increase in transitive dependency count;
- adding what appears to be a pass-through wrapper;
- increase in coupling metrics;
- adding an unclassified package import;
- growth in public API size;
- changes needing owner review.

These warnings should enter reviews with context rather than automatically counting as errors.

### 13.3. Do Not Ignore Warnings Indefinitely

If a warning is always ignored, examine whether the rule is too broad, lacks an owner, or is disconnected from real risk. Adjust the rule instead of leaving an unread list of warnings.

### 13.4. Ramp Up Gradually

When adopting rules in a codebase, start in report-only mode to understand the baseline. After triaging legacy issues and fixing bugs, promote new violations into gates. Do not keep report-only indefinitely for critical invariants.

## 14. Managing Controlled Exceptions

Some changes require crossing boundaries temporarily or intentionally. Exceptions must have clear scope and owners.

### 14.1. Exceptions Need Justification

Examples:

- phased migration from a legacy module;
- temporary integration with a library lacking an adapter yet;
- generated code needing framework imports;
- composition root needing to reference concrete implementations;
- a legacy module unable to separate shared schemas immediately.

Rationales must state why the general rule does not apply here and what measures limit impact.

### 14.2. Recording Exceptions

A waiver should include:

- exempted rule;
- exact package/file/module;
- rationale;
- approver;
- owning handler;
- expiration date or removal condition;
- compensating controls.

Do not use repository-wide wildcards when an exception is needed for just one class.

### 14.3. Exceptions Must Not Mask Other Errors

Suppressions should be scoped to one rule and one code area. Avoid disabling an entire architecture test or ignoring all errors in a package.

### 14.4. Tracking Expired Waivers

CI or issue trackers can remind teams when waivers expire. If no longer needed, remove suppressions and rule exceptions. If still needed, re-review rationale and risk.

### 14.5. Avoid Default Self-Approval of Exceptions

For important boundaries, the module owner or an architecture reviewer should approve. Keep the process lightweight enough that minor changes do not turn into heavy bureaucracy.

## 15. Adopting in Existing Codebases

A long-lived codebase may already violate many boundaries. Turning on strict rules across the board can turn CI completely red without helping the team move forward.

### 15.1. Establish a Baseline

Run rules on current code and save existing violations. Classify by:

- risk level;
- module owner;
- fixability;
- release impact;
- new vs. legacy violation.

### 15.2. Block New Violations First

Configure rules to fail only when pull requests add violations beyond the baseline. This stops architecture from worsening while teams pay down legacy issues gradually.

### 15.3. Prioritize High-Impact Boundaries

Start with:

- domain depending on frameworks or providers;
- modules accessing each other's internal persistence;
- dependency cycles;
- public APIs leaking implementations;
- shared schemas causing coordinated deployments;
- unversioned event contracts.

### 15.4. Build a Legacy Reduction Plan

Each violation group needs:

- an owner;
- reduction target;
- milestones;
- measurement method;
- closure condition.

You do not need a complete refactor before placing useful rules into CI.

### 15.5. Prevent Baselines from Becoming Permanent Exemptions

Baselines require a paydown process. Otherwise, old violations stay protected forever and rules drive zero progress.

## 16. Keeping Checks Fast, Reliable, and Easy to Fix

CI gates are useful only when reliable and fast enough to act on.

### 16.1. Prefer Determinism

Architecture tests should not depend on network access, production data, or wall-clock time. The same commit and toolchain should yield consistent results.

### 16.2. Group Tests by Speed and Risk

- fast checks: import rules, build graphs, unit/architecture tests;
- medium checks: context, contract, migration, and integration tests;
- slow checks: load, end-to-end, canary prep, and security assessments.

### 16.3. Cache Wisely

Cache dependency downloads and build outputs when cache keys include lockfiles, toolchain, and necessary config. Do not cache test results in ways that skip new sources or new rules.

### 16.4. Helpful Error Messages

A good failure message states:

- which rule was violated;
- which classes/packages/modules are involved;
- what the forbidden dependency is;
- how to find docs or the owner;
- how to re-run the check locally.

Avoid messages that say only "Architecture test failed" with no details.

### 16.5. Test the Rules Themselves

Rules are code and can have bugs. When adding or editing rules, verify that:

- a sample violation is caught;
- a valid case passes;
- exceptions are properly scoped;
- source-set scope is accurate;
- the rule does not accidentally exclude key packages.

## 17. Integrating Checks into Developer Workflows

CI is the final gate before merge, yet earlier feedback lowers fix costs.

### 17.1. Running Locally

Commands for architecture tests and contract validation should be easy to find in technical READMEs or build tasks. Developers should be able to run the same CI commands before opening pull requests.

### 17.2. IDE Feedback

Some import, dependency, or formatting rules can be integrated into IDEs. This provides early feedback, while CI remains the shared source of truth since not all developers share identical plugins or settings.

### 17.3. Pre-Commit Hooks

Hooks can run fast checks, yet avoid putting heavy integration suites there that slow down commits. Hooks can also be skipped; never replace required CI checks with hooks.

### 17.4. Documenting Rules

Each rule needs a short guide page or section explaining:

- why it exists;
- example violations;
- how to fix;
- valid exceptions;
- the owner to ask.

Developers who understand the rationale are less likely to seek ways around gates.

## 18. Tracking Effectiveness of Boundary Checks

Do not measure only rule counts or CI failures. Check whether verification reduces cascading impact and improves maintainability.

### 18.1. Detection Metrics

- new violations caught by CI;
- violations fixed before merge;
- boundary types most frequently violated;
- false positive counts;
- active and expired waivers.

### 18.2. Quality Metrics

- modules affected when changing an implementation;
- consumers needing edits when changing an API;
- dependency upgrade lead time;
- releases requiring coordination;
- post-deployment contract defects;
- time spent investigating dependency failures.

### 18.3. Developer Experience Metrics

- CI duration;
- test flakiness rate;
- time from pull request creation to feedback;
- reruns due to environment issues;
- rate of ignored warnings.

A gate with many false warnings or excessive runtime degrades process quality regardless of rule count.

### 18.4. Evaluating by Trend

Compare month over month or release over release to see whether new violations fall, legacy issues are resolved, and change lead times improve. Never use a single week or single pull request to judge effectiveness.

## 19. Common Mistakes

### 19.1. Having Checklists Without Automated Checks

Checklists assist reviewers yet do not guarantee every pull request is checked consistently. Invariants expressible precisely should be codified as tests or CI rules.

### 19.2. Having CI Without Semantic Reviews

Import rules do not know whether statuses carry the right meaning. Schema diffs do not know how consumers use fields. Reviewers must still evaluate semantics, ownership, and impact.

### 19.3. Overly Broad Bans

Banning all framework dependencies can block valid adapters or composition roots. Rules must distinguish layers and responsibilities.

### 19.4. Blocking Merges with Ownerless Rules

Developers do not know whom to ask or how to fix. Every important rule needs an owner and guidance.

### 19.5. Disabling Rules Because of Legacy Code

Legacy is no reason to drop all verification. Use baselines, block new violations, and steadily pay down architectural debt.

### 19.6. Waivers Without Expiration

Permanent exceptions become official paths outside the architecture. Record owners and review dates.

### 19.7. Architecture Tests Depending on Order or Shared State

Flaky rule tests erode CI trust. Tests must be deterministic, independent, and free of uncontrolled shared mutable state.

### 19.8. Measuring Only Coverage or Rule Counts

Many rules do not equal sound boundaries. Measure change blast radius, consumer compatibility, and maintenance cost.

### 19.9. Using Suppressions Just to Turn Pipelines Green

Broad suppressions hide real violations. Exceptions must be narrow, justified, owned, and time-bound.

### 19.10. Failing to Update Rules When Architecture Changes

Old rules can block valid new structures or stop protecting the right boundaries. Architectural changes must update docs, rules, and tests accordingly.

## 20. Process for Introducing a Boundary Rule into Reviews and CI

1. **Identify risk:** which changes can introduce coupling or cascading impact?
2. **Select boundary:** layer, module, API, schema, event, or resource?
3. **Write the rule:** state clearly what is allowed and forbidden.
4. **Choose verification method:** static rule, architecture test, contract test, config test, or review.
5. **Create examples:** one violating case and one valid case.
6. **Establish baseline:** identify existing architectural debt.
7. **Add to local workflow:** enable developers to run before pushing.
8. **Add to CI:** required check for critical invariants.
9. **Improve error messages:** list class, dependency, rule, and fix guidance.
10. **Define waivers:** owner, scope, rationale, and expiration date.
11. **Update PR templates:** ask about contracts, ownership, consumers, and relevant tests.
12. **Track outcomes:** false positives, CI duration, new violations, and change impact.
13. **Review periodically:** retire obsolete rules and add new boundaries.

## 21. Pull Request Review Checklist

Before approving a change with architectural impact, verify:

- [ ] Does the change invert dependency direction between layers or modules?
- [ ] Are new dependencies placed with the right owner?
- [ ] Are application/domain protected from leaking SDKs, ORM entities, or framework types?
- [ ] Does any module access another module's internal packages or schemas?
- [ ] Were API/event/schema changes evaluated for compatibility?
- [ ] Which consumers need updates or coordinated releases?
- [ ] Are corresponding contract tests or architecture tests present?
- [ ] Were configuration, profiles, secrets, or wiring modified?
- [ ] Is there any new shared state or temporal coupling?
- [ ] Are migrations compatible with running versions?
- [ ] Did CI required checks pass?
- [ ] Do exceptions have an owner, rationale, and expiration?
- [ ] Does the pull request provide enough information for others to understand the impact?

## 22. CI Gate Design Checklist

Before promoting a rule to a required check, ask:

- [ ] Does the rule protect a meaningful architectural invariant?
- [ ] Are source, module, and test scopes defined?
- [ ] Were both valid and violating examples tested?
- [ ] Is the rule deterministic and reliable?
- [ ] Does execution time fit the stage?
- [ ] Do errors pinpoint the violating dependency or contract?
- [ ] Can developers run it locally?
- [ ] Is there an owner maintaining the rule and documentation?
- [ ] Is there a way to handle legacy code and narrow waivers?
- [ ] Is the CI gate actually configured as a merge requirement?
- [ ] Are results archived for review and investigation?
- [ ] Are metrics in place to track false positives and effectiveness?

## 23. Key Takeaways

- Architectural boundaries must be checked continuously because dependencies creep in through small changes.
- Static rules suit imports, dependency graphs, layers, and package ownership.
- Contract tests suit APIs, events, schemas, and semantics consumers depend on.
- Context/integration tests verify wiring, configuration, and real communication.
- Reviewers evaluate ownership, semantics, change impact, and dependencies not inferable automatically.
- CI should block clear invariants, warn on signals needing evaluation, and provide actionable messages.
- Legacy code is managed with baselines and blocking new violations, not disabling whole rules.
- Waivers must be narrow, owned, justified, and have review deadlines.
- Effectiveness is measured by change impact, consumer compatibility, stability, and feedback cost, not just rule count.

When reviews and CI collaborate to protect key contracts, boundaries no longer depend solely on individual developer memory. Teams catch wrong-way dependencies early, keep APIs and data within owning boundaries, and reserve manual review for semantic decisions that tools cannot replace.
