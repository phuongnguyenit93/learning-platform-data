# Putting Domain Terms into Class, Method, Event, and Error Message Names

In Domain-Driven Design (DDD), Ubiquitous Language only delivers value when it appears consistently across conversations, documentation, models, and source code. If domain experts talk about "confirming an order", yet the source code calls that operation `process()`, `updateStatus()`, or `executeStep2()`, the development team must constantly translate back and forth between two expressions. That gap makes business meaning hard to recognize and easy to distort when the system changes.

Putting domain terms into class names, methods, events, and error messages helps readers see which concept the system describes, which action is performed, and why an operation is invalid. This work is not merely renaming variables to look nice. It requires the team to understand the terms properly, agree on usage within each context, and update names as business understanding evolves.

## 1. Names in Source Code Are Part of the Ubiquitous Language

Ubiquitous Language is the set of terms mutually understood and used by domain experts and the development team within a business scope. It is shaped through discussion and verified with real examples. Source code is one of the most important places to express that language, because source code records how the system interprets and executes the business.

Consider an order processing workflow. Business practitioners distinguish these concepts:

- **Draft Order:** an order being prepared that can still be edited.
- **Quote:** a price proposal with a validity period and applicable terms.
- **Inventory Reservation:** holding a quantity of stock for an order for a period of time.
- **Order Confirmation:** the decision to move an order to confirmed status after conditions are met.
- **Confirmed Order:** an order that has completed confirmation and can move to subsequent workflows.

If these concepts are represented with generic names like `Data`, `Info`, `Processor`, `Manager`, or `updateFlag()`, readers must search multiple places just to learn what they represent. When source code names use accurate business terms, the program structure becomes a verifiable expression of the domain model.

A term does not have to carry the same meaning across the entire enterprise. "Customer" in sales may be the buyer; in accounting, the related concept may be the billing recipient or the legal entity responsible for payment. Ubiquitous Language is maintained within a specific **bounded context**. If two contexts genuinely have different concepts, name them according to each context's understanding and clarify their relationship when communicating across boundaries, rather than forcing them into a seemingly unified yet ambiguous name.

## 2. Putting Business Terms into Class Names and Data Types

Class names usually represent a concept, role, or object recognized by the business. Therefore, prefer nouns or noun phrases with clear meaning in the domain.

| Generic Name | Business-Reflecting Name | Clearer Meaning |
| --- | --- | --- |
| `Data` | `Order` | An order with its own identity and lifecycle |
| `Info` | `Quote` | A price quote with value and validity period |
| `Processor` | `OrderConfirmationPolicy` | A policy determining order confirmation conditions |
| `Flag` | `CreditHold` | A credit hold state with business significance |
| `AddressData` | `BillingAddress` | Address used for invoicing |

Simply using a business noun does not automatically make a name good. `Customer` may be too broad if within the current context the team needs to distinguish `Buyer`, `BillToParty`, and `CreditAccount`. A name should express the exact concept the class is responsible for, within the scope where that class exists.

Data types can also carry domain terms. For instance, `Money`, `CreditLimit`, `DeliveryWindow`, or `TaxIdentifier` indicate what the data means and can encapsulate related rules. A `Money` type can validate currency units and valid operations; a `DeliveryWindow` type can enforce the rule that start time must precede end time.

Example:

```java
public record DeliveryWindow(
    Instant startsAt,
    Instant endsAt
) {
    public DeliveryWindow {
        if (startsAt == null || endsAt == null || !startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException(
                "Delivery window must end after it starts"
            );
        }
    }
}
```

`DeliveryWindow` tells readers that the two timestamps form a delivery interval with business meaning. If two separate `start` and `end` values are passed loosely, their rule and purpose are harder to recognize. The example above uses `IllegalArgumentException` to illustrate guarding input invariants on a value object; in a real application, turning errors into user-facing messages should be handled in the appropriate layer.

Several useful class-naming guidelines:

- Use words domain experts actually use, once definitions are agreed upon.
- Avoid technical suffixes like `Impl`, `Helper`, `Util`, or `Manager` when they obscure business responsibilities. Technical suffixes can still fit adapters or infrastructure classes when they help identify implementation roles.
- Do not append `Entity`, `DTO`, or `Model` to every name just because a class belongs to a technical category. Use them only when that distinction genuinely helps readers.
- Do not create a class for every noun in a document. Create a dedicated type only when it has responsibilities, rules, a lifecycle, or boundaries worth representing.

## 3. Naming Methods After Business Actions

Method names should indicate what action the object is performing and what that action means to the business. Prefer agreed verbs or verb phrases.

Comparison:

| Hard-to-Understand Name | Intent-Expressing Name | What Readers Can Infer |
| --- | --- | --- |
| `process()` | `confirmOrder()` | Executes the decision to confirm an order |
| `updateStatus()` | `cancelOrder()` | Cancels an order per business rules |
| `check()` | `isQuoteValidFor(order)` | Checks whether the quote applies to this order |
| `doAction()` | `reserveInventory()` | Holds stock for a specific need |
| `setFlag(false)` | `releaseReservation()` | Releases previously held inventory |

Good method names help readers grasp intent without immediately opening the method body. However, the name must accurately reflect the outcome. If `confirmOrder()` only sends a confirmation request to another system without having confirmed it yet, a name like `requestOrderConfirmation()` may be more accurate.

Example of a behavior on an order:

```java
public final class Order {
    private OrderStatus status;

    public void confirm(Quote quote, InventoryReservation reservation) {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeConfirmed("Order is not a draft");
        }

        if (!quote.isValidFor(this)) {
            throw new OrderCannotBeConfirmed("Quote is not valid for this order");
        }

        if (!reservation.isHeldFor(this)) {
            throw new OrderCannotBeConfirmed("Inventory is not reserved for this order");
        }

        status = OrderStatus.CONFIRMED;
    }
}
```

The call `order.confirm(quote, reservation)` directly expresses the business action. Conditions for confirmation are checked in the same place as the state change, helping protect order invariants. A name like `setStatus(CONFIRMED)` only describes a technical operation on a data field; it does not explain why the order is allowed to change state or what conditions must be met.

Not every method needs to live inside an entity or aggregate. A workflow coordinating multiple components can belong to an application service; a business policy can have its own type if it carries clear responsibility. Wherever it resides, the name should still use the agreed terms. Avoid having one place call it `approve`, another call it `accept`, and a third call it `confirm` if all three refer to the exact same action.

## 4. Distinguishing Commands and Events by Name

In DDD, a domain event name must express a business fact **that has happened**. Common naming uses a past-tense phrase or completed-state wording.

| Command or Intent | Event That Occurred |
| --- | --- |
| `ConfirmOrder` | `OrderConfirmed` |
| `CancelOrder` | `OrderCancelled` |
| `ReserveInventory` | `InventoryReserved` |
| `IssueInvoice` | `InvoiceIssued` |

A command expresses a request or intent to perform an action. An event records a result that has occurred. Thus, `ConfirmOrder` is not synonymous with `OrderConfirmed`: the command may be rejected because the order was cancelled or the quote expired; the event is only emitted when confirmation has truly completed.

Example:

```java
public record OrderConfirmed(
    OrderId orderId,
    QuoteId quoteId,
    ReservationId reservationId,
    Instant occurredAt
) implements DomainEvent {}
```

The name `OrderConfirmed` tells readers an event has completed. The accompanying fields help consumers understand which order the event relates to, based on which quote and reservation, and when it occurred. Event content should carry necessary business facts, have clear data types, and not depend on internal database table structures.

When naming events, note:

- Emit events only after business conditions have been satisfied and corresponding changes have been recorded under the system's consistency design.
- Use names describing facts, not names describing an unexecuted command as if it had already succeeded.
- Distinguish business events from technical notifications. `OrderConfirmed` is a domain event; `OrderConfirmationEmailSent` may be a notification-activity event, depending on the model and tracking goals.
- Maintain terminology across event names, payloads, integration documentation, and logs so readers can trace the same concept.

If a workflow has an asynchronous request-acceptance step, name it after what actually happened. For instance, `OrderConfirmationRequested` can record that the request was received; `OrderConfirmed` only records that the order was confirmed. These two events represent two different points in time and should not be used interchangeably.

## 5. Writing Error Messages in Business Language

Error messages are part of communication between the system and its users. If the system displays messages like "Invalid state transition", "Constraint violation", or "Error code 1042" to order-handling staff, they have to translate technical errors into business questions themselves: which operation failed, why, and what to do next?

A helpful message should:

1. Name the right business object or action.
2. State the cause specifically enough for users to understand the situation.
3. Guide the next step if possible.
4. Never expose stack traces, table names, SQL queries, internal paths, or sensitive data.

Example:

| Unhelpful Message | Message in Business Language |
| --- | --- |
| `Invalid status` | `Cannot confirm the order because the order has already been cancelled.` |
| `Constraint violation` | `Cannot schedule delivery because end time must be after start time.` |
| `Not found` | `No valid quote found for this order.` |
| `Operation failed` | `Cannot reserve stock because available quantity is insufficient.` |

Messages must also suit their audience. Operations staff may need the order ID and the reason stock reservation failed; end customers might only need clear guidance such as "This product currently does not have enough stock. Please reduce the quantity or choose another time." Two messages can express the same root cause at different levels of detail.

In source code, separate **stable error codes** from **display message text**. Error codes can be used programmatically by APIs or clients; display text can be localized to the user's language.

```java
public enum OrderErrorCode {
    ORDER_ALREADY_CANCELLED,
    QUOTE_EXPIRED,
    INVENTORY_NOT_AVAILABLE
}
```

In the presentation layer, error codes can be mapped to appropriate messages:

```text
QUOTE_EXPIRED
  -> The quote has expired. Please request a new quote.

INVENTORY_NOT_AVAILABLE
  -> Available inventory quantity is insufficient. Please adjust the quantity.
```

Do not use literal message strings as logical identifiers, because wording may change during copyediting or translation. Nor should you turn every error into a generic message just to avoid leaking details. Keep technical details in controlled logs, while user-facing messages reflect business causes at an appropriate level.

## 6. Keeping Terms Consistent Across the Entire Flow

A term can appear in many places: class names, methods, events, APIs, tests, logs, support docs, and error messages. If each place uses a different word, the Ubiquitous Language fragments.

For example, if the business agreed on "inventory reservation" for holding stock in advance, consider using the same concept in:

```text
InventoryReservation       // Inventory reservation concept
reserveInventory()          // Action of reserving inventory
InventoryReserved          // Event that reservation completed
INVENTORY_NOT_AVAILABLE    // Error code related to reservation availability
```

You do not need to force every name to share the exact same word stem at all costs. Names must still feel natural in the programming language and accurately reflect their role. What must be preserved is the semantic link: readers recognize that the names above refer to the same business concept.

A small glossary can help the team maintain consistency:

| Term | Definition in Context | Usage in Code |
| --- | --- | --- |
| Order | Purchase request with lifecycle from draft to fulfillment or cancellation | `Order`, `confirm()`, `OrderConfirmed` |
| Quote | Price proposal with validity period and applicable terms | `Quote`, `isValidFor()`, `QUOTE_EXPIRED` |
| Inventory Reservation | Holding stock quantity for an order for a specified duration | `InventoryReservation`, `reserveInventory()`, `InventoryReserved` |
| Order Confirmation | Decision transitioning a draft order to confirmed when conditions are met | `confirm()`, `OrderConfirmed` |

This table is not an immutable dictionary. As more of the business is discovered, the team may realize two seemingly similar terms actually mean different things, or an old name no longer fits. When that happens, update definitions, source code names, and related documentation together.

## 7. How to Find and Fix Names That Do Not Reflect the Business

You can review language in source code with a short workflow:

1. **Pick a concrete business flow:** e.g., order confirmation, refunding, or credit limit approval.
2. **Record the terms business practitioners use:** ask about meaning, conditions, exceptions, and outcomes of each step. Do not assume a familiar word already has a shared definition.
3. **Cross-check with source code:** look for names like `process`, `handle`, `data`, `status`, `flag`, `manager` and identify which concept or action they actually represent.
4. **Propose names based on examples:** test new names by reading a method call or workflow aloud. If the sentence sounds unnatural or implies the wrong outcome, revisit the term.
5. **Check context boundaries:** confirm the name carries the right meaning in the current bounded context. If transferring data to another context, translate via an explicit contract or mapping.
6. **Update related places:** rename classes, methods, events, tests, and documentation in one controlled change. Check integration points if names are exposed publicly via APIs or messages.
7. **Review again with domain experts:** read the names and examples aloud to them. If they misunderstand or do not recognize the term, adjust the model and naming.

For instance, a `processOrder()` method might be doing three things: checking the quote, reserving inventory, and confirming the order. Renaming it to `confirmOrder()` only solves the language part if the behavior is truly confirmation. If the method coordinates multiple steps, the application service might be named `ConfirmOrderService` or `ConfirmOrderHandler`, while state-guarding behavior remains on the appropriate domain model. New names must reflect each component's actual responsibility.

When renaming, do not mechanically find-and-replace terms across the entire repository. The same word can mean different things in another context; a technical name can also be appropriate in the infrastructure layer. Make changes based on verified scope and meaning.

## 8. Common Mistakes When Applying

**Using jargon-sounding terms that have not been agreed upon.** A developer picks `Settlement` on their own while the accounting team distinguishes reconciliation, payment, and final settlement. The name sounds right yet can distort the model. Ask experts and record definitions before spreading the name.

**Using one name for multiple concepts.** `Customer` might represent the buyer, billing recipient, and credit account. When concepts have different rules and lifecycles, distinguish them in the model or bounded context.

**Naming after data structures instead of business meaning.** `updateOrderStatus()` can let any caller change status arbitrarily. A method like `cancel()` or `confirm()` clearly expresses the action and creates a point to guard valid conditions.

**Naming events as though a command succeeded.** Emitting `OrderConfirmed` right when receiving `ConfirmOrder` misleads consumers if the operation is later rejected. Name events after facts that have occurred.

**Putting technical details into user-facing messages.** Constraint names or database errors do not help operators know what to do. Translate errors into business language at the communication layer while keeping technical details in appropriate logs.

**Trying to create one uniform set of names for every bounded context.** One word can carry different meanings across sales, warehouse, and accounting. The goal is clarity within each context and transparent translation across contexts, not forcing everywhere to use the same model.

## 9. Criteria for Checking Naming Quality

Before accepting a class, method, event, or error message name, ask yourself:

- Would someone familiar with the business recognize this term?
- Does the name carry the right meaning in the current bounded context?
- Can readers understand the role or action without tracing through many layers of code?
- Does the method name accurately describe the outcome without promising something that has not happened?
- Does the event name record a completed fact?
- Does the error message clearly explain what happened and the next step to handle it?
- Is the naming consistent with related tests, APIs, messages, and documentation?

Ubiquitous Language is not finished once and frozen. It evolves alongside understanding of the business domain. When the team uncovers a new concept, an exception, or an unclear boundary, discuss it, update definitions, and reflect the change in source code. When class, method, event, and error message names tell one consistent business story together, source code becomes the place storing and enforcing a model that both experts and developers can understand together.
