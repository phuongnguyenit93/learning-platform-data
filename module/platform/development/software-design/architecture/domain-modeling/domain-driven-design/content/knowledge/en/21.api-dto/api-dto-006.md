# Versioning Communication Contracts and Evolving Internal Models

In Domain-Driven Design (DDD), the domain model is designed to express the rules and language of a bounded context. An API serves a different goal: providing a stable communication contract for clients, partners, or other systems. The two models are related, but they do not need to be identical.

If an API directly returns domain entities or aggregates, internal changes such as splitting an aggregate, renaming an attribute, changing ORMs, or adjusting relationships can unintentionally alter the contract clients rely on. Conversely, if the API contract is designed independently, the team can evolve the internal model and transform data at the boundary without forcing all clients to upgrade at once.

Once an API is in use, the contract must evolve in a controlled way. Adding fields, changing data types, altering status meanings, or removing endpoints can all affect clients. Versioning helps manage incompatible changes, though not every change requires creating a new version. Teams must distinguish compatible changes from breaking changes, choose an appropriate versioning strategy, maintain mappings between DTOs and the domain model, and roll out changes in phases so old and new versions can coexist for a transition period.

## 1. The Domain Model and API Contract Serve Two Different Purposes

The **domain model** expresses concepts, behavior, identity, and invariants inside a bounded context. It is optimized to protect business rules and support model evolution.

The **API contract** describes what a provider offers and what consumers are permitted to send or receive: endpoints, methods, fields, data types, validation, errors, pagination, access control, and operation semantics.

Both models may talk about an order while representing different aspects:

| Domain model | API contract |
| --- | --- |
| `Order` aggregate | `OrderResponse` or order resource |
| `OrderId` | `orderId` string in JSON or path parameter |
| `Money` value object | `amount` and `currency` pair per API schema |
| `confirm()` | Request sent to an endpoint or API command |
| Invariant that an empty order cannot be confirmed | Validation/error contract understandable by clients |
| Domain event `OrderConfirmed` | HTTP response or separately published integration event |

The API does not need to expose aggregate structure, child entities, or Java class names. A domain model can change many times while the API contract stays intact if the meaning relied upon by clients does not change.

### 1.1. Why Not Return Entities or Aggregates Directly?

Returning entities directly typically introduces risks:

- Clients become coupled to internal attribute names and structures.
- An ORM may serialize lazy relationships, triggering unexpected queries or circular references.
- Adding an internal attribute can accidentally leak data.
- Changing aggregate or entity relationships forces the API to change as well.
- Clients may send back fields they are not authorized to modify.
- Security rules and edit permissions become hard to control per use case.

A DTO (Data Transfer Object) creates a data shape dedicated to crossing boundaries. DTOs help select which fields are published, which fields are accepted, and how data is represented without coupling the domain model to protocols.

### 1.2. A DTO Is Not a Domain Object

A DTO typically only carries data. It may be created for a request, response, or message. It does not necessarily have identity, behavior, or invariants like entities and aggregates.

An `OrderCreateRequest` may contain `productId`, `quantity`, and a delivery address. The domain model can turn those values into `Order`, `OrderLine`, `ProductId`, `Quantity`, and `ShippingAddress` after validating domain rules. Do not treat a request DTO as an aggregate simply because their fields look alike.

## 2. A Communication Contract Is a Commitment to Consumers

When a client integrates with an API, it relies on several assumptions:

- Endpoints and HTTP methods have stable meanings.
- Field names and data types do not change unexpectedly.
- Required, optional, and nullable fields have clear semantics.
- Enum values and statuses are interpreted consistently.
- Error codes and error structures can be handled reliably.
- Pagination, sorting, and filtering rules do not change silently.
- Actions with side effects have published semantics.

These assumptions form the contract. A change may compile cleanly on the server yet still break clients at runtime. For example, changing `totalAmount` from a decimal number to a string can cause client parsing to fail; adding a new value to an enum can cause older clients to hit an unhandled branch.

The contract should be treated as a product the provider delivers to consumers. Therefore, changes must be evaluated from the consumer's perspective, not solely from server source code.

## 3. DTOs at the API Boundary

Separate DTOs should generally exist for requests and responses. The two directions have different needs: requests accept only data the client is allowed to supply; responses expose only data the client is allowed to see.

Example:

```java
public record CreateOrderRequest(
        String customerId,
        List<CreateOrderLineRequest> lines,
        String promotionCode
) {}

public record CreateOrderLineRequest(
        String productId,
        int quantity
) {}

public record OrderResponse(
        String orderId,
        String status,
        MoneyResponse total,
        Instant createdAt
) {}

public record MoneyResponse(
        String amount,
        String currency
) {}
```

The DTOs above define the communication shape. The Application layer can convert `CreateOrderRequest` into a command or use-case input type. Responses are built from application results or read models.

### 3.1. Request DTOs Are Not Writable Copies of Entities

Do not accept a full `OrderEntity` and let the client send every attribute. Clients should not decide fields like `status`, `createdAt`, `approvedBy`, internal `version`, or `paymentCapturedAt` unless the use case permits it.

Create action-oriented requests:

- `CreateOrderRequest` to create an order.
- `ChangeDeliveryAddressRequest` to change the delivery address.
- `CancelOrderRequest` to request order cancellation.
- `ConfirmOrderRequest` if the client is actually permitted to trigger the confirmation use case.

This helps the API express intent and restrict write permissions. For an operation with business significance, a dedicated endpoint/command is usually clearer than a generic request allowing every field to be edited.

### 3.2. Response DTOs Can Vary by Use Case

A list screen may need only `OrderSummaryResponse`, whereas a detail page needs `OrderDetailResponse`. A shipping partner needs only the order ID, delivery address, packages, and handover time. There is no need to use one giant DTO for every consumer.

However, do not create too many DTOs merely because each screen renders things slightly differently. Distinguish client presentation needs from business contracts that require stability.

## 4. Internal Model Changes Do Not Necessarily Change the API

Suppose `Order` initially stores `customerName` and `customerAddress` directly. Later, the team switches to referencing `CustomerId` and retrieving customer info via another aggregate. This is a domain model change. If the API still needs to return the name and address at order placement time, the mapper can retrieve the appropriate snapshot and continue returning the same response structure.

Several internal changes can typically be hidden behind mapping:

- Renaming classes, packages, or methods.
- Splitting an entity into multiple value objects.
- Merging or splitting aggregates.
- Switching from JPA to JDBC or changing databases.
- Changing table structures and storage layouts.
- Adding domain services or modifying policies.
- Changing calculation logic while preserving published API semantics.

The condition is that externally observable output and behavior from the consumer's viewpoint still satisfy the contract. If a change alters the business meaning clients rely on, it may be a contract change even if the JSON schema stays identical.

### 4.1. Mapping Is the Boundary Protecting the Model

Mappers convert between DTOs, commands/queries, and domain/read models. Mapping does more than rename fields; it is also where API representations correspond to domain concepts.

For example, the API accepts `customerId` as a string. The mapper can convert it into `CustomerId`. The API accepts quantity as an integer. The mapper can convert it into a `Quantity` value object. The API returns `CONFIRMED`, while the domain model uses a different status representation; the mapper decides which public representation belongs to the contract.

Do not place all business rules inside mappers. Mappers transform data and check structure; the domain model must still protect invariants, even when the use case is invoked from messages, batch jobs, or CLIs instead of HTTP.

## 5. Backward Compatibility and Breaking Changes

An API change must be evaluated against existing consumers. In the context of a provider updating the server:

- **Backward-compatible provider change:** the new server still accepts valid requests from older clients and returns responses older clients can understand.
- **Breaking change:** a client functioning properly under the old contract may fail or misinterpret data when interacting with the new server.

The terms backward/forward compatibility are sometimes used from a schema or consumer perspective, so project documentation should clarify which direction is being evaluated. What matters is verifying concrete interactions between producer/provider and consumer/client.

### 5.1. Changes That Are Usually Compatible

Certain changes can be compatible if client and server follow appropriate rules:

- Adding an optional response field when old clients ignore unknown fields.
- Adding a new endpoint without changing old endpoints.
- Adding an optional request field when the new server has a clear default and old clients omit that field.
- Adding optional metadata to a response.
- Optimizing internal implementations without altering observable behavior.

However, "adding a field" is not automatically safe. A client using strict JSON schemas or generated models may reject unknown response fields. An older server may reject requests containing new fields if deserialization is strictly configured. Real consumer and provider behavior must be verified.

### 5.2. Changes That Are Usually Breaking Changes

The following changes typically break the contract:

- Deleting or renaming an endpoint in active use.
- Changing the HTTP method or altering endpoint semantics.
- Removing or renaming a response field.
- Changing a field's data type, unit, or format.
- Adding a required request field that older clients do not send.
- Changing an optional field to required.
- Changing how `null`, absent fields, or default values are interpreted.
- Changing the meaning of an enum, status, or error code.
- Changing pagination, sorting, or filtering rules.
- Tightening validation so previously valid requests are rejected.
- Changing operation semantics while keeping the same endpoint and schema.

For instance, `status = "CONFIRMED"` previously meant the order was confirmed and the warehouse could prepare shipment. If the server changes the meaning to "confirmation requested but not yet finalized", the schema is unchanged yet the contract changed semantically.

## 6. Changing Fields and Data Types

When modifying a field, examine its name, type, nullability, units, value domain, and semantics.

| Change | Risk | Common Handling Approach |
| --- | --- | --- |
| Add optional response field | Strict clients may reject unknown fields | Check consumers; announce clearly and test |
| Add optional request field | Older servers may reject unknown fields | Send only after provider supports it or version it |
| Remove field | Clients reading the field fail | Keep field during deprecation period, create new version if needed |
| Rename field | Clients cannot find the old name | Add new field alongside old, migrate consumers, then remove in a new version |
| Change numeric type to string | Clients parsing old type fail | Create a new field/contract or new API version |
| Change measurement unit | Clients miscalculate even though data type is unchanged | Define a new field with explicit units or a new version |
| Add enum value | Exhaustive clients may fail to handle it | Design tolerant consumers with an unknown branch |
| Add required value | Old clients do not supply it | Use a compatible default or a new version |

### 6.1. Null, Absent, and Empty Are Three Distinct States

In JSON, a field can be:

- Absent: `{"name": "An"}`.
- Present with `null`: `{"name": "An", "middleName": null}`.
- Present with an empty string: `{"name": "An", "middleName": ""}`.

These three cases can have different meanings, especially with `PATCH`. An absent field may mean "no change"; `null` may mean "clear value"; an empty string may be invalid or valid depending on the domain.

The contract must define these semantics clearly. Do not switch from absent to `null` or vice versa without assessing client impact.

### 6.2. Enums Need an Unknown Strategy

The server may add a new status such as `PARTIALLY_FULFILLED`. Old clients might use exhaustive switch statements or parsers accepting only known enum values. The API should document that new values can appear, and clients need appropriate unknown-value handling if compatibility requires it.

If clients cannot accept unknown values, adding an enum value can be a breaking change. Never assume enums are always safe just because a new value is appended.

## 7. API Versioning Strategies

When an incompatible change is necessary, a team can publish a new contract version. Several common approaches exist.

### 7.1. Version in the URL

Example:

```text
GET /api/v1/orders/ORD-501
GET /api/v2/orders/ORD-501
```

Pros:

- Easy to see and test via browser or curl.
- Easy to route and observe logs per version.
- OpenAPI documentation can clearly separate versions.

Cons:

- The URL version becomes a public part of the resource path.
- Can create many routes/controllers if mapping is not well organized.
- Requires a lifecycle policy for older versions.

This is straightforward and widely used, though not the only standard.

### 7.2. Version via Header

Clients send the version in a request header, for example:

```http
GET /api/orders/ORD-501
Accept: application/vnd.example.order-v2+json
```

The advantage is that resource URIs stay stable while representations change. The drawback is that the version is less visible in URLs and requires clear tooling and header documentation.

### 7.3. Version via Media Type or Content Negotiation

Clients use `Accept` to request a specific representation and may use `Content-Type` for request bodies. This works well when an organization wants to express multiple representations for the same resource.

### 7.4. Version in Schema or Message Type

For shared messages/events or schemas, the version can sit in the subject, schema name, envelope, or metadata—for example, `sales.order-confirmed.v2`. This is a message contract concern and does not have to use the same mechanism as REST APIs.

### 7.5. Do Not Version Every Release

An API version should not bump just because the server is deployed or an internal field is added to the domain model. Versions reflect public contracts or semantics. If changes remain compatible, keep the current version and ship the new implementation.

## 8. Maintaining Multiple Versions Without Duplicating the Domain Model

When API v1 and v2 coexist, do not build two completely separate domain models if both serve the same bounded context and business rules. Instead, use separate adapters/mappers for each contract.

```text
                 API v1 Controller
                        |
                        v
                 V1 Request/Response
                        |
                        v
                 V1 Mapper / Adapter
                        |
                        +--------------------+
                                             |
                                             v
                                      Application Use Case
                                             |
                                             v
                                         Domain Model
                                             ^
                                             |
                 V2 Mapper / Adapter         |
                        ^                    |
                        |                    |
                 V2 Request/Response         |
                        ^                    |
                        |                    |
                 API v2 Controller ----------+
```

The two controllers or adapters translate different DTO versions into the same command/use case if semantics are equivalent. Responses are mapped from the application result to the respective DTO.

### 8.1. Java Example: Two Response Contracts

Suppose v1 returns status as a string and total amount in two separate fields; v2 groups money into an object:

```java
public record OrderResponseV1(
        String id,
        String status,
        String totalAmount,
        String currency
) {}

public record OrderResponseV2(
        String orderId,
        OrderStatusResponse status,
        MoneyResponse total,
        Instant confirmedAt
) {}

public record MoneyResponse(
        String amount,
        String currency
) {}

public enum OrderStatusResponse {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
```

A mapper can convert the same read model into both shapes:

```java
public final class OrderResponseMapper {
    public OrderResponseV1 toV1(OrderView order) {
        return new OrderResponseV1(
                order.id().value(),
                order.status().name(),
                order.total().amount().toPlainString(),
                order.total().currency().getCurrencyCode()
        );
    }

    public OrderResponseV2 toV2(OrderView order) {
        return new OrderResponseV2(
                order.id().value(),
                mapStatus(order.status()),
                new MoneyResponse(
                        order.total().amount().toPlainString(),
                        order.total().currency().getCurrencyCode()
                ),
                order.confirmedAt()
        );
    }

    private OrderStatusResponse mapStatus(OrderStatus status) {
        return switch (status) {
            case DRAFT -> OrderStatusResponse.DRAFT;
            case CONFIRMED -> OrderStatusResponse.CONFIRMED;
            case CANCELLED -> OrderStatusResponse.CANCELLED;
        };
    }
}
```

The example illustrates mapping; `OrderView` is an application read model, not necessarily an aggregate entity. If the domain introduces a new status that v1 cannot represent, the v1 mapper must have an explicit policy: map to a published equivalent status, return an intentional error, or withhold that data from v1. Never silently assign misleading semantics.

### 8.2. Keep Request DTOs Separate per Version

If v1 and v2 requests differ, keep separate DTOs:

```java
public record CreateOrderRequestV1(
        String customerId,
        List<OrderLineRequestV1> lines
) {}

public record CreateOrderRequestV2(
        String buyerReference,
        List<OrderLineRequestV2> items,
        String promotionCode
) {}
```

Each adapter converts the request into an internal command. Do not use a single DTO with many nullable fields just to serve every version, as that creates many invalid state combinations.

## 9. Mapping Does Not Replace Validation and Domain Rules

Validation at the API boundary typically checks structure and input preconditions such as required fields, format, length, or data types. The domain model checks business rules and invariants.

Example:

- DTO validation: `quantity` must be present and a positive integer.
- Domain rule: can the product be sold at the time of ordering?
- DTO validation: `promotionCode` does not exceed the length limit.
- Domain rule: does the promo code apply to this customer segment and product?

Do not rely solely on controller validation annotations. Use cases can be invoked from messages or batch jobs; domain rules must be protected inside the model or appropriate application/domain service.

### 9.1. Avoid Mass Assignment

If requests are mapped automatically onto entities, clients can submit fields they are not allowed to update such as `status`, `ownerId`, `approvedAt`, or `creditLimit`. Select input fields by use case and build explicit commands.

### 9.2. Handle Errors According to the Contract

Domain exceptions should not be serialized directly into responses. The API adapter or exception handler converts application errors into a stable public error structure—such as error code, appropriate message, field errors, and correlation ID. Never let stack traces, internal class names, or SQL messages leak outward.

## 10. Compatible API Changes: Examples and Conditions

Some changes are often considered additive, yet must be verified against how consumers actually parse the contract.

### 10.1. Adding an Optional Response Field

The server adds `estimatedDeliveryAt` to the response. Older clients that ignore unknown fields can continue operating. However, clients generated from strict schemas or using deserializers that reject unknown fields may fail. Thus, contract tests or confirmation of client parsing behavior are necessary.

### 10.2. Adding an Optional Request Field

The new server accepts `promotionCode` while still handling older requests where it is absent. This is usually backward-compatible with older clients. However, if a newer client sends `promotionCode` to an older server that rejects unknown fields, requests may fail. Deploy server support before clients start sending the new field.

### 10.3. Adding an Enum Value

The server adds the `PARTIALLY_SHIPPED` status. Older clients need an unknown-handling branch or fallback display logic. If clients use generated enums with strict parsers, this change can break compatibility.

### 10.4. Changing Semantics

The server changes `createdAt` from request receipt time to order commit time. Data type and name remain unchanged, yet meaning changed. This is a contract change because consumers may rely on that field to measure intake latency.

### 10.5. Tightening Validation

Previously, the API accepted strings with leading whitespace; later, the server starts rejecting them. Even though the schema did not change, a previously valid request has become invalid. This can be a breaking change for existing clients.

## 11. Deprecation and Sunsetting Old Versions

When an incompatible change is needed, do not remove the old version immediately after deploying the new one. Clients have varying release cycles and upgrade capabilities.

A typical roadmap includes:

1. Publish the new contract and the reason for change.
2. Deploy the new version alongside the old version.
3. Provide migration mapping guides from old fields/endpoints to new ones.
4. Announce the deprecation window and target end-of-support date.
5. Monitor traffic by client, version, and consumer.
6. Support consumers in migrating and verify contract tests.
7. Stop accepting traffic on the old version once published criteria are met.
8. Remove old code and mappings once no valid consumers remain.

### 11.1. Deprecation Needs Specific Information

A deprecation notice should state:

- Which API or field is deprecated.
- Which endpoint, field, or version replaces it.
- Semantic changes, if any.
- End-of-support timeline.
- How to check whether clients are still calling the old version.
- Contact channels or migration documentation.

For HTTP APIs, headers such as `Deprecation`, `Sunset`, or documentation links can be used per organizational policy if infrastructure supports them. Do not merely rename something in documentation without notifying active consumers.

### 11.2. Monitor Usage Before Removing

Logs or metrics should show which endpoints/versions are being called, which clients are calling them, and what errors occur. Avoid logging sensitive data solely to identify consumers. Even when live traffic drops to zero, check batch jobs, partners, or periodically scheduled clients before deleting the version.

## 12. Evolving Models and Databases with Expand–Migrate–Contract

It is not just APIs that evolve. Domain models and database schemas also change over time. A safe rollout approach is **Expand–Migrate–Contract**, enabling old and new application versions to run concurrently during the transition period.

For example, the database has a `customer_name` column, and the team wants to replace it with `buyer_display_name`.

### Phase 1: Expand

- Add the new column `buyer_display_name`.
- Keep the old column `customer_name`.
- Deploy code capable of reading old and new data or writing both simultaneously during the transition.
- Do not drop the old column while older application instances still use it.

### Phase 2: Migrate

- Backfill data from the old column to the new column.
- Verify row counts, nulls, and discrepancies.
- Gradually switch reads to the new column.
- Monitor and resolve out-of-sync writes.

### Phase 3: Contract

- Confirm all instances and jobs have stopped using the old column.
- Stop writing to the old column.
- Drop the old column in a separate deployment.
- Remove transitional mappings and code once safe.

```text
Old schema + old application
          |
          v
EXPAND: add new column, keep old column
          |
          v
MIGRATE: dual read/write, backfill, verify
          |
          v
Switch all consumers to new representation
          |
          v
CONTRACT: stop old writes, remove old column/code
```

### 12.1. Why Not Rename the Column Directly?

If new code only reads the new column while an older instance is still running and writing to the old column, data will not be updated where the new code expects it. During a rolling deployment, multiple application versions coexist. Expand–Migrate–Contract creates a compatibility window for gradual transition.

### 12.2. Not Every Change Requires Dual Writes

Dual writes can introduce extra risk if the two columns are not updated atomically or if an error occurs between writes. If a view, generated column, well-managed trigger, or alternative migration strategy works, pick the lower-risk option. Whichever approach is chosen, establish rules defining the source of truth in each phase and how to detect drift.

### 12.3. The Domain Model Can Change While the API Stays the Same

After the new schema is deployed, the domain model can use `BuyerDisplayName` instead of `customerName`. The API mapper can still return `customerName` for v1 and `buyerDisplayName` for v2. This is why contracts must be decoupled from storage structures and internal models.

## 13. Contract Testing and API Documentation

Unit tests for mappers do not prove full compatibility between provider and consumer. Contracts must be tested at the boundary.

### 13.1. Provider Contract Tests

Provider tests confirm the live API returns the published status codes, headers, schemas, required fields, and semantics. OpenAPI validation or integration tests invoking endpoints can be used.

### 13.2. Consumer-Driven Contract Tests

Consumer-driven contract tests capture the assumptions consumers actually rely on. The provider runs tests to verify its changes do not break registered consumer contracts.

This kind of testing is valuable when multiple teams deploy independently. It catches changes that look additive yet actually break deserializers or client assumptions.

### 13.3. Testing Mappers per Version

Mappers for v1 and v2 should have dedicated tests for:

- Required and optional fields.
- New enum values or unmappable statuses.
- `null` and absent.
- Currency units, timestamps, and decimals.
- Ensuring sensitive data does not appear.
- Translating new domain statuses according to public policy.

### 13.4. OpenAPI and Concrete Examples

OpenAPI can describe endpoints, request/response schemas, authentication, error responses, and examples. Documentation should be updated alongside code, validated in CI, and include a changelog for contract changes.

Do not treat an OpenAPI file as the single source of truth if it is never verified against the implementation. Contract tests help catch drift between documentation and code.

## 14. Rules for Designing Evolvable DTOs

Several principles keep DTOs stable as the domain model changes:

- **Use separate DTOs per direction.** Requests and responses usually have different permissions and data requirements.
- **Design around use cases or resource contracts.** Do not serialize aggregates directly.
- **Name fields in public language.** API names can differ from internal class or field names.
- **Define optional, nullable, and defaults explicitly.** Never leave clients guessing.
- **Define units and formats.** Currencies, time zones, weights, and quantities need explicit semantics.
- **Do not expose internal fields.** Avoid `internalStatus`, database IDs, or operational info outside the contract.
- **Have a strategy for extensible enums.** Consumers must handle unknown values per policy.
- **Keep the error contract stable.** Clients should rely on error codes rather than parsing arbitrary messages.
- **Do not use one giant DTO for all versions.** Keep adapters separate and mappings explicit.
- **Do not version merely for internal releases.** Create a new version only when the contract or semantics must change incompatibly.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Returning JPA entities or aggregates directly | Clients become coupled to internal structure and may see unintended data | Use separate response DTOs |
| Using the same DTO for request and response | Clients can submit fields only the server should manage | Separate DTOs by direction and use case |
| Changing the domain model and changing the API immediately to match | Internal changes become unnecessary breaking changes | Use mappers to keep contracts stable |
| Assuming adding fields is always compatible | Strict clients or old servers may reject unknown fields | Check parsing behavior and consumer/provider support |
| Changing semantics while keeping the same field name | Clients misinterpret data without parse errors | Treat semantics as part of the contract |
| Creating a new version for every deployment | Version sprawl and operational overhead | Version based on incompatible contract changes |
| Using one DTO with many nullable fields for every version | Many invalid state combinations and hard-to-test logic | Create separate DTOs/adapters per supported contract |
| Removing old versions immediately after deploying new ones | Un-upgraded consumers suffer outages | Deprecate, measure usage, and migrate with timelines |
| Changing database schema in one step during rolling deploys | Old and new instances are incompatible | Use Expand–Migrate–Contract |
| Using uncontrolled dual writes | Two data representations drift out of sync | Define primary source, transactions, and backfill checks |
| Testing only mappers without contract tests | Real API may drift from OpenAPI or consumer assumptions | Add provider/consumer contract tests |
| Arbitrarily mapping new domain statuses to old values | Clients receive misleading semantics | Define explicit mappings, fallbacks, or new versions |

## 16. Workflow for Managing an API Change

When needing to modify an API or domain model, teams can follow this sequence.

### Step 1: Identify the Goal of the Change

Clarify whether the change stems from business rules, internal modeling, security, performance, or consumer needs. Identify the bounded context owning the data and related use cases.

### Step 2: Identify the Affected Contract Scope

List endpoints, requests, responses, error codes, enums, events, or schemas used by consumers. Also check behaviors not captured in JSON schemas such as ordering, idempotency, and state semantics.

### Step 3: Classify Compatibility

Evaluate the change from the perspective of old clients against the new server and, if needed, new clients against the old server. Check optional/required fields, unknown fields, enums, nullability, formatting, and validation.

### Step 4: Choose an Evolution Path

If compatible, keep the version and extend according to clear rules. If incompatible, choose a new version or an equivalent transition period. Do not create a version merely for internal changes.

### Step 5: Design DTOs and Mappings

Create suitable request/response DTOs. Map to command/query/domain models. Define how new statuses, snapshots, defaults, and errors are represented.

### Step 6: Deploy Side by Side When Needed

Keep old and new adapters running concurrently. Share use cases/domain models if semantics match; separate logic when business processes truly differ.

### Step 7: Migrate Data and Applications

If the internal schema changes, use Expand–Migrate–Contract or an equivalent compatibility plan. Verify rolling deployments and background jobs.

### Step 8: Run Contract Tests

Run mapper unit tests, provider contract tests, consumer-driven contract tests, and integration tests for critical flows. Test strict clients and legacy data as well.

### Step 9: Deprecate and Monitor

Announce deprecation of the old version, provide migration docs, and monitor usage and errors. Stop support only after meeting published criteria and handling remaining consumers.

### Step 10: Clean Up Transitional Code

Once the old version is no longer used, remove legacy controllers, DTOs, mappers, and schemas as planned. Document contract decisions as a reference for future changes.

## 17. Practical Principles

When managing API versions and internal model changes, teams should remember:

- **Maintain the domain/API boundary.** The domain model protects business logic; DTOs express the communication contract.
- **Evaluate changes from the consumer's perspective.** Server code compiling cleanly does not prove clients still work.
- **Distinguish structure from semantics.** The same JSON schema with altered meaning is still a contract change.
- **Use mappers intentionally.** Mapping is a translation boundary, not a replacement for domain rules.
- **Separate requests and responses.** Clients send only fields permitted by the use case.
- **Do not version every internal change.** Versions reflect public contracts.
- **Manage multiple versions in adapters.** Use separate DTOs and mappers while sharing use cases/domain models where appropriate.
- **Explicitly define null, absent, enums, and units.** These are commonly overlooked sources of breaking changes.
- **Roll out data changes in phases.** Expand–Migrate–Contract supports rolling deployments.
- **Test contracts with consumers.** OpenAPI, provider tests, and consumer-driven contract tests complement each other.
- **Deprecate with timelines and measure usage.** Never remove an old version before knowing who still calls it.
- **Preserve history and interpretability.** For transactional data, do not let model changes alter how historical data is interpreted.

An API contract needs to remain stable long enough for consumers to develop independently, while the domain model needs freedom to change to reflect deeper business understanding. DTOs and mappers create the boundary between those two needs. When teams accurately classify compatible changes, version truly contract-breaking changes, roll out migrations in phases, and test against consumers, the system can evolve without forcing every component to upgrade at the exact same time.

## 18. Self-Check Questions

1. Why should the domain model and API contract not be treated as the same model?
2. What changes and risks do DTOs protect aggregates against?
3. Distinguish a request DTO, response DTO, and domain object using an order creation example.
4. What internal domain model changes can be hidden behind mapping without bumping the API version?
5. In the context of a provider updating the server, what defines a change compatible with old clients?
6. Why is adding a response field or enum value not guaranteed to be safe?
7. Distinguish absent, `null`, and empty; why does this matter for `PATCH`?
8. Compare versioning in the URL, header/media type, and schema/message type.
9. How can you support API v1 and v2 without duplicating the entire domain model?
10. What problem does Expand–Migrate–Contract solve when multiple application versions run concurrently during a rolling deployment?
11. How do provider contract tests and consumer-driven contract tests complement each other?
12. Pick a real API change, classify its compatibility, identify the DTOs/mappers to update, outline a version/deprecation roadmap, and specify the required tests.
