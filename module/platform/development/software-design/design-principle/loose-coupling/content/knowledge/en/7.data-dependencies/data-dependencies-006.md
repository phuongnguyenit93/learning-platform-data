# Transforming Data at Boundaries with Appropriate Mapping Layers

Components in a system often represent the same information in different ways. An API may use JSON field names, a domain model uses business terminology, a database uses column names and storage-friendly types, and an external service may use proprietary status codes or units.

If these representations are allowed to spread deep into multiple modules, business components become dependent on API details, storage schemas, or vendor specifics. When an external contract changes, the change can ripple into places that do not communicate directly with that system.

A **mapping layer (mapper)** converts data at the boundary between models. It allows each component to keep a representation suited to its responsibility while communicating with others through a clear contract. This lesson covers identifying boundaries that need mapping, designing mappers, handling type and semantic differences, organizing adapters, and testing transformations.

## 1. Why Transform Data at Boundaries?

### 1.1. Each Layer Has Its Own Data Model

An order management system may have multiple representations of an order:

- HTTP API receives JSON with field names matching the public contract.
- Application layer receives commands expressing user intent.
- Domain model protects business rules and state.
- Persistence layer stores data according to the database schema.
- Payment provider uses its own request/response structures and status codes.
- Message broker delivers events according to schemas subscribed to by consumers.

These representations may carry similar information yet serve different purposes. For example, the domain model may use a Money type to protect currency rules, while the API transfers integers in the smallest unit and the database stores a decimal column alongside a currency code.

If a single data type is used across all layers, layers must compromise with one another's needs. The domain may be forced to use API field names; the API may inadvertently expose internal attributes; the database schema may dictate how objects are structured in the application layer.

### 1.2. Example of Model Leakage

Suppose an endpoint directly returns an ORM entity:

~~~ts
async function getOrder(orderId: string) {
  return database.order.findUnique({
    where: { id: orderId },
    include: { internalAudit: true },
  });
}
~~~

When an ORM object is returned directly from an API:

- Response structure depends on the schema and ORM library.
- Internal fields can be exposed externally.
- Changing relationships or column names can unintentionally alter the API.
- External clients may rely on fields intended solely for storage.
- Controlling permissions and response versioning becomes difficult.

A mapper at the API boundary can transform publishable data into a dedicated response DTO. The persistence model and API contract can then evolve independently within the contract scope.

### 1.3. How Mappers Reduce Coupling

A mapper establishes an intentional transformation boundary:

1. A component receives external data according to the external party's contract.
2. An adapter or boundary layer validates structure and converts data to the model needed by the application or domain.
3. Business components process using their own types and terminology.
4. Results are mapped back to the contract the caller is allowed to see.

Consequently, details of field names, date-time formats, status codes, or nested structures stay at the boundary. Changing one representation does not necessarily force every component to change.

Mappers do not automatically create loose coupling. If a mapper calls external services, queries databases, or holds complex business rules, boundaries can still get tangled. A mapper's primary role is to convert data representations clearly and testably.

## 2. Identifying Boundaries That Need Mapping

### 2.1. API and Domain Model

Request DTOs and response DTOs describe contracts with clients. Domain models describe business concepts and rules. The two models usually should not be equated.

For example, an API may accept:

~~~ts
type CreateOrderRequestDto = {
  customer_id: string;
  items: Array<{
    product_code: string;
    quantity: number;
  }>;
  note?: string | null;
};
~~~

The application layer may use a command:

~~~ts
type CreateOrderCommand = {
  customerId: string;
  lines: Array<{
    sku: string;
    quantity: number;
  }>;
  note?: string;
};
~~~

The mapper converts field names and representations:

~~~ts
function toCreateOrderCommand(
  dto: CreateOrderRequestDto,
): CreateOrderCommand {
  return {
    customerId: dto.customer_id,
    lines: dto.items.map((item) => ({
      sku: item.product_code,
      quantity: item.quantity,
    })),
    note: dto.note ?? undefined,
  };
}
~~~

Here, the DTO keeps the API's snake_case convention; the command uses application-code naming. In this example, the contract specifies that an absent note and a null note both mean no note, so the mapper normalizes both to undefined. If those two cases carry different meanings, the command type and mapper must preserve those distinct states. External field renames can be handled inside the mapper without forcing the use case to change.

### 2.2. Domain Model and Persistence Model

Business entities can hold behavior and invariants. Database rows or ORM entities usually reflect how data is stored.

Example:

~~~ts
type OrderRow = {
  order_id: string;
  customer_id: string;
  status_code: string;
  created_at: Date;
};

type Order = {
  id: string;
  customerId: string;
  status: "Draft" | "Confirmed" | "Cancelled";
  createdAt: Date;
};

function mapOrderStatus(code: string): Order["status"] {
  switch (code) {
    case "DRAFT":
      return "Draft";
    case "CONFIRMED":
      return "Confirmed";
    case "CANCELLED":
      return "Cancelled";
    default:
      throw new Error("Unsupported order status code: " + code);
  }
}

function mapDomainStatus(status: Order["status"]): string {
  switch (status) {
    case "Draft":
      return "DRAFT";
    case "Confirmed":
      return "CONFIRMED";
    case "Cancelled":
      return "CANCELLED";
  }
}
~~~

Persistence mapper converts between the two models:

~~~ts
function toDomainOrder(row: OrderRow): Order {
  return {
    id: row.order_id,
    customerId: row.customer_id,
    status: mapOrderStatus(row.status_code),
    createdAt: row.created_at,
  };
}

function toOrderRow(order: Order): OrderRow {
  return {
    order_id: order.id,
    customer_id: order.customerId,
    status_code: mapDomainStatus(order.status),
    created_at: order.createdAt,
  };
}
~~~

In a real implementation, status mapping must handle invalid codes and schema versions. The simple example above illustrates where conversion sits; unknown codes should not be silently replaced with a default status.

### 2.3. Integrating with External Systems

External services may use structures or terminology differing from the domain. For instance, a payment provider returns statuses "authorized", "declined", or "processing", while the domain needs to represent outcomes according to its own rules.

An integration adapter receives the provider's response DTO and converts it into an internal type:

~~~ts
type ProviderPaymentResponse = {
  transaction_ref: string;
  result_code: string;
};

type PaymentOutcome =
  | { kind: "Authorized"; transactionId: string }
  | { kind: "Declined"; transactionId: string }
  | { kind: "Pending"; transactionId: string };
~~~

Converting status codes should take place inside the adapter or mapper at the integration boundary. The domain does not need to know the provider's field names or proprietary codes.

### 2.4. Event and Message Contracts

An event published to consumers is an independent contract. Event DTOs may be versioned and need to maintain compatibility with older consumers. Internal domain events may contain terminology or structures better suited to the domain.

For example, the domain emits an order-confirmed event with an aggregate or value object; the publisher maps it to a message with a published schema. Consumers in turn map the message into their own commands or internal models.

Do not send internal objects straight across a broker and let consumers depend on the producer's class structure.

### 2.5. Other Boundaries

A mapping layer is also useful when converting:

- Data from CSV, XML, or import/export files into a business model.
- Units of measurement across systems, such as grams and kilograms.
- Timezones or date-time formats.
- Country codes, currency codes, or provider-standard statuses.
- Data structures from an old API version to a new version.
- Legacy data into the model of a new bounded context.

Place mappers where two representations meet, so external parties do not force the domain to understand their structures.

## 3. Distinguishing DTOs, Mappers, Adapters, and Domain Models

These concepts often appear together yet have distinct responsibilities.

| Component | Responsibility | Example |
|---|---|---|
| DTO (Data Transfer Object) | Defines the data structure exchanged across a boundary | CreateOrderRequestDto |
| Mapper | Converts between two data representations | toCreateOrderCommand |
| Adapter | Connects an internal contract to an external technology or system | PaymentProviderAdapter |
| Domain model | Protects business concepts, behaviors, and invariants | Order aggregate, Money |
| Validator | Checks input structure, types, formats, or preconditions | Request schema validation |

An adapter typically uses a mapper internally. For example, PaymentProviderAdapter calls an HTTP client, parses JSON responses into ProviderPaymentResponse, and uses a mapper to convert into PaymentOutcome. The mapper does not need to send HTTP requests itself.

Similarly, a validator may check that a request has required fields and positive quantities. The domain must still protect business invariants when constructing objects or executing actions. API validation should not be treated as sufficient to guarantee all call paths are safe.

## 4. Designing Clear and Predictable Mappers

### 4.1. Explicit Field-by-Field Mapping

A mapper should make it obvious which field goes where. Example:

~~~ts
type CustomerApiDto = {
  customer_id: string;
  display_name: string;
  email_address: string;
};

type CustomerProfile = {
  id: string;
  name: string;
  email: string;
};

function toCustomerProfile(dto: CustomerApiDto): CustomerProfile {
  return {
    id: dto.customer_id,
    name: dto.display_name,
    email: dto.email_address,
  };
}
~~~

Explicit mapping offers several benefits:

- Easy to review which fields cross the boundary.
- Easy to spot sensitive fields that should not be published.
- Easy to notice when a contract adds or changes fields.
- Can be tested independently without starting infrastructure.
- Does not rely on implicit conventions of reflection or serialization libraries.

For a small model, a mapper may simply be a function. For complex structures, mappers can be organized into modules per boundary or adapter.

### 4.2. Distinguishing Renaming from Changing Meaning

Some mappings merely rename fields; others must convert meaning.

Examples:

- API sends amount_minor_units = 12500 for a currency with two decimal places; domain represents 125.00 units of that currency.
- Provider returns UTC time; UI displays in the user's timezone.
- Legacy system uses codes A, C, X; domain uses clearly named statuses.
- API uses null to indicate no note; domain may use an optional field.

Do not merely rename fields while ignoring units, rounding conventions, timezones, or value semantics. These differences can create business bugs even when data types are valid.

### 4.3. Handling Nulls, Missing Fields, and Default Values

The following three cases can carry different meanings:

- Field absent: client did not send information or uses an older contract version.
- Field present with null: client intentionally indicates no value.
- Field present with empty value: client sent an empty string or collection.

For example, in a profile update command:

- Omitting display_name may mean keeping the existing name.
- Sending display_name: null may mean clearing the secondary name if the contract permits.
- Sending an empty string may be invalid data.

Mappers must preserve these distinctions according to the contract. Do not use default operators or type casts that cause information to be lost unintentionally.

### 4.4. Safe Conversion of Enums and Status Codes

Do not map every unknown value to a default status without recording it. Example:

~~~ts
type ProviderStatus = "authorized" | "declined" | "processing";

type PaymentStatus = "Approved" | "Rejected" | "Pending";

function toPaymentStatus(status: ProviderStatus): PaymentStatus {
  switch (status) {
    case "authorized":
      return "Approved";
    case "declined":
      return "Rejected";
    case "processing":
      return "Pending";
  }
}
~~~

When actual data arrives from external JSON, TypeScript types do not automatically verify at runtime that the received string belongs to ProviderStatus. Runtime checks are required before calling the mapper. Unrecognized codes should produce contextual integration errors or enter a compatibility-handling workflow, depending on the contract. Avoid turning unknown statuses into Approved or another success state.

### 4.5. Mapping Collections and Nested Structures

For nested data, split mappers by data type to avoid overly long functions:

~~~ts
type AddressDto = {
  street_name: string;
  city_name: string;
  postal_code: string;
};

type Address = {
  street: string;
  city: string;
  postalCode: string;
};

function toAddress(dto: AddressDto): Address {
  return {
    street: dto.street_name,
    city: dto.city_name,
    postalCode: dto.postal_code,
  };
}
~~~

An order mapper can reuse an address mapper if both contracts genuinely share the same meaning. Do not reuse solely because two objects happen to share field names or types; confirm that semantics and conversion rules match.

## 5. Separating Mappers from Business Rules

### 5.1. Mappers Transform Representations; the Domain Enforces Rules

A mapper can:

- Rename fields.
- Convert data types or units according to a defined contract.
- Convert external status codes to internal enums.
- Construct nested structures.
- Exclude unpublished fields.
- Express conversion errors with context.

A mapper should not decide business rules such as:

- Whether a customer is allowed to place an order.
- Whether inventory is sufficient to reserve items.
- Whether an order can be cancelled in its current state.
- Whether a refund is permitted.
- Which price applies to a specific customer.

Those decisions belong to the domain or application use cases. If a mapper begins calling repositories, accessing the network, or orchestrating multiple services, consider moving that responsibility to an adapter or application service.

### 5.2. Validation Across Layers Has Different Purposes

Three types of checks can be distinguished:

1. **Structural validation:** does JSON have the right types, required fields, and formats?
2. **Conversion validation:** can values be safely represented in the target model? Are status codes supported?
3. **Business validation:** is the action valid given current state and invariants?

For example, the API can confirm quantity is a positive integer. The mapper converts product_code to sku. The domain checks whether the product can be ordered and whether the quantity is available. Each layer protects its own boundary.

### 5.3. When Mapping Fails

Do not ignore invalid fields or fabricate arbitrary default data. Define how failures are handled:

- Malformed data: return an appropriate validation error at the API.
- Unsupported enum code: report an integration error or route the message to a dead-letter queue per policy.
- Value out of representable range: reject conversion with field and source information.
- Incomplete legacy data: apply approved compatibility rules and document them clearly.
- Missing optional field: preserve missing/null/default semantics per the contract.

Mapper errors should provide enough context for investigation without putting sensitive data into logs.

## 6. Organizing Mapping Layers at the Right Boundaries

### 6.1. API Boundary

A typical HTTP flow:

~~~mermaid
flowchart LR
    CLIENT[HTTP Client] --> DTO[Request DTO]
    DTO --> VALIDATE[Validate structure]
    VALIDATE --> MAPIN[Request Mapper]
    MAPIN --> COMMAND[Application Command]
    COMMAND --> USECASE[Use Case and Domain]
    USECASE --> RESULT[Application Result]
    RESULT --> MAPOUT[Response Mapper]
    MAPOUT --> RESPONSE[Response DTO]
    RESPONSE --> CLIENT
~~~

A controller or endpoint handler can orchestrate parsing, validating, calling mappers, and invoking use cases. Do not let controllers contain all business rules. Response mappers only select and format data permitted to be returned.

### 6.2. Persistence Boundary

A repository can take responsibility for converting between domain and persistence models:

~~~ts
class SqlOrderRepository {
  constructor(private readonly database: DatabaseClient) {}

  async findById(orderId: string): Promise<Order | null> {
    const row = await this.database.orders.findOne(orderId);

    if (!row) {
      return null;
    }

    return toDomainOrder(row);
  }

  async save(order: Order): Promise<void> {
    const row = toOrderRow(order);
    await this.database.orders.upsert(row);
  }
}
~~~

The use case works with Order. It does not need to know column names, how an ORM represents relationships, or upsert commands. If the schema changes while the repository still satisfies the contract, domain and application layers can remain unchanged.

### 6.3. External Service Boundary

Integration adapters should contain communication and mapping details:

~~~ts
class PaymentProviderAdapter implements PaymentGateway {
  constructor(private readonly http: PaymentHttpClient) {}

  async authorize(command: AuthorizePayment): Promise<PaymentResult> {
    const response = await this.http.authorize({
      merchant_reference: command.orderId,
      amount_minor_units: command.amountMinorUnits,
      currency_code: command.currency,
    });

    const providerDto = parseProviderPaymentResponse(response);
    return toPaymentResult(providerDto);
  }
}
~~~

Here, the HTTP client handles communication; the parser confirms the response has a valid structure; the mapper converts provider data to PaymentResult; the adapter satisfies the PaymentGateway contract. The domain does not need to depend on provider endpoints, field names, or error codes.

### 6.4. Anti-Corruption Layer

When integrating with a legacy system or an external domain with a very different model, an **anti-corruption layer** (ACL) can be used. An ACL is an integration boundary composed of adapters, mappers, and sometimes semantic translation components to protect the internal model from external model influence.

For example, a legacy system calls a paid order CLOSED, whereas the new domain distinguishes Paid, Fulfilled, and Cancelled. The ACL must translate based on defined rules, potentially querying additional state or history. This is semantic translation, not merely field renaming.

An ACL should not turn into a new domain containing all business rules. It is only responsible for clarifying and translating contracts between two models.

## 7. Choosing an Appropriate Mapping Strategy

### 7.1. Explicit Mappers

Write dedicated mapping functions for each conversion direction. Suitable when:

- The contract has significant business meaning.
- Sensitive fields require control.
- Data differs in units or statuses.
- Clear review is needed when schemas change.

This is usually the most readable and testable option for critical boundaries.

### 7.2. Automated Mapping Libraries

Some libraries can automatically map fields with matching names or generate conversion code. They are useful when models are large and mapping rules are simple and repetitive.

Note:

- New fields can automatically cross boundaries unintentionally.
- Differences in nulls, enums, or units may be handled incorrectly.
- Complex mapping configurations can be harder to review than explicit functions.
- Runtime errors may arise if mapping relies on reflection or metadata.
- Renaming a field can cause mapping to silently skip data.

If using a library, explicitly declare mapped fields, configure strict errors when required fields are missing, and maintain contract tests for each critical model. Do not let automated tools decide business semantics.

### 7.3. Bidirectional Mapping Is Not Always Reversible

A mapping from domain to response DTO may strip internal fields or unpublished data. In that case, the original domain object cannot be reconstructed from the response alone.

Similarly, multiple legacy status codes may collapse into a single internal status; when converting back, extra context is needed to know which source code should be written. Therefore, define each direction separately:

- Request DTO → command.
- Domain → response DTO.
- Persistence row → domain.
- Domain → persistence row.
- Provider DTO → domain result.

Create a shared bidirectional mapper only when the conversion is truly symmetric and lossless.

## 8. Managing Data Versioning and Compatibility

### 8.1. External Schema Changes

When an API or message adds fields, changes types, or alters enums, the mapper is the right place to control changes. Determine:

- Is the new field required?
- Can old consumers continue reading?
- Is a removed field still used by previous versions?
- Do default values carry the same meaning across all environments?
- Do two versions need to be supported concurrently during a transition period?

Do not ignore every unknown field by default. For some contracts, ignoring extension fields makes sense; for fields affecting correctness or security, reject or require a supported version.

### 8.2. Migrating Legacy Data

When migrating from a legacy system to a new model, mappers may need to handle:

- Legacy values that no longer exist in the new domain.
- Multiple legacy statuses merged into one status.
- One legacy field holding multiple meanings.
- Unspecified timezones or measurement units.
- Missing or inconsistent data.

Document conversion rules, counts of unmappable records, and exception handling. Do not silently replace invalid data with defaults if doing so could distort business meaning.

### 8.3. Maintaining Compatibility During Rollout

When producers and consumers cannot update simultaneously, roll out in phases:

1. Expand mappers or schemas to read both old and new formats.
2. Deploy consumers supporting the new format.
3. Switch producers to emit the new format.
4. Monitor old consumers and remaining old-format data.
5. Remove legacy support only after confirming no party still uses it.

For databases, use the expand-and-contract strategy: add new structures, migrate data and clients, and remove old structures only after dependencies have been addressed.

## 9. Protecting Data and Avoiding Unintended Conversions

### 9.1. Publish Only Required Fields

Response mappers should construct DTOs from an explicit list of permitted fields. Avoid copying an entire domain or ORM object and deleting a few sensitive fields.

For example, instead of returning the whole Customer entity, a mapper can produce only:

~~~ts
type CustomerResponseDto = {
  customer_id: string;
  display_name: string;
};

function toCustomerResponse(customer: Customer): CustomerResponseDto {
  return {
    customer_id: customer.id,
    display_name: customer.displayName,
  };
}
~~~

Fields like password hashes, tokens, internal notes, or payment details should not appear simply because they exist on the source object.

### 9.2. Do Not Lose Meaningful Data

A mapper can inadvertently:

- Truncate decimals or round incorrectly.
- Convert zoned timestamps into timezone-naive times.
- Conflate null, missing fields, and empty strings.
- Map unknown status codes to a default value.
- Drop extension fields that an older consumer version still requires.
- Change measurement units without converting values.

Clearly define which fields are allowed to be dropped, which must be preserved, and which must be rejected when they cannot be represented accurately.

### 9.3. Units, Currencies, and Time

Basic data types may look identical yet carry different meanings. For instance, both amount and quantity may be numbers, yet cannot share conversion rules.

For currencies:

- Explicitly specify smallest units or decimals.
- Bind currency codes to monetary amounts.
- Specify rounding rules.
- Do not assume all currencies have the same number of decimal places.

For time:

- Distinguish an instant (an absolute point in time) from a local date/time.
- Preserve or normalize timezones per contract.
- Do not interpret offset-less date-time strings as UTC unless specified by the contract.
- Test date rollovers and daylight saving cases when relevant.

## 10. Testing Mappers and Data Boundaries

### 10.1. Unit Tests for Mappers

Mappers are usually pure functions, so they can be tested without a database or network.

~~~ts
const dto: CreateOrderRequestDto = {
  customer_id: "cust-17",
  items: [
    { product_code: "BOOK-01", quantity: 2 },
    { product_code: "PEN-02", quantity: 3 },
  ],
  note: null,
};

const command = toCreateOrderCommand(dto);

if (command.customerId !== "cust-17") {
  throw new Error("Customer id was not mapped");
}

if (command.lines.length !== 2 || command.lines[0].sku !== "BOOK-01") {
  throw new Error("Order lines were not mapped");
}

if (command.note !== undefined) {
  throw new Error("Null note should map to an absent note");
}
~~~

Test suites should cover both normal and edge cases:

- Optional fields missing, null, and empty.
- Empty collections or collections with multiple elements.
- Valid and unsupported enum codes.
- Out-of-range values.
- Timezones and units.
- Sensitive fields must not appear in responses.

### 10.2. Contract Tests on Both Sides

Contract tests verify that adapters satisfy the contracts expected by clients. Checks can include:

- API mappers produce requests conforming to published schemas.
- Persistence mappers read and write data accurately according to the schema.
- Provider adapters convert all supported statuses to the right internal outcomes.
- Event publishers emit messages with the expected version.
- Consumers can read the message versions they commit to supporting.

If multiple adapters implement the same interface, a shared contract test suite can verify consistency.

### 10.3. Integration Tests

Mapper unit tests do not prove the real system sends or receives data properly. Integration tests should verify:

- JSON serialization/deserialization.
- Queries and mappings against a real database schema in a test environment.
- Provider APIs returning responses in actual formats.
- Message brokers transmitting accurate schemas and metadata.
- Version configurations and compatibility across components.

### 10.4. Property-Based and Conditional Round-Trip Tests

For reversible conversions, round-trip checks can be performed:

~~~text
domain -> persistence row -> domain
~~~

The result should preserve committed fields and meanings. Do not require the round-tripped object to match every internal detail identically if the mapper intentionally normalizes or drops irrelevant fields.

Property-based tests are also helpful for generating diverse inputs, especially for currencies, dates/times, collections, and enums. Define invariants to preserve rather than only comparing a few fixed examples.

## 11. Refactoring Process to Add Mappers to an Existing System

When you find the domain directly depending on DTOs, ORM entities, or provider responses, you can proceed as follows:

1. **Identify boundaries:** locate where data enters or exits the component.
2. **List involved models:** document external structures, application/domain models, and persistence models.
3. **Compare semantics:** identify renamed fields, type changes, units, statuses, nullability, or publication permissions.
4. **Define target contracts:** create DTOs or internal abstractions tailored to client needs.
5. **Write explicit mappers:** convert each field and handle unmappable errors.
6. **Place mappers at adapters or boundaries:** so the domain does not need to import provider, HTTP framework, or ORM types.
7. **Migrate each client:** replace direct access with calls through the new contract.
8. **Test:** mapper unit tests, contract tests, and integration tests at boundaries.
9. **Monitor compatibility:** update consumers, schemas, migrations, and deprecation plans for old paths.
10. **Remove old dependencies:** only after no usages remain and new behavior has been verified.

Do not create dedicated mappers for every internal object. Prioritize boundaries where two models have distinct reasons to exist or where changes easily propagate.

## 12. Common Mistakes When Using Mappers

### 12.1. Using One Model for All Layers

A single class acting as request DTO, domain entity, ORM model, and response can make a change in one layer affect every other layer. Separate them when purposes, ownership, or lifecycles of the models differ.

### 12.2. Mappers Containing Business Rules

If a mapper decides whether an order can be confirmed or whether a customer gets a discount, business responsibility is misplaced. Mappers only convert representations; use cases and the domain decide behavior.

### 12.3. Overly Broad Automatic Mapping

Copying all properties by name can expose internal fields or allow new fields to automatically cross boundaries. Use allow-lists for published data and validate schemas when needed.

### 12.4. Defaulting Invalid Data

Turning unknown codes into default statuses or missing values into zero can hide integration bugs. Reject or handle them according to clearly defined compatibility rules.

### 12.5. Creating Too Many Pass-Through Layers

A mapper performing no meaningful conversion, an adapter without a clear boundary, and a DTO identical to the domain can merely increase the number of classes to maintain. Create mapping layers when they protect contracts or distinct semantics.

## 13. Checklist for Evaluating a Mapping Layer

Before accepting a mapper, check:

- [ ] Are the two models and the boundary connected by the mapper clearly identified?
- [ ] Is every field mapped explicitly and with accurate semantics?
- [ ] Do units, currencies, timezones, and statuses have clear conversion rules?
- [ ] Are missing fields, nulls, and empty values distinguished per contract?
- [ ] Are unsupported codes or values handled safely?
- [ ] Does the mapper avoid queries, network calls, and business rules?
- [ ] Do responses publish only permitted fields and avoid leaking internal data?
- [ ] Are schema or API changes isolated inside adapters/mappers?
- [ ] Are there unit tests for normal, boundary, and invalid data cases?
- [ ] Are there contract tests and integration tests for critical boundaries?
- [ ] Is the conversion lossy; if so, is that documented and accepted?
- [ ] Does adding the mapper genuinely reduce coupling without creating redundant pass-through layers?

**Conclusion:** Mapping layers let components keep data models suited to their own responsibilities and exchange information via stable contracts. Place mappers at API, persistence, message, or integration boundaries; explicitly convert both structure and semantics; keep business rules in the domain; and test mappers alongside adapters. This approach ensures changes in one data representation rarely spill into components that do not own it, thereby reducing coupling and improving maintainability.
