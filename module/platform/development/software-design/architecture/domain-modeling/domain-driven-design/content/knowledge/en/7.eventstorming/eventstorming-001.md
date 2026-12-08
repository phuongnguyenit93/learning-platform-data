# EventStorming as a Collaborative Way to Discover Business Domains

In Domain-Driven Design (DDD), the software model needs to reflect how the business actually operates. That model cannot be deduced solely from pre-written requirements, database schemas, or the development team's own ideas. Important rules often reside in the experience of domain experts, operational exceptions, and decisions in which multiple departments participate.

**EventStorming** is a way of organizing a collaborative workshop to explore and represent business processes using meaningful events. Participants put what they know onto a shared wall or board, arrange it in chronological order, ask questions, and uncover points of disagreement. By seeing the same picture, domain experts and the development team can build shared understanding before deciding on the software model.

EventStorming typically uses multi-colored sticky notes to represent elements such as Domain Event, Command, Actor, Policy, Read Model, and external systems. Colors are a convention to support discussion; specific usage can vary by team. What matters is that the meaning of each note is agreed upon and everyone can participate in editing.

## 1. What Does EventStorming Help Discover?

In a typical meeting, each person might describe the process from their own perspective. Salespeople talk about taking the order, warehouse staff talk about reserving stock, accounting talks about payment, and the delivery team talks about shipping. Each description may be accurate, yet fail to show the full connections between them.

EventStorming helps the team answer these questions:

- Which business occurrences actually happen?
- In what order do they occur, and where can they happen in parallel?
- Who or which system initiates an action?
- What conditions cause an action to be executed or rejected?
- Which departments and external systems are involved?
- What information is needed for someone to make a decision?
- Where are the exceptional situations, waiting points, and bottlenecks?
- Which terms are being understood differently by different parties?

EventStorming turns fragmented knowledge into a visual model that the whole team can validate together. It is especially useful when a process spans multiple departments, has many exceptions, or lacks reliable documentation.

### 1.1. EventStorming Is Not a Predefined Process Diagram

A traditional flowchart usually starts with already-defined steps. EventStorming encourages participants to bring forward the events they know first, even when the order or relationships between them are not yet clear. Then the team arranges them, discusses, and adds the actions that lead to the events.

This approach reveals gaps in understanding. For example, the team knows that `OrderConfirmed` happened, but has not agreed on who confirms it, what conditions must be satisfied, or whether that event occurs before or after payment. Those questions are a valuable outcome of the discovery session.

EventStorming is also not a tool exclusively for developers. People who directly execute the business operations often know many exceptions that neither documentation nor source code reflects. They need to participate in building the model and validating how it is interpreted.

### 1.2. EventStorming Is Not Synonymous with Event Sourcing

Both concepts involve events, yet they serve different purposes:

| Aspect | EventStorming | Event Sourcing |
|---|---|---|
| Purpose | Discover and discuss processes, events, and the business model | Store a sequence of events as the primary data source to reconstruct state |
| Activity | Collaborative workshop using sticky notes and diagrams | Architectural choice for data storage and processing |
| Outcome | Map of events, behaviors, rules, issues, and model hypotheses | Event Store, event replay logic, and projections |
| Mandatory to implement? | No; can be used for discovery even if the system stores current state normally | It is an architectural decision of the system |

A team can use EventStorming to discover the domain and then implement it using a conventional relational database. Using Domain Events in the model does not require choosing Event Sourcing either.

## 2. Common Elements on an EventStorming Wall

EventStorming uses colored notes so participants can quickly recognize the role of each element. Common color conventions are presented below; the team should agree on colors and labeling before starting.

| Element | Common Color | Meaning and Example |
|---|---|---|
| Domain Event | Orange | A business occurrence that has happened, usually named in the past tense: `OrderPlaced`, `PaymentAuthorized`, `StockReserved` |
| Command | Blue | An intent requesting an action to be performed: `PlaceOrder`, `ReserveStock`, `AuthorizePayment` |
| Actor | Yellow | A person, role, or department initiating an action: Customer, Sales Clerk, Warehouse Operator |
| Policy | Lilac / Light Purple | A reaction when an event appears: "When an order is placed, request reserving stock" |
| External System | Pink | An external system or service: Payment Gateway, ERP, shipping carrier |
| Read Model | Green | Information an Actor needs to read to make a decision: Order Details, Available Stock, Refund Status |
| Hotspot | Red or prominent color | Unresolved question, conflict, risk, assumption, or bottleneck |

Some workshops also represent Aggregates, Bounded Contexts, data, or system boundaries using dedicated note types and notations. A rigid color set should not be forced on every team. Write the element name on the note and explain its meaning to avoid confusion.

### 2.1. Domain Event: What Has Happened?

A Domain Event describes a business occurrence that has happened and is meaningful to the domain. Event names usually use the past tense:

- `OrderPlaced`: the order has been placed.
- `StockReserved`: stock has been reserved.
- `PaymentAuthorized`: payment has been authorized.
- `RefundApproved`: the refund request has been approved.
- `ShipmentDispatched`: the shipment has been handed over for delivery.

A good event needs to be specific and verifiable by domain experts. `DataUpdated` or `ProcessCompleted` is usually too generic because it does not indicate what meaningful business occurrence happened.

Events must be distinguished from state. `OrderPlaced` is an occurrence marking a transition; `OrderStatus = PLACED` is a way to represent the current state of the order. An event can cause state to change, but not every technical change to an attribute deserves to become a Domain Event.

### 2.2. Command: What Is Requested to Be Done?

A Command expresses the intent to perform a behavior. Names usually use the imperative form:

- `PlaceOrder`.
- `ReserveStock`.
- `AuthorizePayment`.
- `CancelOrder`.

A Command needs an owner or component responsible for handling it. It can fail because the current state or business conditions do not allow it.

For example, a customer sends `PlaceOrder`, but the system rejects it if the order has no line items. Therefore, do not write `OrderPlaced` immediately upon receiving the command. Only record the event after the behavior has been accepted and actually occurred.

### 2.3. Actor: Who Initiates the Action?

An Actor can be a customer, an employee, an administrator, a business role, or an automated system. Actors help the team determine who has the authority or responsibility to perform an action.

Not every event is initiated directly by a human. A Policy can react to a Domain Event and generate the next command. In that case, the initial Actor might be Customer, while the subsequent command is generated by an automated rule.

### 2.4. Policy: Which Event Leads to the Next Action?

A Policy describes a business reaction when an event occurs. It can be phrased using the pattern:

> When [Domain Event] occurs, if [condition], issue [Command].

Example:

> When `OrderPlaced` occurs, request Inventory to reserve stock for the order's line items.

Policies make the rules connecting steps in a process visible. They can also expose a decision that is currently executed automatically but has not yet been described by experts.

Not every reaction is a domain policy. Some reactions are purely technical mechanisms such as writing logs or emitting metrics. Only put reactions on the map that are meaningful to the process or need discussion.

### 2.5. Read Model: What Does the Actor Need to Know to Decide?

A Read Model represents information an Actor needs to read before issuing a command. For example, a warehouse operator may need to see available stock before confirming a reservation; a support agent needs to see order and transaction status before replying to a customer.

Read Models help the team uncover hidden input information in the process. If a command requires data that no one knows where to obtain, record that as a question or hotspot.

### 2.6. External System: Which Systems Participate in the Process?

An External System represents a service or organization outside the scope of the model being explored that still affects the outcome. Examples:

- A payment gateway returning authorization or decline results.
- A shipping carrier providing tracking numbers and delivery statuses.
- An ERP system providing accounting or inventory information.
- An identity service authenticating users.

Recording external systems clarifies where the process depends on external responses, processing times, or failures. The team can detect places needing retry, timeout handling, reconciliation, or manual processing.

### 2.7. Hotspot: What Is Still Unclear?

A Hotspot is a note marking a question or issue that needs resolution. Examples:

- Can an order be placed when one product is temporarily out of stock?
- When the payment gateway times out, does the system know whether the transaction was authorized?
- Who has the authority to approve a refund?
- Can an order be cancelled after the warehouse has packed it?
- Are two teams using the word "confirm" with the same meaning?

Hotspots are not mistakes made by participants. They are traces of what the team does not yet know or has not agreed upon. Keep them visible and assign someone responsible for finding the answer after the workshop.

## 3. Preparing an EventStorming Session

A useful workshop begins with a clear goal and scope. If the topic is too broad, the team easily gets pulled into irrelevant details. If it is too narrow, the team may miss dependencies across departments.

### 3.1. Choosing the Discovery Scope

Describe the scope using a business flow with a starting point and an expected outcome. Examples:

- From when the customer places an order to when the order is confirmed.
- From when the customer requests a return to when the refund is issued.
- From when a warranty claim is received to when the claim is closed.

State clearly what is out of scope. This helps participants know when to record a related event and when to simply mark a dependency for later exploration.

### 3.2. Inviting the Right Participants

A group should have both business and technical perspectives:

| Role | Contribution |
|---|---|
| Domain Expert | Explains real-world processes, policies, and exceptions |
| Frontline Operations Staff | Provides everyday scenarios and actual handling practices |
| Product Owner or Product Lead | Clarifies goals, priorities, and scope |
| Developer / Architect | Asks questions about models, data, integration, and feasibility |
| QA / Tester | Identifies edge cases, rejection conditions, and verifiable outcomes |
| Facilitator | Keeps the pace, guides the method, and ensures everyone has a chance to contribute |

Not every role needs to attend every session. However, if people who understand direct business operations are missing, the map may end up reflecting only the technical team's assumptions.

### 3.3. Preparing the Space and Materials

For an in-person workshop, you need a wall or board wide enough to arrange notes along a timeline. Prepare multi-colored sticky notes, readable markers, tape, and a dedicated area for hotspots.

For an online workshop, use a collaborative board that supports creating, moving, grouping, and commenting on notes. Participants need to know how to use the board before starting so time is not wasted on tool mechanics.

Notes should be concise, with each note expressing a single idea. Write large enough for everyone to read together and avoid writing a long paragraph of explanation on one note.

### 3.4. Agreeing on Working Rules

Before starting, the facilitator should align on several rules:

- Write events in business language, usually in the past tense.
- Write commands as requested actions.
- Each note contains only one event or action.
- Do not rush into debating technical solutions yet.
- Forming hypotheses and marking areas of uncertainty are encouraged.
- Everyone can add, move, or ask questions about notes.
- Focus on the actual process, including manual steps and exceptions.

The facilitator is not the person who decides the model on behalf of the team. Their primary role is to help everyone look at the problem together, maintain discussion momentum, and ensure disagreements are recorded.

## 4. Process for Running an EventStorming Workshop

You can run the workshop following these steps. Duration depends on complexity and group size; a simple flow can be completed in a short session, while a cross-departmental process may require multiple sessions.

### Step 1: Collect Independent Domain Events

Ask participants to write down the business events they know, one event per note. At the beginning, there is no need to sort the order or unify all terminology yet.

Examples:

- `OrderPlaced`.
- `StockReserved`.
- `PaymentAuthorized`.
- `OrderConfirmed`.
- `ShipmentDispatched`.
- `OrderDelivered`.
- `OrderCancelled`.

Encourage departments to record events from their own perspective. Duplicate or seemingly conflicting events will become topics for the team to discuss in later steps.

### Step 2: Arrange Along a Timeline

Place the Domain Events on the wall in chronological order from left to right. If it is unclear which event comes first, place them near each other and add a hotspot.

Some events can happen in parallel or have multiple branches. Do not force every process into a single straight line. Represent alternative branches, conditional events, and waiting points with arrows or relationship notes.

### Step 3: Add Commands and Actors

For each event, ask: what action caused that event to happen, and who initiated the action?

Examples:

- Customer sends `PlaceOrder`, leading to `OrderPlaced`.
- Warehouse Operator sends `ReserveStock`, leading to `StockReserved`.
- Payment Service receives `AuthorizePayment` and responds with `PaymentAuthorized`.

If an event happens automatically, look for the Policy or system actor that generates the command. If no one knows who or what initiates it, write a hotspot.

### Step 4: Add Policies and Read Models

Once events and commands are in place, ask what connects them. If an event triggers the next action, write the corresponding Policy.

Examples:

- When `OrderPlaced`, request reserving stock.
- When `StockReserved` and payment has been authorized, confirm the order.
- When `PaymentDeclined`, route the order to the failure-handling flow per policy.

Then ask what information the Actor needs before sending the command. Add Read Models such as `Order Details`, `Available Stock`, or `Payment Status`.

### Step 5: Bring External Systems and Interaction Points onto the Map

Mark external services or organizations that participate. Record what information is sent out, what responses come back, and cases where no response arrives.

For example, `AuthorizePayment` is sent to the Payment Gateway. The result may be `PaymentAuthorized`, `PaymentDeclined`, or a timeout with an unknown outcome. A timeout does not necessarily mean payment failed; the team needs to clarify how to reconcile or query the status again.

### Step 6: Find Hotspots and Resolve Key Questions

Walk along the map and look for:

- Steps with unclear ownership.
- Events missing conditions or lacking a leading command.
- Commands without outcomes or rejection branches.
- Two teams using the same term with different meanings.
- Manual operations or long waiting periods.
- Dependencies on external systems.
- Points where errors, retries, or repeated execution can occur.

Not every hotspot needs to be resolved on the spot. Distinguish questions that can be answered during the workshop from questions requiring data, other experts, or inspection of the current system. Record the owner and the follow-up date.

### Step 7: Group Events by Model and Boundaries

Once the picture is clear enough, group parts with related language, rules, and responsibilities. This is when discussions about Bounded Contexts, Aggregates, and integration contracts can begin.

Do not treat every cluster of notes as a Bounded Context immediately. Check whether that group has a consistent model, data ownership, and distinct responsibility. A process can span multiple contexts, and a context can contain multiple business flows.

### Step 8: Capture, Summarize, and Validate

Take photos or export the map after the workshop. Summarize agreed terms, unresolved hotspots, decisions, and hypotheses that need validation.

Send the summary back to participants or relevant experts for confirmation. An EventStorming map is a working artifact and snapshot of understanding at a point in time; it should be updated when processes or policies change.

## 5. Example: EventStorming an E-Commerce Ordering Flow

Suppose a team wants to explore the flow from when a customer submits an order to when the order is ready to ship. The goal is to understand the events, actions, policies, and dependencies among Ordering, Inventory, and Payment.

### 5.1. Initial Event Map

An illustrative event sequence:

```mermaid
flowchart LR
    E1["OrderPlaced"] --> E2["StockReserved"]
    E2 --> E3["PaymentAuthorized"]
    E3 --> E4["OrderConfirmed"]
    E4 --> E5["ShipmentCreated"]
    E5 --> E6["ShipmentDispatched"]
    E6 --> E7["OrderDelivered"]
```

This is only a happy-path hypothesis to start the discussion. The actual order may differ: a business might authorize payment before reserving stock, or reserve stock first and then request payment. EventStorming helps domain experts confirm the order and exceptions rather than assuming this diagram fits every system.

### 5.2. Adding Actors, Commands, and Policies

| Actor / Component | Command | Policy or Condition | Domain Event |
|---|---|---|---|
| Customer | `PlaceOrder` | Order has valid items and shipping information | `OrderPlaced` |
| Ordering Policy | `ReserveStock` | When order is placed, request stock reservation | `StockReserved` or `StockUnavailable` |
| Ordering Policy | `AuthorizePayment` | When stock reservation succeeds and policy allows payment | `PaymentAuthorized` or `PaymentDeclined` |
| Ordering | `ConfirmOrder` | When required conditions are complete | `OrderConfirmed` |
| Fulfillment Operator / System | `CreateShipment` | Order is ready for shipping | `ShipmentCreated` |
| Shipping System | `DispatchShipment` | Shipment has been handed over | `ShipmentDispatched` |
| Delivery Provider | `ConfirmDelivery` | Delivery confirmation exists | `OrderDelivered` |

This table clarifies the distinction among the initiator, the requested command, the coordinating policy, and the resulting event. A Policy can generate commands automatically; a command can be sent to another context and only produce an outcome after that context processes it.

### 5.3. Representing Exception Branches

The real process needs branches when stock reservation or payment fails:

```mermaid
flowchart TD
    A["OrderPlaced"] --> B["ReserveStock"]
    B --> C{"Reservation result"}
    C -->|Succeeded| D["StockReserved"]
    C -->|Out of stock| E["StockUnavailable"]
    D --> F["AuthorizePayment"]
    F --> G{"Payment result"}
    G -->|Succeeded| H["PaymentAuthorized"]
    G -->|Failed| I["PaymentDeclined"]
    I --> P["OrderPaymentFailed"]
    P --> M["ReleaseReservation"]
    M --> N["ReservationReleased"]
    H --> J["ConfirmOrder"]
    J --> K["OrderConfirmed"]
    E --> L["Notify insufficient stock"]
    L --> O["OrderRejected or pending handling"]
```

The labels and events in the diagram are examples to prompt the team's questions. Experts need to confirm the actual policy: when out of stock, is the order rejected immediately or held awaiting replenishment? When payment fails, is stock reserved for a period so the customer can retry? If releasing reserved stock fails, who handles it?

Be careful with event names: `OrderRejected`, `OrderPaymentFailed`, or `ReservationReleased` should only appear if they are real business occurrences recorded in the model. If the system is merely waiting for a result, name it to reflect a waiting state or pending request.

### 5.4. Questions Exposed by EventStorming

Looking at the map together, concrete questions can emerge:

- Does `OrderPlaced` occur as soon as the customer clicks the button or after the system validates the order?
- Is the product price locked when added to the cart or when placing the order?
- Who owns the decision on how much stock can be reserved?
- Does a `PaymentAuthorized` expire after a certain period?
- If the payment gateway returns a timeout, do we need to query status before retrying?
- When `StockUnavailable`, is the order cancelled, held, or allowed for partial delivery?
- Who decides whether an order can be cancelled after `ShipmentCreated`?
- Is `OrderDelivered` confirmed by the customer, the shipping carrier, or the reconciliation system?

These questions help the team find missing rules and responsibilities. They also suggest where Aggregates, Domain Events, Bounded Contexts, or orchestration processes need to be modeled.

## 6. From the EventStorming Map to a DDD Model

EventStorming does not automatically produce a complete DDD model. The map is an input for the team to discuss and validate DDD concepts.

### 6.1. Finding Entities and Aggregates

Objects with identity and lifecycle can be Entities. In the ordering example:

- `Order` has an identifier and state that changes across the process.
- `Payment` has a transaction identifier and a lifecycle of authorization, capture, and refund.
- `Reservation` may have its own identifier and expiration time.

Next, identify rules that must be protected consistently. For example, `Order` can be an Aggregate Root protecting the rule that an order must have line items before placement and cannot have its contents edited after confirmation. `Reservation` can be a separate Aggregate in Inventory because it protects limits on reservable stock quantity.

Do not deduce Aggregate boundaries solely from the number of notes or their positions on the wall. Use invariants and consistency requirements to decide.

### 6.2. Identifying Bounded Contexts

Clusters of events, commands, and rules can suggest contexts such as Ordering, Inventory, Payment, and Shipping. To confirm, the team needs to check:

- Is the language within each cluster consistent?
- Who owns the data and the decisions?
- Which rules belong to that context?
- Via which events or contracts do the contexts communicate?

An end-to-end process can cross multiple Bounded Contexts. The event map reveals handoff points, but context boundaries must be decided based on models and responsibilities.

### 6.3. Distinguishing Domain Events and Integration Events

A Domain Event describes an occurrence meaningful inside one Bounded Context's model. An Integration Event is a contract published for other contexts or systems to consume.

For example, Ordering might record `OrderPlaced` internally. When Inventory needs to be notified, an Integration Event can be created with a stable payload and the fields Inventory needs. External consumers should not be forced to depend directly on Ordering's internal class structure.

EventStorming can use the same event note for business-level discussion, but during software design it is necessary to distinguish clearly which events are internal and which are integration contracts.

### 6.4. Finding Policies and Orchestration Flows

A sequence of events often reveals automated reactions. For example, `OrderPlaced` can lead to `ReserveStock`; only when `StockReserved` occurs does the system request `AuthorizePayment`.

If a process has many asynchronous steps, waiting conditions, timeouts, retries, and compensation, the team may need a Process Manager or Saga to coordinate. EventStorming exposes this complexity before choosing an implementation technique.

Do not assume every Policy needs a Saga. For a simple reaction within the same context, a handler may be enough. Choose an orchestration mechanism suited to the complexity and consistency requirements of the process.

## 7. Common Formats of EventStorming

EventStorming can be conducted at multiple levels depending on the goal. Three commonly cited formats are Big Picture, Process Modeling, and Software Design.

| Format | Goal | Focus | Typical Outcomes |
|---|---|---|---|
| Big Picture | Explore the broad business landscape | Domain Events, timeline, hotspots, groups, and preliminary boundaries | Overall map and questions to explore |
| Process Modeling | Deeply understand a specific process | Commands, Actors, Policies, Read Models, External Systems, and branches | Behavioral flows, conditions, and exceptions |
| Software Design | Translate understanding into software design | Aggregates, Bounded Contexts, services, integrations, and technical decisions | Model hypotheses and design requiring validation |

### 7.1. Big Picture EventStorming

Big Picture is suitable when the team does not yet share an understanding of the whole domain or a large process. Participants put events up first, then group them by time and topic.

The goal is not to describe every data field or endpoint. The team needs to identify business capabilities, handoff points, and major hotspots. From there, they can define scopes needing deeper exploration.

### 7.2. Process Modeling EventStorming

Process Modeling focuses on a specific flow. After having events, the team adds commands, actors, policies, read models, and external systems. Success, failure, waiting, and manual handling branches are clarified.

This format is useful when the team needs to understand an exact process such as refunds, loan approval, or return order handling.

### 7.3. Software Design EventStorming

Software Design goes deeper into design decisions. The team discusses Aggregates, invariants, Bounded Contexts, integration boundaries, and component responsibilities.

At this level, developers and architects participate more deeply while still needing domain experts to confirm meanings and rules. The goal is to produce a design that can be validated against agreed scenarios.

## 8. Role of the Facilitator and Maintaining Workshop Quality

The facilitator keeps the workshop focused on its goal and prevents a few people from dominating it. A good facilitator:

- Explains how to write Domain Events, Commands, and other note types.
- Encourages everyone to write notes themselves rather than just speaking for someone else to write.
- Asks clarifying questions when terminology is ambiguous or two notes seem contradictory.
- Separates questions needing immediate decisions from questions needing further research.
- Keeps hotspots visible until an answer or an owner is assigned.
- Reminds the group to return to the goal when discussion goes too deep into technical details.
- Summarizes what has been agreed upon and what remains a hypothesis.

The facilitator should not force consensus just to finish the diagram. A clearly recorded disagreement is more useful than a hasty decision without basis.

### 8.1. Time Management

A session can be divided into segments:

1. Introduce the goal, scope, and conventions.
2. Write independent events.
3. Arrange events and discuss ordering.
4. Add commands, actors, policies, and external systems.
5. Analyze exceptions, hotspots, and dependencies.
6. Summarize results, decisions, and follow-up tasks.

There is no need to fix strict durations for each part. If the team uncovers many unclear points, the facilitator should spend time defining questions and owners rather than forcing the map to look complete at all costs.

### 8.2. Working with Disagreements

When two people describe a process differently, do not rush to pick one side. Ask:

- Are the two people talking about the same case or two different cases?
- Does the process vary by customer type, sales channel, or region?
- Is one person describing the official process while the other describes how it is handled in practice?
- Are there undocumented exceptions or manual steps?

If both flows exist, represent both and find the branching condition. If there is no evidence yet, write a hotspot and assign someone to verify it. This avoids turning personal opinion into a system rule.

## 9. Common Mistakes

**Starting with technical solutions.** If the team debates Kafka, REST, databases, or microservices before understanding business events, the workshop easily turns into an ungrounded architecture design session. Explore what happens and why first.

**Recording only successful events.** Real processes have rejections, timeouts, cancellations, retries, and manual handling. Leaving them out prevents the model from reflecting how the business operates.

**Confusing Command with Domain Event.** `PlaceOrder` is a request to place an order; `OrderPlaced` is the event that the order has been placed. A command can fail; an event appears only when the occurrence actually happens.

**Using overly generic event names.** `Updated`, `Processed`, or `Completed` do not convey business meaning. Name events after what actually happened.

**Putting every technical change onto the map.** Not every log entry, column update, or metric emission is a Domain Event. Only record occurrences meaningful to the business or needed to understand the flow.

**Letting one person control the whole map.** When only the facilitator or architect writes, knowledge from operational staff can be lost. Let participants contribute and edit notes directly.

**Trying to resolve every question in one session.** Some issues require data, system inspection, or an authorized person. Record a hotspot, assign ownership, and proceed once information is available.

**Treating the map as a complete, immutable document.** Processes change with policies, products, and operations. The map needs to be revisited when significant changes occur.

**Deducing Bounded Contexts solely from event clusters.** Event clusters suggest where distinct models or responsibilities may exist, but language, rules, and ownership must be checked before defining boundaries.

**Treating EventStorming as a commitment to use Event Sourcing.** EventStorming is a discovery method; storage architecture is chosen later based on actual requirements.

## 10. Checklist for Evaluating EventStorming Outcomes

After the workshop, the team can use the following questions to assess the map's quality.

**Scope and Events**

- Are the goal and boundaries of the explored flow clear?
- Do Domain Events express business occurrences that have happened?
- Are event names specific enough for experts to understand and confirm?
- Does the timeline accurately reflect sequence, branches, and parallel points?

**Actions and Rules**

- Do Commands distinguish intent from actual outcome?
- Is the Actor or component initiating each action clear?
- Are Policies connecting events to subsequent actions described?
- Are acceptance conditions and rejection branches represented?
- Do Read Models indicate what information Actors need to decide?

**Dependencies and Unclear Issues**

- Are External Systems and interaction points marked?
- Have timeouts, retries, repeated execution, and critical manual steps been considered?
- Do Hotspots include content, an owner, and a verification plan?
- Are terms or processes still under disagreement recorded?

**DDD Outcomes**

- Do event groups suggest clear models and responsibilities?
- Have invariants and Aggregates needing deeper exploration been identified?
- Are proposed Bounded Contexts grounded in language, rules, and ownership?
- Are contracts between contexts defined at the necessary level?
- Have domain experts confirmed the summary?

## 11. Conclusion

EventStorming helps domain experts and the development team explore processes together using meaningful events, actions leading to events, actors, policies, read information, and external systems. Arranging notes chronologically makes gaps, exceptions, and disagreements visible.

The greatest value of the workshop is creating shared, verifiable understanding. From that map, the team can continue exploring Entities, Aggregates, Domain Events, Bounded Contexts, and integration contracts. Start with a concrete business scope, invite people who understand the real work, capture failure branches as well, and keep unresolved questions visible. When processes or policies change, return to the map to update the model alongside those responsible.
