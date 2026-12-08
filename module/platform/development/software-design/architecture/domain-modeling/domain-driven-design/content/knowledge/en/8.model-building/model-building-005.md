# Using Diagrams, Decision Tables, and Examples to Validate Understanding

In Domain-Driven Design (DDD), the domain model is shaped through continuous conversation between domain experts and the development team. A definition that sounds clear in a meeting can still hide multiple interpretations. The phrase “confirmed order” might be understood as the customer having submitted a request, payment having been authorized, or the warehouse having reserved inventory. If the team only writes down terms without testing them against concrete situations, they risk building a syntactically consistent model that violates business rules.

Diagrams, decision tables, and examples are three tools that turn spoken understanding into representations that can be inspected, questioned, and verified. Diagrams show concepts, relationships, states, or interaction flows. Decision tables clarify the conditions and outcomes of a rule. Examples describe specific situations to see whether the model produces the outcome domain experts expect.

These tools do not replace talking with domain experts. They help everyone look at the same representation, uncover ambiguities, and align on the model before technical details obscure the business problem.

## 1. Why Validate the Model's Understanding?

A domain model is a selective expression of the business. It contains the key concepts, relationships, behaviors, rules, and boundaries that software must protect. The model is neither a complete replica of the real world nor merely a class diagram generated from source code.

Several common risks arise while building a model:

- **Ambiguous terminology:** groups use the same word with different meanings, or different words for the same concept.
- **Assumed relationships:** developers assume one customer can hold multiple accounts without the business confirming that rule.
- **Underspecified rules:** “orders qualify for free shipping” fails to specify which order value, region, delivery method, or customer group qualifies.
- **Collapsed states:** a single `CONFIRMED` state may be representing several distinct events.
- **Ignored exceptions:** the model only describes the happy path and fails to explain out-of-stock items, failed payments, or customer cancellations.
- **Technical structure overshadowing business logic:** diagrams show many classes, tables, and services without answering who decides what and why.

Validating the model means posing concrete scenarios to verify whether concepts and rules stay consistent. When two people look at the same diagram yet predict two different outcomes, that is a signal to clarify.

## 2. Choosing the Right Representation for the Question

No single diagram or table answers every question. Pick the tool based on what the team needs to verify.

| Question to Answer | Suitable Tool | What to Verify |
|---|---|---|
| Which business concepts exist and how do they relate? | Domain model diagram | Names, identities, attributes, relationships, and multiplicity |
| Which states can an object transition through? | State diagram or state transition table | Triggering events, preconditions, and next state |
| In what order do roles or contexts collaborate? | Sequence diagram or event flow | Responsibilities, ordering, and exchanged outcomes |
| How does a rule depend on multiple conditions? | Decision table | Condition combinations, outcomes, precedence, and missing cases |
| How does the model handle a concrete scenario? | Examples, Given–When–Then scenarios | Expected outcomes and exceptions |

A single topic may require several representations. For instance, a domain diagram shows that `Order` contains `OrderLine`s; a decision table clarifies when an order qualifies for free shipping; a state diagram describes when an order can be cancelled; concrete examples verify that those rules work together.

## 3. Using Diagrams to Clarify Concepts and Relationships

### 3.1. Domain Model Diagrams

A domain model diagram illustrates business concepts and the relationships among them. During discovery, simple boxes can be used instead of full UML. The goal is for domain experts to confirm what exists and how concepts relate.

Example in the Ordering bounded context:

```mermaid
classDiagram
    class Order {
        OrderId id
        OrderStatus status
        Money total
        place()
        cancel()
    }
    class OrderLine {
        Sku sku
        Quantity quantity
        Money unitPrice
    }
    class Money {
        decimal amount
        Currency currency
    }
    class CustomerId {
        UUID value
    }
    Order "1" *-- "0..*" OrderLine : contains
    Order --> CustomerId : placed by
    OrderLine --> Money : has unit price
    Order --> Money : has total
```

The `0..*` relationship allows a draft order to exist without lines yet. The rule on `PlaceOrder` may require at least one valid line before the order is recorded. That is an invariant to validate with examples, rather than relying solely on static multiplicity.

The diagram prompts several questions to confirm:

- Must an order contain at least one order line?
- Does `OrderLine` have its own identity, or does it exist only inside an order?
- Is a line's unit price captured at placement time, or always fetched at the current price from Pricing?
- By which rules is the total calculated, and does it include taxes, shipping fees, or discounts?
- Does Ordering need to store the full `Customer`, or only a customer identifier?

Do not treat arrows and multiplicities on a diagram as already-confirmed truths. They are modeling hypotheses that must be checked against the business.

### 3.2. Distinguishing Relationships from Ownership

Two concepts being related does not mean they belong in the same aggregate or bounded context. For example, `Order` referencing `CustomerId` does not mean Ordering is allowed to modify the customer's profile. Diagrams should reveal connections, while ownership must be confirmed via responsibilities and rules.

For each relationship, ask:

- What business meaning does this relationship carry?
- Can one side exist independently?
- Which side creates, modifies, or ends the lifecycle?
- Do both sides need to change within the same transaction?
- Does the relationship cross a bounded context boundary?

If a relationship only serves queries or references, using an ID or snapshot data may work better than coupling two models directly. The specific choice depends on consistency requirements and contracts between contexts.

### 3.3. State Diagrams

A state diagram helps validate an object's lifecycle and transition conditions. It is useful when the business restricts certain actions to specific moments.

For example, the order lifecycle in Ordering can be illustrated as follows:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Placed: PlaceOrder [at least one line]
    Draft --> Draft: PlaceOrder [invalid] / reject
    Placed --> Confirmed: ConfirmOrder [stock reserved and payment eligible]
    Placed --> Cancelled: CancelOrder [cancellation allowed]
    Confirmed --> Cancelled: CancelOrder [not yet handed to carrier]
    Confirmed --> Dispatched: ShipmentDispatched
    Dispatched --> [*]
    Cancelled --> [*]
```

This is an illustrative model. Real workflows may include awaiting payment, awaiting reservation, refunds, or partial deliveries. The diagram helps domain experts ask questions:

- Can an order be confirmed before a stock reservation result arrives?
- Can a confirmed order be cancelled?
- Once handed over to the shipping carrier, can a customer still request cancellation, or is a return workflow required?
- When a command is invalid, does the state stay unchanged or emit a rejection event?

If a state diagram contains too many branches, separate lifecycles may be lumped into one object, or business state may need to be separated from states owned by other contexts.

### 3.4. Sequence Diagrams and Event Flows

Sequence diagrams clarify the exchange order among actors, applications, aggregates, or bounded contexts. For example, Ordering records the order and sends a reservation request; Inventory returns the result; Payment then executes the next step according to agreed policy.

```mermaid
sequenceDiagram
    actor Customer
    participant Ordering
    participant Inventory
    participant Payment
    Customer->>Ordering: PlaceOrder
    Ordering-->>Ordering: Validate and record order
    Ordering-->>Inventory: ReserveInventory
    Inventory-->>Ordering: InventoryReserved
    Ordering-->>Payment: AuthorizePayment
    Payment-->>Ordering: PaymentAuthorized
    Ordering-->>Customer: Notify order confirmed
```

This diagram assumes Ordering orchestrates the workflow. Another system might use a Policy or a process manager for coordination. Diagrams should reflect the chosen architecture and rules while clarifying failure branches and how duplicate or late messages are handled.

## 4. Using Decision Tables to Validate Rules

A business rule often depends on multiple conditions. Describing it in one long sentence risks missing cases or misinterpreting precedence. A decision table brings conditions and outcomes together in one place for clear inspection.

### 4.1. Structure of a Decision Table

A basic decision table includes:

- **Conditions:** the business factors to evaluate.
- **Rules:** combinations of condition values.
- **Actions/Outcomes:** what happens when a rule is satisfied.
- **Don't-care values:** conditions that do not affect the outcome of a particular row.

Each row should express an understandable, testable case. A well-constructed table helps reveal duplicate rows, missing combinations, or conflicting outcomes.

### 4.2. Example: Free Shipping Conditions

Suppose a store's illustrative policy grants free standard shipping when three conditions hold simultaneously: the address is within the service area, the order total is at least 500,000 VND, and the customer selects standard delivery.

| Rule | Address in service area? | Total >= 500,000 VND? | Standard delivery selected? | Outcome |
|---|---|---|---|---|
| R1 | No | — | — | Cannot deliver to this address |
| R2 | Yes | No | — | Shipping fee applies |
| R3 | Yes | Yes | No | Shipping fee applies per selected method |
| R4 | Yes | Yes | Yes | Free standard shipping |

In the table, `—` means that condition does not affect the outcome of the row. Rows are ordered by precedence: an out-of-area address is handled first; only when the address is valid are order total and delivery method evaluated.

The table helps the team confirm details that might otherwise be missed:

- Is the order total calculated before or after discounts?
- Does the shipping fee count toward the 500,000 VND threshold?
- If an order has multiple parcels or ships from multiple warehouses, does the threshold apply to the whole order or per shipment?
- Can express delivery receive free shipping under another promotion?
- If the service area cannot be determined for an address, should the system reject it or ask for additional details?

If experts cannot answer those questions yet, mark them as undecided in the table rather than inventing assumptions inside the policy.

### 4.3. Checking Completeness and Consistency

When reviewing a decision table, verify:

1. **Completeness:** are all feasible combinations of conditions covered?
2. **Non-overlapping:** can a single case match multiple rows with different outcomes?
3. **Consistency:** do equivalent cases produce the same outcome?
4. **Precedence:** if multiple rules can be true at once, which takes priority?
5. **Missing values:** what happens when data is absent, unknown, or invalid?
6. **Exceptions:** are there special rules for specific customer tiers, regions, times, or product categories?

Not every table needs a full Cartesian product of all combinations. Don't-care markers or groupings can be used, provided the rules remain unambiguous and leave no gray areas.

### 4.4. When Should You Use a Decision Table?

Decision tables are especially effective for:

- Eligibility rules.
- Pricing, discount, fee, and tax policies.
- Approval rules by role or monetary threshold.
- Request classification across multiple attributes.
- State transition conditions and exception handling.
- Allocation or routing selection rules.

If a rule involves only a single simple condition, a short sentence or example may suffice. There is no need to build large tables for every behavior.

## 5. Using Examples to Verify the Model

An example is a concrete scenario comprising context, input data, action, and expected outcome. Examples check whether terms and rules accurately express real business behavior.

A good example is specific enough that two independent readers predict the exact same result. Rather than saying “a valid order,” specify that the order has two lines, each with positive quantity, an address in the service area, and a selected delivery method.

### 5.1. Normal, Boundary, and Exception Examples

When checking a rule, include several kinds of examples:

- **Normal examples:** common scenarios where the rule is expected to apply.
- **Boundary examples:** values sitting right on thresholds or state transition edges.
- **Exception examples:** missing, invalid, conflicting data, or failed steps.
- **Counterexamples:** scenarios closely resembling valid cases that must yield a different outcome, pinning down rule boundaries.

For the free-shipping policy, examples might include:

| Case | Service Area Address | Total Amount | Method | Expected Outcome |
|---|---|---:|---|---|
| A | Yes | 600,000 VND | Standard | Free |
| B | Yes | 500,000 VND | Standard | Free, if threshold is “at least 500,000 VND” |
| C | Yes | 499,000 VND | Standard | Fee applies |
| D | Yes | 600,000 VND | Express | Fee applies per illustrative policy |
| E | No | 600,000 VND | Standard | Cannot deliver |

Case B is particularly important because it tests “at least 500,000 VND” versus “over 500,000 VND.” A slight phrasing shift changes the result right at the threshold.

### 5.2. Writing Examples with Given–When–Then

Given–When–Then expresses a scenario in three parts:

- **Given:** initial context or state.
- **When:** action or event executed.
- **Then:** observable and verifiable outcome.

Example for placing an order:

```gherkin
Scenario: Record an order with at least one valid line
  Given the customer has a cart with one valid product line
  And a shipping address has been provided
  When the customer submits the PlaceOrder request
  Then Ordering records the order
  And emits the OrderPlaced event
```

Counterexample:

```gherkin
Scenario: Reject an order with no order lines
  Given the customer has an empty cart
  When the customer submits the PlaceOrder request
  Then Ordering rejects the request
  And does not emit the OrderPlaced event
```

These two scenarios clarify that “placing an order” is a request and `OrderPlaced` appears only when recording the order succeeds. If domain experts decide an empty order can still be created in draft status, the model must adapt and the scenarios must change accordingly.

### 5.3. Examples Uncover Model Gaps

Suppose a domain diagram shows `Order` with a `status` and a `cancel()` method. A concrete example asks: the customer requests cancellation after the goods have been handed to the carrier. If `cancel()` always moves the order to `CANCELLED`, the model misses the distinction between pre-dispatch cancellation and post-dispatch returns.

This example can lead to concrete refinements:

- Clarifying shipment handover status and timing.
- Defining preconditions allowing order cancellation.
- Separating return requests into a distinct concept or workflow if the business requires it.
- Defining responsibilities of Ordering, Fulfillment, and Payment at each step.

Thus, examples do more than test code—they actively discover and improve the domain model.

## 6. Combining Diagrams, Decision Tables, and Examples

The three tools complement one another. A practical workflow can start from concepts, refine states and rules, and finally verify with examples.

### Step 1: Identify the Business Question

Pick a behavior or rule that needs clarification—for example, “when is an order confirmed?” or “which customers qualify for free shipping?” Write a specific question so the workshop stays focused instead of drifting to unrelated topics.

### Step 2: Gather Terms and Real Scenarios

Ask experts to describe past cases, current handling, and exceptions. Record the exact words they use. If stakeholders use the same word with different meanings, keep every interpretation for analysis.

### Step 3: Draw Conceptual or State Diagrams

Represent relevant objects, relationships, or lifecycles. Use business language and avoid introducing framework or database details too early. Ask participants whether the diagram reflects the objects and rules they recognize.

### Step 4: Build a Decision Table for Multi-Condition Rules

List conditions, outcomes, and precedence. Mark don't-care values, unclear cases, and potential overlaps. Ask experts to confirm each row with a real-world situation.

### Step 5: Write Normal and Exception Examples

Choose threshold examples, failure cases, and counterexamples. Write Given–When–Then scenarios so readers can check expected outcomes. If an example cannot be clearly classified using the diagrams and table, the model is missing information.

### Step 6: Update the Model and Recheck the Language

When discrepancies appear, identify whether the issue lies in terminology, relationships, states, invariants, or policies. Update the model and examples together so documentation never describes one rule while code or tests express another.

### Step 7: Turn Scenarios into Appropriate Tests

Agreed examples can become unit tests, domain tests, acceptance tests, or contract tests depending on scope. Tests safeguard agreed decisions; when the business changes, examples and the model must be reviewed together.

```mermaid
flowchart TD
    A[Business question to clarify] --> B[Gather terms and scenarios]
    B --> C[Draw concept or state diagram]
    C --> D[Build decision table]
    D --> E[Write normal, boundary, and exception examples]
    E --> F{Do stakeholders predict the same outcome?}
    F -->|No| G[Clarify terms, rules, or boundaries]
    G --> C
    F -->|Yes| H[Update model and tests]
```

## 7. Integrated Example: Order Confirmation

Suppose Ordering is responsible for managing the order lifecycle. An order is confirmed only when it has at least one valid line, inventory has been reserved, and payment conditions are satisfied.

### 7.1. Conceptual Diagram

```mermaid
classDiagram
    class Order {
        OrderId id
        OrderStatus status
        place()
        confirm()
        cancel()
    }
    class OrderLine {
        Sku sku
        int quantity
        Money unitPrice
    }
    class Money {
        decimal amount
        Currency currency
    }
    Order "1" *-- "0..*" OrderLine
    OrderLine --> Money
```

The diagram permits a draft order with no lines yet; the invariant of `PlaceOrder` requires at least one valid line when recording the order. Unit price is stored on the order line to reflect the price at placement time; that is a decision to confirm against business and price-change policies.

### 7.2. Order Confirmation Decision Table

Suppose the illustrative rule states an order is confirmed only when it has order lines, inventory is reserved, and payment satisfies confirmation criteria.

| Rule | Has order lines? | Stock reserved? | Payment eligible? | Outcome |
|---|---|---|---|---|
| R1 | No | — | — | Reject confirmation |
| R2 | Yes | No | — | Cannot confirm yet; await reservation result |
| R3 | Yes | Yes | No | Cannot confirm yet; await payment or handle failure |
| R4 | Yes | Yes | Yes | Allow confirmation |

Here, “cannot confirm yet” is not necessarily an error. It may represent a waiting state. Clarify how long the system waits, whether retries occur, and when it transitions to failure.

### 7.3. State Transition Table

| Current State | Command | Precondition | Next State | Event |
|---|---|---|---|---|
| `DRAFT` | `PlaceOrder` | At least one valid line | `PLACED` | `OrderPlaced` |
| `PLACED` | `ConfirmOrder` | Stock reserved and payment eligible | `CONFIRMED` | `OrderConfirmed` |
| `PLACED` | `ConfirmOrder` | Missing a precondition | Unchanged, awaiting handling | Do not emit `OrderConfirmed` |
| `CONFIRMED` | `CancelOrder` | Policy allows cancellation and not yet dispatched | `CANCELLED` | `OrderCancelled` |
| `DISPATCHED` | `CancelOrder` | Already handed over for delivery | Unchanged | Reject cancel; refer to return process |

This table distinguishes current state, incoming command, guard conditions, and resulting event. If the team disagrees on whether “payment eligible” means authorized or captured, return to clarifying the term before finalizing the table.

### 7.4. Verification Examples

```gherkin
Scenario: Confirm order when all conditions are satisfied
  Given the order is in PLACED status
  And the order has at least one valid line
  And inventory is reserved for all order lines
  And payment satisfies confirmation criteria
  When Ordering receives the ConfirmOrder command
  Then the order status becomes CONFIRMED
  And the OrderConfirmed event is emitted

Scenario: Do not confirm order when inventory is not fully reserved
  Given the order is in PLACED status
  And one order line is not reserved
  And payment satisfies confirmation criteria
  When Ordering receives the ConfirmOrder command
  Then the order status remains PLACED
  And the OrderConfirmed event is not emitted

Scenario: Cannot cancel order after dispatch
  Given the order is in DISPATCHED status
  When Ordering receives the CancelOrder command
  Then the cancellation request is rejected
  And the order status remains DISPATCHED
```

These examples clarify conditions and outcomes for both success and failure paths. They also reveal that some conditions come from other contexts. Ordering receives reservation results and payment status via contracts while remaining responsible for deciding the order's own state.

## 8. Keeping Diagrams and Tables Readable and Verifiable

A useful representation must serve conversation. Several principles prevent creating attractive yet impractical artifacts:

- **One diagram, one main purpose:** do not cram conceptual models, infrastructure deployment, and operational flows into one figure if readers cannot tell them apart.
- **Name elements using the Ubiquitous Language:** terms across diagrams, tables, examples, and source code should stay consistent within the same bounded context.
- **State assumptions explicitly:** if multiplicity, ownership, or conditions are unconfirmed, mark them as hypotheses rather than presenting them as facts.
- **Avoid excessive technical detail:** only add classes, tables, endpoints, or queues when required for the question being tested.
- **Place examples next to rules:** readers should easily cross-check table rows with concrete situations.
- **Test negative cases too:** “disallowed” examples often define rule boundaries better than happy paths alone.
- **Track versions and decision sources:** when policies change, record who confirmed the change and which artifacts need updating.

## 9. Common Mistakes

- **Drawing diagrams before understanding terminology:** visuals make assumptions look solid before concepts are even agreed upon.
- **Treating a class diagram as a complete domain model:** diagrams may only reflect code structure without showing business rules.
- **Decision tables with missing cases:** listing only common paths while omitting thresholds, missing data, or exceptions.
- **Overlapping rows in a table:** a single case matches multiple rules yielding different outcomes without clear precedence.
- **Using vague words in conditions:** terms like “good customer,” “large order,” or “valid payment” must be defined by observable criteria.
- **Using only happy-path examples:** the model goes untested against invalid data, rejections, cancellations, or retries.
- **Writing examples without observable outcomes:** Given–When–Then must state concrete results, not merely restate the action.
- **Letting examples and the model drift apart:** code changes while decision tables or docs still describe old policies.
- **Confusing passing tests with business validation:** tests may pass against the code yet still violate business intent if the original examples were never confirmed by experts.
- **Creating too many duplicate representations:** multiple diagrams describing the same rule without a clear single source of updates quickly contradict one another.

## 10. Checklist for Validating Models with Representations

Before treating a model as clear enough for implementation, verify:

- [ ] Concepts and names are understood consistently by domain experts.
- [ ] Diagrams accurately show confirmed relationships and multiplicities.
- [ ] Ownership and lifecycles of key objects are clear.
- [ ] States have distinct meanings and transition conditions are documented.
- [ ] Decision tables cover important condition combinations.
- [ ] Decision rows do not contradict or overlap unintentionally.
- [ ] Boundary values, missing data, and exceptions have been examined.
- [ ] Normal examples, boundary examples, and counterexamples exist for key rules.
- [ ] Given–When–Then scenarios describe observable outcomes.
- [ ] Unverified assumptions are recorded alongside an owner.
- [ ] Diagrams, tables, examples, tests, and code share the same language within the bounded context.

## 11. Self-Check Questions

1. Why does a domain model need to be validated using multiple kinds of representations?
2. Which assumptions about concepts and relationships can a domain model diagram uncover?
3. When should you use a state diagram instead of a sequence diagram?
4. What components make up a decision table, and how does it uncover missing cases?
5. What does the `—` symbol mean in a decision table?
6. Why is it important to check both boundary examples and counterexamples?
7. How does Given–When–Then turn business understanding into verifiable scenarios?
8. If a diagram and a decision table yield different outcomes, what should the team do?
9. Why is a passing test insufficient on its own to prove the model matches the business?
10. In an ordering workflow, which diagram, decision table, and examples would you use to validate confirmation or cancellation conditions?

## Conclusion

Diagrams help everyone see concepts, relationships, states, and coordination flows. Decision tables clarify how conditions lead to outcomes. Concrete examples verify whether the model handles normal situations, boundary cases, and exceptions properly.

Start from the business question that needs clarity, choose the matching representation, verify each assumption with experts, and update the model together with agreed examples. When diagrams, decision tables, and scenarios all express the same language and rule set, the team gains a much stronger foundation for implementing, testing, and safely evolving the software.
