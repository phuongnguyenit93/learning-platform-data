# Communication DTOs Differ from Domain Entities and Value Objects

In Domain-Driven Design (DDD), a **Data Transfer Object (DTO)** is an object used to transfer data across a communication boundary, such as between a client and an API, between Presentation and Application, or between two processes. A DTO describes the data that the sender and receiver need to exchange. It does not represent the entire business model and should not become a place that holds core domain rules.

**Entities** and **Value Objects** belong to the Domain Model. An Entity has an identity and a lifecycle; a Value Object is defined by its values and is typically immutable. They express business meaning, behavior, and invariants within a Bounded Context. A DTO may carry data taken from an Entity or Value Object, but that does not make it the domain object itself.

For example, an ordering API might receive a `PlaceOrderRequest` containing a delivery address and a list of product IDs/quantities. Application converts the request into a command, loads the required data, creates the Order Aggregate, and invokes domain behavior. The API returns a `PlaceOrderResponse` containing the order ID and status. The client does not need to receive the entire Order Aggregate, OrderLine, Customer, or internal objects.

## 1. What Is a DTO?

A DTO is a data structure designed to transmit information across a boundary. It typically contains simple fields or nested DTOs that can be serialized into JSON, XML, Protocol Buffers, or another format.

A DTO usually has the following characteristics:

- **Serves communication:** the structure is chosen according to the needs of the sender and receiver.
- **Data-focused:** primarily contains data fields and does not own core business rules.
- **Serializable:** typically suited to the transmission format or protocol.
- **Clearly scoped:** for example, an order creation request, an order details response, or paginated data.
- **Can change independently of the Domain Model:** the API contract has its own lifecycle and compatibility requirements.

A DTO can use a Java record, a mutable class, or a framework-generated data type. The choice depends on the framework and usage; what matters is not letting the DTO directly control the internal state of an Aggregate.

### 1.1. Common Types of DTOs

| Type | Purpose | Example |
| --- | --- | --- |
| Request DTO | Receive input data from the client. | `PlaceOrderRequest`, `ChangeAddressRequest`. |
| Response DTO | Return data to the client. | `OrderSummaryResponse`, `OrderDetailsResponse`. |
| Command | Request Application to execute a use case. | `PlaceOrderCommand`, `CancelOrderCommand`. |
| Query | Request Application to read data. | `SearchOrdersQuery`, `OrderFilter`. |
| Integration DTO / Message Contract | Exchange data between systems or Bounded Contexts. | `OrderConfirmedV1`. |

These types may have similar fields yet serve different contracts. It is not necessary to share a single class for all of them just because they contain the same order ID.

## 2. How Does a DTO Differ from an Entity?

An Entity is a domain concept with an identity that remains stable over time. Two Entities with the same attributes can still be two different objects if their identities differ. An Entity usually has behavior and is responsible for protecting rules related to its lifecycle.

A DTO primarily transfers data. It does not need a domain identity or a business lifecycle; a request DTO may exist only for the duration of handling a single HTTP request.

| Criterion | DTO | Entity |
| --- | --- | --- |
| Purpose | Transfer data across a boundary. | Model a concept with identity in the domain. |
| Identity | May have a technical ID or business ID for transfer, but not required. | Has an identity to distinguish objects over time. |
| Behavior | Usually focuses on data and conversion. | Has business behavior and manages state. |
| Invariants | Mainly validates input/output structure. | Protects business invariants. |
| Lifecycle | Usually tied to a request, response, or message. | Belongs to a business lifecycle. |
| Change drivers | Follows API versions and communication contract needs. | Follows the rules and language of the Bounded Context. |
| Dependencies | May depend on API format or serialization. | Should be independent of protocols and transport details. |

For example, `OrderResponse` may contain `orderId`, `status`, and `totalAmount`. It does not need a `cancel()` method. Cancellation behavior belongs to the Order Aggregate; the API calls the cancel use case, Application loads the Order, and calls `order.cancel(reason)`.

### 2.1. Do Not Return Entities Directly from an API

Returning an Entity or Aggregate directly over an API can cause:

- **Internal model leakage:** clients depend on the structure and naming inside the Domain.
- **Exposure of data that should not be public:** Entities may contain internal notes, sensitive information, or processing fields.
- **Circular references during serialization:** bidirectional relationships between Entities can create cyclic object graphs.
- **Mass assignment:** clients sending extra fields may affect state that the API did not intend to allow.
- **Difficult API versioning:** Domain changes can unintentionally alter the public JSON.
- **Excessive data loading:** an Aggregate may contain many objects unnecessary for the response.

DTOs allow the API to expose only the required data and keep the domain model independent of external contracts.

## 3. How Does a DTO Differ from a Value Object?

A Value Object is a domain object defined by its values rather than a separate identity. Two Value Objects with the same values and semantics are typically considered equal. A Value Object is usually immutable and may contain domain behavior, calculations, or validation rules.

A DTO can also be immutable and have fields similar to a Value Object, but their purposes differ:

| Criterion | DTO | Value Object |
| --- | --- | --- |
| Purpose | Transfer data across a boundary. | Model a value with business meaning. |
| Semantics | Follows the communication contract. | Follows the domain language. |
| Behavior | Usually little or no domain behavior. | May have domain calculations and rules. |
| Equality | Follows data structure or language requirements. | Usually based on all constituent values. |
| Change drivers | Follows API/message versions. | Follows the policies and meaning of the Bounded Context. |

For example, `Money` is a Value Object that can validate currency, add two amounts of the same currency, or multiply by a quantity. `MoneyResponse` is merely a DTO representing an amount and a currency code for the API.

~~~java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

// Domain Value Object
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount), currency);
    }
}

~~~

~~~java
// API-boundary DTO, placed in a separate file
public record MoneyResponse(
        String amount,
        String currency
) {}
~~~

A DTO can use `String` for amount to control decimal formatting in JSON. The Domain uses `BigDecimal` and `Currency` to represent values and currency rules. A mapper is responsible for converting between the two models.

The two types in the example belong to different models and are typically placed in separate packages or files.

## 4. DTOs Belong to the Communication Boundary

A DTO should be designed from the perspective of the contract consumer. The same Aggregate can be represented by multiple DTOs depending on the use case:

- An order list only needs the ID, creation date, status, and total amount.
- A details screen needs the address, order lines, and delivery information.
- A cancel request only needs the order ID and reason.
- A place-order request needs the list of products and quantities.

There is no reason to create one giant DTO containing every possible field of Order just to reuse it across multiple endpoints.

### 4.1. Designing Request DTOs by API Action

Example of a place-order request:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;

public record PlaceOrderRequest(
        @NotNull @Valid AddressRequest deliveryAddress,
        @NotEmpty @Size(max = 50) List<@Valid OrderLineRequest> lines
) {
    public record AddressRequest(
            @NotBlank @Size(max = 120) String street,
            @NotBlank @Size(max = 80) String city,
            @NotBlank @Pattern(regexp = "[A-Z]{2}") String countryCode
    ) {}

    public record OrderLineRequest(
            @NotBlank String productId,
            @Positive int quantity
    ) {}
}
~~~

The annotations above illustrate structural validation at the HTTP boundary. Depending on the framework and Jakarta Validation version, placing annotations on collection elements may need adjustment. The request contains only the information the client is allowed to send; price, status, discount, and creator are determined by the system according to policy.

### 4.2. Designing Response DTOs by User Needs

~~~java
import java.time.Instant;
import java.util.List;

public final class OrderDtos {
    private OrderDtos() {}

    public record MoneyResponse(String amount, String currency) {}

    public record AddressResponse(
            String street,
            String city,
            String countryCode
    ) {}

    public record OrderLineResponse(
            String productId,
            String productName,
            int quantity,
            MoneyResponse unitPrice,
            MoneyResponse subtotal
    ) {}

    public record OrderDetailsResponse(
            String orderId,
            String status,
            Instant createdAt,
            MoneyResponse total,
            AddressResponse deliveryAddress,
            List<OrderLineResponse> lines
    ) {}
}
~~~

The response exposes only the data needed for the details screen. A list endpoint can use a smaller `OrderSummaryResponse` to reduce payload size and avoid loading unnecessary relationships.

### 4.3. Request and Response Do Not Have to Be Symmetric

A place-order request should not accept `status`, `totalAmount`, or `discount` if those values are decided by the system. The response can return those values for the client to display.

Input and output reflect two different directions:

- Request shows what the client is allowed to ask for.
- Response shows what the system confirms or returns.

Sharing a single DTO for both directions easily introduces inappropriate fields, unintentionally expands write permissions, and makes the contract hard to evolve.

## 5. Conversion Flow from DTO to Domain Model

A common flow in DDD:

1. Presentation receives the Request DTO and validates the input structure.
2. Presentation or Application converts the DTO into a Command with use-case meaning.
3. Application loads the Aggregate or required data.
4. Domain creates or modifies Entities/Value Objects through business behavior.
5. Application saves the Aggregate.
6. Application or a mapper creates the Response DTO from the domain result.
7. Presentation serializes the Response DTO into JSON or the communication format.

~~~mermaid
flowchart LR
    C[Client] --> R[Request DTO]
    R --> V[Structural Validation]
    V --> M[Mapping to Command]
    M --> A[Application Use Case]
    A --> D[Domain Entity / Value Object / Aggregate]
    D --> A
    A --> S[Repository Save]
    A --> O[Response Mapping]
    O --> T[Response DTO]
    T --> C
~~~

A DTO should not be passed deep into the Domain just because it already contains enough fields. Convert to domain types at the appropriate boundary so the Domain does not depend on the API.

## 6. Example: Ordering API and Domain Model

Suppose a client sends a place-order request containing a delivery address and a list of products/quantities. Prices are fetched from the Catalog; the total amount is calculated by the system. `Order` is the Aggregate Root and `OrderLine` belongs to the lifecycle of `Order`.

### 6.1. Request DTO

~~~java
public record PlaceOrderRequest(
        AddressRequest deliveryAddress,
        List<OrderLineRequest> lines
) {
    public record AddressRequest(
            String street,
            String city,
            String countryCode
    ) {}

    public record OrderLineRequest(
            String productId,
            int quantity
    ) {}
}
~~~

The request has no fields for price, status, or total amount. The client cannot decide values owned by the domain or the system.

### 6.2. Application Command

~~~java
public record PlaceOrderCommand(
        AddressInput deliveryAddress,
        List<OrderLineInput> lines
) {
    public record AddressInput(
            String street,
            String city,
            String countryCode
    ) {}

    public record OrderLineInput(
            String productId,
            int quantity
    ) {}
}
~~~

A Command represents a use-case request. It may share some fields with the Request DTO, but it is not bound by field names, annotations, or versions of the HTTP API. If the application has only one adapter and a simple contract, a single type can be shared at the Presentation/Application boundary when the trade-off is acceptable; do not assume by default that a DTO and a Command must always be two separate classes.

### 6.3. Mapping from Request to Command

~~~java
public final class PlaceOrderRequestMapper {
    public PlaceOrderCommand toCommand(PlaceOrderRequest request) {
        return new PlaceOrderCommand(
                new PlaceOrderCommand.AddressInput(
                        request.deliveryAddress().street(),
                        request.deliveryAddress().city(),
                        request.deliveryAddress().countryCode()
                ),
                request.lines().stream()
                        .map(line -> new PlaceOrderCommand.OrderLineInput(
                                line.productId(),
                                line.quantity()
                        ))
                        .toList()
        );
    }
}
~~~

The mapper only converts data and does not decide prices or check business policies on its own. If the request has an invalid structure, boundary validation can reject it before creating the Command.

### 6.4. Application Loads Data and Orchestrates

~~~java
import java.util.List;

public final class PlaceOrderService {
    private final OrderRepository orders;
    private final ProductCatalog products;
    private final OrderIdGenerator ids;

    public PlaceOrderService(
            OrderRepository orders,
            ProductCatalog products,
            OrderIdGenerator ids
    ) {
        this.orders = orders;
        this.products = products;
        this.ids = ids;
    }

    public Order place(PlaceOrderCommand command) {
        List<OrderLine> lines = command.lines().stream()
                .map(input -> {
                    ProductSnapshot product = products.get(input.productId());
                    return new OrderLine(
                            new ProductId(input.productId()),
                            product.name(),
                            product.price(),
                            new Quantity(input.quantity())
                    );
                })
                .toList();

        Order order = Order.place(
                ids.next(),
                new Address(
                        command.deliveryAddress().street(),
                        command.deliveryAddress().city(),
                        command.deliveryAddress().countryCode()
                ),
                lines
        );

        orders.save(order);
        return order;
    }
}
~~~

The types `Order`, `ProductCatalog`, `ProductSnapshot`, `OrderLine`, `ProductId`, `Quantity`, `Address`, and `OrderIdGenerator` are assumed to be already defined. The example illustrates that prices are retrieved from a system-trusted data source; the Domain receives domain types and protects invariants such as positive quantities, valid order lines, and order creation rules.

In a real system, it is necessary to determine how to handle non-existent products, concurrent price changes, inventory, taxes, discounts, and transactions. A mapper should not load the Catalog or call external services on its own, because doing so makes it part of the use case.

### 6.5. Response Mapping

After the use case succeeds, Application or a presenter/mapper creates the response:

~~~java
public record PlaceOrderResponse(
        String orderId,
        String status,
        String totalAmount,
        String currency
) {}

public final class OrderResponseMapper {
    public PlaceOrderResponse toResponse(Order order) {
        Money total = order.total();
        return new PlaceOrderResponse(
                order.id().value(),
                order.status().name(),
                total.amount().toPlainString(),
                total.currency().getCurrencyCode()
        );
    }
}
~~~

The mapper converts data from the domain model to the API contract. It should not call `order.confirm()`, mutate state, or decide policies. Computing `order.total()` here is a domain query call; if the response needs data already present in the use-case result, an appropriate read model can be returned to avoid reloading.

## 7. Validation: Input Structure and Business Rules

Validation usually has multiple levels. It is necessary to distinguish between checking whether data is readable and checking whether an action is valid according to business rules.

### 7.1. Structural Validation at the Boundary

Presentation can check:

- Whether required fields are sent.
- Whether strings exceed the allowed length.
- Whether quantities have the right type and are greater than zero.
- Whether JSON is well-formed.
- Whether email, date, or country code formats are syntactically valid.
- Whether collections exceed payload limits.

These checks help reject malformed requests early and return protocol-appropriate errors.

### 7.2. Semantic Validation in the Domain

The Domain is responsible for checking business meaning:

- Is the product allowed to be sold in this context?
- Can lines be added to an already confirmed order?
- Is the customer eligible for the policy?
- Does the quantity exceed a business limit?
- Does the discount exceed the total amount?
- Can the order be cancelled in its current state?

These rules need to be protected in the appropriate Entity, Value Object, Aggregate, or Domain Service so that every adapter adheres to the same model.

### 7.3. Do Not Confuse DTO Validation with Invariant Protection

A request can pass annotation validation and still be invalid in the domain. For example, `quantity = 2` is a positive integer, yet the product may only have one unit remaining in stock. Conversely, data can be valid from a business perspective yet invalid under the API contract if the client omits a required field.

The two levels of validation serve different boundaries and do not replace each other.

## 8. Security and Data Access Control

DTOs are part of the public or internal communication surface. DTO design needs to restrict what data is accepted and returned.

### 8.1. Avoid Mass Assignment

Do not bind request JSON directly into an Entity with many public setters. If the client sends extra fields like `status`, `discount`, `approvedBy`, or `isAdmin`, the framework may assign them to the object if mapping permits it.

Define a Request DTO containing only the fields the client is allowed to send, then convert it into a Command and let Application/Domain decide the rest.

### 8.2. Return Only Data Allowed to Be Public

Response DTOs should use an allowlist: include only the fields the client needs and is allowed to see. Do not serialize the entire Entity and then try to exclude a few sensitive fields.

For example, an Order may contain internal notes, risk assessment data, or operational information that should not appear in a customer response. `OrderDetailsResponse` contains only the delivery address, order lines, and publishable status.

### 8.3. Do Not Trust Identity or Permission Data from the Client

If a user sends `customerId`, Application needs to check whether the actor has permission to act on that customer. Do not treat an ID in a DTO as proof of ownership. Similarly, do not accept roles, approval status, or final prices from the client if that data is decided by the system.

### 8.4. Be Careful with Sensitive Data

Do not include passwords, access tokens, full payment details, or unnecessary personal data in DTOs and logs. Responses should return only data following the principle of least privilege / minimum necessary data.

## 9. DTO Versioning and Compatibility

A public DTO is a contract. When client and server are deployed independently, structural changes can affect consumers.

### 9.1. Changes That Are Usually Compatible

In some formats like JSON, adding an optional response field is often compatible with clients that ignore unknown fields. However, it is still necessary to check whether clients perform strict schema validation.

Higher-risk changes:

- Removing or renaming a field.
- Changing a data type.
- Changing the meaning of a field without renaming it.
- Turning an optional field into a required one.
- Changing units or rounding rules.
- Adding enum values that older clients cannot handle.

### 9.2. Designing Fields for Evolvability

Some practices:

- Use field names with clear semantics.
- Explicitly specify units and time zones for dates/times or measurements when needed.
- Establish rules for optional fields and null values.
- Do not use binary floating-point numbers for money.
- Have a strategy for handling unknown enum values.
- Separate DTOs by use case so changing one endpoint does not affect the entire API.
- Maintain contract tests or schema tests for important APIs.

### 9.3. Version the API When Necessary

Versions can be managed via URLs such as `/v1/orders`, headers, or a schema registry depending on the architecture. Not every change requires a new version; prefer compatible changes and a deprecation roadmap. When making incompatible changes, notify consumers, support a transition period, and run consumer testing.

## 10. A DTO Is Not an Integration Event

HTTP API DTOs and Integration Events are both data transfer contracts, but they serve different goals:

| Criterion | API DTO | Integration Event |
| --- | --- | --- |
| Purpose | Request/response for an operation or query. | Notify that something has happened. |
| Semantics | Follows the endpoint and use case. | Follows the business event. |
| Timing | Usually tied to a request/response. | May be consumed asynchronously later. |
| Interaction | Client requests or receives data. | Producer publishes, consumer processes. |
| Versioning | Follows the API contract. | Follows the message/event contract. |

Do not use a Request DTO directly as a message event just because the fields look similar. A command such as `PlaceOrderRequest` is a request; `OrderPlaced` is a fact that has occurred. An event should have an identifier, a business timestamp, and a payload suited to consumers.

## 11. DTOs and Persistence Entities Are Also Different

A Persistence Entity is a structure serving an ORM or database. It may reflect tables, foreign keys, columns, and storage relationships. A DTO reflects a communication contract. A Domain Entity reflects business concepts and behavior.

The three models may share some fields, but they should not be shared by default:

~~~mermaid
flowchart TD
    A[HTTP Request JSON] --> B[Request DTO]
    B --> C[Application Command]
    C --> D[Domain Aggregate]
    D --> E[Repository]
    E --> F[Persistence Entity / Database]
    D --> G[Response Mapper]
    G --> H[Response DTO]
    H --> I[HTTP Response JSON]
~~~

Separating the models allows:

- The API to change without changing the Domain.
- The database to change without breaking clients.
- The Domain to keep types and behavior aligned with the domain language.
- Each boundary to be tested independently.

It is not necessary to create three separate classes for every simple case if they truly share the same semantics and lifecycle. However, sharing must be a deliberate decision, not the default just for mapping convenience.

## 12. Mapping DTOs and the Domain Model

Mapping is converting data between models. It can be done manually, using a mapping library, or placed in a dedicated assembler/mapper.

### 12.1. Manual Mapping

Manual mapping fits when the number of fields is small and conversion rules are clear:

~~~java
public OrderId toDomainId(String value) {
    return new OrderId(value);
}
~~~

Its advantages are readability, full control over conversions, and no extra dependencies. When mapping becomes complex, it can be extracted into a mapper so the Application Service is not cluttered with conversion details.

### 12.2. Using a Mapping Library

MapStruct or similar tools can reduce boilerplate when mapping many DTOs and persistence models. However:

- Verify that mapping does not omit important fields.
- Do not let the mapper decide business rules.
- Do not use automatic mapping to update an entire Aggregate from a request.
- Conversions with domain meaning such as `Money`, `Quantity`, or status should be expressed explicitly.

### 12.3. Mapping Is Not Where Use Cases Are Executed

A mapper should not load a Product from a Repository, call a Payment Gateway, check permissions, or confirm an order. Those tasks require Application orchestration. A mapper transforms data; it does not make business decisions.

## 13. DTOs in Read and Write APIs

Read and write APIs may require different structures.

### 13.1. Write DTO

A Write DTO represents the data needed to request an action. Example:

~~~json
{
  "deliveryAddress": {
    "street": "12 Nguyen Hue",
    "city": "Ho Chi Minh City",
    "countryCode": "VN"
  },
  "lines": [
    {
      "productId": "SKU-01",
      "quantity": 2
    }
  ]
}
~~~

The client does not send the status or total amount if those values are decided by the system.

### 13.2. Read DTO

A Read DTO can aggregate data from multiple sources to serve a screen:

~~~json
{
  "orderId": "ORD-1042",
  "status": "CONFIRMED",
  "customerName": "Nguyen An",
  "total": {
    "amount": "1250000",
    "currency": "VND"
  },
  "lineCount": 2
}
~~~

This is a projection for querying. It does not need to be an Entity or Aggregate and does not have to be stored in the same structure as the Domain Model.

### 13.3. Do Not Force a Read DTO to Be a Write Model

A screen might need customer name, total amount, line count, and status. An order update request only needs an address or one specific change. Using the same DTO for both reading and writing can produce many optional fields, unclear rules, and risks of overwriting data.

## 14. Handling Validation Errors and API Responses

When a Request DTO is structurally invalid, the API can return a 400 error with a list of fields and error codes. When a request is structurally valid but rejected by domain rules, the API needs to translate the domain result into an appropriate error response.

Example error structure:

~~~java
public record ApiError(
        String code,
        String message,
        List<FieldViolation> violations
) {
    public record FieldViolation(
            String field,
            String reason
    ) {}
}
~~~

Do not return stack traces, internal class names, or SQL errors to clients. Public messages should be clear enough for users to understand how to fix the issue; technical details are logged server-side according to security policy.

Distinguish between:

- Parse or DTO validation error: the request does not meet the contract.
- Business error: the action is not allowed by the Domain.
- Authentication/authorization error: the actor is not allowed to perform the action.
- Technical error: database, network, or external system failure.

Error types can be mapped to different HTTP statuses according to the API contract; keep this consistent so clients handle them reliably.

## 15. Testing DTOs and Mapping

DTOs and mappings can be tested independently from the Domain:

- Request DTO properly parses JSON and enforces required fields.
- Validation rejects malformed data or out-of-bounds values.
- Mapper converts fields and data types accurately.
- Response DTO contains no internal or sensitive fields.
- API contract maintains compatibility with published clients.
- Domain still protects invariants when invoked through any adapter.

Example mapper test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class PlaceOrderRequestMapperTest {
    @Test
    void mapsRequestLinesToCommandLines() {
        PlaceOrderRequest request = new PlaceOrderRequest(
                new PlaceOrderRequest.AddressRequest(
                        "12 Nguyen Hue", "Ho Chi Minh City", "VN"
                ),
                List.of(new PlaceOrderRequest.OrderLineRequest("SKU-01", 2))
        );

        PlaceOrderCommand command =
                new PlaceOrderRequestMapper().toCommand(request);

        assertEquals("SKU-01", command.lines().getFirst().productId());
        assertEquals(2, command.lines().getFirst().quantity());
    }
}
~~~

The example uses `List.getFirst()`, which requires Java 21 or later; for earlier versions, use `get(0)`. Mapper tests do not replace Domain tests, such as verifying that an empty order is rejected or an invalid quantity cannot create a Value Object.

## 16. Common Mistakes

### 16.1. Using an Entity as a Request/Response DTO

This tightly couples the API to the domain model, risks leaking data, and allows clients to modify fields they should not change. Use DTOs tailored to the API contract.

### 16.2. Using One DTO for Every Endpoint

A massive `OrderDto` containing fields for creation, editing, details, listing, approval, and payment makes many unrelated fields optional. Separate DTOs by communication goal.

### 16.3. Putting Business Rules in DTOs

DTOs can validate structure such as non-null, length, or format. However, they should not decide whether an Order can be cancelled or whether a customer is eligible for a discount.

### 16.4. Treating DTOs as Domain Entities

A DTO with `id`, `status`, and `lines` fields still does not become an Aggregate on its own. It does not protect invariants or own a business lifecycle.

### 16.5. Automatically Mapping the Entire Request onto an Aggregate

Copying every field from a request onto an Entity can overwrite system-managed state. Translate each allowed action into a specific domain method.

### 16.6. Using One Type for Both HTTP and Messaging

API requests and Integration Events have different semantics, lifecycles, and versioning policies. Separate contracts when they serve different purposes.

### 16.7. Returning Excess Data

Serializing an entire Aggregate can expose internal data and create large payloads. Select the exact fields needed for each response.

### 16.8. Not Versioning Contracts

Renaming or changing a field's type without evaluating consumers can break existing clients. Use compatible changes, contract tests, and versioning when needed.

### 16.9. Confusing Validation with Authorization

A request having a syntactically valid `customerId` does not mean the actor is authorized to access that customer. Authorization must be checked against identity and access policies.

## 17. Workflow for Designing DTOs for a Use Case

When designing an endpoint or adapter, you can follow these steps:

1. **Identify the communication goal:** does the client want to request an action or read data?
2. **Identify allowed input/output fields:** expose only the necessary data.
3. **Design separate Request/Response DTOs:** do not share a single bidirectional DTO by default.
4. **Place structural validation at the boundary:** check types, formats, lengths, and required fields.
5. **Convert to Command/Query:** use types suited to the use case without bringing HTTP details into Application.
6. **Load data and invoke the Domain:** Application orchestrates, while Aggregate/Value Object/Domain Service protects rules.
7. **Map results to a Response DTO:** return only publicly allowed data.
8. **Check security:** avoid mass assignment, sensitive data leaks, and blindly trusting client-supplied IDs.
9. **Determine versioning:** assess the impact of changes on clients and consumers.
10. **Test contracts and mappings:** test JSON, validation, mapping, and domain behavior independently.

~~~mermaid
flowchart TD
    A[Design API Use Case] --> B[Request DTO]
    B --> C[Validate Structure and Access Permissions]
    C --> D[Map to Command]
    D --> E[Application Orchestrates]
    E --> F[Domain Protects Rules]
    F --> G[Repository Saves Aggregate]
    G --> H[Map Result to Response DTO]
    H --> I[Contract / Serialization Test]
~~~

## 18. DTO Design Checklist

- [ ] DTOs are designed for specific communication needs.
- [ ] Request and Response DTOs are separated when they have different purposes or data permissions.
- [ ] Aggregates or Entities are not serialized directly to the API.
- [ ] DTOs do not become a place for core business rules.
- [ ] Entities and Value Objects remain in the Domain Model and protect invariants.
- [ ] Requests accept only fields the client is allowed to modify.
- [ ] Responses expose only necessary and authorized data.
- [ ] Structural validation and semantic validation are distinguished.
- [ ] Application converts DTOs into appropriate Commands/Queries.
- [ ] Mappers only transform data and do not orchestrate use cases or call infrastructure.
- [ ] Monetary values, dates/times, time zones, and units are represented clearly.
- [ ] Contracts have an appropriate compatibility and versioning strategy.
- [ ] Integration Events are separated when they have distinct semantics and lifecycles.
- [ ] Tests cover DTOs, validation, mapping, contracts, and the Domain.

## 19. Conclusion

A DTO is a data contract at the communication boundary; Entities and Value Objects are components of the domain model. DTOs help an API accept and return the right data, control which fields can be modified, avoid exposing internal structure, and allow contracts to evolve independently of the Domain Model.

In DDD, Request DTOs should be converted into Commands or appropriate input types; Application orchestrates the use case; Domain Entities, Value Objects, and Aggregates protect behavior and invariants; and results are mapped to Response DTOs. There is no need to split classes mechanically if two models truly share the same meaning and lifecycle, nor should they be shared merely because their current fields look alike. Define boundaries based on semantics, ownership, and the rate of change of each contract.
