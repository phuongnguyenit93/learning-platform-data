# Avoid Returning Entire Aggregates Directly as JSON

In Domain-Driven Design (DDD), an Aggregate is a business model with state, behavior, and invariants that must be protected. An API is a data exchange contract between the application and clients such as browsers, mobile apps, or partner systems. These two goals are different: the Aggregate expresses domain rules; the API provides stable, right-sized data tailored to the caller's needs.

If a Controller returns an Aggregate directly as JSON, the internal structure of the domain unintentionally becomes a public contract. A change in the Aggregate can alter the JSON that clients depend on. Internal fields may leak, bidirectional relationships can cause serialization loops, lazy loading can trigger unintended queries, and clients may send back fields they are not authorized to modify.

The proper design is to explicitly define the data the API needs to accept and return, and create corresponding DTOs (Data Transfer Objects). The Application Layer converts between API DTOs and use-case/domain models; the Aggregate remains responsible for protecting invariants. A DTO is not a copy of the entire Entity. It is a data shape designed for a specific contract and purpose.

This article uses an ordering API to explain why Aggregates should not be serialized directly, how to design request/response DTOs, how to map data, and what to check regarding security, performance, versioning, and Bounded Context boundaries.

## 1. Aggregates and JSON Serve Two Different Goals

An Aggregate is a consistency boundary in the domain model. It groups objects that need to be protected by an Aggregate Root. API JSON is a format for transmitting data across a communication boundary.

An `Order` Aggregate might contain:

- `OrderId` and order status.
- `CustomerId` of the buyer.
- `OrderLine` items and prices at the time of ordering.
- Delivery address.
- Pending Domain Events awaiting processing.
- Rules and methods used to place, cancel, or modify the order.

An API returning order details to a buyer might only need:

- Order number and display status.
- Order creation date.
- List of order lines with product name, quantity, and unit price.
- Total amount.
- Selected delivery address.

This API does not need to expose all behavior, object references, internal information, or technical state of the Aggregate.

### 1.1. An Aggregate Is a Behavioral Model; a DTO Is a Data Contract

| Criterion | Aggregate / Domain Model | API DTO |
|---|---|---|
| Goal | Protect business rules and state | Exchange data over an API |
| Structure | Based on domain concepts and invariants | Based on the needs of each endpoint/use case |
| Behavior | Has domain methods | Usually carries only data |
| Identity | Entities and Aggregate Roots have identity | May contain IDs for reference |
| Relationships | May contain child Entities and Value Objects | Represents only the data that needs to be sent |
| Change drivers | Follows domain rules | Follows API versions and compatibility |
| Access control | Controlled via domain behavior | Exposes only permitted fields |

A DTO generally has no business behavior. It should not become a substitute for the Aggregate in checking critical invariants.

### 1.2. There Is No One-Entity-to-One-DTO Rule

One Aggregate can serve many different APIs:

- Order details for the buyer.
- Order list for operations staff.
- Compact order summary for a dashboard screen.
- Integration payload for a shipping system.

Each need may require a different DTO. Conversely, a single response DTO may aggregate data from multiple Aggregates or Read Models.

Therefore, do not create DTOs simply by copying every field of an Entity and changing the suffix to `Dto`. Start by asking: what does the client need to know to do its job?

## 2. Risks of Returning Aggregates Directly as JSON

Serializing a domain object graph to JSON may seem fast at first, but it typically creates hard-to-control problems as the application grows.

### 2.1. Exposing Internal Data

An Aggregate may hold information not intended for clients:

- Internal staff notes.
- Risk assessment details or rejection reasons.
- Cost price, profit margin, or supplier details.
- Identifiers or sensitive information.
- Technical flags, persistence versions, or internal processing states.
- Unpublished Domain Events.

If the entire object is serialized, merely adding a field to an Aggregate can cause that data to appear in the API unintentionally.

For example, `Order` may contain an `internalNote` field meant only for operations. If the response returns `Order` directly, buyers could see this note after a mapping change or serializer configuration update.

A DTO creates an explicit allowlist: only declared fields are exposed in the contract.

### 2.2. Exposing Internal Structure and Coupling Clients to the Domain Model

Suppose the domain changes how it represents an address from four separate fields to a `PostalAddress` Value Object. If JSON is generated directly from the Aggregate, the response structure may change accordingly:

```json
{
  "shippingAddress": {
    "street": "12 Nguyen Hue",
    "district": "District 1",
    "city": "Ho Chi Minh City"
  }
}
```

After refactoring the domain, the serializer may produce a different structure even though the API meaning has not changed. Clients must adjust to an internal structure they have no need to know about.

If the response DTO is defined independently, the domain can reorganize itself while the API preserves the old contract.

### 2.3. Circular References When Serializing Object Graphs

An object model may have bidirectional relationships:

- `Order` references `Customer`.
- `Customer` holds a list of `Order`s.
- `Order` contains `OrderLine`s.
- `OrderLine` references back to `Order`.

A serializer following these references may loop infinitely or produce unexpectedly deep nested JSON.

Simple example:

```java
class Order {
    private Customer customer;
}

class Customer {
    private List<Order> orders;
}
```

If the serializer follows `order.customer.orders[0].customer...`, it can hit a cycle. Some libraries have annotations to ignore or handle references, but that treats the symptom at the serialization layer. Designing DTOs allows representing only the needed relationships, typically via IDs or summary data.

### 2.4. Lazy Loading and Unintended Queries

An ORM may load relationships when the serializer invokes getters. A response that appears to need only one query can trigger many additional queries:

- Load `Order`.
- Load `Customer`.
- Load each `OrderLine`.
- Load `Product` for each line.
- Load `Payment` or `Shipment` for each order.

This easily causes N+1 queries, increases response latency, or raises lazy initialization exceptions once the persistence context is closed.

DTOs help define exactly what data needs to be queried. Queries can use projections, fetch plans, or appropriate Read Models instead of serializing an unbounded object graph.

### 2.5. Clients May Depend on Unstable Fields

If an API returns the entire Aggregate, clients may start using any field that appears in the JSON. Later, a field originally meant only for internal use becomes an implicit client dependency.

When needing to rename, delete, or change a field's type, the team must consider compatibility with multiple clients. API contracts must be intentionally designed and versioned, not auto-generated from domain structure.

### 2.6. Mass Assignment Risks When Receiving JSON Directly

The risk does not occur only when returning responses. If a Controller receives JSON and deserializes it directly into an Aggregate, clients can send fields they are not allowed to modify.

For instance, a buyer's request might include `status`, `totalAmount`, `approvedBy`, or `paymentState`. If object binding permits setting those fields, the client can attempt to alter server-controlled states or values.

Request DTOs clearly restrict the data clients may send. The Aggregate still validates and executes valid behavior on its own.

## 3. Designing Request DTOs by API Action

A Request DTO represents the input data of an endpoint or use case. It should contain only the information the client is allowed to supply for that action.

For example, an API requesting to place an order already created in Draft status might only accept the order ID:

```java
public record PlaceOrderRequest(
    String orderId
) {}
```

The Controller converts the request DTO into a Command:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping("/{orderId}/place")
    public ResponseEntity<PlaceOrderResponse> place(
            @PathVariable String orderId) {

        PlaceOrderResult result = placeOrder.handle(
            new PlaceOrderCommand(new OrderId(orderId))
        );

        return ResponseEntity.ok(
            new PlaceOrderResponse(
                result.orderId().value(),
                result.status().name()
            )
        );
    }
}
```

In this example, the client cannot send a new status. The `place` action is expressed by the endpoint and use case; the Aggregate decides whether the state transition is valid.

### 3.1. Separate Requests by Use Case

Do not use one large `OrderRequest` for every action such as creating an order, editing an address, placing an order, and cancelling an order.

Each action has different input data:

| Use Case | Request DTO May Contain |
|---|---|
| Create draft order | List of products, quantities, delivery address |
| Change quantity | Order ID, Line ID, new quantity |
| Change delivery address | Order ID, new address |
| Place order | Order ID or required confirmation details |
| Cancel order | Order ID, user-provided cancellation reason if allowed |

Separating DTOs restricts modifiable data and clarifies the meaning of each endpoint.

### 3.2. Do Not Accept Server-Controlled Fields

The following fields are typically decided by the server or domain:

- IDs generated according to system policy.
- Order status.
- Total amount and discount amount.
- Approver.
- Creation or completion timestamp.
- Persistence version.
- Payment status confirmed from the Payment Context.

If the client needs to propose a value, name and validate it as a specific business input. For example, `requestedDeliveryDate` can be a customer request; `confirmedDeliveryDate` is the outcome confirmed by the system. Do not use a single field for both meanings.

### 3.3. DTO Validation Does Not Replace Domain Invariants

A Request DTO can use Bean Validation to check structure:

```java
public record ChangeQuantityRequest(
    @NotNull UUID lineId,
    @Positive int quantity
) {}
```

This validation rejects requests missing an ID or having an invalid quantity before entering the use case. However, it does not replace rules such as:

- A placed order cannot have its quantity modified.
- The line item must belong to that exact Order.
- The caller must have permission to modify the order.
- The new quantity must not exceed purchase limits.

Conditions that depend on state and business context must be checked in Application/Domain according to responsibility. The Aggregate must protect invariants that every call path must obey.

## 4. Designing Response DTOs Around Caller Needs

A Response DTO defines the data the API will expose. It should contain exactly the information the client needs, with stable field names and data types.

For example, a buyer viewing order details:

```java
public record OrderDetailResponse(
    String orderId,
    String status,
    Instant placedAt,
    List<OrderLineResponse> lines,
    AddressResponse shippingAddress,
    MoneyResponse total
) {}

public record OrderLineResponse(
    String productCode,
    String productName,
    int quantity,
    MoneyResponse unitPrice,
    MoneyResponse lineTotal
) {}

public record AddressResponse(
    String recipientName,
    String street,
    String district,
    String city,
    String postalCode
) {}

public record MoneyResponse(
    String amount,
    String currency
) {}
```

This DTO does not need to contain the `place()` method, collections of other Aggregates, or all of the `Customer`'s data. It describes only the information the buyer needs to display.

### 4.1. Use Different DTOs for Different Views

An order list usually does not need full details:

```java
public record OrderSummaryResponse(
    String orderId,
    String status,
    Instant createdAt,
    String totalAmount,
    String currency,
    int lineCount
) {}
```

An admin screen may need additional operational information:

```java
public record OrderOperationsResponse(
    String orderId,
    String status,
    String customerReference,
    String paymentStatus,
    String fulfillmentStatus,
    Instant createdAt
) {}
```

The three responses may draw data from the same Aggregate or from different Read Models. Having them differ is normal because buyers, operations staff, and dashboards have different goals.

### 4.2. DTOs Can Aggregate Data from Multiple Aggregates

A dashboard response may combine `Order`, `Payment`, and `Shipment`. There is no need to create one giant Aggregate just to return a JSON payload containing all those parts.

Example:

```java
public record OrderTrackingResponse(
    String orderId,
    String orderStatus,
    String paymentStatus,
    List<ShipmentTrackingResponse> shipments
) {}

public record ShipmentTrackingResponse(
    String trackingCode,
    String deliveryStatus,
    Instant estimatedDeliveryAt
) {}
```

An Application Query Service can fetch data from the respective sources and build the response. The DTO reflects a query view, while each Aggregate retains authority over its own state.

### 4.3. Do Not Include Child Entities or Aggregates Inside DTOs

A response should not directly contain `Customer`, `Product`, `OrderLine`, or another domain class. Convert them into DTOs or appropriate simple data types.

For example, instead of:

```java
public record BadOrderResponse(
    Order order,
    Customer customer
) {}
```

Create a response consisting only of the data to expose:

```java
public record OrderDetailResponse(
    String orderId,
    String customerDisplayName,
    List<OrderLineResponse> lines,
    String status
) {}
```

This prevents domain objects from being recursively serialized and prevents the API from coupling directly to internal classes.

## 5. Conversion Flow Between API DTO, Command, and Aggregate

A common architecture can be organized along this flow:

```mermaid
flowchart LR
    J["JSON request"] --> R["Request DTO"]
    R --> M["Mapper / Adapter"]
    M --> C["Command"]
    C --> U["Application Use Case"]
    U --> A["Aggregate / Domain Service"]
    A --> U
    U --> Q["Result / Read Model"]
    Q --> O["Response DTO"]
    O --> S["JSON response"]
```

Each step has its own responsibility:

- Request DTO represents the input contract.
- Mapper converts protocol types to application/domain types.
- Command expresses the use-case intent.
- Application Service orchestrates.
- Aggregate and Domain Service execute rules.
- Result or Read Model carries the data to return.
- Response DTO represents the output contract.

Not every application needs a separate class for every arrow. For a simple use case, the Controller can convert a few fields directly. When mapping is complex or reused in multiple places, extract a mapper to keep responsibilities clear.

### 5.1. Controllers Should Not Hold Domain Logic

A Controller is typically responsible for:

- Receiving the HTTP request.
- Converting path/query/body into an input model.
- Invoking the use case.
- Converting the result into an HTTP status and response DTO.

A Controller should not calculate totals on its own, mutate Aggregate state, or inspect internal fields to make business decisions.

### 5.2. The Application Layer Does Not Have to Know About HTTP DTOs

A clean separation is for the Controller to convert `PlaceOrderRequest` into `PlaceOrderCommand`, and for the use case to return `PlaceOrderResult`. A response mapper converts that result into `PlaceOrderResponse`.

Thus, the Application Layer does not need to depend on Jackson annotations, `ResponseEntity`, or JSON structure. The same use case can be called from a REST Controller, a message handler, or a CLI.

In small applications, the same record can be used for both the Command and input DTO if it does not couple Application to the protocol. When the API and use case have diverging needs, separate them.

### 5.3. Do Not Mechanically Map Every Field

Mappers must convert intentionally:

- String API IDs into `OrderId`.
- Currency strings into a validated `Currency`.
- Quantity values into `Quantity`.
- Domain status into the published API status.
- Address Value Objects into a stable response structure.

Do not use reflection mappers to automatically copy all fields between an Aggregate and a DTO without an allowlist. Explicit mapping helps reviewers see which data is being exposed or accepted from clients.

## 6. Java Example: Creating an Order from Request DTO to Aggregate

Suppose a buyer creates a draft order with products and a delivery address.

### 6.1. Request DTO

```java
public record CreateOrderRequest(
    @NotEmpty List<@Valid CreateOrderLineRequest> lines,
    @NotNull @Valid AddressRequest shippingAddress
) {}

public record CreateOrderLineRequest(
    @NotBlank String productCode,
    @Positive int quantity
) {}

public record AddressRequest(
    @NotBlank String recipientName,
    @NotBlank String street,
    @NotBlank String city,
    @NotBlank String postalCode
) {}
```

The request accepts only the product codes, quantities, and address supplied by the customer. The client does not send an Order ID, confirmed selling price, or payment status.

### 6.2. Command and Application Data Types

```java
public record CreateOrderCommand(
    List<RequestedOrderLine> lines,
    ShippingAddress shippingAddress
) {}

public record RequestedOrderLine(
    ProductCode productCode,
    Quantity quantity
) {}
```

The Command uses types meaningful in the application/domain. It carries no HTTP or Jackson annotations.

### 6.3. Mapper from Request to Command

```java
@Component
public class CreateOrderRequestMapper {
    public CreateOrderCommand toCommand(CreateOrderRequest request) {
        List<RequestedOrderLine> lines = request.lines().stream()
            .map(line -> new RequestedOrderLine(
                new ProductCode(line.productCode()),
                new Quantity(line.quantity())
            ))
            .toList();

        AddressRequest address = request.shippingAddress();

        ShippingAddress shippingAddress = new ShippingAddress(
            address.recipientName(),
            address.street(),
            address.city(),
            address.postalCode()
        );

        return new CreateOrderCommand(lines, shippingAddress);
    }
}
```

In practice, Value Object constructors should validate and normalize data according to domain rules. The mapper can translate format errors into appropriate input errors.

### 6.4. Application Use Case

```java
public final class CreateOrderUseCase {
    private final OrderRepository orders;
    private final ProductCatalog products;

    public CreateOrderUseCase(
            OrderRepository orders,
            ProductCatalog products) {
        this.orders = orders;
        this.products = products;
    }

    public OrderCreatedResult handle(CreateOrderCommand command) {
        List<OrderLine> lines = command.lines().stream()
            .map(requested -> {
                Product product = products
                    .findByCode(requested.productCode())
                    .orElseThrow(ProductNotFoundException::new);

                return OrderLine.create(
                    product.id(),
                    product.name(),
                    requested.quantity(),
                    product.currentPrice()
                );
            })
            .toList();

        Order order = Order.createDraft(
            OrderId.newId(),
            lines,
            command.shippingAddress()
        );

        orders.save(order);

        return new OrderCreatedResult(order.id());
    }
}
```

The use case loads product information via an appropriate port, creates order lines using current prices, and asks the `Order` factory to create a valid Aggregate. Prices are determined from an authoritative system source rather than trusting prices sent by the client.

This is an illustrative example. A production system must handle stock levels, effective pricing, promotions, taxes, transactions, and idempotency per business workflow. If creating a draft order does not require locking in prices, a different pricing moment can be chosen; that choice must be affirmed by domain rules.

### 6.5. Response DTO

```java
public record CreateOrderResponse(
    String orderId,
    String status
) {}

public record OrderCreatedResult(
    OrderId orderId,
    OrderStatus status
) {}
```

Controller maps the result:

```java
@PostMapping
public ResponseEntity<CreateOrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {

    CreateOrderCommand command = requestMapper.toCommand(request);
    OrderCreatedResult result = createOrder.handle(command);

    CreateOrderResponse response = new CreateOrderResponse(
        result.orderId().value().toString(),
        result.status().name()
    );

    return ResponseEntity.status(HttpStatus.CREATED).body(response);
}
```

In a complete design, the returned status comes from the use-case result rather than being hard-coded. The example is simplified to illustrate the boundary between request, command, domain, and response.

## 7. DTOs for Updates: Avoid Turning Requests into Full-Object Overwrites

A common mistake is creating a `PUT /orders/{id}` endpoint that accepts the entire Order JSON and maps it back into an Aggregate. This easily lets clients overwrite unrelated fields or send invalid states.

### 7.1. Use Action-Based Requests

For example, changing an order line's quantity:

```java
public record ChangeOrderLineQuantityRequest(
    @NotNull UUID lineId,
    @Positive int quantity
) {}
```

The use case can execute:

```java
public void handle(
        OrderId orderId,
        ChangeOrderLineQuantityCommand command) {

    Order order = orders.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    order.changeLineQuantity(
        new OrderLineId(command.lineId()),
        new Quantity(command.quantity())
    );

    orders.save(order);
}
```

The Aggregate checks the order status, verifies that the line belongs to that order, and applies the quantity change rules.

### 7.2. Distinguishing PUT and PATCH at the Contract Level

- `PUT` generally represents replacing a resource's representation according to a defined contract.
- `PATCH` represents a partial modification.
- Command endpoints can express actions explicitly, such as `/place`, `/cancel`, or `/change-quantity`.

Regardless of the HTTP method used, clients should not be allowed to modify domain fields they lack authority over. Request semantics must be defined, with missing fields, `null` fields, and disallowed fields handled explicitly.

### 7.3. Do Not Use a DTO as a Deserializable Aggregate

A request accepting an entire `OrderDetailResponse` and mapping it into `Order` can create several problems:

- Clients can modify `status`, `total`, `customerId`, or audit data.
- Stale data can overwrite newer changes.
- Omitted fields can be set to `null` or default values.
- State transition rules are bypassed.
- Other parts of the Aggregate can be updated outside ownership rules.

Request DTOs should express intent and permitted input data; the use case loads the current Aggregate and invokes specific behavior.

## 8. DTOs and API Security

DTOs are an important protective layer, but they do not replace authorization or validation.

### 8.1. Expose Only Permitted Fields

Response DTOs should be treated as an allowlist. Before adding a field, ask:

- Is the caller authorized to view this data?
- Does the data contain personal or internal information?
- Is the field necessary for the current use case?
- Could the value be inferred or exploited to leak other information?

An admin API and a customer API may use different response DTOs even when reading the same Aggregate.

### 8.2. Do Not Trust Client-Supplied Data

Clients can edit JSON using DevTools or call the API directly. Do not trust fields such as:

- `customerId` if customer identity must come from the security context.
- `unitPrice` if pricing is decided by Product Catalog or Pricing.
- `discountAmount` if discounts are determined by policy.
- `paymentStatus` if the Payment Context is the authoritative source.
- `approvedBy` if the approver must come from the authenticated identity.

If a client is allowed to select a related object, verify access permissions and the relationship of that object in Application/Domain.

### 8.3. DTOs Do Not Replace Object-Level Authorization

Simply having `orderId` in a request does not guarantee the caller has permission to operate on that Order. The use case or security policy must verify that the caller is authorized to perform the action.

Similarly, a response DTO should not be built merely by stripping sensitive fields in the Controller after loading unnecessary data. Queries should fetch only data the caller is permitted to see under access policies.

### 8.4. Do Not Leak Internal Errors Through JSON

Domain or persistence exceptions should not be serialized directly into responses. The API should translate them into a structured, stable error DTO without exposing stack traces, SQL, table names, or internal details.

Example:

```json
{
  "type": "https://api.example.com/problems/order-state",
  "title": "Cannot place order",
  "status": 409,
  "code": "ORDER_INVALID_STATE",
  "detail": "The order is currently not in a state that allows placement."
}
```

Detail messages should suit the caller and security policies. Internal logs can retain correlation IDs and diagnostic info needed for troubleshooting, while public responses should omit sensitive data.

## 9. DTOs, Performance, and Read Models

DTOs help control payloads, but creating DTOs alone does not automatically make queries efficient. If a mapper invokes getters across many lazy relationships, N+1 query issues can still occur.

### 9.1. Select Needed Data Directly in the Query

For list pages, loading the full Aggregate is usually unnecessary. You can query a projection containing only the needed fields:

```java
public interface OrderSummaryView {
    UUID getOrderId();
    String getStatus();
    Instant getCreatedAt();
    BigDecimal getTotalAmount();
}
```

The query adapter can map the projection into `OrderSummaryResponse`. This is the read path; it does not need to instantiate the full Aggregate if no domain behavior is executed.

### 9.2. Distinguish Write Models from Read Models

The write model focuses on protecting invariants and mutating Aggregates. The read model can be optimized for querying, searching, aggregation, and pagination.

An API response can be constructed from:

- An Aggregate after a use case modifies it.
- A database projection.
- A Read Model updated from Domain Events.
- Aggregated data from multiple Bounded Contexts via integration contracts.

Do not force all read APIs to go through Aggregates just because DDD uses Repositories for Aggregates.

### 9.3. Do Not Return Unbounded Collections

An Aggregate may have thousands of lines or a long event history. A detail response should not return all data by default.

Consider:

- Pagination for lists.
- Limiting item counts.
- Separate endpoints for history or extended details.
- Summary DTOs for overview screens.
- Cursor pagination when data changes frequently.
- Projections selecting only required fields.

Smaller payloads reduce bandwidth and serialization time, while preventing an API from turning into a mechanism that loads entire object graphs.

## 10. API Versioning and Compatibility

An API is a contract between systems with independent deployment lifecycles. The domain model may change more frequently than the public contract.

### 10.1. Internal Changes Do Not Necessarily Change the API

For example, the domain changes from `fullName` to a `PersonName` Value Object, yet the API still returns:

```json
{
  "recipientName": "Nguyen An"
}
```

The mapper converts the new structure into the old field. Clients do not need to know the domain was refactored.

### 10.2. Response Changes Must Account for Compatibility

| Change | Risk to Old Clients |
|---|---|
| Add optional field | Usually compatible if clients ignore unknown fields |
| Rename field | Breaks clients reading the old field |
| Remove field | Breaks clients depending on the field |
| Change data type | Can cause parse or logic errors |
| Change field meaning | Dangerous because JSON still parses, yet business logic breaks |
| Change nested structure | Can break client mapping |

Do not assume adding a field is always safe across all clients. Some clients or schema validators reject unknown fields. Follow the API's compatibility policy and test actual consumers.

### 10.3. Do Not Use Domain Version as API Version

JPA's `@Version` or an Aggregate's version serves concurrency/persistence. It is not the HTTP contract version.

API versions can be managed via URL, header, media type, or compatibility policies. The domain model and API contract need separate evolution lifecycles.

### 10.4. DTOs Help Support Multiple API Versions

If older clients must be supported, you can keep a v1 response DTO and create a v2 response DTO, both mapped from the same application result or read model. There is no need to maintain two versions of the Aggregate.

This allows the domain to keep evolving while API migration proceeds along a clear roadmap.

## 11. DTOs and Bounded Contexts

In DDD, the same concept can have different meanings in different Bounded Contexts. An API DTO is part of the contract at a context boundary, so a single domain class should not be shared across all contexts.

For example, `Product` may be modeled differently:

- Product Catalog manages names, descriptions, categories, and publication status.
- Ordering needs `ProductId`, name, and price at the time of purchase.
- Inventory needs SKU, warehouse location, and quantity.
- Analytics needs attributes for analysis.

When Ordering publishes data to Shipping, it can send an integration DTO containing `OrderId`, delivery address, and the lines to deliver. Shipping translates that payload into its own internal model. It does not need to receive Ordering's `Order` class.

### 11.1. API DTOs Are Not Domain Events

A Request DTO describes an input intent. A Response DTO describes an outcome or read data. A Domain Event describes a fact that has occurred within the domain.

| Type | Example | Meaning |
|---|---|---|
| Request DTO / Command | `PlaceOrderRequest` | Client requests to place an order |
| Response DTO | `OrderDetailResponse` | API returns order information |
| Domain Event | `OrderPlaced` | Order was successfully placed in the domain |
| Integration Event | `OrderPlacedIntegrationEvent` | Stable notification for other contexts/systems |

Integration Events typically have their own contract, metadata like event ID, `occurredAt`, schema version, and selectively chosen payload. Do not directly serialize internal Aggregates or Domain Events and send them over a message broker.

### 11.2. Translating Through an Anti-Corruption Layer When Integrating

When receiving payloads from external systems, an adapter can translate partner DTOs into Commands or internal domain types. The Domain should not depend directly on a provider's field names, enums, or JSON structure.

If a partner renames `shipment_state` to `delivery_status`, only the adapter mapping needs to change if the business meaning stays the same.

## 12. Workflow for Designing DTOs for an Endpoint

You can use this workflow when building a new API or refactoring an endpoint that currently returns an Aggregate directly.

### Step 1: Identify the Goal of the Endpoint

Write down clearly what the caller wants to do or see. For example: "A buyer views the status and line items of an order."

Avoid starting by taking the `Order` class and deciding which fields to serialize.

### Step 2: Identify Allowed Input or Output Data

For requests, establish an allowlist of fields the client is allowed to supply. For responses, list the fields the caller is permitted to view and genuinely needs.

Separate client-proposed data from system-confirmed data.

### Step 3: Identify Related Use Cases and Domain Models

The request is converted into a Command. The use case loads the Aggregate or invokes a Query Service. Domain rules execute inside the Aggregate, Value Object, or Domain Service.

Do not let DTOs decide business state or become a second Aggregate.

### Step 4: Design the Response Around Usage Needs

Choose data types, field names, nested relationships, time formats, currencies, and null rules. Determine whether separate summary, detail, or operations views are needed.

### Step 5: Write Explicit Mappers

Convert between request/response and application/domain types. Mappers should not make business decisions such as pricing or payment confirmation.

If mapping needs data from multiple sources, place querying and coordination in the Query Service/Application Layer.

### Step 6: Check Security and Access Control

Verify that the caller is authorized to perform the action and view each piece of data. Never trust IDs or sensitive fields sent by clients.

### Step 7: Check Performance and Payload Size

Check whether queries trigger lazy relations, cause N+1 queries, or return overly large collections, and whether projections or pagination can be used.

### Step 8: Check Compatibility

Assess the impact of adding, renaming, deleting, or changing field types. Determine API versioning and client migration steps if needed.

### Step 9: Write Tests at the Right Boundaries

- Mapper tests verify field and type conversions.
- Controller/API tests verify JSON, HTTP statuses, and validation.
- Application tests verify use cases are invoked with the right data.
- Domain tests verify invariants.
- Query/integration tests verify data is queried accurately and without significant persistence issues.

## 13. Common Mistakes

**Returning an Aggregate directly from the Controller.** The domain model unintentionally becomes the API contract, risking field leaks and coupling. Create response DTOs suited to the endpoint.

**Using one DTO for all operations.** Requests to create, edit, place, and cancel an order have different permissions and data. Separate DTOs by use case.

**Receiving an entire Aggregate from JSON and saving it.** Clients can overwrite status, prices, approvers, or internal data. Accept a restricted Command/Request DTO and invoke behavior on the loaded Aggregate.

**Creating DTOs by copying all Entity fields.** This merely renames the class without creating a contract boundary. Choose fields by need and access rights.

**Putting child Entities or domain Value Objects into responses.** JSON remains coupled to the internal object graph and risks cycles or lazy loading. Map to separate response types.

**Using serializer annotations to hide every sensitive field.** Annotations can help, but an explicit DTO allowlist is easier to review and avoids letting serialization policy dictate the domain model.

**Placing business logic in mappers.** Mappers should convert representations. Decisions about prices, statuses, or modification permissions belong in domain/application.

**Assuming DTOs alone solve security.** DTOs restrict fields, but do not verify whether the caller has permission on that Order. Object-level and use-case-level authorization is needed.

**Using full Aggregates for list read APIs.** Queries can use projections or Read Models. There is no need to load object graphs just to display a few fields.

**Serializing internal Domain Events into Integration Events.** Internal events can evolve with the model. Define stable integration contracts and dedicated mappings.

**Using JPA version as API version.** The two versions serve different purposes. Persistence concurrency does not replace API contract versioning.

## 14. Checklist Before Exposing JSON

**Contract**

- Does the endpoint have a clear goal and caller?
- Are request/response DTOs designed around the use case?
- Do fields have stable names, types, and meanings?
- Are Aggregate or child Entity classes being exposed?

**Input Data**

- Does the client send only fields permitted to be changed?
- Are server-controlled fields excluded from the request?
- Are structural validation and domain validation in the right places?
- Are referenced IDs checked for access permissions?

**Output Data**

- Does the response contain only fields the caller is authorized to view?
- Are internal notes, personal data, or technical states leaked?
- Are there circular references or unnecessary deep nesting?
- Are large collections or excess data returned?

**Mapping and Querying**

- Is mapping explicit and easy to review?
- Is the mapper accidentally executing business logic?
- Do queries trigger lazy loading or N+1 queries?
- Can projections or Read Models be used?

**Operations and Compatibility**

- Does the API have a versioning policy?
- Are field changes compatible with existing clients?
- Do error responses avoid exposing stack traces and SQL?
- Do DTOs and Integration Events have separate contracts?
- Do tests verify JSON, validation, authorization, and mapping?

## 15. Conclusion

Aggregates and API DTOs serve two different goals. An Aggregate protects the behavior, state, and invariants of the domain. A DTO defines the data permitted to cross the API boundary. Returning an Aggregate directly as JSON exposes internal structure, couples clients to the domain model, and can cause serialization loops, lazy loading, redundant queries, and mass assignment.

Design Request DTOs around client actions and permissions; design Response DTOs around reading needs; translate via the Application Layer; and let Aggregates execute behavior and protect invariants. For aggregated queries, use appropriate Query Services or Read Models. For integration between Bounded Contexts, define dedicated contracts instead of sending internal domain objects.

A DTO is not an extra data layer added just to satisfy an architectural checklist. It is an intentional contract that lets the domain keep evolving without forcing every client to change alongside the internal structure of the Aggregate.
