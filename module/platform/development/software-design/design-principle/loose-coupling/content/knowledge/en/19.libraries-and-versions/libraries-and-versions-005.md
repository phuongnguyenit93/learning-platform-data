# Evaluating Shared Libraries That Force Coordinated Releases

Shared libraries often begin with a reasonable goal: avoiding code duplication, standardizing processing, and enabling multiple teams to reuse the same capability. However, when multiple services depend on a single library, changes in the library can force multiple teams to bump versions, test, and release in lockstep. A small change in a shared component can then turn into a drawn-out cross-team effort.

This is a form of dependency that can reduce deployment independence. Services may run in separate processes yet remain tightly coupled through the library's release lifecycle. If one team cannot upgrade when needed, another team may have to hold back features or maintain compatibility branches. If the library contains shared business models, changing a single field or rule can ripple across many consumers.

Evaluating a shared library requires looking beyond how many times code is reused. You need to understand who owns the library, who depends on it, what kind of contracts are being shared, whether changes are backward-compatible, and whether consumers can upgrade independently. The goal is to preserve genuinely valuable reuse while reducing unnecessary release coordination.

## 1. When Does a Shared Library Become a Source of Coupling?

A library becomes a significant source of coupling when changes to it force consumers to change or coordinate. This can happen even if the library contains only a few small classes.

For example, three services share an internal Java library:

~~~text
orders-service  ----\
payments-service ----> company-common  ----> shared release
shipping-service ----/
~~~

If company-common contains stable date/time formatting helpers, sharing may carry low risk. However, if it contains Order, Payment, Customer classes, workflow states, and business rules, any change can affect how services interpret data and coordinate behavior.

Signs a library is forcing coordinated releases:

- Multiple consumers must upgrade to the same version before a new feature can be enabled.
- One API change requires editing multiple repositories simultaneously.
- A consumer cannot upgrade the library independently because another service is not ready.
- The library team must maintain multiple branches or parallel versions for consumers.
- A schema or data type change forces multiple services to deploy in sync.
- Releasing the library requires cross-team meetings, deployment schedules, or approvals.
- One service must wait for other services to upgrade even though it does not use the changed part.
- Consumers are forced onto the same framework, runtime version, or configuration approach solely due to the shared library.

Not all coordination is bad. If multiple consumers follow a business contract that genuinely requires consistency, coordination can be an intentional decision. Problems arise when the level of coordination exceeds the value provided by the shared contract.

## 2. Distinguishing Code Reuse from Contract Sharing

Two libraries can contain the same amount of code yet create vastly different levels of coupling.

**Code reuse** is reusing an implementation or algorithm. If the algorithm has stable semantics and rarely changes, a library can help avoid duplication bugs.

**Contract sharing** means multiple components depend on the same data types, APIs, rules, or semantics. The more closely tied the contract is to business logic and the more consumers use it, the more carefully changes must be managed.

For example:

| Content in the library | Type of sharing | Coordination risk |
| --- | --- | --- |
| Pure, stable string normalization function | Shared algorithm | Usually low |
| CSV format converter | Technical implementation | Low to medium |
| Client wrapper for an external API | Technical contract and calling convention | Medium |
| DTO shared across multiple services | Data contract | Medium to high |
| Shared Order and Payment domain models | Business contract | High |
| Order state rules used by multiple services | Behavioral contract | High |
| Shared configuration or logging mechanism | Operational contract | Depends on dependency depth |

When evaluating a library, ask whether consumers are reusing an algorithm or being forced to share an understanding of a model. Sharing a pure function is usually easier to isolate than sharing a business model that changes across multiple contexts.

## 3. Types of Dependencies Created by a Library

A shared library can create several kinds of dependencies. Classifying them helps determine how to reduce coupling.

### Source coupling

Consumers must edit code or recompile when method signatures, class names, packages, or data types change. For instance, renaming a method or deleting a constructor can break compilation in multiple projects.

### Binary coupling

Already-compiled consumers may fail to run with a new library version because a method or field was removed, a descriptor changed, or a class moved packages. A change can be source-compatible in some cases yet still cause runtime or linkage errors.

### Runtime dependency

The library may require a specific Java version, framework, driver, or transitive dependency. Upgrading the library may force consumers to upgrade their runtime or resolve dependency conflicts.

### Semantic coupling

The signature stays the same, but the meaning changes. For example, a fee-calculation method previously returned the fee excluding tax, then changed to total fee including tax. Code still compiles, but consumers may miscalculate.

### Data and schema coupling

Services share a DTO, event schema, or database schema. Adding a required field, changing currency units, altering an enum, or changing time representations can force producers and consumers to upgrade together.

### Operational and release coupling

The library may require configuration, secrets, migrations, startup ordering, or a shared deployment schedule. This is the type of coupling easiest to miss when looking only at the source code dependency graph.

| Dependency type | Symptoms | Evaluation question |
| --- | --- | --- |
| Source | Consumers must edit or recompile | Does the change break the public API? |
| Binary | Linkage or runtime errors | Is the new version compatible with compiled binaries? |
| Runtime | Java/framework/dependency conflicts | Can consumers upgrade runtimes together? |
| Semantic | Different results despite unchanged signature | Is the API's meaning preserved? |
| Data/schema | Shared payload or type changes | Can producers and consumers deploy skewed versions? |
| Operational | Requires coordinating config, migrations, or rollout | Can services upgrade independently and roll back separately? |

## 4. A Shared Library Does Not Mean a Shared Domain Model

A common design mistake is creating a common library containing every concept multiple services have ever mentioned. Then services import the same Customer or Order class even though each service has a different perspective and different rules.

For example:

- Orders needs shipping address, line items, and order status.
- Payments needs payment details, limits, and transaction references.
- Shipping needs recipient, delivery address, and packaging details.

If all three services share one broad Customer class, changing a field for shipping can force payments to upgrade the library even though payments does not use that field. The shared model merges independent reasons to change into one contract.

It can be replaced with local models tailored to each bounded context:

~~~text
orders-service:
  OrderCustomerSnapshot
  OrderAddress

payments-service:
  PayerReference
  BillingProfile

shipping-service:
  Recipient
  DeliveryAddress
~~~

Local types can hold overlapping information while expressing each service's specific meaning. When exchanging data, services use intentional API or event contracts and adapters map to internal models.

This does not mean duplicating everything. Truly stable values with shared semantics, such as CurrencyCode or an identifier with a clear contract, can be shared if there is an owner and compatibility policy. Avoid sharing entire domain models just because teams share vocabulary.

## 5. Evaluating Value vs. Cost of a Library

Before creating or continuing to expand a shared library, weigh its benefits against coordination costs.

**Potential benefits:**

- One tested implementation instead of multiple duplicates.
- Standardized technical behavior such as retries, serialization, or logging.
- Patching a security bug once and delivering it to many consumers.
- Reduced effort maintaining identical algorithms.
- Providing a supported and documented API or adapter.

**Potential costs:**

- Many consumers must track and upgrade versions.
- Changes must remain compatible across consumers with different release cadences.
- Owners must verify impact across multiple systems.
- Transitive dependencies and runtime requirements propagate to all consumers.
- The library becomes a bottleneck when multiple teams need new features.
- Teams struggle to experiment with independent choices because they are bound to the shared version.

A simple evaluation table:

| Criterion | High value when... | High risk when... |
| --- | --- | --- |
| Reuse level | Many consumers use the same stable behavior | Consumers use only a small slice with different semantics |
| Contract stability | API rarely changes and has compatibility tests | API changes per individual team demands |
| Release frequency | Version upgrades rarely need coordination | Many changes must release together |
| Ownership | Clear owner, support SLA, and version roadmap | Nobody takes final responsibility |
| Migration cost | Consumers can upgrade one by one | Simultaneous rollout is required |
| Replaceability | Consumers can use adapters or other implementations | Consumers deeply depend on library details |

A library is only valuable when the shared portion is more stable than the coordination cost it introduces. If multiple teams continually ask for custom variants, the sharing boundary may be misplaced.

## 6. Analyzing the Dependency Graph and Blast Radius

To assess impact, list direct and indirect consumers. Do not just count repositories importing the library; identify which services actually use which APIs and in which runtimes.

~~~mermaid
flowchart TD
    L[shared-contracts v2]
    L --> O[orders-service]
    L --> P[payments-service]
    L --> S[shipping-service]
    O --> R[order-reporting]
    P --> F[fraud-detection]
    S --> T[tracking-service]
~~~

If the library changes a money type or order status, the impact can reach beyond the three direct consumers. Services depending on outputs from orders, payments, or shipping can also be affected.

Record:

- Direct consumers and currently used versions.
- APIs, classes, schemas, or modules each consumer uses.
- Transitive dependencies and runtime requirements.
- Teams owning each consumer and their release cadence.
- Ability to deploy, roll back, and run multiple versions in parallel.
- Which consumers could suffer semantic impact even without recompiling.

Do not assume every consumer uses the entire library. API usage reports, dependency analysis, code search, or telemetry can help identify what is actually used. When data is missing, note the uncertainty explicitly instead of treating every dependency as identical.

## 7. Using SemVer and Compatibility Policies Pragmatically

Semantic Versioning (SemVer) typically uses the MAJOR.MINOR.PATCH format:

- PATCH: backward-compatible bug fixes.
- MINOR: backward-compatible functionality additions.
- MAJOR: backward-incompatible changes.

SemVer is useful when a library has a clearly defined API and owners follow the policy. However, bumping a version number does not automatically make a change safe. A change can preserve signatures while altering semantics; a release labeled a patch can still cause differences in performance, configuration, or behavior.

A versioning policy should state:

- Which packages or modules constitute the public API.
- Which classes or packages are internal and must not be depended upon by consumers.
- Conditions for source, binary, and runtime compatibility.
- How deprecations are announced and support windows.
- Process for releasing security fixes.
- Support duration for active versions.
- How consumers unable to upgrade yet are handled.

Example Maven dependency declaration:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>shared-logging</artifactId>
    <version>2.4.1</version>
</dependency>
~~~

Pinning versions lets consumers know the exact artifact in use. Do not assume every consumer must update immediately to the latest version before verifying compatibility and support roadmaps.

With Gradle, versions can be declared explicitly:

~~~kotlin
dependencies {
    implementation("com.acme.platform:shared-logging:2.4.1")
}
~~~

Centralizing dependency management with version catalogs or dependency constraints simplifies control, but can also cause a synchronized upgrade wave if every project is forced onto the exact same version. Distinguish centralized management for version visibility from forcing all consumers to upgrade simultaneously.

## 8. Designing Backward-Compatible Changes

A shared library should favor changes that allow consumers to upgrade at their own pace when business requirements allow.

Common techniques:

### Add first, remove later

When replacing an API, add the new API while keeping the old API deprecated:

~~~java
public final class FeeCalculator {
    public Money calculateTotal(Invoice invoice) {
        // New API with clear semantics
        return calculateIncludingTax(invoice);
    }

    @Deprecated
    public Money calculate(Invoice invoice) {
        // Preserve old behavior during the transition period
        return calculateExcludingTax(invoice);
    }
}
~~~

Do not change the meaning of the old method and merely update documentation. If semantics differ, keep the old behavior or create a new major version with clear migration.

### Expand-contract for schemas and APIs

When adding fields or changing structures:

1. Expand: add the new field or endpoint while old consumers continue working.
2. Migrate: upgrade producers and consumers in waves.
3. Observe: confirm no traffic remains on the old field or endpoint.
4. Contract: remove the old part after the support window.

For example, replacing customerName with displayName: first the producer supplies both; consumers gradually switch to displayName; after confirming all consumers have migrated, remove customerName.

### Separating public API from internal implementation

Do not let consumers depend on internal classes, unexported packages, or data structure details. A small API helps owners change implementations with minimal impact on consumers.

### Using adapters to protect consumers

If a consumer needs to transition from an old API to a new API, a consumer-side adapter can keep internal models stable. Translation occurs within the consumer's scope instead of requiring all components to change immediately.

## 9. Avoiding Common Libraries Becoming Business Convergence Hubs

A common library often grows in scope over time: starting with string helpers, then adding DateUtil, User, Order, ErrorCode, API clients, configuration, and all sorts of enums. Eventually, it becomes a module hard to release because any change can affect many teams.

Signs it needs splitting:

- The library contains concepts belonging to multiple bounded contexts.
- Consumers use only a small slice yet inherit all transitive dependencies.
- Teams demand different variants or release schedules.
- A minor change in one feature forces every consumer to bump versions.
- Owners cannot define a meaningful contract for all consumers.
- The library depends on frameworks or runtimes that not every consumer needs.

You can split by capability and contract:

~~~text
platform/
  logging-api/
  logging-slf4j-adapter/
  time-api/
  json-support/

orders/
  orders-domain/
  orders-application-api/

payments/
  payments-contract/
  payments-provider-adapter/
~~~

Do not split into many artifacts just to reduce line counts. Split only when modules have distinct reasons to change, consumers, dependencies, or release lifecycles. If two parts always change together and are always used together, keeping them close may be simpler.

## 10. When Should You Duplicate Code Instead of Using a Shared Library?

Code duplication is often viewed negatively, yet a small, intentional copy sometimes reduces coupling better than an unstable shared dependency.

Consider keeping an implementation local when:

- The snippet is small, pure, and rarely changes.
- Consumers have different semantics or rules.
- The shared library creates release coordination heavier than the cost of maintaining a copy.
- Consumers need independent control over upgrade timing.
- There is no owner or support commitment for the library.

Do not duplicate complex business logic or security rules merely to dodge a dependency. If two copies must always stay identical, create a stable contract or an owned synchronization process.

A reasonable decision guide:

| Situation | Consideration |
| --- | --- |
| Small, pure, rarely changing algorithm | Keep local if a dependency isn't worth it |
| Complex parser with many fixed bugs and shared semantics | Shared library with version and owner |
| Business models differing across bounded contexts | Local models and adapters |
| Standardizing logging or tracing | Foundational library with a small API |
| Frequently changing provider SDK | Dedicated adapter to isolate the SDK |
| Rules that must match due to legal or business requirements | Shared contract with clear change governance |

## 11. Contract Tests and Compatibility Testing

A shared library should have tests for the API consumers rely on. Consumers can also supply contract tests to verify that a new version still meets real needs.

Testing layers:

- **Library unit tests:** test internal implementations and rules.
- **API compatibility tests:** check public signatures and binary compatibility where needed.
- **Consumer contract tests:** confirm behaviors consumers expect.
- **Integration tests:** test interactions with frameworks, drivers, or external services.
- **Compatibility matrix:** run key combinations of library, runtime, and consumer versions.

Example matrix:

| Library version | Java runtime | Consumer A | Consumer B |
| --- | --- | --- | --- |
| 2.3.x | 17 | Supported | Supported |
| 2.4.x | 17 | Tested | Testing in progress |
| 2.4.x | 21 | Tested | Unverified |
| 3.0.x | 21 | Migration required | Migration required |

A matrix is a support management tool, not a promise that every combination is guaranteed. Owners must publish supported combinations, and consumers must verify the combinations they deploy.

Do not check only that consumers compile successfully. Semantic compatibility requires testing results, errors, ordering, data units, timeouts, and behaviors consumers rely on.

## 12. Owner Governance and Library Lifecycle

A shared library needs someone accountable. Without accountability, teams may add APIs without agreeing on semantics, or nobody handles bugs and security updates.

Owners should publish:

- Purpose and scope of the library.
- Supported consumers.
- Public API and internal parts.
- Versioning and deprecation policies.
- Release schedule or support tier.
- Process for proposing incompatible changes.
- Bug reporting channel, response SLA, and approvers.
- Security fix policy and supported versions.

Consumers also have responsibilities:

- Depend only on supported APIs.
- Pin or explicitly manage versions.
- Run contract and integration tests before upgrading.
- Track deprecations and removal deadlines for old APIs.
- Not delay security upgrades beyond support policy.

A library does not need a heavy committee for every change. CODEOWNERS, changelogs, pull request templates, release notes, and compatibility CI can reduce manual coordination. Governance should match the impact level.

## 13. Reducing Release Coordination with Deployment Strategies

Even when a library needs upgrading, consumers do not necessarily have to release simultaneously. A rollout path may include:

1. Releasing a backward-compatible version of the library.
2. Consumers testing upgrades independently in test environments.
3. Deploying consumers in separate waves.
4. Observing metrics, logs, and compatibility errors.
5. Removing the old API only after consumers have migrated.

If a change is incompatible, two API or contract versions can run side by side during transition. For example, a v1 endpoint stays active while consumers migrate to v2. Once no v1 callers remain, owners remove it per the announced policy.

Some systems require synchronization due to shared database schemas or real-time protocols. In those cases, acknowledge and manage coordination as an architectural constraint. Scope can be reduced using expand-contract, backward-compatible events, and ordered rollouts.

Do not maintain compatibility indefinitely. Legacy APIs carry operational and testing costs. Publish support windows, measure usage, and run a controlled removal process.

## 14. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Putting every shared class into one common library | Any change easily affects every consumer | Split by contract and reason to change |
| Sharing domain models across bounded contexts | One team's semantics dictate another team's | Use local models and adapters |
| Thinking SemVer automatically guarantees compatibility | Semantic or runtime breakage can still occur | Test source, binary, runtime, and semantics |
| Forcing all consumers onto the same version | Creates release trains and cross-team schedule coupling | Independent versioning and migration |
| No owner | API grows unchecked, bugs go unhandled | Assign owner and support policy |
| Exposing internal packages publicly | Consumers depend on implementation details | Restrict API and module exports |
| Ignoring transitive dependencies | Upgrading one library causes runtime conflicts | Track dependency graph and compatibility matrix |
| Keeping old APIs indefinitely | Increases maintenance cost and test matrix | Time-bounded deprecation and usage tracking |
| Duplicating everything to avoid dependencies | Logic diverges and bug fixes go out of sync | Duplicate only small, stable parts with good reason |
| Bumping versions without contract tests | Consumers compile yet misbehave | Test real consumer contracts |

## 15. Process for Evaluating a Shared Library

When deciding whether to create, keep, upgrade, or split a library, follow these steps:

1. **Identify purpose.** Does the library share algorithms, technical adapters, schemas, or business rules?
2. **List consumers.** Identify direct and indirect consumers, current versions, and owners.
3. **Measure usage scope.** Which APIs/packages are actually used? Do consumers depend on internal parts?
4. **Classify coupling.** Source, binary, runtime, semantic, data/schema, or operational?
5. **Assess rate of change.** Do parts of the library share the same reasons to change and release schedule?
6. **Estimate coordination cost.** How many teams, repositories, and rollouts does one change require?
7. **Check contracts.** Are public APIs, SemVer, deprecations, compatibility matrices, and contract tests clear?
8. **Choose an approach.** Keep shared, split modules, create adapters, maintain parallel versions, or keep implementations local.
9. **Plan migration.** Expand-contract, upgrade consumers in waves, observe, and remove old APIs on schedule.
10. **Define ownership.** Who maintains the library, approves changes, and supports consumers?

Review checklist:

- Is the library sharing code or sharing a business contract?
- Can consumers upgrade versions independently?
- Is there a clear owning team and support policy?
- Are API changes source-, binary-, and semantically compatible?
- Do transitive dependencies force consumers to upgrade runtimes or frameworks?
- Do consumers genuinely need the exact same data model?
- Can volatile parts be extracted into separate modules or adapters?
- Do contract tests represent real consumer needs?
- Is there a way to roll out and roll back independently?
- Do legacy APIs have a deprecation window and usage tracking?

## 16. Conclusion

Shared libraries enable reuse but can also create release dependencies across teams. The biggest risk usually lies not in the number of shared lines of code, but in the contracts, semantics, and change lifecycles that multiple consumers must obey together.

Distinguish implementation reuse from sharing business models, map consumers and dependency types, govern public APIs with versioning policies and contract tests, and provide independent upgrade paths. When a library holds multiple reasons to change or forces continuous cross-team coordination, consider splitting modules, creating adapters, or keeping models local. Clear boundaries allow consumers to leverage shared capabilities while evolving and releasing at a pace suited to their responsibilities.
