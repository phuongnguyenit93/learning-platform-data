# Preventing Access to Internal Classes and Data Types

**Chapter:** Boundary Protection  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

A module may contain many classes supporting its implementation: repository adapters, mappers, persistence entities, helpers, vendor clients, and intermediate data types. Callers only need a few stable capabilities to collaborate with the module. If every class is declared `public`, any package can import and use them; over time, internal details become dependencies of external code. When renaming a class, altering a data structure, or swapping a library, changes can ripple across multiple modules.

**Boundary protection** means proactively restricting which classes, methods, and data types external code is allowed to access. Java provides access modifiers (`private`, package-private, `protected`, `public`), and the Java Platform Module System (JPMS) can restrict which packages are exported between modules. At the architectural level, package rules and architecture tests prevent modules from depending on internal implementations.

The goal is not to hide everything at all costs. A good boundary exposes the exact contracts callers need, keeps internal data types within their owning scope, and makes intentional extension points explicit. This lesson focuses on how to prevent access to internal classes and data types in Java/Spring applications, how to design public APIs, use package/module visibility, avoid leakage through method signatures, and verify boundaries with automated tools.

## 1. Why Restrict Access to Internal Classes?

Suppose a customer module has the structure:

```text
customer/
  api/
    CustomerController.java
    CustomerResponse.java
  application/
    CustomerService.java
    CustomerMapper.java
  domain/
    Customer.java
    CustomerPolicy.java
  persistence/
    CustomerJpaEntity.java
    SpringDataCustomerRepository.java
    CustomerRepositoryAdapter.java
```

If every class is `public`, the order module can import `CustomerJpaEntity` to read data directly, the reporting module can call `CustomerMapper`, and another controller can use the internal `CustomerPolicy`. Callers start relying on structures the customer module never defined as a contract.

Consequences typically emerge when the module wants to change:

- changing a JPA entity or ORM relation forces edits in other modules;
- replacing a mapper or helper breaks compilation in external code;
- callers bypass use cases and access repository adapters directly;
- modules create multiple access paths to the same data, making business rules hard to control;
- tests and mocks start depending on implementation classes instead of public behavior;
- it becomes impossible to tell clearly which team owns a data type or is responsible for maintaining compatibility.

If only `CustomerQuery` and `CustomerRegistration` are exposed as stable entry points, the module can reorganize its persistence, mapping, and domain service classes without callers needing to know.

## 2. Access Modifiers in Java and Access Scopes

Java has four commonly used access levels. For class members, they determine where other code can reference that member. For top-level classes, only `public` or package-private is available; a top-level class cannot be declared `private` or `protected`.

| Modifier | Same Class | Same Package | Subclass in Another Package | Any Class in Another Package |
|---|---:|---:|---:|---:|
| `private` | Yes | No | Not directly | No |
| package-private (no modifier written) | Yes | Yes | No if different package | No |
| `protected` | Yes | Yes | Yes, subject to subclass access rules | No |
| `public` | Yes | Yes | Yes | Yes, if its enclosing type is also accessible |

`protected` has more detailed rules than the summary table shows: a subclass in another package may only access protected members in the subclass context under Java's reference-type rules. Do not use `protected` as a way to expose a broad API to all callers.

### 2.1. Using `private` for Details Inside a Class

Fields and helpers that serve only the implementation should usually be `private`:

```java
public final class Money {
    private final BigDecimal amount;
    private final Currency currency;

    public Money(BigDecimal amount, Currency currency) {
        this.amount = requireValidAmount(amount);
        this.currency = Objects.requireNonNull(currency);
    }

    public BigDecimal amount() {
        return amount;
    }

    public Currency currency() {
        return currency;
    }

    private static BigDecimal requireValidAmount(BigDecimal value) {
        if (value == null || value.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        return value;
    }
}
```

Callers can construct and read `Money` via its public constructor and accessors, but cannot mutate fields directly or call internal validation helpers. The class controls its own invariants.

### 2.2. Using Package-Private for Classes Serving Only One Package

If an implementation is only used within its package, there is no need to make it public:

```java
package com.example.customer.application;

final class CustomerMapper {
    CustomerResponse toResponse(Customer customer) {
        return new CustomerResponse(customer.id(), customer.name());
    }
}
```

`CustomerMapper` has no access modifier, so only code in package `com.example.customer.application` can reference it directly. Callers in other packages must go through the exposed API.

Package-private suits helpers, mappers, or small implementations whose lifecycle stays within one package. It does not create a strong security boundary and does not prevent all reflective access. When a module spans multiple packages or needs boundaries between independent modules, consider JPMS and architecture rules.

### 2.3. Using `protected` When Truly Designing an Inheritance Extension Point

`protected` allows subclasses to access members, so it establishes a commitment to inheriting classes. Unless you intentionally support extension via inheritance, prefer `private` or package-private. A `protected` method used by many subclasses can become an API that is hard to change, even when there are no callers outside the package.

### 2.4. Using `public` Only for Contracts Meant to Be Exposed

A `public` class or method should have a clear intended consumer. Before widening visibility, ask:

- Which callers need to use it?
- What capability do they need, and can they use it through another interface/facade?
- Are the data types in the signature stable and owned by the module?
- If the implementation changes, will callers have to change?

If there are no valid consumers, keeping narrower visibility reduces the surface area of change.

## 3. A Public Class Does Not Mean All Its Types Make a Good API

A class can be declared `public` yet still leak internal types through method signatures. Callers depend on every type appearing in the contract: parameters, return values, generic types, superclasses, interfaces, annotations, and exceptions.

Example:

```java
public class CustomerService {
    public CustomerJpaEntity find(UUID id) {
        // persistence query implementation
    }

    public Page<CustomerJpaEntity> search(Pageable pageable) {
        // implementation using Spring Data
    }
}
```

Even though `CustomerService` is the sole entry point, callers still depend on `CustomerJpaEntity`, `Page`, and `Pageable`. Changing the ORM or pagination approach can force callers to change.

The contract should expose types owned by the module:

```java
public record CustomerView(UUID id, String displayName) {}

public record CustomerPageRequest(int page, int size) {}

public record CustomerPage(
    List<CustomerView> items,
    int page,
    int size,
    long totalItems
) {}

public interface CustomerQuery {
    Optional<CustomerView> findById(UUID id);
    CustomerPage search(CustomerPageRequest request);
}
```

The implementation can use Spring Data internally:

```java
final class CustomerQueryService implements CustomerQuery {
    private final SpringDataCustomerRepository repository;

    CustomerQueryService(SpringDataCustomerRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<CustomerView> findById(UUID id) {
        return repository.findById(id).map(entity ->
            new CustomerView(entity.getId(), entity.getName())
        );
    }

    @Override
    public CustomerPage search(CustomerPageRequest request) {
        var pageable = PageRequest.of(request.page(), request.size());
        var result = repository.findAll(pageable);
        var items = result.getContent().stream()
            .map(entity -> new CustomerView(entity.getId(), entity.getName()))
            .toList();
        return new CustomerPage(
            items, result.getNumber(), result.getSize(), result.getTotalElements()
        );
    }
}
```

Callers only know `CustomerQuery`, `CustomerView`, and `CustomerPage`. The JPA entity, Spring Data repository, and `Pageable` remain inside the implementation. The example omits validation, sort allowlists, and error handling; those rules should be exposed according to actual needs.

## 4. Places Where Internal Types Are Often Accidentally Exposed

Reviewing a public API does not stop at direct return types. Internal types can leak in many places.

| Location | Leakage Sign | Protection |
|---|---|---|
| Method parameters | Accepts `HttpServletRequest`, `EntityManager`, SDK requests | Accept application types or boundary DTOs |
| Return values | Returns JPA entities, ORM proxies, or SDK responses | Return public results/DTOs |
| Generic types | `List<InternalEntity>`, `Page<ProviderObject>` | Use collections containing stable public types |
| Exceptions | Throws `SQLException`, `SdkException` across ports | Map to the module's error contract |
| Superclass/interface | Public class extends framework class or implements unneeded SPI | Expose interfaces owned by the module |
| Fields/constructors | Public constructor requires concrete implementation | Use factories or constructors accepting ports |
| Annotations | Domain/API models carry unnecessary ORM/serialization annotations | Place annotations on adapter models |
| Callbacks/functional types | Exposes callbacks containing internal or SDK types | Define callbacks/results per the application contract |
| Events/schemas | Emits internal objects or database rows | Create separate, versioned event contracts |

An internal type may not appear in JSON yet still leak through the compile-time API. Conversely, a package-private class can still have its data exposed if a controller serializes it via reflection or an adapter creates JSON without checks. You must protect both source-code access and data exposed at runtime.

## 5. Organizing Packages and Modules Around Boundaries

Java packages help group classes with related responsibilities and provide package-private visibility. However, package names like `internal`, `impl`, or `private` do not by themselves stop other code from importing a `public` class on the classpath.

### 5.1. Keeping Implementations in Owning Packages

For example, a module can be organized as:

```text
com.example.customer
  api/
    CustomerQuery.java
    CustomerView.java
    CustomerRegistration.java
  application/
    CustomerQueryService.java
    CustomerRegistrationService.java
    CustomerMapper.java
  domain/
    Customer.java
    CustomerPolicy.java
  persistence/
    CustomerJpaEntity.java
    SpringDataCustomerRepository.java
    CustomerRepositoryAdapter.java
```

Classes used only internally within a package should be package-private whenever feasible. If a persistence framework requires entities to have certain visibility or constructors, satisfy those requirements while keeping the persistence package unexported across the module boundary. Entity visibility and another module's ability to access the entity are two separate concerns.

### 5.2. Not Using Packages as Fake Boundaries

If `com.example.customer.persistence.CustomerJpaEntity` is `public` and the application runs on a standard classpath, other modules can import it. Naming a folder `internal` does not alter compiler access rules.

To enforce boundaries at compile time between independent Java modules, use JPMS or separate build artifacts/modules. If not using JPMS yet, architecture tests and module dependency rules act as an extra layer of protection.

### 5.3. Exposing Only Required Packages

A module can contain many internal packages, but only a few packages are considered API. Avoid exporting an entire package just for convenient access to one implementation. If callers need a capability, create a public facade or port in the API package instead of opening the whole persistence package.

## 6. Using the Java Platform Module System to Control Package Exports

JPMS (since Java 9) lets a named module declare which packages other modules can access via `exports`. A public class in an unexported package does not become a compile-time API for other modules merely because its modifier is `public`.

Example `module-info.java`:

```java
module com.example.customer {
    exports com.example.customer.api;

    requires java.sql;
    requires spring.context;
    requires spring.data.jpa;

    opens com.example.customer.persistence to org.hibernate.orm.core;
}
```

In this example, the module exposes package `com.example.customer.api`. The `application`, `domain`, and `persistence` packages are not exported, so code in other modules cannot compile-time import public classes in those packages under JPMS.

`opens` serves a different purpose than `exports`:

- `exports` allows other modules to access public types and public members of the package according to JPMS rules;
- `opens` allows deep reflective access into the package, often needed for frameworks such as ORMs or serializers.

`opens` does not turn a package into a compile-time public API. If a framework needs reflection to instantiate entities or read fields, open the package selectively to the corresponding framework module rather than opening the entire module.

### 6.1. Qualified Exports

When a package only needs to be exposed to a designated module, use a qualified export:

```java
exports com.example.customer.spi to com.example.reporting;
```

This is a way to restrict specific consumers in a JPMS-based system. However, it creates an intentional dependency relationship with the named module; if the number of consumers grows or changes frequently, consider a general API instead of an ever-growing export list.

### 6.2. Being Careful with `requires transitive`

`requires transitive` makes a module's dependency readable indirectly by dependent modules. It is useful when types from that dependency genuinely appear in the public API and consumers need to read those types. However, if used merely to fix compile errors caused by accidentally letting library types leak into public signatures, it can amplify dependency leakage.

Before declaring `requires transitive`, check whether the dependency's types truly belong to the contract being exposed or should be converted into module-owned types.

### 6.3. JPMS Does Not Replace Application Security

Module access control governs class accessibility at the Java runtime/compiler level. It does not replace authentication, authorization, or filtering returned data. A `public` API must still check caller permissions; an unexported package is not a mechanism for protecting data from anyone with process operation or memory access privileges.

## 7. Applying Boundaries in Spring Applications

Spring DI helps wire implementations to abstractions, but if every class is made public and injected directly, modules can still leak details.

### 7.1. Injecting Ports Instead of Concrete Implementations

Application services should depend on interfaces tailored to their needs:

```java
public interface CustomerRepository {
    Optional<Customer> findById(UUID id);
    Customer save(Customer customer);
}
```

The implementation can be a package-private class in the persistence package:

```java
@Repository
class JpaCustomerRepositoryAdapter implements CustomerRepository {
    private final SpringDataCustomerRepository repository;

    JpaCustomerRepositoryAdapter(SpringDataCustomerRepository repository) {
        this.repository = repository;
    }

    // mapping and persistence operations go here
}
```

Spring can instantiate the bean from components scanned under suitable configuration, even though the implementation is not exposed as a Java API to other modules. Callers inject `CustomerRepository`, not `JpaCustomerRepositoryAdapter`.

### 7.2. Exposing Beans by Interface When They Are Module Contracts

In configuration, declare beans using the abstraction type:

```java
@Configuration
class CustomerPersistenceConfiguration {
    @Bean
    CustomerRepository customerRepository(
        SpringDataCustomerRepository springDataRepository
    ) {
        return new JpaCustomerRepositoryAdapter(springDataRepository);
    }
}
```

Configuration is the composition point: it knows the concrete implementation to instantiate the object, then exposes the port to the rest of the system. Callers never need to know the `JpaCustomerRepositoryAdapter` class.

In a single-module Spring application, component scanning and DI do not automatically create compile-time module boundaries. A `public` class can still be imported directly by other code. Combine package visibility, JPMS/build modules, or architecture tests when stricter enforcement is needed.

### 7.3. Keeping Framework Types Out of Domain APIs

Controllers can use `ResponseEntity`, `Pageable`, `MultipartFile`, or `HttpServletRequest` in the web adapter. The application/domain layer should accept application types if it needs to operate independently of Spring Web. Likewise, JPA entities and `JpaRepository` should be kept inside the persistence adapter.

## 8. Using Facades and Narrow APIs to Restrict Access

A module does not need to expose all its use cases and entities. It can provide a facade with only the required operations:

```java
public interface CustomerRegistration {
    RegisteredCustomer register(RegisterCustomerRequest request);
}

public record RegisterCustomerRequest(String name, String email) {}

public record RegisteredCustomer(UUID id, String displayName) {}
```

Callers can only register customers through this contract. Internal operations like `rebuildSearchIndex()`, `loadJpaEntity()`, or `resetRiskScore()` should not appear in the facade if callers are not allowed to invoke them.

Narrow APIs provide several benefits:

- limit the number of behaviors callers can depend on;
- reduce the risk of bypassing business rules;
- simplify documentation, versioning, and testing;
- allow the module to change helpers, mappers, and persistence implementations;
- establish clear ownership when contracts need changes.

However, avoid creating one giant facade holding dozens of unrelated operations. Split APIs by capability or use case so callers receive only the access they need.

## 9. Distinguishing Access Control from Data Encapsulation

Preventing other code from importing a class is part of encapsulation, but data can still leak through other paths:

- serializers automatically reading getters;
- logs printing entire objects;
- debuggers or reflection accessing fields;
- `toString()` printing sensitive information;
- exceptions containing payloads or configuration;
- returned DTOs containing internal fields;
- events publishing entire entities.

For instance, `CustomerJpaEntity` might not be exported via JPMS, yet a controller can still serialize the entity to JSON if the controller resides in the module and calls an internal repository. Therefore, you must control both code access and runtime data crossing boundaries.

### 9.1. Exposing Data via an Allowlist

Response DTOs should explicitly list the fields callers are permitted to receive:

```java
public record CustomerProfileResponse(
    UUID id,
    String displayName,
    String contactEmail
) {}
```

Do not return entities or use automatic mappers that copy every field unchecked. Adding an internal field to an entity must not alter the JSON response.

### 9.2. Do Not Rely on Visibility for Business Authorization

`private` does not replace authorization. A `public` method can be completely safe if it checks permissions and exposes only appropriate data; a package-private method can still perform dangerous operations if called from code in the same package without checks. Class access is a structural decision; business authorization is a security decision and must be checked separately.

## 10. Checking and Preventing Dependencies on Internal Classes

Naming conventions and code reviews help, but are insufficient in large codebases. Architecture tests can automatically check package dependencies.

### 10.1. ArchUnit Forbidding Other Modules from Depending on Persistence Packages

Example:

```java
@AnalyzeClasses(packages = "com.example")
class ModuleBoundaryTest {
    @ArchTest
    static final ArchRule customer_persistence_is_internal =
        noClasses()
            .that().resideOutsideOfPackage("com.example.customer.persistence..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.example.customer.persistence..");

    @ArchTest
    static final ArchRule customer_domain_has_no_spring_dependency =
        noClasses()
            .that().resideInAPackage("com.example.customer.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("org.springframework..", "jakarta.persistence..");
}
```

The first rule stops code outside the persistence package from importing persistence classes. The second rule keeps domain independent of Spring and JPA. Remember to add the ArchUnit dependency, static imports, and adjust packages for your project. If domain and JPA entities are intentionally shared in a simple application, the second rule should be narrowed or replaced with a rule fitting the chosen architecture.

### 10.2. Checking Public API Signatures

Beyond package dependencies, you can inspect the public signatures of module APIs to detect internal-package or external-dependency types appearing in:

- parameters and return types;
- generic arguments;
- superclasses and implemented interfaces;
- declared or exposed exceptions;
- annotations required by callers.

For libraries published to external consumers, API compatibility tools can save a snapshot of the public API and warn when a change unintentionally widens or breaks the API.

### 10.3. Checking the Module Graph

For JPMS projects, the build should confirm that modules export only designated packages and have no unintended `requires transitive`. Adding a package to `exports` should be reviewed as an API change, not a harmless configuration edit.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Making every class `public` for convenience | Wide API surface, hard to change | Use the narrowest visibility that satisfies consumers |
| Naming a package `internal` and assuming it is protected | Public classes can still be imported on the classpath | Use JPMS, module rules, or architecture tests |
| Public service returns a JPA entity | Callers depend on schema and ORM | Return module-owned DTOs/results |
| Public interface uses SDK types in signatures | Dependencies still leak through the port | Define neutral types per application needs |
| Using `protected` for all helpers | External subclasses can depend on details | Open `protected` extension points only intentionally |
| Exporting the whole persistence package for framework use | Callers can access implementations | Distinguish `exports` from `opens`; open reflection only as needed |
| Using reflection to access internal classes | Bypasses designed boundaries and increases coupling | Use public contracts or published extension points |
| Treating package-private as data security | Data can still be serialized/logged at runtime | Control DTOs, serialization, authorization, and logging |
| Creating an overly broad facade | Facade becomes a shared dependency hub | Split by capability and caller |

## 12. Process for Protecting Internal Classes and Data Types

When designing a new module or narrowing one currently accessed directly, follow these steps:

1. **List consumers.** Identify which modules are importing classes or data types from the protected module.
2. **Classify classes.** Label public APIs, domain models, implementations, mappers, persistence models, and helpers.
3. **Choose minimal visibility.** Use `private` for intra-class details, package-private for same-package implementations, `protected` for intentional extension points, and `public` only for genuinely needed APIs.
4. **Design stable signatures.** Keep entities, SDKs, framework types, or internal exceptions out of public contracts.
5. **Separate packages and modules.** Keep implementations in owning packages; consider JPMS or separate build modules when compile-time enforcement is needed.
6. **Expose narrow APIs.** Use ports, facades, and DTOs aligned with the capabilities consumers need.
7. **Configure frameworks in adapters.** Use Spring DI to wire implementations, opening reflection only on packages required by frameworks.
8. **Protect data at runtime.** Control serialization, logging, event payloads, and authorization independently of access modifiers.
9. **Automate architectural checks.** Add ArchUnit/module/API compatibility tests to prevent internal dependencies from reappearing.
10. **Migrate consumers safely.** Replace internal imports with public contracts, monitor consumers, and only then narrow or remove old APIs.

During reviews, ask: *Does the caller truly need to access this class? Which types in the signature will force callers to change if the implementation changes? Is this package exported for consumers or merely because a framework needs reflection?* Those questions distinguish intentional APIs from accidentally exposed details.

## 13. Conclusion

Restricting access to internal classes and data types helps modules retain control over implementations and reduces the dependencies callers can create. Java access modifiers limit scope within classes/packages; JPMS controls exported packages between named modules; facades, ports, and DTOs form narrow contracts; architecture tests catch violations as the codebase grows.

Expose only the capabilities callers need, keep entities, mappers, repository adapters, and SDK types inside owning boundaries, and inspect both API signatures and runtime serialized data. Access control does not replace authorization, and package naming does not create module boundaries on its own. When visibility, module graphs, and contracts are designed intentionally, implementations can change with minimal rippling edits to consumers.
