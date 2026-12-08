# Designing an Anti-Corruption Layer to Isolate Legacy Systems or External Providers

In Domain-Driven Design (DDD), each Bounded Context has its own model, terminology, and rules. When a context needs to integrate with a legacy system or external vendor service, the two sides rarely share the same understanding of data. An external system may use cryptic status codes, legacy data structures, different units of measure, or a model shaped around its own technical limitations. If those concepts are brought directly into the domain model, the internal context's language gradually becomes dominated by the external model.

An **Anti-Corruption Layer (ACL)** is a translation and isolation layer that protects the model of the context being built. The ACL ingests external protocols or data structures, interprets them in the internal context's language, and converts internal requests into formats the external system understands. As a result, the domain model retains its own terminology, invariants, and design while still leveraging the capabilities of the legacy system or vendor.

This lesson covers when an ACL is needed, how to identify upstream/downstream boundaries, how to design ports and adapters, how to translate data and errors, how to test integration contracts, and when a full ACL is unnecessary.

## 1. The Problem of Letting External Models Intrude into the Domain Model

Suppose the Ordering bounded context needs product information from a legacy Catalog system. The legacy system returns data like this:

```json
{
  "ITEM_NO": "SKU-1042",
  "ITEM_DESC": "Wireless keyboard",
  "SELL_ST": "A",
  "UNIT_PRC": "129900.00",
  "CURR": "VND",
  "UOM": "EA"
}
```

The field names are abbreviations following the legacy system's conventions. Status `A` may mean available for sale, while `D` means discontinued. If Ordering uses these fields directly, concepts like `SELL_ST`, `UNIT_PRC`, or `UOM` can leak into the domain model. Every use case must know how to interpret status codes and monetary strings.

This creates several problems:

- Internal terminology gets mixed with vendor terms and structures.
- Conversion rules are duplicated across every place calling the API.
- When the vendor renames fields or changes status codes, multiple internal components must be modified.
- The domain model becomes coupled to external protocol details, JSON, or schemas.
- Invalid or unsupported data can travel deep into Aggregates before being detected.
- Business tests have to construct objects matching vendor structures rather than internal language.

An ACL consolidates interpretation into a deliberate boundary. Inside Ordering, the application works with `Sku`, `ProductSnapshot`, `Money`, and `ProductAvailability`; outside, the adapter handles `ITEM_NO`, `UNIT_PRC`, `SELL_ST`, and the legacy Catalog protocol.

## 2. ACL in the Context Map

A Context Map describes relationships between Bounded Contexts and how they collaborate. When one context consumes a model or service provided by another context, the upstream/downstream relationship helps identify which side influences the integration contract.

- **Upstream:** the context or system providing capabilities, data, or contracts used by another party.
- **Downstream:** the context consuming capabilities or data from upstream and having to adapt to that contract to some degree.
- **ACL:** a mechanism on the downstream side to translate the upstream model into the internal model and keep external changes from leaking into the domain model.

```mermaid
flowchart LR
    A[Legacy Catalog / Supplier API] -->|External contract| B[ACL Adapter]
    B --> C[Translator / Mapper]
    C -->|Internal model| D[Ordering Application]
    D --> E[Ordering Domain Model]
```

The ACL typically lives on the downstream side because that is where the internal model needs protection. It does not require building a separate microservice. An ACL can be a module, adapter, gateway, or group of mappers within the same application, as long as boundaries and responsibilities are explicit.

### 2.1. An ACL Does Not Change Model Ownership

Ordering owns `Order`, `Sku`, `Money`, and its ordering rules. The legacy Catalog owns the `SELL_ST` codes, price representation, and its protocol. The ACL translates between the two sides; it does not make Ordering the owner of Catalog data, nor does it let Catalog dictate Order's internal invariants.

### 2.2. An ACL Is Not Necessarily a Standalone Context Map Relationship

An ACL is a way of implementing an integration boundary, commonly used in a downstream-to-upstream relationship. Context Maps also include relationships such as Conformist, Shared Kernel, Customer-Supplier, Partnership, or Published Language. Choose the appropriate relationship first, then determine whether an ACL is needed.

## 3. When Should You Use an Anti-Corruption Layer?

An ACL is useful when the external model or protocol differs significantly from the internal model, or when direct coupling would drive up change costs.

Some indicators:

- Legacy systems use cryptic schemas, status codes, or field names.
- A vendor's terminology does not fit the context's ubiquitous language.
- An external API merges concepts that the domain model needs to distinguish.
- Units of measure, currencies, timezones, or rounding rules differ.
- External contracts change frequently or have multiple versions.
- The external system returns errors and status codes in ways ill-suited to internal use cases.
- Multiple adapters need to share a common translation and normalization policy.
- You may need to replace a vendor in the future without rewriting the domain model.

Not every integration needs a heavy ACL. If an external API already has a simple, stable model close to the internal language, a thin adapter may suffice. An ACL must provide concrete protective value; if it merely forwards every field without translation rules, it can become a pass-through layer that adds complexity.

## 4. Boundary Design: Internal Ports and External Adapters

A common implementation pattern is to let the application/domain layer define a port tailored to use-case needs. An adapter in the infrastructure layer implements the port by calling an API, SDK, SOAP service, message broker, or legacy database.

The port should use the internal context's types and terminology. Do not put `LegacyProductResponse`, `HttpResponse`, `JsonNode`, or vendor SDK classes into the port signature.

Example port in Ordering:

```java
import java.util.Optional;

public interface ProductCatalog {
    Optional<ProductSnapshot> findBySku(Sku sku);
}
```

Minimal domain types:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Sku(String value) {
    public Sku {
        Objects.requireNonNull(value);
        value = value.trim();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("SKU must not be empty");
        }
    }
}

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Price must not be negative");
        }
    }
}

public enum ProductAvailability {
    AVAILABLE,
    DISCONTINUED
}

public record ProductSnapshot(
    Sku sku,
    String name,
    ProductAvailability availability,
    Money unitPrice
) {
    public ProductSnapshot {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(name);
        Objects.requireNonNull(availability);
        Objects.requireNonNull(unitPrice);
        if (name.isBlank()) {
            throw new IllegalArgumentException("Product name must not be blank");
        }
    }
}
```

`ProductSnapshot` is the data Ordering needs at lookup time. It is not necessarily Catalog's `Product` Entity. Ordering may only need name, sellability status, and reference price to create an order line; the full Product lifecycle still belongs to Catalog.

### 4.1. Adapters Hide Protocol Details

The adapter is responsible for calling the external service, handling the protocol, validating the response technically, and passing data to the translator. For example, the adapter uses a client for the legacy Catalog system:

```java
public interface LegacyCatalogClient {
    LegacyProductResponse getItem(String itemNo);
}

public record LegacyProductResponse(
    String ITEM_NO,
    String ITEM_DESC,
    String SELL_ST,
    String UNIT_PRC,
    String CURR,
    String UOM
) {}
```

These `Legacy...` types should exist only inside the adapter/infrastructure layer. Domain models and application handlers do not receive them directly.

## 5. Translator: Converting Languages, Not Just Renaming Fields

The translator interprets the meaning of upstream data into internal concepts. Its responsibilities may include:

- Renaming fields according to internal language.
- Converting status codes into domain enums or concepts.
- Parsing numeric strings into `BigDecimal` and pairing them with `Currency` into `Money`.
- Normalizing SKUs, country codes, units of measure, or timezones.
- Selecting the right value when upstream has multiple similar fields.
- Rejecting data that cannot be safely interpreted.
- Capturing diagnostic information without leaking technical details into the domain model.

A translator should not silently guess when external data is ambiguous. For example, an unknown status `X` should not automatically be treated as `AVAILABLE`. Explicitly define how unsupported codes are handled: reject the response, map to `UNKNOWN` if the domain allows, or flag for manual intervention.

Example translator:

```java
import java.math.BigDecimal;
import java.util.Currency;

public final class LegacyProductTranslator {
    public ProductSnapshot toProductSnapshot(LegacyProductResponse source) {
        Sku sku = new Sku(source.ITEM_NO());
        String name = requireText(source.ITEM_DESC(), "ITEM_DESC");

        ProductAvailability availability = switch (source.SELL_ST()) {
            case "A" -> ProductAvailability.AVAILABLE;
            case "D" -> ProductAvailability.DISCONTINUED;
            default -> throw new UnsupportedLegacyStatus(source.SELL_ST());
        };

        BigDecimal amount = new BigDecimal(source.UNIT_PRC());
        Currency currency = Currency.getInstance(source.CURR());
        Money unitPrice = new Money(amount, currency);

        return new ProductSnapshot(sku, name, availability, unitPrice);
    }

    private String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new InvalidLegacyProduct("Missing field " + field);
        }
        return value.trim();
    }
}

final class UnsupportedLegacyStatus extends RuntimeException {
    UnsupportedLegacyStatus(String status) {
        super("Unsupported Catalog status code: " + status);
    }
}

final class InvalidLegacyProduct extends RuntimeException {
    InvalidLegacyProduct(String message) {
        super(message);
    }
}
```

The status codes and field names in this example represent a hypothetical legacy contract. In real implementation, confirm their meaning with the upstream system owner. `UOM` is also omitted from `ProductSnapshot` because the Ordering example does not yet need a sales unit; if a use case requires it, map it into a Value Object such as `UnitOfMeasure` with supported units.

### 5.1. Do Not Lose Meaning During Normalization

Normalization does not mean erasing meaningful distinctions. For example:

- `VND` and `USD` cannot be converted into the same `Money` just by stripping the currency code.
- `kg` and `lb` must be converted with an explicit formula and precision, not merely relabeled.
- UTC timestamps and local times require explicit timezones or offsets.
- A `SUSPENDED` status is not necessarily equivalent to `DISCONTINUED`.

If upstream represents two cases that the domain must distinguish, the translator must preserve that distinction. If the context does not need to distinguish them, the merging decision should be documented in internal language and confirmed by domain experts.

### 5.2. Missing, Invalid, and Unknown Data

Distinguish three cases:

- **Missing required data:** the response is insufficient to build a valid internal model; reject or route to an error-handling workflow.
- **Invalid values:** data is present but violates format or invariants; raise a mapping error and log appropriately.
- **Valid values with unknown meaning:** the upstream contract may have expanded; apply an explicit compatibility policy rather than defaulting to a safe value.

For enums, consider carefully how new codes are handled. If the domain model has an `UNKNOWN` value and all downstream behaviors handle it safely, mapping to it may work. If the status code affects sellability or payment authorization, failing closed is usually safer than guessing.

## 6. Complete Adapter for the Legacy Product Catalog

The adapter implements the internal port and uses the client and translator in infrastructure:

```java
import java.util.Optional;

public final class LegacyProductCatalogAdapter implements ProductCatalog {
    private final LegacyCatalogClient client;
    private final LegacyProductTranslator translator;

    public LegacyProductCatalogAdapter(
            LegacyCatalogClient client,
            LegacyProductTranslator translator) {
        this.client = client;
        this.translator = translator;
    }

    @Override
    public Optional<ProductSnapshot> findBySku(Sku sku) {
        try {
            LegacyProductResponse response = client.getItem(sku.value());
            if (response == null) {
                return Optional.empty();
            }
            return Optional.of(translator.toProductSnapshot(response));
        } catch (LegacyItemNotFound ex) {
            return Optional.empty();
        } catch (LegacyTransportException ex) {
            throw new ProductCatalogUnavailable(ex);
        }
    }
}

final class ProductCatalogUnavailable extends RuntimeException {
    ProductCatalogUnavailable(Throwable cause) {
        super("Unable to access Product Catalog", cause);
    }
}
```

The adapter maps "SKU not found" to `Optional.empty()` if that matches the use case's meaning. Connection failures are translated into an internal technical error `ProductCatalogUnavailable`, rather than pretending the product does not exist. Mapping errors such as `UnsupportedLegacyStatus` or `InvalidLegacyProduct` should also be classified separately for observability and handling.

In real code, `LegacyItemNotFound` and `LegacyTransportException` are error types defined by the client adapter based on the upstream protocol. Do not pass vendor SDK exceptions through the internal port.

## 7. Translating Outbound Too: Internal Commands to External Requests

An ACL does not only translate data flowing inbound from upstream. When Ordering asks a supplier to reserve stock or create a transaction, the adapter must also translate internal commands into requests the external system understands.

For example, an internal command:

```java
public record ReserveStock(Sku sku, Quantity quantity, OrderId orderId) {}

public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
    }
}
```

The supplier may require a payload:

```json
{
  "material": "SKU-1042",
  "requested_qty": 2,
  "reference_no": "ORD-90017"
}
```

The adapter builds the external request from the internal command. Upon receiving a response, it translates supplier result codes into internal outcomes such as `StockReserved`, `InsufficientStock`, or `SupplierUnavailable`.

```mermaid
flowchart LR
    A[Internal Command] --> B[Outbound Translator]
    B --> C[Supplier Request]
    C --> D[Supplier API]
    D --> E[Supplier Response]
    E --> F[Inbound Translator]
    F --> G[Internal Result]
```

Do not force application handlers to build JSON, set headers, handle HTTP status codes, or understand supplier error codes. Those details belong in the adapter.

## 8. Translating Errors and Classifying Outcomes

A good ACL does not only translate successful data; it also converts upstream errors into meaningful outcomes for the internal context.

| External Result | Possible Meaning | Internal Representation |
|---|---|---|
| HTTP 404 or "item not found" code | No product exists for the SKU | `Optional.empty()` or `ProductNotFound` depending on use case |
| HTTP 429 | Rate limited | `SupplierRateLimited` or transient error for retry |
| HTTP 5xx / timeout | Supplier temporarily unavailable | `ProductCatalogUnavailable` |
| HTTP 401/403 | Invalid credentials or missing integration permission | Integration configuration/authorization error, needs ops alert |
| Response missing required fields | Contract does not meet requirements | `InvalidSupplierResponse` |
| Unknown new status code | Contract evolved or new data | Mapping error or `UNKNOWN` status if safe |
| Explicit business rejection | Request cannot be fulfilled under policy | Corresponding domain outcome, e.g., `InsufficientStock` |

Do not lump all errors into `RuntimeException("API failed")`. Clear classification helps the application layer know when to display a message, retry, ask the user to fix input, or alert operations.

### 8.1. Do Not Turn Technical Errors into Wrong Business Outcomes

If the supplier times out during a product lookup, do not map the timeout to "product not found." `Optional.empty()` means the lookup succeeded and yielded no result; `ProductCatalogUnavailable` means the outcome could not be determined.

Similarly, an integration authentication failure is not a user error entering a bad SKU. Preserving accurate meaning prevents the system from rejecting orders for the wrong reason or proceeding on unverified data.

### 8.2. Retries, Timeouts, and Circuit Breakers

Adapters can apply timeouts, bounded retries, and circuit breakers to external calls. Policies should reflect the nature of the operation:

- Read calls can generally be retried on transient failures if the request is safe.
- Write calls require an idempotency key or unique reference before retrying to avoid duplicate transactions.
- Never retry indefinitely; set deadlines and attempt limits.
- Circuit breakers stop calling a consistently failing service and give the system time to recover.
- Record metrics and logs with correlation IDs for traceability.

These are reliability policies at the integration boundary. They do not replace domain validation or business decisions.

## 9. ACL with REST, SOAP, Messaging, and Legacy Databases

An ACL can wrap many kinds of protocols. The principle remains the same: external protocols and schemas stop at the adapter; internally, only the current context's model is used.

| Integration Style | Adapter/ACL Responsibilities | Key Considerations |
|---|---|---|
| REST/HTTP | Build requests, authenticate, parse responses, map status codes | Timeouts, API versions, pagination, rate limits |
| SOAP/XML | Build/read XML, handle namespaces and faults | XSD schemas, fault codes, WSDL compatibility |
| Message broker | Map integration events, metadata, and versions | Duplicates, ordering, idempotency, retries, dead-lettering |
| File/batch | Read layouts, encodings, delimiters, and record codes | Partial files, bad records, replay, and reconciliation |
| Legacy database | Translate schemas/queries into internal model | Data ownership, transactions, coupling, and change schedules |

### 9.1. Avoid Querying Another System's Database Directly

Whenever possible, use APIs or contracts supported by upstream. Querying a legacy system's tables directly couples downstream to internal schemas, indexes, triggers, and undocumented assumptions. When upstream changes, the ACL may have no way to detect it early.

If reading a legacy database is unavoidable, treat that schema as an integration contract: isolate SQL inside the adapter, read only agreed-upon views or tables, clarify ownership, monitor changes, and test against representative data. Never let the domain model depend directly on legacy table or column names.

### 9.2. Message Events Need Dedicated Translators

A vendor integration event is not necessarily an Ordering Domain Event. For instance, a vendor emits `INV_STK_01` with fields `MATNR`, `QTY_AVL`; the ACL converts it into an internal signal named `StockAvailabilityUpdated` or an appropriate command.

Do not use external event schemas directly as internal domain classes. Published external event contracts need their own versioning and compatibility policies; internal Domain Events can evolve with the context's model.

## 10. ACL and Published Language

Published Language is a documented language or contract enabling contexts to communicate. An upstream may publish clear APIs or event schemas, yet downstream may still need an ACL if that language does not fit its model.

An ACL does not mean rejecting every upstream term. It means downstream deliberately decides which terms enter its internal model and how they are translated. If two contexts already share a stable integration language with joint ownership and close semantics, the mapper can be very thin.

### 10.1. When Might Conformist Fit?

Conformist is a choice when downstream adopts the upstream model without investing in a separate translation layer. This can make sense when:

- The upstream model is simple, stable, and already fits downstream needs.
- The downstream context has no substantial domain model of its own for the integrated area.
- Building and maintaining an ACL costs more than its protective benefit.
- Both sides explicitly accept the level of dependency.

If downstream has a rule-rich domain model and wants to preserve its own language, Conformist can overly constrain the internal model to upstream.

### 10.2. When Are Customer-Supplier or Partnership Needed?

If two teams can collaborate, Customer-Supplier allows downstream to participate in shaping upstream contracts to fit its needs. Partnership suits two mutually dependent teams co-developing together. An ACL can still be helpful to preserve internal boundaries even when team relationships are strong.

## 11. Testing the ACL

An ACL should be tested at multiple levels to ensure data and errors are translated accurately.

### 11.1. Unit Tests for Translators

Verify:

- Upstream status codes map properly.
- Prices and currencies are constructed accurately.
- Missing or malformed data is rejected.
- New unknown status codes follow policy.
- Normalization preserves meaningful distinctions.
- Internal requests map accurately to external payloads.

Example:

```java
@Test
void mapsLegacyAvailableStatusToInternalAvailability() {
    LegacyProductResponse response = new LegacyProductResponse(
        "SKU-1042",
        "Wireless keyboard",
        "A",
        "129900.00",
        "VND",
        "EA"
    );

    ProductSnapshot product = new LegacyProductTranslator()
        .toProductSnapshot(response);

    assertEquals(new Sku("SKU-1042"), product.sku());
    assertEquals(ProductAvailability.AVAILABLE, product.availability());
    assertEquals(new BigDecimal("129900.00"), product.unitPrice().amount());
}
```

### 11.2. Contract Tests

Contract tests verify that the adapter and upstream agree on request/response or event schemas. If a vendor sandbox environment exists, check:

- Endpoints, methods, headers, and authentication.
- Field names, data types, formats, and required fields.
- Status codes and error responses.
- Pagination, rate limits, and versions.
- Behavior when new fields or enum codes are added.

If upstream provides no contract test environment, save sanitized response fixtures with sensitive data redacted and test translators/adapters against them. Fixtures should be versioned and updated when contracts change.

### 11.3. Integration Tests and Characterization Tests

Integration tests verify the adapter with its client, serialization, and real or realistic mock connections. For poorly documented legacy systems, characterization tests capture current behavior using known request/response samples before modifying the adapter.

Tests should not merely assert "HTTP 200." They must prove data is translated accurately and errors map to the right internal meanings.

## 12. Tracking Contract Changes and Versioning

Legacy systems or vendors may change schemas, status codes, pricing rules, or authentication policies. An ACL isolates change, though it does not eliminate it.

A contract management workflow should include:

1. Monitoring upstream API documentation, schemas, or version announcements.
2. Saving representative request/response examples and test fixtures.
3. Detecting missing required fields, type changes, or new enum codes.
4. Updating translators and contract tests before adopting a new version.
5. If two versions must be supported, creating versioned adapters or mappers and normalizing them into the same internal model.
6. Removing old mappings once upstream stops supporting them and data has migrated.

Avoid accumulating endless `if` branches inside a single translator for every version without a retirement plan. When version differences are large, separating adapters by version keeps responsibilities clearer.

## 13. An ACL Is Not the Home for All Business Logic

The ACL is responsible for translation and isolation. It should not become the place that decides every rule of Ordering or duplicates upstream's domain model.

For instance, a translator can map status `A` to `ProductAvailability.AVAILABLE`. However, deciding whether a product may be placed on an order may also depend on sales windows, channels, customer eligibility, pricing policies, and Order status. That decision belongs to Ordering's domain/application logic.

Division of responsibilities:

| Responsibility | Appropriate Place |
|---|---|
| HTTP, SOAP, SDK, serialization | Adapter/infrastructure |
| Renaming fields, status codes, units, and formats | Translator/ACL |
| Mapping protocol errors to internal integration errors | Adapter/ACL |
| Business decision on whether ordering is allowed | Ordering domain/application |
| Protecting Order invariants | Aggregate Root or appropriate domain service |
| Retries, timeouts, circuit breakers | Integration adapter/platform policy |
| Recording interaction history and correlation IDs | Observability/integration layer per policy |

An ACL should not hold pricing rules, approval authority, or Aggregate invariants belonging to the internal context. Conversely, the domain model should not parse JSON or understand vendor HTTP status codes.

## 14. Common Mistakes

- **Bringing external DTOs into the domain model:** upstream terms and structures leak internally.
- **Renaming fields without translating meaning:** status codes and units retain ambiguous semantics.
- **Mapping unknown values to safe defaults:** can allow erroneous business behavior.
- **Turning timeouts into not-found:** technical errors get mistaken for business outcomes.
- **Putting all business logic into the ACL:** the adapter becomes a second domain service, blurring rule ownership.
- **Creating a pass-through ACL:** adds a layer without protecting or normalizing anything.
- **Sharing a single DTO across contexts:** languages and needs of different bounded contexts get mixed.
- **Accessing a legacy database directly:** downstream couples to uncommitted schemas and implementation details.
- **Using external integration events as internal Domain Events:** published contracts and domain models become tightly bound.
- **Having no contract tests:** upstream changes fields or status codes unnoticed by downstream.
- **Retrying write operations without idempotency:** can create duplicate transactions.
- **Not monitoring mapping failures:** new or malformed upstream data is silently dropped.
- **Having no plan to remove old version mappings:** adapters accumulate obsolete compatibility branches.

## 15. Anti-Corruption Layer Design Process

An ACL can be implemented through the following steps:

1. **Identify the context to protect:** document the domain model, terminology, and invariants owned internally.
2. **Clarify upstream/downstream relationships:** who provides the contract, who consumes it, and who can change it.
3. **List divergences:** fields, enums, units, timezones, pricing rules, errors, protocols, and versions.
4. **Define internal ports:** name them after use cases and use domain types, never vendor DTOs.
5. **Build the adapter:** encapsulate clients, HTTP/SOAP/messaging/file/database details, and connection configs.
6. **Build the translator:** convert data, errors, and commands under explicit policies; reject data that cannot be safely interpreted.
7. **Define reliability policies:** timeouts, retries, idempotency, circuit breakers, and observability.
8. **Write tests:** unit tests for translators, contract tests for schemas, and integration tests for adapters.
9. **Monitor the contract:** manage versions, fixtures, changes, and retirement plans for old mappings.
10. **Evaluate cost:** keep the ACL proportional to need; do not turn it into an empty abstraction layer.

```mermaid
flowchart TD
    A[Analyze both models] --> B[Identify internal terms and invariants]
    B --> C[Define port based on context needs]
    C --> D[Adapter for upstream protocol]
    D --> E[Translator for data and errors]
    E --> F[Contract / integration tests]
    F --> G{Contract and mapping valid?}
    G -->|No| E
    G -->|Yes| H[Wire adapter into use cases]
    H --> I[Monitor versions and operations]
```

## 16. ACL Design Checklist

Before finalizing an integration, verify:

- [ ] The internal Bounded Context and the model needing protection are identified.
- [ ] Upstream/downstream relationships and contract ownership are clear.
- [ ] Internal ports use the current context's terminology and data types.
- [ ] Vendor DTOs, SDKs, and error codes do not leak into the domain model.
- [ ] The translator handles fields, enums, units, timezones, currencies, and missing data explicitly.
- [ ] Unknown or invalid values are not silently mapped to safe states.
- [ ] Technical errors are distinguished from business outcomes like not-found or rejection.
- [ ] The adapter handles timeouts, retries, idempotency, and circuit breakers per operation type.
- [ ] Domain logic and invariants remain in their owning context.
- [ ] Contract tests or fixtures exist for requests/responses/events.
- [ ] Logs, metrics, and correlation IDs track integration errors.
- [ ] Versioning policies and deprecation plans for old mappings exist.
- [ ] The ACL provides concrete protective value rather than acting as a pass-through layer.

## 17. Self-Check Questions

1. Why can a legacy system's or vendor's model erode a Bounded Context's language?
2. On which side of an upstream/downstream relationship is an Anti-Corruption Layer typically placed? Why?
3. What is the difference between an adapter and a translator?
4. Why should internal ports not accept vendor DTOs?
5. When encountering an unknown upstream status code, what criteria guide the decision?
6. Why should a timeout not be mapped to "product not found"?
7. How does an ACL differ in role from Conformist and Published Language?
8. When is a thin adapter enough, and when is an explicit ACL needed?
9. How can you test contract changes in an upstream API or message?
10. Why should an ACL not contain Aggregate invariants or all internal business logic?

## Conclusion

An Anti-Corruption Layer protects a Bounded Context by placing a boundary between the internal model and external systems. Ports express needs in the internal language; adapters handle protocols; translators interpret data, statuses, and errors into concepts the context can understand and control.

Build an ACL when differences in models or contracts risk leaking into the domain model. Translate meaning rather than just renaming fields, keep invariants in their owning context, distinguish technical errors from business outcomes, and test integration contracts. An effective ACL allows the internal context to keep evolving according to its own language and rules even as legacy systems or vendors change.
