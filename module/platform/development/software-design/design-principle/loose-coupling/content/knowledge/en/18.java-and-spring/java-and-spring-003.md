# Separating Public Data Types from Entities and Implementation Classes

**Chapter:** Java and Spring  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

The examples use Java 17 or higher (records and text blocks) along with Spring Boot 3/Jakarta APIs. With Spring Boot 2, the corresponding validation and persistence packages may use the `javax` namespace; adjust according to the project version. Routine imports not directly related to data boundaries are omitted in some snippets.

In Java applications using Spring, a common practice is to return a JPA entity directly from a controller or accept an entity as the request body. This seems convenient because no extra data classes or mappers need to be created. However, it makes the API contract depend on the storage model, ORM annotations, and internal application structure. When adding relationships, renaming columns, splitting tables, or changing the storage mechanism, the API can change unexpectedly. Conversely, an API change can force entities and the persistence layer to change along with it.

To reduce coupling, define data types by usage boundary. The API exposes request/response DTOs; the application layer uses commands and results per use case; the domain layer keeps entities and value objects carrying business rules; the persistence layer uses JPA entities for database mapping. Adapters convert between these models.

Separating data types does not mean creating a class for every variable or every operation. The goal is for each model to change for its own reason, expose only the data callers need, and keep implementation details inside the owning boundary. This lesson presents how to apply this in Java and Spring, how to perform mapping, the risks of returning entities directly, and how to test boundaries.

## 1. Why Should JPA Entities Not Be Used as API Contracts?

Suppose the system has a customer entity:

```java
@Entity
@Table(name = "customers")
public class CustomerEntity {
    @Id
    private UUID id;

    private String name;
    private String email;

    @Column(name = "password_hash")
    private String passwordHash;

    @ManyToOne(fetch = FetchType.LAZY)
    private OrganizationEntity organization;

    // getters, setters, constructors
}
```

If the controller returns the entity directly:

```java
@GetMapping("/{id}")
public CustomerEntity getCustomer(@PathVariable UUID id) {
    return customerRepository.findById(id).orElseThrow();
}
```

Jackson may attempt to serialize the entity's properties. The API then risks:

- accidentally exposing `passwordHash` or other internal fields;
- pulling in `organization` and relationships not belonging to the contract;
- causing unexpected database queries due to lazy loading;
- creating serialization loops when two entities reference each other;
- depending on property names, annotations, or ORM relationship structures;
- leaking proxies, Hibernate types, or persistence details;
- causing schema and database relationship changes to affect the response.

Even if `@JsonIgnore` is used to hide certain fields, the entity is still playing two roles: persistence model and communication contract. Every time a new field is added, the team must remember to assess its serialization impact. This is a boundary that is easy to overlook.

## 2. Distinguishing Different Kinds of Data Models

Data classes may look similar yet serve different purposes. Distinguishing them helps determine who owns them and what changes are allowed to affect them.

| Model | Purpose | Who uses it? | What drives change? |
|---|---|---|---|
| Request/Response DTO | HTTP or public API communication contract | Clients and web adapters | Caller needs, API versioning, and security |
| Command/Result | Represents input and outcome of a use case | Application layer and adapters calling the use case | Application workflow |
| Domain Entity | Holds identity, state, and business rules | Domain/application layer | Business invariants and lifecycle |
| Value Object | Represents a meaningful value with its own rules | Domain/application layer | Domain semantics, e.g., Money or EmailAddress |
| JPA Entity | Maps data to storage tables and relationships | Persistence adapter/ORM | Schema, transactions, and query patterns |
| Provider DTO | Maps requests/responses of an external service | Integration adapter | Provider APIs and SDKs |

Not every project needs all six kinds. For example, commands and results may match the shape of request/response DTOs in a small application. However, when boundaries or change lifecycles differ, separating them prevents change propagation.

### 2.1. A DTO Is a Contract, Not an Entity Copy

A DTO (*Data Transfer Object*) only carries data across a boundary. It should expose the fields the receiving side is permitted to send or see. A DTO should not automatically copy all properties of an entity.

For example, `CustomerResponse` might contain `id`, `displayName`, and `email`, while the internal entity also has a password hash, moderation status, operational notes, and organization relationship. The API exposes only what the caller needs.

### 2.2. Entities Hold Identity and Rules

A domain entity represents a thing with identity and a lifecycle. It can enforce invariants, protect state transitions, and provide business behavior. Do not turn a domain entity into a bag of public properties merely so Jackson or an ORM can handle it easily.

### 2.3. JPA Entities Are Persistence Details

JPA entities are designed around ORM requirements: constructors, field access/property access, mappings, relationships, lifecycle callbacks, and proxies. These requirements do not necessarily align with the domain model or API.

If using the same class for domain and JPA for pragmatic reasons, still keep separate DTOs at the API boundary. The decision to share a domain/JPA model should be evaluated based on domain complexity and the acceptable level of ORM coupling.

## 3. Data Architecture by Boundary

A customer registration flow can be organized as follows:

```mermaid
flowchart LR
    CLIENT["API client"] --> REQ["RegisterCustomerRequest"]
    REQ --> CTRL["Spring REST Controller"]
    CTRL --> CMD["RegisterCustomerCommand"]
    CMD --> USECASE["Application use case"]
    USECASE --> DOMAIN["Domain Customer"]
    USECASE --> PORT["CustomerRepository port"]
    PORT --> ADAPTER["JPA repository adapter"]
    ADAPTER --> JPA["CustomerJpaEntity"]
    JPA --> DB[("Database")]
    USECASE --> RESULT["RegisteredCustomer result"]
    RESULT --> CTRL
    CTRL --> RESP["CustomerResponse"]
    RESP --> CLIENT
```

The controller is responsible for the HTTP protocol and request/response mapping. The use case coordinates the application action. The domain model holds rules. The repository port expresses persistence needs; the adapter converts domain objects to JPA entities. The database does not need to know API DTOs, and the client does not need to know the database schema.

Each mapping is an intentional boundary. It is also a place to validate, normalize, or strip out data that does not belong to the contract on the other side.

## 4. Spring Example: Separating Request/Response DTOs from Entities

Suppose the API supports customer registration. The client sends a name and email; the system creates an internal customer; the API returns the identifier and public information.

### 4.1. Request DTO

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record RegisterCustomerRequest(
    @NotBlank
    @Size(max = 120)
    String name,

    @NotBlank
    @Email
    @Size(max = 254)
    String email
) {}
```

The request DTO contains only the fields the client is allowed to send. The client cannot arbitrarily set `id`, `role`, `status`, `passwordHash`, or `createdAt` through a directly bound entity.

For annotations like `@NotBlank` and `@Email` to be enforced in Spring Boot, the project needs a suitable Bean Validation implementation, typically provided via the validation starter.

Validation annotations on DTOs check the shape and constraints of API inputs. Important domain invariants must still be checked in the domain/application layer, because the use case may be invoked from a message consumer, batch job, or another adapter without going through the controller.

### 4.2. Response DTO

```java
import java.util.UUID;

public record CustomerResponse(
    UUID id,
    String displayName,
    String email
) {}
```

The response DTO acts as an allowlist of exposed fields. If the entity adds `internalNote`, `riskScore`, or `passwordHash`, they do not automatically appear in the response.

### 4.3. Controller Converting at the HTTP Boundary

```java
@RestController
@RequestMapping("/api/customers")
public class CustomerController {
    private final RegisterCustomerUseCase registerCustomer;

    public CustomerController(RegisterCustomerUseCase registerCustomer) {
        this.registerCustomer = registerCustomer;
    }

    @PostMapping
    public ResponseEntity<CustomerResponse> register(
        @Valid @RequestBody RegisterCustomerRequest request
    ) {
        var command = new RegisterCustomerCommand(
            request.name(),
            request.email()
        );

        var result = registerCustomer.execute(command);
        var response = new CustomerResponse(
            result.id(),
            result.name(),
            result.email()
        );

        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

The controller does not return an entity and does not know about JPA. It receives the DTO, creates a command, invokes the use case, and converts the result into a response DTO. If the database or domain model changes later, the public JSON structure can remain intact.

## 5. Separating Application Commands/Results from HTTP DTOs

In larger systems, the application layer should not depend on web packages or Spring MVC annotations. Request DTOs are HTTP details; commands/results express what the use case needs.

```java
public record RegisterCustomerCommand(String name, String email) {}

public record RegisteredCustomer(
    UUID id,
    String name,
    String email
) {}

public interface RegisterCustomerUseCase {
    RegisteredCustomer execute(RegisterCustomerCommand command);
}
```

The use case can be called from a REST controller, message handler, CLI, or batch job. Adapters create the same command without having to simulate an HTTP request.

If the application is small and commands have the same fields as request DTOs, separating them can add extra mapping without yet delivering value. Separate them when the application API has a different lifecycle or non-HTTP consumers, when validation differs, or when you want to keep the application layer independent of the web framework.

## 6. Domain Entities Hold Business Rules

Domain model example:

```java
import java.util.UUID;

public final class Customer {
    private final UUID id;
    private String name;
    private final EmailAddress email;

    private Customer(UUID id, String name, EmailAddress email) {
        this.id = id;
        this.name = requireName(name);
        this.email = email;
    }

    public static Customer register(
        UUID id,
        String name,
        EmailAddress email
    ) {
        return new Customer(id, name, email);
    }

    public void rename(String newName) {
        this.name = requireName(newName);
    }

    public UUID id() { return id; }
    public String name() { return name; }
    public EmailAddress email() { return email; }

    private static String requireName(String value) {
        if (value == null || value.isBlank() || value.length() > 120) {
            throw new InvalidCustomerName();
        }
        return value.strip();
    }
}

final class InvalidCustomerName extends RuntimeException {}
```

`EmailAddress` can be a value object that validates and normalizes email addresses according to domain rules. `Customer` controls how it is created and renamed instead of allowing callers to mutate fields arbitrarily.

The domain model does not need to know `@Entity`, `@Column`, `@JsonProperty`, or `ResponseEntity`. It can be verified with unit tests without needing a Spring context or database.

A value object can hold its own normalization rules:

```java
import java.util.Locale;

public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || value.isBlank() || value.length() > 254
                || !value.matches("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")) {
            throw new InvalidEmailAddress();
        }
        value = value.strip();
        int separator = value.lastIndexOf('@');
        value = value.substring(0, separator) + "@"
            + value.substring(separator + 1).toLowerCase(Locale.ROOT);
    }

    public static EmailAddress of(String value) {
        return new EmailAddress(value);
    }
}

final class InvalidEmailAddress extends RuntimeException {}
```

The validation expression above is merely an illustrative example and does not replace a full email validation policy. The example only normalizes the domain part to lowercase while preserving the local part; actual policy must follow business rules and the receiving mail system.

## 7. Separating JPA Entities and Persistence Adapters

The JPA entity maps the storage structure:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "customers")
public class CustomerJpaEntity {
    @Id
    private UUID id;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, length = 254)
    private String email;

    protected CustomerJpaEntity() {
        // Constructor for JPA.
    }

    public CustomerJpaEntity(UUID id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public UUID getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
}
```

The repository port belongs to the application/domain side:

```java
public interface CustomerRepository {
    Customer save(Customer customer);
    Optional<Customer> findById(UUID id);
}
```

The Spring Data repository works only with the JPA entity:

```java
interface SpringDataCustomerRepository
        extends JpaRepository<CustomerJpaEntity, UUID> {
    Optional<CustomerJpaEntity> findByEmail(String email);
}
```

The adapter converts between the two models:

```java
@Repository
class CustomerRepositoryAdapter implements CustomerRepository {
    private final SpringDataCustomerRepository jpaRepository;

    CustomerRepositoryAdapter(SpringDataCustomerRepository jpaRepository) {
        this.jpaRepository = jpaRepository;
    }

    @Override
    public Customer save(Customer customer) {
        var entity = new CustomerJpaEntity(
            customer.id(),
            customer.name(),
            customer.email().value()
        );
        var saved = jpaRepository.save(entity);
        return toDomain(saved);
    }

    @Override
    public Optional<Customer> findById(UUID id) {
        return jpaRepository.findById(id).map(this::toDomain);
    }

    private Customer toDomain(CustomerJpaEntity entity) {
        return Customer.register(
            entity.getId(),
            entity.getName(),
            EmailAddress.of(entity.getEmail())
        );
    }
}
```

This is a simplified example; real systems must handle optimistic locking, transactions, audit fields, relationship mapping, and updating existing entities. The key point is that `CustomerRepository` does not return `CustomerJpaEntity` outside the persistence adapter. If the database schema changes, the adapter and mapper can change without the use case having to know column names or ORM annotations.

## 8. Use Cases Connect the Domain with Repository Ports

The application service coordinates the operation:

```java
@Service
public class RegisterCustomerService implements RegisterCustomerUseCase {
    private final CustomerRepository customers;

    public RegisterCustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Override
    @Transactional
    public RegisteredCustomer execute(RegisterCustomerCommand command) {
        var customer = Customer.register(
            UUID.randomUUID(),
            command.name(),
            EmailAddress.of(command.email())
        );

        var saved = customers.save(customer);
        return new RegisteredCustomer(
            saved.id(),
            saved.name(),
            saved.email().value()
        );
    }
}
```

The service depends on the `CustomerRepository` port, not on `SpringDataCustomerRepository` or JPA entities. Spring DI supplies the adapter at runtime. `@Transactional` is placed at the application boundary according to how the application organizes transactions; when using proxy-based transaction management, keep in mind that self-invocation does not go through the proxy.

A project may choose to place transactions at the adapter or application service depending on the use case boundary. What matters is that the transaction scope has clear semantics and is not leaked through public DTOs.

## 9. Mapping at the Right Boundary

Each model conversion should happen at the adapter responsible for that boundary.

| Conversion | Appropriate place | Example |
|---|---|---|
| JSON → Request DTO | Spring MVC / web adapter | Jackson deserializes request |
| Request DTO → Command | Controller or request mapper | `RegisterCustomerCommand` |
| Command → Domain model | Application service/domain factory | `Customer.register(...)` |
| Domain model → JPA entity | Persistence adapter | `CustomerJpaEntity` |
| JPA entity → Domain model | Persistence adapter | `toDomain()` |
| Use case result → Response DTO | Controller or response mapper | `CustomerResponse` |
| Provider response → Application result | Integration adapter | Convert SDK status code to internal type |

Placing mapping in the controller can be appropriate when mappings are small. For complex mappings, a dedicated mapper class can be used. Do not place JPA mapping inside domain entities or let controllers directly call `BeanUtils.copyProperties()` across all fields without an allowlist.

### 9.1. Manual Mapping

Manual mapping has a clear advantage: readers see exactly which fields cross the boundary. It works well for small DTOs or mappings with business rules.

The drawback is that many fields can create boilerplate. When mappings grow large, MapStruct can be used to generate code at compile time. Regardless of the tool used, sensitive fields, default values, enums, and unit conversions still need to be checked.

### 9.2. Avoid Automatic Full-Property Copying

An automatic field-name mapper can accidentally expose `internalStatus`, `riskScore`, or `adminNote` in the response after an entity is extended. Define the target DTO and permitted mappings explicitly; test serialization to guard the allowlist.

### 9.3. Do Not Put Meaning-Changing Logic in Mappers

Mapping can normalize formats, rename fields, or convert types, but it should not decide complex business rules on its own. For example, deciding whether a customer is visible belongs to a policy/use case; the mapper simply converts the already-determined result into a DTO.

### 9.4. Projections for Read-Only Queries

For list screens or reports, it is not necessary to load full domain entities only to convert them into DTOs. The persistence adapter can use a query projection to fetch only the required columns, then map them into a read model/application result. This reduces data read and avoids instantiating unnecessary entity graphs. The projection still needs to be converted into a type belonging to the application or API contract; do not let a Spring Data-coupled projection interface leak across a public boundary.

## 10. Risks of Exposing Entities or Implementation Classes

### 10.1. Data Exposure and Mass Assignment

If a request body binds straight into an entity with fields like `role`, `status`, or `isAdmin`, clients can send unexpected extra fields. If the controller saves the entity after binding, this poses a mass assignment risk.

An explicit allowlist request DTO helps restrict input fields. Permissions, moderation statuses, owners, and audit fields should be set by the use case or an authoritative security context.

### 10.2. Lazy Loading and N+1 Queries

Serializing entities with `LAZY` relationships can trigger queries after the service has exited its transaction, or generate many queries when iterating collections. DTO projections or query projections help fetch only the data needed for the response and avoid serializing entity graphs.

### 10.3. Object Cycles and ORM Proxies

Two mutually referencing entities can cause JSON cycles. Hibernate proxies can also make responses depend on session state. Flat DTOs or intentional response structures avoid these problems.

### 10.4. Schema Changes Breaking the API

Renaming columns, splitting tables, or changing relationships should not force clients to change JSON. The persistence adapter absorbs those changes; the response DTO preserves published names and meanings.

### 10.5. Implementation Class Leakage Through Interfaces

Even when controllers do not return entities, an application port can still return `Page<CustomerJpaEntity>`, `HibernateProxy`, or `ResponseEntity` if packages are mixed. Internal contracts also need to avoid framework types outside their responsibility.

## 11. Versioning and Evolving DTO Contracts

Public DTOs are APIs. Once clients rely on their fields and meanings, changing a DTO can break callers.

Some changes are typically more compatible if consumers allow them:

- adding optional response fields;
- adding new endpoints or operation types;
- adding metadata that does not alter the meaning of existing fields.

Changes with breaking risk:

- removing or renaming a field;
- changing the type or unit of a field;
- changing the meaning from display name to legal name while keeping `name`;
- turning an optional field into a required one;
- changing null/default rules;
- changing pagination or sorting behavior that clients rely on.

When an incompatible change is needed, consider API versioning or a transition period: publish the new field, support both in parallel, monitor consumers, and only then deprecate the old field. Do not reuse a single internal DTO across all versions if contracts need to evolve independently.

## 12. When Can Domain Entities and JPA Entities Be Shared?

Completely separating the domain model and persistence model has a cost: extra classes, mappers, tests, and coordination. In simple CRUD services with little domain behavior and a stable schema, using a single entity with JPA annotations can be a pragmatic choice.

Even when choosing that approach, request/response DTOs should still be separated from the entity to:

- control what data is permitted to be sent and received;
- protect sensitive fields;
- avoid serializing ORM relationships;
- keep the API stable when the schema changes;
- represent requests and responses according to caller needs.

Separate domain entities from JPA entities when:

- the domain has complex invariants and behavior;
- the domain needs to be tested without Spring/ORM;
- multiple adapters or storage sources implement the same port;
- the persistence schema frequently changes independently of business logic;
- ORM entities contain many relationships, proxies, or lifecycle callbacks that obscure the domain;
- the application needs multiple distinct read models.

Do not separate them simply so every package has the same number of classes. A new abstraction must protect a boundary or reduce a specific form of change.

## 13. Testing to Protect Data Boundaries

### 13.1. Controller Tests for the API Contract

Verify valid requests, validation errors, status codes, and JSON responses. Confirm the response does not contain internal fields such as `passwordHash`, `internalStatus`, or JPA property names.

```java
@WebMvcTest(CustomerController.class)
class CustomerControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    RegisterCustomerUseCase registerCustomer;

    @Test
    void returnsOnlyPublicCustomerFields() throws Exception {
        given(registerCustomer.execute(any()))
            .willReturn(new RegisteredCustomer(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                "An Nguyen",
                "an@example.test"
            ));

        mvc.perform(post("/api/customers")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"name":"An Nguyen","email":"an@example.test"}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.displayName").value("An Nguyen"))
            .andExpect(jsonPath("$.email").value("an@example.test"))
            .andExpect(jsonPath("$.passwordHash").doesNotExist());
    }
}
```

This example uses Spring MVC Test and Mockito; imports/static imports should match the project's test stack version.

### 13.2. Unit Tests for Domain and Use Cases

Domain tests verify invariants without a Spring context or database. Use case tests inject a fake `CustomerRepository` to verify commands are processed and results are correct. These tests should not depend on JPA entities.

### 13.3. Persistence Adapter Tests

Use `@DataJpaTest` or suitable integration tests to verify JPA mappings, constraints, transactions, and queries. Adapter tests should verify that the domain model is accurately reconstructed from the JPA entity.

### 13.4. Architecture Tests

ArchUnit or module rules can be used to verify:

- the domain does not import Spring MVC, Jackson, or Hibernate;
- API DTOs are not used as JPA entities;
- controllers do not return `@Entity`;
- application ports do not expose Hibernate types or `JpaRepository`;
- persistence implementations are accessed only through allowed ports.

Architecture checks help prevent a convenient shortcut from reintroducing entities or framework types into public contracts.

## 14. Process for Separating Data Types in a Spring Module

When a controller is returning an entity or multiple layers share a single data class, follow these steps:

1. **Identify consumers of each type.** Which fields do the HTTP client, use case, domain, ORM, and external providers need?
2. **Define the API contract.** Create request/response DTOs for permitted incoming and outgoing data.
3. **Separate application commands/results when there is a distinct boundary.** Keep the application layer independent of HTTP or Jackson.
4. **Keep rules inside the domain model.** Use entities/value objects to enforce invariants, not DTOs as a home for domain logic.
5. **Encapsulate persistence.** Keep JPA entities and Spring Data repositories inside adapters; convert to domain models across ports.
6. **Map explicitly.** Choose manual mapping or MapStruct, checking allowlists, nulls, enums, and units.
7. **Check security and compatibility.** Review mass assignment, sensitive fields, lazy loading, and API versioning.
8. **Write tests by boundary.** Controller/API contract, use case, domain, persistence adapter, and architecture rules.
9. **Migrate endpoint by endpoint.** If the existing system already returns entities, introduce DTOs and transition consumers incrementally; avoid changing the entire API at once without a versioning plan.

During reviews, ask: *If the database or ORM changes, will clients have to change? If an internal field is added to an entity, can it show up in JSON? If a non-HTTP consumer is added, will it have to fabricate a request DTO?* These questions help detect when a data model is being shared across too many boundaries.

## 15. Conclusion

Entities and implementation classes are designed for internal needs: domain entities hold identity and business rules; JPA entities satisfy ORM mappings and lifecycles. They should not automatically become contracts that clients or other modules must depend on.

Publish request/response DTOs tailored to caller needs, use commands/results at the application boundary when needed, keep domain models independent of frameworks, and convert JPA entities inside persistence adapters. Clear mapping, controlled versioning, and boundary tests keep the API insulated from database, ORM, or internal model changes. Properly separating data types allows each component to evolve according to its own responsibility while collaborating through stable contracts.
