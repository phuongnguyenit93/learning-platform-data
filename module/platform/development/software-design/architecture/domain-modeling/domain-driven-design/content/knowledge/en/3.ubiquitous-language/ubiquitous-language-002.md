# Naming by Business Meaning Instead of Database Structure

In Domain-Driven Design (DDD), naming is part of the model. A clear name helps domain experts and the development team recognize the same concept, discuss the same rule, and locate where that rule is expressed in source code. Conversely, if class and method names only reflect table names, column codes, or storage operations, business knowledge is obscured behind technical details.

The core principle of this lesson is: **name what the business wants to express, not how the data happens to be stored**. The database still needs table and column names suited to its schema. But in the domain model, names should express concepts, intent, behaviors, and rules in the bounded context's ubiquitous language.

## Learning Objectives

After this lesson, you will be able to:

- Explain why names in the domain model should originate from business language.
- Recognize names driven by tables, columns, status codes, or technical operations.
- Name entities, value objects, behaviors, states, repositories, and domain events by business meaning.
- Distinguish names in the domain model from names in the persistence and integration layers.
- Apply a naming review process together with domain experts and the development team.

## 1. Naming Is Part of the Domain Model

A domain model consists of more than classes and relationships. The name of each concept, property, and behavior also conveys how the team understands the business. In DDD, the ubiquitous language should appear consistently across conversations, documentation, design, tests, and source code within a bounded context.

Consider an online store receiving purchase orders. Domain experts typically talk about "order", "order line", "confirm order", "cancel order", "reserve stock", and "refund". If the source code instead uses **ORD_HDR**, **REC_DTL**, **PROC_FLAG**, **UPDATE_STS**, and **AMT_01**, readers must constantly translate from technical jargon to business meaning. The model loses part of its communication role.

Compare the two naming styles:

| Structure- or Technical-Based Name | Business-Meaning Name |
| --- | --- |
| **OrderHeaderRecord** | **Order** |
| **OrderDetailRow** | **OrderLine** |
| **processOrder()** | **confirmOrder()** or **placeOrder()** depending on actual behavior |
| **updateStatus("C")** | **confirm()** |
| **amt** | **totalAmount** or **unitPrice** depending on meaning |
| **procFlag** | **confirmationStatus** or a specific domain state |
| **getOrdByNo()** | **findById(OrderId)** |
| **OrderDataManager** | **OrderRepository** or a name expressing the exact responsibility |

The names in the left column may make sense in a legacy storage system or a technical adapter. The problem arises when they become the primary language of the domain model. The name **processOrder()** does not tell whether the order is being received, confirmed, paid, or handed over for shipping. The name **confirmOrder()** states the intent more clearly, provided the business actually calls that action confirming an order.

A good name is not simply a long name or readable English. It needs to be accurate, consistent, and meaningful to people working within that business scope.

## 2. Why Database Structure Should Not Be the Naming Source for the Model

The database and the domain model serve two related but different purposes:

- A database schema organizes data for storage, querying, ensuring integrity, and meeting operational requirements.
- A domain model expresses concepts, behaviors, and rules to solve business problems.

A legacy system might use table **ORD_HDR** to store general order information and **ORD_DTL** to store order lines. That table split reflects a storage decision. Business practitioners, however, think of an order consisting of multiple order lines that can be confirmed, cancelled, or fulfilled. In the domain model, **Order** and **OrderLine** convey this meaning better.

Similarly, a **STAT_CD** column might hold codes **N**, **C**, **X**, **D**. Looking only at the column name and values, a reader cannot tell whether **C** means created, confirmed, completed, or closed. The domain model should use meaningful states such as **DRAFT**, **CONFIRMED**, **CANCELLED**, **FULFILLED** if those are the actual business states. The persistence mapping layer is responsible for converting between the domain representation and the database representation.

Illustrative example:

| Legacy Storage Schema | Domain Model | Meaning |
| --- | --- | --- |
| Table **ORD_HDR** | **Order** | An order with identity and lifecycle |
| Table **ORD_DTL** | **OrderLine** | A line item belonging to an order |
| Column **STAT_CD** | **OrderStatus** | Business state of the order |
| Column **CONF_TS** | **confirmedAt** | Timestamp when the order was confirmed |
| Column **TOT_AMT** | **totalAmount** | Total value of the order |
| Column **QTY** | **quantity** | Quantity of the order line |

A column does not always map one-to-one to a property. **totalAmount** might be calculated from order lines, stored for query optimization, or derived from a pricing rule. That decision belongs to model and storage design; the name still needs to express the true meaning of the value.

### Storage Structure Can Change Independently of Domain Language

A system may migrate from one large table to multiple tables, rename columns, add indexes, switch from a relational database to another storage mechanism, or integrate with an external service. These changes do not necessarily alter the concept of an "order" or the behavior of "confirming an order".

If the domain model depends directly on table and column names, storage changes can ripple through all business code. When domain names accurately express the business and mapping is placed at the proper boundary, the development team can adjust storage without being forced to change the model's language.

That does not mean table names must always differ from class names. A table named **orders** and a class **Order** can share the same root word because both represent an order. What should be avoided is letting details such as **_HDR**, **_ROW** suffixes, column codes, or schema abbreviation conventions dictate how domain concepts are named.

## 3. Finding Names from How Domain Experts Describe Their Work

Names should be discovered through conversations about real scenarios. Do not start by asking "Which classes should we create?"; ask what business practitioners are doing, what they call the object, and what conditions make an action valid.

For an order workflow, you can ask:

- Is the buyer creating a cart, placing an order, or submitting a purchase request?
- When is an order considered received?
- Who has the authority to confirm an order?
- Is "reserving stock" different from "issuing stock"?
- Is "cancelling an order" the same action as "refunding"?
- When does the business say an order is fulfilled?

These questions help uncover words that look synonymous yet carry different meanings. For example, "place order" may be the customer's action of submitting a purchase request; "confirm order" may be the store's action of accepting the request after checking conditions. If both behaviors are merged into **process()**, the model fails to express that distinction.

A useful practice is recording terms along with short definitions, examples, and scope of use:

| Term | Definition in Sales Scope | Must Distinguish From |
| --- | --- | --- |
| Place Order | Customer submits a purchase request with selected items | Confirm Order |
| Confirm Order | Store accepts the order after verifying required conditions | Receive Request |
| Reserve Stock | Temporarily hold stock quantity for an order per inventory policy | Issue Stock |
| Cancel Order | Terminate the order according to cancellation rules for its current state | Refund Payment |
| Refund Payment | Return an already collected amount per payment policy | Cancel Order |

Definitions in the table are illustrative examples, not mandatory terms for every store. The team must verify actual usage with domain experts. A good glossary records both important distinctions and cases where terms have not yet been agreed upon.

## 4. Naming According to Concept Type and Behavior

Names should help readers anticipate the role of each component in the model. The following practical guidelines can be applied.

### Entity and Value Object: Use Meaningful Nouns

An Entity has its own identity and lifecycle. Its name should reflect a business object the organization needs to track, such as **Order**, **Customer**, **Shipment**, or **Payment**.

A Value Object expresses a value defined by its attributes. Its name should clearly state the type of value, such as **Money**, **Address**, **Quantity**, **DateRange**, or **ShippingAddress** if that is a distinct concept in the domain.

Do not create names like **OrderTableEntity**, **MoneyRecord**, or **AddressData** just because a class is stored in a table or passed through a data layer. If a class is genuinely a database mapping object, a technical name may fit in the persistence layer. However, that class should not be confused with a domain concept.

### Methods: Use Verbs Describing Business Intent

Model methods should express actions the business recognizes:

- **confirm()** confirms the order.
- **cancel(reason)** cancels the order with an appropriate reason.
- **addItem(...)** adds an item to the order.
- **reserve(quantity)** reserves a quantity of stock.
- **calculateTotal()** calculates the total according to defined rules.

Names like **setStatus()**, **updateFlag()**, or **process()** usually describe technical operations or are too generic. If status may only change through specific behaviors, exposing a public setter can also weaken the model's invariants. Let business behaviors verify conditions before changing state.

Not every method has to be a business verb. Internal conversion, comparison, or calculation functions can use clear technical names. What matters is that the model's public API expresses the right intent and responsibilities.

### States: Use Names Describing Business Stages

A state should indicate what stage an object is currently in. Avoid cryptic codes like **S1**, **S2**, **Y**, **N** in the domain model when they carry no meaning to readers.

For example:

- **DRAFT**: the order is still in the draft stage.
- **CONFIRMED**: the order has been confirmed by the store.
- **CANCELLED**: the order has been cancelled.
- **FULFILLED**: the order has been completed according to the workflow's definition.

Do not mechanically copy these example states into every system. Some domains may need **ACCEPTED**, **PAID**, **READY_FOR_SHIPMENT**, or **DELIVERED**; others do not. Name states based on actual stages and transition conditions.

### Domain Event: Use Names Expressing What Has Happened

A Domain Event describes a business event that has already occurred, usually named in the past tense:

- **OrderPlaced**: the customer has placed an order.
- **OrderConfirmed**: the order has been confirmed.
- **StockReserved**: stock has been reserved.
- **PaymentRefunded**: the payment has been refunded.

Event names should distinguish a requested action from a completed outcome. **ConfirmOrder** can be the name of a command requesting order confirmation; **OrderConfirmed** is the event notifying that confirmation has completed. This distinction helps readers know what is an intent to process and what is a recorded fact.

### Repository and Services: Name the Exact Responsibility

A Repository should use the name of the aggregate or concept it retrieves, such as **OrderRepository**, with methods like **findById(orderId)** and **save(order)**. A name like **OrderDataManager** does not state what objects it manages or where its responsibilities end.

Domain services should have names expressing a policy or business operation that does not naturally belong to an entity or value object, such as **ShippingCostPolicy** or **CreditLimitPolicy**. Avoid dumping every operation into **CommonService**, **DataProcessor**, or a generic **Manager**. Such names often hide multiple unrelated responsibilities.

## 5. The Same Word Can Carry Different Meanings Across Bounded Contexts

Ubiquitous Language is scoped. DDD does not require an entire enterprise to use a single model and a single dictionary for every activity. A word can have different meanings in different bounded contexts.

For example, "product" in the sales bounded context might be what is presented to customers with a display name, description, and selling price. In the inventory bounded context, the corresponding item might be managed by SKU code, storage unit, bin location, and quantity. The sales team and warehouse team may both use the word "product" in daily conversation while talking about two different models.

Do not force these two models into one giant **Product** class just so everywhere uses the same name. Within each bounded context, choose names and definitions that fit the model's responsibilities. When exchanging across contexts, the context map and integration contracts must clarify how data and meaning are translated.

An organization-wide common term may need qualification in source code to avoid ambiguity. For example, **SalesProduct** and **InventoryItem** can be useful if they truly represent two separate concepts. Do not arbitrarily add prefixes to every class; use them only when they help express scope or distinguish meaning.

## 6. Keeping Domain Names Clear at the Database Boundary

In an architecture separating domain and infrastructure, the domain model can use business names while the persistence layer uses names suited to the storage technology. A repository implements the mapping between the two sides.

For example, the domain interface can look like this:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId orderId);
    void save(Order order);
}
```

The infrastructure implementation can use an ORM or SQL to read legacy tables **ORD_HDR** and **ORD_DTL**, translate status codes into **OrderStatus**, and reconstruct the **Order** model. When saving, it maps the model back to the structure required by the database.

```java
public final class SqlOrderRepository implements OrderRepository {
    // Read ORD_HDR and ORD_DTL, map to Order.
    // On save, map Order back to the existing storage structure.
}
```

This is a sketch to illustrate responsibility; actual query details, ORM usage, and aggregate reconstruction depend on the real architecture. The key point is that **Order** and **OrderRepository** express the domain language, while **SqlOrderRepository** reflects the technology in the infrastructure layer.

Similarly, an external API may have to use field names dictated by a published contract, while a translation layer maps them to the internal model. Do not arbitrarily rename integration contracts just to match the domain model; keep boundaries clear and translate at the appropriate place.

## 7. A Practical Process for Choosing and Agreeing on Names

You can apply the following sequence when discovering a new concept or behavior:

1. **Start from a business scenario.** Record who does what, to which object, under what conditions, and to achieve what outcome.
2. **Collect terms currently in use.** Ask experts and operational staff what they call objects, actions, states, and exceptions.
3. **Clarify near-synonyms.** Distinguish concepts like receive, place order, confirm, deliver, and fulfill if rules treat them as different.
4. **Identify the bounded context.** Note the scope where the name applies; check whether another team uses the same word with a different meaning.
5. **Choose names that express meaning.** Use nouns for concepts, verbs for behaviors, state names for stages, and past tense for events that have occurred.
6. **Put the name into the model and test by reading.** Read statements, method signatures, business logs, and test names to see if intent is clear.
7. **Verify with domain experts.** Present concrete examples and ask whether the name accurately reflects how they understand the work.
8. **Update the glossary and source code together.** When understanding changes, update documentation, model names, tests, and related integration points.

The following diagram summarizes the naming loop:

```mermaid
flowchart TD
    A["Business scenario"] --> B["Collect terms"]
    B --> C["Clarify meaning and scope"]
    C --> D["Choose name in ubiquitous language"]
    D --> E["Express in model and code"]
    E --> F["Verify with experts and real scenarios"]
    F -->|Needs adjustment| B
    F -->|Agreed| G["Update glossary and maintain usage"]
```

For example, when you discover that method **processOrder()** is checking conditions, confirming the order, and sending a shipment request all at once, do not just rename it to **handleOrder()**. Split the behaviors according to business meaning if they are separate steps: **confirm()**, **requestShipment()**, or another behavior verified by experts. Good naming often exposes mixed responsibilities.

## 8. Example: Moving from Technical Names to Domain Language

Suppose a system currently has code operating directly on database records:

```java
public void processOrder(String ordNo) {
    OrderHeaderRecord record = dao.getOrdByNo(ordNo);
    if ("N".equals(record.getStatCd())) {
        record.setStatCd("C");
        record.setConfTs(Instant.now());
        dao.update(record);
    }
}
```

This snippet shows that the system fetches a record, checks a status code, and updates columns. However, readers do not know what **N** and **C** mean in business terms, why only that state can transition, or whether an order must contain at least one line item.

After talking with experts, the team determines the behavior is "confirming a draft order that has at least one order line". The model can express this as follows:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;
    private Instant confirmedAt;

    public void confirm(Instant confirmedAt) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order must contain an item");
        }

        this.status = OrderStatus.CONFIRMED;
        this.confirmedAt = confirmedAt;
    }
}
```

In this example, **Order**, **OrderLine**, **confirm**, **DRAFT**, **CONFIRMED**, and **confirmedAt** speak about order concepts and rules. The repository or adapter handles reading and writing status codes in the database. Business rules reside in the appropriate model so they can be tested without knowing whether the stored status code is **C**, **02**, or another value.

This is a simplified example. In a real system, confirmation may need to check inventory, credit limits, or payment results. Those rules must be allocated to the proper responsibilities; do not put every check inside **Order** if they belong to another context or domain service.

## 9. Common Naming Mistakes

- **Bringing table and column names into the domain model:** **OrderHeader**, **OrderRow**, **StatusCode** reflect storage structure rather than business concepts.
- **Using overly generic names:** **process**, **handle**, **manage**, **data**, **info** do not reveal specific behavior or meaning.
- **Using uncommon abbreviations:** **ord**, **cust**, **amt**, **sts** force newcomers to learn a separate technical dictionary.
- **Using one word for multiple meanings:** calling every stage "process" erases the distinction between receiving, confirming, and fulfilling.
- **Naming after implementation technology:** **JpaOrderEntity** may fit a persistence class but should not be the name of a domain model concept.
- **Creating long names to hide ambiguity:** adding prefixes or suffixes does not make an unclear concept right.
- **Renaming without confirming meaning:** a word that sounds nice or follows code style rules can still mismatch how the business operates.

Clear domain names also need consistency in grammar and programming language conventions. In Java code, the team may use English for identifiers to match the ecosystem and existing conventions, but must agree on translations and term definitions with Vietnamese-speaking experts. Do not let each member translate a concept in their own way.

## 10. Checking Naming Quality

When reviewing a model or pull request, try reading the names without looking at the implementation. A few questions help evaluate them:

- Would a domain expert recognize this concept?
- Does the name convey the right meaning in the current bounded context?
- Can a reader distinguish a requested action, a completed action, and a current state?
- Does the name describe the business, or only tables, columns, frameworks, or data operations?
- If the database changed, would this name still hold true?
- Are any similar terms being used interchangeably by mistake?
- Do method names help readers understand conditions and expected outcomes?

Good names turn source code into part of the ubiquitous language. When reading **order.confirm()** or **OrderConfirmed**, readers can connect directly to the business story. When reading **updateStatCd()** or **processRecord()**, they usually have to trace the implementation to guess the intent.

## Conclusion

Naming by business meaning helps the domain model accurately convey how the organization understands and runs its work. Names for entities, value objects, behaviors, states, repositories, and domain events should come from the ubiquitous language within a bounded context. Table names, columns, and storage codes belong to the data schema; they can be mapped to the domain model at the infrastructure boundary.

An effective naming process starts from real scenarios, clarifies terms with experts, defines scope, expresses names in source code, and verifies them with business examples. When language in conversation and in source code aligns, the development team understands rules more easily, spots each component's responsibilities clearly, and adapts the model smoothly as business understanding evolves.
