# Separating Internal Models from External System Formats

When an application exchanges data with APIs, SDKs, databases, message brokers, or files produced by other systems, it must understand the format published by that system. That format can change across versions, providers, or storage layouts. If the internal business model directly uses external data types and conventions, changes at the integration boundary can propagate deep into many parts of the application.

Loose coupling design requires separating the **internal model** from the **external interchange format**. The internal model expresses concepts, rules, and invariants owned by the application. The external format expresses how another system sends or receives data. An adapter or translation layer at the boundary is responsible for mapping between the two sides.

For example, a partner system might send order status as PAYMENT_OK, monetary amounts as integers in the smallest unit, and timestamps as ISO 8601 strings. The internal model might use OrderStatus.PAID, a Money type, and Instant. Business modules only need to understand paid status, monetary value, and meaningful timestamps; they do not need to depend on JSON field names or partner conventions.

## 1. Why Not Use External Formats Directly?

External formats are usually designed around the needs of the provider or protocol. They may be optimized for transport, storage, or backward compatibility, rather than fitting the application's domain language and rules.

Common differences include:

- **Field names and structures:** APIs use order_ref, total_amount_minor, or nested structures different from the business model.
- **Data types:** money represented as integers, dates/times as strings, identifiers as free-form strings, or statuses as short codes.
- **Semantics:** an APPROVED status from a provider might mean only that a transaction is authorized, not necessarily settled.
- **Null and default rules:** missing fields, null, empty strings, or 0 may carry different meanings.
- **Versioning:** fields are renamed, added, removed, or moved to a different structure.
- **Technical details:** SDKs may require library-specific objects, annotations, exceptions, and data types.

If provider DTOs are used inside business logic, components may have to import the SDK, read field names directly, and handle vendor-specific statuses. When the provider changes its schema, the team must update not only the adapter, but also services, domain objects, tests, and sometimes the user interface.

Example of spreading coupling:

~~~mermaid
flowchart TB
    A[External JSON / Provider SDK]
    B[Order Service]
    C[Pricing Policy]
    D[Reporting]
    E[User Interface]
    A --> B
    A --> C
    A --> D
    A --> E
~~~

In this diagram, multiple parts of the application know the external format. Changing a field or status meaning can force multiple components to update.

With a translation boundary:

~~~mermaid
flowchart LR
    A[External API / SDK] --> B[Integration Adapter]
    B --> C[Internal Domain Model]
    C --> D[Application Services]
    D --> E[Domain Policies]
~~~

The adapter absorbs differences in format and protocol. Business logic works with a stable internal model expressed in the application's language.

## 2. Distinguishing Domain Models, DTOs, and Provider Models

Three types of models commonly appear in an integration:

| Model Type | Purpose | Examples |
| --- | --- | --- |
| Internal domain model | Expresses concepts, rules, and invariants owned by the application | Order, Money, OrderStatus |
| Interchange DTO (data transfer object) | Represents data at a specific boundary | PartnerOrderResponse, CreateShipmentRequest |
| SDK or provider model | Reflects the external technology's API and data types | VendorOrder, ProviderPaymentStatus |

A DTO is not necessarily a domain model. DTOs usually prioritize transport structure and may include optional fields, status codes, or nested data. Domain models prioritize correctness and business semantics; they may use dedicated value types, validated constructors, and methods protecting invariants.

Similarly, ORM entities should not become a shared contract across all layers. An entity may reflect storage schemas, table relationships, lazy loading, or framework annotations. If business logic and APIs share that entity, database changes can alter external contracts as well.

A practical guideline:

- DTOs belong to communication boundaries.
- Domain models belong to modules owning business rules.
- SDK or provider data types stay inside integration adapters.
- Conversion between them occurs at a boundary with a clear owner.

There is no need to create an extra model layer for every object if both sides truly share the same semantics and change lifecycle. Separating layers is useful when it prevents a volatile format from dictating the internal model or when the two sides have different responsibilities.

## 3. Example: Mapping a Partner API Response into an Internal Model

Suppose a partner system sends order information as JSON:

~~~json
{
  "order_number": "ORD-2048",
  "status_code": "PAYMENT_OK",
  "total_amount_minor": 12500000,
  "currency_code": "VND",
  "created_at": "2026-11-18T09:30:00+07:00"
}
~~~

This is the partner's interchange contract. The application can define a DTO solely for reading the payload:

~~~java
public record PartnerOrderResponse(
        @JsonProperty("order_number") String orderNumber,
        @JsonProperty("status_code") String statusCode,
        @JsonProperty("total_amount_minor") long totalAmountMinor,
        @JsonProperty("currency_code") String currencyCode,
        @JsonProperty("created_at") String createdAt
) {}
~~~

The internal model uses semantically rich types:

~~~java
public enum OrderStatus {
    CREATED,
    PAYMENT_AUTHORIZED,
    PAID,
    CANCELLED
}

public record OrderSnapshot(
        OrderNumber number,
        OrderStatus status,
        Money total,
        Instant createdAt
) {}
~~~

The adapter or mapper converts the DTO into the internal model:

~~~java
public final class PartnerOrderMapper {
    public OrderSnapshot toDomain(PartnerOrderResponse source) {
        OrderStatus status = switch (source.statusCode()) {
            case "NEW" -> OrderStatus.CREATED;
            case "PAYMENT_AUTHORIZED" -> OrderStatus.PAYMENT_AUTHORIZED;
            case "PAYMENT_OK" -> OrderStatus.PAID;
            case "VOIDED" -> OrderStatus.CANCELLED;
            default -> throw new UnsupportedPartnerStatusException(
                    source.statusCode()
            );
        };

        Currency currency = Currency.getInstance(source.currencyCode());
        Money total = Money.fromMinorUnits(
                source.totalAmountMinor(),
                currency
        );
        Instant createdAt = OffsetDateTime.parse(
                source.createdAt()
        ).toInstant();

        return new OrderSnapshot(
                OrderNumber.parse(source.orderNumber()),
                status,
                total,
                createdAt
        );
    }
}
~~~

In this example, the mapper makes explicit conversion decisions:

- The PAYMENT_OK code is mapped to the domain status PAID.
- The amount is converted into a Money type with a currency unit.
- The timestamp with offset is converted to Instant, representing an exact point on the timeline.
- Unknown status codes are not automatically treated as success or replaced with a default status.

Mapping PAYMENT_OK to PAID is only accurate if the partner contract confirms the transaction has been captured or settled according to the domain's definition. If that code only means funds were authorized, it must map to PAYMENT_AUTHORIZED. Do not infer semantics solely from status code names.

Money.fromMinorUnits is an illustrative domain method. Unit conversion must rely on contract conventions and the currency's decimal places; do not assume every currency has two decimal places. Likewise, OrderNumber.parse must validate format according to the application's rules.

After conversion, Order Service only receives OrderSnapshot. It does not need to import PartnerOrderResponse, know JSON field names, or compare the string PAYMENT_OK.

## 4. Placing Mappers at the Right Boundary

Mappers should belong to the adapter or integration layer responsible for the external format. Do not let each consumer convert payloads in its own way, because the same field could be interpreted differently across places.

~~~mermaid
flowchart LR
    subgraph EXT["External Boundary"]
        J[Partner JSON]
        DTO[PartnerOrderResponse]
    end
    subgraph INT["Internal Application"]
        M[PartnerOrderMapper]
        D[OrderSnapshot / Domain Model]
        S[Order Application Service]
    end
    J --> DTO
    DTO --> M
    M --> D
    D --> S
~~~

An integration adapter can perform these steps:

1. Receive data from an HTTP client, message broker, or file reader.
2. Decode data into a DTO belonging to the external contract.
3. Validate payload structure and required fields.
4. Map values to internal data types and semantics.
5. Call an application service or emit a valid domain object.
6. Translate protocol or mapping errors into meaningful integration errors.

Business logic should not invoke provider mappers everywhere. Consumers should only receive data after it has crossed the boundary and been interpreted according to the model the consumer owns.

## 5. Converting Both Outbound and Inbound Directions

Separating internal models applies not only when receiving data. When sending requests outward, the application also needs to convert the internal model into the format required by the target system.

For example, the internal model represents a delivery request:

~~~java
public record DeliveryRequest(
        OrderNumber orderNumber,
        Address destination,
        List<OrderLine> lines
) {}
~~~

The partner API requires its own structure:

~~~java
public record CarrierShipmentRequest(
        @JsonProperty("merchant_order_code") String merchantOrderCode,
        @JsonProperty("ship_to") CarrierAddress shipTo,
        @JsonProperty("parcels") List<CarrierParcel> parcels
) {}
~~~

The mapper converts the internal model into the partner DTO:

~~~java
public final class CarrierRequestMapper {
    public CarrierShipmentRequest toExternal(DeliveryRequest source) {
        List<CarrierParcel> parcels = source.lines().stream()
                .map(line -> new CarrierParcel(
                        line.sku().value(),
                        line.quantity()
                ))
                .toList();

        return new CarrierShipmentRequest(
                source.orderNumber().value(),
                CarrierAddress.from(source.destination()),
                parcels
        );
    }
}
~~~

The business system continues working with DeliveryRequest and Address. Only the adapter knows that the partner uses merchant_order_code, ship_to, and parcels.

In a bidirectional integration, there should be two separate conversion functions:

- toExternal: internal model to request or event matching the external contract.
- toDomain or toInternal: external response or event to the internal model.

Do not use a single DTO for both requests and responses if the two directions have different fields, ownership, or semantics. Also avoid reusing a partner's DTO for the application's own public API, as doing so binds internal contracts to an external design.

## 6. Preserving Semantics When Mapping Data

Format conversion is not just renaming fields. A mapper must preserve data meaning and reject cases that cannot be safely interpreted.

### Statuses and Enums

Do not map every unknown code to CREATED, FAILED, or a default status. That can cause the system to execute the wrong workflow. Depending on data type, you can choose one of these approaches:

- Reject the message and send it to a dead-letter queue if the new status prevents safe business processing.
- Store the payload in a quarantine area and alert so the adapter can be updated.
- Use an Unknown type at the integration layer if the consumer can hold an uninterpreted status without violating invariants.
- Add support for the new status after verifying semantics with the contract owner.

For statuses affecting money, permissions, or order lifecycles, never silently treat an unknown value as success.

### Currencies and Measurements

Some APIs send money as integers in the smallest unit; others send decimals and currency codes. Mappers must know the exact units, precision, rounding rules, and negative number representations. Do not use floating point to store or calculate money if it can cause precision errors.

### Dates, Times, and Timezones

Date-time strings may contain offsets, timezones, or no timezone info. Only convert to Instant when the payload determines a specific point in time. If the data is a business date like birth date or invoice date, use a date type without time-of-day; do not attach a timezone arbitrarily. If a payload lacks a timezone when the contract requires one, establish a clear rule rather than relying on the server's timezone.

### Missing Fields, Nulls, and Default Values

You must distinguish:

- Absent field: the partner may not support or did not send the information.
- Field with null value: the contract may explicitly express the absence of a value.
- Field as empty string: may be invalid data or a valid value per the contract.
- Field as 0 or false: usually a real value, not synonymous with missing.

Do not automatically replace every missing field with a default value. If a required field is missing, report a contract error. If an optional field is missing, preserve the absent-data state using an appropriate type.

### Identifiers

External identifiers and internal identifiers do not have to be identical. A mapping table or dedicated value object may be needed to hold external references. Avoid using a provider's string ID as an internal primary key if doing so couples the domain model to the provider.

## 7. Handling Versioning and Schema Changes

External formats can evolve independently of the application. A new API version can rename fields, add statuses, or change nested structures. Isolating DTOs and mappers helps contain changes, yet a compatibility policy is still needed.

| External Change | How the Adapter Can Handle It |
| --- | --- |
| Optional field added | Ignore if unneeded, or map when the application supports it |
| New status added | Verify semantics then add mapping; quarantine if not yet understood |
| Field renamed | Update DTO or decoding configuration inside the adapter |
| Data type changed | Convert with validation and boundary value tests |
| Required field removed | Identify replacement strategy; do not fabricate fake values |
| Field meaning changed | Treat as a contract change; assess business impact |

If multiple versions must be supported simultaneously, separate DTOs per version can be mapped to the same internal model:

~~~mermaid
flowchart TB
    A[Partner API v1 DTO] --> M[Version-specific mapper]
    B[Partner API v2 DTO] --> N[Version-specific mapper]
    M --> D[Internal Domain Model]
    N --> D
~~~

Thus, the internal model does not need fields that exist solely because of the partner's version history. However, do not create versioned mapper suites if the system only supports one stable contract and has no compatibility requirements. Only add complexity when a real need exists.

## 8. Do Not Let the Internal Model Become an Overly Large Common Format

Separating the internal model from external formats does not mean creating one giant canonical model used by every system. Two partners may use the same word with different semantics; forcing them into one shared structure can create many optional fields, special flags, and confusing branches.

Choose models based on responsibility and bounded contexts:

- Domain models should express the language and rules owned by one context.
- Each partner's adapter is responsible for converting that partner's data.
- If two contexts have different concepts, use integration contracts and map between models instead of sharing one entity.
- Use a shared interchange model only when parties genuinely agree on semantics and have reason to govern the contract together.

For example, Customer in Sales might represent the buyer and shipping address; CustomerAccount in Billing might represent the account responsible for payment. Both may relate to the same person or organization, yet do not necessarily have to be a single domain object.

## 9. Practices That Easily Create Tight Coupling

| Practice | Consequence |
| --- | --- |
| Using SDK DTOs directly in domain services | Business model depends on vendor library and version |
| Serializing ORM entities directly into public JSON | Storage schema changes can alter the API |
| Letting each consumer read and interpret status codes | Mapping rules are duplicated and may become inconsistent |
| Converting unknown fields into default values | Hides incompatible data and can corrupt business logic |
| Using one giant DTO for multiple partners | Model fills with optional flags and ownership becomes unclear |
| Creating generic mappers without semantic rules | Only renames fields without protecting the internal model |
| Putting internal data types into public APIs | Consumers become coupled to details they do not own |

A good mapper does more than keep code clean. It provides a single point for validation, logging, metrics, and handling incompatible data. Yet a mapper should not become a place containing all business rules. If conversion needs a domain policy decision, call the domain model or service owning that policy.

## 10. Testing Conversions and Contracts

Because a mapper sits on the boundary between two models, tests are needed to prove data converts accurately without losing meaning.

### Testing Mappers

Mapper tests should cover:

- Normal values: complete fields, valid statuses and units.
- Boundary values: large amounts, zero quantity if permitted, timestamps near day boundaries.
- Missing or null values: required and optional fields.
- Unknown status codes: verify the system rejects or quarantines according to policy.
- Malformed data: unsupported currencies, invalid timestamps, or malformed identifiers.
- Bidirectional conversion: outbound data satisfies the receiver's schema and semantics.

Example:

~~~java
@Test
void mapsPartnerPaymentStatusToInternalStatus() {
    var source = new PartnerOrderResponse(
            "ORD-2048",
            "PAYMENT_OK",
            12_500_000L,
            "VND",
            "2026-11-18T09:30:00+07:00"
    );

    OrderSnapshot result = new PartnerOrderMapper().toDomain(source);

    assertEquals(OrderStatus.PAID, result.status());
    assertEquals(OrderNumber.parse("ORD-2048"), result.number());
    assertEquals(Instant.parse("2026-11-18T02:30:00Z"), result.createdAt());
}
~~~

This test verifies both status mapping and conversion of an offset timestamp to a UTC instant. Comparing Money should verify both amount and currency, not just numeric values.

### Testing External Contracts

Mapper tests do not prove real partners still send the expected schema. Contract tests or integration tests are needed to verify:

- Real payloads decode into the DTO.
- Required fields, enums, and formats are accurately defined.
- Outbound requests satisfy external API schemas and rules.
- Version changes are detected before deployment.
- Internal consumers receive only converted models.

If sample payloads or sandboxes exist, use them to verify adapters. Fixtures should be managed by contract version and have clear provenance.

## 11. Process for Separating Models When Integrating a New System

You can follow these steps:

1. **Read the external contract:** identify schemas, data types, status codes, nullability rules, versions, and errors.
2. **Define internal semantics:** clarify which concepts the application needs, which invariants apply, and which component owns the data.
3. **Design boundary-specific DTOs:** name them after the external system or protocol; do not bring DTOs into the domain.
4. **Design the internal model:** use value objects, enums, and types expressing the domain language accurately.
5. **Write intentional mappers:** convert names, types, units, statuses, times, and identifiers; handle incompatible cases explicitly.
6. **Place mappers inside adapters:** keep SDK calls, HTTP, or message decoding at the integration boundary.
7. **Test:** test mappers, contracts, and integrations, including malformed, missing, and cross-version data.
8. **Observe operations:** log mapping errors, payload versions, and correlation IDs without logging sensitive data.

Before wrapping up, ask yourself:

- Do domain services import external DTOs or SDKs?
- Does the internal model carry partner-specific field names, status codes, or formatting rules?
- Is there a single place responsible for mapping data?
- Are unknown status codes and missing fields handled safely?
- Can schema changes be absorbed within the adapter?
- Do tests catch discrepancies in currencies, dates/times, statuses, and identifiers?

## 12. Conclusion

Separating internal models from external formats lets applications retain ownership over business language, rules, and invariants. DTOs reflect interchange contracts; domain models reflect the meaning the application needs; adapters and mappers handle conversion between the two sides.

When conversion is placed at the right boundary, data is validated clearly, semantics are preserved, and contracts are tested, changes in external APIs, SDKs, or schemas are less likely to leak into business logic. Create just enough abstraction to isolate real differences, keep internal models understandable, and avoid turning them into mirrors of a provider or transport format.
