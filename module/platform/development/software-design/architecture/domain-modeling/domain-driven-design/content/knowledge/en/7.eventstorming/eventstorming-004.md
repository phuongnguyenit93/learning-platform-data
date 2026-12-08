# Building a Timeline and Discovering Branches or Exceptions

EventStorming is a collaborative technique that helps domain experts and development teams discover how a process actually unfolds. Instead of starting with screens, database tables, or API lists, the team records business events that have happened and arranges them in chronological order. Once the main flow is clear, the team systematically asks questions about conditions, decisions, failures, waiting periods, and cases that deviate from the normal flow to discover branches and exceptions.

A good timeline does not only describe the happy path. It also shows what can cause the process to branch, who has decision-making authority, what state changes, and how the system needs to react. This information helps the team understand the business more deeply, uncover missing rules, and identify suitable model boundaries.

## 1. Why Build a Timeline?

Describing a business process in a prose paragraph often hides order and causality. For example, the sentence "a customer places an order, the system checks inventory and processes payment, then ships the goods" does not tell us:

- Is the order created before or after checking inventory?
- Is stock reserved before or after payment is authorized?
- What happens if a price quote expires while the customer is placing the order?
- If payment succeeds yet stock reservation fails, how does the system handle it?
- Who is allowed to cancel an order after the goods have been packed?
- When the payment provider responds slowly, does the system wait, retry, or query the result?

A timeline exposes these questions. Each event is placed at the point in time when it actually occurs. From there, the team can see preceding and succeeding steps, transition conditions, and the consequences of an unusual branch.

EventStorming is not intended to draw an idealized process for presentation. The goal is to explore together how the business operates, including unresolved points, rare exceptions, and situations requiring operator intervention.

## 2. Common Elements on the Map

In Big Picture or Process Modeling EventStorming, teams typically use multi-colored sticky notes. Color conventions can vary depending on how the workshop is run; what matters is agreeing on meanings before starting. A common convention is:

| Element | Common Color | How to Write |
| --- | --- | --- |
| Domain Event | Orange | Business occurrence that has happened, usually past tense: `OrderSubmitted` |
| Command | Blue | Request to perform an action: `SubmitOrder` |
| Actor / Role | Yellow | Person or role initiating an action: `Customer`, `SalesAgent` |
| Aggregate / Entity | Pink | Object responsible for handling behavior or protecting rules: `Order` |
| Policy / Process | Lilac / Light Purple | Rule reacting to an event and emitting the next action |
| Read Model / View | Green | Information read or displayed: `OrderSummary` |
| External System | May use gray | External system: `PaymentProvider`, `WarehouseSystem` |
| Hot Spot | Red or prominent color | Question, conflict, risk, or unclear point needing discussion |

Do not confuse commands with events. `SubmitOrder` is a request to submit an order; `OrderSubmitted` is an event recording that the order has been submitted. A command can be rejected or fail. An event expresses what has happened and is meaningful in the business domain.

A policy typically takes the form "when event A occurs and condition B is true, the system requests action C". For example: when `PaymentDeclined` occurs, if the order is still holding stock, request releasing the stock reservation. Policies help link events to subsequent actions, especially when the process crosses multiple components.

## 3. Preparing Before Arranging the Timeline

Before the workshop, the facilitator needs to define a sufficiently concrete scope. "All commercial operations" is too broad for one working session. "From when the customer submits an order until the order is confirmed or rejected" is an easier scope to explore.

Invite people with diverse knowledge of the process, such as:

- Domain experts or process owners.
- Frontline staff who execute work and handle exceptional cases.
- Product or business analysis representatives.
- Developers, architects, and integration leads.
- Representatives of external systems if they can participate.

The facilitator prepares a sufficiently large space, sticky notes, and an opening prompt. Participants can be asked to walk through a concrete recent transaction, including both successful and problematic cases. A real example often helps the team uncover details omitted from documented processes.

Before mapping, agree on:

1. The start and end points of the process.
2. The unit of business work being tracked, e.g., an order.
3. Color conventions and how to write event, command, actor, and policy names.
4. The time axis: from left to right in chronological order.
5. How to mark unanswered questions so assumptions are not turned into facts.

## 4. Starting from Domain Events

A common practice is to ask participants to write the domain events they know, one event per sticky note. Use past-tense phrasing, such as:

- `OrderSubmitted` — the order has been submitted.
- `QuoteValidated` — the quote has been verified as still valid.
- `InventoryReserved` — stock has been reserved for the order.
- `PaymentAuthorized` — the payment has been authorized.
- `OrderConfirmed` — the order has been confirmed.
- `ShipmentDispatched` — the shipment has been dispatched.

At the outset, do not debate every technical detail. Let participants record what they believe happened. Then the whole group reads each sticky note, clarifies its meaning, and merges duplicates. If two people use the same name while describing two different outcomes, keep that question as a hot spot for discussion.

Do not write screen names or UI actions as domain events. "User clicks Confirm button" is a UI action; the domain event might be `OrderConfirmed` if the order was actually confirmed. Similarly, "API returns HTTP 200" is a technical outcome, not automatically a business event.

## 5. Arranging Events into a Timeline

Once an initial set of events exists, the team arranges them from left to right in the order they happen in a normal case. This is the **happy path** — the common path leading to the desired outcome.

For the ordering process, the main flow might be:

```mermaid
flowchart LR
    A["OrderSubmitted"] --> B["QuoteValidated"]
    B --> C["InventoryReserved"]
    C --> D["PaymentAuthorized"]
    D --> E["OrderConfirmed"]
    E --> F["ShipmentCreated"]
    F --> G["ShipmentDispatched"]
```

This is an illustrative sequence; a real process may authorize payment, reserve stock, or create a shipment in a different order. The team must verify the order with people who understand the business and related systems.

When placing an event on the map, ask:

- Which events does this event occur before or after?
- What causes it to happen?
- Can it happen multiple times?
- Can it arrive later than expected?
- Is there any event that must precede it?
- Who or which system knows this event has happened?

If the order is unclear, do not pick one option arbitrarily just to make the diagram look continuous. Mark a hot spot, record the hypotheses, and find who can confirm. There are processes where two independent events can happen in parallel; not everything should be forced into a linear sequence.

## 6. Adding Commands, Actors, and Policies

Once the main event sequence is relatively clear, the team adds the elements that explain cause and performer.

Example:

- Actor `Customer` sends command `SubmitOrder`.
- Aggregate `Order` validates data and emits `OrderSubmitted`.
- Policy reacts to `OrderSubmitted`, requesting quote validation.
- Pricing Context handles command `ValidateQuote` and emits `QuoteValidated` or a business-meaningful rejection outcome.
- Subsequent policies request stock reservation and payment in the agreed order.

A segment can be represented as follows:

```mermaid
flowchart LR
    Customer["Actor: Customer"] --> C1["Command: SubmitOrder"]
    C1 --> O1["Event: OrderSubmitted"]
    O1 --> P1["Policy: validate quote"]
    P1 --> C2["Command: ValidateQuote"]
    C2 --> E2["Event: QuoteValidated"]
```

Not every event is created by a direct user command. An event can trigger a policy, a timer, or an external system. For example, when the stock reservation period expires, a scheduler detects the due time and requests releasing the reservation. This needs to appear on the map if it affects the process.

## 7. Discovering Branches by Asking Questions Systematically

Once the happy path is clear, do not merely ask "Are there any other cases?". Too broad a question makes it easy for the team to miss rare branches with major consequences. Walk through each transition point and check the following categories of situations:

### 7.1. Unmet Business Conditions

At each step, ask what happens if a condition does not hold:

- What if the quote has expired or does not apply to this customer?
- What if the customer exceeds their credit limit?
- What if available quantity is insufficient?
- What if the payment method is not accepted?
- What if the order was cancelled yet an old confirmation request arrives late?

Outcomes may include rejection, requesting additional information, routing to an approval process, creating a backorder, or choosing an alternative. Document the condition and the business event reflecting the outcome.

### 7.2. Multi-Branch Decisions

A policy can branch into multiple outcomes depending on conditions. For example, if an item has sufficient stock, reserve it; if insufficient yet backordering is allowed, create a backorder; if backordering is disallowed, reject the order line.

```mermaid
flowchart TD
    A["OrderSubmitted"] --> B["Check fulfillment availability"]
    B --> C{"Sufficient stock?"}
    C -->|"Yes"| D["InventoryReserved"]
    C -->|"No, backorder allowed"| E["BackorderCreated"]
    C -->|"Backorder not allowed"| F["OrderLineRejected"]
```

Determine whether the branch applies at the order level or the line-item level. If an order has five lines and only one line is short of stock, the system might reject the whole order, accept partially, or create a backorder for that line. This is an important business decision and should not be left for the technical team to guess.

### 7.3. External System Failures

Distinguish business failures from technical failures. A declined payment is a business outcome from the payment provider; a dropped connection is a technical failure; retrying a request due to a timeout does not necessarily mean the payment failed.

Ask:

- Did the system receive a response from outside?
- If there is no response, how do we know whether the operation was executed?
- Can we retry? Will retrying cause double charging?
- Do we need to query status using a transaction ID or idempotency key?
- When do we transition to a manual-handling pending state?

On the map, business events such as `PaymentDeclined`, `PaymentAuthorizationTimedOut`, or `PaymentStatusReconciled` can be recorded. Do not turn every network error or internal exception into a domain event. Only record an event when it expresses something meaningful to the business or process lifecycle.

### 7.4. Timeouts and Time-Triggered Events

Many branches appear only as time passes:

- The quote expires before the customer submits the order.
- The reservation expires while the order remains unpaid.
- The provider fails to respond within the allotted window.
- An order waits too long for approval.
- Goods are packed yet have not been handed over to the carrier.

Place timers or time milestones on the timeline. Specify when the timer starts, the duration, time zone if relevant, and timer cancellation conditions. For example, when `InventoryReserved` occurs, the system starts a reservation countdown; if `OrderConfirmed` has not occurred before expiration, a policy requests releasing the reservation.

### 7.5. Cancellations, Reversals, and Compensation

An action that already occurred may require a compensating action. If payment was authorized yet the order cannot be confirmed, the system may need to request voiding the authorization. If money was already captured, a refund may be required. These two actions carry different rules and consequences.

Do not delete old events or pretend they never happened. Record new events reflecting the compensation, such as `PaymentAuthorizationVoided`, `PaymentRefunded`, or `InventoryReservationReleased`. History shows both the original action and how the system handled its aftermath.

## 8. Extended Example: Branches in the Ordering Process

Suppose the happy path is: the customer submits the order, the quote is valid, stock is reserved, payment is authorized, and the order is confirmed. As the workshop goes deeper, the team discovers several branches:

| Point on Timeline | Condition or Incident | Possible Outcomes | Questions to Confirm |
| --- | --- | --- | --- |
| Quote validation | Quote expired | `QuoteExpired`, order rejected, or new quote requested | Is updating the quote within the same order allowed? |
| Stock reservation | Insufficient quantity | `InventoryReservationRejected`, backorder, or line rejection | Is partial delivery allowed? |
| Payment authorization | Provider declines | `PaymentDeclined`, release stock, or allow trying another method | How long is the reservation held for the customer to retry? |
| Payment authorization | Timeout, unknown result | Pending lookup or reconciliation | How do we avoid sending duplicate payment requests? |
| Order confirmation | Customer requests cancel concurrently with confirmation | One operation wins under consistency rules | Which state is the point of no cancellation? |
| After confirmation | Warehouse can only fulfill partially | Split shipment, backorder, or item substitution | Who decides the substitution option? |

An overview diagram can show the main branches:

```mermaid
flowchart TD
    A["OrderSubmitted"] --> B{"Quote still valid?"}
    B -->|"No"| X["OrderRejected: quote expired"]
    B -->|"Yes"| C{"Can reserve stock?"}
    C -->|"No"| Y["Backorder or reject order line"]
    C -->|"Yes"| D["InventoryReserved"]
    D --> E{"How does payment respond?"}
    E -->|"Authorized"| F["PaymentAuthorized"]
    F --> G["OrderConfirmed"]
    E -->|"Declined"| H["PaymentDeclined"]
    H --> I["InventoryReservationReleased"]
    E -->|"Timeout"| J["PaymentAuthorizationTimedOut"]
    J --> K["Query status / reconcile"]
    K -->|"Authorized"| F
    K -->|"Not authorized"| L["Retry or request another method"]
```

This diagram does not depict every implementation detail. It helps the team see branches needing clarification: indeterminate payment outcomes, when stock is released, and how the process resumes after retrying. Once sufficient information is gathered, the team can add actors, commands, policies, aggregates, and participating contexts.

## 9. Identifying Concurrent Branches and Out-of-Order Events

Not every event arrives in the order designers expect. Distributed systems can receive duplicate messages, delayed messages, or responses in varying order. The workshop should ask about these scenarios when the process depends on multiple systems.

For example, `PaymentAuthorized` might arrive after the customer has already requested cancelling the order. The team needs to agree on:

- Is the order still allowed to be confirmed?
- If the order is already cancelled, must the authorization be voided or refunded?
- Does the system decide based on state version, timestamps, or a priority rule?
- If the same event is delivered twice, is handling idempotent?
- If two commands modify the aggregate simultaneously, how do we prevent both from passing validation checks?

Hot spots can be used to mark decisions needed regarding concurrency, idempotency, and event ordering. Not every technical detail has to be solved in the first workshop, but where the business requires correctness and the consequences of delayed or duplicate events must be recorded.

## 10. Writing Branches and Exceptions So They Are Verifiable

A branch is useful only when others understand its trigger condition and outcome. Avoid vague labels like "error", "special case", or "reprocess". Describe concretely:

| Information to Record | Example |
| --- | --- |
| Branching point | After `InventoryReserved` |
| Condition | Payment provider does not respond within 30 seconds |
| Recorded event | `PaymentAuthorizationTimedOut` |
| Next action | Query transaction status using idempotency key |
| Possible outcomes | Authorized, declined, or still unknown |
| Ownership | Payment policy coordinates; Payment context owns transaction state |
| Open question | After how long does it move to manual handling? |

When a branch has not been verified, mark it as a hypothesis or hot spot. Record who to ask and what evidence to gather. Do not turn one member's assumption into an official rule simply because it was written on the board.

## 11. Common Mistakes When Building a Timeline

**Starting from screens or APIs.** This focuses the team on UI interactions and technical structures, whereas the goal is to understand business events and rules. Start with what happened.

**Drawing only the happy path.** A smooth-looking diagram can hide most of the complexity. Spend time asking about rejections, missing data, timeouts, cancellations, reversals, and partial cases.

**Merging commands and events.** `ConfirmOrder` is a request; `OrderConfirmed` is an outcome that happened. Merging the two leaves readers unsure whether the operation succeeded or was only requested.

**Treating every technical error as a domain event.** Exceptions, HTTP statuses, or connection errors should appear on the map only when they affect the business process. Describe the business meaning of the outcome instead of copying technical messages.

**Forcing everything into a linear sequence.** Some actions happen in parallel or depend on multiple outcomes. Represent branches and join points instead of inventing artificial ordering.

**Omitting branch conditions.** "If error, retry" is not enough. You need to know which errors are retried, how many times, the backoff interval, stopping conditions, and consequences when retries are exhausted.

**Trying to resolve every hot spot during the workshop.** Some questions require data, experts, or inspecting external systems. Record the owner and next verification step so the workshop keeps moving.

## 12. Facilitating an Effective Workshop

A session can follow this sequence:

1. **Introduce scope and conventions:** define the process, start/end points, and sticky note color meanings.
2. **Write events individually:** let participants write domain events according to their own understanding before aligning.
3. **Assemble the main flow:** place events in chronological order and walk through a concrete case.
4. **Add causes and performers:** add commands, actors, aggregates, policies, and external systems.
5. **Walk through each point to find branches:** ask about unmet conditions, rejections, timeouts, cancellations, retries, partial handling, and late events.
6. **Mark unclear points:** record hot spots, hypotheses, people who need to confirm, and data to find.
7. **Read back the whole story:** narrate the happy path and branches aloud, checking whether participants share the same understanding of the process.
8. **Lock in next steps:** identify questions to resolve, owners, and artifacts to update.

The facilitator should encourage people directly executing the business work to recount times when the process "did not go by the book". Cases handled via spreadsheets, phone calls, emails, or manual workarounds often reveal rules not yet supported by the system.

## 13. From the Timeline to Models and Design

After EventStorming, the team can use the outcomes to continue exploring the domain model:

- Events relating to the same lifecycle can suggest aggregates or consistency boundaries.
- Rules determining branches can become domain policies or domain model behaviors.
- Distinct groups of events and terminology can suggest bounded contexts.
- Events consumed by other contexts can become integration contracts or published domain events.
- Unclear hot spots can become research questions, experiments, or business requirements needing confirmation.

However, do not mechanically deduce that every event is an aggregate, every policy is a service, or every cluster of sticky notes is a bounded context. The map is a discovery tool. Models and architecture must be validated against rules, responsibilities, and real changes.

## 14. Checklist for Reviewing the Timeline

Before ending the workshop, check:

- Are the scope and endpoints of the process clear?
- Does the happy path have domain events in the right business order?
- Have commands, events, actors, and policies been distinguished?
- Does every branch have specific trigger conditions and outcomes?
- Have rejections, timeouts, external failures, retries, and compensation been considered?
- Have duplicate, late, or out-of-order events been considered where asynchronous integration exists?
- Have parallel actions and partial-handling cases been recorded?
- Do hot spots have an owner and a next verification method?
- Can team members narrate the same story from the map?

## 15. Key Principles to Remember

Building a timeline with domain events helps the team see the business process in its real order. Once the happy path is clear, walk through every transition point and uncover branches caused by business conditions, external system failures, waiting periods, cancellations, compensation, partial handling, or out-of-order events.

A valuable EventStorming is a map the team can use to retell what happened, explain why a branch is taken, and point out questions still unresolved. Clearly record what is known, what is assumed, and what needs verification; from there, turn shared understanding into verifiable models and designs.
