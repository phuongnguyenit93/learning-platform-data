# Distinguishing Events, Action Requests, Actors, and Reactive Policies

EventStorming is a visual workshop technique that helps domain experts and development teams explore how a business domain operates together. Participants record what has happened, the requested actions, the roles initiating actions, and the rules causing the system to react. When these elements are confused, the diagram easily degrades into a list of technical operations, failing to clearly show the ongoing business behavior and why an action is performed.

Four elements must be distinguished: **Domain Event**, **Command**, **Actor**, and **Policy**. A Domain Event expresses a fact that has happened; a Command expresses a request to perform an action; an Actor is the person or system initiating the request; a Policy expresses the rule that reacts when an event appears. They relate to one another in a causal chain, yet they cannot substitute for one another.

This lesson explains how to identify each element by its semantics, how to name them, and how to connect them into an EventStorming flow that can be verified against business scenarios.

## 1. The Basic Picture of an EventStorming Flow

Let us start with a familiar example: a customer places an order. The customer performs the action of submitting an order request. The system receives and records the order. After the order is recorded, a business rule requests the warehouse to reserve stock. When the warehouse successfully reserves stock, the system may request payment.

This flow contains multiple kinds of information:

- "Customer" answers who initiates the request.
- "Place order" is a request for the system to perform an action.
- "Order has been created" is the fact confirming order creation occurred.
- "When the order is created, request warehouse to reserve stock" is a rule reacting to the event.

These types of information are commonly represented with differently colored sticky notes on an EventStorming board. A common convention is:

| Element | Common Color | Diagnostic Question |
|---|---|---|
| Domain Event | Orange | What happened? |
| Command | Blue | What is the system being asked to do? |
| Actor | Yellow | Who or which system initiates the request? |
| Policy | Lilac / Light Purple | Which rule reacts when the event occurs? |

Colors are a common visual convention in EventStorming; teams can adjust color usage to suit their workshop, provided everyone understands and applies it consistently. What matters is the meaning of the information, not the color of the sticky note.

## 2. Domain Event: A Fact That Has Happened

A Domain Event is an occurrence meaningful to the business that expresses what happened in the domain. Events are usually named in the past tense or as a completed occurrence, such as `OrderPlaced`, `PaymentAuthorized`, `InventoryReserved`, or `ShipmentDispatched`.

A good event helps the reader understand:

- What happened?
- Which business object is involved?
- Which business scope or bounded context does the event belong to?
- When did the event happen, and what information is needed to understand it?

An event is neither an intent nor a request. When the user clicks the "Place Order" button, only an order request exists at that moment. Only when the system has accepted and recorded the order according to its rules can it emit `OrderPlaced`. If the request is invalid, `OrderPlaced` must not be emitted as if the order had been created successfully.

### 2.1. Naming Events

Prefer names expressing a specific fact, usually in the past tense:

- `OrderPlaced` — the order has been placed and recorded.
- `OrderAccepted` — the order passed checks and was accepted under Ordering's rules.
- `PaymentAuthorized` — the transaction has been authorized.
- `InventoryReserved` — the stock quantity has been reserved.
- `ShipmentDispatched` — the shipment has been handed over for delivery.

Avoid names that do not state what happened, such as `OrderProcess`, `PaymentAction`, `UpdateStatus`, or `HandleRequest`. If more context is needed, use a more specific event name rather than cramming multiple meanings into a generic event.

### 2.2. Events Are Facts, Not Commands

Compare two statements:

- `ReserveInventory`: reserve stock for this order.
- `InventoryReserved`: stock for this order has been successfully reserved.

The first statement is a request to be processed; the second is an outcome that has occurred. Emitting `InventoryReserved` before inventory is actually reserved corrupts semantics and can cause other parts of the system to act on a nonexistent fact.

An event is generally treated as a recorded historical fact and its meaning should not be altered after publication. If an adjustment is needed, the system can emit a new event describing a correction or cancellation under domain rules, rather than rewriting history as if the old event never happened.

### 2.3. Not Every Technical Log Is a Domain Event

Information such as "HTTP request received", "method started", "SQL query completed", or "cache miss" is typically technical logging or telemetry. It may be useful for operations, yet does not necessarily carry business meaning.

A Domain Event needs to express a change or fact that domain experts care about. For example, `InvoiceIssued` has business meaning; `InvoiceControllerPostCalled` typically describes only an implementation detail.

## 3. Command: Requesting the System to Perform an Action

A Command is a request for an action to be performed. A Command expresses the sender's intent at the moment of sending, without asserting that the action succeeded. Commands are usually named with imperative or base-form verbs, for example `PlaceOrder`, `ReserveInventory`, `AuthorizePayment`, `CancelOrder`.

A Command typically has:

- The name of the action to perform.
- The object or scope toward which the action is directed.
- The data needed to validate and execute the request.
- Sender context or information for authorization checks if needed.

### 3.1. A Command Can Be Accepted or Rejected

For example, the `PlaceOrder` command may be sent yet rejected because the cart is empty, an item is no longer for sale, or required information is missing. The command is still a valid expression of a request; the processing result determines which event is emitted.

A command can result in:

- No business event if the request is rejected and the rejection does not need to be stored as a domain fact.
- One event if the action produces one meaningful business outcome.
- Multiple events if one action produces multiple meaningful facts.
- An error response or rejection result so the sender knows why the request was not carried out.

Do not assume every command always produces exactly one event. The relationship between commands and events depends on business rules.

### 3.2. Naming Commands

A command name should state the requested action clearly:

- `PlaceOrder` — request to create an order.
- `ChangeDeliveryAddress` — request to change the delivery address.
- `ReserveInventory` — request to reserve stock.
- `AuthorizePayment` — request to authorize payment.
- `CancelOrder` — request to cancel an order.

Avoid using an event name as a command. `OrderPlaced` states the order was placed; `PlaceOrder` requests placing an order. Also avoid overly generic names like `ProcessOrder` when a specific business action can be named.

### 3.3. Commands Do Not Have to Come from Humans

A command can originate from a user interface, an external system, a scheduled job, or a Policy reacting to an event. Therefore, seeing a command does not imply a user directly clicked a button.

For example, after `OrderPlaced`, a Policy can generate `ReserveInventory`. This command is generated automatically per business rules, even though no user requested stock reservation at that moment.

## 4. Actor: Who or What Initiates the Request?

An Actor is the role or agent that initiates a command. An Actor can be a human, a business role, an external system, or an automated agent. Actors answer who has a goal and initiates an action in the modeled scenario.

Examples:

- `Customer` — a customer requesting to place or cancel an order.
- `SalesRepresentative` — a salesperson creating an order on behalf of a customer.
- `WarehouseOperator` — a warehouse worker confirming a stock-handling step.
- `PaymentGateway` — a payment gateway sending authorization results or integration requests to the system.
- `Scheduler` — a time-based actor triggering a scheduled task.

### 4.1. An Actor Is a Role in a Context

One person can hold multiple roles. The same employee can be `SalesRepresentative` when creating an order for a customer and `SupportAgent` when handling a support request. The model should show the role relevant to the action, rather than writing an individual's name or using a generic `User` actor everywhere.

An Actor does not necessarily correspond to a table or a class in the domain model. An Actor can be a process role, an external integration system, or a source initiating an action. Whether identity and permissions need to be modeled as entities is a separate decision.

### 4.2. The Actor and the Command Executor Are Not Always the Same

The Actor initiates the intent; the system executes the command. For example, a customer sends `PlaceOrder`, while the command is handled by Ordering. Then, a Policy can produce `ReserveInventory`, which is handled by Inventory.

On the diagram, place the actor next to the command they initiate. There is no need to attach an actor to every event or every internal step if doing so does not help understand the business flow.

### 4.3. Actors and External Systems

An external system can be an actor when it initiates a request to the current context. For example, a payment gateway sends an authorization result notification; an adapter receives it and translates it into a `RecordAuthorizationResult` command for Payment to handle. Once Payment verifies the result and updates its model, it can emit `PaymentAuthorized`.

Distinguishing an external actor from an external event is important. The "payment gateway" is the source sending information; "payment authorized" is the fact the system must verify and record according to its own rules.

## 5. Policy: The Rule Reacting to an Event

A Policy is a rule describing what needs to happen when an event appears. In EventStorming, a Policy is often expressed as "When [event] occurs, if [condition], send [command]". Policies show the links between parts of a process without assuming an actor directly triggers every action.

Example:

> When `OrderPlaced` occurs, if the order requires stock reservation, send the `ReserveInventory` command.

Here, the Policy is the reactive rule; `ReserveInventory` is the command generated under that rule. The two are related yet distinct: the Policy explains why the action is requested, while the Command states what action is requested.

### 5.1. Expressing a Policy

An easy-to-understand Policy typically specifies:

1. Which event triggers the rule?
2. Are there conditions or exceptions to check?
3. Which command is sent when the condition is met?
4. What happens if the condition is not met?

Examples:

- When `InventoryReserved` occurs, if the order requires payment before confirmation, send `AuthorizePayment`.
- When `PaymentAuthorized` occurs, send `ConfirmOrder` to Ordering.
- When `OrderCancelled` occurs before goods are dispatched, request releasing the reserved quantities.
- When `ShipmentDispatched` occurs, send shipping details to the customer.

These statements are illustrative policies. Real policies must be verified with domain experts, especially in failure or exception cases.

### 5.2. A Policy Is Neither an Event Nor a Command

The following three statements express three different types of information:

| Statement | Type | Reason |
|---|---|---|
| Order has been placed | Domain Event | A fact that has happened |
| Reserve stock for this order | Command | An action being requested |
| When an order is placed, request stock reservation | Policy | A rule linking an event to a command |

A Policy does not have to be a `Policy` class in source code. At implementation time, it might live in an application service, process manager, workflow engine, event handler, or another coordinating component. EventStorming focuses on clarifying business rules before deciding on code structure.

### 5.3. Policies and Multi-Step Processes

A simple Policy may generate a single command. A longer process may involve multiple Policies, events, and commands, while maintaining progress state across multiple steps. In that case, the team may need to model a process manager or saga in the technical design.

Do not stuff an entire process into one giant Policy. Split by clearly expressible business reactions, and highlight points requiring decisions, waiting for results, or handling failures.

## 6. Distinguishing the Four Elements Using Questions and Grammar

When facing a sticky note, try testing it against one of four questions:

- **Event:** What happened? Can it be told as a fact in the past?
- **Command:** What is the system being asked to do? Can it be phrased with an imperative verb?
- **Actor:** Who or which system initiates that request? Can a specific role be identified?
- **Policy:** Which rule makes an event lead to the next command? Can it be phrased with a "when... then..." structure?

Example with "Warehouse reserves stock for the order after the order is recorded":

- `OrderPlaced` is the event.
- `ReserveInventory` is the command.
- `Customer` may be the actor who initiated `PlaceOrder` earlier.
- The Policy is "When `OrderPlaced` occurs, send `ReserveInventory`".

Grammar helps with quick identification, though it does not replace understanding the business. A noun phrase could be an object name, an event, or data; check whether it expresses a fact that occurred or just a concept. A verb can likewise describe a completed action or an unexecuted request; determine the timing and status of the action.

## 7. End-to-End Example: Ordering, Stock Reservation, and Payment

Suppose a customer places an order with two line items. Ordering validates the details and records the order. Then the system asks Inventory to reserve the needed quantities. If reservation succeeds, Payment authorizes the payment. Once payment is confirmed, Ordering transitions the order to confirmed.

### 7.1. Identifying the First Actor and Command

The Actor is `Customer`. The Command is `PlaceOrder`. The command carries the customer ID, line items, shipping address, and data needed for Ordering to validate the request.

If an employee creates an order on behalf of a customer, the actor may be `SalesRepresentative`. The same `PlaceOrder` command can be initiated by different actors, while Ordering's processing rules remain consistent within the context.

### 7.2. Identifying the Event After Command Handling

If the request is valid and the order is recorded, Ordering emits `OrderPlaced`. This event represents the fact that the order was created. If the order is rejected, the system can return a rejection result; if the rejection carries business significance needing storage or notification, a specific event such as `OrderPlacementRejected` can be emitted according to the agreed model.

### 7.3. Identifying Reactive Policies

When `OrderPlaced` appears, a Policy checks rules and sends `ReserveInventory`. Inventory processes the command. If stock is sufficient and reservation succeeds, Inventory emits `InventoryReserved`. If insufficient, it can emit `InventoryReservationRejected` or another outcome event reflecting the domain language.

When `InventoryReserved` appears, a Policy sends `AuthorizePayment`. Payment processes the command and can emit `PaymentAuthorized` if the provider approves. When `PaymentAuthorized` appears, a Policy sends `ConfirmOrder` to Ordering. Ordering checks the current state and emits `OrderConfirmed` if confirmation is valid.

### 7.4. Flow Diagram

```mermaid
flowchart LR
    A[Actor: Customer] --> B[Command: PlaceOrder]
    B --> C[Event: OrderPlaced]
    C --> D[Policy: When order is placed, request stock reservation]
    D --> E[Command: ReserveInventory]
    E --> F[Event: InventoryReserved]
    F --> G[Policy: When stock is reserved, request authorization]
    G --> H[Command: AuthorizePayment]
    H --> I[Event: PaymentAuthorized]
    I --> J[Policy: When payment is authorized, confirm order]
    J --> K[Command: ConfirmOrder]
    K --> L[Event: OrderConfirmed]
```

The diagram above is an illustrative chain to distinguish the four element types. Real systems might process payment before reserving stock, allow confirming an order before payment, or use a different flow. What must be preserved is that every command, event, and policy accurately reflects the rules of the domain.

### 7.5. Adding Exception Branches

EventStorming is valuable when it clarifies both the happy path and exception cases. With this example, discuss:

- If `PlaceOrder` is rejected, what result does the customer receive, and is there any business event to record?
- If `ReserveInventory` fails, what state does the order move to? Do we try another warehouse or wait for replenishment?
- If stock reservation succeeds yet `AuthorizePayment` fails, when is stock released?
- If payment succeeds yet the response is delivered repeatedly, how do Payment and Ordering avoid confirming twice?
- If the customer cancels the order while waiting for reservation or payment, what command is sent and which context has decision authority?

These questions help the team discover missing Policies, commands with unclear ownership, or events conflating multiple outcomes.

## 8. Illustrating the Elements in Java

EventStorming is a business discovery activity and does not require writing code during the workshop. However, once language is agreed upon, commands and events can be represented with distinct data types to keep meaning clear in source code.

```java
import java.util.List;
import java.util.UUID;

record OrderId(UUID value) {}
record CustomerId(UUID value) {}
record OrderLineRequest(String sku, int quantity) {}

// Command: request to place an order.
record PlaceOrder(
    CustomerId customerId,
    List<OrderLineRequest> lines
) {}

// Event: order has been recorded.
record OrderPlaced(
    OrderId orderId,
    CustomerId customerId
) {}

// Command generated by a Policy after OrderPlaced.
record ReserveInventory(OrderId orderId) {}

// Event emitted by Inventory after successfully reserving stock.
record InventoryReserved(OrderId orderId) {}
```

In this example, `PlaceOrder` and `ReserveInventory` are requests; `OrderPlaced` and `InventoryReserved` are facts. `Customer` is the actor initiating `PlaceOrder`; the Policy "when an order is placed, request stock reservation" explains why `ReserveInventory` is generated.

The code snippet only illustrates naming and categorization. In a real application, data validation, authorization checks, idempotency handling, durable event storage if needed, schema versioning, and reliable delivery mechanisms must be added. These technical details do not change the semantics of the four elements in the model.

## 9. Easily Confused Cases and How to Handle Them

### 9.1. Is "User Clicks Confirm Button" a Command or an Event?

If describing the request sent to the system, it is a command, such as `ConfirmOrder`. If wanting to record that the user clicked a button as a UI interaction, that may be telemetry or a technical interaction event. It is not automatically a Domain Event. A Domain Event appears only when a meaningful business fact has occurred, such as `OrderConfirmed`.

### 9.2. Is "Order Confirmed" an Event or a State?

`OrderConfirmed` is the event expressing that confirmation occurred. `CONFIRMED` is a current state value of the order. Events can be stored in history; state is typically the current result derived from or maintained by changes. The two concepts are related yet not identical.

### 9.3. Is "When an Order Is Created, Send Email" an Event or a Policy?

`OrderPlaced` is the event. "When `OrderPlaced` occurs, send a confirmation email" is a Policy. `SendOrderConfirmationEmail` may be a command sent to the notification component. That the email was sent successfully can be represented as an outcome or separate event if the business needs to track that fact.

### 9.4. Is "Automated System" an Actor or a Policy?

"Automated system" is usually too generic to help understand cause. If a rule reacts to an event and issues a command, model that rule as a Policy. If a scheduled process proactively initiates a command, `Scheduler` or a specifically named actor may be appropriate. Do not use Actor as a stand-in for every automated mechanism.

### 9.5. Is an Event from an External System a Domain Event?

An external notification may be an event in the sending system's language, yet the current context must verify, translate, and record it according to its own model. For example, a provider's `authorization.succeeded` webhook can be translated by an adapter into a `RecordAuthorizationResult` command for Payment to handle; Payment handles it and emits `PaymentAuthorized`. This maintains a boundary between external data and facts verified by the internal model.

### 9.6. Can One Event Trigger Multiple Policies?

Yes. `OrderPlaced` can trigger a Policy to request stock reservation, a Policy to record analytics, and a Policy to send a notification. These reactions should be separated by goal and responsibility. They are not necessarily the same action or inside the same bounded context.

## 10. Running the Workshop to Distinguish Elements Correctly

When starting an EventStorming session, agree with participants that the goal is business discovery and using sticky notes to express meaning, not making final technical architecture decisions yet.

One approach:

1. **Start with events:** invite participants to list what happened in the process in chronological order. Use past-tense names and avoid writing incomplete actions as events.
2. **Add commands:** for each event, ask what action was requested to make that event happen. Write commands in verb form and distinguish requests from outcomes.
3. **Identify actors:** ask who initiates each command — customer, employee, external system, or scheduled process.
4. **Find policies:** ask why the next command is sent after an event. Write a "when... then..." rule and add conditions and exceptions.
5. **Check failure branches:** examine whether the command can be rejected, what outcome event appears, and which Policy handles what follows.
6. **Read back the causal chain:** start from an actor or external event, walk through commands, events, and policies; verify participants share the same understanding.
7. **Record unclear points:** if a policy is not agreed upon, mark a question and who needs to confirm it rather than filling in an assumed rule.

In Big Picture EventStorming, the team usually starts with events across the whole domain to see flow and hotspots. When zooming into a process, commands, actors, policies, external systems, and further details are added to explain how events occur. Do not force every workshop into a rigid order; choose the level of detail based on the goal.

## 11. Common Mistakes

- **Writing commands in the past tense:** `OrderPlaced` gets used as a request, leaving readers unsure whether the order was created or merely requested.
- **Writing events in the imperative:** `ReserveInventory` gets written as a fact, even though the warehouse has not reserved stock yet.
- **Treating every user action as a Domain Event:** UI interactions are not necessarily business events.
- **Using generic Actors:** `User` or `System` appears everywhere without indicating which role actually initiates the request.
- **Skipping Policies:** the next command appears without anyone explaining why it was sent.
- **Merging Policy into Command:** "when order is placed, reserve stock" is written on a single sticky note, erasing the distinction between rule and action.
- **Assuming every command produces exactly one event:** in reality, a command can be rejected, produce multiple events, or produce no business event at all.
- **Treating events as technical logs:** the diagram gets buried in framework operations and implementation details, obscuring business facts.
- **Modeling only the happy path:** failure, cancellation, timeout, and retry branches often contain the most important rules.
- **Assuming a Policy is always a separate class:** EventStorming describes rules; implementation can vary depending on architecture.

## 12. Checklist for Reviewing an EventStorming Board

Before ending the workshop, verify:

- [ ] Events describe facts that have happened and have specific, understandable names.
- [ ] Commands describe action requests and are named with verbs.
- [ ] Actors clearly indicate the role or system initiating each command.
- [ ] Policies explain why an event leads to the next command.
- [ ] Business events are distinguished from logs and UI interactions.
- [ ] Cases where commands are rejected or cannot execute are represented.
- [ ] Policy conditions and exceptions are clarified.
- [ ] Contexts responsible for handling commands and emitting events are identified.
- [ ] Causal chains can be explained in business language.
- [ ] Points without consensus are recorded for follow-up confirmation.

## 13. Self-Check Questions

1. How does a Domain Event differ from a Command in timing and meaning?
2. Why is `ReserveInventory` a Command while `InventoryReserved` is an Event?
3. Can a command be rejected? When that happens, must a Domain Event necessarily be emitted?
4. What does an Actor represent? Why can one person play multiple roles?
5. How does a Policy differ from a Command in the statement "when an order is placed, request stock reservation"?
6. Why can a command be generated by a Policy without a user directly initiating it?
7. How do you distinguish a Domain Event from a technical log and current state?
8. When one event triggers multiple Policies, what should be done to keep the diagram readable?
9. How should responses from an external payment system be modeled?
10. In the ordering flow, which events, commands, and policies would you add when stock reservation or payment fails?

## Conclusion

In EventStorming, a Domain Event describes what happened, a Command describes the requested action, an Actor indicates who or which system initiates the request, and a Policy explains the rule that reacts to an event by generating a command. Correctly distinguishing these four elements helps the team see causal chains and business responsibilities more clearly.

When modeling, test each sticky note with questions about fact, intent, actor, and rule. Then read through the whole flow with domain experts, including failure cases. A good EventStorming board helps everyone understand the same process and provides a reliable foundation for subsequent design decisions.
