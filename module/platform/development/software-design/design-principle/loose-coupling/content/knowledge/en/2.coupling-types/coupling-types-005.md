# Coupling Through Data Structures Larger Than Needed

A component sometimes only needs a few pieces of information to do its job, yet receives an entire large object or data structure. For example, a notification service only needs the recipient's name and email address, but is passed the entire `Customer` containing login credentials, billing address, purchase history, roles, and privacy preferences. As a result, the notification service is tied to a data model broader than its responsibility.

This form of dependency is commonly called **stamp coupling** (coupling through a data structure): one component passes a record, object, or composite structure to another component, while the receiver uses only part of that structure. The receiver has to know the shape of the entire structure even though it only needs some fields. When the structure changes for the needs of another part of the system, places using only a small portion of it can also be affected.

In loosely coupled component design, the goal is for each component to receive exactly the data needed for its task through a clear contract. The contract can be a few individual values or a small, meaningful data type. What matters is that the data scope accurately reflects the collaboration need.

After this lesson, you can:

- Identify cases where a component receives a data structure larger than its actual need.
- Explain why depending on unnecessary fields increases ripple effects during changes.
- Distinguish stamp coupling from data coupling and several other data-dependency forms.
- Redesign parameters or DTOs around minimal contracts while maintaining data consistency.
- Choose appropriate tests to protect data boundaries between components.

## 1. When a Component Receives More Data Than It Needs

Consider an e-commerce application with a shipping label generation service. This service only needs the order ID, recipient name, shipping address, and package details. However, the current API takes the entire `Order` object:

```java
class ShippingLabelService {
    Label createLabel(Order order) {
        String recipient = order.getCustomer().getFullName();
        Address address = order.getShippingAddress();
        return carrier.createLabel(
            order.getId(),
            recipient,
            address.getStreet(),
            address.getCity(),
            address.getPostalCode()
        );
    }
}
```

`Order` may contain dozens of other pieces of information: line items, prices, discounts, payment methods, status history, internal notes, and customer data. `ShippingLabelService` reads only a few fields, yet the method signature makes it depend on the entire `Order` type and how the related fields are accessed.

This creates a wide boundary. A change in the order model can force the shipping service to recompile, update imports, adjust mocks, or fix test data, even though label creation does not need that new information.

```mermaid
flowchart TD
    Order[Large Order<br/>order id, customer, payment,<br/>line items, discounts, address...] 
    Shipping[ShippingLabelService]
    Billing[BillingService]
    Report[ReportingService]
    Order -->|entire Order| Shipping
    Order -->|entire Order| Billing
    Order -->|entire Order| Report
```

Each component receiving a large structure can become bound to parts of the model it does not actually own or use. When `Order` evolves for billing or reporting needs, other receivers also face changes to the same data type.

## 2. What Is Stamp Coupling?

Stamp coupling occurs when one component passes a composite structure such as an object, record, struct, DTO, or data row to another component, but the receiving component uses only part of the structure. The name "stamp" suggests passing a whole packet of data across the boundary even though the recipient only needs a portion of that packet.

For example:

```java
void sendWelcomeEmail(Customer customer) {
    emailClient.send(
        customer.getEmail(),
        "Welcome " + customer.getName()
    );
}
```

The method only needs an email and a name. Yet it receives `Customer`, a data type that may also contain hashed passwords, account status, payment details, addresses, and other personal data. This signature ties the email service to the application's broad customer model.

Stamp coupling does not mean every object parameter is bad. Passing an object is reasonable when the receiver needs most or all of the data as a cohesive business concept, and that structure is a stable contract matching the receiver's responsibility. Problems arise when the passed structure is significantly broader than needed, or when it belongs to another module and changes for reasons the receiver does not control.

## 3. Distinguishing Stamp Coupling and Data Coupling

Two coupling types commonly compared are stamp coupling and data coupling:

| Coupling Type | Data Crossing the Boundary | Example | Characteristic |
|---|---|---|---|
| Stamp coupling | A composite structure where the receiver uses only part | Passing the entire `Customer` while only using `email` | The receiver depends on the shape of a large structure |
| Data coupling | Only the values required for the operation are passed | Passing `email` and `name` to the email-sending function | Data scope directly reflects the receiver's need |

Example using data coupling:

```java
void sendWelcomeEmail(String email, String name) {
    emailClient.send(email, "Welcome " + name);
}
```

This function receives only the two values it needs. Adding a `loyaltyTier` field to `Customer` does not change `sendWelcomeEmail`'s signature.

However, do not interpret this as meaning splitting every field into a separate parameter is always better design. If a group of values always travels together and carries its own meaning, you can create a small type like `EmailRecipient`. That type is still a composite structure, yet it represents the exact contract of the email service without carrying the entire customer model.

```java
record EmailRecipient(String email, String displayName) {}

void sendWelcomeEmail(EmailRecipient recipient) {
    emailClient.send(
        recipient.email(),
        "Welcome " + recipient.displayName()
    );
}
```

The difference lies in the scope and meaning of the structure. `EmailRecipient` holds precisely the data the email-sending operation needs; `Customer` describes a much broader concept.

## 4. Why Oversized Structures Increase Coupling

### 4.1. Expanded Scope of Change

When multiple components receive the same large data structure, a change to one field can affect method signatures, data mappers, mocks, fixtures, and field-access code. A field added for reporting needs can alter the `Customer` type received by the email service, even though the email service never uses that field.

If the model is shared across modules or services, the impact can also spread to API contracts, event schemas, generated clients, and deployment workflows.

### 4.2. The Receiver Knows Too Much About Another's Model

When accepting `Order`, `Customer`, or a persistence entity, the consumer often must know field names, nested relationships, and conventions of that model. It may start reaching deeply, like `order.getCustomer().getProfile().getEmail()`. Internal structures gradually become an unintended public interface.

If the model changes representation or splits an object into smaller objects, every deep-reaching consumer may have to be modified.

### 4.3. Blurred Responsibility Boundaries

A component receiving full data can be tempted to perform extra operations outside its original responsibility. A notification service might start reading marketing preferences, payment status, or authorization details simply because those fields are already available. This increases the number of reasons the component must change.

### 4.4. Increased Risk of Data Exposure and Unintended Mutation

A large object may contain sensitive data or fields unrelated to the task. Passing the whole object increases the number of places that can observe that data, accidentally log it, or inadvertently mutate state. If the object is mutable, the receiver could alter a field the sender did not expect.

Narrowing data crossing the boundary helps enforce the need-to-know principle. Still, small data types do not replace proper authorization, data protection, or log controls.

### 4.5. Brittle Tests

To construct a valid `Customer` in an email-sending test, the author might have to populate many required fields unrelated to email. When the model adds new fields or changes validation rules, the email service's tests must also be updated. This makes tests reflect storage structures more than the behavior the service must guarantee.

## 5. Narrowing Data Contracts Properly

Start by identifying the component's exact operation and the information it genuinely needs. Then design parameters or data types at the boundary around that need.

### 5.1. Pass Required Values

If an operation only needs one or two independent values, passing those values directly often makes the contract easy to read.

```java
// Before: depends on the broad customer model.
void sendPasswordReset(Customer customer) { ... }

// After: expresses the exact information needed for sending.
void sendPasswordReset(EmailAddress destination, ResetLink link) { ... }
```

The example above uses `EmailAddress` and `ResetLink` types to preserve data meaning. If the system is simple, string types may suffice; if data has its own formatting or validation rules, value objects keep those rules in the right place.

### 5.2. Create Dedicated DTOs or Value Objects for the Boundary

If an operation needs a group of related data, define a small, stable structure named after its intended purpose.

```java
record ShippingRequest(
    String orderReference,
    String recipientName,
    String street,
    String city,
    String postalCode
) {}

class ShippingLabelService {
    Label createLabel(ShippingRequest request) {
        return carrier.createLabel(
            request.orderReference(),
            request.recipientName(),
            request.street(),
            request.city(),
            request.postalCode()
        );
    }
}
```

On the calling side, the application maps the internal model to the service's contract:

```java
ShippingRequest request = new ShippingRequest(
    order.getNumber(),
    order.getShippingAddress().getRecipientName(),
    order.getShippingAddress().getStreet(),
    order.getShippingAddress().getCity(),
    order.getShippingAddress().getPostalCode()
);

shippingLabelService.createLabel(request);
```

`ShippingLabelService` does not need to import or understand the `Order` entity. Changes to pricing, discounts, payment methods, or order history do not affect the label-generation contract. If shipping requirements genuinely need more information, the `ShippingRequest` contract is updated intentionally.

```mermaid
flowchart LR
    Order[Internal Order] --> Mapper[Map at boundary]
    Mapper --> Request[ShippingRequest<br/>only required data]
    Request --> Service[ShippingLabelService]
    Service --> Carrier[Shipping Carrier]
```

### 5.3. Avoid Using Persistence Entities as Inter-Module Contracts

ORM entities or domain objects often carry relationships, state, and behavior meant for persistence or internal business logic. Using an entity directly as a request or response for another module can expose persistence structure, lazy-loading, bidirectional relationships, or fields not intended for the receiver.

At the boundary, consider converting entities into appropriate DTOs or value objects. A DTO should reflect the needs of the use case; it does not have to copy the entire entity.

### 5.4. Keep Cohesive Data Groups Together

Narrowing structures does not mean breaking data into many fragmented parameters. If a group of fields together represents a single concept and always needs to be validated or processed together, a small value object is appropriate.

For example, a shipping address could be `ShippingAddress` containing street, city, and postal code. If the shipping service needs the full address, passing `ShippingAddress` is reasonable. There is no need to split it into separate parameters just to avoid passing an object.

What to avoid is using an overly broad type like `ApplicationContext`, `UserContext`, or `CommonData` holding dozens of fields and passing it to every service. A generic name does not turn a large structure into a cohesive contract.

## 6. Choosing Data Structures Based on Collaboration Boundaries

When designing parameters, weigh both current needs and contract stability:

| Question | If the Answer Is "Yes" | Direction |
|---|---|---|
| Does the receiver use only a few fields from a large object? | Remaining fields are redundant dependencies | Create small parameters or DTOs tailored to the need |
| Do the used fields always belong to the same concept? | They share cohesion and common rules | Group into a clearly named value object |
| Is the object an entity belonging to another module? | The receiver depends on an internal model | Map to a separate contract at the boundary |
| Do multiple receivers use very different subsets of fields? | One shared DTO is serving too many purposes | Create contracts per use case |
| Can the fields change independently? | A shared structure may combine multiple reasons to change | Separate contracts or appropriate owning components |

A small contract does not have to remain immutable forever. As business needs evolve, contracts can evolve. What must be ensured is that changes are intentional, owned, and checked for compatibility with consumers.

## 7. Common Refactoring Mistakes

### 7.1. Only Renaming the Object While Keeping All Data

Renaming `Customer` to `CustomerInfo` or `Order` to `OrderContext` does not reduce coupling if the new structure still holds every old field. Examine which fields genuinely need to cross the boundary and why.

### 7.2. Creating a Giant Shared DTO Used Everywhere

A DTO with dozens of optional fields shared by many APIs and services often becomes the new large model. Consumers again depend on the same schema and have to understand which fields are meaningful in each context. Prefer contracts with clear purposes aligned to the receiver's responsibility.

### 7.3. Over-Fragmentation

Splitting every field into its own type or passing a long list of primitive parameters can make signatures hard to read and easy to pass in the wrong order. Group values sharing a common meaning into small, immutable value objects when appropriate.

### 7.4. Copying Data Without Defining Ownership

Creating new DTOs requires clear mapping rules: which module creates the data, which validates it, which value is the source of truth, and when data is updated. If each component copies and interprets data in its own way, the system can develop discrepancies between copies.

### 7.5. Putting Business Logic Inside Mappers

Mappers should transform data representations and perform necessary structural checks. Business decisions such as shipping eligibility, fee calculation, or order confirmation conditions should belong to the component that owns those rules. If mappers become holders of business logic, responsibility boundaries blur again.

## 8. Testing Data Contracts

After narrowing structures, tests should verify that data passed across the boundary matches the published needs.

| Test Type | What to Verify | Example |
|---|---|---|
| Mapper unit test | Source fields map accurately to the DTO | `Order` produces `ShippingRequest` with the right shipping address |
| Receiver unit test | Component properly processes contract data | `ShippingLabelService` generates a label from `ShippingRequest` |
| Contract test | Request/response schema and semantics are compatible | Shipping API accepts required fields and returns properly formatted label IDs |
| Integration test | Mapping, serialization, and integration work together | Request is sent to the test environment with the right payload |

One benefit of a narrow contract is that receiver tests do not need to build entire large entities. You can construct `ShippingRequest` directly with minimal data to verify behavior. Separate mapper tests are responsible for proving the conversion from the internal model to the contract is accurate.

When a field outside the contract is added to an entity, the receiver's tests do not need to change. If the new field is truly needed for the receiver's business logic, update the contract, mapper, and related tests together as an intentional change.

## 9. Process for Identifying and Reducing Stamp Coupling

When you see a function taking a large object, follow these steps:

1. **List the data actually read.** Find the fields and relationships the receiver accesses in its processing flow.
2. **Determine the purpose of each field.** Which fields serve the current task, and which are merely present because the source object contains them?
3. **Review ownership.** Which module owns the current object, who has authority to change the schema, and does the receiver need to depend on that model?
4. **Choose the contract shape.** Use individual parameters for a few simple values, or a small DTO/value object for a group of data with shared meaning.
5. **Map at the boundary.** Place conversion near where the two models meet and specify clearly how missing or invalid data is handled.
6. **Test both sides.** Test the mapper to ensure accurate data, and test the receiver using the small contract to ensure independent behavior.
7. **Transition under control.** Update consumers, monitor API or event compatibility if applicable, then remove old parameters or paths when no consumers remain.

Not every case requires immediate refactoring. If a structure is stable, highly cohesive, and the receiver uses most of the data, the cost of adding an extra DTO may outweigh the benefit. Prioritize boundaries with widespread changes, unclear ownership, or data-exposure risks.

## 10. Practical Scenario

A reporting service only needs a customer ID, display name, and total completed orders. Currently, it receives the entire `Customer` along with a list of `Order` objects containing extensive details. This makes reporting depend on both customer and order models while loading unnecessary data.

Before making changes, answer:

- Which fields does the reporting service actually use?
- Is the total completed orders an input datum or a result that should be computed from another source?
- What data type clearly expresses the contract between the data-aggregation component and the report-generation component?
- Who is responsible for ensuring the total order count reflects the accurate business state?

A contract could be `CustomerOrderSummary(customerId, displayName, completedOrderCount)`. The reporting component receives exactly the aggregated data, without needing to access the full customer entity and order list. The component owning order data is responsible for calculating the count according to business rules; a mapper or query service transforms the result into the reporting contract.

This design reduces transferred data and avoids making reporting understand internal order structures. Later, if order storage changes, only the query or mapping side owning that change needs review, as long as the meaning of `CustomerOrderSummary` remains intact.

## Takeaways

Stamp coupling occurs when a component receives a large composite data structure but uses only part of it. Redundant dependencies bind the receiver to schemas, relationships, and internal decisions it does not need; changes elsewhere can spread into its contract and tests. Narrow data across boundaries with clearly purposed parameters or DTOs/value objects, keep related fields within a single concept, and test mapping separately from receiver behavior. The goal is a right-sized, stable contract that accurately reflects collaboration responsibilities.
