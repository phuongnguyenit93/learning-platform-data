# Passing Only Required Data Instead of Whole Business Objects

A component often needs only a few pieces of information to complete its job. However, its API sometimes accepts an entire large business object containing many fields and relationships that the component never uses. For example, an email-sending service only needs the recipient's address and display name, yet it receives the entire `Customer` with account details, permissions, billing address, purchase history, and other data.

Passing an entire large object makes the receiver depend on a broader business model than it needs. When that model changes for another feature, components that only use a few fields may also have to be modified or recompiled. It can also expose unnecessary data, drag in storage relationships, and force tests to construct a lot of unrelated state.

In loose coupling design, data crossing a boundary should reflect the actual collaboration need. You can pass the required values or a small, clearly named and meaningful DTO/value object. After this lesson, you will be able to:

- Recognize when an API accepts an entire business object while only using part of it.
- Identify the minimal dataset that a receiver actually needs.
- Choose among individual parameters, DTOs, value objects, or business objects based on responsibility.
- Place data mapping at the appropriate boundary and keep data ownership clear.
- Test contracts so changes in the source model do not spill over to unrelated receivers.

## 1. A Component Needs Only a Few Fields but Receives an Entire Large Object

Suppose an e-commerce application sends an order confirmation email. The email service needs the recipient address, display name, order number, and total amount to build the content. Yet the current API takes the whole `Order`:

```java
class OrderEmailService {
    void sendConfirmation(Order order) {
        String email = order.getCustomer().getEmail();
        String name = order.getCustomer().getDisplayName();
        String orderNumber = order.getNumber();
        Money total = order.getTotal();

        // Build and send email.
    }
}
```

`Order` may contain line items, discounts, payment methods, delivery status, change history, and relationships to many other entities. `OrderEmailService` only needs a few pieces of data, yet the method signature makes it depend on the entire `Order` type, `Customer`, and related accessors.

```mermaid
flowchart LR
    Order[Large Order] --> Email[OrderEmailService]
    Order --> Billing[BillingService]
    Order --> Reporting[ReportingService]
    Order --> Fulfillment[FulfillmentService]
```

When one module adds a field or changes a relationship in `Order`, components accepting `Order` may have to update, even though their data needs have not changed. This is a form of stamp coupling: the entire composite structure is passed across the boundary while the receiver uses only part of it.

## 2. Identifying Minimal Data Based on Responsibility

Before changing a method signature, start from the receiver's responsibility. For an order confirmation email, you can build a table:

| Data in `Order` | Does Email Service Need It? | Reason |
|---|---|---|
| Recipient email address | Yes | Determines where to send |
| Display name | Yes | Personalizes greeting |
| Order number | Yes | Displays reference code |
| Total amount and currency | Yes | Displays confirmed amount |
| List of line items | Only if email content needs to list items | Depends on agreed email template |
| Payment token | No | Does not serve email sending and may be sensitive |
| Customer admin permissions | No | Unrelated to the task |
| Internal status history | No | Not needed to build confirmation notice |
| Delivery entity and ORM relationships | No | Detail of another business concern/storage |

The result of the analysis is the data contract needed for the email, not a copy of the whole `Order`. If the email later needs the item list, add only the data actually needed by the email template and clearly define who provides that data.

## 3. Passing the Required Values

If an operation needs one or two simple values, passing them directly often makes the contract easy to understand:

```java
// Before: takes the entire business object.
void sendWelcomeEmail(Customer customer);

// After: takes only the information needed for the greeting.
void sendWelcomeEmail(String email, String displayName);
```

Now, adding fields like `loyaltyTier`, `billingAddress`, or `accountStatus` to `Customer` does not affect the email service's signature.

However, passing too many separate parameters can also make an API hard to read and easy to pass in the wrong order. If values naturally go together and represent a clear concept, group them into a small type instead of creating a long parameter list.

## 4. Using a DTO or Value Object Tailored to the Receiver's Needs

A small DTO can describe the exact data the email service needs:

```java
record OrderConfirmationEmail(
    String recipientEmail,
    String recipientName,
    String orderNumber,
    Money total
) {}

interface OrderConfirmationSender {
    void send(OrderConfirmationEmail email);
}
```

The caller maps from the business model to the small contract at the boundary:

```java
final class ConfirmOrderService {
    private final OrderRepository orders;
    private final OrderConfirmationSender sender;

    ConfirmOrderService(
        OrderRepository orders,
        OrderConfirmationSender sender
    ) {
        this.orders = orders;
        this.sender = sender;
    }

    void confirm(OrderId id) {
        Order order = orders.getRequired(id);
        order.confirm();
        orders.save(order);

        Customer customer = order.customer();
        sender.send(new OrderConfirmationEmail(
            customer.email(),
            customer.displayName(),
            order.number(),
            order.total()
        ));
    }
}
```

`OrderConfirmationSender` receives only the data needed to send the confirmation. It does not need to import `Order`, `Customer`, or ORM entities. If the order model changes how email addresses are stored or how line items are organized, the mapping can be updated where the DTO is created without spilling into the email service.

```mermaid
flowchart LR
    Order[Order / Customer] --> Mapper[Map per use case]
    Mapper --> DTO[OrderConfirmationEmail]
    DTO --> Sender[OrderConfirmationSender]
    Sender --> Provider[Email provider]
```

A DTO describes data transferred across a boundary. A value object typically represents a concept with its own rules and semantics, such as `EmailAddress`, `Money`, `OrderId`, or `PostalAddress`. You can use value objects inside a DTO to preserve meaning and validate data rather than turning everything into indistinguishable strings or integers.

## 5. Choosing Data Shapes Based on Contract

There is no single shape suitable for every API. Choose based on quantity, meaning, and data lifecycle:

| Shape | When Suitable | Example |
|---|---|---|
| Individual parameters | A few simple, independent values | `send(email, subject)` |
| Small DTO | A group of data traveling together across a boundary | `OrderConfirmationEmail` |
| Value object | A concept with its own rules or semantics | `Money`, `EmailAddress` |
| Business object / aggregate | Receiver genuinely needs to collaborate with the object's behavior and rules | `Order.confirm()` inside the order-owning module |
| Projection / query model | Receiver needs a readable dataset aggregated from multiple sources | `CustomerOrderSummary` for reporting |

Business objects should not be removed from every API. If the receiver needs to execute behavior owned by an aggregate, passing a reference or invoking a meaningful operation via a contract may be the right choice. The problem is passing an entire large object when the receiver only needs a few fields and does not need access to all that behavior or state.

## 6. Avoid Using Persistence Entities as Inter-Module DTOs

ORM entities often carry relationships, persistence state, lazy loading, foreign keys, and lifecycle rules. If an entity is used as a request or response for another module, the receiver may inadvertently depend on storage details.

For example, `Order` may hold lazy relationships to `Customer`, `Payment`, and `OrderLine`. An email service reading `order.customer().email()` could trigger extra queries. When the persistence session has closed, the operation could even fail. If the entity has bidirectional relationships, serializing the whole object may create circular references or expose fields that should not be published.

At the boundary, convert entities into appropriate DTOs. A DTO should reflect a specific use case or API rather than necessarily copying the entire entity. This gives the receiver complete data to do its work without needing to know the storage schema.

## 7. Who Is Responsible for Creating and Validating DTOs?

Narrowing data must come with clear ownership. The module creating the DTO must ensure values come from the right source and satisfy the contract's meaning. The receiver must still validate conditions that belong to its responsibility.

For example, with `OrderConfirmationEmail`:

- `ConfirmOrderService` or a use-case mapper is responsible for extracting information from `Order` and `Customer`.
- `EmailAddress` can validate address structure when the value object is created.
- `OrderConfirmationSender` can check required fields per its contract and handle errors from the provider.
- The order-owning module is responsible for the accuracy of the order number and total amount.

Do not push business logic into mappers. A mapper transforms data representations and may reject data incompatible with the target structure; decisions like "is the order eligible for confirmation?" belong to the module owning that rule.

## 8. Avoid Creating Overly Broad Shared DTOs

A common mistaken fix is creating a `CommonContext` or `CustomerData` containing dozens of optional fields and using it for every service. Even though the name changed, the structure remains overly broad and parties continue to depend on a shared schema.

For example, the email service needs `recipientEmail` and `recipientName`, while reporting needs `customerId`, `displayName`, and `completedOrderCount`. These two needs can have separate DTOs:

```java
record EmailRecipient(String email, String displayName) {}

record CustomerOrderSummary(
    CustomerId customerId,
    String displayName,
    int completedOrderCount
) {}
```

Separate DTOs may have overlapping fields, but they represent contracts for two different use cases. If the meaning or lifecycle of the data changes independently, each contract can be adjusted independently.

Do not create a dedicated DTO for every single call if there is no benefit. If multiple callers share a small, stable concept with the same semantics, sharing that value object or DTO can make sense. Base the decision on ownership and reasons to change, not solely on field count.

## 9. Minimal Data Helps Reduce Security Risks

Passing entire objects can send sensitive data to components that have no need to use it. For example, a `Customer` object might hold identity details, verification status, payment data, or private information. If only email and display name are needed, other fields do not need to cross the service boundary.

Reducing data passed across boundaries supports the principle of data minimization:

- Reduces the number of components that can see unrelated data.
- Reduces the risk of accidentally logging sensitive fields in logs or messages.
- Reduces payload size and serialization/deserialization overhead.
- Clarifies which data is actually needed for a specific purpose.

A small DTO does not automatically replace authorization, encryption, access control, or data retention policies. If a sensitive field remains in a DTO, access permissions and logging must be controlled as usual.

## 10. Data Crossing a Boundary Must Be Meaningful and Consistent

Narrowing data must not drop necessary information or create an inconsistent snapshot. For example, `OrderConfirmationEmail` might take the total amount before the order is confirmed, but take the order number after confirmation. If data comes from different points in time, the email may display out-of-sync information.

Clarify:

- At what point in the workflow is the DTO created?
- Do the fields belong to the same version of business state?
- Who ensures that total amount, currency, and order number are consistent with one another?
- If data is sent asynchronously, does the message carry the needed snapshot or only an ID for the consumer to query back?
- If the consumer queries back, state may have changed; does the contract accept that?

For an `OrderConfirmed` event, an event payload may carry `orderId`, `customerEmail`, `orderNumber`, and `confirmedTotal` if consumers need a snapshot from the time of confirmation. If only `orderId` is sent, consumers must know how to query and accept that the read data may reflect a newer state. The choice must follow event semantics and consistency requirements.

## 11. Signs an API Is Receiving Too Much Data

When reviewing method signatures or endpoints, watch out for:

- The receiver reads only a few fields from a large object.
- The receiver navigates deeply through multiple relationships like `order.customer.profile.email`.
- Unit tests have to construct an entity with many unrelated fields just to call one method.
- The receiver imports entities or ORM types belonging to another module.
- Changing an unused field causes the receiver's tests or compilation to fail.
- Sensitive data is passed through a module that has no need to process it.
- A DTO has many optional fields because it is shared across very different use cases.
- The receiver filters or selects from a large dataset itself when the data-owning module could provide the exact needed result.

These are signals to investigate, not rigid rules. A component may need an entire aggregate if it owns a business operation on that aggregate. Ask whether the receiver needs the data, the behavior, or state ownership to fulfill its responsibility.

## 12. Process for Narrowing Data Across Boundaries

When you find an API accepting an entire large object, you can improve it in steps:

1. **Identify the receiver's task.** Clearly state the operation and outcome it is responsible for.
2. **List fields actually used.** Trace all fields and relationships read during the execution flow.
3. **Remove unnecessary data.** Check which fields are present only because the source object contains them.
4. **Choose the contract shape.** Use individual parameters for a few independent values; use a DTO or value object for a group of data with shared meaning.
5. **Place mapping at the boundary.** Convert from entities/internal models to the DTO at the appropriate use case, adapter, or query service.
6. **Define ownership and validation.** Clarify which module is responsible for the data source, business rules, and contract conditions.
7. **Verify consistency and security.** Ensure snapshots reflect the right point in time and unnecessary sensitive fields are not passed.
8. **Migrate callers and test.** Update each consumer, verify behavior, and remove the old API once no callers remain.

There is no need to create extra mapper classes if the conversion is trivial and creates no useful boundary. A small constructor or factory in the use case suffices. What matters is that conversion logic has a clear owner and is not duplicated across many callers.

## 13. Testing Data Contracts

After replacing an entity-taking API with a small DTO, test both data creation and receiver behavior:

| Test Type | What Is Verified | Example |
|---|---|---|
| Mapper/factory unit test | Only required fields are mapped accurately | `Order` produces an email DTO with the right recipient, order number, and total |
| Receiver unit test | Receiver handles the small contract properly | Sender receives the right subject/body and handles send failures |
| Contract test | Payloads or data types adhere to the contract | `OrderConfirmed` event has required fields and defined semantics |
| Integration test | Mapping, serialization, and integration work together | DTO converts to a valid payload when sent via a message broker |
| Security test | Unnecessary data is not leaked | Payment token does not appear in email DTO or logs |

A key benefit is that the sender's unit tests do not need to construct full `Order` and `Customer` objects. They only need to build `OrderConfirmationEmail` with relevant values. If `Order` adds internal fields, the sender's tests still do not need to change.

Avoid testing by verifying that the mapper calls specific internal getters in a fixed order. Test output values and observable behavior. That approach lets you change entity representation while keeping tests stable.

## 14. Comprehensive Example: Completed Order Count Report

Suppose a customer report only needs customer ID, display name, and completed order count. The current design passes the entire `Customer` along with a list of `Order` objects to `ReportService`. The report iterates over the list itself and counts statuses.

A dedicated read contract could be:

```java
record CustomerOrderSummary(
    CustomerId customerId,
    String displayName,
    int completedOrderCount
) {}

interface CustomerReportQuery {
    CustomerOrderSummary getOrderSummary(CustomerId customerId);
}
```

The query service owns aggregating data from the appropriate sources. `ReportService` receives only `CustomerOrderSummary` and formats the report. If the `Order` schema changes or data moves to an analytics warehouse, the reporting side continues working with a stable contract as long as field meanings remain unchanged.

```mermaid
flowchart LR
    CustomerStore[(Customer data)] --> Query[CustomerReportQuery implementation]
    OrderStore[(Order data)] --> Query
    Query --> Summary[CustomerOrderSummary]
    Summary --> Report[ReportService]
```

This example also shows that minimal data does not have to come from a single object. A projection can aggregate information from multiple sources and return the exact dataset a use case needs, keeping the receiver independent of source entities.

## Remember

Pass data according to the receiver's actual needs. A component that only needs a few fields should not automatically accept an entire large business object, as doing so expands dependencies on schemas, relationships, and unrelated data. Use individual parameters for a few independent values, DTOs or value objects for meaningful data groups, and aggregates when the receiver genuinely needs behavior owned by them. Establish clear mapping, validation, and ownership; keep snapshots consistent and limit sensitive data. Testing contracts lets source models evolve without forcing unrelated receivers to change.
