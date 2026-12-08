# Finding Aggregate and Context Hints Without Treating the Diagram as Final Design

When starting to model a complex business domain, development teams often do not yet know where to place aggregate boundaries or which bounded contexts to divide the system into. If they rush to draw class diagrams or split services from incomplete understanding, the model easily reflects the current technical structure rather than how the business actually operates.

**EventStorming** is a visual workshop technique that helps domain experts and development teams explore processes together through occurrences that have happened, the actions creating them, and the rules coordinating work. When placing events on a timeline, the team can spot handoff points, states, exceptions, dependencies, and places where terminology shifts. These signs provide initial hypotheses about aggregates and bounded contexts.

However, an EventStorming board does not decide aggregates on its own, does not automatically define bounded context boundaries, and is not a finished software design. The team needs to test hypotheses against business rules, invariants, data ownership, lifecycles, and real-world scenarios before making modeling decisions.

## After This Lesson

You will be able to:

- Explain the purpose and how to organize an EventStorming session.
- Distinguish domain event, command, actor, policy, read model, and external system on the board.
- Use sequences of events and commands to spot candidate aggregates.
- Use shifts in language, ownership, and processes to find bounded context hypotheses.
- Recognize why a group of events or a cluster of sticky notes is not enough to define an aggregate.
- Validate hypotheses using invariants, transaction boundaries, business examples, and counterexamples.
- Turn workshop results into a model ready for experimentation and ongoing refinement.

## 1. What Is EventStorming?

EventStorming is a workshop method introduced by Alberto Brandolini, using multi-colored sticky notes on a large surface so multiple people can explore together how a business domain operates. Instead of starting with database tables, Java classes, or APIs, participants begin with what has happened in the business, then trace backward to the related actions, decisions, and actors.

A domain event is usually written in the past tense because it describes a fact that has happened, for example:

- `OrderSubmitted` – the order request has been submitted.
- `PaymentAuthorized` – the payment has been authorized.
- `StockReserved` – stock has been reserved.
- `OrderConfirmed` – the order has been confirmed.
- `ShipmentDelivered` – the shipment has been delivered.

The team places events in chronological order, connects them to commands or rules that led to each event, and adds exception points and unclear questions. As a result, participants see the whole business flow and uncover differences in understanding.

EventStorming is especially useful when:

- Processes cross multiple departments or systems.
- Current documentation lacks exceptions or fails to reflect how work actually happens.
- Domain experts and the development team use the same word with different meanings.
- The team needs to locate important business decisions, handoff points, or dependencies.
- It is unclear what boundaries aggregates or bounded contexts should have.

EventStorming is not synonymous with Event Sourcing or CQRS. It is a discovery and model-discussion technique. A project can use EventStorming and then implement using a CRUD application, layered architecture, modular monolith, or microservices without storing every change as an event log.

## 2. Common Workshop Formats

EventStorming can be used at multiple levels of detail. Names and facilitation can vary across teams, yet three common formats are:

| Workshop Format | Goal | Typical Outcomes |
| --- | --- | --- |
| Big Picture | Explore the domain-wide landscape, major events, participating groups, external systems, and hotspots. | Broad business timeline, unclear areas, handoff points, and topics to explore deeply. |
| Process Modeling | Understand in detail a specific process or workflow. | Chains of commands, events, actors, policies, read models, and exceptions for a use case. |
| Software Design | Explore a business area deeply to form hypotheses about software models, aggregates, and context boundaries. | Candidate aggregates, invariants, domain services, context boundaries, and decisions requiring validation. |

There is no need to cram the entire domain into one session. Big Picture helps select areas to drill into; Process Modeling clarifies a specific process; Software Design translates that understanding into model hypotheses. You can revisit earlier sessions whenever new exceptions or rules are discovered.

## 3. Preparing an EventStorming Session

### Inviting the Right People

Include people who directly understand or execute the work:

- Domain experts or people authorized to explain policies.
- Operations staff, support staff, or people handling exceptional cases.
- Product owners, business analysts, or process owners.
- Developers, architects, and testers.
- Representatives of external systems or departments if the process depends significantly on them.

Do not invite only managers or only developers. People executing the work often know implicit steps, manual tasks, and rare cases that process documentation does not show.

### Preparing Space and Materials

Prepare a wide wall or board, multi-colored sticky notes, readable markers, and space for participants to move around. For remote workshops, use an online collaborative board with clearly defined sticky note types.

Common colors in EventStorming practice:

| Common Color | Element | How to Write |
| --- | --- | --- |
| Orange | Domain event | Fact that has happened, usually past tense: `OrderSubmitted`. |
| Blue | Command | Request to perform an action: `SubmitOrder`. |
| Yellow | Actor or aggregate | Person/system initiating an action; or candidate responsible for handling a group of rules. |
| Purple | Policy / reaction | Rule reacting when an event occurs: "When order is submitted, request reserving stock". |
| Green | Read model / view | Information a user or process needs to read to make a decision. |
| Pink | External system or external participant | System, organization, or service outside the boundary under investigation. |
| Red or dark pink | Hotspot | Question, conflict, risk, or point lacking consensus. |

This is a common convention, not a mandatory standard. Some teams use different colors or shapes, especially for actors and aggregates. Agree on a legend before starting and write element names clearly so you do not rely solely on colors.

### Aligning on Scope and Discussion Rules

Choose a concrete question, e.g., "What happens from when a customer submits an order request until the parcel is delivered?" or "How is a customer refund request handled?". State the start point, end point, participating departments, and types of scenarios to investigate.

Agree on several principles:

- Write what has happened or can happen in business language.
- Accept multiple initial interpretations; record questions rather than debating to produce a tidy diagram.
- Encourage people doing the work directly to include exception cases.
- Do not let one person design on behalf of the entire group.
- Mark unknown things to return and validate later.
- Keep decisions about code, databases, and frameworks in the background until rules are understood.

## 4. Building a Timeline from Domain Events

A common starting point is asking everyone to write the major events that have happened in the process. Each sticky note should express a verifiable fact, not a technical operation.

Examples:

- `OrderSubmitted` is a business fact after an order request is submitted.
- `PaymentAuthorized` is a fact after the payment side grants authorization.
- `StockReserved` is a fact after the warehouse reserves the quantity.
- `OrderConfirmed` is a fact after the business confirms the order.

Next, place events in chronological order. When parallel branches exist, represent them as separate branches rather than forcing them into a linear chain. If ordering is unclear, make a note for experts to confirm.

```mermaid
flowchart LR
    A[OrderSubmitted] --> B[PaymentAuthorized]
    A --> C[StockReserved]
    B --> D[OrderConfirmed]
    C --> D
    D --> E[ShipmentCreated]
    E --> F[ShipmentDelivered]
```

The diagram is only a hypothetical example. In real life, order confirmation might happen before or after stock reservation; payment might be captured at another step; one order might split into multiple shipments. Precisely these differences are why a workshop with people who understand the process is needed.

### Writing Clear Events

A good event helps answer "what has become true?". Names like `OrderUpdated`, `StatusChanged`, or `ProcessCompleted` are usually too generic. Ask:

- Which object changed?
- What change occurred?
- Who or which process cares about this event?
- At what moment did the event occur?
- Can this event be distinguished from a closely related event?

For example, `PaymentAuthorized` and `PaymentCaptured` are two different facts. An authorized payment has not necessarily been collected yet. Merging them into `PaymentCompleted` can cause refund or reconciliation rules to be misunderstood.

### Finding Exceptions and Hotspots

Once the timeline takes shape, ask what could prevent an event from happening or divert the flow:

- Payment is declined.
- Warehouse lacks sufficient stock.
- Customer cancels the order.
- Partner fails to respond.
- An event arrives late or is sent twice.
- An operator must intervene manually.

Place hotspots where the team lacks consensus or does not yet know how to handle something. For example: "If payment succeeds yet stock reservation fails, what state is the order in and who is responsible for refunding?". Hotspots are important workshop data; do not delete them merely to make the diagram look finished.

## 5. Adding Commands, Actors, Policies, and Read Models

Once the event sequence is relatively clear, the team works backward to understand what produces each event and who needs to know that information.

### Command: Requested Action

A Command expresses a request to perform an action, usually using a verb. Examples:

- `SubmitOrder`
- `AuthorizePayment`
- `ReserveStock`
- `ConfirmOrder`
- `CancelOrder`

A command can be sent by a user, another system, or a policy. A command can be rejected because conditions are not met; it does not assert that the action succeeded.

### Actor: Person or System Initiating the Action

An Actor can be a customer, employee, payment system, shipping service, or business role. Record the exact role in the specific situation. For instance, the person placing an order is not necessarily the person approving credit; the person requesting a refund is not necessarily the person authorized to confirm a refund.

### Policy: Rule Reacting to an Event

A Policy (also called a reaction or process rule in some phrasings) describes what needs to happen when an event is recorded. Example:

> When `OrderSubmitted` occurs, requests for stock reservation and payment authorization are initiated.

Policies help uncover process orchestration rules and dependencies across steps. A policy is not necessarily a class or a microservice. Clarify whether the policy is executed automatically, manually, or by an external system.

### Read Model: Information Used to Make Decisions

A Read Model represents data an actor or policy needs to read before executing a command. For example, staff need to view the total amount, payment status, and stock availability before confirming an order. Missing information on a screen or report can expose a business dependency.

### External System: Out-of-Scope Dependency

Mark external systems such as payment gateways, shipping carriers, or invoicing systems. Specify data sent out, responses received, timeouts, and error scenarios. This helps the team distinguish decisions owned by the internal domain from decisions performed by partners.

## 6. From EventStorming to Aggregate Hypotheses

An Aggregate is a business consistency boundary: a group of entities and value objects modified through an aggregate root to protect invariants that must always hold after an operation. EventStorming helps spot clues about where rules and actions relate to each other, yet cannot define aggregates merely by grouping sticky notes.

### Starting from Commands and Rules to Protect

For each command, ask:

1. Which objects or information must be read to decide whether the command is valid?
2. Which conditions must always hold before and after the command runs?
3. Which changes must be made together within a single consistency unit?
4. Who is responsible for rejecting the command when conditions are not met?
5. Which events are recorded if the command succeeds?

For instance, `ConfirmOrder` might need to protect these rules:

- The order must be in a state eligible for confirmation.
- The order must have at least one line item.
- Each line's quantity must be valid.
- The total amount is computed using the prices and policies locked for the order.

These rules suggest `Order` as a candidate aggregate root because it can control status and related line items upon confirmation.

### Using Command, Invariant, and Event Groups as Clues

A group of actions frequently modifying the same data set and protecting the same invariants can suggest an aggregate. Examples:

| Command | Rules to Check | Possible Emitted Event | Candidate to Investigate |
| --- | --- | --- | --- |
| `AddOrderLine` | Order still allows editing; quantity is valid. | `OrderLineAdded` | `Order` |
| `RemoveOrderLine` | Cannot remove line once order is confirmed. | `OrderLineRemoved` | `Order` |
| `ConfirmOrder` | Order has line items and satisfies confirmation conditions. | `OrderConfirmed` | `Order` |
| `ReserveStock` | Available quantity suffices to reserve per policy. | `StockReserved` or `StockReservationRejected` | `InventoryItem` or `StockReservation` |

This grouping only creates hypotheses. `OrderLine` may be an entity inside the `Order` aggregate, yet if order lines have independent lifecycles and rules, the team needs to investigate further. Appearing as a sticky note or noun is insufficient to decide.

### Checking Consistency Boundaries

An aggregate is usually appropriate when changes need protection within the same short business transaction. If two data groups can change independently and coordinate via events or processes, they may belong to two different aggregates.

For example, confirming an order and reserving stock may relate in the process yet be owned by two contexts. Sales should not pull the entire inventory into the `Order` aggregate merely because an order needs goods. Inventory has its own invariant: do not reserve beyond available quantity per policy. The two sides can coordinate via commands and events, while accepting that cross-context processes may have pending or failure states to handle.

### Do Not Group by Nouns or Event Sequences

Commonly flawed reasoning patterns:

- One noun in the workshop corresponds to one aggregate.
- Every event with the same prefix must belong to the same aggregate.
- Every consecutive event on the timeline must belong to one transaction.
- Every object with a foreign-key relationship must be grouped into one aggregate.
- Every aggregate must have an independent repository or service.

Aggregates are designed around invariants and consistency ownership. One aggregate can emit many events; one process can traverse many aggregates; one event can cause many contexts to react. There is no one-to-one mapping among events, commands, aggregates, and bounded contexts.

### Asking About Aggregate Lifecycle and Size

For each candidate, ask:

- When is the object created and when does its lifecycle end?
- Are there states that only the root object is allowed to modify?
- Which components have no meaning if separated from the root object?
- Does it require reading or updating too much data at once?
- Can two operations run concurrently, and what must be protected?
- Can other aggregates be referenced by ID rather than embedding the entire object?

If an aggregate is too large, unrelated operations may contend over the same consistency boundary. If too small, invariants may break because related parts are updated independently. EventStorming helps raise the questions; transaction analysis and testing help confirm the boundaries.

## 7. From EventStorming to Bounded Context Hypotheses

A Bounded Context is a boundary within which a model and language have consistent meaning. On an EventStorming board, the team can spot boundary clues through shifts in terminology, goals, rules, owners, and how one part of the process interacts with another.

### Clues from Language

A word can change meaning as it crosses departments. For example:

- Sales says `Customer` to refer to the buyer.
- Accounting says `Debtor` or `BillingAccount` to refer to the party responsible for payment.
- Shipping says `Recipient` to refer to the person receiving the parcel.

When the same word is used with different definitions, or departments need different terms to describe the same thing, that is a sign to investigate context boundaries.

### Clues from Ownership and Decisions

Ask who has authority to change a business fact. Sales may decide selling prices and order status; Accounting decides invoices and receivables; Inventory decides stock reservation eligibility. If each group has distinct rules and responsibilities, these may be distinct modeling areas.

### Clues from Lifecycle and Policies

An order, a payment, and a shipment have different lifecycles. An order may be confirmed while payment awaits reconciliation; one order may ship in multiple parcels; one parcel may fail delivery and be redelivered. When states and policies change independently, the team should check which contexts they belong to.

### Clues from Handoff Points

Points where one group sends a request, receives an outcome, or must translate data from another system can indicate integration boundaries. However, a handoff point is not automatically a new bounded context. An API or separate team alone is not enough; examine whether models, language, and responsibilities truly differ.

### Drawing Hypothesis Zones Without Locking Them In Too Early

The team can circle zones on the timeline to record hypotheses such as "Sales", "Payment", "Inventory", and "Shipping". Mark words used with different meanings and dependencies between zones. After the workshop, verify whether each zone has:

- Sufficiently consistent language and model.
- Clearly explainable business responsibility.
- Interrelated rules and lifecycles.
- An owner or team able to take responsibility.
- Definable exchange contracts with other zones.

If sufficient evidence is not yet available, keep the zone as a hypothesis. A formal context map should be built after the team confirms upstream/downstream relationships, ownership, and integration approaches.

## 8. End-to-End Example: EventStorming an Ordering and Delivery Process

Suppose a team investigates the process from when a customer places an order to when delivery finishes. After working with experts, the team obtains a portion of a hypothetical timeline:

```mermaid
flowchart TD
    A[Customer: SubmitOrder]
    B((OrderSubmitted))
    C[Policy: request stock reservation and payment authorization]
    D[ReserveStock]
    E((StockReserved))
    F[AuthorizePayment]
    G((PaymentAuthorized))
    H[ConfirmOrder]
    I((OrderConfirmed))
    J[CreateShipment]
    K((ShipmentCreated))
    L((ShipmentDelivered))
    A --> B --> C
    C --> D --> E
    C --> F --> G
    E --> H
    G --> H
    H --> I --> J --> K --> L
```

This is one possible interpretation. In a real workshop, the team needs to ask whether reserving stock and authorizing payment happen in parallel, whether there is a capture step, whether the order is confirmed before both finish, and what happens if one branch fails.

### Aggregate Hypotheses

From commands and invariants, the team can propose several candidates:

| Candidate | Commands to Investigate | Invariants or Rules to Confirm |
| --- | --- | --- |
| `Order` | `AddOrderLine`, `ConfirmOrder`, `CancelOrder` | Valid line items; only eligible states can confirm or cancel; order value locked per policy. |
| `StockReservation` or `InventoryItem` | `ReserveStock`, `ReleaseStock` | Cannot reserve beyond available quantity; release the exact reserved amount. |
| `Payment` | `AuthorizePayment`, `CapturePayment`, `RefundPayment` | Cannot capture more than authorized; refunds obey captured amount and policy. |
| `Shipment` | `CreateShipment`, `RecordDeliveryAttempt` | Delivery status follows lifecycle; delivery attempts and recipient recorded properly. |

One cannot decide between `StockReservation` and `InventoryItem` from the timeline alone. You must find out whether the warehouse manages quantities by product, batch, location, or reservation record; and where concurrency and release rules are protected. Similarly, an order may have one or many payments and shipments. Aggregate structure must reflect real rules.

### Bounded Context Hypotheses

The timeline also suggests modeling areas:

- **Sales:** receiving requests, managing orders, selling prices, and confirmation policy.
- **Inventory:** managing available quantities and stock reservation/release.
- **Payment:** managing authorization, capture, refunds, and reconciliation.
- **Shipping:** managing parcels, delivery attempts, and delivery outcomes.

These are hypotheses, not mandatory conclusions. A small system might place multiple areas inside a modular monolith. Some capabilities might be managed by external providers. The team must verify language, ownership, and relationships among areas before deciding on bounded contexts.

### Hotspots to Resolve Before Designing

The workshop may uncover questions:

- If payment is authorized yet stock reservation fails, must the authorization be voided?
- If the customer cancels after order confirmation yet before shipping, who decides to release stock and refund payment?
- If an order ships in multiple parcels, how is the order's completion status calculated?
- If a delivery webhook arrives late, may the system regress status from `DELIVERED` back to `IN_TRANSIT`?
- Who has authority to change the address after the parcel is handed over to the carrier?

These questions can alter aggregate boundaries, orchestration processes, and how contexts communicate. The team should verify them before turning hypotheses into design.

## 9. Validating Hypotheses After the Workshop

EventStorming builds shared understanding and asks the right questions. After the workshop, key outcomes need to be turned into actionable validation.

### Validating Aggregates with Examples and Invariants

For each candidate aggregate:

1. Write invariants in business language.
2. Select commands that modify the aggregate.
3. Define valid states before and after each command.
4. Create success, failure, and concurrent-conflict examples.
5. Check which changes must share a transaction.
6. See whether the aggregate grows too large or loads too much data.

If you cannot explain the invariant or identify who is responsible for protecting it, the aggregate boundary is not yet clear enough.

### Validating Bounded Contexts with Language and Responsibility

For each candidate context area:

- Compile a list of core terms and definitions.
- Note terms with identical names yet different meanings.
- Identify who owns decisions and data.
- Identify which processes stay inside the area and which cross boundaries.
- Propose exchange contracts and identify upstream/downstream parties.
- Walk through a change scenario to see whether areas must change together.

If two areas always share the same language, rules, and change together, the team may have split too finely. If one area contains unrelated terms and rules, splitting or clarifying the model may be needed.

### Re-checking Using Real-World Examples

Show the preliminary model to domain experts and operations staff. Pick recent transactions, failure cases, and rare exceptions. Ask whether they can retell what happened using the terms on the diagram. If they have to explain that an event actually means something else, update the model.

### Turning Outcomes into Artifacts for Ongoing Development

After the workshop, you can produce:

- Event timeline and unresolved hotspots.
- List of commands, actors, policies, and read models.
- List of candidate aggregates along with invariants needing confirmation.
- List of candidate bounded contexts and a per-area glossary.
- Preliminary context map with relationships and contracts to clarify.
- List of decisions, owners, and next actions.

There is no need to turn every sticky note into formal documentation. Keep only information useful for decision-making, testing, and ongoing discussion.

## 10. Common Mistakes

- **Treating EventStorming as a final design diagram:** sticky notes capture understanding at the time of the workshop and may change as new rules or exceptions emerge.
- **Grouping all events into one aggregate:** events describe facts; aggregates are defined by invariants and consistency boundaries.
- **Every noun is an aggregate:** a noun might be an attribute, value object, role, read model, or a concept not yet needed in the model.
- **Every event group is a bounded context:** context boundaries depend on language, responsibility, ownership, and models, not just sticky note positions.
- **Skipping exceptions to keep the timeline simple:** failure cases often reveal the most important invariants and responsibilities.
- **Letting technology dominate the discussion:** starting with databases, REST endpoints, or microservices easily makes the group overlook how the business actually operates.
- **Equating command with event:** `ConfirmOrder` is a request; `OrderConfirmed` is a fact that appears only if the action succeeds.
- **Assuming every event must be stored like event sourcing:** EventStorming does not require an event-sourced architecture.
- **Treating sticky note colors as rigid standards:** colors are merely a communication convention; element meanings and names are what matter.
- **Not validating after the workshop:** a diagram everyone agreed on in a meeting still needs testing against real transactions, data, and concrete rules.

## 11. Checklist for an Aggregate- and Context-Oriented EventStorming Session

Before wrapping up, the facilitator can review:

- [ ] Workshop scope and start/end points are clear.
- [ ] People who understand the business and frontline operators participate.
- [ ] Domain events are written as facts that happened and arranged chronologically.
- [ ] Commands, actors, policies, read models, and external systems have been added where needed.
- [ ] Parallel branches, exceptions, and hotspots are recorded.
- [ ] Candidate aggregates have commands and invariants needing confirmation.
- [ ] Candidate bounded contexts have explainable language, responsibilities, and ownership.
- [ ] Handoff points and dependencies between areas are identified.
- [ ] Uncertain hypotheses are clearly marked.
- [ ] Owners are assigned to verify each open question.
- [ ] Outcomes are reviewed against real scenarios before locking in design.

## Conclusion

EventStorming creates a space where domain experts and development teams can see together the sequence of events, actions, rules, and exceptions of a domain. From commands, invariants, lifecycles, language, and ownership, the team can form hypotheses about aggregates and bounded contexts. Those hypotheses must be validated against real-world scenarios, consistency rules, and each area's responsibilities before becoming a software model. The workshop's greatest value lies in helping the team ask the right questions and build shared understanding to continue designing.
