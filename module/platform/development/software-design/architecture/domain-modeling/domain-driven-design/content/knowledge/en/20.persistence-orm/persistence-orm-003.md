# Mapping Value Objects with Embeddables or Converters

In Domain-Driven Design (DDD), a Value Object represents a concept defined by its values rather than identity. `Money`, `Address`, `EmailAddress`, `Quantity`, or `DateRange` are commonly Value Objects because they carry their own meaning, validation rules, and comparison semantics. When persisting this model with an ORM such as JPA/Hibernate, the values must be mapped into storage structures without turning them into Entities solely to suit the database.

JPA provides two commonly used mechanisms: **Embeddable** (`@Embeddable` and `@Embedded`) to map a Value Object into multiple columns of the owning record; and **AttributeConverter** (`@Converter` and `@Convert`) to convert a domain attribute into a basic data type that the database can store. The two mechanisms serve different needs. Choosing the right one preserves Value Object semantics, avoids creating artificial identities, and keeps queries, schemas, and migrations controllable.

This lesson covers how to choose between them, how to map `Money`, `Address`, and `EmailAddress`, how to handle equality and immutability, ORM limitations, and architectural options when keeping the domain model independent from persistence.

## 1. Value Objects Do Not Need Identity to Be Persisted

Suppose an `Order` has a total amount and a shipping address. In the domain model:

- `Order` is an Entity with an `OrderId` and its own lifecycle.
- `Money` is a Value Object defined by an amount and currency.
- `Address` is a Value Object defined by address components according to Ordering rules.

When persisting the order, `Money` and `Address` are typically stored alongside the `Order` record, or in dependent tables under `Order` if they are collections. They do not need separate IDs if the business does not track their independent identity and lifecycle.

```mermaid
classDiagram
    class Order {
        OrderId id
        Money total
        Address shippingAddress
    }
    class Money {
        BigDecimal amount
        String currencyCode
    }
    class Address {
        String street
        String city
        String postalCode
        String countryCode
    }
    Order *-- Money : value
    Order *-- Address : value
```

The diagram depicts ownership relationships. Whether `Money` or `Address` is stored in the same table or another table is a persistence decision and does not alter their domain nature.

### 1.1. Do not create an Entity just because the ORM needs a table

A Value Object does not become an Entity simply because multiple fields need to be stored. Adding a generated ID to `Address` when the business only cares about the address value introduces technical identity with no domain meaning. That easily leads to unnecessary Repositories, lifecycles, and update operations.

Create an Entity when a concept truly needs to be identified across changes and has its own lifecycle or rules. If two equivalent values are considered the same value and only exist as part of an owning Aggregate, a Value Object is usually more appropriate.

### 1.2. Distinguishing `@Embedded` and `@EmbeddedId`

`@Embedded` is used to embed a value object into its owning Entity. `@EmbeddedId` uses a value class as the composite primary key of an Entity. An ID class can be a Value Object in the domain model, yet the persistence purpose of `@EmbeddedId` is to identify an Entity. Do not use `@EmbeddedId` for `Money`, `Address`, or ordinary Value Objects.

## 2. Choosing Embeddable or AttributeConverter?

Both mechanisms help the ORM convert domain types, but their mapping capabilities differ.

| Criterion | `@Embeddable` / `@Embedded` | `AttributeConverter` |
|---|---|---|
| Structure | A Value Object composed of multiple attributes | One attribute converted into a single basic data type |
| Typical column count | Multiple columns | One column |
| Querying individual parts | Can access individual properties via path | Usually queried by the converted attribute value |
| Schema constraints | Can specify precision, length, nullable per column | Constraints primarily placed on the target column |
| Suitable cases | `Money(amount, currency)`, `Address(street, city, ...)` | `EmailAddress`, `PhoneNumber`, identifiers with a single storage representation |
| Reusability | Can be embedded into multiple Entities with column overrides | Converter can be reused for the corresponding domain type |

**Choose Embeddable** when the Value Object has multiple components that need to be stored, queried, indexed, or constrained separately in the database. For example, `Money` has `amount` and `currencyCode`; the application may filter by currency or sum by amount.

**Choose AttributeConverter** when the Value Object has a single suitable basic storage representation and does not need splitting across columns. For instance, `EmailAddress` can be stored in a single `VARCHAR` column after validation and normalization.

There is no rule that a Value Object must always use one specific mechanism. Choose based on semantics, querying, schema, and operational needs.

## 3. Mapping Multi-Component Value Objects with `@Embeddable`

`@Embeddable` marks a class whose properties are mapped into the owning Entity's table. `@Embedded` places an instance of that class inside the Entity. A Value Object does not get its own table merely by being declared embeddable.

### 3.1. `Money` example

Suppose Ordering needs to store a total consisting of an amount and a currency code. `Money` can be defined as follows:

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class Money {
    @Column(name = "amount", precision = 19, scale = 4, nullable = false)
    private BigDecimal amount;

    @Column(name = "currency_code", length = 3, nullable = false)
    private String currencyCode;

    // Constructor for ORM provider when reconstituting data.
    protected Money() {}

    public Money(BigDecimal amount, Currency currency) {
        this.amount = normalize(Objects.requireNonNull(amount));
        this.currencyCode = Objects.requireNonNull(currency).getCurrencyCode();
    }

    public BigDecimal amount() {
        return amount;
    }

    public Currency currency() {
        return Currency.getInstance(currencyCode);
    }

    public Money add(Money other) {
        if (!currencyCode.equals(other.currencyCode)) {
            throw new IllegalArgumentException("Cannot add two different currencies");
        }
        return new Money(amount.add(other.amount), currency());
    }

    private static BigDecimal normalize(BigDecimal value) {
        return value.stripTrailingZeros();
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Money money)) return false;
        return currencyCode.equals(money.currencyCode)
            && amount.compareTo(money.amount) == 0;
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount.stripTrailingZeros(), currencyCode);
    }
}
```

In this example:

- `@Embeddable` indicates `Money` is persisted as part of the owning Entity.
- `@Access(AccessType.FIELD)` tells JPA to read/write fields directly; the ORM does not need public setters.
- The business constructor validates data and produces a valid value.
- The `protected` no-argument constructor helps the provider instantiate the object. Some providers have proprietary mechanisms, but this constructor is the broadly portable JPA approach.
- There is no ID and no Repository for `Money`.
- Equality is based on amount and currency. `BigDecimal.equals()` distinguishes scale (`10.0` differs from `10.00`), so the example uses `compareTo()` and normalizes the hash code so equality reflects numerical value.

`scale = 4` is an illustrative schema decision, not a universal rule for all currencies. Financial systems must choose precision, rounding rules, and decimal places according to the currency and business policy. Do not assume `stripTrailingZeros()` replaces rounding rules.

### 3.2. Embedding `Money` into an Entity

```java
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    @Column(name = "order_id", nullable = false)
    private UUID id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(name = "total_amount", precision = 19, scale = 4, nullable = false)
        ),
        @AttributeOverride(
            name = "currencyCode",
            column = @Column(name = "total_currency", length = 3, nullable = false)
        )
    })
    private Money total;

    protected OrderEntity() {}
}
```

`OrderEntity` has one ID; `Money` is flattened into two columns `total_amount` and `total_currency` in the `orders` table. No `money` table or foreign key for `Money` is needed in this mapping.

`@AttributeOverride` overrides column names and configurations at the embedding site. This is useful when the same Value Object type is used for multiple properties with different roles, such as `subtotal`, `tax`, `shippingFee`, and `grandTotal`.

### 3.3. Using the same Embeddable multiple times

If an Entity holds two addresses, such as a billing address and a shipping address, each property needs distinct column names:

```java
@Embedded
@AttributeOverrides({
    @AttributeOverride(name = "street", column = @Column(name = "shipping_street")),
    @AttributeOverride(name = "city", column = @Column(name = "shipping_city")),
    @AttributeOverride(name = "postalCode", column = @Column(name = "shipping_postal_code")),
    @AttributeOverride(name = "countryCode", column = @Column(name = "shipping_country_code"))
})
private Address shippingAddress;

@Embedded
@AttributeOverrides({
    @AttributeOverride(name = "street", column = @Column(name = "billing_street")),
    @AttributeOverride(name = "city", column = @Column(name = "billing_city")),
    @AttributeOverride(name = "postalCode", column = @Column(name = "billing_postal_code")),
    @AttributeOverride(name = "countryCode", column = @Column(name = "billing_country_code"))
})
private Address billingAddress;
```

Without overriding column names, the two properties may collide on default names or depend on the provider's naming strategy. Explicit naming keeps the schema readable, migrations stable, and avoids surprises when changing ORMs.

## 4. Mapping `Address` with Embeddable

`Address` typically consists of multiple components and may need querying or constraints per component, making Embeddable a natural fit.

```java
import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.util.Locale;
import java.util.Objects;

@Embeddable
@Access(AccessType.FIELD)
public class Address {
    @Column(name = "street", length = 200, nullable = false)
    private String street;

    @Column(name = "city", length = 100, nullable = false)
    private String city;

    @Column(name = "postal_code", length = 20)
    private String postalCode;

    @Column(name = "country_code", length = 2, nullable = false)
    private String countryCode;

    protected Address() {}

    public Address(String street, String city, String postalCode, String countryCode) {
        this.street = requireText(street, "street");
        this.city = requireText(city, "city");
        this.postalCode = postalCode == null ? null : postalCode.trim();
        this.countryCode = normalizeCountryCode(countryCode);
    }

    public String street() { return street; }
    public String city() { return city; }
    public String postalCode() { return postalCode; }
    public String countryCode() { return countryCode; }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value.trim();
    }

    private static String normalizeCountryCode(String value) {
        String code = requireText(value, "countryCode").toUpperCase(Locale.ROOT);
        if (!code.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException("Country code must be two letters");
        }
        return code;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Address address)) return false;
        return street.equals(address.street)
            && city.equals(address.city)
            && Objects.equals(postalCode, address.postalCode)
            && countryCode.equals(address.countryCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode, countryCode);
    }
}
```

This example uses a two-character country code and specific required fields as an illustrative policy. Real-world address rules vary across countries; do not enforce a single rigid address structure if the domain must support multiple formats. `Address` equality should also be implemented over the components that truly determine equivalence in the bounded context.

## 5. Mapping Simple Value Objects with `AttributeConverter`

`AttributeConverter<X, Y>` converts a Java attribute of type `X` into a basic database type `Y` for storage in a single column, and converts it back when reading. This mechanism suits Value Objects with a simple storage representation.

For example, `EmailAddress` stored in a single `VARCHAR` column:

```java
public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
        value = value.trim();
        if (!value.matches("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")) {
            throw new IllegalArgumentException("Invalid email");
        }
    }
}
```

Converter:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {

    @Override
    public String convertToDatabaseColumn(EmailAddress attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public EmailAddress convertToEntityAttribute(String dbData) {
        return dbData == null ? null : new EmailAddress(dbData);
    }
}
```

Usage in an Entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class CustomerEntity {
    @Id
    private Long id;

    @Convert(converter = EmailAddressConverter.class)
    @Column(name = "email_address", length = 254, nullable = false)
    private EmailAddress email;

    protected CustomerEntity() {}
}
```

JPA invokes the converter when writing and reading the attribute. The domain model works with `EmailAddress`, while the database stores a string. `EmailAddress` does not need to know about JPA or SQL.

The regex in the example is only a basic format check; it does not prove the address exists or can receive mail. Email verification rules must follow business requirements and actual confirmation workflows.

### 5.1. `autoApply` or explicit `@Convert`?

`@Converter(autoApply = true)` instructs the provider to automatically apply the converter to attributes of matching types across the persistence unit, per JPA rules. It is convenient when every usage of that type shares the same storage representation.

`autoApply = false` paired with explicit `@Convert` gives tighter scope control. This fits cases where a type may be persisted differently by context or only certain attributes need the converter.

Do not enable `autoApply` just to save annotations. If the same Java type has two different storage rules, an automatic converter can cause unpredictable behavior.

### 5.2. Can a Converter map multiple fields to multiple columns?

`AttributeConverter` converts one attribute to one basic type stored in a single column. It is not a mechanism for mapping an object into multiple independent columns. If `Money` needs `amount` and `currencyCode` in two columns, use `@Embeddable`.

Technically, one could serialize all of `Money` into a single string or JSON column and deserialize it back. However, that makes filtering by currency, indexing, constraints, and SQL aggregations harder. Only choose an opaque serialized representation when the database genuinely needs to store it as a single blob and queries do not need to break out individual components.

## 6. Choosing Between Embeddable and Converter Using Practical Cases

| Value Object | Domain Structure | Usually Suitable Mechanism | Reason |
|---|---|---|---|
| `Money` | Amount + currency | Embeddable | Two components need separate storage and querying |
| `Address` | Street, city, postal code, country | Embeddable | Multiple fields and may need per-field filtering/constraints |
| `EmailAddress` | One normalized string | AttributeConverter | Single value with a clear VARCHAR representation |
| `PhoneNumber` | One normalized phone number | AttributeConverter | Can store one E.164 string if the model only needs a single value |
| `DateRange` | Start date + end date | Embeddable | Needs querying per boundary or range checks |
| `Percentage` | One decimal number | Converter or Embeddable | Converter if just one number; Embeddable if it also has unit/type |

These are guidelines, not rigid rules. For example, `PhoneNumber` might need an extension or country context, in which case Embeddable may fit better. `Percentage` might need to store a unit, rate type, or specific rounding policy.

## 7. Nulls, Optionality, and Incomplete Data States

Mapping Value Objects must clarify when the whole value may be absent and when internal components are allowed to be null.

For instance, a shipping address might not yet be provided while an order is in draft status. `shippingAddress` can then be `null` in the model, or represented by another explicit state. When placing the order, the Aggregate enforces the required address before transitioning state.

Do not use a non-null `Address` instance whose fields are all null to represent "no address" if that creates an invalid object. Choose one of these approaches:

- Allow the Value Object attribute to be nullable at the corresponding business stage.
- Use a separate state or result type to represent "not yet provided".
- Only construct the Value Object when all required components are present.

### 7.1. Null for an entire Embeddable

When all columns of an embeddable are nullable and contain no data, how the provider reconstructs the attribute must be verified against the JPA/Hibernate version and mapping configuration. Do not rely on assuming every all-null column combination is converted into a `null` object identically across all providers.

If distinguishing "no address" from "address with some unknown fields" is important, model that explicitly and test against the actual provider. A presence flag column or separate status can be used when those cases must be distinguished.

### 7.2. Do not let legacy data create invalid Value Objects

When reading data from the database, constructors or converters may reject invalid data. This is good for protecting the domain model, yet historical data might not conform to current rules. A migration plan or data transformation step is needed before enabling stricter validation.

Do not silently replace bad data with default values, as that can mask data corruption. If legacy compatibility is needed, define an explicit transformation policy and record which rows need remediation.

## 8. Value Object Immutability and JPA Requirements

Value Objects are usually immutable after creation. This keeps equality stable, avoids side effects, and makes sharing values safe. However, JPA needs a way to instantiate objects and populate data from the database.

Points to consider:

- Embeddables typically require a `public` or `protected` no-argument constructor so the provider can instantiate them per JPA conventions.
- Use field access so the provider can populate fields via persistence mechanisms while the domain API provides no public setters.
- Avoid exposing setters merely to make the ORM work; setters create avenues to mutate Value Objects after creation.
- Some providers offer better support for immutable structures or records, but such capabilities may depend on version and are not always portable across JPA.
- With `AttributeConverter`, the Value Object can be a record or immutable class because the converter constructs the instance directly from basic data.

In the `Money` example, fields are non-`final` for broad provider compatibility, while the public API exposes no setters. Domain code only creates new values via constructors or methods returning a new `Money`. The ORM can populate fields via reflection according to the mapping.

If the domain model must remain completely independent of JPA or strictly use Java records/final classes, keep the domain Value Objects pure and create a separate persistence representation for the mapper to convert.

## 9. Querying Mapped Value Objects

### 9.1. Querying Embeddable properties

Because Embeddable components are mapped to columns, JPQL can reference their paths. For example, finding orders whose total matches a currency:

```jpql
select o
from OrderEntity o
where o.total.currencyCode = :currencyCode
```

Or filtering by a monetary threshold in a specific currency:

```jpql
select o
from OrderEntity o
where o.total.currencyCode = :currencyCode
  and o.total.amount >= :minimumAmount
```

Splitting into separate columns allows the database to create appropriate indexes or constraints. Remember that comparing monetary amounts must account for currency; never compare `amount` values across different currencies as if they shared the same unit.

### 9.2. Querying Converter-backed properties

With `EmailAddress`, the Java property remains typed as `EmailAddress`, while the column stores a string. You can query via the converted attribute in JPQL according to provider/JPA support:

```jpql
select c
from CustomerEntity c
where c.email = :email
```

In JPQL, pass the parameter as `EmailAddress` and verify that your provider version applies the converter to attribute paths. Be especially careful with native SQL or function expressions: native SQL operates directly on storage columns and therefore must use the database representation, such as the normalized email string.

## 10. Embeddables in Collections: `@ElementCollection`

If an Aggregate holds multiple Value Objects of the same type—such as a list of contact addresses or tags—you can use `@ElementCollection` combined with `@CollectionTable`. The elements still have no independent identity in the model.

Example of a `Tag` Value Object collection:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class Tag {
    @Column(name = "tag_value", length = 50, nullable = false)
    private String value;

    protected Tag() {}

    public Tag(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Tag must not be blank");
        }
        this.value = value.trim();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Tag tag && value.equals(tag.value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(value);
    }
}
```

The entity owning the collection is mapped in a separate file:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderWithTags {
    @Id
    private UUID id;

    @ElementCollection
    @CollectionTable(
        name = "order_tags",
        joinColumns = @JoinColumn(name = "order_id")
    )
    private List<Tag> tags = new ArrayList<>();

    protected OrderWithTags() {}
}
```

Rows in `order_tags` depend on `Order` and do not represent Entities with an independent lifecycle. If a tag needs its own identity, history, state, or independent management, consider modeling it as an Entity instead of `@ElementCollection`.

For ordered collections, `@OrderColumn` can be used; for Sets, define element equality and corresponding unique constraints. ORM mapping does not automatically enforce business rules regarding duplicates or ordering.

## 11. Keeping the Domain Model Independent of the ORM

There are two common architectural approaches.

### 11.1. Placing persistence annotations directly on Value Objects

For example, `Money` acts as both a domain class and carries `@Embeddable` and `@Column`. This approach is simple, requires fewer conversion classes, and fits applications with moderate models that accept the domain layer depending on JPA.

Advantages:

- Less mapping code and fewer intermediate classes.
- Domain objects are loaded directly by the ORM.
- Easy to implement with a straightforward persistence model.

Limitations:

- Domain classes depend on JPA annotations and instantiation requirements.
- Certain design choices such as records/final classes may be constrained by the provider.
- When the same domain model requires multiple schemas or multiple persistence technologies, annotations can increase coupling.

### 11.2. Separating the Persistence Model and Domain Model

If a pure domain model is desired, create a separate persistence representation:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

// Domain model: no JPA dependency. The two classes below illustrate two separate files.
record DomainMoney(BigDecimal amount, Currency currency) {
    public DomainMoney {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}

// Persistence representation: depends on JPA.
@Embeddable
public class MoneyEmbeddable {
    @Column(name = "amount", precision = 19, scale = 4)
    private BigDecimal amount;

    @Column(name = "currency_code", length = 3)
    private String currencyCode;

    protected MoneyEmbeddable() {}

    static MoneyEmbeddable from(DomainMoney money) {
        MoneyEmbeddable value = new MoneyEmbeddable();
        value.amount = money.amount();
        value.currencyCode = money.currency().getCurrencyCode();
        return value;
    }

    DomainMoney toDomain() {
        return new DomainMoney(amount, Currency.getInstance(currencyCode));
    }
}
```

A mapper converts between the domain object and the persistence representation. This keeps the domain model independent but adds code and requires mapping tests. Do not separate merely to create identical duplicate classes if the architectural benefit is unclear.

### 11.3. Choosing the appropriate separation level

| Situation | Usually Suitable Approach |
|---|---|
| Small application, JPA is the sole persistence, simple mapping | Direct annotations may suffice |
| Domain model must be framework-independent or use multiple persistence mechanisms | Separate persistence model and mapper |
| Simple single-value Value Object, clear converter | `AttributeConverter` |
| Multi-field Value Object needing separate queries | Embeddable or multi-column persistence representation |
| Provider supports records, but portable JPA is needed | Check provider/version; consider a standard embeddable class |

The goal is not to avoid every annotation at all costs. The goal is to ensure persistence decisions do not alter business meaning or couple the domain model too deeply to a framework.

## 12. Schemas, Migrations, and Constraints

Mapping Value Objects creates columns in the schema, so changing a Value Object's structure can mean a schema change. For example, adding `districtCode` to `Address` may require adding a column, backfilling legacy data, and updating queries.

Things to manage:

- Name columns clearly and consistently; use `@AttributeOverride` when embedding the same type multiple times.
- Declare `nullable`, `length`, `precision`, and `scale` according to real data rules.
- Use database constraints for data conditions enforceable at the storage layer, such as `NOT NULL`, `CHECK`, or `UNIQUE` where appropriate.
- Do not treat database constraints as a substitute for domain behavior; constraints are an extra safety layer and must stay aligned with domain rules.
- Execute schema migrations in controlled order; avoid relying solely on `ddl-auto=update` in production.
- When changing how a converter normalizes data, inspect persisted rows to avoid having two representations of the same value.

For example, `currency_code` should have an appropriate length limit and valid values per the supported currency list. `amount` needs sufficient precision/scale for business values. These bounds must stay consistent across the Value Object, converter, schema, and financial policy.

## 13. Testing Value Object Mapping

Tests must prove both domain semantics and accurate ORM data conversion.

### 13.1. Unit tests for Value Objects

- Invalid values are rejected upon creation.
- Equality accurately reflects value and normalization rules.
- `Money` refuses to add two different currencies.
- `EmailAddress` normalizes and validates according to policy.
- Value Objects do not allow state mutation via public APIs.

Example:

```java
@Test
void moneyEqualityIgnoresBigDecimalScale() {
    Money a = new Money(new BigDecimal("10.0"), Currency.getInstance("VND"));
    Money b = new Money(new BigDecimal("10.00"), Currency.getInstance("VND"));

    assertEquals(a, b);
    assertEquals(a.hashCode(), b.hashCode());
}
```

### 13.2. Persistence integration tests

For Embeddables:

- Persist an Entity containing `Money` and read it back.
- Verify the amount and currency are stored in the expected columns.
- Embed the same Value Object type in two fields with `@AttributeOverride` and verify there are no column collisions.
- Query by individual embeddable properties.
- Test behavior when all or part of the columns are nullable.

For Converters:

- Write `EmailAddress` and verify the column holds the expected representation.
- Read data and verify the converter reconstructs the Value Object.
- Test `null`, invalid strings, and historical data.
- Verify query parameters apply the converter properly on the provider in use.

Run integration tests against a database/provider close to production. In-memory databases may not fully reproduce differences in precision, collation, constraints, or SQL behavior of the real database engine.

## 14. Common Mistakes

- **Creating an Entity for every Value Object:** adds identity and Repositories with no domain meaning.
- **Using a Converter for a multi-field object that needs querying:** serializing into one column hampers filtering, indexing, and constraints.
- **Using Embeddable for a simple single-value type needing no structure:** can add unnecessary annotations and mapping; a Converter may be clearer.
- **Forgetting `@AttributeOverride` when embedding the same type multiple times:** column names collide or depend on naming strategies.
- **Confusing `@Embedded` with `@EmbeddedId`:** using the primary key mechanism for ordinary Value Objects.
- **Using `autoApply = true` without control:** the converter is applied where storage rules differ.
- **Assuming `AttributeConverter` maps multiple columns:** converters translate one attribute to one basic database value.
- **Exposing setters just for the ORM to work:** opens a path to mutate Value Objects outside domain behavior.
- **Assuming `record` is always portably supported by JPA as an Embeddable class:** support depends on version and provider.
- **Ignoring nulls and legacy data:** the ORM may load data that fails to construct a valid Value Object.
- **Overlooking `BigDecimal` equality:** `10.0` and `10.00` may differ under `equals()` despite having the same numeric value.
- **Relying entirely on schema generation:** production migrations must be managed and tested.
- **Letting domain classes depend on persistence without thought:** the framework can dictate constructors, fields, and model organization.

## 15. Process for Choosing and Implementing Mapping

When bringing a Value Object to persistence, follow this sequence:

1. **Identify domain semantics:** what components make up the Value Object, and what are its equality and invariants?
2. **Identify query needs:** do individual components need filtering, sorting, indexing, or constraints?
3. **Choose the mechanism:** multiple independent fields usually use Embeddable; a single basic representation usually uses Converter.
4. **Design the schema:** specify column names, types, nullability, precision, scale, and constraints.
5. **Design instantiation:** ensure domain constructors/factories validate data; decide whether to use a separate persistence model.
6. **Write mapper or annotations:** keep ORM details from leaking into business behavior.
7. **Write tests:** unit tests for the Value Object and integration tests for persist/load/query.
8. **Plan migrations:** convert legacy data and verify compatibility before release.

```mermaid
flowchart TD
    A[Value Object in domain model] --> B{Multiple components needing separate storage/querying?}
    B -->|Yes| C[@Embeddable + @Embedded]
    B -->|No| D{Single basic database representation?}
    D -->|Yes| E[AttributeConverter]
    D -->|No| F[Design suitable persistence representation]
    C --> G[Name columns and override if needed]
    E --> H[Define converter and scope]
    F --> I[Mapper between domain and persistence]
    G --> J[Test persist/load/query]
    H --> J
    I --> J
    J --> K[Migration and data verification]
```

## 16. Value Object Mapping Checklist

Before finalizing the mapping, check:

- [ ] The Value Object is defined by value and has no artificial identity.
- [ ] Embeddable or Converter was chosen based on structure and query requirements.
- [ ] Embeddable has a constructor and access strategy compatible with the provider.
- [ ] Columns have clear names, types, precision, scale, length, and nullability.
- [ ] Repeated embedding sites use `@AttributeOverride` where needed.
- [ ] Converter handles `null`, invalid data, and normalization consistently.
- [ ] `autoApply` is enabled only when every usage of the type follows the same storage rule.
- [ ] Equality and hash code accurately reflect domain values.
- [ ] Domain API exposes no setters solely for ORM purposes.
- [ ] It is clearly decided whether the domain model carries JPA annotations or uses a separate persistence model.
- [ ] Queries on Value Object components work properly.
- [ ] Integration tests run against an appropriate provider/database.
- [ ] Schema migrations and historical data have been accounted for.

## 17. Self-Check Questions

1. Why do Value Objects not need their own identity to be persisted in a database?
2. What is the difference between `@Embeddable`/`@Embedded` and `AttributeConverter`?
3. Why is `Money(amount, currencyCode)` usually better suited for Embeddable than a Converter storing a single blob?
4. What problem does `@AttributeOverride` solve when an Entity embeds the same Value Object type multiple times?
5. When is `@Converter(autoApply = true)` appropriate, and when should explicit `@Convert` be used?
6. Why should `@Embedded` not be confused with `@EmbeddedId`?
7. How do JPA constructors and field access affect immutable Value Object design?
8. Why must null semantics and legacy data be checked when a converter reconstitutes a Value Object?
9. When should a domain Value Object be separated from its persistence representation?
10. What tests prove that Value Object mapping works correctly with the actual ORM and database?

## Conclusion

Embeddables are appropriate when a Value Object has multiple components that need to be stored in separate columns and queried independently. AttributeConverters are appropriate when a Value Object has a single basic database representation, such as a string or number. Both mechanisms allow the domain model to use semantic types rather than working directly with primitives.

Start from the structure and rules of the Value Object, then examine query and schema requirements to choose the mapping. Keep equality, validation, and behavior in the domain model; manage ORM details at the persistence boundary according to the degree of coupling your architecture accepts. Test round-trips, queries, nulls, and migrations so data is persisted and restored while preserving its true business meaning.
