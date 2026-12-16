# Planning Contract Changes and Deprecations

A shared library or module may be depended upon by many applications. When developers rename methods, change data types, modify semantics, or remove a capability, the impact does not stay inside the library's repository. Consumers may fail to compile, behave incorrectly, or be forced to deploy simultaneously within a short window.

Therefore, contract changes require planning. A good plan identifies who uses the contract, what compatibility level must be preserved, how to introduce new APIs, the deprecation window for old APIs, removal conditions, and how to verify consumers have migrated. The goal is to let the library keep evolving while dependent components have sufficient time and information to adapt.

In loose-coupling design, the public contract is the collaboration boundary. The wider a boundary is used, the more carefully changes must be governed. This lesson presents how to classify changes, use versioning, deprecation, migration adapters, compatibility testing, and end-of-life policies to reduce cascading impact.

## 1. Which Contracts Need to Be Managed?

A contract is more than a list of Java methods. A consumer can depend on several aspects:

- **Source contract:** type names, methods, parameters, generics, modifiers, and packages that consumer source code compiles against.
- **Binary contract:** bytecode signatures, classes/interfaces, method descriptors, and types that compiled programs link against at runtime.
- **Behavioral contract:** operation meaning, input conditions, outputs, errors, side effects, ordering, and idempotency guarantees.
- **Data contract:** schemas, field names, types, units, defaults, enums, and serialization/deserialization rules.
- **Protocol contract:** endpoints, HTTP methods, status codes, headers, message names, event schemas, and delivery semantics.
- **Operational contract:** timeouts, retries, rate limits, support windows, configuration requirements, and resource lifecycles.

For example, renaming the `findById()` method changes the source contract and may break the binary contract. Keeping the name while changing its meaning from "return the confirmed record" to "return the latest record including drafts" changes the behavioral contract. Changing the `amount` field from cents to major currency units changes the data contract, even though the Java type remains `long`.

A change can preserve compatibility in one aspect while breaking another. Therefore, before publishing a new version, identify which commitments consumers rely on and test all relevant aspects.

## 2. Cataloging Consumers Before Making Changes

You cannot plan deprecation without knowing who uses the API. Before modifying a contract, inventory consumers from available sources:

- Modules in the same repository.
- Applications and services consuming the published dependency.
- Other projects across the organization.
- Plugins, extensions, or integrations maintained by partners.
- Jobs, scripts, or operational tools calling the API.
- Consumers running older versions that are still under support.

For each consumer, record the version in use, owner, criticality, deployment model, and upgradeability. Do not rely solely on library download counts: download metrics do not prove a specific application has upgraded or stopped using an API.

Example inventory table:

| Consumer | Current version | Owner | Criticality | Migration readiness |
|---|---:|---|---|---|
| Order API | 2.4.x | Commerce Team | High | Can upgrade within sprint |
| Billing Worker | 2.1.x | Finance Team | High | Requires integration testing |
| Reporting Job | 1.8.x | Data Team | Medium | Infrequently deployed |
| Partner Connector | 2.0.x | Integration Team | High | Needs notice and coordination time |

The inventory should include a verification date and an owner responsible for keeping it current. If it is unknown whether a consumer is still active, mark its status as unknown rather than assuming it is retired.

## 3. Classifying the Compatibility Impact of Changes

Before choosing a version, classify the impact of the change.

| Change type | Examples | Common risks |
|---|---|---|
| Additive compatible | Adding a new optional method; adding a new endpoint | Old consumers usually keep running, but check defaults and semantics |
| Internal change | Optimizing an algorithm without changing observable behavior | Low risk if the contract truly remains unchanged |
| Source change | Renaming a class or method signature | Consumers must edit and recompile |
| Binary change | Deleting a method or changing a descriptor | Compiled apps may fail at link or runtime |
| Behavioral change | Changing fee calculation rules or error handling | Code still runs, yet business results may differ |
| Data/protocol change | Changing units, schema, or status codes | Consumers may misread data or fail to process messages |
| Capability removal | Deleting an endpoint, method, or old version | Unmigrated consumers suffer disruption |

Not every additive change is compatible. For instance, adding an enum value can break consumers using exhaustive switches or allowlist deserialization. Adding an abstract method to an interface can prevent consumer implementations from compiling or meeting the contract. A default method may preserve compilation yet its default behavior still needs evaluation.

Assess impact on real consumers, not just the library's diff.

## 4. Using Versioning to Communicate Change Magnitude

Semantic Versioning (SemVer) is a common convention for libraries with public APIs:

- **MAJOR:** changes incompatible with the published contract.
- **MINOR:** adding functionality in a backward-compatible way.
- **PATCH:** compatible bug fixes without intentionally altering the public API.

For example, version `3.4.2` has major 3, minor 4, and patch 2. When adding a new compatible API, the library can release `3.5.0`. When fixing bugs within the same contract, it can release `3.4.3`. When removing an old API or making incompatible changes, a new major such as `4.0.0` must be released.

SemVer is only meaningful if the team defines and follows a compatibility policy. A library may need separate conventions for event schemas, plugin APIs, or unstable APIs. State clearly what scope the version applies to: artifact, API, wire protocol, or the entire product.

Do not bump major for every internal change, nor release a minor for a behavioral change that causes old consumers to misprocess data. Versions must reflect the actual magnitude of change consumers need to prepare for.

## 5. Prefer Expanding Before Removing

Whenever possible, evolve contracts through compatible steps:

1. Add the new capability without breaking existing usage.
2. Update the implementation to support both old and new paths during transition.
3. Migrate consumers to the new API.
4. Mark the old API deprecated and provide migration instructions.
5. Monitor old API usage and confirm consumers have migrated.
6. Remove the old API only at the announced version and time.

For example, the old API returns a shipping address string:

~~~java
public interface ShippingAddressProvider {
    String getAddress(OrderId orderId);
}
~~~

The new API needs to represent fields more explicitly:

~~~java
public record DeliveryAddress(
        String recipient,
        String street,
        String city,
        String postalCode,
        String countryCode) {
}
~~~

The new method can be added during the transition period:

~~~java
public interface ShippingAddressProvider {
    @Deprecated(since = "3.2", forRemoval = true)
    String getAddress(OrderId orderId);

    DeliveryAddress getDeliveryAddress(OrderId orderId);
}
~~~

In a real implementation, ensure old and new methods use the same data source and equivalent semantics. Do not have the old API parse strings back from the new API if parsing could lose information.

Once consumers have migrated, the next major version can remove `getAddress()`. Keep migration guides and replacement examples so users do not have to guess.

## 6. Using Deprecation as an Intentional Transition Phase

Deprecation announces that an API is no longer recommended and may be removed in the future. It does not mean the API is already deleted or immediately unsafe.

In Java, `@Deprecated` can be used:

~~~java
/**
 * @deprecated Use {@link #getDeliveryAddress(OrderId)}.
 * Removal is planned for version 4.0.
 */
@Deprecated(since = "3.2", forRemoval = true)
public String getAddress(OrderId orderId) {
    return addressFormatter.toLegacyString(
            getDeliveryAddress(orderId));
}
~~~

Key components of a deprecation notice:

- Which API is deprecated.
- Reason and problem being addressed.
- Replacement API or approach.
- Migration example.
- Version where deprecation starts.
- Planned removal version or end-of-support condition.
- Behavioral differences consumers must handle.

Do not add the annotation without documentation. IDEs can show warnings, yet users still need to know what to migrate to and how long the old API will continue working.

`forRemoval = true` indicates intent to remove in the future. Set this flag only when a concrete plan and roadmap exist. If timing is undetermined, mark it deprecated, note its status in release documentation, and update when the removal decision is finalized.

## 7. Providing Adapters or Facades to Reduce Migration Cost

During transition, the old API can be kept as a facade or adapter forwarding to the new contract.

~~~java
public final class LegacyShippingAddressProvider {
    private final ShippingAddressProviderV2 current;

    public LegacyShippingAddressProvider(
            ShippingAddressProviderV2 current) {
        this.current = current;
    }

    @Deprecated(since = "3.2", forRemoval = true)
    public String getAddress(OrderId orderId) {
        DeliveryAddress address =
                current.getDeliveryAddress(orderId);

        return String.join(
                ", ",
                address.street(),
                address.city(),
                address.countryCode());
    }
}
~~~

Adapters can keep old consumers working while upgrading. However, assess whether the conversion loses information or changes semantics. If the old API cannot fully represent new data, documentation must state the limitation and consumers must migrate to receive full capabilities.

Do not maintain two independent implementations of the same rule. If old and new APIs execute business logic, share one source of logic and let the facade translate at the boundary. This reduces the risk of the two code paths diverging.

Transition facades should have a time limit or termination condition. Kept indefinitely, the library must maintain multiple contracts, raising test costs and slowing future changes.

## 8. Applying Expand–Migrate–Contract for Major Changes

For APIs used by multiple services, the **Expand–Migrate–Contract** strategy can be applied:

- **Expand:** add the new schema or API while keeping the old path.
- **Migrate:** move consumers one by one to the new path and verify behavior.
- **Contract:** remove the old path after no consumer needs it.

For example, a service replaces the `customer_name` field with a `customer` structure:

~~~json
{
  "customer_name": "An",
  "customer": {
    "display_name": "An",
    "customer_id": "CUS-102"
  }
}
~~~

During the expand phase, producers can emit both old and new fields. Consumers are updated to read the new field while still handling old payloads if policy requires. After consumers migrate, producers can stop emitting the old field in an announced version or phase.

This workflow requires defining a canonical source of truth during transition. If producers write the two fields independently, they can drift apart. Generate both from the same source or enforce clear synchronization rules.

For database changes, be especially careful about deployment order: expand the new schema first, deploy the new application, backfill data, and only contract after no consumer reads the old field. Do not drop a column in the initial deployment if the old application can still run.

## 9. Setting End-of-Life (EOL) Milestones

End-of-Life (EOL) is the point at which a version, API, or capability is no longer supported under published policy. Before EOL, there may be a maintenance phase receiving only critical bug fixes or security patches.

A schedule may include:

| Phase | Status | Actions needed |
|---|---|---|
| Announcement | Plan announced | State rationale, replacement API, version, and timeline |
| Deprecation | Old API usage warned | Add annotations, migration guides, and examples |
| Migration window | Parallel support | Track consumers, assist upgrades, resolve blockers |
| End of support | Maintenance of old path stops | Publish support limits and continuation options |
| Removal | Old API deleted | Remove in planned major or breaking version |

Duration should fit consumer criticality and deployment cycles. An internal library used by a few modules may need a shorter window than a public SDK integrated by many customers. Do not pick an EOL date based solely on the library's release date without considering realistic upgrade capacity.

An EOL notice should clearly state:

- Affected versions or APIs.
- Deprecation start date and EOL date.
- Recommended replacement version.
- Migration steps and behavioral changes.
- Security and critical bug support policy.
- Channels to report issues or request extensions if a consumer is blocked.

## 10. Managing Multiple Coexisting Versions

In a multi-service ecosystem, not every consumer upgrades at the same time. Multiple major versions may coexist for a period.

Decide:

- How many major versions are supported in parallel?
- Which versions receive security patches?
- Can versions run together in one process, or do they cause classpath conflicts?
- Are shared APIs or schemas compatible across versions?
- When are old versions frozen or moved to EOL?

For Java libraries, Maven artifact versions are typically declared explicitly in dependencies. Inspect the dependency tree to detect multiple transitive versions of the same library, especially when they share package/class names and can conflict at runtime.

Maven example:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>shipping-contract</artifactId>
    <version>3.4.2</version>
</dependency>
~~~

Gradle example:

~~~kotlin
dependencies {
    implementation("com.example:shipping-contract:3.4.2")
}
~~~

Do not rely on forcing all dependencies to the latest version without checking binary and behavioral compatibility. Dependency constraints, BOMs, or version catalogs help manage a version set, yet application integration tests are still required.

For network APIs, versions may live in paths, headers, or message schemas. Establish a consistent strategy and avoid conflating endpoint versions, event schema versions, and client library versions as the same thing.

## 11. Pre-Release Compatibility Testing

A contract change plan needs evidence. Useful test types include:

### API compatibility tests

Compare public APIs between the new artifact and the previous version to detect changed classes, methods, fields, or modifiers. Tools like Revapi or japicmp can assist binary/API compatibility checks for Java libraries.

### Compile tests for sample consumers

Compile one or more representative consumers against the new library version. This catches source incompatibilities that internal unit tests may miss.

### Consumer-driven contract tests

Consumers describe the interactions and semantics they rely on. Providers run contract tests to verify they still fulfill commitments. This is especially useful at HTTP, message, and plugin boundaries.

### Behavioral regression tests

Check outcomes, errors, side effects, idempotency, ordering, and operation semantics. An API may still compile yet have altered behavior.

### Serialization/schema compatibility tests

Check old and new payloads, missing fields, extra fields, unknown enums, and deserialization behavior. For events, verify whether old consumers can read new schemas during transition.

### Integration tests in production-like environments

Verify the dependency graph, Spring configuration, transactions, proxies, database migrations, and cross-service interactions. A single contract test does not replace testing the entire deployment path.

Do not run tests solely in the library repository and conclude all consumers are compatible. Contract changes must be checked on both the provider and key consumers.

## 12. Migration Documentation and Release Notes

Migration guides help consumers apply changes with less guesswork. Each incompatible change should include:

1. Description of the old API or semantics.
2. Rationale for the change.
3. New API and the version where it is available.
4. Before/after examples.
5. Necessary configuration or dependency changes.
6. How to handle data and errors if semantics changed.
7. Deprecation, EOL, and removal milestones.
8. Limitations or cases that cannot be migrated automatically.

Before/after example:

~~~java
// Old approach
String address = shipping.getAddress(orderId);

// New approach
DeliveryAddress address =
        shipping.getDeliveryAddress(orderId);

String city = address.city();
String country = address.countryCode();
~~~

Release notes should clearly distinguish:

- **Added:** new APIs or capabilities.
- **Changed:** changed behaviors or semantics.
- **Deprecated:** old APIs no longer recommended.
- **Removed:** APIs that have been deleted.
- **Fixed:** bugs that were fixed.
- **Security:** security-related changes.

For behavioral changes, state the practical impact instead of writing only "refactor internal implementation". Consumers need to know whether results, errors, or processing order differ from before.

## 13. Handling Consumers Unable to Upgrade Yet

A consumer may miss the migration deadline due to long release cycles, third-party dependencies, certification requirements, or lack of an owning team. Before removing an API, assess risks and options:

- Extend the support window if the consumer is critical and has a concrete migration plan.
- Maintain a compatibility adapter for one additional major version.
- Provide a temporary bridge service or facade.
- Isolate the legacy consumer in a separate deployment.
- Accept EOL if adequate notice was given and mitigation exists.

Do not maintain support indefinitely just because one consumer has not responded. Yet do not delete a contract relied upon by many systems without verifying usage status and operational accountability.

Every exception should have an owner, rationale, review deadline, and documented risk. Otherwise, temporary exceptions become permanent compatibility branches.

## 14. Example Plan for Changing a Library API

Suppose the `shipping-contract` library currently provides:

~~~java
public interface ShippingRateProvider {
    BigDecimal quote(Order order);
}
~~~

This API has two problems: using internal `Order` leaks the module's model, and returning `BigDecimal` fails to convey currency, units, or validity period.

The new contract can be:

~~~java
public record ShippingQuoteRequest(
        Destination destination,
        List<PackageItem> items) {
}

public record ShippingQuote(
        Money amount,
        Duration validFor,
        String serviceCode) {
}

public interface ShippingQuotePort {
    ShippingQuote quote(ShippingQuoteRequest request);
}
~~~

A controlled roadmap:

| Milestone | Library | Consumer |
|---|---|---|
| Release 3.5 | Add `ShippingQuotePort` and new data types | Consumers trial integrating the new API |
| Release 3.6 | Mark `ShippingRateProvider.quote(Order)` deprecated; provide a bridge if semantics allow | Consumers migrate module by module |
| Migration window | Keep both paths, run contract and regression tests | Verify data, currency, and equivalent outcomes |
| Release 4.0 | Remove old API | Consumers have moved to the new port |
| Post-EOL | Drop support for old major per policy | Remaining apps must upgrade or accept risk |

The bridge must not fabricate destinations or package details from `Order` if data is incomplete. If the new API needs information the old API does not supply, consumers must migrate to the new contract before receiving full semantics.

## 15. Common Mistakes

- **Changing contracts without cataloging consumers:** overlooking applications or jobs still using the old API.
- **Assuming every additive change is compatible:** new enums, default methods, or semantics can break old consumers.
- **Checking only source compatibility:** compiled apps can hit binary or behavioral failures.
- **Deprecating without a replacement API:** consumers know to stop using it, not what to move to.
- **No EOL milestone:** legacy paths linger indefinitely and raise maintenance burdens.
- **Removing an API immediately after warning:** consumers lack enough time to upgrade and test.
- **Maintaining two copies of logic:** old and new APIs can diverge in results.
- **Using default methods to mask contract changes:** code compiles, yet default behavior may be wrong.
- **Testing only the provider:** fails to detect real consumer incompatibilities.
- **Ignoring transitive dependencies:** runtime may load a different library version than expected.
- **Writing overly vague release notes:** consumers do not realize a change affects them.
- **Extending support without an owner:** exceptions have no end point.

## 16. Process for Planning a Contract Change

When needing to change or deprecate an API, follow this sequence:

1. **Identify affected contracts:** list relevant source, binary, behavioral, data, protocol, and operational contracts.
2. **Inventory consumers:** identify versions in use, owners, criticality, and deployment schedules.
3. **Classify changes:** determine compatible, incompatible, or semantic changes.
4. **Choose a versioning strategy:** decide patch, minor, or major per published policy.
5. **Design replacement APIs:** keep contracts small, express real needs, and avoid leaking implementation.
6. **Plan the expand phase:** add new APIs/schemas and retain old paths if needed.
7. **Publish deprecation:** state rationale, replacement examples, version, and planned EOL milestone.
8. **Provide migration support:** adapters, facades, migration guides, release notes, and assistance for key consumers.
9. **Test compatibility:** run API compatibility, compile tests, contract tests, regression, and integration tests.
10. **Track migration progress:** record upgraded consumers, blockers, and time-bounded exceptions.
11. **Verify removal conditions:** check usage, ownership, and rollback capability.
12. **Contract and release:** remove old APIs at the announced major/version, update docs, and end support on schedule.

## 17. Checklist

- [ ] Have all affected contract types been identified, not just Java signatures?
- [ ] Have consumers and accountable owners been inventoried?
- [ ] Have source, binary, behavioral, and schema compatibility been classified?
- [ ] Does the release version accurately reflect the level of compatibility?
- [ ] Does the new API have clear semantics without leaking implementation?
- [ ] Does the old API have a deprecation notice and concrete replacement path?
- [ ] Does the migration guide include before/after examples and configuration guidance?
- [ ] Are deprecation, migration window, EOL, and removal milestones defined?
- [ ] Do transition adapters/facades avoid creating two divergent copies of logic?
- [ ] Are appropriate provider, consumer, binary, schema, and behavioral tests in place?
- [ ] Have the dependency tree and transitive versions been checked?
- [ ] Do critical consumers have upgrade plans and owners?
- [ ] Do support exceptions have a rationale, owner, and review deadline?
- [ ] Is the API removed only after compatibility and notification conditions are met?

Planning contract changes and deprecations lets a library evolve without forcing every consumer to change simultaneously. Consumer inventories, compatibility classification, versioning, deprecation, and migration windows create a predictable roadmap. When new APIs are introduced first, consumers are tested and supported through transition, and old APIs are removed only under published conditions, the system preserves clear collaboration boundaries and reduces cascading change risk.
