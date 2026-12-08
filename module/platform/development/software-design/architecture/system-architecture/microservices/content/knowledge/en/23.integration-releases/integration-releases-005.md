# Managing Shared Library Versions and Avoiding Forced Lockstep Updates

In a microservices architecture, development teams often want to reuse Java code for logging, observability, token validation, HTTP communication, configuration, and small data transformations. The simplest approach is packaging them into shared libraries consumed by multiple services. However, if every library change forces all services to upgrade, rebuild, and deploy on the same day, the system gradually loses a core benefit of microservices: **the ability to release each service independently**.

This lesson explains how to design library boundaries, manage versions, establish compatibility commitments, and structure release workflows so Order Service can run a stable library version while Payment Service adopts a newer one. The goal is pragmatic reuse without creating a "distributed monolith" around build and deployment schedules.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish **build-time** shared libraries from **runtime** inter-service communication contracts.
- Identify utilities suited for sharing vs. domain models that induce tight coupling.
- Design versioning policies grounded in source, binary, behavioral, configuration, and data compatibility.
- Use Semantic Versioning, artifact repositories, BOMs/platforms, version catalogs, and dependency locking without forcing every service to upgrade together.
- Apply **additive changes**, adapters, and deprecation windows to support older versions during transitions.
- Build compatibility matrices and test published library versions against consumers.
- Organize releases, rollouts, rollbacks, security patching, and legacy version retirement based on risk.

## 2. What Couplings Can "Sharing" Introduce?

Suppose three services use the observability-kit library:

~~~text
                             Artifact Repository
                        com.example:observability-kit
                             /       |       \
                         v1.2.4    v1.4.0   v1.5.1
                           |         |        |
                           v         v        v
                     Order Service Payment  Notification
                         release A  release B  release C
~~~

Each service chooses the library version appropriate for itself. Published artifacts are immutable: version 1.4.0 never changes after publication. Each service builds its own artifact, bundles the dependency into its application classpath, or ships it inside its container image.

This design model differs sharply from the following situation:

~~~text
shared-library HEAD changes
           |
           v
Force Order, Payment, Notification to edit code together
           |
           v
Only allow merge if all services build against new HEAD
           |
           v
Deploy all three in the same window
~~~

The second setup turns an internal library edit into a system-wide coordination event. The problem does not lie in creating reusable packages; it lies in **compatibility contracts, version selection mechanisms, and release policies**.

Several dependency dimensions must be separated:

| Relationship | Example | Consequence of Change |
|---|---|---|
| Source dependency | Service compiles against a library API | Can cause compile failures |
| Binary dependency | Compiled JAR calls class/method in library | Can cause NoSuchMethodError, linkage errors |
| Behavioral dependency | Service expects 2 retries, 500 ms timeout | Can alter runtime behavior while still compiling cleanly |
| Configuration dependency | Library renames property or environment variable | Can fail service startup or silently alter policies |
| Data dependency | Library serializes JSON events | Can break contracts with other services |
| Infrastructure/runtime dependency | Library requires newer Java/Spring/SDK | Can force stack upgrades or runtime environment changes |
| Process dependency | Pipeline requires every repo to use "latest" | Imposes simultaneous upgrades despite no technical necessity |

Each relationship requires distinct verification. A green library CI build does not prove all consuming applications preserve expected behavior.

## 3. Guiding Principle: Each Service Owns Its Version

A service should only upgrade a library when its owning team has assessed the impact, run tests, and scheduled an appropriate deployment. Libraries provide **released versions and explicit contracts**; new library code never enters a service's runtime unless that service rebuilds.

Example:

| Time | Order | Payment | Notification |
|---|---|---|---|
| Week 1 | logging-kit 1.3.0 | logging-kit 1.3.0 | logging-kit 1.2.8 |
| Week 2 | 1.3.0 | 1.4.0 | 1.2.8 |
| Week 3 | 1.3.1 | 1.4.0 | 1.4.0 |
| Week 4 | 1.4.0 | 1.4.1 | 1.4.0 |

This is an illustrative upgrade timeline. Different versions can safely coexist across independent processes/services. **There is no need to force version parity across every service** merely because they use the same utility family. Within a *single service's classpath*, however, binary-coupled and transitive dependencies must still resolve to a compatible combination.

Two supplementary rules:

1. **Never overwrite released artifacts.** An artifact at version X must have invariant contents; to change contents, publish a new version. Overwriting JARs under the same version destroys build reproducibility and hampers incident investigations.
2. **Never default to latest.** Order's build should resolve controlled, verified dependency versions rather than auto-upgrading whenever a newer version appears in the artifact repository.

## 4. What Should and Should Not Be Shared?

Shared libraries work best when encapsulating stable technical capabilities with minimal knowledge of any specific service's business lifecycle.

| Category | Usually Suitable? | Notes |
|---|---|---|
| Logging and correlation IDs | Yes | Avoid forcing every service onto an unwanted logging backend or schema |
| Metrics/tracing adapters | Yes | Let services configure independently and maintain compatibility |
| Retry/backoff utilities | Conditional | Avoid automatically retrying operations with side effects |
| Authentication/token verification primitives | Yes | Separate technical verification from service-specific authorization policies |
| Small error/HTTP client utilities | Conditional | Avoid hardcoding URLs, schemas, and business workflows into clients |
| Common DTOs for a public API | Conditional | DTOs are versioned contracts; old and new clients must interoperate during transitions |
| Shared JPA/entity models across databases | Usually No | Couples services to each other's internal schemas |
| Order and Payment business rules inside common-core | Usually No | Forces synchronized releases whenever domain logic changes |
| "Mega starter" auto-configuring every service | High risk | Small updates can alter bean graphs, security, and dependencies everywhere |
| Shared secrets/configs holding production values | No | Use secret managers and runtime configs with isolated permissions |

For example, a trace context normalization helper belongs in an observability library. By contrast, rules determining "when an order qualifies for a refund given Payment's status" belong to the respective domain owners; sharing a Java class for that rule does not turn it into a safe distributed contract.

### When Contracts Need to Be Shared

If Payment emits a PaymentAuthorized event, publish a stable, versioned **schema/contract** or use a contract registry. This differs fundamentally from having every service reference Payment's Hibernate entities. The producer retains freedom to refactor internals while consumers depend solely on the published contract.

A shared Java DTO class may occasionally fit a homogeneous Java environment, yet never proves runtime compatibility between two services: producers and consumers deploy different versions independently, legacy messages sit in brokers, and non-Java consumers may exist.

## 5. Semantic Versioning: Helpful, Yet Insufficient

Semantic Versioning (SemVer) expresses versions as MAJOR.MINOR.PATCH, such as 2.5.3, with standard guarantees:

- **PATCH:** bug fixes that do not intentionally break the declared public contract.
- **MINOR:** new backward-compatible features within the declared API.
- **MAJOR:** allows breaking API or incompatible behavioral changes.

These commitments only hold meaning when the library defines its **public API** and stability guarantees. Simply making a Java package `public` does not mean an organization treats it as a "supported API". Document exported packages, extension points, public configs, wire formats, and support windows.

A patch bump can still break a service if it alters retry policies, serialization, bean auto-configuration, or key dependency versions. A version number is a **signal**, not a substitute for testing.

### 5.1. Change Classification Examples

| Change | Compatibility Impact | Handling Approach |
|---|---|---|
| Adding a new helper method without editing old ones | Consumer source/binary compatibility usually preserved | Typically MINOR |
| Bug fix changing normalized output format | Legacy consumer behavior may break | Regression test; PATCH or MAJOR per contract |
| Renaming a public method and deleting the old one | Source and binary breaking | MAJOR or deprecation period |
| Changing return type/signature | Can trigger compile/linkage errors | MAJOR or provide adapter |
| Adding a required parameter to a public constructor | Old consumers fail to build/link | Keep old overload or MAJOR |
| Adding an optional property with legacy default | Potentially additive | MINOR once compatibility is tested |
| Changing default timeout from 5s to 1s | Runtime behavior can break existing flows | Make opt-in/configurable or breaking version |
| Changing serialized timestamp or enum format | Wire compatibility, persistence | Evolve schema carefully; often needs major/contract version |
| Bumping Java runtime requirement from 17 to 21 | Runtime/platform breaking | Announce baseline and migration plan clearly |
| Forcing Spring Boot major upgrade via auto-configuration | Runtime and dependency graph | Consider separate artifacts, support branches, or major release |

A minor release should only be advertised as "compatible" if all critical public surfaces have been tested accordingly.

### 5.2. Never Confuse "Major Release" with "Everyone Must Upgrade"

Library v3 may break older APIs, yet that **does not force** Order on v2 to upgrade immediately if v2 remains in the artifact repository, stays within its support policy, and faces no critical mandatory incident. New services can adopt v3; existing services plan their v2-to-v3 migration on their own schedules.

Support policies can set an end-of-life date for v2, but that must be a deliberate product and operational decision announced early—not an accidental outcome of deleting older versions when publishing v3.

## 6. Multi-Layered Compatibility

### 6.1. Source Compatibility

Does existing consumer source code still compile when upgrading the library version? Example:

~~~java
// Public API v1
public interface EventIdGenerator {
    String nextId();
}
~~~

If v2 deletes nextId and keeps only generate, legacy consumers calling nextId fail to compile. To provide an upgrade path, retain the old method temporarily alongside the new one, marking it deprecated with a clear removal timeline.

### 6.2. Binary Compatibility

Does a previously compiled consumer JAR still run against the new library JAR? Renaming methods, altering constructor descriptors, changing a class to an interface, or flipping static/instance modifiers can cause the JVM to throw NoSuchMethodError, NoClassDefFoundError, or IncompatibleClassChangeError even if the library builds cleanly on its own.

Run binary API checks or execute compiled consumer samples against prior artifacts. Testing compilation from source against the new library alone does not prove binary compatibility.

### 6.3. Behavioral Compatibility

An HTTP SDK keeps the exact same sendRequest method yet begins auto-retrying POST requests three times instead of once. Consumers may suddenly trigger duplicate payments or extra load. At source and binary levels this looks compatible; at the business level it is not.

For behavioral contracts, document default timeouts, retries, exception types, HTTP status mappings, cache TTLs, callback ordering, and side-effect rules. When changing default behavior, prefer opt-in flags first and deprecate legacy defaults along a clear timeline.

### 6.4. Configuration Compatibility

Example library v1 config:

~~~yaml
resilience:
  client:
    connect-timeout-ms: 500
    max-attempts: 2
~~~

If v2 renames max-attempts to retry-count while silently ignoring the old key, retry counts quietly change. A safer migration path supports an alias during a transition window, logs deprecation warnings at metadata level, and defines precedence if both keys appear.

### 6.5. Serialization and Wire Compatibility

JSON, Protobuf, Avro, and XML schemas carry their own contracts. Adding optional fields with defaults is usually safer than altering field semantics or reusing old field numbers. New enum values can break consumers using exhaustive switches; nullability changes can break parsers.

Crucially, **library version is not synonymous with API/message version**. A service using event-schema library v2 can still emit payloads compatible with consumers on schema v1. Prove this via bidirectional read/write compatibility tests.

### 6.6. Runtime/Platform Compatibility

A library might require a newer JDK, Spring Boot major, Jakarta namespace, or Micrometer/OTel API shift. Even if the library's source API stays unchanged, older services cannot upgrade until their runtime qualifies. Publish a compatibility matrix or separate adapters per platform version instead of forcing every service to upgrade its entire stack for one minor helper.

## 7. Designing APIs for Independent Releases

Concrete patterns to reduce breakage:

**Keep interfaces small and stable.** Public APIs expose only supported operations; hide implementations and internal classes. Avoid leaking third-party framework/SDK classes in public signatures unnecessarily, as that couples callers to external versions.

**Add first, remove later.** When renaming APIs, publish new methods and retain old overloads/methods during transition; remove only in announced major releases.

**Allow opt-in configuration.** New retry/decoding behavior can be enabled in Payment before becoming library-wide default. Expose behavior explicitly via APIs rather than hidden global configuration.

**Preserve semantic contracts.** A method named verifySignature must retain signature verification semantics. Never embed Order and Payment business policies into it, forcing both services into lockstep releases.

**Separate core from adapters.** Framework-independent core logic can release on its own cadence, while adapters for Spring Boot/Kafka/HTTP clients carry distinct artifact coordinates and compatibility guarantees.

Example structure:

~~~text
company-observability-api
company-observability-core
company-observability-spring-boot-3-starter
company-observability-otel-adapter
~~~

This illustrates module organization, not a mandate to split every library into four JARs. Split only when doing so meaningfully decouples dependencies and clarifies compatibility guarantees.

## 8. Example: Avoiding Forced Changes with Versioned APIs

A team builds a validation library for Order and Payment. Version 1 exposes:

~~~java
public final class RequestValidator {
    public ValidationResult validate(String requestId) {
        // implementation
        return ValidationResult.valid();
    }
}
~~~

The team wants to add correlation context, yet deleting the old method and changing the signature forces every service to edit code upon upgrading:

~~~java
// Full replacement: source-breaking change.
public ValidationResult validate(String requestId, TraceContext trace) {
    // implementation
    return ValidationResult.valid();
}
~~~

A compatible path when the contract allows:

~~~java
public final class RequestValidator {
    // Keep legacy API so existing consumers continue working.
    public ValidationResult validate(String requestId) {
        return validate(requestId, TraceContext.empty());
    }

    // New API; consumers can migrate individually.
    public ValidationResult validate(String requestId, TraceContext trace) {
        // Actual validation logic executes here.
        return ValidationResult.valid();
    }
}
~~~

ValidationResult and TraceContext are illustrative types. The new method must not silently alter validation semantics of the old one. If missing trace context changes security requirements, design an explicit migration path rather than using a dummy default that weakens safety checks.

Rollout sequence:

1. Publish a minor version adding the new overload while retaining and testing the legacy overload.
2. Order upgrades the library without changing its code.
3. Payment adopts the new API independently and releases on its own schedule.
4. Once consumers have migration plans, emit deprecation warnings with upgrade guides and support end dates.
5. A subsequent major version can drop the legacy overload; unready services stay on the older library branch within the support window.

## 9. Managing Dependencies in Gradle Without Forcing Sync

Using Gradle Groovy DSL, each service declares explicit artifact coordinates and versions:

~~~groovy
// order-service/build.gradle
dependencies {
    implementation 'com.example.platform:observability-core:1.4.2'
}
~~~

~~~groovy
// payment-service/build.gradle
dependencies {
    implementation 'com.example.platform:observability-core:1.6.0'
}
~~~

The two services have separate classpaths and images; nothing requires matching versions simply because they share artifact coordinates.

An organization can use a **version catalog** for consistent dependency naming within a single repository:

~~~toml
# gradle/libs.versions.toml, example for a single repository.
[versions]
observability = "1.4.2"

[libraries]
observability-core = { module = "com.example.platform:observability-core", version.ref = "observability" }
~~~

~~~groovy
dependencies {
    implementation libs.observability.core
}
~~~

A catalog centralizes version management **within that build's scope**; it does not force other repos onto identical versions. If sharing a catalog across multiple repos, version and publish the catalog as an opt-in artifact/convention rather than making catalog edits require simultaneous merges everywhere.

### 9.1. What Problem Does a BOM or Gradle Platform Solve?

When a service uses multiple artifacts from the same SDK, a BOM/platform **aligns binary-coupled versions inside that service's build**:

~~~groovy
dependencies {
    implementation platform('com.example.platform:platform-bom:3.2.0')
    implementation 'com.example.platform:observability-core'
    implementation 'com.example.platform:observability-http'
}
~~~

A BOM is not an obligation for every service in the company to upgrade on the same day. Order can pick BOM 3.2.0 while Payment picks BOM 3.3.0, provided each build resolves a valid dependency graph and compatible runtime.

Note: BOMs express version constraints; Gradle's conflict resolution also depends on constraints, dependency declarations, and plugins. To lock down an exact verified set of versions, inspect the resolved dependency graph and apply constraints/locking as needed instead of assuming a BOM strictly "pins" every transitive version.

### 9.2. Avoid Arbitrary Dynamic Versions

Pattern to avoid in release pipelines:

~~~groovy
dependencies {
    implementation 'com.example.platform:observability-core:1.+'
}
~~~

Rebuilding the same commit on a later day could pull a different 1.x version without locking or pinning. Independent releasing means **consumers intentionally choose when to upgrade**, so prefer explicit versions and reproducible dependency resolution.

Also avoid unstable snapshots as production baselines when rollback and precise traceability matter. Released artifacts should be immutable, carry checksums/provenance, and reside in access-controlled repositories.

### 9.3. Dependency Locking and Verification

Lockfiles record resolved transitive dependency versions per build. Dependency verification checks artifact integrity via metadata/signatures/checksums when properly configured. Together they make builds auditable and reproducible, though they do not replace compatibility testing or security patching.

Libraries must also publish accurate dependency constraints or metadata to avoid leaking unnecessary transitive dependencies into consumers. In Gradle, distinguishing `api` vs. `implementation` dependencies matters under the Java Library plugin: `api` leaks onto the consumer's compile classpath, whereas `implementation` stays encapsulated whenever possible.

## 10. Intra-Service vs. System-Wide Synchronization

Distinguish two requirements:

**Within one service:** `observability-core` and `observability-http` may require compatible APIs on the same classpath. If a newer adapter calls a method absent in an older core, that service's build must resolve a valid combination. BOMs and integration tests catch such mismatches.

**Between two services:** Order and Payment run in separate processes. They do not share a classpath. One using core 1.4 and the other using core 1.6 is completely normal so long as API/event contracts remain compatible.

One notable exception is components sharing **a single runtime**, plugins loaded into one JVM, or shared container classloaders. Under a shared classloader, differing JAR versions can collide. That calls for proper classloading isolation—not a company-wide single version mandate across independent microservices.

## 11. Client SDKs: Convenient for Consumers, Easy to Couple

A client library for the Payment API can help callers handle authentication, serialization, and retries. However, if the SDK bundles Payment's internal models, proprietary business rules, and major framework versions, any Payment change forces callers to upgrade.

Client SDK design should prioritize:

- Public, versioned endpoint and schema contracts.
- Configurable retry policies that never auto-retry side-effecting operations without idempotency protection.
- Explicit timeout, authentication, and tracing settings.
- Ability to talk to **multiple supported server versions** during transition windows.
- Compatibility tests against real/sandbox servers or official contract stubs.
- Zero direct dependencies on the API provider's entity/database models.

Example compatibility matrix:

| Client SDK | Payment API 1.x | Payment API 2.x |
|---|---|---|
| SDK 1.4 | Supported | Only if API 2 provides a tested compatibility path |
| SDK 1.5 | Supported | Can support both if verified by tests |
| SDK 2.0 | Potentially unsupported | Supported per contract |

The table illustrates possibilities; real support claims must be backed by tests. **Never assume** SDK 2 only works with API 2 or vice versa merely because major numbers match. JAR versioning and network protocol versioning are two distinct decisions.

## 12. Independent Deployment Using Expand-and-Contract

When changing APIs or data schemas shared across services, a safe transition pattern is **expand-and-contract**:

~~~text
Phase A — Expand:
Producer supports both old and new formats/behaviors.
Old consumers continue working.

Phase B — Migrate:
Consumers gradually switch to the new contract.
Individual consumers can still roll back while compatibility holds.

Phase C — Contract:
Once telemetry proves no legacy consumers remain in support scope,
new producer drops the legacy contract.
~~~

Example: Notification wants to add a `locale` field to the `UserRegistered` event:

**Before change:**

~~~json
{
  "eventId": "evt-42",
  "userId": "usr-1",
  "email": "example@example.test"
}
~~~

**After additive change:**

~~~json
{
  "eventId": "evt-42",
  "userId": "usr-1",
  "email": "example@example.test",
  "locale": "vi-VN"
}
~~~

Producers/consumers need clear rules for unknown fields, optional fields, and defaults. If older consumers tolerate unknown fields, they continue running seamlessly. Yet a deserializer configured with fail-on-unknown-properties will crash; test rather than assuming "adding a JSON field is always compatible."

This workflow allows Notification to deploy before or after other services within verified compatibility bounds instead of forcing a synchronized system-wide cutover.

### When Renaming or Retyping a Field

Replacing `userId` with `accountId` and dropping the old field immediately is breaking. Transition path:

1. For a transition period, the producer emits both fields under a clear contract ensuring they never conflict.
2. Consumers update one by one to read the new field, falling back to the old field while within the support window.
3. Measure legacy contract usage and check stored records in brokers/DBs requiring decoding.
4. Remove the legacy field only once no dependent consumers/historical records remain or an appropriate migration has run.

Protobuf/Avro versioning rules differ from JSON; field numbers and schema registry compatibility modes must be respected per technology.

## 13. Multi-Version Support Strategies During Transitions

An organization might adopt a release policy such as:

| Branch | Purpose | Policy |
|---|---|---|
| 1.x | Services not yet upgraded | Bug/security fixes within announced support window |
| 2.x | Current API | New features, patches, compatibility tests |
| 3.x prerelease | Testing major changes | Canary/trial consumers; not yet considered stable |
| Legacy EOL branch | Reproducing historical builds only | No security patches promised; replacement roadmap published |

This is an example, not a rigid rule requiring three branches. What matters is that each branch defines its **owner, support window, end-of-life criteria, testing requirements, and upgrade guide**.

If a critical vulnerability requires patching 1.x while 2.x is active, backport a compatible fix to 1.x when feasible. Avoid taking a 2.x major change and forcing 1.x consumers to upgrade their entire stack for a small fix if a backward-compatible patch is viable. For unbackportable flaws, an urgent upgrade may be necessary; treat that as an audited risk-assessed exception rather than normalizing lockstep releases.

### Deprecation Does Not Mean Immediate Deletion

A deprecated API still carries a policy-backed support period. Publish:

- Which API is deprecated and since which version.
- What replaces it; provide migration examples or adapters.
- The earliest removal date.
- How consumers detect they are still calling the deprecated API.
- Emergency override thresholds if a security risk arises.

Java's `@Deprecated` annotation triggers compiler/IDE warnings, yet does not replace migration docs or visibility into consumers living outside the library's repository.

## 14. Compatibility Tests Must Run Before Release

A trustworthy library release includes both internal library tests and consumer-focused checks.

| Check | Evidence Desired | Catches |
|---|---|---|
| Library unit tests | New version's functions/contracts work | Logic regressions |
| Public API/source compatibility check | Legacy sample consumers still compile against new library | Signature shifts, deleted classes/methods |
| Binary compatibility check | Previously compiled consumers still link and execute | JVM linkage breaks |
| Behavioral contract tests | Defaults, errors, timeouts, retries, serialization hold | Silent behavioral shifts |
| Consumer integration tests | Consuming services run business flows on new version | Config, bean, and dependency breaks |
| Provider/consumer contract tests | Inter-service APIs/events remain compatible | Wire-format/semantic breaks |
| Dependency/runtime matrix | Supported JDK, Spring, transitive SDK combos work | Runtime platform conflicts |
| Security/license checks | Artifacts and dependencies clear release policy | Vulnerable libraries, license violations |
| Rollback smoke test | Service reverts to prior artifact within allowed window | Incompatible migrations or one-way configs |

**Inspecting API diffs** catches breaking changes early. In Java, use public/binary API comparison tools or compile/run consumer test fixtures across artifact versions. Libraries using Spring auto-configuration must also verify application context startup and conditional bean registration.

### Consumer-Driven Compatibility

Library owners do not need to copy every service into a monorepo and rebuild all of them on every commit. Use contract tests, representative consumer fixtures, test matrices, or scheduled upgrade-trial pipelines per service. Crucially, record test outcomes by **library version + consumer baseline**.

If evidence is missing for an untested consumer, report the exact tested scope. Never claim "compatible with all services" simply because the library's unit tests passed.

### Illustrative Matrix

| Consumer | Current Version | Target Version | Required Verification |
|---|---|---|---|
| Order | 1.4.2 | 1.5.0 | Build, smoke test, observability contract |
| Payment | 1.3.7 | 1.5.0 | Retry/idempotency tests, payment sandbox |
| Notification | 1.2.9 | 1.4.2 | Email flow tests, provider adapter |
| Billing Batch | 1.3.7 | 1.5.0 | Job startup, cron window, transaction tests |

Staggered upgrade schedules are healthy; individual consumers may stay on distinct versions while meeting policy and running reliably.

## 15. Independent Artifact Release Workflow

Illustrative pipeline:

~~~text
Pull request modifying library
    |
    v
Unit + API/behavior compatibility checks
    |
    v
Build artifact + verify dependencies
    |
    v
Publish immutable version to artifact repository
    |
    v
Release notes + migration guide + compatibility matrix
    |
    v
Consumers choose upgrade timing (separate PRs, separate CI)
    |
    v
Canary / per-service deployment / observe
~~~

This workflow never requires a single commit spanning every service. Even when multiple services reside in a monorepo, pipelines can publish and release individual modules with independent versions and gates.

### 15.1. What Should Release Notes State?

Example for `observability-core 1.5.0`:

- Added new span context creation API; legacy methods remain supported.
- Emitted trace ID format unchanged.
- Default timeouts and exporters preserved.
- Published minimum required Java version.
- Tested Spring Boot/OTel adapter combinations listed.
- Upgrade recommendations, config changes to review, and rollback notes.
- Resolved issues, updated dependencies, and known risks.

Release notes stating only "refactored internal classes" fall short if an internal refactor inadvertently alters an exception type or metric name consumers depend upon.

### 15.2. Version Pinning and Artifact Retention

In production, pipelines must record:

- Exact library version and dependency lock/resolved graph.
- Artifact checksums/provenance/SBOM per organizational standards.
- Source commit, toolchain, and relevant build metadata.
- Service/image version embedding that library.
- Feature flags/default configs influencing behavior.

When incidents occur, operations teams can trace a running service image back to the exact bundled library—not merely whatever is currently "latest" in the repository.

## 16. Security Updates: Independent Yet Time-Bound

Independent releasing does not mean services can run vulnerable versions indefinitely. Balance autonomy with security policy.

Example patch for an authentication helper:

1. Library owner assesses impact and identifies supported branches.
2. Releases a backward-compatible patch where feasible, or announces a mandatory major migration if no safe path exists.
3. Inventories services actually depending on affected artifacts/versions.
4. Assigns priority and remediation deadlines based on risk, environment, and exposure.
5. Each service runs its own tests and deploys with observability; critical incidents may invoke expedited deployment paths.
6. Verifies live running environments, not merely updated build files in repositories.

**Coordinating remediation deadlines** for security risks is completely different from **locking release cycles** for all services during normal operations. Teams can share remediation deadlines while still building and deploying each service independently.

In particular, when libraries handle auth tokens, cryptography, deserialization, or high-risk dependencies, set realistic support windows and backport limits. Never keep a critically risky legacy branch alive forever just to promise "nobody ever has to upgrade."

## 17. Architectural Patterns That Force Lockstep Updates

### 17.1. "Everything" Shared Domain Models

~~~text
common-domain
  OrderEntity
  PaymentEntity
  InventoryEntity
  DatabaseMigration
  RepositoryBase
  BusinessStatus
  AuthorizationRule
~~~

If Order adds a new status to a shared enum, Payment and Inventory may be forced to edit source or rebuild despite not using it. Sharing entities couples services to each other's internal schemas and forces coordinated migrations.

Remediation: each bounded context owns its domain model and storage. Share only truly public contracts, ideally versioned schemas with backward compatibility; keep technical utilities independent of domain behavior.

### 17.2. An Over-Eager Mega-Starter

A `company-spring-starter` library might auto-enable security filters, HTTP retries, database configs, and tracing from a single dependency. A tracing update inadvertently alters Payment's authentication or transaction behavior.

Remediation: smaller modules, explicit conditional auto-configuration, opt-in for risky behaviors, starter compatibility matrices, and consumer startup tests.

### 17.3. Root Version File Forcing All Builds Together

In a monorepo, a root version file forces every service onto `project(":common")` HEAD on every build. That fits a single deployable unit, not independently deployable microservices.

To preserve independence within one repo, publish versioned common artifacts consumed per service version, or at minimum decouple build/release rules and maintain compatibility windows. Exact mechanisms depend on build structure.

### 17.4. Shared Database Migrations Inside a Library

A library executing migrations against a shared DB whenever any service starts forces all related services onto a hidden deployment schedule. Let the database/schema owner control migrations using expand-contract. Libraries should only encapsulate client logic within published contracts.

### 17.5. Self-Updating Dependencies at Runtime Startup

If application runtimes fetch "latest" code/plugins from a central source at boot, one library change can affect multiple services simultaneously without going through separate builds/deploys. Except for dedicated plugin architectures with strict compatibility governance, avoid this for core service libraries.

## 18. Per-Service Upgrade Strategy

Suppose Payment wants to move from library v1 to v2 while Order and Notification are not ready yet.

**Step 1: Scope assessment.** Identify public classes/methods Payment uses, transitive dependencies, defaults, runtime compatibility, and affected external contracts.

**Step 2: Prepare new release.** Library owner publishes v2 with migration docs; v1 remains available and supported per policy.

**Step 3: Trial upgrade in Payment alone.** Open a PR in Payment updating the dependency coordinate or BOM. Run builds, unit/integration tests, payment sandbox, binary/behavioral contract checks, and dependency conflict analysis.

**Step 4: Minimize runtime blast radius.** If v2 introduces new behavior, gate it behind opt-in/canary controls in Payment. Keep API/event contracts with Order stable so Order need not upgrade.

**Step 5: Release Payment.** Roll out progressively while monitoring latency, error rates, duplicate retries/charges, correlation IDs, and security failures. Keep a runnable rollback image and config ready.

**Step 6: Verify mixed environments.** Test Payment v2 interacting with live Order and Notification versions. Specifically verify stored legacy events, API retries, and schema decoding.

**Step 7: Schedule remaining services.** Order/Notification evaluate upgrades within the published support window. Avoid bundling library upgrades with massive business logic rewrites if doing so muddies rollback diagnostics.

**Step 8: Retire legacy.** Per policy, measure consumers remaining on v1, send warnings, open individual service PRs, and end support on schedule.

This scenario demonstrates that **avoiding mandatory coordinated deployments** does not mean "zero coordination." Teams still coordinate contracts, security advisories, support windows, and observability. Independence means each service adopts compatible versions and deploys on its own schedule.

## 19. The Critical Test: Coexisting Old and New Versions

An architectural strategy should be verified in a mixed-version environment:

~~~text
                API Gateway
                     |
            +--------+---------+
            |                  |
         Order v1           Payment v2
        Lib 1.4.2          Lib 2.0.0
            |                  |
            +------events------+
                     |
               Notification v1
                 Lib 1.3.9
~~~

During verification:

1. Order v1 calls Payment v2 APIs via supported contracts.
2. Payment v2 emits events readable by Notification v1.
3. Notification v1 handles duplicate events and unknown optional fields per policy.
4. Payment rolls back cleanly to v1 if needed without corrupting written data schemas.
5. No service is forced to recompile merely because another service upgraded its library.
6. Monitor critical runtime behaviors, not merely deployment status.

If tests fail due to cross-service serialization or config shifts, the issue lies in the **runtime contract** and cannot be solved simply by re-tagging JAR versions. Adjust contracts and transition mechanisms accordingly.

### Deployment Direction Matrix

Construct a producer/consumer matrix:

| Producer | Consumer | Verification Goal |
|---|---|---|
| V1 | V1 | Baseline |
| V2 | V1 | Backward compatibility for un-upgraded consumers |
| V1 | V2 | New consumer still reads legacy data on rollback or historical events |
| V2 | V2 | Stable new behavior |

Not every combination stays supported forever. Matrix scope depends on service contracts, event retention, and deploy/rollback windows; publish it explicitly.

## 20. When to Maintain Multiple Major Versions in Parallel

Maintaining multiple major branches temporarily makes sense when:

- Services have divergent upgrade cycles and cannot switch immediately.
- New library versions require a different runtime/JDK/SDK major version.
- External consumers depend on a public SDK.
- Serialization changes significantly while historical records must still be read.
- Older versions remain inside active security support windows.

Every supported branch multiplies backporting, testing, and operational overhead. Never keep every major version alive indefinitely merely to avoid retirement decisions. Sound policies define **end-of-support** based on usage, demand, and security, giving consumers reasonable migration windows.

For sweeping changes, occasionally publishing a new artifact ID instead of bumping the major version on existing coordinates allows two APIs to coexist on one classpath or separates divergent boundaries. Do so deliberately: spawning excessive artifact IDs creates code duplication and lifecycle complexity.

## 21. Rollback Is More Than Downgrading a Library Version

Suppose Payment deploys library v2, then hits a production bug. Reverting to Payment's previous image restores runtime code to lib v1. Yet the following changes do not automatically reverse:

- Forward-only database schema migrations.
- Events already emitted in a new broker format.
- Removed configs or renamed keys.
- Caches/data written in a new format.
- External providers having processed commands under updated idempotency rules.

Assess every upgrade across these surfaces:

| Surface | Rollback Question |
|---|---|
| Code/JAR | Can the old image still run on the current runtime? |
| Configuration | Are legacy configs still valid or already retired? |
| Database | Does the new schema let legacy code read/write during the rollback window? |
| Messaging | Can old consumers decode new events or queued topic messages? |
| External side effects | Are there irreversible states like payment charges? |
| Observability | Can we identify active versions and dependencies to guide rollback? |

An expand-contract migration should keep both old and new code operable during transition until the rollback window closes. Once legacy contracts are intentionally retired, rolling back too far is unsafe.

## 22. Library Ownership and Governance

A library cannot uphold compatibility promises without an owner. Establish who approves public APIs, reviews breaking changes, operates the artifact repository, and triages security incidents.

Maintain a registry entry:

| Field | Example |
|---|---|
| Artifact | com.example.platform:observability-core |
| Owner | Platform Observability Team |
| Supported versions | 1.x and 2.x per support policy |
| Public API | Declared packages and extension points |
| Supported runtimes | Tested Java/Spring/adapter matrix |
| Consumers | Order, Payment, Notification, Batch |
| Release policy | SemVer + immutable artifacts |
| Breaking change policy | Major release + migration guide + deprecation window |
| Security policy | CVE triage, backports where viable, remediation SLA |
| Documentation | Changelog, upgrade guide, compatibility matrix |

Knowing who consumes the library does not mean library owners dictate consumer deploy schedules. That inventory enables targeted breaking/security notifications, impact analysis, and practical migration paths.

### Choosing a Dependency Governance Model

Establish organization-wide guardrails: prohibit critically vulnerable versions, require SBOMs, forbid snapshots in production, and stay within supported runtimes. These guardrails protect quality and security; they differ entirely from forcing every service onto the **exact same latest version** regardless of compatibility or risk.

## 23. Technical Pre-Publish Checklist for a Library

Before tagging or publishing a release:

1. **Public API:** Which public classes/methods/constructors changed? Were any removed or signatures altered?
2. **Binary:** Can consumers compiled against the previous version run with the dropped-in JAR?
3. **Behavior:** Did retries, timeouts, exceptions, serialization, caching, logging, or metrics shift?
4. **Config:** Do legacy properties still work? Are defaults preserved or opt-in?
5. **Transitive dependencies:** Did framework/SDK bumps alter consumer classpaths?
6. **Runtime:** Are minimum Java/OS/container/framework requirements clearly documented?
7. **Tests:** Have unit, API compatibility, consumer fixtures, integration, and security checks run?
8. **Version:** Does the new SemVer reflect real compatibility commitments?
9. **Artifact:** Is it published immutably with checksums/provenance and full traceability?
10. **Documentation:** Are changelog, compatibility matrix, and migration guide available if needed?
11. **Rollback:** Can consumers revert to the prior version if issues emerge during transition?
12. **Support:** How long does the previous version remain supported, and by whom?
13. **Security:** If patching a vulnerability, is there a fix path for widely deployed legacy branches?
14. **Communication:** Are consumers informed of changes they genuinely need to know?

This checklist targets **safe releasability**, not forcing every consumer to upgrade prior to publication.

## 24. Design Exercises

### Exercise A — Decoupling a Coupled Library

Given a `common-core` module containing a logger, retry interceptor, `OrderEntity`, `PaymentEntity`, and a class checking "can this order be paid?", both Order and Payment depend on `common-core`.

Propose sensible artifact boundaries. Identify what belongs inside owning services vs. reusable libraries. Explain how proper decomposition reduces forced upgrades across unrelated services.

### Exercise B — Version Classification

A proposed release includes three changes: adding a new API, raising default `maxAttempts` from 2 to 5, and requiring Java 21 instead of Java 17. Identify impacted compatibility surfaces, opt-in vs. major release options, and required pre-publish tests.

### Exercise C — Gradle and Version Independence

Order uses observability-core 1.4.2; Payment uses 1.6.0; Notification uses 1.3.9. Explain how all three versions coexist across the system via separate classpaths. Within one service, identify when observability-http requires a matching core version and explain the role of BOMs/platforms/locking.

### Exercise D — Migration Without Coordinated Deployment

Producer Payment wants to rename event field `userId` to `accountId`. Three consumers upgrade on different schedules. Draft an expand-migrate-contract plan covering producer V2/consumer V1 tests, consumer V2/producer V1 tests, and conditions permitting removal of the old field.

### Exercise E — Security Patch for a Legacy Branch

An authentication utility v1 is used by 40 services; only 5 have upgraded to v2. A flaw affects shared logic and can be patched backward-compatibly on v1. Design a backport plan, risk-based rollout, live image verification, and post-patch support window without forcing 45 services onto v2 simultaneously.

### Exercise F — Mixed-Version Rollback Testing

Payment upgrades from SDK 1.x to 2.x while still interacting with older Order versions. Write a test checklist covering HTTP APIs, event schemas, databases, and external payment side effects. Identify which changes render a simple Docker image downgrade insufficient.

## 25. Key Conclusions to Remember

- **A library version is not a system-wide version.** Microservices can select independent dependency versions and deploy separately when runtime contracts stay compatible.
- **SemVer is a promise about public APIs, not automatic proof of compatibility.** Evaluate source, binary, behavior, config, schema, and platform layers.
- **Shared libraries should be small, owned, and domain-agnostic.** Avoid shared entities/DB models or mega-starters forcing synchronized changes.
- **Immutable artifacts and pinned dependencies** give every service traceable, rollback-capable builds.
- **Additive changes, deprecation windows, and expand-contract** let old and new versions coexist during transitions.
- **BOMs/Gradle platforms align dependencies inside a single build**; there is rarely a technical reason to force independent service runtimes to upgrade on the same day.
- **Consumer compatibility tests and mixed-version integration tests** prove deployment independence far better than "backward compatible" changelog claims.
- **Security fixes and end-of-support windows may impose hard deadlines**, yet never turn routine library updates into mandatory coordinated deployments.

Sound version design lets teams release updated libraries frequently, lets individual services adopt them once compatibility evidence is solid, and keeps the overall system stable while multiple versions coexist.
