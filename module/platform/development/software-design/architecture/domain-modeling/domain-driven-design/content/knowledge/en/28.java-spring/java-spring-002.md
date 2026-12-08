# Strongly Typed IDs to Prevent Confusion Between Aggregates

In DDD, every Aggregate has an identifier to distinguish it from other Aggregates. In Java, if all identifiers are represented using the same type such as `UUID`, `Long`, or `String`, the compiler cannot detect when a developer accidentally passes the ID of one Aggregate to an operation meant for a different Aggregate.

For example, both Order and Customer have UUID IDs. A method that looks up an Order but takes a `UUID` can still be called with a `customerId`. The value may be syntactically valid, yet semantically wrong. The bug often only surfaces at runtime or when the wrong data is accessed.

A **Strongly Typed ID** solves this problem by creating a dedicated Java type for each kind of identifier: `OrderId`, `CustomerId`, `PaymentId`. Even though they all wrap a `UUID` internally, the compiler treats them as distinct types. As a result, a method expecting an `OrderId` cannot accidentally receive a `CustomerId`.

In Java and Spring, this approach can be applied consistently across the Domain Model, Application Service, Repository, Controller, and Persistence Adapter. APIs or databases can still exchange or store plain UUID values; conversion layers at the boundaries reconstruct the corresponding identifier types.

## 1. The Problem with Using the Same Type for Every ID

Suppose a sales system has three Aggregates:

- Order: purchase order.
- Customer: customer.
- Payment: payment record.

Each Aggregate has a UUID ID. An initial implementation might look like this:

~~~java
public class OrderService {
    public Order getOrder(UUID id) {
        // load order
        return null;
    }

    public void assignCustomer(UUID orderId, UUID customerId) {
        // assign customer to order
    }
}
~~~

The following calls still compile:

~~~java
UUID orderId = UUID.randomUUID();
UUID customerId = UUID.randomUUID();
OrderService service = new OrderService();
service.getOrder(customerId);
service.assignCustomer(customerId, orderId);
~~~

The compiler only knows that both parameters are `UUID`. It does not know whether the first `UUID` represents an Order or a Customer. Swapping the two arguments also goes undetected.

The same issue occurs when repositories accept a generic ID:

~~~java
public interface OrderRepository {
    Optional<Order> findById(UUID id);
}

public interface CustomerRepository {
    Optional<Customer> findById(UUID id);
}
~~~

Method signatures do not express full semantics. Variable names help readers somewhat, but variable names provide no compile-time protection.

### 1.1. ID Mix-ups Are Often Hard to Spot

Confusing IDs can lead to:

- Querying the wrong Aggregate and getting a not-found result.
- Attaching an Order to the wrong Customer.
- Updating or cancelling the wrong Payment.
- Writing an incorrect reference that still passes data-type checks.
- Passing the wrong ID between Bounded Contexts when multiple systems all use UUIDs.

If the UUID does not exist in the target table, the error may only look like a 404 or missing record. More dangerously, if the same UUID happens to exist in another table, the system may operate on the wrong valid object.

## 2. What Is a Strongly Typed ID?

A Strongly Typed ID is a dedicated type representing a specific kind of identifier. The underlying value can be a `UUID`, `Long`, `String`, or another type, while the outer type expresses domain meaning.

~~~java
public record OrderId(UUID value) {}

public record CustomerId(UUID value) {}

public record PaymentId(UUID value) {}
~~~

These three types all contain a `UUID` yet are not interchangeable:

~~~java
public Order findOrder(OrderId id) {
    // ...
    return null;
}

OrderId orderId = new OrderId(UUID.randomUUID());
CustomerId customerId = new CustomerId(UUID.randomUUID());

findOrder(orderId);     // Valid
findOrder(customerId);  // Compile error
~~~

The compiler catches the wrong identifier type before the program runs. This is the primary benefit of dedicated types.

### 2.1. Dedicated Types Clarify Domain Language

Compare two signatures:

~~~java
void refund(UUID id);

void refund(PaymentId paymentId);
~~~

The second signature tells you exactly which identifier the action expects. This is especially helpful when a use case takes multiple parameters that share the same underlying UUID representation:

~~~java
void transfer(
        AccountId sourceAccountId,
        AccountId destinationAccountId,
        TransferId transferId
);
~~~

Type names clarify the role of each value and reduce reliance on parameter order or variable naming.

### 2.2. Difference Between Strongly Typed ID and Value Object

A Strongly Typed ID is typically implemented as a Value Object in Java, but their roles should be distinguished:

- An ID answers the question: which Aggregate or Entity is this?
- Other Value Objects represent a domain-meaningful value, such as `Money`, `Quantity`, `EmailAddress`, or `CreditLimit`.

An ID's equality is based on the identifier value within the same ID type. Two `OrderId` instances with the same `UUID` are equal; an `OrderId` and a `CustomerId` with the same `UUID` remain two different types and are not equal.

~~~java
OrderId orderA = new OrderId(UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
));
OrderId orderB = new OrderId(UUID.fromString(
        "00000000-0000-0000-0000-000000000001"
));
CustomerId customer = new CustomerId(orderA.value());

orderA.equals(orderB); // true
orderA.equals(customer); // false
~~~

With Java `record`, `equals()` and `hashCode()` are generated from the record class and its components. This fits an identifier holding a single value.

## 3. Creating Safe ID Types in Java

An ID type should protect basic properties:

- The underlying value is non-null.
- There is a way to create a new ID if the system generates IDs itself.
- There is a way to parse from an external representation.
- The underlying primitive value can be retrieved when mapping is needed.
- Equality is based on both the ID type and value.

Example:

~~~java
import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "OrderId value must not be null");
    }

    public static OrderId newId() {
        return new OrderId(UUID.randomUUID());
    }

    public static OrderId parse(String raw) {
        return new OrderId(UUID.fromString(raw));
    }

    public String asString() {
        return value.toString();
    }
}
~~~

Other IDs follow a similar structure:

~~~java
public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value);
    }
}

public record PaymentId(UUID value) {
    public PaymentId {
        Objects.requireNonNull(value);
    }
}
~~~

You can create shared factories or helpers to avoid duplication, but do not sacrifice the clarity of each type just to save a few lines of code.

### 3.1. IDs Should Be Immutable

An identifier should not change after an Aggregate is created. A Java `record` is immutable with respect to its component references by default; `UUID` is also immutable. Thus `record` is a concise choice for ID types.

Do not provide a setter to mutate `value`:

~~~java
// Avoid
public class OrderId {
    private UUID value;

    public void setValue(UUID value) {
        this.value = value;
    }
}
~~~

If an Aggregate's ID can change arbitrarily, references, repository keys, events, and cross-context links can become inconsistent.

### 3.2. Choosing UUID, Long, or String

Strong typing is independent of how values are generated:

| Underlying Value | When Appropriate | Example |
|---|---|---|
| UUID | Distributed ID generation without a central sequence | OrderId(UUID) |
| Long | Systems using sequences or database identity | CustomerId(Long) |
| String | Structured business codes or IDs issued by external systems | ShipmentId(String) |

Do not switch to `UUID` solely because you are using Strongly Typed IDs. Keep your existing identification strategy if it meets your needs. Dedicated types still provide safety even when the inner value is a `Long`.

## 4. Placing Strongly Typed IDs in the Domain Model

The Aggregate Root should declare its ID with the proper type:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private OrderStatus status;

    public Order(OrderId id, CustomerId customerId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.status = OrderStatus.DRAFT;
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }
}
~~~

`Order` holds `CustomerId` as a reference to the `Customer` Aggregate. It does not need to hold the entire `Customer` object if `Customer` is an independent Aggregate Root.

### 4.1. Referencing Aggregates by ID

A common rule in DDD is that Aggregates reference other Aggregates by identity rather than holding large object graphs.

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
}
~~~

`Order` owns the lifecycle of `OrderLine`, but it does not own the lifecycle of `Customer`. `Customer` has its own repository and consistency boundary.

Strongly Typed IDs clarify that boundary:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
}

public interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
}
~~~

A method looking up an `Order` cannot accidentally receive a `CustomerId`. At the same time, the repository signature makes clear which Aggregate is being retrieved.

### 4.2. Avoid a Single Generic ID Across the Whole System

A class like `EntityId` or `AggregateId` can be useful in certain generic infrastructure layers, but if every business method accepts `EntityId`, the benefit of distinguishing ID kinds is lost.

~~~java
// Too generic for domain APIs
Order findOrder(EntityId id);
Customer findCustomer(EntityId id);
~~~

Use `OrderId` and `CustomerId` in domain signatures. You may convert to a common type at a technical abstraction that genuinely needs to handle all ID kinds, while keeping that boundary narrow.

## 5. Using Strongly Typed IDs in Application Services

Application Services accept typed IDs:

~~~java
public final class ConfirmOrderService {
    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void handle(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

        order.confirm();
        orders.save(order);
    }
}

public record ConfirmOrderCommand(OrderId orderId) {}
~~~

If code constructs the command with a `CustomerId`, the compiler reports an error:

~~~java
new ConfirmOrderCommand(customerId); // Does not compile
~~~

The error is caught where the command is constructed instead of waiting until the database query runs.

### 5.1. Multiple Parameters with the Same Base Type

A money transfer use case might accept:

~~~java
public record TransferMoneyCommand(
        TransferId transferId,
        AccountId sourceAccountId,
        AccountId destinationAccountId,
        Money amount
) {}
~~~

The compiler prevents substituting `sourceAccountId` with `TransferId` or `CustomerId`. For two parameters of the same `AccountId` type, the compiler still cannot tell which account is source or destination if a developer reverses the order. You can improve this with named factories or a dedicated object:

~~~java
public record TransferRoute(
        AccountId source,
        AccountId destination
) {
    public TransferRoute {
        if (source.equals(destination)) {
            throw new IllegalArgumentException(
                    "Source and destination must differ"
            );
        }
    }
}
~~~

Strong typing solves identifier-kind mix-ups; it does not automatically solve every role mix-up between two values of the same type.

## 6. Integrating with Spring MVC

HTTP paths typically pass IDs as strings:

~~~http
GET /orders/550e8400-e29b-41d4-a716-446655440000
~~~

Spring MVC needs to convert the path string into an `OrderId`. This can be done with a `Converter`.

### 6.1. Creating a Converter

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public final class StringToOrderIdConverter
        implements Converter<String, OrderId> {

    @Override
    public OrderId convert(String source) {
        return OrderId.parse(source);
    }
}
~~~

In standard Spring MVC configuration, converter beans can be registered with the conversion system depending on how the application is configured. To declare it explicitly, use `WebMvcConfigurer`:

~~~java
@Configuration
public class WebConfig implements WebMvcConfigurer {
    private final StringToOrderIdConverter orderIdConverter;

    public WebConfig(StringToOrderIdConverter orderIdConverter) {
        this.orderIdConverter = orderIdConverter;
    }

    @Override
    public void addFormatters(FormatterRegistry registry) {
        registry.addConverter(orderIdConverter);
    }
}
~~~

Create corresponding converters for `CustomerId` or other IDs. You can use a generic converter if parsing conventions are uniform and registration is explicit, but do not turn the result into a single common ID type.

### 6.2. Controllers Receiving ID Types Directly

~~~java
@RestController
@RequestMapping("/orders")
public final class OrderController {
    private final GetOrderService getOrder;

    public OrderController(GetOrderService getOrder) {
        this.getOrder = getOrder;
    }

    @GetMapping("/{orderId}")
    public OrderResponse get(@PathVariable OrderId orderId) {
        OrderDetails details = getOrder.handle(
                new GetOrderQuery(orderId)
        );
        return OrderResponse.from(details);
    }
}
~~~

The controller does not need to accept a `UUID` and convert it in many places. Spring conversion handles the HTTP boundary, while Application receives `OrderId`.

### 6.3. Handling Malformed IDs

If a UUID in the path is malformed, the converter may throw `IllegalArgumentException` or a conversion error. The API should map that error to `400 Bad Request` with a stable message and without returning a stack trace.

This is an input syntax error. It differs from a syntactically valid ID that does not exist, which is typically handled as `404 Not Found` per the API contract.

## 7. JSON Serialization and Deserialization

If DTOs use `OrderId` directly, you must decide whether JSON will represent the ID as a UUID string or as an object with a `value` field.

Usually the API contract is simpler if the ID is represented as a string:

~~~json
{
  "orderId": "550e8400-e29b-41d4-a716-446655440000"
}
~~~

Avoid accidentally returning:

~~~json
{
  "orderId": {
    "value": "550e8400-e29b-41d4-a716-446655440000"
  }
}
~~~

when the API contract expects a string.

### 7.1. Keeping Strings in Boundary DTOs

A simple option is for Request/Response DTOs to use `String`:

~~~java
public record OrderResponse(
        String orderId,
        String status
) {}
~~~

Mapper conversion:

~~~java
public OrderResponse toResponse(Order order) {
    return new OrderResponse(
            order.id().asString(),
            order.status().name()
    );
}
~~~

The advantage is that the API contract does not depend on Jackson configuration on domain types. The domain still preserves Strongly Typed IDs.

### 7.2. Using Jackson Annotations When Serializing ID Types Directly

If you want DTOs to use `OrderId` while JSON remains a string, you can define creator/value annotations:

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public OrderId(String raw) {
        this(UUID.fromString(raw));
    }

    @JsonValue
    public String asString() {
        return value.toString();
    }
}
~~~

Jackson can read and write the ID type as a single string value. This approach depends on the Jackson setup used in the application; write serialization tests to lock down the JSON contract.

You do not necessarily need to annotate the Domain Model if you want the Domain independent of web libraries. In that case, keeping `String` in DTOs with a mapper is usually the lower-coupling option.

## 8. Mapping Strongly Typed IDs with JPA

The Domain Model uses `OrderId`, yet the database can continue storing `UUID` in columns:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL
);
~~~

There is no need to create a separate table for `OrderId`. Dedicated types are a protection in code; the database continues using an appropriate storage type.

There are two common mapping approaches:

1. Persistence Entities use `UUID`, and a mapper converts to Domain `OrderId`.
2. Persistence Entities use ID types for reference attributes converted via a JPA `AttributeConverter`; for primary keys, consider `@EmbeddedId` or keep `UUID` in the persistence model.

### 8.1. Persistence Entity Keeping UUID

~~~java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;
}
~~~

Spring Data repository:

~~~java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, UUID> {
}
~~~

Adapter converting between the persistence model and the domain model:

~~~java
public final class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository jpa;
    private final OrderMapper mapper;

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value()).map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        jpa.save(mapper.toJpaEntity(order));
    }
}
~~~

This approach keeps the Domain independent of JPA. Spring Data works with `UUID`; the Domain repository accepts `OrderId`. This is a clean option when the persistence model is already separated from the Domain Model.

### 8.2. Using AttributeConverter for Reference Properties

If a Persistence Entity wants to use `CustomerId` for the `customer_id` column, you can write a converter:

~~~java
@Converter
public class CustomerIdJpaConverter
        implements AttributeConverter<CustomerId, UUID> {

    @Override
    public UUID convertToDatabaseColumn(CustomerId attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public CustomerId convertToEntityAttribute(UUID dbData) {
        return dbData == null ? null : new CustomerId(dbData);
    }
}
~~~

Apply on the field:

~~~java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Convert(converter = CustomerIdJpaConverter.class)
    @Column(name = "customer_id", nullable = false)
    private CustomerId customerId;
}
~~~

Do not use `CustomerIdJpaConverter` for every kind of ID just because they all wrap a `UUID`.

Under portable JPA rules, `AttributeConverter` does not apply to primary key attributes. Therefore, the example keeps `UUID` on the primary key in the Persistence Entity and converts to `OrderId` in the adapter. If you want the ID type as the primary key directly in the persistence model, consider `@EmbeddedId`/`@Embeddable` compatible with your JPA provider version; do not rely on `@Convert` on `@Id` without verifying.

### 8.3. Do Not Let JPA Dictate ID Semantics

JPA only handles storage conversion. It does not replace designing ID types in the Domain. The domain repository should still have the signature:

~~~java
Optional<Order> findById(OrderId id);
~~~

Even if the internal Spring Data repository accepts `UUID`, Application should not have to convert every ID to `UUID` just to access data.

## 9. Foreign Keys and Relationships Between Aggregates

Strongly Typed IDs in Java do not eliminate foreign keys in the database:

~~~sql
CREATE TABLE customers (
    id UUID PRIMARY KEY
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

The database protects referential integrity. Java protects using the right ID kind in code. The two layers of protection complement each other.

If `Order` references a `Customer` in a different Bounded Context, the actual implementation may not use a physical cross-service/cross-database foreign key. Even then, `Order` can still hold `CustomerId` as an opaque reference according to an agreed contract.

Do not confuse Strongly Typed IDs with authorization. Knowing a properly typed `CustomerId` does not mean the actor is allowed to view or modify that Customer.

## 10. Strongly Typed IDs in Spring Data Repositories

Repositories can be separated by Aggregate:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

public interface PaymentRepository {
    Optional<Payment> findById(PaymentId id);
    void save(Payment payment);
}
~~~

If using Spring Data directly in infrastructure:

~~~java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, UUID> {
}

public interface SpringDataPaymentRepository
        extends JpaRepository<PaymentJpaEntity, UUID> {
}
~~~

Both interfaces can accept `UUID` at the persistence layer. The domain-facing repository adapters convert from `OrderId` or `PaymentId`. This preserves type safety in Application and Domain.

### 10.1. Do Not Let Application Call Repositories with UUID

An inconsistent design:

~~~java
Order order = orderRepository.findById(command.orderId().value());
~~~

If Application frequently has to call `value()`, the dedicated type becomes merely a decorative wrapper. Keep the conversion in the adapter or at the persistence boundary.

## 11. Where Should IDs Be Generated?

There are several ways to generate IDs:

- An Aggregate factory calls `OrderId.newId()`.
- Application passes an ID created by an ID generator port.
- The database assigns an ID via sequence and the repository returns the ID after saving.

Choose based on system requirements.

### 11.1. Generating UUIDs in a Domain Factory

~~~java
public static Order place(CustomerId customerId) {
    return new Order(OrderId.newId(), customerId);
}
~~~

Suitable when the Domain is permitted to use `UUID` and does not depend on an external ID generation service.

### 11.2. Passing an ID Generator

If you want control over ID generation or deterministic tests:

~~~java
public interface OrderIdGenerator {
    OrderId next();
}
~~~

Application can request an ID from the generator and pass it into the factory. The Domain only knows `OrderId`, not the UUID generator or framework.

### 11.3. Database-Generated IDs

If the ID is generated by the database, the adapter can receive the ID after insert and convert it to `OrderId`. However, if an Aggregate needs its ID before emitting a Domain Event or creating related references, an application-generated ID can be more convenient.

There is no single choice for every system. What must be preserved is that the ID type in the Domain is not lost simply due to different generation mechanisms.

## 12. Should You Use a Generic ID Wrapper?

You can write a generic type:

~~~java
public record Id<T>(UUID value) {}

final class OrderTag {}
final class CustomerTag {}

Id<OrderTag> orderId;
Id<CustomerTag> customerId;
~~~

At compile time, two different type arguments help distinguish certain cases. However, this approach has trade-offs:

- Type erasure means the generic type does not fully exist at runtime.
- Serialization and reflection may require extra configuration.
- Type names in logs or debuggers are less expressive of the domain language.
- Marker types can complicate the code.
- Raw types or unchecked casts can weaken protection.
- Two different generic type arguments still share the same raw class at runtime; `equals()` on `record Id` only compares the `UUID` and does not automatically distinguish `OrderTag` from `CustomerTag`.

For most domain models, dedicated records like `OrderId`, `CustomerId`, and `PaymentId` are easier to read, debug, and map.

A generic wrapper fits when the team has a genuinely necessary common abstraction and has standardized serialization, persistence, and validation. Do not choose it merely to reduce the number of files.

## 13. IDs with Prefixes or Business Codes

Not every ID is a UUID. Some systems use prefixed codes:

~~~text
ORD-2026-000123
CUST-000045
PAY-2026-009876
~~~

You can create a dedicated type:

~~~java
public record ShipmentId(String value) {
    public ShipmentId {
        if (value == null || !value.matches("SHP-[0-9]{6}")) {
            throw new IllegalArgumentException("Invalid shipment id");
        }
    }
}
~~~

Format validation should reflect the true convention of the code. If formats can change over time or are issued by external systems, consider validating at the adapter and keeping the domain constructor aligned with stable appropriate rules.

### 13.1. Do Not Infer ID Type from Prefix Everywhere

A string starting with `ORD` should not be passed throughout the codebase and checked manually by prefix. Once parsed, convert it into an `OrderId`. From there on, methods accept the proper type.

## 14. Strongly Typed IDs and Bounded Contexts

In DDD, an identifier typically carries meaning within a Bounded Context. Two contexts can use the same UUID value while interpreting the subject under different models.

For example:

- Sales Context has `CustomerId`.
- Billing Context has `BillingAccountId`.
- Identity Context has `PrincipalId`.

Do not assume these three IDs are interchangeable just because they point to the same person or share the same UUID.

If Billing needs to reference a Sales customer, the integration contract should state clearly whether that value is a `SalesCustomerId` or an agreed-upon global customer reference. Strong typing forces the code to express this decision.

### 14.1. Do Not Create Arbitrary Shared Kernel IDs

A shared library holding every ID from every context can couple contexts together. Share a type only when both sides truly agree on ownership and contract lifecycle.

In many cases, the consuming context should have its own reference type and a mapper converting from the integration contract to the local type. This preserves model independence.

## 15. ID Validation and Errors

An ID can be invalid at multiple levels:

| Error | Example | Where to Handle |
|---|---|---|
| Malformed syntax | String cannot be parsed as UUID | HTTP/message adapter |
| Null | OrderId has no value | ID constructor/factory |
| Not found | Valid UUID but no matching Order | Application/Repository |
| Wrong kind | Passing CustomerId into Order use case | Compiler |
| Unauthorized | Valid ID but actor lacks access | Authorization policy |
| Wrong context | ID from another system has not been mapped | Integration adapter |

Do not use one generic exception for every case. Distinguishing parse errors, not found, type mismatch, and access denied helps the API return more accurate responses.

### 15.1. A Properly Typed ID Does Not Mean a Trusted ID

A caller can submit a well-formed `OrderId` that belongs to another user. Strong typing does not prove ownership.

Application must still verify:

- Is the actor authenticated?
- Does the actor have permission on this Aggregate?
- Does the Aggregate belong to the actor's tenant or organization?
- Is the action valid in the current domain state?

Never treat hard-to-guess UUIDs as an authorization mechanism.

## 16. Testing Strongly Typed IDs

Both ID type behavior and integration should be tested.

### 16.1. Unit Tests for IDs

~~~java
class OrderIdTest {
    @Test
    void createsAndParsesId() {
        OrderId generated = OrderId.newId();
        OrderId parsed = OrderId.parse(generated.asString());

        assertEquals(generated, parsed);
    }

    @Test
    void rejectsNullValue() {
        assertThrows(
                NullPointerException.class,
                () -> new OrderId(null)
        );
    }
}
~~~

### 16.2. Testing Different ID Types

~~~java
@Test
void differentIdTypesAreNotEqual() {
    UUID raw = UUID.randomUUID();

    OrderId orderId = new OrderId(raw);
    CustomerId customerId = new CustomerId(raw);

    assertNotEquals(orderId, customerId);
}
~~~

This test verifies runtime equality. The compiler's rejection of passing `CustomerId` to a method expecting `OrderId` is a compile-time safeguard; you do not need a unit test trying to compile broken code in a normal test suite.

### 16.3. Spring MVC Converter Tests

Verify that a path string is converted to the right ID type and that malformed strings are mapped to a 400 error per the API contract.

### 16.4. Jackson Serialization Tests

If Domain IDs are serialized directly, verify that JSON is a UUID string per the contract, not an object with a `value` field. If DTOs use `String`, verify that the mapper converts properly.

### 16.5. JPA Integration Tests

If using an `AttributeConverter` for `CustomerId`, persist and reload the Persistence Entity to verify that the UUID in the database converts back to the right `CustomerId`. For `OrderId` in the primary key, test the mapper or chosen `@EmbeddedId` mechanism. Verify separately that different ID types have appropriate mappings.

## 17. Migrating from UUID/Long to Strongly Typed IDs

You do not necessarily have to alter the database schema to introduce Strongly Typed IDs in code.

A safe migration path:

1. Pick an Aggregate with clear boundaries, such as `Order`.
2. Create `OrderId` wrapping the existing ID type.
3. Change the ID field in the Domain Aggregate.
4. Change Repository signatures from `UUID` to `OrderId`.
5. Update Application Commands/Queries and use cases.
6. Convert at the persistence adapter or `AttributeConverter`.
7. Update Controller converters and DTO mappers.
8. Add tests for parsing, equality, mapping, and repositories.
9. Proceed with `CustomerId` and `PaymentId` in incremental slices.

The database can continue storing `UUID` in existing columns. Therefore, this migration is mostly code and mapping changes and does not necessarily require data migration.

### 17.1. Keeping API Compatibility

If the API currently accepts UUID strings, you can keep the same JSON and URLs:

~~~http
GET /orders/550e8400-e29b-41d4-a716-446655440000
~~~

Strong typing is an internal code detail. There is no need to force clients to send a new object shape or change ID formats if the current contract works well.

## 18. Common Mistakes

### Using UUID Across Every Layer

If Domain, Application, and Repository all accept `UUID`, the compiler cannot distinguish ID types. Keep ID types in domain signatures.

### Creating a Shared EntityId

A generic type loses Aggregate semantics. Use general abstractions only at layers that genuinely need to process multiple ID kinds.

### Wrapping IDs Only to Repeatedly Call value()

If Application has to unwrap the ID before every Repository call, dedicated types have not been applied end to end. Convert at the adapter.

### Creating an Overly Generic ID Class

Generic IDs can increase complexity in serialization, reflection, and mapping. Use dedicated records when they make the code clearer.

### Making IDs Mutable

Changing an ID after an Aggregate is created can break identity and references. Use immutable types.

### Confusing Strongly Typed IDs with Security

ID types prevent type mix-ups in code; they do not prevent callers from accessing data they are not authorized to access.

### Using the Same Type for IDs from Different Contexts

Two Bounded Contexts may share the same UUID value while having different semantics and ownership. Use per-context reference types.

### Creating Wrappers for Every String Without Reason

Not every string needs a dedicated class. Prioritize IDs and values with domain meaning, risk of confusion, or specific rules.

## 19. When Should You Apply This?

Strongly Typed IDs are especially useful when:

- A use case accepts multiple IDs with the same underlying type.
- The system has many Aggregates and Repositories.
- Multiple Bounded Contexts exchange identifiers.
- The codebase is large and multiple teams develop together.
- Confusing ID types has business or security consequences.
- You want internal API signatures to self-document parameter meaning.

They may not be necessary yet for a small script or simple CRUD with only one ID kind. Weigh mapping, serialization, and project complexity costs. As the number of Aggregates and use cases grows, compile-time benefits usually become clearer.

## 20. Workflow for Designing ID Types in Java/Spring

When adding a new Aggregate:

1. Identify which Aggregate and Bounded Context the identifier belongs to.
2. Choose the underlying value type: `UUID`, `Long`, or `String`.
3. Create a dedicated, immutable ID record with appropriate null/format checks.
4. Use the ID type in the Aggregate and in references to other Aggregates.
5. Use the ID type in Repository interfaces and Application Commands/Queries.
6. Convert HTTP paths/queries in Spring Converters.
7. Convert JSON in DTO mappers or Jackson configuration.
8. Convert persistence using adapters or JPA `AttributeConverter`.
9. Verify database foreign keys and integration contracts if applicable.
10. Write appropriate unit tests, serialization tests, MVC tests, and persistence integration tests.

~~~mermaid
flowchart TD
    A[New Aggregate] --> B[Identify identifier semantics]
    B --> C[Create dedicated OrderId/CustomerId]
    C --> D[Use in Domain and Repository]
    D --> E[Application Command/Query]
    E --> F[Spring MVC Converter / DTO Mapper]
    D --> G[Persistence Adapter / JPA Converter]
    F --> H[HTTP contract stays string]
    G --> I[Database keeps UUID/Long/String]
~~~

## 21. Checklist

- [ ] Each Aggregate has its own ID type where differentiation adds value.
- [ ] ID types are immutable and reject null values.
- [ ] Equality distinguishes both ID type and value.
- [ ] Aggregates reference other Aggregates using the appropriate ID type.
- [ ] Domain repositories accept the proper ID type.
- [ ] Application Commands/Queries do not arbitrarily unwrap IDs into UUIDs.
- [ ] Spring MVC converts path/query parameters into the proper ID type.
- [ ] JSON serialization preserves the API contract.
- [ ] JPA adapters/converters map cleanly to storage types.
- [ ] Foreign keys and integrity constraints remain protected in the database where appropriate.
- [ ] ID types from different Bounded Contexts are not used interchangeably.
- [ ] Authorization is checked separately; Strongly Typed IDs are not treated as security.
- [ ] Tests cover parsing, equality, MVC, JSON, and persistence mapping.

## 22. Conclusion

Strongly Typed IDs let Java express identifier semantics directly in the type system. Instead of using `UUID` or `Long` for every Aggregate, create `OrderId`, `CustomerId`, and `PaymentId`, and use them across Domain Models, Application Services, and Repositories. The compiler catches many ID mix-up bugs before the program runs.

Spring and JPA can still work with ordinary representations at the boundaries: Spring MVC converts strings to ID types, DTO mappers or Jackson control JSON, and Persistence Adapters or `AttributeConverter` convert IDs to `UUID`/`Long` in the database. This approach does not require changing API formats or data schemas if they are already appropriate.

What matters is keeping dedicated types wherever business meaning is expressed, converting to underlying types only at technical boundaries. Strongly Typed IDs do not replace authorization or foreign keys, but they add a compile-time layer of protection that makes models clearer, safer, and easier to maintain.
