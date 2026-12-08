# Domain Events: Expressing What Has Happened in Past-Tense Language

When analyzing a business process, development teams often hear statements like "the customer places an order", "the system collects payment", "the warehouse reserves stock", or "the order has been delivered". These statements may describe a requested action, work in progress, or an outcome that has already occurred. Without a clear distinction, the domain model easily mixes intent with fact, making names and processing flows confusing.

In Domain-Driven Design (DDD), a **Domain Event** expresses something meaningful to the domain that has already happened. Because an event records an occurrence in the past, event names are typically phrased in the past tense: `OrderPlaced`, `PaymentAuthorized`, `StockReserved`, `ShipmentDelivered`. Reading the name, participants understand that an outcome has been recorded, rather than a pending request waiting to be executed.

In EventStorming, domain events are typically written on orange sticky notes and arranged along a timeline. They help domain experts and the development team see what happened, what decisions led to each event, and which parts of the process need further exploration.

After this lesson, you will be able to:

- Explain what a domain event is and why it is usually named in the past tense.
- Distinguish events from commands, state, actions, and technical notifications.
- Write clear event names anchored in the domain language.
- Identify the minimum content needed in an event and when the event should be emitted.
- Use events to read and analyze a timeline in EventStorming.

## 1. What Is a Domain Event?

A domain event is an occurrence that has happened in the domain and is meaningful to one or more stakeholders. It can change how the business understands an object, trigger a subsequent process, or provide information for another department to make a decision.

Examples in a sales system:

- `OrderPlaced`: the customer placed an order and the system recorded it according to sales rules.
- `OrderAccepted`: the purchase request has been accepted.
- `PaymentAuthorized`: the payment has been authorized by the provider or payment process.
- `StockReserved`: stock quantity has been reserved for a specific purpose.
- `ShipmentDispatched`: the shipment has been handed over for transportation.
- `ShipmentDelivered`: delivery has been successfully confirmed according to accepted evidence.

These events are not merely log lines. They describe meaningful milestones in business operations. For example, `PaymentAuthorized` may allow the process to continue, yet does not necessarily mean funds have been captured or settled. `ShipmentDispatched` is not synonymous with `ShipmentDelivered`. Using specific names preserves the exact business distinction.

An event typically has three characteristics:

1. **It has happened:** the event describes an occurrence regarded as having taken place, not a request to perform something in the future.
2. **It is meaningful in the domain:** domain experts can explain why the occurrence matters and which processes or decisions it affects.
3. **It has a time and context:** it is possible to determine when the event occurred, which object or transaction it belongs to, and within which business scope.

Not every technical change is a Domain Event. A record written to a table, an evicted cache entry, or a completed HTTP request may matter operationally, but should only become a domain event if it expresses an occurrence with business meaning.

## 2. Why Are Event Names in the Past Tense?

An event name in the past tense indicates that the occurrence is complete or confirmed. This naming convention helps readers separate outcome from intent.

Compare:

| Name | What does it express? | Is it an event that has happened? |
|---|---|---|
| `PlaceOrder` | A request to place an order | No, this is usually a command |
| `OrderPlaced` | The order has been placed and recorded | Yes |
| `AuthorizePayment` | A request to authorize payment | No, this is usually a command |
| `PaymentAuthorized` | The payment has been authorized | Yes |
| `ReserveStock` | A request to reserve stock | No, this is usually a command |
| `StockReserved` | The stock has been reserved | Yes |
| `DeliverShipment` | A request to deliver a shipment | No, this may be a command or requested action |
| `ShipmentDelivered` | The shipment has been delivered | Yes |

When an event name begins with an imperative verb such as `CreateOrder`, `SendInvoice`, or `CancelSubscription`, readers usually interpret it as a request. To describe an outcome, use `OrderCreated`, `InvoiceSent`, or `SubscriptionCancelled` once those occurrences have actually happened.

The past tense also helps tell the story of a process. A sequence can be read as follows:

```text
OrderPlaced
  -> PaymentAuthorized
  -> StockReserved
  -> ShipmentDispatched
  -> ShipmentDelivered
```

This sequence describes the milestones that occurred along a journey. If a step fails, the timeline might include `PaymentAuthorizationFailed` or `StockReservationRejected`. A failure event is still an event because the attempt or rejection decision actually occurred.

## 3. Distinguishing Event, Command, State, and Action

This is one of the most important distinctions when conducting EventStorming and designing a domain model.

### Command: Requesting Something to Happen

A Command expresses an intent or request for a behavior. It is usually named with an imperative verb, such as:

- `PlaceOrder`
- `AuthorizePayment`
- `ReserveStock`
- `CancelSubscription`

A Command can be accepted or rejected. Sending a command does not prove the behavior completed.

For example, a customer sends `PlaceOrder`. The system may accept it and emit `OrderPlaced`, or reject it because the cart is invalid. If the command is rejected, there is no corresponding `OrderPlaced`.

### Event: Announcing What Has Happened

An Event records an outcome or occurrence in the domain:

- `OrderPlaced`
- `PaymentAuthorized`
- `StockReserved`
- `SubscriptionCancelled`

An Event does not instruct consumers to perform a specific action. Consumers may react to the event, but the event itself describes a recorded fact.

### State: Current Condition of an Object

State describes what condition an object is in at a given point in time. For example, an Order can be in `PendingPayment`, `Confirmed`, `Cancelled`, or `Fulfilled`.

State is often the result of one or more events, yet state and event are not the same concept:

| Event | Possible State After Handling |
|---|---|
| `OrderPlaced` | `PendingPayment` |
| `PaymentAuthorized` | `ReadyForReservation` or `Confirmed`, depending on policy |
| `OrderCancelled` | `Cancelled` |
| `ShipmentDelivered` | `Delivered` or `FulfillmentCompleted` |

A state can persist over a duration; an event is a milestone occurring at a point in time. `Cancelled` is a state. `OrderCancelled` is the event recording that the order was cancelled.

### Action: Act Performed

Action is a general term for an actor or system doing something. An action can lead to a command, and the command can produce an event. Not every action constitutes a domain event.

Example:

```text
Customer clicks the "Place Order" button
       |
       v
Command: PlaceOrder
       |
       v
Sales checks policy
       |
       +---- rejected: OrderPlaced is not emitted
       |
       +---- accepted
                 |
                 v
Event: OrderPlaced
```

The diagram shows that clicking a button, issuing a command, and emitting an event are three different things. The UI button label can change without changing the meaning of the event.

## 4. An Event Must Clearly State What Happened

Good event names help readers visualize the occurrence without opening source code to guess. Prefer specific verbs and specific business objects.

| Overly Generic or Ambiguous Name | More Specific Name | Reason |
|---|---|---|
| `OrderUpdated` | `ShippingAddressChanged` | Pinpoints which business part changed |
| `PaymentProcessed` | `PaymentAuthorized` or `PaymentCaptured` | Distinguishes authorization from fund capture |
| `StatusChanged` | `SubscriptionSuspended` | States the exact status and object |
| `RequestCompleted` | `RefundIssued` | States the actual business outcome |
| `DataSaved` | `CustomerEmailChanged` | Avoids describing technical persistence |
| `TaskFinished` | `ShipmentDelivered` | Uses domain language instead of generic job status |

Names do not always need to be long. A name just needs to be specific enough within its context. If `Order` is already well understood inside the Bounded Context, `OrderPlaced` may suffice. In another context, a fuller name may be needed to prevent ambiguity.

### Avoid "Processed" When the Outcome Is Unknown

Words like `Processed`, `Completed`, `Handled`, or `Succeeded` often hide the real question: what exactly happened?

For instance, `PaymentProcessed` does not tell you whether:

- the request was sent to the provider,
- the payment was authorized,
- the funds were captured,
- the transaction was settled,
- or a worker merely finished processing a message.

Ask domain experts which milestone they need to distinguish, then pick a name that reflects that exact milestone. If an event only describes that a consumer processed a message successfully, that may be operational or technical information, not a domain event.

## 5. Naming Events in the Ubiquitous Language

Event names should originate from how domain experts describe occurrences. The development team may suggest wording, but must verify whether the name matches the business meaning.

Practical guidelines:

**Use the past tense.** `InvoiceIssued`, `CustomerRegistered`, `ContractSigned` show the occurrence has happened.

**Specify the object or subject.** `AddressChanged` may be enough inside a customer-management context; `CustomerAddressChanged` is clearer when the system has multiple address types.

**Choose business-meaningful verbs.** `Approved`, `Rejected`, `Captured`, `Dispatched`, `Delivered` are usually clearer than `Updated` or `Processed`.

**Do not put technology names into domain events.** Avoid names like `KafkaMessagePublished`, `DatabaseRowInserted`, or `HttpRequestSucceeded` when describing a business occurrence.

**Keep one term for one meaning within the same context.** If the team uses `OrderAccepted`, do not call the same occurrence `OrderApproved` elsewhere unless the two concepts carry different meanings.

**Do not assert more than is true.** If the provider only confirms authorization, do not name the event `PaymentCompleted` or `PaymentSettled`.

### Useful Verb Groups

| Meaning | Example Event Names |
|---|---|
| Creation or recording | `OrderPlaced`, `CustomerRegistered`, `InvoiceIssued` |
| Approval or rejection | `OrderAccepted`, `LoanApplicationRejected` |
| Information change | `ShippingAddressChanged`, `CreditLimitAdjusted` |
| Collection or refund | `PaymentCaptured`, `RefundIssued` |
| Resource reservation or release | `StockReserved`, `ReservationReleased` |
| Handover or completion | `ShipmentDispatched`, `ShipmentDelivered` |
| Suspension or termination | `SubscriptionSuspended`, `ContractTerminated` |

These examples are only suggestions. Official names must follow the language and rules of the specific domain.

## 6. Events Must Be Tied to Emission Time and Conditions

An event should only be emitted when what it describes has actually occurred according to domain rules. Determining emission timing is critical because events can trigger other processes.

For example, a system has payment milestones:

1. Customer submits a payment request.
2. Provider confirms funds can be collected later (*authorization*).
3. Business requests capturing the funds.
4. Provider confirms capture succeeded.
5. Transaction is reconciled or settled per financial procedures.

Do not emit `PaymentCaptured` at step 2 just because authorization succeeded. If Fulfillment relies on `PaymentCaptured` to begin shipping, the wrong event name will lead to wrong decisions.

Explicitly document event emission conditions:

| Event | Example Emission Condition |
|---|---|
| `OrderPlaced` | Sales has accepted the purchase request and recorded the Order |
| `PaymentAuthorized` | Authorization result has been confirmed per Payment rules |
| `PaymentCaptured` | Capture has been confirmed successful |
| `StockReserved` | Inventory has successfully reserved the requested quantity |
| `ShipmentDispatched` | Shipment has been handed over to the carrier |
| `ShipmentDelivered` | Valid proof of delivery exists per policy |

If there is not yet sufficient basis to confirm an occurrence happened, use a pending state or an event reflecting the known fact. For instance, `PaymentAuthorizationRequested` can be an integration event recording that a request was sent, but must be distinguished from `PaymentAuthorized`.

## 7. Contents of a Domain Event

An event usually has a name, necessary business data, and information identifying the event's context. Not every event needs the exact same structure, though starting with the following fields works well:

| Element | Meaning | Example |
|---|---|---|
| Event name | What happened | `OrderPlaced` |
| Event ID | Unique identifier of the event | `evt-1042` |
| Aggregate/entity ID | Related object | `orderId = ORD-1042` |
| Occurred at | Timestamp when the event occurred | `2026-11-18T09:30:00Z` |
| Business data | Data needed to understand or handle the event | line items, quantities, currency, locked prices |
| Correlation/causation reference | Link to prior flow or cause | `correlationId`, `causationId` |
| Schema version (if needed) | Event contract version | `1` |

Illustrative payload example:

```json
{
  "eventId": "evt-1042",
  "eventType": "OrderPlaced",
  "occurredAt": "2026-11-18T09:30:00Z",
  "orderId": "ORD-1042",
  "customerId": "CUS-72",
  "currency": "VND",
  "totalAmount": 850000,
  "lines": [
    { "sku": "BOOK-01", "quantity": 2, "unitPrice": 300000 },
    { "sku": "BAG-03", "quantity": 1, "unitPrice": 250000 }
  ],
  "schemaVersion": 1
}
```

This payload is an example to explain structure, not a mandatory schema. Include only the data consumers need to react to or understand the event. Avoid sending the entire aggregate, unnecessary sensitive data, or fields reflecting purely implementation details.

### An Event Is a Recorded Fact

Semantically, an event that has occurred should not be edited to turn it into a different occurrence. If the shipping address changes after placing an order, record `ShippingAddressChanged` rather than editing the `OrderPlaced` event to pretend the order was originally placed with the new address.

This does not mean a system can never correct event data due to operational errors or legal requirements. Any corrective operations must be managed separately, leave an audit trail, and preserve the history of recorded facts.

## 8. Domain Event vs. Integration Event

These two concepts are related but not identical.

**Domain Event** expresses an occurrence meaningful inside the domain model. It serves the logic and language of the Bounded Context that produces it.

**Integration Event** is a message published across boundaries so other contexts or systems can react. An Integration Event needs a stable contract, curated data, and version compatibility rules.

A Domain Event can be translated into an Integration Event, though not every Domain Event needs to be published externally.

For example, in the Sales Context:

```text
Internal Domain Event:
  OrderAccepted

Published Integration Event:
  SalesOrderAccepted
  - orderId
  - acceptedAt
  - lines (sku, quantity)
  - deliveryAddressSnapshot
```

The published name and payload may differ from the internal event because the purpose and audience differ. Sales may need many internal events to manage its model, while Fulfillment only needs the minimum data required to create a fulfillment request.

| Criterion | Domain Event | Integration Event |
|---|---|---|
| Scope | Inside a domain model/context | Across context or system boundaries |
| Purpose | Express occurrences inside the domain | Coordinate and share published information |
| Consumers | Relevant domain/application logic | Consumers in other contexts or systems |
| Contract | Coupled to the internal model | Requires compatibility management and versioning |
| Data | Shaped for domain model needs | Shaped for integration needs, avoiding leaking internal details |

## 9. Domain Events Do Not Equal Event Sourcing

Domain Events are often used in event-driven architectures, yet having events does not mean the system uses *Event Sourcing*.

In conventional storage, an application can update the current state of an Order in the database while simultaneously emitting `OrderPlaced` to notify other components. The database still stores current state as the primary query source.

In Event Sourcing, events are stored as the primary source of truth to reconstruct an object's state. Current state can be computed by sequentially applying recorded events. For example:

```text
OrderPlaced
  -> OrderLineAdded
  -> ShippingAddressChanged
  -> OrderAccepted
```

From this sequence of events, the system can reconstruct the Order's state at the present time or at a historical point.

| Domain Event | Event Sourcing |
|---|---|
| Models a meaningful occurrence in the domain | A way of organizing storage and reconstructing state from events |
| Can be used even if the database only stores current state | Relies on an event store as the primary data source |
| Can be emitted purely for consumers to react | Requires managing ordering, versions, replay, snapshots, and event schemas |

You can use Domain Events in a CRUD application or modular monolith without adopting Event Sourcing. Choose Event Sourcing when there are clear business and technical reasons, such as needing full history, state reconstruction, or event-sequence auditing.

## 10. Events in EventStorming

EventStorming is a collaborative workshop for exploring a domain by placing events on a timeline. Participants typically start by writing down what happened in business language, then add commands, actors, policies, aggregates, external systems, and questions requiring clarification.

In common usage:

- **Orange** sticky notes: Domain Event.
- **Blue** sticky notes: Command.
- **Yellow** sticky notes: Actor or performer.
- **Purple** sticky notes: Policy or automated reaction.
- **Pink** sticky notes: Hotspot, question, or point of disagreement.
- **Green** sticky notes: Read model or information read, depending on workshop variant.

Colors are a visual convention and can be adjusted per workshop. What matters is that the whole team understands what each sticky note type represents.

### Reading a Timeline Segment

Order placement flow example:

```text
Customer
   |
   v
[PlaceOrder]  Command
   |
   v
[OrderPlaced]  Domain Event
   |
   v
[RequestPayment]  Command
   |
   v
[PaymentAuthorized]  Domain Event
   |
   v
[ReserveStock]  Command
   |
   v
[StockReserved]  Domain Event
```

Looking at the timeline, the team can ask:

- Does `OrderPlaced` happen before or after payment?
- If payment fails, which event is recorded?
- Can `StockReserved` happen partially?
- Who owns the decision to accept an Order?
- Is there any policy that reacts automatically after `PaymentAuthorized`?

These questions help uncover rules and exceptions. Do not turn the workshop into listing as many event names as possible. A useful event must reflect a milestone that domain experts recognize and can confirm.

## 11. Finding Events from Business Stories

When an expert tells a process story, listen for phrases like "happened", "was accepted", "was rejected", "was handed over", "changed", or "expired". These are often clues for finding events.

You can follow these steps:

1. Pick a real transaction or scenario.
2. Ask participants: "What happened next?"
3. Write down the answer in their language, in the past tense.
4. Ask what that event means and who cares about it.
5. Identify the conditions under which the event is considered to have happened.
6. Look for exceptions, failure cases, and events that could happen before or after it.

For example, instead of asking "What statuses does the system have?", ask "When an order moves from pending to accepted, what happened and who made the decision?". This question often helps the team uncover `OrderAccepted` and its accompanying rules.

### Using Past-Tense Verbs as Clues

The following phrases can suggest events:

- "The customer submitted a request" → `RequestSubmitted`.
- "The application was approved" → `ApplicationApproved`.
- "The warehouse reserved enough stock" → `StockReserved`.
- "The contract was signed" → `ContractSigned`.
- "The transaction was declined" → `TransactionDeclined`.
- "The deadline expired" → `PaymentWindowExpired`.

This is only an initial draft. Confirm terminology, subjects, and conditions with domain experts. For instance, "the application was approved" may require distinguishing `ApplicationApproved` from `ApplicationVerified` if verification and approval are two distinct steps.

## 12. Distinguishing Domain Events from Logs and Notifications

Logs record software activity to support debugging, monitoring, and incident investigation. Notifications are messages sent to people or systems. Domain Events describe occurrences meaningful in the business. A domain event can lead to logs or notifications, but the three concepts do not replace one another.

| Example | Classification | Why? |
|---|---|---|
| `OrderPlaced` | Domain Event | Records that an order has been placed |
| `HTTP 200 returned` | Technical info / log | Describes the outcome of an HTTP interaction |
| `EmailSent` | Could be a technical or business event depending on domain | Must determine whether sending email has business meaning or is merely notification detail |
| `InvoiceIssued` | Domain Event | Records that an invoice has been issued |
| `CacheEvicted` | Log or technical event | Usually an operational detail, not a domain event |
| `CustomerNotifiedOfShipment` | Can be a Domain Event if the business cares that notification was recorded | Must define business meaning and delivery evidence |

Do not create Domain Events for every operation in code. If an event only serves logging, use an appropriate logging or telemetry system. If a notification carries a business commitment, express the outcome precisely, such as `PaymentReceiptEmailSent`, when the system actually has confirmation of successful delivery.

## 13. Events Can Express Failures or Exceptions

Events do not only record successful outcomes. A rejected or failed occurrence can also carry business meaning.

Examples:

- `LoanApplicationRejected`: the loan application was rejected by a specific decision.
- `PaymentAuthorizationFailed`: the payment authorization attempt failed.
- `StockReservationRejected`: the stock reservation request was rejected.
- `SubscriptionSuspended`: the subscription was suspended.
- `DeliveryAttemptFailed`: the delivery attempt failed.

Distinguish the failure of a single attempt from the final state of the entire process. `PaymentAuthorizationFailed` does not necessarily mean Payment has permanently failed; the customer may try another method. `DeliveryAttemptFailed` does not necessarily mean the Shipment was cancelled.

If the domain needs to track reasons, the event can include an agreed reason code or classification info. Do not embed detailed infrastructure error information in a business event if consumers do not need to understand it.

## 14. Time, Ordering, and Event Context

Events are normally ordered along a timeline, yet distributed systems may receive events out of the order in which they occurred. Distinguish:

- **Occurred time:** when the occurrence actually happened according to the business source.
- **Recorded time:** when the system recorded the event.
- **Published time:** when the event was published to an integration channel.
- **Consumed time:** when a consumer received or processed the event.

These timestamps can differ. For example, a carrier confirms delivery at 10:00, but the webhook only arrives at the system at 10:05. `occurredAt` may be 10:00 while `recordedAt` is 10:05.

Do not assume message receipt timestamp equals the time the event occurred. If ordering matters, establish order per aggregate, version, or a suitable business mechanism; do not rely solely on clocks across multiple machines.

An event should also carry sufficient object identifiers and context so consumers know what it relates to. For example, `orderId`, `paymentId`, `shipmentId`, `correlationId`, or `causationId` can be useful depending on the flow.

## 15. How Events Relate to Aggregates and the Domain Model

In tactical DDD, an Aggregate protects the invariants of a group of objects. When a valid behavior modifies the domain, the Aggregate can record a Domain Event to express the outcome.

For example, `Order` has a `place()` behavior or an application use case requests placing an order. If conditions are met, the domain model can record `OrderPlaced`. If conditions are not met, the behavior returns an error or rejection result and records no success event.

Illustrative example:

```java
public class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<OrderLine> lines;

    public void place() {
        if (lines.isEmpty()) {
            throw new IllegalStateException("Order must contain at least one line");
        }

        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be placed");
        }

        status = OrderStatus.PLACED;
        // Record Domain Event OrderPlaced for the application layer to publish after commit.
    }
}
```

This snippet only illustrates where an event is recorded. In a real design, the domain model may store events in an internal collection while the application/infrastructure layer handles persisting state and reliably publishing the events.

### When Should Events Be Emitted?

An event must reflect a confirmed outcome. If domain state and events are stored in a database, avoid cases where the database commit succeeds yet the event is lost, or the event is sent externally while the transaction ultimately rolls back.

A common solution is the *Transactional Outbox*: write domain changes and an outbox record within the same transaction; a separate publisher reads the outbox and publishes messages. This mechanism solves a delivery reliability problem, but does not replace choosing the right event and the right business timing.

## 16. Common Mistakes When Naming Events

**Using a command as an event.** `CreateInvoice` is a request to create an invoice; `InvoiceIssued` is the fact that the invoice has been issued.

**Using a state name instead of an event.** `Paid` can be a state; `PaymentCaptured` describes the milestone occurrence that happened.

**Using overly generic names.** `Updated`, `Processed`, or `Completed` do not state what meaningful occurrence happened in the domain.

**Using technical names.** `RecordInserted` or `KafkaPublished` describes implementation, not the domain.

**Naming success before evidence exists.** `PaymentCaptured` should not be emitted when only a capture request has been sent.

**Bundling multiple events into one name.** `OrderPaidAndShipped` merges two milestones that can occur at different times and be owned by two contexts. Split them into `PaymentCaptured` and `ShipmentDispatched`.

**Using the same word for multiple meanings in the same context.** If `Approved` sometimes means approving a loan application and other times means accepting a transaction, clearer names are needed.

**Turning every field change into a domain event.** `CustomerRowUpdated` does not help understand what changed from a business perspective. Identify events such as `CustomerEmailChanged` if that is what the domain cares about.

## 17. Process for Turning a Statement into a Domain Event

During a workshop or when designing a use case, you can apply the following process:

**Step 1: Write down the natural statement.** Example: "Staff confirmed the customer received the goods."

**Step 2: Identify the object and outcome.** The object is Shipment; the outcome is delivered and confirmed.

**Step 3: Name it in the past tense.** `ShipmentDelivered`.

**Step 4: Clarify conditions.** Who has authority to confirm? What evidence is accepted? Does partial delivery generate a separate event?

**Step 5: Distinguish from command and state.** The command may be `ConfirmDelivery`; the state may be `DELIVERED`; the event is `ShipmentDelivered`.

**Step 6: Identify consumers and meaning.** Does Sales need to update Order progress? Does the customer need to be notified? Does Accounting need to recognize revenue? Each need must be evaluated by domain and context.

**Step 7: Select the minimum payload.** May need `shipmentId`, `orderId`, `deliveredAt`, `recipientReference`, and a delivery proof code. Include only data truly needed.

**Step 8: Validate with domain experts.** Review the name and examples. If the expert says "no, the customer only confirmed receiving part of it", the event `ShipmentDelivered` may be inaccurate.

## 18. Practical Example: Refund Process

Suppose a customer requests a refund for a returned item. The team records the events:

```text
ReturnRequested
ReturnApproved
ItemReceivedForReturn
RefundAuthorized
RefundIssued
RefundFailed
```

Not every process must go through all these events. Depending on policy, some steps may be unnecessary, or an event may have a different name.

Distinguish:

| Command | Event | Meaning |
|---|---|---|
| `RequestReturn` | `ReturnRequested` | Return request has been recorded |
| `ApproveReturn` | `ReturnApproved` | Return request has been approved |
| `ReceiveReturnedItem` | `ItemReceivedForReturn` | Returned item has been received |
| `AuthorizeRefund` | `RefundAuthorized` | Refund has been authorized per process |
| `IssueRefund` | `RefundIssued` | Refund transaction has been confirmed issued |

If `IssueRefund` is sent but the provider times out, the system cannot conclude `RefundIssued` yet. It may record `RefundSubmissionTimedOut` as an operational or business event if the domain cares about the indeterminate outcome, then query/reconcile to establish the final truth. Do not emit a success event merely because a request was sent.

## 19. Self-Check Exercise

A clinic appointment booking system has the following statements:

1. The patient submits an appointment request.
2. The appointment is confirmed.
3. Staff checks in the patient.
4. The doctor starts the consultation.
5. Lab results are returned.
6. The patient pays the consultation fee.
7. The system sends a reminder email.

Do the following:

- Write the corresponding command for each action that can be requested.
- Name the events in the past tense for occurrences that have happened.
- Indicate possible states existing after each event.
- Determine which events are definitely domain events and which may be purely technical information or notifications depending on the domain.
- Write emission conditions for any two events.

Hints:

| Description | Possible Command | Possible Event | Related State |
|---|---|---|---|
| Patient submits request | `RequestAppointment` | `AppointmentRequested` | `PENDING` |
| Appointment is confirmed | `ConfirmAppointment` | `AppointmentConfirmed` | `CONFIRMED` |
| Staff checks in patient | `CheckInPatient` | `PatientCheckedIn` | `CHECKED_IN` |
| Doctor starts consultation | `StartConsultation` | `ConsultationStarted` | `IN_PROGRESS` |
| Lab results are returned | `RecordLabResult` | `LabResultRecorded` | `RESULT_AVAILABLE` |
| Patient pays consultation fee | `CollectConsultationFee` | `ConsultationFeePaid` | `PAID` |
| Reminder email is sent | `SendAppointmentReminder` | `AppointmentReminderSent` if domain cares about delivery result | May have no domain state |

The final event names must follow the organization's language. For example, "payment" might require distinguishing whether funds were authorized, captured, or settled. "Lab results are returned" might also require distinguishing results generated by the lab machine, verified by the doctor, or released to the patient.

## Conclusion

A domain event expresses a meaningful occurrence that has happened in the domain. Event names usually use the past tense to distinguish them from commands (requests), state (current condition), and actions (acts performed). Good names must be specific, faithful to the business language, and assert no more than what has been confirmed.

In EventStorming, events are placed on a timeline so the whole group can see key milestones, uncover decisions, and discover exceptions. Identifying the right events gives the development team a stronger foundation for designing the domain model, inter-Bounded-Context communication, and downstream processing flows. Always ask: "What actually happened, and what does the domain call that occurrence?"
