# Distinguishing Public API Dependencies from Implementation Dependencies

A module often uses another library or component to do its work. However, not every class, package, or internal detail of a library should become part of the contract that consumers must know about. A **public API dependency** is a dependency on the types and behaviors that the provider intentionally publishes, documents, and supports for consumers. An **implementation dependency** is a dependency on how the library performs its work internally, such as concrete classes, data structures, auxiliary libraries, or runtime details that may change.

When consumers depend on a stable public API, the provider can change the implementation with minimal impact on consumers. When consumers directly use implementation classes or types from an auxiliary library, internal decisions have leaked across the boundary and become an implicit contract. A library upgrade can then force many modules to modify code, update configuration, or release in lockstep.

In loose-coupling design, it is necessary to clearly determine which parts form the supported contract and which parts are implementation choices. This helps control cascading impacts when upgrading a library, swapping a provider, or refactoring internally, while keeping the API surface small and meaningful.

After this lesson, learners can distinguish public API from implementation details, identify implementation dependencies exposed through signatures and data types, organize library boundaries, assess compatibility scope when upgrading versions, and test consumers through the supported contract.

## 1. Public API as a Collaboration Contract

An API (*Application Programming Interface*) is the set of interaction points that one component provides to another. An API may include:

- Published data types, interfaces, classes, records, and enums.
- Constructors, methods, properties, constants, and events.
- Input/output rules, exceptions, and observable state.
- Protocols, schemas, or endpoints if the component is accessed over the network.
- An SPI (*Service Provider Interface*) allowing another party to provide an implementation under a defined contract.

A good public API describes what consumers are allowed to rely on. It needs to clarify method semantics, preconditions/postconditions, nullability, thread safety, resource ownership, possible errors, and important limitations.

**Syntactic publicity does not automatically equate to a supported contract.** A Java class with the `public` modifier might simply be an internal helper class exposed due to package structure or technical constraints. The provider must clearly specify which packages/modules belong to the supported API, which documentation forms the contract, and which compatibility policy applies to which parts.

## 2. What Is an Implementation Detail?

An implementation detail is an internal decision that helps the API fulfill its promised behavior. For example:

- A `CustomerRepository` API is currently implemented using JDBC, but could switch to JPA or a remote storage service.
- A search method currently uses `HashMap`, but could switch to a distributed cache.
- A payment client uses vendor A's SDK, but could switch to vendor B.
- A library uses an internal thread pool, retry helper, or JSON parser.
- Table structures, column names, indexing algorithms, or the call order of private functions.
- Internal package organization, package-private classes, or adapter classes outside the supported API.

The implementation can change as long as the public behavior and promised guarantees are preserved. If consumers directly access these details, they are no longer truly internal to those consumers.

## 3. Example: Depending on Concrete Types Instead of a Contract

Suppose a storage library provides an API to find customers:

```java
public final class CustomerStore {
    public HashMap<String, CustomerRow> loadCustomers() {
        // Current implementation reads data and creates a HashMap.
        return new HashMap<>();
    }
}
```

The consumer calls the API and depends directly on `HashMap` and `CustomerRow`:

```java
CustomerStore store = new CustomerStore();
HashMap<String, CustomerRow> rows = store.loadCustomers();
```

If the library wants to switch to returning paginated data, using a cache, or mapping to another type, the public signature must change. Consumers might be calling `CustomerRow`-specific methods, mutating the map, or assuming data always resides in memory.

A need-oriented contract can be designed as follows:

```java
public interface CustomerDirectory {
    Optional<Customer> findById(CustomerId id);
}

public record CustomerId(String value) {}

public record Customer(String id, String displayName) {}
```

The consumer only knows the promised operations and data types. The implementation can use a `HashMap`, database, cache, or remote API call without forcing the consumer to know how data is stored.

The key is not always using an interface instead of a class. The key is that the API only exposes the concepts the consumer needs, without leaking implementation structures that the provider needs the freedom to change.

## 4. Distinguishing Public API from the `public` Modifier in Java

Java has language access levels such as `private`, package-private, `protected`, and `public`. They control accessibility from source code, but do not on their own determine a library's API support policy.

| Access level | Primary scope | Meaning in library design |
|---|---|---|
| `private` | Inside the declaring class | Suitable for internal details that need to be hidden |
| Package-private | Classes in the same package | Useful for internal collaboration; not a regular API accessed from other packages |
| `protected` | Same package and subclasses per Java rules | Expands the inheritance surface; can create a contract with subclasses |
| `public` | Accessible from eligible code | May be public API, but needs confirmation that it is documented and supported |

If a library marks an implementation class as `public` so a framework can instantiate it or to serve an internal structure, that does not necessarily mean consumers are encouraged to depend on it. Documentation and compatibility policies must specify which APIs are supported.

### 4.1. Java Platform Module System

With the Java Platform Module System (JPMS), a module can declare exported packages:

```java
module com.example.customer {
    exports com.example.customer.api;
}
```

The `com.example.customer.api` package is exported for other modules to access according to module rules. Unexported packages can keep internal implementations hidden from regular consumer modules. If access must be restricted to a specific module, qualified exports can be used.

`exports` does not create a compatibility policy by itself, but it helps express module boundaries at the system level. Public classes in unexported packages do not automatically become broadly accessible APIs for all other modules.

## 5. Implementation Dependencies Can Leak Through API Signatures

An API may look small yet still leak implementation through parameter types, return types, exceptions, or annotations.

| Leak pattern | Example | Impact |
|---|---|---|
| Returning concrete collection classes | `HashMap<String, Row>` | Consumers depend on map structure and mutability |
| Returning ORM entities | `HibernateCustomerEntity` | Consumers depend on ORM and schema mapping |
| Accepting vendor SDK types | `StripeRequest` in a business API | Consumers become coupled to the payment provider |
| Throwing internal library exceptions | `InternalPoolException` | Consumers must know the implementation's error mechanism |
| Requiring framework annotations | `@FrameworkManaged` on consumer classes | Consumers depend on the framework or runtime mechanism |
| Returning concrete implementations | `DefaultCustomerDirectory` | Consumers may call methods outside the needed contract |
| Exposing internal configuration fields | `internalCacheSize` | Consumers depend on an operational choice that may change |

When designing an API, examine every type appearing in signatures and behavioral contracts. If a type belongs to another library, consumers will have to include that library on their compile classpath and accept its compatibility scope.

## 6. Distinguishing Compile-Time Dependencies from Runtime Dependencies

A dependency can appear at multiple stages:

- **Compile-time:** consumer source code needs types or methods of the dependency to compile.
- **Runtime:** the application needs the library to execute, even if consumer source code does not use its types directly.
- **Test-time:** the library is only needed to run tests, mocks, fixtures, or test engines.
- **Build-time/tooling:** plugins or processors used during the build, not necessarily included in the runtime artifact.

If a type from an auxiliary library appears in the public API, consumers usually need that dependency on their compile classpath. When the library only uses the dependency internally in its implementation, consumers should not have to compile directly against that dependency.

### 6.1. Gradle Java Library Example

With the `java-library` plugin, `api` and `implementation` express how dependencies are exposed to consumers:

```kotlin
plugins {
    `java-library`
}

dependencies {
    api("com.example:customer-contract:2.1.0")
    implementation("org.postgresql:postgresql:42.7.4")
}
```

In this example:

- `customer-contract` can be declared as `api` if its types appear in the public API that consumers need to compile against.
- The PostgreSQL driver is an implementation detail if only an internal repository uses it; in that case, `implementation` avoids placing the driver on the consumer's compile classpath as an API dependency.
- An `implementation` dependency may still be required at runtime and is handled by Gradle in the runtime classpath under the appropriate configuration.

Do not choose `api` simply because a library is heavily used or important. Choose based on whether consumers need the dependency's types to compile against the public API.

### 6.2. Maven and Dependency Transitivity

In Maven, dependency scopes and module structure affect which dependencies are propagated to consumers. `compile` dependencies are typically transitive; scopes such as `runtime`, `provided`, and `test` behave differently. Maven has no direct equivalent to Gradle Java Library's `api`/`implementation` configurations.

When publishing a Maven artifact, examine the published POM, transitive dependencies, and types appearing in public API signatures. If consumers need a library to compile because a public signature uses its types, that dependency must be provided appropriately for the consumer's compile classpath.

## 7. Separating Implementations with Adapters

When integrating external libraries, an adapter can keep dependencies on vendor APIs on the infrastructure side. The business module defines contracts according to its own needs.

```java
// Contract owned by the business module.
public interface PaymentGateway {
    PaymentOutcome charge(PaymentCommand command);
}

public record PaymentCommand(String orderId, long amountInVnd) {}

public record PaymentOutcome(boolean approved, String reference) {}
```

The adapter knows the concrete SDK:

```java
final class VendorPaymentAdapter implements PaymentGateway {
    private final VendorSdkClient client;

    VendorPaymentAdapter(VendorSdkClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome charge(PaymentCommand command) {
        VendorResponse response = client.createCharge(
            new VendorRequest(command.orderId(), command.amountInVnd())
        );
        return new PaymentOutcome(
            response.isApproved(),
            response.transactionReference()
        );
    }
}
```

The business service receives `PaymentGateway` via its constructor. It does not need to import `VendorSdkClient`, `VendorRequest`, or `VendorResponse`.

```mermaid
flowchart LR
    U[Use Case / Policy] -->|depends on| P[PaymentGateway]
    A[VendorPaymentAdapter] -->|implements| P
    A --> V[Vendor SDK]
    C[Composition Root] -->|inject| U
    C -->|creates| A
```

An adapter does not make the vendor dependency disappear; it isolates that dependency inside a module responsible for translation. When swapping providers, the adapter and configuration can change while the business contract remains intact.

## 8. Separating API from Implementation Within Your Own Library

When building a library, packages can be organized into clear parts:

```text
com.example.catalog.api
  CustomerDirectory.java
  Customer.java
  CustomerId.java

com.example.catalog.internal
  DefaultCustomerDirectory.java
  JdbcCustomerStore.java
  CustomerRowMapper.java

com.example.catalog.bootstrap
  CatalogFactory.java
```

The `api` package contains the types supported for consumers. The `internal` package contains implementations that may change. `CatalogFactory` can provide a way to create objects without forcing consumers to instantiate internal classes themselves.

A factory might look like this:

```java
public final class CatalogFactory {
    private CatalogFactory() {}

    public static CustomerDirectory create(CatalogConfig config) {
        // Select and assemble the internal implementation.
        return new DefaultCustomerDirectory(config);
    }
}
```

Consumers only need to know `CatalogFactory`, `CatalogConfig`, and `CustomerDirectory`. If the library later replaces `DefaultCustomerDirectory` with another implementation, consumers do not have to change their imports.

If using JPMS, you can export the `api` package and not export `internal`. Without a module system, package naming, visibility, and documentation conventions can express boundaries, though it should be understood that Java package-private does not prevent all forms of reflection access in every environment.

## 9. Public APIs Should Be Small and Stable

Every published method, type, constructor, exception, and annotation can become something consumers rely on. The wider the API, the harder it becomes for the provider to make internal changes.

An API should:

- Only expose behaviors consumers need.
- Use meaningful domain data types or stable shared contracts.
- Avoid returning mutable collections or concrete implementations without reason.
- Not expose ORM entities, SDK classes, or internal cache structures.
- Clearly document exceptions, nullability, thread safety, and resource ownership.
- Limit `protected` extension points if supported inheritance is not needed.
- Provide factories or builders when implementation creation needs control.
- Separate the API for consumers from the SPI for providers if requirements differ.

Do not hide a needed type to the point where consumers cannot work effectively. The goal is to publish just the necessary contract and keep everything else changeable.

## 10. Depending on an API Still Carries Compatibility Risks

Being public API does not mean it never changes. A provider can release a new version with breaking changes, but needs clear policies and signals.

Changes that can affect consumers:

- Removing or renaming methods, classes, fields, or packages.
- Changing parameter types or return types.
- Narrowing visibility or changing constructors.
- Changing exceptions or error semantics.
- Changing default behavior, processing order, or thread-safety guarantees.
- Changing schemas or semantics of remote messages/APIs.
- Upgrading a public dependency that transitively changes the API.

Therefore, it is necessary to distinguish **source compatibility**, **binary compatibility**, and **behavioral compatibility**:

- Source compatibility: consumers can recompile against the new version without modifying source code.
- Binary compatibility: previously compiled bytecode still links and runs with the new version within the supported environment.
- Behavioral compatibility: observable behavior still satisfies the published contract and expectations.

A change can preserve source compatibility while breaking behavioral compatibility—for example, changing a default timeout or altering error handling. Compatibility checks must evaluate both the formal API and behavior.

## 11. Semantic Versioning and Version Upgrade Policies

Semantic Versioning (SemVer) typically uses the format `MAJOR.MINOR.PATCH`:

- PATCH: backward-compatible bug fixes per the versioning policy.
- MINOR: backward-compatible new functionality.
- MAJOR: changes that may break compatibility.

SemVer is useful when the provider clearly defines the public API and adheres to published rules. It does not protect consumers if implementation details are used as an implicit API, or if the provider does not apply SemVer policy consistently.

For example, consumers using `CustomerDirectory` and `Customer` in the API package can expect compatible changes within the same major version per library commitments. If a consumer imports `com.example.catalog.internal.DefaultCustomerDirectory`, the provider may change or remove this class without considering it a breaking change to the supported API.

When upgrading a version:

1. Read the release notes and migration guide.
2. Check public API changes and transitive dependencies.
3. Run consumer compilation/tests against the new version.
4. Run contract and integration tests for adapters.
5. Evaluate behavioral, configuration, timeout, and security changes.
6. Deploy by environment or canary if the impact level warrants it.

## 12. Signs That a Consumer Depends on Implementation

When reviewing source code, look for:

- Imports of packages named `internal`, `impl`, `legacy`, `vendor`, or undocumented packages.
- Module public signatures containing classes from an ORM, SDK, or auxiliary library.
- Consumers casting from an interface to a concrete implementation to call extra methods.
- Consumers using reflection to access private fields or methods.
- Consumers relying on collection iteration order even though the contract does not guarantee it.
- Consumers assuming an internal cache, thread pool, or data structure.
- Consumers catching implementation-specific exceptions instead of contract-published errors.
- Consumers accessing public classes marked internal/unsupported or left undocumented by the provider.

Not every import of a vendor package is wrong. Boundary adapters may need to import the SDK. The issue is whether that dependency spreads into business modules and unrelated consumers.

## 13. Example: Collection APIs and Implementation Evolvability

Suppose a public API returns `ArrayList<Customer>`:

```java
public ArrayList<Customer> findActiveCustomers() {
    return new ArrayList<>(loadFromDatabase());
}
```

Consumers may rely on `ArrayList` methods, mutate the returned list, or assume data is always fully materialized. If the provider wants to switch to lazy paging or streaming, both the signature and behavior must change.

The API can return a more appropriate abstraction:

```java
public List<Customer> findActiveCustomers() {
    return List.copyOf(loadFromDatabase());
}
```

If datasets are large, a paginated API or `Stream` might be more appropriate, but semantics regarding resource ownership, query timing, and stream closing must be published. Switching from a collection to a stream is not automatically a backward-compatible change; it is a contract change requiring proper migration.

Do not replace `ArrayList` with `List` just because an interface is more abstract if consumers genuinely need mutable list semantics. Design around the behavior to be guaranteed, not the slogan "everything must be an interface".

## 14. Testing the Public Contract

Consumers should test the behavior promised by the API rather than implementation details.

### 14.1. Contract Tests for the API

A test suite can run against multiple implementations of `CustomerDirectory`:

```java
static void customerDirectoryContract(CustomerDirectory directory) {
    CustomerId id = new CustomerId("customer-42");
    Optional<Customer> found = directory.findById(id);

    if (found.isPresent()) {
        if (!id.value().equals(found.get().id())) {
            throw new AssertionError("Returned ID must match the request");
        }
    }
}
```

Running the same contract tests against an in-memory implementation, a JDBC implementation, and a remote adapter verifies they conform to the same contract. Tests should verify promised semantics such as not-found, transient errors, consistency, and resource ownership.

### 14.2. Testing Consumers Through the API

Consumer tests should instantiate services with interfaces and fakes without importing provider internal classes. If tests only pass when using `DefaultCustomerDirectory`, the consumer may depend on the implementation more than necessary.

### 14.3. Version Compatibility Testing

When upgrading a library, run consumer tests against the new version. Binary compatibility or API diff tools can be added if the library is used by many modules. Contract tests do not fully replace integration tests, but they help detect behavioral changes at boundaries.

## 15. Cases Where Direct Implementation Dependencies Are Warranted

Not every implementation dependency needs to be eliminated. An adapter or infrastructure module must know the implementation it integrates. An application may directly select a concrete implementation at the composition root.

A direct dependency can be reasonable when:

- The consumer itself is the composition root responsible for selecting implementations.
- The implementation is an internal detail of the same module and does not leak through other contracts.
- The library's API is explicitly designed for consumers to extend via subclassing or a specific SPI.
- There is no realistic likelihood of replacement, and adding an abstraction only creates indirection.

Even when accepting an implementation dependency, keep it at a narrow boundary, document the rationale, and avoid letting its types spread across multiple modules.

## 16. Process for Reviewing a Library's Dependencies

When adding or upgrading a library version, follow this sequence:

1. **Determine the usage purpose.** What behavior does the module need from the library?
2. **Find the supported API.** Read the provider's documentation, package/module exports, and compatibility policy.
3. **Review signatures.** Check whether parameter types, return types, exceptions, and annotations leak other dependencies.
4. **Classify the dependency.** Public API, implementation, runtime, test, or build-time.
5. **Place boundaries.** Use an adapter/facade/port if the library's types should not leak into business logic.
6. **Configure the build appropriately.** Choose `api` or `implementation` in Gradle Java Library; examine dependency scopes and POMs in Maven.
7. **Check compatibility.** Read release notes, version policies, and source/binary/behavioral changes.
8. **Test consumers.** Compile, unit, contract, and integration tests with the target version.
9. **Limit propagation scope.** Do not let implementation dependencies appear in public signatures or unrelated modules.
10. **Record decisions.** State which dependencies are supported, who owns adapters, and how to upgrade.

## 17. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating every `public` class as stable API | Consumers rely on internal classes with no guarantees | Define supported packages/types and document them |
| Returning ORM entities or SDK types from business APIs | Implementation dependencies spread across modules | Use contract types and map at adapters |
| Declaring `api` dependencies for every library | Consumer compile classpath bloats and coupling increases | Only export dependencies appearing in the public API |
| Using `implementation` for types needed in public signatures | Consumers may lack compile dependencies | Review API signatures and configure dependency exposure |
| Using internal classes for convenience | Library upgrades easily break consumers | Switch to supported APIs or isolate with adapters |
| Assuming SemVer protects all imports | Implementation details are outside SemVer guarantees | Rely only on supported APIs |
| Testing private/internal details | Tests break easily during refactoring even when behavior is unchanged | Test contracts and observable behavior |
| Creating abstractions for every class | Adds indirection with no value | Create abstractions at boundaries with real change |

## 18. Self-Assessment Checklist

- Is the consumer using documented APIs or implementation details?
- Do public signatures leak ORM entities, SDKs, exceptions, or auxiliary types?
- Are internal packages/modules directly imported by consumers?
- Is this dependency needed at compile-time, runtime, test-time, or build-time?
- Does the `api`/`implementation` configuration or dependency scope accurately reflect the contract?
- Can the implementation be swapped without modifying consumers?
- Does the API clearly publish behavior, errors, ownership, and compatibility policies?
- Do versioning and release notes describe breaking changes?
- Can contract tests run against multiple implementations?
- Are implementation dependencies confined within adapters or the owning module?

## Conclusion

A public API dependency is an intentional dependency on a documented and supported contract; an implementation dependency is a dependency on how a component fulfills that contract. When implementation types, ORMs, SDKs, or internal data structures leak through API signatures, consumers become tied to decisions the provider needs the freedom to change. Keep public APIs small, classify dependencies by compile/runtime stage, use adapters at boundaries, configure dependency exposure accurately, and test both contracts and version compatibility. As a result, libraries can evolve internally with fewer cascading impacts, while consumers only need to understand what the contract truly promises.
