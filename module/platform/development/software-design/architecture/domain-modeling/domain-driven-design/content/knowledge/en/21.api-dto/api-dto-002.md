# Mapping External Requests to Business Intent

In Domain-Driven Design (DDD), an API is the communication boundary between the system and a client, partner, or external component. Data sent over HTTP is typically designed around protocol needs: JSON fields, path parameters, query parameters, headers, and status codes. The Domain Model, by contrast, expresses the business language: confirming an order, changing a delivery address, reserving inventory, or registering a membership.

**Mapping external requests to business intent** is the process of translating data at the API boundary into a meaningful Command or Query in the Application Layer. This process must clarify what action the client wants to perform, which data is input, which data comes from the authenticated identity, and which rules belong to the domain.

An API request should not be converted verbatim into an Entity or Aggregate. A DTO describes the communication contract; a Command describes the intent the application needs to carry out; an Aggregate protects business rules when that intent is executed. Keeping these roles distinct allows the API to change without letting JSON structure or web frameworks dictate the domain model.

## 1. From HTTP Request to Business Behavior

A request passes through several layers before producing a change in the domain:

    HTTP request
        |
        v
    Interface / API Adapter
        |
        | parse, deserialize, validate transport shape
        v
    Request DTO
        |
        | map data + authenticated context
        v
    Application Command
        |
        | invoke use case
        v
    Application Handler
        |
        | load Aggregate, call domain behavior
        v
    Domain Model
        |
        | result / domain events
        v
    Application Result
        |
        | map to response DTO
        v
    HTTP response

Each step has a specific responsibility:

- **HTTP request:** carries data according to the protocol and API contract.
- **Request DTO:** represents the external data structure after deserialization.
- **Command:** represents the intent to perform a business action.
- **Application Handler:** orchestrates the use case and required dependencies.
- **Domain Model:** checks and executes business rules.
- **Response DTO:** represents the data allowed to be returned externally under the API contract.

For example, a client sends an order confirmation request:

    POST /api/orders/ORD-123/confirmation

    {
      "confirmationNote": "Customer confirmed address",
      "expectedVersion": 7
    }

The Request DTO may carry `confirmationNote` and `expectedVersion`. The adapter extracts `OrderId` from the path, gets the actor from the security context, and creates the command:

    ConfirmOrderCommand(
        orderId = ORD-123,
        actorId = USER-42,
        note = "Customer confirmed address",
        expectedVersion = 7
    )

The Command clearly expresses the action to perform and the data needed for the use case. The Handler loads the Order, checks permissions and version according to policy, calls `order.confirm(...)`, and saves the result.

The client must not send a new status like `CONFIRMED` and tell the server to assign it directly to the Aggregate. The client sends an intent; the domain decides whether the state transition is allowed.

## 2. Distinguishing Request DTO, Command, and Domain Model

These concepts often share some data, yet serve different purposes.

| Component | Purpose | Example |
|---|---|---|
| Request DTO | Describe the API payload | ConfirmOrderRequest |
| Command | Express the intent of the use case | ConfirmOrderCommand |
| Domain Entity/Aggregate | Hold state and protect business behavior | Order |
| Value Object | Represent a domain value with rules | OrderId, Money, DeliveryAddress |
| Response DTO | Describe data returned to the client | OrderConfirmationResponse |

### Request DTO Belongs to the Communication Boundary

A DTO may vary by API version or by client. For example, one API might use the field name `deliveryAddress`, while the domain model uses `ShippingAddress`. Another API might send `provinceCode` and `wardCode`, whereas the domain needs a normalized `Address` Value Object.

A DTO may have:

- Field names following JSON conventions.
- Data types convenient for serialization.
- Framework validation annotations.
- Fields included solely for backward compatibility.
- Nested structures tailored to the client experience.

These details should not become mandatory structures of the domain.

### Command Belongs to the Application Layer

A Command expresses a request to execute a use case. It is usually immutable and contains only the data needed for the handler to orchestrate the action.

Example:

    public record ChangeDeliveryAddressCommand(
            OrderId orderId,
            CustomerId customerId,
            DeliveryAddress newAddress,
            long expectedVersion
    ) {}

A Command does not have to mirror the Request DTO. A Command can use domain types such as `OrderId` and `DeliveryAddress` instead of `String` and nested JSON objects. It can also carry the authenticated actor or tenant from the security context.

### The Domain Model Does Not Accept DTOs as Parameters

A design that easily introduces coupling is:

    order.updateFrom(requestDto);

This makes the Aggregate aware of the API contract and can accidentally allow the client to decide which fields get updated. Instead, the application mapper converts the DTO into a command and domain types; the handler calls a behavior named in business terms:

    order.changeDeliveryAddress(newAddress);

The domain model receives intent and data already translated into the domain language.

## 3. Identify Intent Instead of Mechanically Mapping Every Field

A common mistake is treating API mapping as copying every field from the request to the entity:

    request.id        -> entity.id
    request.status    -> entity.status
    request.total     -> entity.total
    request.createdAt -> entity.createdAt

This turns the API into a direct state-editing tool and can let clients alter data that only the server or domain is authorized to decide.

Start by asking: **What business operation is the client requesting?**

Examples:

| External Request | Business Intent | Appropriate Domain Behavior |
|---|---|---|
| POST /orders | Place an order | Order.place(...) |
| POST /orders/{id}/confirmation | Confirm an order | order.confirm(...) |
| POST /orders/{id}/cancellation | Cancel an order | order.cancel(reason) |
| PUT /orders/{id}/delivery-address | Change delivery address | order.changeDeliveryAddress(address) |
| POST /inventory/{id}/reservations | Reserve a quantity of stock | inventory.reserve(quantity) |
| POST /memberships | Register a membership | Membership.register(...) |

The HTTP method and URL are how the action is expressed at the protocol level. The Command name should reflect the use case in business language. Not every endpoint maps one-to-one to a single domain method, but the mapping must have clear meaning.

## 4. Designing Request DTOs Around the API Contract

A Request DTO should reflect the data the client is permitted to send. Example:

~~~json
{
  "items": [
    {
      "productId": "PRD-100",
      "quantity": 2
    },
    {
      "productId": "PRD-205",
      "quantity": 1
    }
  ],
  "deliveryAddress": {
    "line1": "12 Nguyen Hue",
    "wardCode": "W-01",
    "cityCode": "HCM"
  },
  "customerNote": "Call before delivery"
}
~~~

A Java DTO might look like:

    public record PlaceOrderRequest(
            @NotEmpty List<@Valid PlaceOrderLineRequest> items,
            @NotNull @Valid DeliveryAddressRequest deliveryAddress,
            @Size(max = 500) String customerNote
    ) {}

    public record PlaceOrderLineRequest(
            @NotBlank String productId,
            @Positive int quantity
    ) {}

    public record DeliveryAddressRequest(
            @NotBlank String line1,
            @NotBlank String wardCode,
            @NotBlank String cityCode
    ) {}

Annotations such as `NotEmpty`, `Positive`, and `Size` validate input shape and constraints at the API boundary. They do not replace domain rules such as whether a product is available for sale, whether an address is serviceable, or whether the quantity exceeds an order limit.

DTOs should avoid including fields the client is not allowed to decide, for example:

- `orderStatus`
- `approvedBy`
- `createdAt`
- `totalAmount`
- `paymentState`
- `internalRiskScore`

These values are computed by the domain or server, obtained from the authenticated identity, or updated through a separate use case.

## 5. Converting Raw Types into Value Objects

APIs typically receive data as `String`, numbers, or nested objects. The Domain Model should use domain types to represent values that have specific meaning and rules.

For example, `productId` from JSON is a `String`, but the domain can use `ProductId`:

    public record ProductId(String value) {
        public ProductId {
            if (value == null || value.isBlank()) {
                throw new InvalidProductId();
            }
        }
    }

`Quantity` from the request is an `int`, but the domain can use a Value Object:

    public record Quantity(int value) {
        public Quantity {
            if (value <= 0) {
                throw new InvalidQuantity(value);
            }
        }
    }

`Money` can consist of an amount and a currency instead of using a single bare decimal number:

    public record Money(BigDecimal amount, Currency currency) {
        public Money {
            Objects.requireNonNull(amount);
            Objects.requireNonNull(currency);

            if (amount.signum() < 0) {
                throw new InvalidMoneyAmount();
            }
        }
    }

The mapper converts data types:

    ProductId productId = new ProductId(request.productId());
    Quantity quantity = new Quantity(request.quantity());

Benefits:

- Data types clearly express semantics.
- Prevents accidentally swapping IDs that share the same underlying representation.
- Structural rules are centralized in Value Objects.
- Domain methods do not need to repeat basic checks.
- The API can change its representation without forcing the domain to change.

Do not turn every `String` into a Value Object if it has no semantics or rules to protect. Create domain types for concepts that are important or easy to misuse.

## 6. Mapping Nested DTOs to Domain Structures

A request may contain a list of items or nested objects. The mapper needs to convert each element into domain types and construct the appropriate command.

Example:

    public record PlaceOrderLineCommand(
            ProductId productId,
            Quantity quantity
    ) {}

    public record PlaceOrderCommand(
            CustomerId customerId,
            List<PlaceOrderLineCommand> lines,
            DeliveryAddress deliveryAddress,
            CustomerNote customerNote
    ) {}

    public final class PlaceOrderMapper {
        public PlaceOrderCommand toCommand(
                PlaceOrderRequest request,
                CustomerId authenticatedCustomerId
        ) {
            List<PlaceOrderLineCommand> lines =
                    request.items().stream()
                            .map(item -> new PlaceOrderLineCommand(
                                    new ProductId(item.productId()),
                                    new Quantity(item.quantity())
                            ))
                            .toList();

            DeliveryAddress address = new DeliveryAddress(
                    request.deliveryAddress().line1(),
                    new WardCode(request.deliveryAddress().wardCode()),
                    new CityCode(request.deliveryAddress().cityCode())
            );

            return new PlaceOrderCommand(
                    authenticatedCustomerId,
                    lines,
                    address,
                    CustomerNote.of(request.customerNote())
            );
        }
    }

In this example, `CustomerId` is taken from the authenticated identity instead of trusting an arbitrary `customerId` in the body. This prevents a client from sending someone else's ID to place an order on their behalf.

If the use case allows staff to place an order on behalf of a customer, the actor and customer must be represented separately. Application must verify permission to perform that action.

## 7. Multi-Layer Validation with Distinct Responsibilities

Validation is not a single step. Protocol checks, data structure checks, value rules, and business rules must be distinguished.

| Check Type | Example | Appropriate Location |
|---|---|---|
| Transport / parsing | Valid JSON, content type, field types | API adapter/framework |
| Structural validation | Required field, non-empty string, max length | Request DTO / boundary |
| Value Object validation | Positive quantity, syntactically valid email | Value Object |
| Use case validation | Actor authorized to run use case, resource exists | Application Layer |
| Domain rule | Delivered order cannot be cancelled; only active products can be ordered | Aggregate / Domain Service |
| Persistence constraint | Unique key, foreign key, version | Infrastructure/database |

### Boundary Validation Does Not Replace Domain Validation

A client can bypass JavaScript validation and send requests directly. Therefore, the server must validate data.

However, even when a DTO is valid, the domain may still reject it. For example, quantity is a positive number, yet only 2 units remain in stock while the request asks for 10. This is a business outcome, not a JSON structure error.

### Do Not Put Every Error Under HTTP 400

A malformed request can return `400 Bad Request`. However, an action invalid for the current state may need a different status code depending on the API contract, such as `409 Conflict` or `422 Unprocessable Content`.

What matters is keeping error types clear inside Application/Domain and mapping them to HTTP at the adapter.

## 8. Taking Data from the Security Context, Not Trusting the Body

A request may need information about the actor performing the operation:

- Actor ID.
- Customer ID.
- Tenant ID.
- Role or scope.
- Correlation ID.
- Contextual locale or timezone.

Not all of these values should come from the JSON body. Identity and permission information must generally come from the authenticated security context.

Example:

    @PostMapping("/orders")
    public ResponseEntity<OrderResponse> place(
            @Valid @RequestBody PlaceOrderRequest request,
            Authentication authentication
    ) {
        ActorId actorId = actorResolver.from(authentication);
        CustomerId customerId = customerResolver.customerFor(actorId);

        PlaceOrderCommand command =
                mapper.toCommand(request, customerId);

        PlaceOrderResult result = handler.handle(command);

        return ResponseEntity.status(201)
                .body(responseMapper.toResponse(result));
    }

This example illustrates how to obtain the actor. In a real system, it is necessary to distinguish the logged-in user, the customer who owns the data, and an authorized delegate. Knowing the authenticated actor alone does not mean the actor is allowed to perform every action on every Aggregate.

The Application layer must enforce authorization per resource and use case. The Domain may protect certain permission rules that carry business meaning, but DTOs should never decide permissions on their own.

## 9. Distinguishing Client-Provided Data from Server-Decided Data

An API request often mixes fields the client is allowed to choose with fields the server must calculate or determine.

Order placement example:

| Data | Authoritative Source |
|---|---|
| Product ID and quantity | Sent by client, validated by server |
| Customer ID | Security context or verified delegation authority |
| Unit price | Authoritative pricing domain/service |
| Discount amount | Promotion policy |
| Order total | Calculated by domain/application from verified data |
| Order status | Decided by domain behavior |
| CreatedAt | Provided by the application's clock |
| Aggregate version | Persistence/concurrency mechanism |
| Actor ID | Security context |

Do not accept `totalAmount` from the client and save it directly. The client may send a reference price for display purposes, but the server must recalculate from an authoritative pricing source.

Similarly, do not accept `status` and assign it straight to the entity. To confirm an order, the client sends a confirm command; the domain checks conditions and transitions the status itself.

## 10. Mapping Time, Currency, and Units

Some data types have context-dependent meaning:

### Time

An API may receive an ISO-8601 timestamp or a local date. Distinguish:

- `Instant`: an absolute point on the timeline.
- `LocalDate`: a calendar date without a timezone.
- `LocalDateTime`: a local date and time without a timezone attached.
- `ZonedDateTime`: a date and time with a zone.
- `Duration`: a length of time.

Do not convert `LocalDate` to `Instant` without knowing the business timezone. For example, a contract expiration date on a local calendar may not correspond to `00:00` UTC.

### Currency

If the API receives an amount and currency, the mapper should create a `Money` Value Object. The Domain must define rounding, scale, currency compatibility, and addition/subtraction rules.

Do not use `double` for money because binary floating-point representation errors can skew results.

### Units of Measurement

If the client sends weight or dimensions, explicitly define the unit and normalize at the boundary or in a Value Object. `5` cannot be treated as having the same meaning if one client sends kilograms while another sends grams.

## 11. PUT, PATCH, and the Meaning of Missing Fields

Mapping update requests requires distinguishing three situations:

1. Field is absent: the client is not requesting a change to that field.
2. Field is present with `null`: the client wants to clear the value or represent no value, depending on the contract.
3. Field is present with a value: the client wants to change it to that value.

If a DTO uses a standard nullable field, Java may not distinguish an omitted field from a field sent as `null` after deserialization.

PATCH example:

~~~json
{
  "customerNote": null
}
~~~

This may mean clearing the note, whereas a request omitting `customerNote` means leaving it unchanged. The API needs to define these semantics clearly.

Implementation options:

- Use JSON Merge Patch or JSON Patch with standard semantics.
- Use a wrapper representing `absent` / `present` / `null` states.
- Create separate requests for specific actions.
- Use commands like `ClearCustomerNote` or `ChangeDeliveryAddress` instead of a generic PATCH.

For important business operations, explicit commands are usually easier to understand and safer to protect than a DTO that allows updating any field.

## 12. Mapping Should Not Become Mass Assignment

Mass assignment occurs when the system automatically binds every request field onto a persistence/domain object without controlling which fields may be modified.

Dangerous example:

    BeanUtils.copyProperties(request, order);

If the request contains `status`, `approved`, `total`, or `customerId`, those fields may be overwritten unintentionally. Even if the current DTO does not contain them, adding a new field later can accidentally expand write permissions.

A safer approach is explicit mapping:

    ChangeCustomerNoteCommand command =
            new ChangeCustomerNoteCommand(
                    orderId,
                    CustomerNote.of(request.customerNote())
            );

    order.changeCustomerNote(command.note());

Only data belonging to the use case's intent is put into the command. The domain method decides which fields can change and in what state.

## 13. API Versioning and Preventing Reverse Coupling

APIs evolve over time. Older clients may send old fields, while newer clients send new fields or renamed fields.

Do not let API versions dictate the structure of the Domain Model. Instead:

    API v1 DTO ----\
                    +--> Application Command --> Domain Model
    API v2 DTO ----/

Two different DTOs can map to the same command if their business meaning is identical.

For example:

- API v1 sends `provinceName`.
- API v2 sends `provinceCode`.
- Each version's application mapper normalizes it to `DeliveryAddress` according to the current domain model.

If semantics differ, separate commands or use cases may be needed. Do not force two payloads with different meanings into a single command just to reduce the number of classes.

### Backward Compatibility

When changing an API contract:

- Keep old fields during a deprecation period if needed.
- Define precedence when a client sends both old and new fields.
- Never silently change a field's meaning.
- Normalize data before creating a command.
- Document versions and validation errors in the contract.
- Test the mapping for each API version.

A DTO acts as a buffer against change between external protocols and the internal model. An API change does not necessarily require the domain to change.

## 14. Mapping Business Results to HTTP Responses

Mapping does not happen only in the inbound request direction. Results from the Application Layer also need to be converted into response DTOs.

Example:

    public record PlaceOrderResult(
            OrderId orderId,
            OrderStatus status,
            Instant placedAt
    ) {}

    public record PlaceOrderResponse(
            String orderId,
            String status,
            Instant placedAt
    ) {}

    public final class PlaceOrderResponseMapper {
        public PlaceOrderResponse toResponse(PlaceOrderResult result) {
            return new PlaceOrderResponse(
                    result.orderId().value(),
                    result.status().name(),
                    result.placedAt()
            );
        }
    }

Do not return an Aggregate or ORM entity directly over HTTP. Doing so can expose:

- Internal fields not approved for public release.
- Object graph relationships and lazy-loading behavior.
- Persistence structure.
- Domain Event collections.
- State that does not match the API contract.
- Sensitive data or information belonging to another context.

A Response DTO should contain only the data needed by the client. If an API needs an aggregated view from multiple Aggregates, a query service can produce a dedicated read model.

## 15. Mapping Domain/Application Errors to HTTP

Domain and Application should not depend on HTTP status codes. The Domain can return or throw errors with business meaning; the API adapter maps those errors into responses according to the contract.

| Internal Error | Example | Possible HTTP Status |
|---|---|---|
| Request parse/shape error | Malformed JSON, missing required field | 400 |
| Authentication failure | Unauthenticated | 401 |
| Authorization failure | Not permitted to perform action | 403 |
| Resource not found | Order does not exist or is not visible | 404 |
| Business state conflict | Order already delivered, so cannot be cancelled | 409 |
| Validation/domain input error | Invalid quantity | 400 or 422 per API contract |
| Optimistic concurrency conflict | Version has changed | 409 |
| Rate limit | Too many requests sent | 429 |
| Unexpected infrastructure failure | Database or dependency failure | 5xx |

This table is a suggestion, not a mandatory mapping for every API. Maintain a consistent contract and avoid disclosing sensitive information.

An error response can use Problem Details:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Cannot cancel order",
  "status": 409,
  "detail": "The order has already been delivered.",
  "code": "ORDER_CANNOT_BE_CANCELLED"
}
~~~

Stable error codes help clients handle errors programmatically. Messages can be localized and should not contain stack traces or internal details.

## 16. Mapping and Idempotency

A request may be resent due to client timeout or failure to receive a response. If the use case creates an order or reserves stock, duplicate requests can create duplicate business actions.

An API can accept an `Idempotency-Key` in the header:

    POST /api/orders
    Idempotency-Key: 8c8a...

The adapter passes the key into the command or use-case metadata. Application handles the key scoped by actor/tenant and use case, storing the result so duplicate requests receive the same outcome.

Do not make the idempotency key a domain field of `Order` if it only serves the protocol/API. It can be stored in application persistence or a separate request deduplication table.

If the key carries long-term business meaning or is part of reconciliation requirements, clearly define its ownership and lifecycle.

## 17. Mapping and Optimistic Concurrency

A client may read a resource at version 7 and then send an update request after someone else has already updated it to version 8.

The API can use:

- A version field in the request.
- `ETag` and `If-Match` headers.
- A server-issued concurrency token.

Example:

    PATCH /api/orders/ORD-123
    If-Match: "7"

The adapter passes the expected version into the command. Application/repository checks it upon saving. If the version no longer matches, the use case returns a conflict instead of overwriting the newer change.

After a conflict, do not reuse the stale Aggregate or simply swap the version. If policy allows automatic retry, reload the Aggregate and re-evaluate the business intent against the new state. For operations requiring user confirmation of changed content, return a conflict so the client can reload and decide.

## 18. Protecting Boundaries Between Bounded Contexts

The same concept can have different representations across bounded contexts. For example, `Customer` in Sales holds sales-related info, `Customer` in Billing holds invoicing info, and `Customer` in Shipping holds recipient info.

Do not use a single shared DTO or Entity across all contexts merely because they share a `customerId`.

An API adapter or Anti-Corruption Layer can translate data from an external system into the current context's model:

    External Partner Payload
              |
              v
    Partner Adapter / ACL
              |
              v
    Context-specific Command
              |
              v
    Local Domain Model

For example, a shipping partner sends the status `DELIVERED`. The Shipping context can map it to `ShipmentDelivered` after verifying the tracking code and state transition validity. The Order context receives a normalized integration event without depending on the partner's proprietary payload.

Mapping is where translation between models occurs. Do not let external enums, field names, or status codes leak deep into the domain.

## 19. End-to-End Example: Changing the Delivery Address

Suppose the client sends:

~~~json
{
  "line1": "12 Nguyen Hue",
  "wardCode": "W-01",
  "cityCode": "HCM"
}
~~~

API DTO:

    public record ChangeDeliveryAddressRequest(
            @NotBlank String line1,
            @NotBlank String wardCode,
            @NotBlank String cityCode
    ) {}

Command:

    public record ChangeDeliveryAddressCommand(
            OrderId orderId,
            CustomerId customerId,
            DeliveryAddress address,
            long expectedVersion
    ) {}

Mapper:

    public ChangeDeliveryAddressCommand toCommand(
            OrderId orderId,
            ChangeDeliveryAddressRequest request,
            CustomerId authenticatedCustomer,
            long expectedVersion
    ) {
        DeliveryAddress address = new DeliveryAddress(
                AddressLine.of(request.line1()),
                new WardCode(request.wardCode()),
                new CityCode(request.cityCode())
        );

        return new ChangeDeliveryAddressCommand(
                orderId,
                authenticatedCustomer,
                address,
                expectedVersion
        );
    }

Handler:

    public ChangeDeliveryAddressResult handle(
            ChangeDeliveryAddressCommand command
    ) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(OrderNotFoundException::new);

        authorization.checkCanChangeAddress(
                command.customerId(),
                order
        );

        order.changeDeliveryAddress(command.address());

        orders.save(order, command.expectedVersion());

        return ChangeDeliveryAddressResult.changed(
                order.id(),
                order.version()
        );
    }

Domain behavior:

    public void changeDeliveryAddress(DeliveryAddress address) {
        if (status == OrderStatus.SHIPPED
                || status == OrderStatus.DELIVERED
                || status == OrderStatus.CANCELLED) {
            throw new DeliveryAddressCannotBeChanged();
        }

        this.deliveryAddress = Objects.requireNonNull(address);
    }

Each layer has a clear responsibility:

- API DTO checks payload structure.
- Mapper creates Value Objects and the Command.
- Security context provides the authenticated customer/actor.
- Handler coordinates authorization, concurrency, repository, and transaction.
- Aggregate validates state and updates the address.
- Response mapper converts the result back to the API contract.

This is a simplified example; `OrderRepository` must implement `save` with `expectedVersion` using a conditional write or ORM optimistic locking. The version check must be enforced at write time within the same transaction; merely comparing two values in memory before saving will not prevent another request from updating in between.

## 20. Testing Mapping

Mapping is boundary logic and should be tested independently. Several useful test groups:

### DTO Validation Tests

- Required field is missing.
- String exceeds limit.
- Quantity is zero or negative.
- Nested object is invalid.
- JSON has wrong data type.

### Mapper Tests

- String ID is converted to the right ID type.
- Quantity is converted to a Value Object.
- Fields not decided by the client do not appear in the command.
- Customer/Actor is taken from the security context, not from the body when disallowed.
- `null`, absent, and empty are handled according to semantics.
- API v1 and v2 map accurately to the command.

### Application Tests

- Command invokes the right use case.
- Missing Aggregate returns the appropriate result.
- Authorization is checked before the action.
- Domain rule rejection is converted into an application result/error.
- Concurrency conflicts are not ignored.
- Duplicate requests are handled according to the idempotency policy.

### API Contract Tests

- Request/response JSON matches the schema.
- HTTP status and error codes are stable.
- Internal Aggregate fields are not leaked.
- Responses do not depend on ORM structure.
- Legacy API versions continue to function during their support window.

## 21. Common Mistakes

### Using a Request DTO as a Domain Entity

A DTO is designed around a JSON contract and may change for clients. A Domain Entity has its own identity, lifecycle, and behavior. Mixing the two roles couples the domain to the API.

### Binding Requests Directly to an Aggregate

Clients can overwrite `status`, `total`, `owner`, or internal fields. Create explicit commands and invoke domain behavior.

### Copying All Fields via Reflection

Mass assignment can unintentionally open up write access when DTOs expand. Explicit mapping keeps data under control.

### Putting Business Rules in DTO Annotations

Annotations fit structural validation. Conditions like whether a product is still for sale, an order is undelivered, or a customer qualifies for a tier must be checked in application/domain.

### Trusting IDs or Actors from the Body

Clients can spoof the resource owner or actor. Retrieve identity from the security context and check resource permissions.

### Accepting Prices and Totals from the Client

Prices, taxes, discounts, and totals must be calculated or verified from an authoritative source.

### Returning Aggregates Directly from the API

This can leak internal data, object graphs, and persistence details. Use response DTOs or read models.

### Using One DTO for Every API Version and Context

Communication contracts and domain languages may differ. Use adapters/mappers to translate into the appropriate model.

### Not Distinguishing Absent and Null in PATCH

This can accidentally delete data or ignore update requests. Define semantics and represent them explicitly.

### Mapping Domain Errors Directly to HTTP Inside the Domain

The Domain should not depend on HTTP statuses. The API adapter maps errors according to the contract.

## 22. Mapping Design Workflow

When adding an endpoint or integrating a new payload, you can follow this sequence:

1. **Identify client and contract:** who sends the request, which version, which fields are allowed?
2. **Identify business intent:** which command/query does the request correspond to?
3. **Identify data sources:** which fields come from the body, path, headers, security context, or server?
4. **Design the DTO:** represent only the data to accept and transport constraints.
5. **Design the command/query:** use domain types and express intent clearly.
6. **Write an explicit mapper:** convert IDs, Value Objects, collections, and context.
7. **Layer validation:** parsing, structure, authorization, domain rules, and persistence constraints.
8. **Invoke the use case:** handler loads the Aggregate and invokes domain behavior.
9. **Map the result:** convert the Application Result into a response DTO and HTTP response.
10. **Test:** DTO validation, mapper, use case, and API contract.

## 23. API-to-Business Mapping Checklist

Before finalizing an endpoint, check:

- Does the Request DTO contain only fields the client is allowed to send?
- Is the business intent expressed as a clearly named Command or Query?
- Is the DTO being used directly as an Entity/Aggregate?
- Are raw IDs converted into appropriate ID types?
- Do Value Objects protect structural value rules?
- Are actor, tenant, and owner taken from an authenticated source?
- Are prices, totals, statuses, and timestamps decided by an authoritative source?
- Is structural validation separated from domain rules?
- Does PATCH distinguish absent, null, and value?
- Are API versions separated from the Domain Model?
- Does mapping avoid mass assignment?
- Does the response use a DTO/read model instead of returning an Aggregate?
- Are domain/application errors mapped to the HTTP contract in the adapter?
- Are idempotency and concurrency tokens passed properly into the use case?
- Are external payloads normalized via an adapter/ACL when needed?
- Do the mapper and API contract have corresponding tests?

## 24. Conclusion

Mapping external requests to business intent is a critical boundary between an API and DDD. Request DTOs describe data according to the communication contract; Commands or Queries express the use case; Value Objects normalize domain values; Application Handlers orchestrate; Aggregates enforce rules; and Response DTOs represent the publicly permitted results.

When mapping is explicit, clients can only request actions supported by the API, while the domain retains authority over which states are valid. The API can rename fields, version endpoints, or adjust JSON structures without forcing the domain model to change along with it.

This design maintains clear boundaries between protocol, application, and business logic, making validation, authorization, concurrency, error handling, and testing much easier to control.
