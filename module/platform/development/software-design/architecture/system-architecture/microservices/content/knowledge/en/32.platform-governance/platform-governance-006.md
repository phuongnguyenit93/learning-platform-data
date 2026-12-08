# Shared Libraries and the Risk of Version Coupling

> **Topic:** Software Design Architecture → System Architecture → Microservices → Platform and Governance.  
> **Objective:** Recognize the benefits and risks of shared libraries in microservices systems—especially **build-time, dependency, and release coupling**; design ways to share common capabilities while preserving domain ownership, independent deployability, backward compatibility, supply-chain security, and version governance.

## 1. The Problem: Code Sharing Speeds Up Early Work but Causes Lockstep Releases

An organization runs 25 Java/Spring Boot microservices: Order, Payment, Inventory, Catalog, Shipping, Notification, and supporting services. To avoid code duplication, the platform team builds a **company-common** library containing:

- HTTP client, timeouts, retries, and tracing.
- Authentication/authorization helpers.
- Java classes for Order, Payment, Inventory, and inter-service DTOs.
- Exception handling and error response structures.
- Database entities, JPA repositories, and convenience migrations.
- Feature flag client, JSON configuration, logging, and validation.
- Dependency versions bundled into a single BOM.

Initially, every team just imports one JAR and moves fast. A few months later:

1. Payment needs to fix a serialization bug and upgrades to **company-common v4.2**.
2. The new release changes a public method and upgrades Jackson and Spring Security.
3. Order needs to upgrade for a security patch, yet v4.2 drags in JPA model changes incompatible with Order.
4. Inventory still runs an older framework runtime; the new shared JAR fails to load certain classes.
5. CI requires all 25 services to move to the same version before a change can ship.
6. A new Payment feature is blocked because unrelated services haven't finished upgrading.

The system still has 25 deployments, yet **independent releasability is gone**. This is a form of **distributed monolith caused by source and dependency coupling**.

**Core takeaway:** code reuse is a worthy goal, but in microservices you must not trade independent development and deployment for a single shared JAR packed with domain knowledge.

## 2. What Is a Shared Library and What Gets Shared?

A **shared library** is a code artifact consumed by multiple programs, such as a Maven JAR, npm package, or Python package. In Java, a service declares a dependency using coordinates—**groupId, artifactId, version**; the build tool fetches the specific release and places it on the classpath/module path per configuration.

Types of sharing:

| Category | Examples | Suitable to share? | Primary risks |
| --- | --- | --- | --- |
| **Pure utilities** | Date/time helpers, encoding, domain-free format checks | Usually yes | Breaking API/behavior changes |
| **Cross-cutting infrastructure** | Logging, tracing, metrics, HTTP policies | Usually yes, if modular | Pulling in frameworks/transitive dependencies |
| **Client SDKs** | `InventoryClient`, `PaymentClient` | Conditionally | Coupling to provider protocols/versions |
| **Contracts/schemas** | OpenAPI, Protobuf, Avro, JSON Schema | Yes, if versioned | Breaking schemas and generated-code churn |
| **Domain entities** | `OrderEntity`, `PaymentStatus`, `InventoryRecord` | Usually avoid sharing across bounded contexts | Shared domain ownership and lockstep releases |
| **Database repositories** | Shared JPA Repositories or shared migrations | Avoid across services | Schema/storage coupling, broken data ownership |
| **Security policies** | Tenant authorization rules or domain permissions | Avoid forcing one blanket policy | Wide blast radius on security changes |
| **Framework starters** | Auto-config for telemetry, HTTP clients | Helpful if opt-in and pinnable | Hidden configuration, version collisions |
| **Build conventions** | Compiler settings, test plugins, code quality | Share at tool/version level | Forcing fleet-wide simultaneous upgrades |
| **Infrastructure charts/templates** | Base Helm charts, deployment policies | Yes, if separately versioned | Configuration rollout lockstep |

Not all sharing is bad. The real question is: **are we sharing a stable technical capability, or sharing business decisions, lifecycles, and internal technologies of a specific service?**

## 3. Dimensions of Coupling to Distinguish

In microservices, coupling extends far beyond HTTP calls.

1. **Compile-time coupling:** a service depends on public APIs and types defined by the library.
2. **Binary coupling:** JVM bytecode expects exact methods, classes, or ABIs at runtime.
3. **Transitive dependency coupling:** a library pulls extra dependencies and versions onto the classpath.
4. **Framework coupling:** reliance on Spring, Jakarta, or Hibernate configs, annotations, or lifecycles.
5. **Domain/semantic coupling:** sharing a business concept whose meaning diverges across bounded contexts.
6. **Release coupling:** a library change forces multiple services to build, test, or deploy together.
7. **Operational coupling:** bad library defaults for timeouts, retries, or tracing affect the entire system.
8. **Organizational coupling:** the team editing the library needs sign-off from many other teams.
9. **Security coupling:** a CVE or secret-handling flaw impacts every consumer of the JAR.
10. **Data coupling:** multiple services import the same entities/repositories and operate on shared schemas.

**Splitting a monolith into separate repositories and containers does not erase coupling.** If every team must release together whenever a shared type changes, deployment boundaries are not truly independent.

## 4. What Is Version Coupling?

**Version coupling** occurs when a service cannot choose its own dependency upgrade pace, or when changing one package forces multiple services to advance in lockstep along a fixed version sequence.

Example:

~~~text
Order 1.7 ----\
Payment 3.2 ---+--> company-common 4.2
Inventory 2.1 /
~~~

If version 4.2 bundles logging, auth, domain DTOs, and persistence, Order cannot upgrade logging without dragging in Payment API and JPA changes.

A more modular design:

~~~text
Order --> company-observability 2.x
      --> company-http-client 3.x
      --> order-domain (internal)

Payment --> company-observability 2.x
        --> company-security-base 4.x
        --> payment-domain (internal)

Inventory --> company-http-client 2.x
          --> company-observability 2.x
          --> inventory-domain (internal)
~~~

Here each module owns its own version/lifecycle and domain code remains internal. Still, **many small artifacts do not guarantee loose coupling** if they always release under one central version, cross-depend heavily, or must upgrade together.

### 4.1. Lockstep Warning Signs

Symptoms:

- Service A upgrades a library but has to wait for Service B to merge a PR.
- A Parent POM forces every production module onto identical versions of everything.
- A bug in a logging package forces all services to migrate schemas in the same release.
- A library exposes a shared enum, and adding a value requires deploying all consumers simultaneously.
- A team breaks a public API without a migration guide or compatibility window.
- A service's CI is green, yet its release is blocked because an unrelated service hasn't deployed.
- Upgrading a shared library forces a Java/Spring runtime bump that app teams aren't ready for.

These signal a need to revisit **granularity, ownership, API boundaries, and release governance**.

## 5. Genuine Benefits of Shared Libraries

Do not overreact by banning code sharing. Well-designed libraries:

- Cut duplication of stable technical logic.
- Standardize telemetry, context propagation, and baseline error handling.
- Deliver security patches across services through explicit dependency paths.
- Provide client APIs with reliable timeout and serialization conventions.
- Reduce bugs from teams re-implementing cryptography or protocol details.
- Speed up onboarding and discoverability.
- Offer cleaner APIs over complex platform primitives.

However, those benefits last only when the library maintains **clear contracts, minimal dependencies, compatibility, documentation, tests, and an independent lifecycle**.

Rule of thumb: **share what is stable and widely repeated; keep domain-driven business logic inside the owning service.**

## 6. DDD: Bounded Contexts and the Risk of Shared Domain Models

Order, Payment, and Inventory all use the word "status", yet model it differently:

- Order has **CREATED, CONFIRMED, CANCELLED**.
- Payment has **PENDING, AUTHORIZED, CAPTURED, REFUNDED**.
- Inventory has **AVAILABLE, RESERVED, SHIPPED**.

Putting all of these enums into a **common-domain** package couples every team to how other teams' models evolve. A service may be forced to update because of an enum value it never touches.

### 6.1. Shared Kernel Is Not the Default

In Domain-Driven Design, a **Shared Kernel** is a relationship where two bounded contexts intentionally share a slice of a model, backed by tight governance and coordination. It works when the shared slice is small, stable, and both teams accept joint ownership.

Do not slap the label "Shared Kernel" onto a giant domain library holding every entity/DTO and call it a microservices architecture.

### 6.2. Keep Domain Models Internal

Each service owns its:

- Entities, aggregates, repositories.
- Business validation and state machines.
- Database schemas/migrations.
- State semantics and invariants.
- Domain authorization decisions.

What crosses a service boundary is a **public contract**, not an internal object model.

For instance, Order may receive this response:

~~~json
{
  "paymentId": "PAY-123",
  "status": "CAPTURED",
  "amountMinor": 150000,
  "currency": "VND"
}
~~~

Order uses this payload to advance its order saga, without importing `PaymentJpaEntity`, repositories, or Payment's internal domain aggregates.

## 7. Sharing API Contracts vs. Sharing Implementation Classes

A common mistake: because two services talk JSON, both import the exact same Java class for serialization/deserialization. This feels simple initially, yet creates build-time coupling to provider internals.

### 7.1. Never Share Internal Entities

Unsuitable example:

~~~java
// Inside JAR common-domain
@Entity
public class PaymentEntity {
    @Id
    private UUID id;
    private BigDecimal amount;
    private String internalRiskFlag;
    private PaymentStatus status;
}
~~~

If both Order and Payment import this class, a database or ORM tweak in Payment forces Order to bump dependencies even when the HTTP contract didn't change.

Moreover, **a JPA entity is not a public DTO**; persistence annotations, lazy relations, and internal fields can inadvertently leak across the wire.

### 7.2. Use Local Boundary DTOs

Inside Order:

~~~java
public record PaymentReceipt(
    String paymentId,
    String status,
    long amountMinor,
    String currency
) {}

public interface PaymentGateway {
    PaymentReceipt capture(
        String orderId,
        long amountMinor,
        String currency,
        String idempotencyKey
    );
}
~~~

This is Order's port. The outbound adapter maps HTTP/gRPC data from Payment into the model Order expects.

When Payment adds an optional `riskScore` field to its response, Order usually needs no code changes as long as the contract and deserializer ignore unknown fields.

### 7.3. Anti-Corruption Layer

An **Anti-Corruption Layer (ACL)** translates across boundaries:

~~~text
Payment public contract
        |
        v
Payment API adapter (Order)
        |
        v
Order domain concept
~~~

An ACL prevents Payment's domain terms and state machines from leaking into Order. That mapping adds slight duplication in exchange for independent evolution; not every two similar lines of code belong in a shared library.

## 8. Contracts/Schemas as the Source of Truth, Not Shared Runtime Internals

Better options for inter-service communication:

- **REST:** OpenAPI describing endpoints, headers, request/response schemas, and errors.
- **gRPC:** Protobuf schemas for services/methods and messages.
- **Events:** Avro/Protobuf/JSON Schema plus versioning policies.
- **GraphQL:** schemas/operations and compatibility rules.
- **Consumer-driven contracts:** Pact or equivalent tools testing real interactions.

Generated clients can be published separately. Still, **client generators have versions** and generated code carries dependencies; do not assume codegen eliminates all coupling.

### 8.1. Example of a Safe Change

Payment adds an optional field:

~~~json
{
  "paymentId": "PAY-123",
  "status": "CAPTURED",
  "amountMinor": 150000,
  "currency": "VND",
  "riskReviewRequired": false
}
~~~

If Order only reads the first four fields, the new response remains compatible with old Order binaries when parsers ignore unknown fields. Test actual runtime behavior rather than assuming "adding a field is always safe".

### 8.2. Example of an Incompatible Change

Payment changes:

~~~text
Old: amountMinor (long)
New: amount (string, major unit)
~~~

Order will misread monetary amounts or fail deserialization. This is an API/semantic breaking change even if both teams upgrade to the same Java library. The standard fix is **expand–migrate–contract**: add the new field, keep supporting the old one, migrate consumers, then deprecate and remove.

## 9. Distinguishing Source, Binary, and Behavioral Compatibility

**Source compatibility:** whether consumer code compiles against the upgraded library.

**Binary compatibility:** whether bytecode compiled against the old version links and runs against the new version.

**Behavioral/semantic compatibility:** whether the program preserves the behavior consumers rely upon.

Example:

~~~java
// V1
public interface MoneyFormatter {
    String format(long minorUnits, String currency);
}

// V2 - replaces old method with a different signature
public interface MoneyFormatter {
    String format(BigDecimal majorUnits, Currency currency);
}
~~~

Old consumers fail to compile if rebuilt against V2. If a service runs an old binary with V2 on the classpath, it throws `NoSuchMethodError` when invoking the missing method.

Another change keeps the signature identical while changing behavior:

~~~java
public long toMinorUnits(BigDecimal value) {
    // V1 assumed multiplying by 100;
    // V2 suddenly infers scale from an unpassed currency.
    ...
}
~~~

Code compiles and links cleanly yet breaks business logic for JPY/VND or rounding rules. Compatibility must be evaluated on **both API and semantics**.

## 10. Common JVM Errors from Incompatible Dependencies

| Symptom | Likely cause | Investigation path |
| --- | --- | --- |
| **NoSuchMethodError** | Runtime class differs from binary consumer compiled against | Check dependency tree, JAR versions, API diff |
| **NoClassDefFoundError** | Class missing or failed to load at runtime | Packaging, scope, classloader, transitive dependency |
| **ClassNotFoundException** | Runtime lookup cannot locate class | Dependency inclusion, reflection/classpath |
| **IncompatibleClassChangeError** | Incompatible binary API modification | API diff, JAR signatures, compile/runtime versions |
| **UnsupportedClassVersionError** | Bytecode compiled for newer Java than runtime JVM | Java toolchain, target/release flags, runtime image |
| **NoSuchFieldError** | Binary field no longer matches | Mixed versions and API changes |
| **LinkageError** | Incompatible class loading/linking | JAR conflicts, shaded classes, classloaders |
| **Serialization errors** | Changed DTO/schema or Jackson settings | JSON contracts, naming, nullability, enums |
| **Unexpected method behavior** | Semantics changed while signature stayed the same | Behavioral tests and migration notes |

When an error appears only in production, do not blindly add random JARs. Compare the **resolved dependency graph** between the build and the deployed artifact.

## 11. Transitive Dependencies: Swapping a Library Can Alter the Entire Graph

Suppose:

~~~text
order-service
  -> company-http-client:3.1
       -> httpcomponents-core:5.x
       -> jackson-databind:2.x
  -> spring-boot-starter-web
       -> jackson-databind:2.y
~~~

Depending on Maven dependency mediation/`dependencyManagement`, the resolved Jackson version may not match what the library author expected. A dependency bump can alter the classpath without touching a single line of Order source code.

Risks:

- Version conflicts with Spring Boot managed dependencies.
- Unnoticed transitive vulnerabilities.
- A library pulling a second logging provider, causing duplicate bindings.
- A starter unexpectedly triggering auto-configuration.
- Divergent licenses or artifact repository policies.
- Shifting dependency graphs while app source code stays untouched.

### 11.1. Inspecting the Maven Dependency Tree

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core
mvn help:effective-pom
~~~

These commands are examples: run them in the actual module with project-supported Maven/plugin versions. Verify real packaging and dependency scopes. Inspecting the resolved tree from the actual release build matters more than reading POMs manually.

### 11.2. Do Not Expose Every Dependency as `api`

In Java libraries, separate API surface from implementation details. An HTTP client library should not return vendor-specific transport classes publicly if consumers do not need them.

Keeping dependency trees small minimizes conflicts and preserves freedom to swap implementations; bundling huge dependency trees for "convenience" carries long-term cost.

## 12. Maven: Every Service Must Pin Its Chosen Versions

Example of Order Service explicitly declaring a dependency:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>company-observability</artifactId>
    <version>2.4.1</version>
  </dependency>
</dependencies>
~~~

The service chooses when to move from 2.4.1 to 2.4.2 after testing and canarying. Never overwrite a previously published artifact at the same version.

### 12.1. Maven BOMs

A **Bill of Materials (BOM)** coordinates versions across related dependencies:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>3.2.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Then the service picks only the modules it needs:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>company-observability</artifactId>
  </dependency>
</dependencies>
~~~

**A BOM manages versions; it does not add dependencies**, nor does it prove runtime compatibility. Check reconciliation order with the Spring Boot BOM and parent POMs via effective POM and dependency trees.

A BOM works well when a **set of modules shares a compatibility policy**, but must never be used to force all services onto lockstep upgrades.

### 12.2. Immutable Artifacts

Never overwrite `company-common:4.2.0` with new bytes so two builds at the same version fetch different JARs. Use immutable repositories, checksums, provenance, and fresh version numbers.

If 4.2.0 needs a fix, release 4.2.1 (or another new version) and upgrade consumers via pipelines. Reproducible builds and artifact retention are vital during incident investigations.

## 13. Gradle and Version Catalogs

Gradle version catalogs offer dependency aliases and centralized version conventions:

~~~toml
[versions]
observability = "2.4.1"
httpClient = "3.1.0"

[libraries]
company-observability = {
  module = "com.example.platform:company-observability",
  version.ref = "observability"
}
company-http-client = {
  module = "com.example.platform:company-http-client",
  version.ref = "httpClient"
}
~~~

This TOML snippet illustrates structure. A version catalog organizes declared build versions, yet **does not guarantee a single version across the entire dependency graph** and does not replace compatibility testing.

If all 25 services import one mandatory shared catalog version and only bump together, the catalog becomes a coupling vector. Prefer a **recommended baseline** policy letting each service pin and upgrade on its own schedule.

## 14. What Semantic Versioning Helps With, and Where It Stops

In **SemVer**, `MAJOR.MINOR.PATCH` conventionally signals:

- **MAJOR:** incompatible public API changes.
- **MINOR:** backward-compatible API additions.
- **PATCH:** backward-compatible bug fixes.

This is a **maintainer commitment** regarding the defined public API, not an automated proof of safety.

A patch can alter behavior if it fixes a bug a consumer accidentally relied on; a minor release adding an enum constant can break exhaustive `switch` statements or strict serializers in consumers.

Define:

1. Which packages/classes constitute the public API.
2. Which behaviors are guaranteed.
3. How binary/source compatibility is tested.
4. Deprecation windows and migration paths.
5. Minimum supported runtime/framework/Java versions.
6. Which default configurations are part of the compatibility surface.
7. Which versions are end-of-life.

Pre-1.0 libraries need an explicit policy if APIs churn frequently. Never rely on version numbers alone to greenlight a deploy.

## 15. Breaking Compatibility via Framework Upgrades

A real-world situation in the Java ecosystem is migrating from `javax.*` libraries to `jakarta.*` APIs in newer framework generations. Namespace changes impact source code, annotations, reflection, serializers, validation, and dependency trees.

Common risks:

- Library compiled for Java 21 while services run Java 17.
- Library targeting an incompatible Spring/Spring Security major version.
- Auto-configuration compatible only with newer Spring Boot versions.
- Jackson module updates changing record/enum/date serialization.
- Hibernate/JPA upgrades altering lazy loading or persistence behavior.
- A starter pulling unexpected servlet or reactive dependencies.

Never let a small library like `company-error-model` force dozens of services onto a major runtime upgrade when its core logic doesn't need the new framework. Separate a **pure core** from framework-specific adapters.

Example:

~~~text
company-error-core           (Java, no Spring dependency)
company-error-spring-boot-3  (Boot 3 adapter)
company-error-spring-boot-4  (separate adapter if supported)
~~~

Version/module names are illustrative. Release adapters only when compatibility-tested against the actual target runtime.

## 16. Designing Small, High-Cohesion Libraries

A good package has a **single cohesive reason to change**. Examples:

- **company-observability:** trace context, metric conventions, log correlation.
- **company-http-client:** timeout/retry helpers with configurable policies.
- **company-security-base:** shared authentication/token parsing components.
- **company-event-envelope:** minimal event envelope schema if truly shared.
- **company-build-conventions:** compiler/lint/test plugins separated from runtime JARs.

A poorly designed package often looks like:

~~~text
common.jar
  AuthUtils
  OrderEntity
  PaymentRequest
  EmailTemplate
  InventoryRepository
  JPAConfig
  KafkaConfig
  RedisConfig
  FeatureFlagClient
  GlobalExceptionHandler
  JwtVerifier
  PriceCalculator
  UserAuthorizationRules
~~~

Whenever any one of those pieces changes, every consumer is pressured to bump the same artifact. Oversized libraries also blur ownership boundaries and bloat transitive dependency graphs.

**Splitting modules has overhead**—release automation, versioning—so don't create one JAR per method. Aim for **cohesive clusters sharing a natural lifecycle and dependency footprint**.

## 17. Minimal API Surface: Expose Only What Is Needed

A library should:

- Export as few public classes/types as possible.
- Prevent consumers from depending on `internal` packages.
- Avoid leaking vendor-specific classes in public return types unnecessarily.
- Avoid static global state and hidden configuration.
- Use stable interfaces/abstractions at boundaries.
- Maintain behavioral contracts, compatibility tests, and documentation.
- Let consumers configure timeouts, policies, and retries within safe bounds.
- Never open database connections, network calls, or secrets inside class initializers.
- Keep dependency trees small, with documented exclusions.

Java offers package-private visibility, the Java Platform Module System (JPMS), or tooling-enforced API rules. Naming a package `internal` is merely a convention if classes remain `public` and the compiler lets anyone import them; use API compatibility checkers or architecture tests to enforce it.

### 17.1. Example Pure Utility Library

~~~java
public final class CorrelationIds {
    private CorrelationIds() {}

    public static boolean isValid(String id) {
        return id != null
            && id.length() >= 8
            && id.length() <= 128
            && id.chars().allMatch(ch ->
                Character.isLetterOrDigit(ch) || ch == '-' || ch == '_');
    }
}
~~~

This snippet illustrates a pure technical utility and input validation; it does not cover full trace-context security. For standard trace IDs, use an established SDK/specification rather than inventing inconsistent custom formats across services.

## 18. Shared Security Libraries: Share Infrastructure, Not Every Permission

Teams frequently want to share JWT validation, OAuth/OIDC resource-server setup, authentication filters, and audit context.

What can be standardized:

- Signature, issuer, audience, and expiry verification using reputable libraries.
- Mapping identity context onto requests.
- TLS/mTLS configuration and secure defaults.
- Secret protection, correlation, and structured audit logging.
- Protocol-level error formatting.

Yet **domain authorization** belongs to the business-owning service:

- Order decides who can view/modify an order.
- Payment verifies merchant/transaction ownership.
- Inventory verifies warehouse and tenant permissions.

Never build a `GlobalAuthorizationHelper.canAccessAnyResource()` assuming every service shares identical rules.

If a shared-security library gets a CVE, its blast radius can span the organization. Maintain a consumer inventory, SBOMs, patch releases, migration paths, and risk-prioritized rollouts. Never push updates to all of production simultaneously just because a new JAR landed in Maven.

## 19. Default Behavior in a Shared Library Is an Implicit API

Changes that leave method signatures untouched can still break production:

- An HTTP client starts retrying `POST` three times by default.
- Default timeout jumps from 500 ms to 30 seconds, tying up threads.
- A circuit breaker changes thresholds and trips fleet-wide.
- A JSON mapper flips unknown-enum handling from tolerant to fail.
- A logger accidentally prints the `Authorization` header.
- Trace instrumentation spikes metric cardinality or leaks PII.
- A date parser changes its default timezone.
- A money formatter changes rounding behavior.

This is **behavioral coupling**. Library contracts must document key defaults and provide **opt-in/opt-out** controls.

Example:

~~~java
public record HttpCallPolicy(
    Duration connectTimeout,
    Duration responseTimeout,
    int maxAttempts
) {
    public HttpCallPolicy {
        if (connectTimeout.isNegative() || connectTimeout.isZero()) {
            throw new IllegalArgumentException("connectTimeout");
        }
        if (responseTimeout.isNegative() || responseTimeout.isZero()) {
            throw new IllegalArgumentException("responseTimeout");
        }
        if (maxAttempts < 1 || maxAttempts > 3) {
            throw new IllegalArgumentException("maxAttempts");
        }
    }
}
~~~

`HttpCallPolicy` is an illustrative type. A production policy also covers retryable error classes, jitter, deadline propagation, idempotency, queue timeouts, and limits. The point of the example is making consequential choices explicit configuration instead of hidden defaults.

## 20. Client SDKs: Useful, Provided Consumer Autonomy Is Preserved

An SDK can help Order call Payment with consistent endpoints, token handling, serialization, and error mapping. Yet if the SDK embeds Payment's entire domain model or mandates the latest provider version, consumers become tightly coupled.

Sound design:

- SDK reflects only the **public contract**.
- Independently versioned.
- Supports documented server versions.
- Compatibility-tested against the provider.
- Small dependency footprint.
- Avoids requiring a Spring context just to make HTTP calls.
- Supports timeouts, cancellation, idempotency, and tracing.
- Never turns public DTOs into internal JPA entities.
- Includes changelogs and deprecation policies.

A service using an OpenAPI-generated client can still wrap it in a **local adapter** so generated classes don't leak throughout domain code.

### 20.1. Port–Adapter in Order

~~~java
// Order's internal port.
public interface PaymentPort {
    PaymentOutcome capture(OrderPaymentIntent intent);
}

// Adapter implementing the port using a version-pinned HTTP SDK.
public final class PaymentApiAdapter implements PaymentPort {
    private final PaymentSdkClient client;

    public PaymentApiAdapter(PaymentSdkClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome capture(OrderPaymentIntent intent) {
        PaymentApiResponse response = client.capture(
            intent.orderId(),
            intent.amountMinor(),
            intent.currency(),
            intent.idempotencyKey()
        );
        return PaymentOutcomeMapper.fromResponse(response);
    }
}
~~~

`PaymentSdkClient`, `OrderPaymentIntent`, `PaymentApiResponse`, `PaymentOutcome`, and `PaymentOutcomeMapper` are illustrative abstractions. The domain service interacts solely with its own `PaymentPort`/`PaymentOutcome`; if the SDK format changes, only the adapter updates rather than scattering changes across the codebase.

## 21. Compatibility Matrix Between Libraries and Services

Knowing a library's latest version passes its own unit tests is not enough. You must know whether running services are compatible.

Example:

| Service | Java | Framework | company-http-client | company-observability |
| --- | --- | --- | --- | --- |
| Order v12 | 17 | Boot 3.x | 2.8 | 2.4 |
| Payment v9 | 21 | Boot 3.x | 3.1 | 2.4 |
| Inventory v7 | 17 | Boot 3.x | 2.8 | 2.3 |
| Notification v4 | 21 | Custom framework adapter | 3.0 | 2.4 |

**Hypothetical example** showing services upgrading at different cadences. There is no need to force every service onto one version simultaneously while older versions within the support window remain secure.

A library can publish its support commitments:

~~~text
company-http-client 3.x:
  Java minimum: 17
  Tested with: Spring Boot 3.x adapters
  Public API compatibility: per SemVer policy
  Server protocol: Payment API v1/v2 per contract tests
  Runtime dependency constraints: documented in BOM/POM
~~~

This is a documentation template, not a claim about any existing product. Support matrices must come from real CI runs and tested conditions, never "all versions supported" without proof.

## 22. Safe Dependency Upgrade Workflow

Upgrading a library should follow these steps:

1. **Read release notes and API diffs:** any breaking source, binary, or behavioral changes?
2. **Inspect the dependency tree:** version conflicts, exclusions, scopes, platform BOM.
3. **Assess security impact:** CVEs, licenses, secret handling, cryptography changes.
4. **Upgrade on the service's branch** rather than bumping every service at once.
5. **Compile + unit tests:** catch source errors and behavioral regressions.
6. **Component/integration tests:** boot Spring context, DB, serialization, HTTP clients.
7. **Contract tests:** verify consumed and provided APIs.
8. **Performance/resilience tests:** when the library touches timeouts, retries, threads, caches, or tracing.
9. **Build an immutable artifact:** record dependency graph, checksum, and version.
10. **Canary or progressive rollout:** watch errors per service and version.
11. **Update dependency inventory:** track which version each service runs.
12. **Rollback/roll-forward:** keep a recovery path if new behavior misbehaves.

Do not mass-merge Dependabot PRs across 25 services assuming a green compile means safety. Conversely, when a critical actively exploited vulnerability hits, policy must prioritize patch timelines and blast-radius reduction rather than letting "independent deployment" justify indefinite delays.

## 23. How to Release Internal Libraries

A library needs its own release pipeline:

~~~text
Source commit
  -> Unit tests + API/ABI compatibility tests
  -> Dependency/security/license checks
  -> Build artifact + checksum/provenance
  -> Publish candidate/prerelease if needed
  -> Compatibility tests against sample consumers
  -> Publish immutable version
  -> Changelog + migration guide
  -> Dependency update PRs to consumers
  -> Monitor adoption / end-of-support
~~~

When changing risky default behaviors, test against representative consumers before recommending org-wide upgrades. Never let a library pipeline auto-deploy every service bypassing per-service release controls.

### 23.1. Artifact Version Policy

- Use immutable versions.
- Provide changelogs covering API and behavioral changes.
- Publish minimum Java/framework compatibility.
- Avoid **SNAPSHOT** artifacts in production releases when reproducibility is required.
- Define policies for prerelease vs. stable channels.
- Retain older artifact versions long enough to support rollbacks.
- Use internal registries with access controls, auditing, and checksums.

### 23.2. Ownership

Every library needs designated owners and maintainers. Dumping a "common" library with nobody accountable for security, API lifecycles, or support quickly accumulates technical debt.

## 24. API/ABI Compatibility Testing

Java libraries can employ:

- Unit tests for behavioral contracts.
- API diff tooling such as **japicmp** or **Revapi**.
- Consumer fixture tests compiled against the new version.
- Contract tests if the library wraps a network SDK.
- Integration tests across declared supported JVM/framework versions.
- Serialization compatibility tests.
- Load/regression tests for performance-sensitive libraries.

API diff tools catch removed methods or altered signatures. They cannot verify behavioral correctness—for example, an **identical method signature** with a changed default timeout or rounding bug still requires behavioral tests.

### 24.1. Compatibility Example

If V1 provides:

~~~java
public final class ResultParser {
    public PaymentResult parse(String payload) {
        // ...
        return null;
    }
}
~~~

And V2 wants `parse` to accept a byte array, keep the old API and add an overload during the support window where possible:

~~~java
public final class ResultParser {
    @Deprecated(since = "2.0", forRemoval = false)
    public PaymentResult parse(String payload) {
        return parse(payload.getBytes(StandardCharsets.UTF_8));
    }

    public PaymentResult parse(byte[] payload) {
        // Real implementation must validate and parse safely.
        return null;
    }
}
~~~

**This is an illustrative skeleton**, not a usable parser: returning `null` is not production code. It illustrates expanding an API before retiring the legacy signature. Real libraries need explicit contracts, tests, and error behavior.

## 25. Avoiding Simultaneous Major Upgrades

If a monolithic library bundles security, JSON, logging, client SDKs, and domain models, every major bump pressures the entire fleet. Ways to mitigate:

1. Split libraries into high-cohesion modules.
2. Keep public APIs minimal to reduce breaking changes.
3. Offer compatibility adapters across framework generations.
4. Enforce time-bound deprecation windows.
5. Provide automated migrations/codemods for repetitive updates.
6. Support dual-compatible APIs during transitions where sensible.
7. Never couple database migrations to utility version bumps.
8. Pin dependencies and upgrade services via individual PRs.
9. Maintain 1–2 major versions in parallel when capacity allows.
10. Track adoption to retire old versions on evidence, not guesswork.

**Independent deployment does not mean ignoring compatibility.** It means each service chooses when to upgrade within a designed compatibility window.

## 26. Strategy: Expand–Migrate–Contract for Shared APIs

Suppose `company-money` V1 exposes:

~~~java
public static long toMinorUnits(BigDecimal majorValue);
~~~

The team discovers missing currency awareness prevents handling all currencies accurately.

Never silently change the signature in-place or mutate the behavior of the existing method unannounced.

A clean path:

1. **Expand:** release V2 adding the currency-aware API while preserving the old method with documented behavior.
2. **Migrate:** consumers upgrade and move to the new API with currency-specific test cases.
3. **Measure:** track unmigrated consumers and publish migration guides.
4. **Contract:** remove the legacy API only in the next major release after the support window closes.

Example new API:

~~~java
public interface MoneyScale {
    long toMinorUnits(BigDecimal major, Currency currency);
}
~~~

Implementations must define rounding, scale, overflow, and zero-decimal currencies rather than multiplying blindly by 100. If a library holds critical financial domain logic, assign a business owner and deep tests—or keep monetary calculations inside Payment rather than over-sharing.

## 27. Consumer-Driven Contracts When Using Shared SDKs

An SDK can compile cleanly even after the provider API has changed. Conversely, a provider may follow a new OpenAPI spec while older consumers remain unsupported.

When Order calls Payment:

- **Consumer tests:** Order verifies the requests it sends and responses it handles per the actual contract.
- **Provider verification:** Payment proves its implementation satisfies required consumer interactions.
- **Deployment compatibility:** check actual Order/Payment versions live in target environments.
- **SDK compatibility:** test the adapter against the pinned SDK version.

If a shared SDK is regenerated from a new schema, **do not force all consumers to upgrade immediately** if the provider can still support the older contract. Apply versioning and compatibility strategies at the network boundary.

Never replace contract testing with "both services share the same Java class so they must be compatible." Shared DTOs can match at compile time yet diverge on serializers, HTTP statuses, business semantics, or runtime versions.

## 28. Event Schemas and Shared Model Risks

In event-driven systems, services exchange events:

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "eventId": "9eea2673-bd7b-4d91-91f7-7a60e8b07f57",
  "orderId": "ORD-101",
  "occurredAt": "2026-11-12T02:00:00Z"
}
~~~

A JAR holding an entire `OrderEntity` is not an event schema. Event contracts are versioned public interfaces with explicit ownership and compatibility policies.

Benefits of a schema registry or versioned schema repo:

- Producers and consumers share exact boundary data definitions.
- Tooling-enforced backward/forward compatibility checks.
- Generated serializers use explicit types.
- Visibility into which consumers use which versions.

Limits:

- Schema compatibility does not prove semantic correctness.
- Consumers must still handle duplicate events, ordering, and idempotency.
- Newer events may land on older queues; rolled-back consumers must handle leftover payloads.
- A registry does not replace domain ownership.

## 29. Build-Time Coupling vs. Runtime Coupling

Even without importing a shared JAR, a service has runtime coupling over HTTP APIs, databases, or brokers. Conversely, importing a pure-function JAR introduces little runtime coupling.

Comparison:

| Scenario | Build-time coupling | Runtime coupling | Design decision |
| --- | --- | --- | --- |
| Common date utility | Yes | Negligible | Usually acceptable |
| `PaymentClient` SDK | Yes | Yes, via Payment API | Needs version/contract tests |
| Importing Payment JPA entity | High | Indirectly to schema | Avoid across bounded contexts |
| OpenAPI schema + codegen | At build time | Via API | Usually cleaner boundaries |
| Common logging adapter | Yes | Possibly via telemetry backend | Pin version and provide fallback |
| Shared database repository | High | High, via DB | Violates data ownership across services |
| Versioned event schema | Build or contract-level | Via broker | Manage schemas and consumer lag |

The goal is not zero coupling at all costs, but **choosing purposeful coupling insulated from unrelated changes with manageable upgrade costs**.

## 30. Organizational Dependency Governance

The platform should offer a **paved road**, not a single narrow lane where everyone waits on everyone else.

Reasonable governance includes:

- Recommended baseline versions for security/observability.
- Published list of currently supported versions.
- Automated upgrade assistance via pull requests.
- BOMs for modules whose versions genuinely need coordination.
- Compatibility matrix against Java/Spring versions.
- Per-service SBOMs and vulnerability scans.
- Deprecation and EOL policies.
- Explicit owner, contact, and response SLA per library.
- Clear exception processes with expiration dates and justifications.

A bad policy: "every service must adopt `company-common` latest on release day, tested or not." An equally bad policy: "every service uses whatever library version forever with zero vulnerability visibility."

**The balance:** let services release independently within verified security, supportability, and contract bounds.

## 31. Dependency Inventory, SBOMs, and Supply-Chain Risk

A flaw in a shared library can affect dozens of services, or a transitive dependency may harbor a CVE invisible in app source code.

Necessary practices:

1. Know which services run which library versions.
2. Capture the final resolved dependency graph of every build artifact.
3. Generate a **Software Bill of Materials (SBOM)** in a standard format.
4. Scan vulnerabilities and licenses, distinguishing direct vs. transitive.
5. Verify provenance, checksums, and signatures per process.
6. Harden registries and permissions to curb dependency confusion and artifact tampering.
7. Maintain coordinated patch release and multi-service upgrade workflows.
8. Prohibit mutable snapshot artifacts in production releases.
9. Track actual deployed runtime versions, not just POMs on `main`.
10. Retire critically flawed versions per policy rather than ignoring un-upgraded consumers.

25 services importing a vulnerable library are not patched merely by publishing a fixed JAR. **Each service must rebuild and deploy an artifact containing the update**, unless a specialized runtime update mechanism exists. Verify which versions actually run in production.

## 32. Maven Enforcer and Dependency Convergence

Plugins like Maven Enforcer catch undesirable build states, such as unsupported Java versions or conflicting dependency trees.

Conceptual configuration example:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-enforcer-plugin</artifactId>
  <version>3.5.0</version>
  <executions>
    <execution>
      <id>enforce-dependencies</id>
      <goals>
        <goal>enforce</goal>
      </goals>
      <configuration>
        <rules>
          <dependencyConvergence/>
          <requireJavaVersion>
            <version>[17,)</version>
          </requireJavaVersion>
        </rules>
      </configuration>
    </execution>
  </executions>
</plugin>
~~~

**This is an illustrative snippet**, not a complete POM file. `dependencyConvergence` may flag divergent graphs needing deliberate org decisions; resolve intentionally rather than sprinkling random exclusions. Pair with Maven Dependency Plugin, effective POMs, and integration tests.

Enforcer does not prove library logic correctness, replace API compatibility checkers, or prevent all runtime classloader conflicts.

## 33. Anti-Pattern: Common Utility Connecting to a Database in a Class Initializer

A library can hide dangerous side effects:

~~~java
public final class CommonConfig {
    static {
        // Anti-pattern: connecting to a DB or reading global secrets
        // as soon as the class is loaded.
        // GlobalDatabase.connect();
    }
}
~~~

Problems:

- Service initialization fails if the DB is unreachable.
- Unit tests are hard to isolate.
- Version bumps silently alter network behavior across services.
- Poor control over timeouts, retries, credentials, and dependency lifecycles.
- Library becomes tightly coupled to deployment configs.

Better design: expose explicit factories/configurations, constructor injection, and application-controlled lifecycles. Network clients must be explicit dependencies with owners, resource limits, and observability.

## 34. Anti-Pattern: Sharing One Database Schema

If Order and Payment both import `company-db-model` holding entities and repositories, both read/write the same tables. When Payment alters the schema, Order must adapt; ownership of migrations blurs.

Consequences:

- Database migration lockstep.
- Unclear source of truth.
- Two services writing concurrently can violate invariants.
- Rolling back one service becomes hazardous after schema changes.
- Changing ORMs or database engines becomes hard.
- Security/tenant ownership dilutes.

Alternative: each service owns its storage and public interface. Use APIs, events, or clear-ownership data products/projections to share data; avoid direct access to another service's internal tables.

Systems with dedicated data warehouses or read-only integrations need separate data contracts and governance—not an excuse for application services to share transactional tables.

## 35. Anti-Pattern: Common JAR Always Pulling `latest`

If builds dynamically resolve a moving version, two builds from the exact same commit can produce different dependency graphs. This makes incidents hard to reproduce and compatibility hard to certify.

Best practices:

- Pin artifact versions in POMs/catalogs/lockfiles.
- Use immutable release repositories.
- Enforce checksums/provenance per policy.
- Record dependency inventories for deployed artifacts.
- Open tested, reviewed PRs for version bumps.
- Avoid unconstrained version ranges in production.
- Keep older artifacts available for rollbacks.

**Build reproducibility is an operational requirement**, not mere developer convenience.

## 36. Case Where a Shared Library Degraded Reliability

A shared HTTP client changed its default retry count from 1 to 3 attempts. Each Order request calls Payment, Inventory, and Promotion. When Inventory slowed down, extra retries multiplied traffic right as queues saturated, triggering a cascading failure.

Even though the Java API didn't change, the library introduced a **behavioral breaking change** impacting SLOs.

Recovery steps:

1. Detect via retry/attempt metrics, queue wait times, p99 latency, and downstream QPS.
2. Halt rolling out the new library version across affected services.
3. Revert the library version or disable the feature if the old path is safe.
4. Release a patch restoring the prior default, or make the retry policy opt-in.
5. Add load/fault tests to prevent recurrence.
6. Identify upgraded consumers and monitor each service.
7. Publish release notes/changelogs and update default documentation.

Never "fix" this by setting infinite timeouts or retrying every error at multiple layers.

## 37. Practical Example: Splitting `common.jar` into Stable Modules

### Before

~~~text
company-common:4.0
  -> Logging
  -> JwtVerifier
  -> OrderEntity
  -> PaymentDto
  -> HttpClient
  -> KafkaConfig
  -> FeatureFlagClient
  -> JPARepositories
~~~

Every service pulls one artifact despite differing needs.

### After

~~~text
company-telemetry-core:1.0
company-telemetry-spring:1.0
company-http-core:1.0
company-http-spring:1.0
company-authentication:1.0
company-event-envelope:1.0

Order Service:
  internal order-domain
  company-http-core
  company-telemetry-spring

Payment Service:
  internal payment-domain
  company-authentication
  company-telemetry-spring

Inventory Service:
  internal inventory-domain
  company-http-core
~~~

Versions are illustrative. To migrate safely:

1. Inventory actual usage of every class inside `common.jar`.
2. Identify public APIs to preserve during the support window.
3. Split modules by cohesion, dependency direction, and ownership.
4. Keep temporary bridges/adapters while consumers migrate.
5. Migrate services incrementally rather than forcing a big bang.
6. Test API/ABI and runtime behavior.
7. Deprecate the legacy `common.jar` on a published schedule.
8. Remove it only once zero supported consumers remain.

Do not replace one giant library with dozens of tiny libraries that still must release at identical versions—coupling merely changes shape without disappearing.

## 38. Evaluation Checklist Before Creating a New Shared Library

Before publishing a package, answer:

1. Are there at least two real consumers today, rather than speculative future reuse?
2. Is the logic **stable** with identical semantics across consumers?
3. Is there a clear owner and release lifecycle?
4. Is the public API small, easily testable, and versionable?
5. Does it avoid heavy transitive/framework dependencies?
6. Can consumers pin different versions?
7. Can they upgrade independently without deploying together?
8. Is there a migration/deprecation policy?
9. Are security/SBOM/license requirements addressed?
10. Would **copying a small utility** or defining a **schema/contract** fit better?
11. Does sharing accidentally share DB/entity/domain ownership?
12. If the library has a bug, how many services are in the blast radius?
13. Does importing the library silently activate runtime behavior?
14. Do tests cover both binary and semantic compatibility?
15. Is using the platform starter opt-in rather than mandatory?

**There is no minimum line-of-code threshold forcing library creation.** A stable 10-line utility used widely can be worth sharing; a 5,000-line model mutating across domains probably isn't.

## 39. Illustrative Upgrade Process: Patching a CVE in a Shared JSON Dependency

Suppose a vulnerability in a transitive dependency of `company-http-client 3.1` affects Order, Payment, and Inventory.

### Step 1 — Scope Assessment

Check inventories/SBOMs to identify:

- Which services run affected versions.
- Which artifacts are actually live in production, not just `main`.
- Exploitability given how each service uses the dependency.
- Available fixed versions, mitigations, or vendor advisories.

### Step 2 — Release Library Patch

The platform team:

- Upgrades the dependency to a supported version.
- Runs API/ABI, unit, and integration tests.
- Verifies Jackson serialization/deserialization contracts.
- Publishes an immutable `company-http-client 3.1.1` with release notes.
- Updates the recommended BOM, if applicable.

### Step 3 — Upgrade Services Individually

Open a PR per service. CI runs compile, dependency convergence, contract tests, boot/integration tests, and security checks. Services upgrade and deploy on a risk-prioritized schedule—no waiting for every service to build simultaneously if contracts remain compatible.

### Step 4 — Observe Outcomes

Canary/roll out per service, watching 5xx rates, serialization errors, p95/p99 latency, retries, and authorization results. Update inventory to track remaining vulnerable deployments.

### Step 5 — Close Remediation

Once no production artifacts run the vulnerable version within required scope, record evidence. If a consumer requires an exception, require an owner, deadline, and mitigation—never mark it patched.

**Note:** version `3.1.1` here is illustrative; real advisories must follow official patched versions and guidance.

## 40. Implementation and Operations Checklist

### Library Design

- [ ] Share only logic with stable semantics needed by multiple consumers.
- [ ] Never expose internal entities/repositories across bounded contexts.
- [ ] Small public API, lightweight dependencies, no initialization side effects.
- [ ] Separate pure core from framework-specific adapters.
- [ ] Module owner, changelog, migration guide, and support window defined.
- [ ] Behavioral/ABI compatibility policy defined.
- [ ] Never force all services onto the same version at once.

### Dependencies and Builds

- [ ] Pin immutable versions; avoid mutable/`latest` in production.
- [ ] Inspect Maven dependency tree/effective POM or Gradle resolved dependencies.
- [ ] Use BOMs/catalogs to manage baselines, never to skip testing.
- [ ] Enforce dependency convergence, security, and license checks.
- [ ] Generate SBOMs, provenance, and production artifact inventories.
- [ ] Maintain a Java/framework compatibility matrix.
- [ ] Retain older artifacts long enough to support rollbacks.

### Microservices Releases and Architecture

- [ ] Consumer/provider contracts tested independently.
- [ ] SDKs and generated clients kept out of core domain logic.
- [ ] Additive changes precede breaking changes; deprecation windows honored.
- [ ] Library CI never forces all services to deploy together.
- [ ] Upgrade via individual PRs and per-service canaries.
- [ ] Track metrics by version, traces, error rates, and downstream behavior.
- [ ] Rollback/roll-forward policy ready when shared defaults misbehave.
- [ ] Periodically audit growing `common` packages.

## 41. Self-Check Questions

**1. Is a shared library an anti-pattern in microservices?**  
No. Small, stable, well-governed libraries cut duplication. The anti-pattern is a shared library introducing needless domain, framework, or release coupling.

**2. Why is sharing `PaymentEntity` between Order and Payment dangerous?**  
Because an entity is an internal persistence/domain model. Order gets forced to change alongside Payment's schema/ORM and business decisions.

**3. Does a shared DTO guarantee two services are HTTP-compatible?**  
No. Statuses, headers, serializers, runtime versions, schema/semantics, and real interactions still need contract and integration tests.

**4. Does a BOM add dependencies automatically?**  
No. A BOM only manages versions for dependencies explicitly selected in the build config.

**5. Can SemVer serve as proof a patch is completely safe?**  
No. Version numbers are commitments; behavior, transitives, and runtime compatibility still require testing.

**6. What does `NoSuchMethodError` suggest?**  
Compiled consumer bytecode expects a method missing from the loaded runtime class, usually due to binary incompatibility or version conflicts.

**7. Why can a logging library break Payment even when Payment changed no code?**  
A new version can alter transitive dependencies, classpath, auto-config, or default behavior.

**8. How do you stop Order from depending on a generated Payment SDK across its entire domain?**  
Define an internal `PaymentPort` and an adapter mapping SDK responses to Order's domain model.

**9. Can the same library run on Java 17 and Java 21?**  
Depends on bytecode target, APIs used, and runtime testing—never infer solely from source code.

**10. Why do libraries need support windows?**  
So services can upgrade independently while maintaining security/maintenance boundaries and clear migration paths.

**11. When a library has a CVE, is publishing a patched JAR enough?**  
No. Consumers must rebuild and deploy updated artifacts to production, verified against inventory.

**12. Why shouldn't builds automatically resolve `latest` dependencies?**  
It breaks reproducibility and can pull different artifacts/graphs for the same commit.

**13. Can changing default retries from 1 to 3 be a breaking change?**  
Yes. Behavioral shifts can cause traffic amplification and cascading failures without changing method signatures.

**14. When is DDD's Shared Kernel appropriate?**  
When multiple bounded contexts genuinely co-own a small slice of a model with tight coordination governance—never as an org-wide default.

**15. How do you measure signs of version coupling?**  
How many services must change per library bump, count of breaking migrations, adoption lag, dependency errors, CI coordination overhead, and ability to release services independently.

## 42. References

- Semantic Versioning 2.0.0: https://semver.org/
- Maven — Introduction to the Dependency Mechanism: https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Maven Dependency Plugin: https://maven.apache.org/plugins/maven-dependency-plugin/
- Maven Enforcer Plugin: https://maven.apache.org/enforcer/maven-enforcer-plugin/
- Gradle — Version Catalogs: https://docs.gradle.org/current/userguide/version_catalogs.html
- Gradle — Dependency Management: https://docs.gradle.org/current/userguide/dependency_management.html
- Spring Boot — Dependency Versions: https://docs.spring.io/spring-boot/reference/using/build-systems.html
- Martin Fowler — Microservices: https://martinfowler.com/articles/microservices.html
- Martin Fowler — Consumer-Driven Contracts: https://martinfowler.com/articles/consumerDrivenContracts.html
- Pact — Consumer-driven contract testing: https://docs.pact.io/
- OpenAPI Specification: https://spec.openapis.org/oas/latest.html
- OWASP — Software Component Verification Standard: https://owasp.org/www-project-software-component-verification-standard/
- CycloneDX — Software Bill of Materials: https://cyclonedx.org/
- SPDX Specification: https://spdx.dev/
- Revapi — API Analysis: https://revapi.org/
- japicmp — Java API comparison: https://github.com/siom79/japicmp

**Remember:** A shared library is a reuse tool, not a way to mash bounded contexts into one shared model. **Sharing stable contracts, minimizing API and dependency footprints, pinning versions, testing compatibility, publishing immutable artifacts, and letting each service upgrade independently** is how you curb version coupling while still benefiting from platform capabilities.
