# From the Big Picture to Designing a Specific Process

In Domain-Driven Design (DDD), a team needs to understand how the business operates before deciding on software models and structure. A single requirement usually shows only one part of the story. To understand fully, the team needs to see the events that happened, the person or system that produced them, the decisions leading to subsequent actions, the rules governing the process, and the points where the business still lacks consensus.

**EventStorming** is a visual collaboration technique that helps multiple roles explore a business domain together by arranging domain events on a shared canvas. The team can start from the big picture of a domain, identify complex areas and important boundaries, and then select a specific process to analyze in depth and arrive at concrete software design decisions.

This progression typically moves across three levels: **Big Picture** to understand the overall landscape, **Process Modeling** to explore a specific process, and **Software Design** to turn understanding into implementable models and designs. These levels relate to one another, yet they are not a rigid formula. The team can return to the big picture whenever new information changes how the domain is understood.

## 1. What Does EventStorming Help the Team See?

EventStorming was developed by Alberto Brandolini. It is a workshop using visual notes—commonly multi-colored sticky notes placed on a wall or large board—to explore how a business domain operates. Participants recount events, actions, decisions, and interactions together rather than merely reading a pre-written requirements document.

The centerpiece of EventStorming is the **domain event**: a meaningful business occurrence that has happened. Domain events are usually phrased in the past tense, such as:

- Order has been confirmed.
- Warehouse has completed picking.
- Payment has been recorded.
- Refund request has been approved.
- Contract has expired.

An event describes what has happened and is no longer a pending intent waiting to execute. From the events, the team works backward to ask what triggered them, who performed them, what conditions were checked, and which system or department needs to react.

EventStorming is useful because it:

- Creates a shared picture that domain experts, operations staff, product owners, architects, developers, and testers can discuss together.
- Exposes omitted steps, exceptional cases, implicit rules, and differences in interpretation.
- Shows at which moments departments and systems depend on one another.
- Helps identify complex areas, bottlenecks, responsibility boundaries, and candidate bounded contexts.
- Produces realistic inputs for process modeling, domain model design, and testing.

EventStorming does not automatically produce a correct domain model. The quality of outcomes depends on who participates, the questions asked, the ability to verify information, and how the team interprets what was discovered.

## 2. Three Levels of Discovery: Big Picture, Process Modeling, and Software Design

### 2.1. Big Picture: Exploring the Overall Landscape

Big Picture EventStorming aims to understand a broad business domain, such as the entire purchasing journey, insurance claims handling, or patient intake process. The team does not yet need to decide on classes, databases, or microservices. The goal is to see major events, workflows, participating departments, and unclear areas.

At this level, participants usually begin by writing down the domain events they know, placing them on a relative timeline, and rearranging them together to reflect real sequence. Events may run in parallel, repeat, be cancelled, or follow exception branches. The timeline is a discovery tool, not an assertion that every process is linear.

Big Picture typically helps the team answer:

- Which event starts the business process, and which outcomes end it?
- What important events happen between those milestones?
- Which departments, roles, or systems participate?
- What parallel processes or dependencies exist?
- Which terms are being used with different meanings?
- Which areas have significant debate, exceptions, or risk?
- Which responsibility boundaries might become candidate bounded contexts?

The outcome of Big Picture is a shared picture and a list of questions to dig deeper into. It is not yet a final system architecture diagram.

### 2.2. Process Modeling: Exploring a Specific Process in Depth

Once the big picture is in place, the team picks a high-value or notably complex business flow for deep analysis. For example, in the purchasing journey, the team might choose the order confirmation, payment processing, and shipping preparation process.

At this level, the team adds elements that explain why events happen:

- **Command:** an intent or request to perform an action, e.g., `ConfirmOrder`.
- **Actor:** a person, role, or system sending a command, e.g., customer or sales clerk.
- **Policy:** a rule or automated reaction when an event occurs, e.g., when payment succeeds, request the warehouse to prepare goods.
- **Read model:** information read for a user or process to make a decision, e.g., an order status screen.
- **External system:** an external system involved, e.g., a payment gateway or shipping service.
- **Hotspot:** an unclear point, conflict, assumption, or issue requiring verification.

The team examines each step, condition, error branch, and outcome. A process may contain many commands leading to many events; an event may also trigger multiple policies or downstream processes.

### 2.3. Software Design: Moving from Process to Software Design

When the team understands a business slice deeply enough, it can move to the software design level. The goal is to identify concepts, behaviors, invariants, responsibilities, and boundaries needed in the model.

Key questions include:

- Which concepts need distinct identity and lifecycle to become entities?
- Which values are defined by their attributes and can become value objects?
- Which objects need protection within the same consistency boundary of an aggregate?
- Which behaviors must an aggregate root expose to protect invariants?
- Which processes need an application service to coordinate?
- What data is retrieved via a repository?
- Which events need to be published as domain events?
- Which rules belong to the current context, and what information needs to be exchanged across contexts?

Software Design does not mean turning every sticky note into a class. The team must interpret findings through a domain model, verify them with experts, and test whether the design properly protects the rules.

## 3. Preparing an EventStorming Session

An effective workshop starts with a clear scope and the right participants.

### 3.1. Choosing Goals and Scope

The facilitator needs to state the problem the team wants to explore. Too broad a scope makes it hard for participants to reach outcomes; too narrow a scope can miss important dependencies.

Example goals:

- Explore the journey from when a customer places an order to when they receive the goods.
- Understand why orders are put on hold before confirmation.
- Clarify payment failure and retry scenarios.
- Identify the steps when a customer requests cancellation or a return.

The goal should be specific enough for participants to know what kind of story to tell, while leaving room for unexpected discoveries.

### 3.2. Inviting the Right Participants

Invite people who understand the real work, people authorized to explain or confirm policies, and people who will design or build the software. Depending on scope, attendees may include:

- Domain experts and frontline operations staff.
- Process managers or policy decision-makers.
- Product owners or representatives of product needs.
- Developers, architects, and business analysts.
- Testers, operators, or representatives of integrated systems.
- Workshop facilitator and a note-taker tracking points needing verification.

Participants must feel empowered to contribute to the canvas. If only managers describe the process while frontline handlers are absent, real-world exceptions and manual steps may be missed. If only the technical team attends, the model easily becomes dominated by implementation assumptions.

### 3.3. Preparing Space and Materials

EventStorming usually uses a wall or board wide enough for everyone to view together. Multi-colored sticky notes, readable markers, and room to move notes around make collaboration smooth. Online tools can replace physical boards for remote teams, provided they allow everyone to add, move, and annotate notes together.

Colors are typically used per common convention, though execution can vary by team and workshop type. The facilitator needs to explain the legend before starting, avoiding treating colors as a mandatory technical standard.

A common convention:

| Note Color | Element | How to Phrase |
| --- | --- | --- |
| Orange | Domain event | What happened, usually written in past tense |
| Blue | Command | Action or request to be executed |
| Yellow | Actor | Person or role sending a command |
| Lilac / Light Purple | Policy | Rule or reaction when an event occurs |
| Green | Read model | Information read to make a decision |
| Pink | Hotspot | Question, conflict, assumption, or unclear issue |
| Additional notes | External system, aggregate, or boundary | May use dedicated colors per the team's legend |

Do not use colors as a substitute for definitions. An event still must describe an occurrence that happened; a command still expresses an intent. If the team chooses different colors, simply align and document the meanings clearly.

### 3.4. Agreeing on Working Rules

Before starting, the facilitator should align on:

- Write one idea per sticky note.
- Write concisely, legibly, and in business language.
- Accept multiple phrasings initially; standardize after understanding meanings.
- Do not debate too long on an unclear point; mark a hotspot and move on.
- Do not rush into designing classes, databases, or APIs while exploring the process.
- Encourage participants to move and edit notes as new information surfaces.
- Separate confirmed facts, assumptions, and open questions.

## 4. First Step: Creating a Big Picture from Domain Events

### Step 1: Write Business Events

Each participant writes down important events they know within the chosen scope. An event should be phrased as something that has happened, is meaningful to the business, and can be verified.

Examples for the purchasing journey:

- Customer submitted an order request.
- Order has been confirmed.
- Payment has been accepted.
- Warehouse started picking items.
- Goods have been packed.
- Order has been handed over to the carrier.
- Customer received the goods.

Avoid writing events as imperatives like "Confirm order" or "Deliver goods". Those are intents or actions; an event must state what happened, e.g., "Order has been confirmed".

### Step 2: Arrange Chronologically

Together, the team places events on a timeline from left to right following business progression. Absolute precision is not needed at first. When discovering an event happens before or after another, the team moves the note and explains why.

If there are multiple branches, let them diverge. For example, payment succeeded and payment failed are two different outcomes; an order might be reprocessed after payment fails. An event can happen multiple times or not happen in every case.

### Step 3: Include Exceptions and Alternative Paths

Ask about cancellations, rejections, stockouts, wrong addresses, late payments, failed deliveries, and refunds. Alternative paths often reveal core rules and dependency points.

For example, if an order is confirmed yet payment is declined, does the order continue to exist? Can the customer retry? Is the warehouse allowed to start picking? The answers can significantly reshape the model.

### Step 4: Identify Hotspots

When there is disagreement or missing information, write a concrete question. Examples:

- "At what moment is an order considered confirmed?"
- "Is shipping allowed before payment?"
- "Who has authority to cancel after the warehouse has packed the goods?"
- "Can one payment be allocated across multiple orders?"

Hotspots help the team see incomplete knowledge. They are not a flaw of the workshop; they are valuable output for further verification.

### Step 5: Spot Business Areas and Boundaries

Observe clusters of events with distinct language, responsibilities, or rules. One group of events centers around sales, another around payment, warehouse, or shipping. These can be signals for exploring subdomains and bounded contexts.

However, do not conclude that every event cluster is a bounded context or every department corresponds to a context. Model ownership, invariants, rate of change, and how parts coordinate must also be checked.

## 5. Selecting a Specific Process from the Big Picture

Once the overall landscape exists, the team needs to pick a slice important enough to analyze in depth. Prioritize processes with many hotspots, direct impact on customer value, complex rules, or frequent operational errors.

For example, within the purchasing journey, the team picks the **order confirmation and shipping preparation** process. Scope starts when the customer submits an order request and ends when the warehouse hands the parcel over to the carrier. Post-delivery refund processes can be noted as related areas without going deep in this session.

When selecting a slice, define:

- Starting event and expected outcomes.
- Participating actors and systems.
- Related bounded contexts.
- Rules or hotspots needing answers.
- What is out of scope to keep the workshop from expanding indefinitely.

The slice should be small enough to discuss down to behaviors and rules, yet broad enough not to miss an important dependency.

## 6. Process Modeling: Adding Commands, Actors, and Policies

### 6.1. Finding Commands Leading to Events

For each domain event, ask: "What caused this event to happen?". The answer is usually a command. A command expresses a request or intent, typically using an imperative verb, e.g., `SubmitOrder`, `ConfirmOrder`, or `ReserveStock`.

Examples:

| Command | Possible Events |
| --- | --- |
| `SubmitOrder` | `OrderSubmitted` or `OrderSubmissionRejected` |
| `ConfirmOrder` | `OrderConfirmed` or `OrderConfirmationFailed` |
| `CapturePayment` | `PaymentCaptured` or `PaymentCaptureFailed` |
| `ReserveStock` | `StockReserved` or `StockReservationRejected` |
| `CreatePickingTask` | `PickingTaskCreated` or `PickingTaskCreationFailed` |

A command does not guarantee a successful event. It may be rejected due to unmet conditions, invalid data, or another overriding rule. The team needs to record failure outcomes when they are meaningful to the business.

### 6.2. Identifying Actors

An actor is the person or role initiating a command. An actor can be a customer, employee, manager, or automated system. Identifying actors clarifies permissions and the origin of actions.

For instance, `CancelOrder` might be sent by the customer before a self-cancel cutoff, by a support agent after verifying a request, or by an automated policy when a payment window expires. These cases may require different authorization rules.

### 6.3. Finding Policies Between Events and Commands

A policy describes a reaction or rule triggered when an event occurs. For example: "When payment is accepted, ask the warehouse to create a picking task." A policy is often phrased as "When X happens, if condition Y holds, send command Z".

One event can trigger multiple policies. For instance, `OrderConfirmed` might trigger requests to reserve stock, create a receivable, and notify the customer. Conversely, one policy might require multiple conditions or events before sending the next command.

Not every policy is logic inside the domain model. Some policies belong to application workflows or cross-context orchestration. The team needs to determine rule ownership based on business meaning and chosen boundaries.

### 6.4. Adding Read Models and External Systems

A read model represents information an actor needs to view to make a decision. For example, a salesperson may view order status, credit check results, and stock availability before confirming. A read model can aggregate data from multiple sources and is not necessarily an entity in the domain model.

An external system is a system outside the boundary being analyzed that participates in the process. Examples include a payment gateway, address validation service, or shipping carrier. The team needs to mark clearly which parts are the internal context's responsibility and which depend on external outcomes.

## 7. Complete Example: From Big Picture to Order Confirmation Process

Suppose an online store has a journey from when a customer submits an order request until the order is handed over to the carrier.

### 7.1. Big Picture

The main domain events can be arranged as follows:

```text
Customer submitted order request
          |
          v
Order has been recorded
          |
          v
Order has been validated
          |
          +------------------------+
          |                        |
          v                        v
Order meets criteria         Order is rejected
          |                        |
          v                        v
Payment has been             Customer is notified
accepted / or failed
          |
          v
Warehouse reserved stock
          |
          v
Picking task has been created
          |
          v
Goods picked and packed
          |
          v
Parcel handed over to carrier
```

This is a condensed picture. Real life may include cash on delivery, reserving stock before payment, multiple warehouses, partial delivery, or handling out-of-stock orders. Those cases must be added if within the workshop's scope.

### 7.2. Analyzing a Process Segment

The team selects the segment from when the order is recorded until the warehouse receives the picking request. After consulting experts, the team agrees on these illustrative steps:

1. Customer sends command `SubmitOrder`.
2. Sales context validates details and emits `OrderSubmitted` if the request is recorded.
3. Policy checks sales conditions and requests payment or credit approval.
4. Payment gateway returns result; payment context emits `PaymentCaptured` or `PaymentCaptureFailed`.
5. When confirmation conditions are satisfied, sales context receives command `ConfirmOrder` and emits `OrderConfirmed`.
6. Orchestration policy sends `ReserveStock` to warehouse context.
7. Warehouse emits `StockReserved` or `StockReservationRejected`.
8. If reservation succeeds, warehouse creates `PickingTask` and emits `PickingTaskCreated`.

This is a sample policy. A business might allow confirming an order before payment, use store credit, or reserve stock at a different point. EventStorming helps the team discover the actual policy rather than treating the sequence above as a universal standard.

### 7.3. Command, Policy, and Event Diagram

```mermaid
flowchart TD
    A[Customer] --> B[SubmitOrder]
    B --> C{Validate request}
    C -->|Valid| D[OrderSubmitted]
    C -->|Invalid| E[OrderSubmissionRejected]
    D --> F[Policy: check payment conditions]
    F --> G[CapturePayment]
    G --> H{Payment gateway result}
    H -->|Succeeded| I[PaymentCaptured]
    H -->|Failed| J[PaymentCaptureFailed]
    I --> K[ConfirmOrder]
    K --> L[OrderConfirmed]
    L --> M[Policy: request stock reservation]
    M --> N[ReserveStock]
    N --> O{Warehouse processes}
    O -->|Sufficient stock| P[StockReserved]
    O -->|Insufficient| Q[StockReservationRejected]
    P --> R[CreatePickingTask]
    R --> S[PickingTaskCreated]
```

The diagram illustrates one possible flow. It does not show every branch, timeout, retry, or compensation step. Those details need to be explored if they affect process correctness.

### 7.4. Identifying Hotspots and Questions to Answer

In this example, the team may uncover questions:

- If payment succeeds yet stock reservation fails, how is the money handled?
- Does a stock reservation expire, and who is responsible for releasing it?
- Can one order be split across multiple warehouses?
- If the customer submits a cancellation request while payment is processing, which outcome takes precedence?
- Is `OrderConfirmed` emitted before or after the warehouse successfully reserves stock?
- Can staff manually confirm an order when the payment gateway is temporarily unavailable?

Each question can affect the model, event order, policies, and responsibilities across contexts. The facilitator needs to record who can verify them and which decisions remain open.

## 8. From Process Modeling to Software Design

Once the process is understood deeply enough, the team can pick a part to design. Consider the following decisions in the sales example.

### 8.1. Identifying Entities and Value Objects

`Order` has its own identity and lifecycle, so it can be an entity. `Money`, shipping address, or `OrderLineId` can be value objects if defined by their values and corresponding rules. `PickingTask` can be a separate entity in the warehouse context.

Do not create an entity merely because a sticky note has a noun name. The team must determine whether the object has a stable identity that needs tracking over time. Similarly, a value object must have clear meaning and value rules.

### 8.2. Defining Aggregates and Invariants

Suppose the sales context needs to guarantee:

- A cancelled order cannot be confirmed.
- Order total must be computed from line items and applied pricing policies.
- State transitions are only allowed under agreed conditions.

The team can consider `Order` as an aggregate root protecting order-related invariants. Do not pull inventory, payment, and shipping into the same aggregate merely because they participate in the purchasing journey. Each context can protect its own invariants and coordinate via events or orchestration workflows.

### 8.3. Defining Application Services and Domain Behavior

An application service can coordinate the `ConfirmOrder` command: load the aggregate, invoke domain behavior, persist changes, and emit events according to the application's mechanism. Rules deciding whether an order can be confirmed should reside in the domain model or an appropriate domain service.

Illustrative example:

```java
public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public void confirm(ConfirmationPolicy policy) {
        if (status != OrderStatus.SUBMITTED) {
            throw new IllegalStateException(
                    "Only submitted orders can be confirmed"
            );
        }

        if (!policy.canConfirm(this)) {
            throw new OrderCannotBeConfirmedException(id);
        }

        status = OrderStatus.CONFIRMED;
        // Record domain event OrderConfirmed.
    }
}
```

This is a sketch illustrating where behavior and invariants live. In a real design, the team needs to define how policies are represented, how events are recorded, how concurrency is handled, and valid states alongside domain experts.

### 8.4. Choosing Repositories and Read Models

A repository can provide loading and saving of the `Order` aggregate by identity. A read model for an order tracking screen can aggregate statuses from sales, payment, and warehouse. A read model is not necessarily a full copy of an aggregate and should not be used to enforce invariants in place of the domain model.

### 8.5. Defining Domain Events and Integration

`OrderConfirmed` is a business event that occurred inside the sales context. `StockReserved` and `PickingTaskCreated` belong to the language of the warehouse context. When exchanging information, both sides need an event contract and handling for failures, duplicates, or out-of-order delivery.

The team also needs to decide which events are internal domain events, which are published externally, and what information needs translation at bounded context boundaries. Not every internal event must become an integration message.

## 9. From Workshop Outcomes to Documentation and Development Work

EventStorming only has lasting value if discoveries are converted into actionable decisions. After the workshop, the team should summarize:

- The Big Picture landscape and explored scope.
- Confirmed domain events and main flows.
- Commands, actors, policies, read models, and external systems for the specific process.
- Open hotspots, verification owners, and deadlines for decisions.
- Terms and definitions belonging to each bounded context.
- Candidate entities, value objects, aggregates, repositories, and domain events for further analysis.
- Relationships between contexts and relevant integration contracts.
- Business scenarios that can become acceptance criteria or tests.

There is no need to turn the entire board into lengthy documentation. Preserve information that helps the team understand the model, explain decisions, and continue work. Workshop photos can be useful, provided they include legends and records of confirmed decisions.

The development team can turn scenarios into acceptance tests, for example:

```text
Given: Order has been submitted and payment has been accepted
When: Order confirmation policy executes
Then: Order is confirmed
And: Stock reservation request is sent to the warehouse context
```

Another example testing a failure branch:

```text
Given: Payment was accepted yet warehouse lacks sufficient stock
When: Stock reservation request is rejected
Then: Process must transition to the shortage-handling policy
And: Must not silently treat the order as ready to ship
```

Specific conditions must be verified by domain experts. Tests help protect shared understanding and detect when models or policies change.

## 10. Role of the Facilitator and Keeping the Workshop Effective

The facilitator helps the team maintain goal, pace, and discussion quality. They do not need to be the foremost domain expert or architecture decision-maker. Their primary job is enabling knowledge from multiple people to surface and be examined.

The facilitator should:

- Restate scope and goal when discussion drifts too far.
- Encourage everyone to write events before debating implementation.
- Ask "what happened?" when sticky notes are written as commands or intents.
- Ask "who or what triggered this action?" to uncover actors and policies.
- Mark disagreements and assumptions with hotspots.
- Seek concrete examples to test general statements.
- Invite frontline operators to explain exceptions and rare cases.
- Summarize decisions, open questions, and owners after each part.

Common issues that reduce workshop effectiveness:

| Issue | How to Handle |
| --- | --- |
| One person speaks for all departments | Invite representatives from relevant roles to tell real scenarios |
| Team debates classes and databases too early | Return to events, commands, actors, and business rules |
| Only the happy path is recorded | Ask about failures, cancellations, retries, refunds, and exceptions |
| Every sticky note is treated as fact | Distinguish confirmed facts, assumptions, and open questions |
| Timeline is forced into a linear chain | Show branches, parallelism, loops, and join points |
| Workshop leaves no output afterward | Assign someone to summarize events, hotspots, terms, and decisions |
| Colors are treated as rigid standards | Explain the legend and allow adjustments fitting the team |

## 11. Common Mistakes When Moving from Big Picture to Design

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Starting with a list of features or classes | Misses real events, decisions, and rules | Start with business stories and domain events |
| Treating Big Picture as a complete process diagram | Misses branches, exceptions, and recurring events | Use the big picture to raise questions, then drill into a slice |
| Confusing command with event | Model fails to separate intent from occurred fact | Use imperative verbs for commands, past tense for events |
| Turning every sticky note into a class | Domain model bloats and lacks structure | Group events by concepts, behaviors, and invariants |
| Assuming every policy is a domain service | Misplaces responsibility between domain and application | Determine whether the policy is a domain rule or process orchestration |
| Treating sticky note colors as mandatory standards | Formality debates replace meaning | Agree on a legend suited to the workshop |
| Skipping hotspots to finish the diagram | Wrong assumptions enter the design | Keep an open question list and verify before major decisions |
| Failing to revisit Big Picture upon new discoveries | Specific process becomes detached from domain context | Update the overall picture as understanding evolves |

## 12. Practical Principles

When using EventStorming to move from the big picture to designing a specific process, the team should uphold these principles:

- **Start from business events.** Focus on what happened and why it matters, then find commands, actors, and policies.
- **Invite people who know the actual work.** Operational staff and expert knowledge help test the technical team's assumptions.
- **Move from broad to deep.** Use Big Picture to spot important areas, then pick a targeted slice for Process Modeling.
- **Do not force processes to be linear.** Preserve branches, parallel events, loops, failures, and compensation workflows when meaningful.
- **Distinguish facts, intents, and rules.** Events describe what happened; commands express requests; policies describe reactions or conditions.
- **Keep hotspots visible.** Unclear points are inputs for discovery and verification, not things to hide.
- **Design only after understanding rules.** Entities, value objects, aggregates, and repositories should emerge from a validated business model.
- **Keep bounded context boundaries clear.** Each context owns its language and invariants; integrate via meaningful contracts.
- **Turn discoveries into tests and decisions.** Save examples, rules, and open questions so workshop outputs remain useful.
- **Treat the model as evolving.** Return to the diagrams and adjust when new insights emerge or policies change.

EventStorming helps teams transition from fragmented understandings to a shared business picture. Big Picture shows the landscape and areas needing exploration; Process Modeling explains a specific process via commands, events, actors, policies, and branches; Software Design translates verified discoveries into software models and structure. When these three levels are connected through dialogue and validation, the design has a clearer business basis and adapts more easily as the organization changes.

## 13. Self-Check Questions

1. What is EventStorming, and why are domain events an important starting point for this technique?
2. Distinguish the goals of Big Picture, Process Modeling, and Software Design.
3. Why are domain events usually phrased in the past tense, while commands are phrased as action requests?
4. What does a hotspot signify, and how should a team handle it during a workshop?
5. Why should you not conclude that every event cluster is a bounded context or every department corresponds to one context?
6. How do actors and policies help explain a specific process?
7. In what purpose does a read model differ from a domain entity?
8. Describe a process with success, failure, and retry branches; identify the corresponding events, commands, and policies.
9. From an explored process, what criteria can a team use to propose entities, value objects, and aggregates?
10. Why should you not turn every sticky note into a class or assume every event must be published to other systems?
11. What must a facilitator do to ensure differing viewpoints are recorded and validated?
12. Choose a process in a domain you know, sketch a Big Picture, select a slice for Process Modeling, and propose Software Design decisions to verify.
