# Expressing Behavior with Verbs and Rules with Clear Examples

In Domain-Driven Design (DDD), Ubiquitous Language is the shared language used by domain experts and the development team within a Bounded Context. This language must express **business objects**, **actions**, and **decision rules**. A list of nouns such as `Order`, `Customer`, `Payment`, or `Product` only tells what the system talks about; verbs and examples clarify what the system does, under what conditions, and with what outcome.

For example, the phrase "process order" is too broad. It could mean checking the order, confirming the order, reserving stock, collecting payment, or shipping goods. When domain experts say "place order", "confirm payment", or "cancel order", each verb points to a distinct behavior and business moment. If the development team preserves that distinction in the model and source code, rules become easier to discuss, test, and change.

This lesson focuses on choosing precise verbs to express behavior and using concrete examples to clarify rules. This is a practical skill of Ubiquitous Language in DDD, not an exercise in picking pretty names.

## 1. Why Do Verbs Matter in a Business Model?

Nouns help identify the concepts the domain cares about. Verbs describe relationships and behaviors among those concepts.

Consider a sales system:

- `Order` is an order.
- `Customer` is a customer.
- `Payment` is a payment.
- `Product` is a product.

With only the nouns above, we do not yet know what the customer can do with an order, when an order is considered placed, who confirms payment, or what conditions allow cancellation. Let us add behaviors:

- Customer **creates** an order.
- Customer **submits** an order to place it.
- System **confirms** the order after verifying conditions.
- Payment gateway **authorizes** the payment.
- Warehouse staff **reserves** stock for an accepted order.
- Customer **requests cancellation** of an order.
- System **refunds** money when return policy is met.

These verbs cannot be swapped arbitrarily. "Authorize payment" might only confirm that the amount can be collected; "capture payment" is the operation that transfers money according to the payment provider contract. "Request cancellation" is also not necessarily synonymous with "cancelled": the system may need to check whether the order has already shipped.

Precise verbs help the team spot business differences that a data-only model often hides. They also suggest where behavior belongs: which behaviors belong on an Aggregate, which belong in an application workflow, and which are the responsibility of an external system.

## 2. Choosing Verbs That Reflect True Business Meaning

### 2.1. Use Words Domain Experts Actually Use

Start by listening to how experts describe their work. When a staff member says "close the deal", "hold stock", "reconcile", or "record a refund", do not rush to replace it with a generic technical word. Ask them when that action starts, when it ends, who performs it, and what conditions must hold true.

For instance, a store might use the phrase "confirm order" to mean two different things:

- Staff checks the address and confirms the order can be accepted.
- System confirms the order after the payment gateway succeeds in authorization.

If the two actions differ in actor, conditions, and outcomes, find separate phrasing for each. If they truly are the same behavior, the team can agree on one term.

Ubiquitous Language does not require every context to use the same word for every concept. It requires clear and consistent wording **inside a Bounded Context**. For example, `Customer` in Sales may differ from the `Customer` profile in Support. When communicating across boundaries, clarify how meanings translate.

### 2.2. Prefer Specific Verbs Over Broad Verbs

Verbs like `process`, `handle`, `manage`, `execute`, or `update` are usually too broad on their own. They do not say what happens to the business object.

| Ambiguous Phrasing | Clearer Behavior Phrasing | What Needs Clarification |
|---|---|---|
| `processOrder` | `placeOrder`, `confirmOrder`, `cancelOrder` | Is the order being placed, confirmed, or cancelled? |
| `updatePayment` | `authorizePayment`, `capturePayment`, `refundPayment` | Is money being authorized, captured, or refunded? |
| `handleReservation` | `reserveStock`, `releaseReservation`, `expireReservation` | Is stock being held, released, or expired? |
| `updateAccount` | `suspendAccount`, `reactivateAccount`, `changeBillingAddress` | Which status or data is changing? |
| `processReturn` | `requestReturn`, `approveReturn`, `receiveReturnedItem` | Is the customer requesting, business approving, or warehouse receiving? |

A long verb is not always needed. What matters is that the name distinguishes behaviors with different rules. If `updateStatus` is actually a business behavior, consider naming it after the meaning of the state transition, such as `approveApplication` or `rejectApplication`.

### 2.3. Distinguish Actions, Requests, and Outcomes

In business, someone can request an action yet the system may not accept it. Therefore, distinguish:

- **Request:** an actor proposes something, e.g., `RequestCancellation`.
- **Command:** asks the system to attempt performing a behavior, e.g., `CancelOrder`; a command can still be rejected.
- **Outcome Event:** a fact that has happened, e.g., `OrderCancelled`.

These three forms represent three different points in time. A cancellation request may be rejected because the order has already shipped. If everything is named `CancelOrder`, readers struggle to know whether the system is receiving a request or has finished cancelling.

Flow example:

```mermaid
flowchart TD
    A["Customer requests order cancellation"] --> B["Check cancellation policy"]
    B --> C{"Order still eligible?"}
    C -->|Yes| D["Cancel order"]
    D --> E["OrderCancelled"]
    C -->|No| F["Reject request"]
    F --> G["CancellationRejected"]
```

Event names usually express something that has happened using past tense or an equivalent phrase: `OrderPlaced`, `PaymentAuthorized`, `ReservationExpired`. Command names usually express intent or request: `PlaceOrder`, `AuthorizePayment`, `ExpireReservation`. A command can fail; an event is only emitted when the corresponding occurrence has actually happened.

### 2.4. Do Not Confuse Behavior with State

State answers the question "what condition is the object currently in?". Behavior answers "what transition can the object perform?".

For example:

| State | Transition Behavior | Outcome |
|---|---|---|
| Draft | `place()` | Placed |
| Placed | `confirm()` | Confirmed |
| Placed | `cancel()` | Cancelled |
| Shipped | `deliver()` | Delivered |

Do not create a `setStatus(DELIVERED)` method allowing any caller to change status arbitrarily if the business requires delivery only after a shipment has left the warehouse. The `deliver()` method can check conditions and record delivery details before transitioning state.

Naming after behavior keeps rules close to where state changes. It also helps readers understand why that state transition is allowed.

## 3. Expressing Rules with Clear Structure

A business rule needs to state conditions and outcomes. The sentence "only valid orders can be placed" sounds clear yet leaves many questions open: what does valid mean, when is it checked, are there exceptions, and who is responsible for confirming?

A helpful way to phrase a rule is by structuring it as:

**When** an event or action occurs, **if** conditions are satisfied, **then** the system produces the outcome; **otherwise** the system rejects or follows a defined exception branch.

For example:

> When a customer submits an order placement request, if the order has at least one order line, every line has quantity greater than 0, and the shipping address is valid, the system transitions the order from Draft to Placed. If order lines are missing or the address is invalid, the system keeps the order in Draft and returns the corresponding reason.

This sentence clarifies:

- The actor and triggering action.
- Conditions that must be checked.
- Before and after states.
- Behavior when conditions are not met.

Not every rule needs all these components. However, if a rule affects money, access permissions, state, or legal obligations, avoid vague descriptions like "the system handles it appropriately".

### 3.1. Separate Conditions, Decisions, and Consequences

A rule typically has three parts:

1. **Condition:** what data or state must be true?
2. **Decision:** does the system accept, reject, or select a policy?
3. **Consequence:** what state, monetary amount, or notification changes?

Example of a free-shipping policy:

- Condition: total goods value after discounts reaches the threshold of 500,000 VND.
- Decision: the order qualifies for free shipping.
- Consequence: the order's shipping fee equals 0 VND.

Follow-up questions should be asked: does the total value include tax? Are service fees counted? For orders with promo codes, is it calculated before or after discount? Does the rule apply per delivery zone or nationwide? These questions turn a seemingly simple policy sentence into a description ready to implement and test.

### 3.2. Use Concrete Examples to Uncover Ambiguity

Examples help experts and developers look at the same situation instead of interpreting an abstract sentence in different ways.

Suppose an ordering policy states:

- An order must have at least one product.
- The quantity of each product must be greater than 0.
- An order can only be placed when the shipping address is confirmed.

We can illustrate:

| Scenario | Number of Lines | Quantity | Address Confirmed? | Expected Outcome |
|---|---:|---:|---|---|
| A | 1 | 1 | Yes | Allow placement |
| B | 0 | — | Yes | Reject: order has no products |
| C | 1 | 0 | Yes | Reject: invalid quantity |
| D | 2 | 1 and 3 | No | Reject: shipping address unconfirmed |
| E | 2 | 1 and 3 | Yes | Allow placement |

Examples A and E show an order can contain one or more lines. B, C, and D help identify each rejection reason. If an expert disagrees with the outcome in a row, that signals a rule needs clarification before writing code.

Examples are not just for illustrating after a rule already exists. They are also a rule-discovery tool: present an edge case, ask the expert what the system should do, and update the description until both sides agree.

## 4. Turning Examples into Verifiable Scenarios

A popular way to communicate is the Given–When–Then structure:

- **Given:** initial context and state.
- **When:** action or event occurs.
- **Then:** observable outcome.

Example:

```gherkin
Feature: Place order

  Scenario: Place order with valid products and address
    Given the order is in Draft state
    And the order has at least one product line
    And every product line has quantity greater than 0
    And the shipping address is confirmed
    When the customer submits an order placement request
    Then the order transitions to Placed state

  Scenario: Do not place order without products
    Given the order is in Draft state
    And the order has no product lines
    When the customer submits an order placement request
    Then the order remains in Draft state
    And the system returns the reason "Order has no products"
```

This scenario records a business agreement. The development team can use it as acceptance criteria or turn it into automated tests. When a rule changes, domain experts and developers can review the scenario together to define the new behavior.

Do not turn every conversation into a lengthy suite of scenarios. Prioritize examples for important rules, edge cases, rejection branches, and points where the two sides once understood things differently.

### 4.1. Decision Tables for Multiple Conditions

When a decision depends on multiple conditions, a decision table helps uncover undescribed combinations.

For example, an order gets free shipping if the customer belongs to a membership program or the order subtotal meets a threshold, provided the delivery zone is within the supported area:

| Is Member? | Subtotal >= 500,000 VND? | Supported Zone? | Free Shipping? |
|---|---|---|---|
| Yes | No | Yes | Yes |
| Yes | Yes | Yes | Yes |
| No | Yes | Yes | Yes |
| No | No | Yes | No |
| Yes | No | No | No |
| Yes | Yes | No | No |
| No | Yes | No | No |
| No | No | No | No |

This table shows that the zone condition is mandatory, while membership status and subtotal threshold are two alternative ways to qualify. If the actual rule differs, fix the table with experts before turning it into code.

With decision tables, explicitly mark "don't care" or "not applicable" values if any exist; avoid leaving blank cells that force readers to guess. Also verify that rows cover all possible combinations and do not produce conflicting outcomes for the same input.

### 4.2. Distinguish Business Rules from Implementation Details

A business rule should describe what the business wants to guarantee. For example:

> A delivered order cannot be cancelled through the standard order cancellation workflow.

This is a business rule. How state is stored in a `status` column, how it is checked in Java, or returning an HTTP 409 error are implementation decisions. These details can change while the business meaning remains intact.

When writing examples, use the domain's language first. Only include technical details when they are necessary to explain contracts between components or behaviors observed by system users.

## 5. Bringing Verbs and Rules into Source Code

Source code is a place where Ubiquitous Language lives. Class, method, command, and event names should reflect the terms agreed upon with domain experts.

Example of an Aggregate Root:

```java
public class Order {
    private OrderStatus status;
    private final List<OrderLine> lines = new ArrayList<>();

    public void place() {
        ensureDraft();
        ensureHasLines();
        ensureValidQuantities();

        status = OrderStatus.PLACED;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be placed"
            );
        }
    }

    private void ensureHasLines() {
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }
    }

    private void ensureValidQuantities() {
        boolean hasInvalidQuantity = lines.stream()
            .anyMatch(line -> line.quantity() <= 0);

        if (hasInvalidQuantity) {
            throw new IllegalStateException(
                "Every order line must have a positive quantity"
            );
        }
    }
}
```

The snippet merely illustrates expression: the `place()` method states the business behavior, while check helpers express the conditions required for the behavior to be permitted. In a real system, error representation, quantity data types, and Domain Event recording should follow the domain's conventions.

Compare with writing:

```java
public void process() {
    status = OrderStatus.PLACED;
}
```

The name `process()` does not state the purpose, and assigning state directly bypasses conditions. Readers must inspect callers or trace documentation to find out the real behavior. When the method is named `place()`, meaning is clearer and the Aggregate can enforce rules right at the point of change.

### 5.1. Naming Commands, Queries, and Events

A useful convention is naming according to the message's role:

| Type | Meaning | Examples |
|---|---|---|
| Command | Request to perform an action | `PlaceOrder`, `CancelOrder`, `ReserveStock` |
| Query | Request to read information | `GetOrderDetails`, `FindAvailableStock` |
| Domain Event | Record of something that happened in the domain | `OrderPlaced`, `OrderCancelled`, `StockReserved` |

A Command should express specific intent. A Query should specify the data being sought. A Domain Event should describe a fact that has occurred, typically containing enough data for consumers to understand the event in their context.

Do not name an event after a command that has not yet been carried out. `CancelOrderRequested` can be an event that a cancellation request was received; `OrderCancelled` should only appear after the order is actually cancelled. This distinction is especially crucial when multiple Bounded Contexts exchange information via Integration Events.

### 5.2. Keep Language Consistent Across Layers

A behavior can travel across an API, application service, domain model, and persistence. Names do not have to be identical in every layer, but the meaning must be preserved.

For example:

- The API receives request `POST /orders/{id}/cancellation`.
- The Application Service coordinates `RequestOrderCancellation`.
- The Aggregate validates and executes `cancel(reason)`.
- The Domain records `OrderCancelled`.
- The Integration layer translates the internal event into a message published for other contexts.

Endpoint names are technical communication contracts; behavior names in the domain should reflect business language. If the API accepts a request yet the domain rejects it, the response must clearly indicate that cancellation did not occur.

## 6. Collaborating with Domain Experts to Discover Behaviors and Examples

To build Ubiquitous Language, the development team should not merely send a list of class names for experts to approve. Discuss through concrete scenarios.

A behavior discovery session can run as follows:

1. **Pick a real workflow.** For example, customer places an order, staff approves a refund, or warehouse reserves products.
2. **Ask experts to recount a recent case.** Record the exact verbs they use and the sequence of steps.
3. **Ask about conditions and exceptions.** What makes the action accepted? When is it rejected? Who is authorized to perform it?
4. **Present edge cases.** What if an order has multiple products and one is out of stock? What if the customer requests cancellation after goods have left the warehouse?
5. **Agree on terms.** Distinguish verbs currently used interchangeably and record definitions within the context scope.
6. **Turn agreements into scenarios.** Use Given–When–Then or decision tables for rules requiring verification.
7. **Cross-check with source code.** Verify whether method names, states, and events express what was agreed.

For example, in a discussion about refunds, an expert says: "When the returned order arrives at the warehouse and staff passes inspection, we approve the refund." The development team should ask:

- Does "approve refund" cause money to be transferred immediately?
- Who has authority to approve?
- If the payment gateway fails, what is the business state?
- Is the full amount refunded or is shipping deducted?
- What if only part of the products are accepted?

After discussion, the team may agree on separate behaviors: `ApproveRefund`, `SubmitRefund`, and event `RefundCompleted`. Final naming must rely on terms the business actually uses and the distinctions the workflow requires.

## 7. Signs That the Language Has Problems

**One verb used for multiple different behaviors.** If `process()` can place an order, confirm payment, or ship goods, the name is hiding multiple responsibilities. Split behaviors by their outcomes and rules.

**Teams use different words for the same behavior.** Sales calls it "confirm", operations calls it "approve", and code calls it `approve`. Check whether they truly are one concept or different steps. If the same behavior, unify the term in the context; if different, keep them separate and describe their relationship.

**One word has different meanings without boundaries.** "Customer" can mean the buyer, invoice recipient, or delivery recipient. If those roles have distinct rules, use specific names like `Buyer`, `BillToParty`, and `Recipient` in the appropriate model.

**Rules described only with vague adjectives.** Phrases like "valid order", "good customer", "fast delivery", or "reasonable refund" cannot be tested yet. Ask what measurable conditions or business decisions constitute that concept.

**Method names only describe data operations.** `setStatus`, `updateFlag`, or `saveData` can omit business meaning. If an operation represents a decision, name it after that decision and guard conditions inside the model.

**Examples exclude rejection cases.** Having only happy-path examples misses critical rules. Add edge cases, missing data, invalid states, and repeated actions.

**Wording in docs, tests, and code diverges.** When docs say "place order", tests say "confirm order", and code calls `submit()`, readers do not know if they mean the same thing. Synchronize terms or explicitly explain the different steps.

## 8. Checklist for Reviewing a Behavior Before Putting It into the Model

For each important behavior, review using the following list:

- Is the verb a word domain experts actually use in this context?
- Does the name distinguish the behavior from closely related behaviors?
- Have we identified who or which component triggers the behavior?
- Are the initial state and resulting state known?
- Are acceptance conditions expressed concretely?
- When conditions are not met, are the outcome and rejection reason clear?
- Are there examples for both normal cases and edge cases?
- Are Command, Query, and Event distinguished by their proper roles?
- Are names across documentation, test scenarios, and source code consistent?
- Do the terms stay properly inside Bounded Context boundaries?

If a question cannot be answered yet, continue discussing with experts before locking down the model. You do not need to clarify every detail of the entire system at once; prioritize behaviors currently being built and rules capable of causing major business discrepancies.

## 9. Conclusion

Verbs clarify which business behavior the software is performing. Concrete examples clarify under what conditions that behavior is allowed and what the outcome must be. When domain experts and the development team agree on both, Ubiquitous Language becomes a design tool: it guides naming in the model, rule placement, test scenarios, and contracts between components.

Start from how experts recount real work, choose verbs expressing exact decisions, and use success and failure examples to verify understanding. Whenever a word remains ambiguous, find a scenario that exposes the difference and re-align the language within the Bounded Context.
