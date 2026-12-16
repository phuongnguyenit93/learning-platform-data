# Combining Build Checks with Behavioral Contract Evaluation

## Objectives

A change can compile successfully yet still break components that depend on it. Conversely, an API contract may pass verification in a test environment while the artifact fails to build or lacks configuration needed to run. Therefore, build checks and behavioral contract evaluation must be combined as complementary layers of control.

**Build checks** confirm that source code and dependencies can be compiled, packaged, and pass required structural checks. **Behavioral contract evaluation** confirms that a component still collaborates properly with consumers via published APIs, messages, events, or ports. One side focuses on artifact validity and code structure; the other focuses on what consumers observe and rely on.

In loose coupling design, clear collaboration contracts allow a component to change with minimal cascading impact. Build checks detect issues inside the component itself; contract checks detect changes that deviate from commitments between components. Combining both layers in CI catches issues before release and supports independent deployment.

After this lesson, you will be able to:

- Distinguish build checks, structural tests, and behavioral contract evaluation.
- Explain why a passing build does not prove consumer compatibility.
- Identify which behaviors and data need protection in a contract.
- Combine compile, package, static analysis, and architecture tests with consumer/provider contract tests.
- Design CI pipelines that verify both internal changes and cross-version compatibility.
- Manage contract artifacts, provider states, version matrices, and deprecation.
- Set risk-based quality gates without turning the pipeline into redundant testing.

## 1. Two Different Questions That Need Answers

Build checks and contract evaluation often run in the same pipeline, yet they answer two distinct questions.

| Verification Layer | Question | Examples of Caught Issues |
|---|---|---|
| Compile/build | Does source code compile and resolve dependencies? | Type mismatch, missing class, non-existent dependency |
| Package/artifact | Is the artifact packaged properly with needed resources? | Missing config file, resource, or generated class |
| Static/architecture check | Does code comply with structural rules? | Domain importing Spring, module calling back into adapter |
| Unit test | Is the component's own logic correct? | Wrong order total calculation, invalid order state |
| Contract test | Does the provider fulfill what consumers rely on? | Dropped field, changed status, altered event semantics |
| Integration test | Does the adapter connect properly to infrastructure? | Broken JPA mapping, wrong broker serialization |
| End-to-end test | Does the business flow across multiple components complete? | Checkout cannot complete the full workflow |

For example, Order Service changes its response from:

~~~json
{
  "orderId": "O-1042",
  "status": "PLACED",
  "total": 250000
}
~~~

to:

~~~json
{
  "orderId": "O-1042",
  "state": "PLACED",
  "total": 250000
}
~~~

The provider code may compile and package cleanly. Provider unit tests may also pass if tests were updated to match the new field. Yet Reporting Service still reads the `status` field and fails at runtime. This is a contract failure that the provider's build cannot detect on its own without checking consumer expectations.

The reverse can also happen: a contract artifact describes the right response, yet the provider build fails because a class does not compile. A contract only matters when an implementation can be built and verified.

## 2. What Do Build Checks Confirm?

Building is the process of turning source code and resources into a usable artifact. Depending on the ecosystem, it may involve multiple steps:

1. Resolve dependencies and plugins.
2. Generate source code if the project uses code generation.
3. Compile production code.
4. Compile test code.
5. Run static analysis or linting.
6. Run unit tests per build configuration.
7. Package the JAR, WAR, image, or corresponding artifact.
8. Verify generated artifacts and metadata.

For example, in Java:

~~~bash
./mvnw clean verify
~~~

or:

~~~bash
./gradlew clean build
~~~

Exact commands depend on repository configuration. Do not assume a single build command always runs every check: some projects split integration tests, architecture tests, or contract verification into separate tasks.

Build checks can detect:

- Syntax, type, and reference errors.
- Unresolvable dependencies or plugins.
- Failed annotation processors or code generators.
- Test code that fails to compile.
- Unit test failures attached to the build lifecycle.
- Unpackaged resources or configurations.
- Lint/static analysis rule violations when configured as quality gates.

A passing build only shows that the configured steps succeeded. It does not prove current consumers can understand responses, handle events, or rely on provider semantics.

## 3. What Does Behavioral Contract Evaluation Confirm?

A behavioral contract describes what consumers can observe and rely upon when collaborating with a provider. Contracts can be HTTP APIs, event schemas, messages, file formats, command-line interfaces, or internal ports between modules.

For APIs, a contract can protect:

- Required methods, paths, and headers.
- Request fields, data types, and required-field rules.
- Response statuses and data structures.
- Meaning of each field, units, and allowed values.
- Behavior for missing or invalid data.
- Authentication, authorization, and error rules.
- Compatibility across coexisting versions.

For events, a contract must also specify event type, schema version, metadata, partition key, ordering, and appropriate delivery semantics.

What matters is evaluating **observable behavior**, not testing implementation details outside the contract. Consumers care that `OrderPlaced` carries the correct order ID, total amount, and business timestamp; they do not need to know whether the provider persists data with JPA or JDBC.

## 4. Why Must Both Layers Be Combined?

There are four basic scenarios:

| Build Check | Contract Check | Meaning | Decision |
|---|---|---|---|
| Pass | Pass | Artifact is valid and checked contracts remain compatible | Proceed to remaining gates |
| Pass | Fail | Code builds, yet a change fails to satisfy consumers | Block release or require migration plan |
| Fail | Pass or not run | Contract describes expectations properly, yet implementation fails to build | Block; fix build errors first |
| Fail | Fail | Both artifact and contract errors exist | Triage, fix in dependency order, and re-run |

A passing contract does not substitute for a passing build. A contract could be verified against a mock or standalone schema artifact while the new implementation fails to compile.

Likewise, a passing build does not substitute for a passing contract. Compilers do not know which fields a consumer depends on or what business meaning a status value carries unless those rules are codified as dedicated checks.

When combined, the team gains evidence on both sides: the component can be produced and still honors its commitments to consumers.

## 5. Scoping Contracts Before Adding Quality Gates

Not every function or class needs cross-service contract tests. Start at boundaries that have independent consumers or risk cascading change impact:

- REST or GraphQL APIs consumed by other services.
- Events or messages processed asynchronously by consumers.
- Import/export files with schemas read by other systems.
- Ports between modules with different lifecycles or ownership.
- Public SDKs or libraries for consumers outside the repository.
- Plugin or extension point contracts.

For internal functions within the same module, unit tests and architecture tests may fit better. Turning every class into a separate contract makes management overhead exceed protective value.

Every contract should have an owner, consumers, intended purpose, version, and support scope. Without knowing who relies on a contract, it is hard to tell which changes are breaking or when old contracts can be retired.

## 6. Combining Compilation and Architecture Checks

Build checks can do more than compile. A loosely coupled project can configure architectural rules to prevent dependencies from pointing in the wrong direction.

For example, domain and application must not import Spring or adapters:

~~~java
@AnalyzeClasses(packages = "com.example.orders")
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnSpring =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("org.springframework..");

    @ArchTest
    static final ArchRule domainMustNotDependOnAdapters =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter..");
}
~~~

This is an ArchUnit-style example; packages and syntax must be adjusted per project. Rules can run as tests during the build.

Architecture tests protect dependency direction and module boundaries. They do not replace contract tests: a module can follow dependency direction yet still return wrong statuses or alter event semantics.

Choose rules meaningful to the real architecture. Avoid creating overly broad denylists that hinder valid code or tests that check package names without protecting real boundaries.

## 7. Consumer Contracts and Provider Verification

A common way to combine them is consumer-driven contract testing:

1. The consumer tests how it calls the provider and generates a contract artifact.
2. The contract artifact is stored and versioned.
3. The provider builds its implementation.
4. Provider verification runs the contract against the provider application or adapter.
5. CI aggregates results by provider version and consumer version.
6. Deployment gates check version combinations that must coexist.

~~~mermaid
flowchart TD
    C[Consumer source change] --> CB[Consumer build]
    CB --> CT[Consumer contract test]
    CT --> CA[Publish contract artifact]
    P[Provider source change] --> PB[Provider build and unit tests]
    PB --> PV[Provider verification]
    CA --> PV
    PV --> M{All supported contracts pass?}
    M -->|Yes| A[Artifact eligible for release]
    M -->|No| X[Block and investigate]
~~~

Consumer tests should reflect the requests/responses or events the consumer actually uses. Provider verification needs to execute enough of the provider path to check the public contract, without necessarily booting the entire production system.

Do not test the consumer solely with hand-written mocks and conclude the provider is compatible. Mocks can keep returning an old field long after the provider deleted it. Shared contract artifacts and provider verification connect both sides' expectations.

## 8. Example: Build Passes, Yet Behavior Is Incompatible

Suppose Order Service has a response model:

~~~java
public record OrderResponse(
    String orderId,
    String status,
    long total
) {}
~~~

Consumer Reporting reads `status` to decide which orders belong in a report. Provider changes the model:

~~~java
public record OrderResponse(
    String orderId,
    String state,
    long total
) {}
~~~

Provider classes still compile. Provider unit tests are updated to the new model and pass. The artifact packages successfully.

Yet Reporting's contract still requires `status`. Provider verification against active contracts fails because the response no longer contains that field. The pipeline should block the release or require a compatible change.

A safer transition path:

1. Provider adds `state` while continuing to return `status` with the same semantics.
2. Build and contract verification confirm both old and new consumers are served.
3. Consumers migrate to reading `state`.
4. Telemetry confirms no supported consumers still use `status`.
5. Provider deprecates and removes `status` in a separate change.

This lets both sides deploy at different times while preserving the contract during transition.

## 9. Example: Build Passes, Yet Event Contract Semantics Are Wrong

An event can keep the same JSON structure while changing a field's meaning:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "total": 250000,
  "currency": "VND"
}
~~~

Previously, `total` was the post-discount amount; after a change, the producer uses it for the pre-discount amount. The schema remains valid, the serializer runs, and the build passes. Consumer Analytics may overcount actual revenue.

Contracts must protect semantics, not just data types. If meaning changes, a new field or event version, clear documentation, and a consumer migration plan are needed. A schema compatibility checker will not automatically detect semantic changes when the schema itself stays unchanged.

## 10. Designing a Layered, Cost-Aware CI Pipeline

A pipeline can be organized into stages:

~~~mermaid
flowchart TD
    A[Commit or pull request] --> B[Compile and dependency resolution]
    B --> C[Static analysis and architecture rules]
    C --> D[Unit tests]
    D --> E[Package artifact]
    E --> F[Consumer contract generation or retrieval]
    F --> G[Provider contract verification]
    G --> H[Integration tests]
    H --> I[Compatibility and release gates]
    I --> J[Build artifact ready for deployment]
~~~

Not every stage must run sequentially in one job. Independent jobs can run in parallel, provided provider verification uses the exact right artifact and contract versions.

A reasonable tiering:

- **Every commit:** compile, static checks, architecture rules, and fast unit tests.
- **Pull request:** build artifact, relevant consumer contract tests or provider verification.
- **Before merge or release:** verify all still-supported contracts and the version matrix.
- **Before production:** integration tests needing real infrastructure, configuration checks, and deployment readiness.
- **After deploy:** smoke tests and metric observation to confirm the real environment.

Prioritize fast feedback for cheap-to-detect bugs. Checks needing containers or multiple services can run in later stages, yet must run before release if they protect critical contracts.

## 11. Quality Gates Should Be Based on Risk and Ownership

A good quality gate clearly explains why a build or release is blocked. Avoid a generic red pipeline status that fails to show whether the error belongs to compile, architecture, unit, or contract.

| Change | Build Check | Contract Check | Gate |
|---|---|---|---|
| Internal algorithm edit, no API change | Compile, unit, architecture | Related contracts may skip re-run if pipeline scopes impact | Based on internal tests |
| Adding an optional response field | Full build | Old and new consumers | Release only when compatible |
| Removing a field in active use | Full build | Active consumer contracts | Block until migration completes |
| Changing event field meaning | Build, schema validation | Semantic and consumer contracts | Treat as breaking change |
| Framework upgrade | Compile, static, integration | Public contracts must still pass | Prevent framework upgrade from drifting API |
| Changing persistence implementation | Build, adapter integration | Provider's public contracts | Consumers need not know implementation changed |

Ownership must also be clear:

- Consumer owners are responsible for declaring real expectations.
- Provider owners are responsible for maintaining and verifying published contracts.
- Platform/CI owners are responsible for storing artifacts, querying versions, and enforcing gates.
- Architecture team or module owners are responsible for dependency direction rules under shared conventions.

When a contract fails, show which consumer is affected, which interaction failed, and which provider version is being checked. That helps fix the right boundary instead of mass-updating tests just to turn the pipeline green.

## 12. Managing Contract Artifacts and Version Matrices

Contract artifacts should be stored with provenance metadata:

- Consumer and provider names.
- Consumer version that generated the contract.
- Contract/schema version.
- Commit or build that produced the artifact.
- Status: active, deprecated, or retired.
- Owner and support end date if applicable.

During rolling deployments, provider v2 may need to serve consumer v1 and v2 simultaneously. Checking only the latest pair is therefore insufficient.

| Provider | Consumer | Verification Needed |
|---|---|---|
| v1 | v1 | Current contract |
| v2 | v1 | Compatibility during rollout phase |
| v2 | v2 | New contract |
| v3 | v1 | Supported only if still within compatibility policy |
| v3 | v2 | Compatible if this consumer remains active |

The matrix does not need every historical combination. It must reflect versions that can genuinely coexist in production and those committed to be supported.

When a consumer is decommissioned, contracts should be retired in a controlled manner. Otherwise, the provider is forced to retain old fields or endpoints indefinitely.

## 13. Distinguishing Schema Contracts from Behavioral Contracts

Schema validation confirms structure: fields exist, data types match, enums and constraints align. Behavioral contracts also cover semantics and system reactions.

Examples:

- `total` being a number does not state whether it is pre-tax or post-tax.
- `occurredAt` being a string does not specify timezone.
- `status` being an enum does not guarantee consumers understand state transitions properly.
- HTTP 200 does not guarantee the operation has been committed.
- An event having a valid schema does not guarantee it is emitted after the transaction succeeds.

Therefore, combine:

- Schema compatibility checks for structure.
- Consumer/provider contract tests for interactions.
- Unit tests for semantic rules and mappings.
- Integration tests for transactions, serialization, and adapters.
- End-to-end tests for critical business journeys.

Do not demand that a single tool prove every property of a contract.

## 14. Handling Contract Failures in a Controlled Way

When contract verification fails, do not automatically update the contract to match the new provider. First, determine whether the failure is:

1. The provider unintentionally broke an existing commitment.
2. The consumer contract contains an assumption no longer in use.
3. Both sides agreed on a change but have not updated the version or rollout plan.
4. Provider state or test fixtures are wrong.
5. The contract test is overly strict and checks details outside the contract.
6. Test environment issues make provider verification non-reproducible.

Resolution workflow:

- Read the failing interaction and fields.
- Identify the consumer owner and provider owner.
- Compare the change against the published contract.
- Classify as breaking or non-breaking structurally and semantically.
- If the provider is wrong, restore compatibility.
- If the contract changed intentionally, version it and create a migration plan.
- If the test is out of scope, fix the test with rationale and evidence.
- Re-run the build and contract gate on the final artifact.

Do not bypass gates by disabling tests without a managed exception. If an urgent hotfix is needed, the exception must have an owner, consumer scope, expiration, and follow-up verification plan.

## 15. Avoiding Slow Pipelines and Redundant Testing

Combining build and contract checks does not mean every test must run multiple times at every stage. Categorize tests by speed, scope, and risk.

Principles:

- Compile once per artifact and reuse the built artifact.
- Run unit tests close to changed modules.
- Run architecture rules when relevant code or dependency graphs change.
- Generate contracts from consumer tests and store artifacts, avoiding unnecessary regeneration.
- Run provider verification against active contracts.
- Use integration tests for infrastructure not covered by contract tests.
- Use end-to-end tests selectively for high-risk journeys.
- Group tests by owner and report results per boundary.

Do not drop contract tests simply because the pipeline is slow. Measure timings, eliminate duplicate contracts, optimize provider state setup, and parallelize independent interactions. If affected consumers can be pinpointed accurately, CI can run relevant contracts first and the full set at the release gate.

## 16. Conceptual Pipeline Example

A CI configuration can clearly express both gate groups:

~~~yaml
stages:
  - build
  - verify-internal
  - verify-contract
  - release-check

build:
  stage: build
  script:
    - ./mvnw -B clean package

internal_checks:
  stage: verify-internal
  script:
    - ./mvnw -B test
    - ./mvnw -B verify -DskipPackage

contract_checks:
  stage: verify-contract
  script:
    - ./mvnw -B pact:verify
  needs:
    - build
    - internal_checks

release_compatibility:
  stage: release-check
  script:
    - ./scripts/check-supported-contract-matrix
  needs:
    - contract_checks
~~~

This is an illustrative configuration, not an out-of-the-box runnable file. Task names and artifact reuse depend on the build tool, contract plugin, and CI platform. In real projects, avoid rebuilding with different configurations between the build stage and verification stage; provider verification should run on the exact artifact or source revision intended for release.

## 17. Measuring Effectiveness of the Two Verification Layers

Do not merely count passing tests. Track whether the gates catch the right risks and reduce cascading impact.

Useful metrics:

- Percentage of breaking changes caught before merge or deploy.
- Number of contract failures occurring after production release.
- Time from contract failure to identifying owner and root cause.
- Number of consumers affected by a provider change.
- Rate of passing builds with failing contracts.
- Pipeline duration and wait time for provider verification.
- Number of legacy contracts still maintained.
- Percentage of releases requiring coordinated multi-service deployment.

Metrics must be interpreted in context. A high contract failure rate may indicate the provider frequently breaks commitments, or that contracts check too tightly. A low failure rate may be a positive sign, or mean consumers have not declared enough expectations.

Review false positives, production escapes, and actual contract usage together.

## 18. Common Mistakes

**Treating a passing build as proof of compatibility.** Compilers do not know which fields or semantics consumers rely upon. Run contract verification for boundaries with consumers.

**Treating a passing contract as proof of a valid artifact.** Contracts may have been checked against mocks or standalone schemas. Builds and packaging must still pass.

**Checking only JSON structure.** Schemas can match while field meaning, status values, or event emission timing are wrong. Protect the semantics consumers rely on.

**Testing only the latest consumer.** Old versions may still be running during rollout. Verify all supported combinations.

**Putting every internal detail into contracts.** Overly tight contracts block provider refactoring. Check only what consumers actually observe.

**Updating contracts immediately whenever the provider changes.** Doing so can hide breaking changes. Verify whether changes were agreed upon and have a migration plan.

**Running full end-to-end tests instead of contract tests.** E2E tests are expensive and slow to pinpoint failing boundaries. Use contract tests for compatibility and E2E for critical journeys.

**Disabling gates on a red pipeline without triage.** Failures may be real regressions. Find the root cause and manage time-bound exceptions.

**Never retiring old contracts.** Providers end up maintaining compatibility forever. Use telemetry and clear deprecation policies.

## 19. Pre-Merge Change Review Process

For a change that may affect module or service boundaries, verify in order:

1. **Determine scope:** does it alter code, dependencies, APIs, events, schemas, or configuration?
2. **Run build:** compile, package, and configured internal checks.
3. **Check architecture:** are dependency direction and module boundaries still valid?
4. **Run unit tests:** does changed logic preserve business rules?
5. **Identify consumers:** which components use the contract?
6. **Evaluate contract:** have requests, responses, errors, schemas, or semantics changed?
7. **Run consumer/provider verification:** do active contracts pass?
8. **Check versions:** can old and new consumers coexist during rollout?
9. **Run appropriate integration tests:** do adapters and infrastructure work as expected?
10. **Decide on release:** approve release, require expand-contract, or plan a breaking change.

Short reviewer checklist:

| Question | Required Evidence |
|---|---|
| Can the artifact be built? | Build log and successful artifact |
| Is dependency direction correct? | Architecture/static checks |
| Is internal logic protected? | Relevant unit tests |
| Will consumers keep working? | Contract verification |
| Is data semantics preserved? | Contract assertions and business tests |
| Can old versions coexist? | Compatibility matrix |
| Are adapters/infrastructure correct? | Required integration tests |
| Is there a deprecation plan if breaking? | Owner, telemetry, and expiration |

## Conclusion

Build checks confirm that source code and artifacts can be produced according to configured steps; contract evaluation confirms that providers still satisfy what consumers observe and rely upon. Both layers must go together because a passing build does not prove behavioral compatibility, and a passing contract does not prove the implementation builds and runs. Combining compilation, static and architecture checks, unit tests, consumer/provider contract verification, and risk-based integration tests forms clear quality gates. When contracts are managed with owners and versions, teams catch breaking changes early, protect collaboration boundaries, and reduce the need to deploy multiple components simultaneously.
