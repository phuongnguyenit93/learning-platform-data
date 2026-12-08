# Choosing Concepts to Serve Business Decisions Instead of Simulating All of Reality

In Domain-Driven Design (DDD), a domain model is not a miniature replica of the real world. It is a selective representation of part of the business, created to help stakeholders understand the problem, discuss rules, and make consistent decisions.

An enterprise has vast amounts of information about customers, products, employees, transactions, devices, locations, and interaction histories. Software does not need to store or describe all of those things in the same model. It only needs the concepts, attributes, behaviors, and relationships that are meaningful to the responsibilities of the Bounded Context under consideration.

Therefore, the key question when building a model is not “What things exist in real life?” but rather:

**“Which decisions does the business team need to make, and which concepts do they need to understand in order to make those decisions correctly?”**

This mindset keeps the model focused, reflects the business language accurately, and prevents the system from turning into a massive data repository that fails to express business rules clearly.

## 1. A Domain Model Is a Purposeful Abstraction

### 1.1. A Model Is Not a Copy of Reality

A model is how people select certain aspects of reality to describe, explain, or predict a problem. Every model has:

- **Purpose:** Which questions was the model created to answer, or which decisions does it support?
- **Scope:** Which part of reality is being considered?
- **Concepts:** Which objects, events, roles, rules, and relationships matter?
- **Level of detail:** How deeply does it need to be represented to be usable?
- **Boundaries:** What does the model not attempt to explain?

For example, a city transit map focuses on roads, intersections, and directions of travel. It does not need to show the paint color of every house, the location of each park bench, or residents' daily schedules. Those details may be true of the real world, but they do not serve the purpose of wayfinding.

A domain model works the same way. An ordering model needs to explain confirming an order, calculating prices, reserving inventory, and cancelling an order. It does not necessarily need to know the UI color the customer saw or how many times the customer moved the mouse before clicking the place-order button.

### 1.2. A Good Model Clarifies Decisions

A useful model helps its users answer business questions consistently:

- Is an order eligible for confirmation?
- Which price applies to the transaction at this moment?
- How long can a product be reserved?
- Who has the authority to approve an exception?
- When an event occurs, how must the business state change?
- If two rules conflict, which rule takes precedence?

If a concept does not help explain any decision, behavior, constraint, or event within the scope being modeled, consider whether it truly belongs in the model.

This does not mean unselected information is useless. It may be needed for reporting, analytics, the user interface, operations, or another Bounded Context. The point is not to cram all of those needs into the same domain model merely because the data is available.

### 1.3. A Model Is Always Tied to a Context

A concept may be represented differently across Bounded Contexts because each context solves a distinct problem.

For example, a buyer may appear under multiple perspectives:

| Context | Concept of Interest | Meaningful Information |
|---|---|---|
| Customer Support | Person needing assistance | Contact history, support requests, priority level |
| Ordering | Person placing an order | Ordering details, purchase terms, delivery address at the time of ordering |
| Billing | Party responsible for payment | Invoicing details, tax ID, payment terms |
| Marketing | Campaign target | Marketing consent, segment, preferences, and engagement behavior |

This may be the same person in real life, yet the business model does not necessarily share a single `Customer` object containing every attribute and rule. Forcing contexts to share one unified model causes separate requirements to conflict easily and blurs responsibilities.

## 2. Starting from Decisions and Business Questions

### 2.1. Identify Decisions Before Listing Concepts

An effective way to choose concepts is to start with the decisions the business needs to make.

For example, in an order confirmation workflow:

1. Can the order be accepted?
2. What is the final price of each order line?
3. Can the items be reserved?
4. Has the payment met the conditions to confirm the order?
5. Does the order need to be routed for manual handling?

For each decision, ask:

- Who or which component is responsible for the decision?
- When is the decision made?
- Which inputs affect the outcome?
- Which rules must be applied?
- How is the outcome represented?
- Can the decision be changed or revisited?
- Which exception cases need to be handled?

These questions create a path from business needs to concepts. Instead of starting with a long list of nouns such as Customer, Product, Address, Payment, Promotion, Device, and Employee, the team can identify the exact information needed for each decision.

### 2.2. Use Concrete Scenarios to Validate

Do not just ask domain experts, “What data does the business need?” That question often leads to a list of data fields based on habit or existing screens.

Ask experts to walk through specific cases:

- A normal order that was just confirmed.
- An order rejected because items are out of stock.
- An order whose price changed between the time the customer added items to the cart and checkout.
- A payment that is pending or whose result is delivered multiple times.
- An order requiring staff approval for an exception.

Trace each case from start to finish. Record the decisions, the facts used, the rules applied, and the outcomes. Concrete scenarios often expose crucial concepts that abstract discussions overlook.

### 2.3. Distinguish Business Questions from UI Requirements

Questions such as “Which columns should the screen display?”, “Where should the button be placed?”, or “Do we need to save the latest filter?” are usually questions about user experience or implementation details.

They can be important, but they are not enough to define a domain model. Follow up by asking:

- What does the user need to understand or decide from that information?
- Does this information change any business rule?
- Does it need to be preserved to explain a decision later?
- Which context owns the responsibility for it?

For instance, the red color of a status badge in the UI may just be a display convention. However, the meaning of the “Payment Overdue” status and the rule for transitioning an order into that status are domain content.

## 3. Choosing Concepts by Their Role in the Business

Not every noun in a conversation needs to become a class or an entity. A concept can be an entity, value object, domain event, policy, service, role, or simply descriptive data.

### 3.1. Entity: A Concept That Must Preserve Identity

An Entity is an object with continuous identity across its lifecycle, even when some of its attributes change.

For example:

- An `Order` must preserve its identity as the delivery address, status, or order lines change.
- A `Customer Account` must preserve its identity when contact details or account settings change.
- A `Shipment` must preserve its identity as a parcel is handed over through multiple statuses.

Do not create an entity merely because a noun appears in a document. Ask:

- Does the business need to recognize the same object across different points in time?
- Does the object have its own lifecycle and behavior?
- Are there rules governing how the object changes?
- Do other parties need to reference this exact object?

If the answers are mostly no, that concept may simply be an attribute or a value object.

### 3.2. Value Object: A Concept Defined by Its Values

A Value Object describes a characteristic or business value and is typically compared by its contents rather than by identity. It can be immutable to prevent unintended modifications.

For example:

- `Money` consisting of an amount and a currency.
- `DateRange` consisting of a start date and an end date.
- `ShippingAddress` describing the address used for a single delivery.
- `Percentage` representing a rate with appropriate boundary rules.

A shipping address can be stored as a snapshot taken at the time the order is placed. If the customer later changes their address in their profile, the address on the old order must still remain as it was at the confirmed decision. What matters is the meaning of the address within the Ordering Context, not the fact that in real life that address can change.

### 3.3. Domain Event: What Happened?

A Domain Event expresses a business occurrence that has already happened and is meaningful to the domain.

For example:

- `OrderSubmitted`: the customer has submitted the order.
- `OrderConfirmed`: the order has been confirmed according to business conditions.
- `InventoryReserved`: the stock has been reserved.
- `PaymentCaptured`: the payment has been captured.

Events help describe progress and coordinate across contexts. Do not create events for every technical action such as opening a modal, reloading a page, or writing a log, unless that action carries genuine business meaning.

### 3.4. Policy and Business Rules

A Policy expresses a guideline or rule governing a decision. Rules can be represented through conditions, behaviors on an entity/aggregate, or an appropriate domain component.

For example:

- Do not confirm an order if inventory has not been reserved.
- Apply a promo code only when the order satisfies the campaign's conditions.
- Transactions exceeding a threshold require approval from an authorized person.

When you discover a rule, do not rush to turn it into a separate class. First determine who owns the rule, its scope of applicability, and which concepts must collaborate to enforce it.

### 3.5. Role and Role-Based Concepts

A person or organization can play different roles depending on the transaction.

For example, in an order:

- The person placing the order is the `Buyer`.
- The person receiving the goods is the `Recipient`.
- The party making the payment is the `Payer`.
- The party receiving the invoice is the `Invoice Recipient`.

These roles may be played by the same person or by different people. If the model only has a single `Customer` field and assumes the buyer is always the recipient, it cannot express gift purchases or a company ordering on behalf of an employee.

Create a role concept when that distinction affects decisions or responsibilities. There is no need to split out a separate class for every title if the business has no distinct behavior or rule for it.

## 4. Selecting Meaningful Attributes and Relationships

Once concepts are identified, choose the attributes and relationships that serve the questions outlined earlier.

### 4.1. Attributes Need a Business Reason

For each attribute, ask:

- Which decision uses this attribute?
- At what point in time is it determined?
- Who is the authoritative source of the value?
- Can the value change?
- If it changes, does its history need to be preserved?
- Do we need to distinguish between unknown, not applicable, and empty values?
- Does this attribute belong to the context under consideration?

For example, Ordering might need:

| Attribute | Business Reason |
|---|---|
| `OrderId` | Identify the order throughout its lifecycle |
| `BuyerId` | Identify the party placing the order |
| `RecipientAddress` | Identify the finalized delivery destination |
| `Currency` | Interpret monetary values |
| `UnitPrice` | Preserve the unit price applied at ordering time |
| `Quantity` | Calculate item quantities and line totals |
| `SubmittedAt` | Determine when the order was submitted |
| `Status` | Track progress and determine the next allowed decisions |

Information such as profile avatar color, the browser the customer used, or page scroll count may be useful for Analytics or UX, but it does not necessarily belong in the Ordering domain model.

### 4.2. Relationships Must Express Business Meaning

A relationship should not be created merely because two tables share a foreign key or two objects appear on the same screen.

Express relationships as business statements:

- An `Order` consists of one or more `Order Line`s.
- An `Order` is placed by a `Buyer`.
- A `Shipment` may carry items from one or more orders, depending on shipping policy.
- A `Payment Transaction` is executed to settle a specific obligation.

Then verify:

- Does the relationship hold in all cases?
- Is it one-to-many or many-to-many?
- Does the relationship change over time?
- Does a snapshot or history need to be stored?
- Who owns the lifecycle of each side?

### 4.3. Do Not Assume All Related Data Must Live in One Aggregate

A conceptual model may contain many relationships, but that does not mean every object must be loaded, saved, or modified within a single transaction.

For example, `Order` may reference `BuyerId` and `ProductId`, without needing to contain the entire customer profile and product catalog. Ordering only needs the data or snapshot necessary to enforce ordering rules.

Aggregate boundaries and referencing mechanisms are subsequent tactical design decisions based on invariants and lifecycles. Avoid letting a conceptual diagram turn into a giant object graph.

## 5. End-to-End Example: Modeling the Order Confirmation Decision

Suppose an online store wants to determine when an order can be confirmed.

### 5.1. Describing the Decision

An order is confirmed only when:

- The order line information is valid.
- The price was accepted at the time of submission.
- Inventory has been successfully reserved.
- The order's payment requirements are satisfied.
- There are no blocking rules or pending approval requests.

This is the business scope to model. The team does not start by stuffing every collectible piece of information about buyers and products into one giant class.

### 5.2. Selecting Concepts

| Concept | Role in the Decision | Belongs in the Ordering Model? |
|---|---|---|
| `Order` | Lifecycle object to be confirmed or rejected | Yes |
| `Order Line` | Line item with product, quantity, and finalized price | Yes |
| `Money` | Monetary value with amount and currency | Yes |
| `Buyer Reference` | Reference to the person placing the order | Yes, at the required level of detail |
| `Recipient Address` | Selected delivery address for the order | Yes |
| `Inventory Reservation` | Reservation result owned by Inventory | Can be represented as a reference/result; does not own all inventory |
| `Payment Authorization` | Payment result relevant to confirmation conditions | Can reference the result from the Payment Context |
| `Avatar URL` | Buyer's profile picture | Not needed for the order confirmation decision |
| `Browser Theme` | UI theme used by the customer | Not needed for the order confirmation decision |
| `Warehouse Bin Layout` | Physical bin arrangement in the warehouse | Belongs to Inventory/Warehouse, not Ordering |

Excluding a concept from the Ordering model does not mean deleting that data from the system. It may belong to another context with its own responsibilities and rules.

### 5.3. Expressing Behavior Instead of Merely Storing State

A model that only has fields like `OrderId`, `Status`, and `TotalAmount` makes it hard to explain why an order was confirmed or rejected. Behavior and conditions need to be expressed. The Java-style pseudocode below focuses on business meaning, omitting full types and initialization for readability.

~~~text
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private final Money total;
    private OrderStatus status;
    private final Address deliveryAddress;

    public void confirm(ConfirmationEvidence evidence) {
        if (status != OrderStatus.SUBMITTED) {
            throw new IllegalStateException(
                "Only submitted orders can be confirmed"
            );
        }
        if (!evidence.inventoryReserved()) {
            throw new IllegalStateException(
                "Inventory must be reserved before confirmation"
            );
        }
        if (!evidence.paymentRequirementSatisfied()) {
            throw new IllegalStateException(
                "Payment requirement is not satisfied"
            );
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

This snippet merely illustrates that the model should express business decisions and conditions. In a real system, coordination with Inventory and Payment, error handling, transactions, and aggregate boundaries must be designed separately. External systems should not be called directly from inside an entity just to make an example look complete.

### 5.4. Identifying Parts Owned by Other Contexts

Ordering needs the reservation result and the payment result, yet Inventory owns physical stock counts, warehouse locations, and reservation rules. The Payment Context owns transactions, authorization statuses, and refunds.

Ordering can receive evidence or references from those contexts, then apply its own order confirmation rules. This keeps the model focused on its own responsibilities.

### 5.5. Testing with Edge Cases

Use scenarios to test the model:

| Scenario | Question the Model Must Answer |
|---|---|
| Order has multiple lines, one line is out of stock | Is partial confirmation allowed, or is the entire order rejected? |
| Price changes after the customer submits the order | Which price is kept, and who is allowed to change it? |
| Payment result is delivered twice | How do we avoid confirming or recording payment repeatedly? |
| Address in the customer profile changes | Does a submitted order use the old address or the new address? |
| Customer buys a gift for someone else | How are `Buyer` and `Recipient` distinguished? |
| Inventory reservation expires before confirmation | Should the order be retried, wait, or be rejected? |

If the model cannot answer these questions, an important concept, rule, or distinction may be missing. If the model must hold lots of unrelated information just to answer them, its scope may be too broad.

## 6. A Practical Process for Selecting Concepts

### Step 1: Lock Down the Context and Responsibilities

Identify the Bounded Context being modeled, its business goal, the users of the model, and the responsibilities the context must own. Clearly write down what is out of scope.

### Step 2: Gather Decisions and Scenarios

List key decisions, normal cases, exceptions, and events that alter the flow. Prioritize situations with high impact on customers, finances, compliance, or operations.

### Step 3: Find Candidate Concepts

Read narratives and business records to find:

- Objects with identity and lifecycle.
- Values or characteristics that need consistent definition.
- Roles of people or organizations.
- Business-meaningful events.
- Rules and policies.
- Relationships and dependencies between concepts.

This is a candidate list, not yet a list of classes to implement.

### Step 4: Test Each Concept with Decision Questions

For each candidate, note which decision uses it, which behavior or rule needs it, and what would go wrong if it were removed. If no concrete reason can be found, leave it outside the current model or mark it for verification.

### Step 5: Clarify Meaning and Distinguish Terms

Discuss with domain experts to establish definitions, examples, counterexamples, scope, and term usage. If two different words share the same meaning in the context, consider unifying them. If one word has multiple meanings, consider using more specific names.

### Step 6: Define Attributes, Behaviors, and Invariants

Describe what can change, what must always remain true, who is authorized to perform actions, and which events are emitted. Prefer expressing rules as clearly named business behaviors.

### Step 7: Check Boundaries with Other Contexts

Determine which data is owned by other contexts, which models are exchanged via contracts, and what needs translation. Do not copy an entire upstream model just because a downstream context needs a few values.

### Step 8: Test the Model with Examples and Counterexamples

Use real scenarios, edge cases, and policy changes to see whether the model explains the decisions. When a mismatch arises, fix the concept or definition before adding new data fields.

### Step 9: Keep the Model Sufficient and Iterate

A domain model evolves through rounds of discovery and feedback. Only add detail when there is a clear business need. Record unverified assumptions and revisit them when new evidence arrives.

~~~mermaid
flowchart TD
    A["Define Bounded Context and responsibilities"] --> B["List business decisions"]
    B --> C["Gather scenarios and exceptions"]
    C --> D["Propose candidate concepts"]
    D --> E["Check whether concept supports a decision"]
    E --> F["Define language, attributes, behaviors, and rules"]
    F --> G["Verify boundaries with other contexts"]
    G --> H["Test with examples and counterexamples"]
    H --> I{"Does model explain business accurately?"}
    I -->|Not yet| D
    I -->|Yes| J["Record current model and keep learning"]
~~~

## 7. What Should Be Kept Outside the Domain Model

Certain kinds of information frequently sneak into models because they are easy to collect or already exist in the database.

### UI-Only Details

Colors, button positions, panel expand/collapse states, or image dimensions typically belong to the presentation layer. Only include them in the domain model when they carry business meaning, such as contract language selection or a customer-approved contact method.

### Technical and Infrastructure Details

Hostnames, IP addresses, retry counts, queue names, or trace IDs usually belong to technical models. They can be logged and monitored operationally without becoming domain concepts.

### Analytics Data Not Participating in Decisions

Metrics such as page views, scroll duration, or traffic sources can be very valuable for Analytics. However, if Ordering does not use them to enforce ordering rules, they do not need to live inside the Ordering model.

### Information Owned by Other Contexts

Ordering may need a payment result, but it does not need to manage the entire lifecycle of a credit card or bank account. Customer Support may need an order ID, but it does not need to own pricing rules.

### Catch-All Fields Without a Clear Purpose

Fields like `miscellaneous`, `extraData`, or free-form property bags can hide a lack of domain understanding. If the data is truly needed, define its meaning, owner, and usage rules. If its use is not yet known, record it as an assumption instead of making it central to the model.

Data excluded from the domain model can still be stored elsewhere for legal, audit, analytics, or operational requirements. Deciding not to put it in the model only limits the conceptual and rule scope of the context.

## 8. Signs a Model Is Too Broad or Too Narrow

### Signs the Model Is Too Broad

- An entity has dozens of attributes that do not serve the same decision.
- One class tries to represent the same concept across multiple Bounded Contexts.
- Changing a small rule forces multiple teams to modify unrelated parts of the model.
- The model contains many statuses or fields solely for UI display and reporting.
- Readers cannot explain a concept's primary responsibility.

When you see these signs, revisit the context's scope, distinguish roles, and separate concepts with different semantics.

### Signs the Model Is Too Narrow

- Important rules are scattered across controllers or scripts without appearing in the model.
- Decisions are implemented via duplicated conditionals in many places.
- It is impossible to explain why a state transition occurred.
- Exception cases rely on unmodeled notes or manual workarounds.
- Domain experts do not recognize their terminology in the model.

In this case, look for missing behaviors, invariants, policies, or concepts. Do not merely add data fields; what is missing may be a rule or a business meaning.

## 9. Connection to Tactical Design

Selecting concepts based on business decisions lays the groundwork for tactical design choices:

- **Entity:** when the business requires continuous identity and lifecycle.
- **Value Object:** when a value and its attributes define its meaning, usually without needing a separate identity.
- **Aggregate:** when a boundary is needed to protect invariants and coordinate consistent changes.
- **Repository:** when aggregates need to be retrieved and saved using domain language.
- **Domain Event:** when an occurrence is meaningful to the business or other contexts.
- **Domain Service:** when a business behavior is meaningful but does not naturally belong to a specific entity or value object.

Do not start by picking a design pattern and forcing the business into it. First understand the decisions, concepts, and rules. Only then select the appropriate representation.

For example, if a rule requires that total order value not exceed a credit limit, determine:

- Which context owns the credit limit?
- In what currency and at what time is the order value calculated?
- Which aggregate or domain service owns the decision to check the limit?
- Is credit reservation required, or only a check at submission time?
- Which event is emitted when the limit is approved or rejected?

Only after answering these questions can you decide aggregate boundaries, referencing strategies, and coordination mechanisms.

## 10. Common Mistakes

**Modeling the real world exhaustively.** Everything considered potentially useful gets added, making the model hard to understand and change. Return to the decisions and responsibilities of the context.

**Turning every noun into an entity.** Turning an attribute, role, or value object into an entity drags in unnecessary identity, lifecycle, and relationships. Verify whether the business genuinely needs to track it independently.

**Starting from the database schema.** Table structures reflect current storage design, not necessarily business language and rules. Discover decisions first, then design persistence.

**Using one `Customer` or `Product` model everywhere.** Sharing a name does not mean sharing responsibilities. Keep models aligned with their Bounded Context and translate across contracts when needed.

**Modeling only data while ignoring behavior.** A collection of fields and relationships cannot explain decisions. Bring rules, invariants, behaviors, and events into the model.

**Bringing UI details into the domain.** Display details frequently change with user experience and should not dictate the business model unless they carry domain meaning.

**Designing prematurely without examples.** Terminology may sound plausible yet fail on real exceptions. Validate with records and concrete scenarios.

**Treating the model as fixed once documented.** Business understanding continuously grows. Treat the model as the current outcome of ongoing learning and adjust it as new evidence emerges.

## 11. Practical Template for Selecting Concepts

You can use the following template during Event Storming, expert interviews, or modeling refinement sessions:

~~~text
BOUNDED CONTEXT
- Context name:
- Purpose and responsibilities:
- What is out of scope:

BUSINESS DECISION
- Decision to be made:
- Who is responsible:
- When the decision is made:
- Valid outcomes:

SCENARIOS
- Normal case:
- Exception case:
- Events that alter the flow:

CANDIDATE CONCEPT
- Concept name:
- Definition in context:
- Role in the decision:
- Related behaviors or rules:
- Required attributes:
- Data source / owning context:

SCOPE CHECK
- If this concept is removed, which decision can no longer be made correctly?
- Is any included information not serving a decision?
- Does any concept actually belong to another context?
- Is any term being used with multiple meanings?

ASSUMPTIONS AND ITEMS TO VERIFY
- Assumption:
- Missing evidence:
- Verifier:
- Review date:
~~~

Example entry for a concept:

| Field | Content |
|---|---|
| Context | Ordering |
| Decision | Can the order be confirmed? |
| Concept | Order |
| Definition | Purchase request submitted and managed throughout confirmation, fulfillment, or cancellation |
| Role | Holds order lines, finalized prices, buyer, delivery address, and business status |
| Behavior | Submit, Confirm, Reject, Cancel |
| Rules | Confirm only when inventory and payment conditions are satisfied |
| Excluded | Payment transaction lifecycle and physical warehouse bin locations |

## 12. Self-Check Criteria

Before moving the model into tactical design or implementation, ask yourself:

- Are the model's purpose and Bounded Context clear?
- Was the model started from concrete business decisions and scenarios?
- Does each concept have a clear definition within the context under consideration?
- Are entities, value objects, roles, events, and policies distinguished by business meaning?
- Does every attribute have a specific decision or rule that uses it?
- Do relationships accurately express responsibilities and lifecycles?
- Are key invariants and behaviors represented?
- Is data belonging to other contexts properly referenced or translated across boundaries?
- Is any UI, infrastructure, or analytics detail causing the model to lose focus?
- Does the model explain normal cases, exceptions, and policy changes?
- Do domain experts understand and validate the terms and behaviors in the model?
- Are assumptions and uncertainties recorded?

A good domain model does not try to hold every true fact about the world. It selects exactly what is needed to express the business, protect decisions, and help stakeholders collaborate using a clear language. When every concept has a reason to exist in its Bounded Context, the model becomes easier to understand, more focused, and capable of evolving alongside business knowledge.
