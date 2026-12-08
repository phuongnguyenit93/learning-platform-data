# Maintaining Regular Dialogue with Domain Experts

Domain-Driven Design (DDD) starts with understanding the business domain. The development team needs to know what goals the organization is trying to achieve, who makes decisions, what rules govern the work, and what exceptions commonly occur. This understanding cannot be fully inferred from table names, APIs, or pre-written requirement documents. It must be discovered and validated through dialogue with the people who genuinely understand the work.

Dialogue with domain experts is not an interview that takes place at the start of a project and ends once a document is signed off. Rules change, markets shift, staff discover new exceptions, and the software model itself exposes questions nobody had previously asked. Therefore, DDD requires a continuous exchange cycle: observing examples together, asking questions, building the model, testing the model against real-world scenarios, and updating shared understanding when new evidence emerges.

This lesson presents how to establish a sustainable collaboration rhythm between the development team and domain experts—from preparing sessions, discovering a shared language, validating rules, and recording decisions to maintaining living documentation. The goal is to ensure the software model accurately reflects how the organization operates and can evolve as business understanding changes.

After this lesson, learners will be able to:

- explain why dialogue with experts must take place throughout the development lifecycle;
- select the right participants based on the decisions and domain scope to be explored;
- prepare and facilitate discussion sessions using concrete examples;
- use Event Storming, Example Mapping, and Domain Storytelling for their intended purposes;
- detect ambiguous terms, homonyms with different meanings, and differences across Bounded Contexts;
- validate Entities, Value Objects, Aggregates, Domain Events, and business rules using real scenarios;
- record assumptions, decisions, open questions, and model changes;
- establish a feedback loop so that documentation and software reflect new understanding together.

## 1. Dialogue Is a Core Activity of DDD

DDD views the domain model as the result of collaboration between people who understand the business and people who build software. Domain experts know the goals, processes, exceptions, and how the organization trades off competing objectives. Developers know how to express those rules as a model, control consistency, and structure the system. Each side holds knowledge the other cannot replace on its own.

If the development team only receives requirements through documents or an intermediary, many details can be lost:

- A word is used with multiple meanings, yet the document records only one definition.
- A rule exists only in the experience of tenured staff.
- Exceptions are handled via manual workarounds and thus never appear in process diagrams.
- Two departments describe the same customer yet hold different rights and responsibilities.
- A legal condition or policy has its own effective date that the current system does not yet represent.

Dialogue helps uncover those gaps before they become assumptions in code.

### Dialogue Is Not Just for Gathering Requirements

A good conversation can change how the entire problem is understood. Developers propose an initial model; domain experts use real-world examples to confirm or refute it; both sides refine terms and rules. This is a discovery process, not a sign-off formality for a finished design.

~~~mermaid
flowchart LR
    A[Observe work and examples] --> B[Ask questions]
    B --> C[Shape language and model]
    C --> D[Test with real scenarios]
    D --> E{Expert confirms?}
    E -->|Yes| F[Record decision and apply]
    E -->|Not yet| B
    F --> G[Observe results in software]
    G --> A
~~~

A model is trustworthy only as long as it continues to explain real-world situations. If experts frequently have to say “that case isn’t how we actually do it,” the model needs to be revisited.

## 2. Choosing the Right Expert for the Right Question

No single person understands every aspect of a large domain. A salesperson may understand consulting and closing orders; a warehouse worker understands reserving and shipping stock; an accountant understands revenue recognition; a support agent understands complaints and refunds. Each person brings a different perspective and decision-making authority.

### Distinguishing Roles

| Role | Knowledge Typically Contributed | Questions to Clarify |
|---|---|---|
| Domain Expert | Rules, terminology, and decisions within an area | Who has the authority to confirm this rule? |
| End User / Operator | How day-to-day work actually happens | What do you actually do when this situation occurs? |
| Process Owner | Accountability and outcomes of the process | Who is accountable when the process fails? |
| Policy / Compliance Specialist | Policy, legal, and control constraints | Which rules are mandatory, and when do they take effect? |
| Product Owner / Business Analyst | Product goals, priorities, and scope | Which outcome delivers the highest value in this phase? |
| Developer / Domain Modeler | Modeling, consistency, and executability | Which context and object does this rule belong to? |
| Facilitator | Keeps the discussion focused and ensures all viewpoints are heard | Have we clearly identified what remains unagreed? |

One person may wear multiple hats, but never assume the person with the highest title understands every operational detail. When a question concerns actual day-to-day work, talk to the people doing the work directly. When a question concerns policy, involve someone with the authority to confirm it.

### Mapping Who Needs to Participate

For each topic, identify:

- Who performs the work?
- Who is accountable for the outcome?
- Who approves exceptions?
- Who is affected by the decision?
- Who owns the data or rules?
- Who can provide reliable historical examples?

For example, an order cancellation rule may require representatives from customer support, warehouse operations, payments, and the refund policy owner. If the team talks only with customer support, it may miss the moment when the warehouse has already handed off the package or when the payment has already been captured.

### Do Not Turn Experts into Approvers of Every Technical Detail

Domain experts need to confirm business meaning and policy. They do not need to approve class names, package structures, or repository implementations if those choices do not alter business rules. The development team is responsible for technical choices and must explain the business consequences whenever such a choice affects users or processes.

## 3. Maintaining a Dialogue Cadence Instead of a Single Kickoff

The collaboration cadence should match the complexity and rate of change of the domain. Some questions can be resolved in a single workshop; other rules only surface after a prototype exists or when users try a new flow.

A reference cadence:

| Cadence | Activity | Expected Outcome |
|---|---|---|
| Weekly or per iteration | Review new examples, unclear rules, and model changes | Questions are resolved before code drifts too far |
| Before a major capability | Workshop to explore processes and context boundaries | Business overview and key decisions |
| During development | Short check-ins when encountering cases the model does not explain | Fewer assumptions and clearer acceptance criteria |
| When policies change | Impact and effective-date confirmation session | Updated decisions recorded |
| After releasing a feature | Observe feedback, operational errors, and manual workarounds | Gaps detected between the model and reality |

This is a suggestion, not a rigid schedule. A team might hold weekly office hours, asynchronous daily Q&A, and monthly deep-dive workshops. What matters is that questions have a clear path to someone who can answer them, and decisions have a clear path back into the model, tests, and documentation.

### Raising Questions at the Right Time

Do not wait until the end of an iteration to ask about a rule that could change the design. When an ambiguity is discovered, record it immediately with:

- the observed situation;
- the question needing confirmation;
- which decision is blocked;
- who can answer it;
- when the answer is needed;
- the consequence of temporarily using an assumption.

Clear questions help experts prepare answers without having to read through code or technical documents.

## 4. Preparing a Goal-Oriented Session

A meeting should never start with “Could you describe the entire business?” Too broad a scope causes participants to share lots of information that the team struggles to turn into concrete decisions.

### Before the Session

The facilitator should prepare:

1. **Goal:** what needs to be understood or decided by the end of this session?
2. **Scope:** which process, role, or scenario will be discussed?
3. **Participants:** who has the right experience or authority?
4. **Examples:** one real completed transaction, one failed case, and one exception.
5. **Questions:** ambiguities or assumptions to verify.
6. **Artifacts:** a diagram, event list, model sketch, or acceptance example clear enough for everyone to look at together.
7. **Outputs:** decisions, open questions, owners, and due dates.

### Sample Agenda for a 60-Minute Session

| Duration | Activity |
|---:|---|
| 5 min | State the goal and scope |
| 10 min | Expert walks through one real scenario from start to finish |
| 15 min | Clarify decisions, conditions, and exceptions |
| 15 min | Collaboratively sketch the process, events, or model |
| 10 min | Test the model against a different scenario |
| 5 min | Recap conclusions, open questions, and owners |

If a topic requires deeper exploration, split it into multiple sessions with smaller goals. There is no need to force every decision into one meeting.

### Start from a Concrete Case

Instead of asking “How does the refund process work?”, ask:

- “Tell me about the most recent refund.”
- “Who requested the refund?”
- “What made the request eligible?”
- “Had the goods been delivered yet?”
- “Was the payment captured or only authorized?”
- “Who confirmed the refund amount?”
- “Are there cases where only a partial amount is refunded?”
- “At what point is the customer notified?”

A specific story usually reveals far more rules than a general description.

## 5. Asking to Discover Rules, Not Just Record Answers

Good questions open up scenarios and decisions. Closed questions can be useful for confirmation, but if used too early, respondents simply answer Yes/No without explaining the context.

### Question Categories to Use

| Category | Example |
|---|---|
| Process | What happens before and after this step? |
| Actors | Who initiates, who approves, and who is accountable? |
| Conditions | When is the action allowed or rejected? |
| Exceptions | When was the last time the process did not follow the usual path? |
| Time | What moment determines deadlines, effective dates, or cut-offs? |
| Data | Which values must remain immutable to explain the transaction? |
| Ownership | Who has the right to edit or confirm this information? |
| Boundaries | Does another department use this term with the same meaning? |
| Priority | If not every condition can be met, what matters most? |
| Evidence | Is there a record, example, or report demonstrating this case? |

### Using “What If…” Questions

Hypothetical questions test the resilience of rules:

- What if the customer requests cancellation after the warehouse has packed the order?
- What if payment is confirmed, but the response arrives late?
- What if part of the order has already been delivered—how does the refund policy apply?
- What if the customer changes the address after the shipping label has been created?
- What if two staff members handle the same request—who has the authority to decide?

The goal is not to invent every imaginable scenario. Choose cases that are likely to occur or carry significant impact.

### Asking About Reasons and Purpose

A rule described solely as “the system has to do it that way” may not be enough. Ask why:

- Is it required by law or contract?
- Is it due to a supplier limitation?
- Is it to reduce fraud risk?
- Is it a service policy?
- Is it due to current operational workflow?

Knowing the reason helps distinguish mandatory invariants from changeable conventions. It also helps the team assess impact when policies change.

## 6. Domain Storytelling and Event Storming

Domain Storytelling and Event Storming are two useful techniques for letting multiple roles look at the same process together. They do not replace dialogue; they create a shared surface that makes dialogue more concrete.

### Domain Storytelling

Participants tell a process from the perspective of actors:

- Who performs the action?
- What do they do?
- Which object do they act upon?
- What information is created or used?
- What happens next?

Example:

~~~text
Customer
   |
   | submits order request
   v
Salesperson
   |
   | checks sales conditions
   v
Order
   |
   | requests stock reservation
   v
Warehouse staff
   |
   | confirms reserved quantity
   v
Order is confirmed
~~~

After sketching, ask experts about exceptions: insufficient stock, customer changing the request, order held for review, or warehouse not responding.

### Event Storming

Event Storming typically starts with business events that have occurred, named in the past tense:

- OrderPlaced
- StockReserved
- PaymentAuthorized
- OrderConfirmed
- ShipmentDispatched
- RefundIssued

The group then explores the related commands, actors, policies, aggregates, and external systems.

~~~mermaid
flowchart LR
    A[Customer places order] --> B[OrderPlaced]
    B --> C[ReserveStock command]
    C --> D{Inventory decision}
    D -->|Available| E[StockReserved]
    D -->|Unavailable| F[StockReservationRejected]
    E --> G[RequestPayment command]
    G --> H[PaymentAuthorized]
    H --> I[OrderConfirmed]
~~~

This diagram is only an initial hypothesis. Experts must confirm whether payment occurs before or after stock reservation, how failed authorization is handled, and who is responsible for releasing the reservation.

### Using Colors or Notation to Separate Information Types

In a workshop, a convention can be agreed upon:

- Event: something that has happened.
- Command: a request to perform an action.
- Actor: the person or system initiating it.
- Policy: a rule that reacts to an event.
- Aggregate: where a group of invariants is protected.
- External system: a system outside the boundary under exploration.
- Hotspot: an unclear or debated point.

Colors only aid visual scanning. The real value lies in the questions and examples discussed at each hotspot.

## 7. Example Mapping: Validating Rules with Examples

Example Mapping works well when a user story or use case has many conditions. The group separates:

- **Story:** the goal or behavior under review.
- **Rules:** the rules governing the behavior.
- **Examples:** concrete situations proving how the rules apply.
- **Questions:** points not yet determined.

Example story: “A customer can cancel an order before it is handed over to the carrier.”

| Type | Content |
|---|---|
| Story | Cancel order |
| Rule 1 | An order not yet handed over to shipping can be requested for cancellation |
| Example | Order in PLACED status, no shipment created yet: can be cancelled |
| Rule 2 | An order already handed over to shipping requires a return process |
| Example | Shipment already DISPATCHED: normal cancellation action cannot be used |
| Rule 3 | If payment has already been collected, a refund request must be created |
| Example | Payment CAPTURED: OrderCancelled and RefundRequested may appear |
| Question | If only part of the items has been handed over, is it handled per line or for the whole order? |

If a story generates too many rules and unresolved questions, the story may be too broad or need a separate discovery session. Never turn every question into acceptance criteria by guessing the answer yourself.

### Examples Turn Vague Wording into Testable Rules

“Valid order” is an ambiguous phrase. Ask for examples:

- Is an order valid if one item is out of stock?
- Is an order valid if the address is unverified?
- Can an order with a pending payment be confirmed?
- Is an order with a zero total due to a voucher valid?

Each answer can reveal a rule, an exception, or a distinct concept in the model.

## 8. Building the Ubiquitous Language with Experts

Ubiquitous Language is the shared language used consistently across business discussions, the model, code, and documentation within a Bounded Context. It is not a glossary created in isolation by the development team and sent to experts for sign-off.

### Terms Must Be Confirmed with Examples

Suppose the group uses the phrase “confirmed order.” Experts might understand it as:

- the customer has confirmed placing the order;
- the warehouse has reserved enough stock;
- the payment has been authorized;
- a staff member has approved the order.

These four meanings lead to different states and events. Ask “What must be true before you call an order confirmed?” and “Can you give an example of a confirmed order that has not been paid yet?”

### The Glossary Must Record Context and Boundaries

| Term | Definition in Context | Example | Notes |
|---|---|---|---|
| Order | Purchase commitment managed by Sales | ORD-1001 created after checkout | Not synonymous with Shipment |
| Reservation | Quantity held by Inventory for a limited duration | 2 units held until 15:30 | Has its own lifecycle |
| Authorization | Amount approved for collection by the Payment provider | PAY-101 authorized | Not yet synonymous with captured |
| Capture | Amount recorded as collected | PaymentCaptured | Can occur after authorization |
| Dispatch | Goods handed over to the shipping carrier | ShipmentDispatched | Distinct from label creation |

A glossary should record:
- standard term;
- short definition;
- owning context;
- easily confused terms;
- examples and counterexamples;
- confirmer;
- update date if the definition changes.

### A Word Can Have Different Meanings in Different Contexts

There is no need to force the entire organization to use a single definition for every word. “Customer” in Sales may be the buyer and commercial profile; in Billing it may be the legal entity receiving invoices; in Support it may be the contact person. The Context Map should clarify the relationships and translations between models.

If a term is used differently, state its scope explicitly instead of crafting a generic definition that erases important differences.

### Do Not Confuse Words in Code with Ubiquitous Language

A class named `Customer` does not by itself prove the model has a shared language. What matters is that experts also understand and use that concept with the same meaning within the corresponding context. If code calls it “Fulfillment” while staff only understand “preparing for delivery,” the team should discuss whether those are the same concept or multiple distinct steps.

## 9. Dialogue to Explore Strategic Design

Conversations do more than clarify fields and rules of an entity. They also help identify Subdomains, Bounded Contexts, and the Context Map.

### Exploring Subdomains

Ask about business goals and capabilities:

- Which activities generate the organization’s primary value?
- Which capabilities create competitive differentiation?
- Which activities are necessary but can be bought or outsourced?
- Which activities have stable, standard rules?
- If this activity fails, what is the business impact?

The answers help distinguish Core, Supporting, and Generic Subdomains. Classification should not rely solely on department names or org charts.

### Exploring Bounded Contexts

Ask about consistency of language and models:

- Does a term share the same definition across teams?
- Who is responsible for changing rules?
- Are there different lifecycles for the same concept?
- Can one team change its model without approval from another team?
- What data is exchanged across boundaries and for what purpose?

The key indicator of a context is not just a separate service or database. It is the boundary within which a model and language have consistent meaning.

### Exploring the Context Map

When two contexts interact, ask:

- Which context is upstream and which is downstream?
- Who controls the integration contract?
- Must downstream conform to the upstream model?
- Is an Anti-Corruption Layer needed?
- Is there a shared Published Language?
- How are schema changes communicated and kept compatible?

Dialogue should focus on responsibility and decision authority. A diagram with arrows but without ownership and contracts is rarely enough to guide design.

## 10. Dialogue to Explore Tactical Design

Once context boundaries are clearer, continue discussions about concepts inside the model.

### Entity

Ask:

- What keeps this object the same object over time?
- When is the ID assigned?
- Can its name or attributes change while remaining the same entity?
- Who has the authority to create, modify, or end its lifecycle?

For example, an Order remains the same order when the shipping address changes. That suggests identity should not depend on the address.

### Value Object

Ask:

- Which attributes define this value?
- When are two values equal?
- Are there units, currencies, precision, or normalization rules?
- Can the value change after creation?

For example, `Money` requires both amount and currency; comparing amount alone is insufficient.

### Aggregate and Invariants

Ask:

- Which conditions must always hold true after an operation?
- Which updates must be controlled together?
- Who has the right to change state?
- Can temporary inconsistency between contexts be tolerated?
- Can a child object be modified independently?

For example, the total reserved quantity must not exceed sellable quantity. If Inventory is responsible for this invariant, Order should not directly mutate stock using a stale copy.

### Domain Event

Ask:

- Which occurrence has already happened and is no longer a pending request?
- Who needs to know about that occurrence?
- What data must the event carry so consumers understand it?
- Can the time of occurrence differ from the time of recording?
- Could duplicate or out-of-order events be emitted?

Event names should describe a past-tense fact, such as `StockReserved` or `PaymentCaptured`, rather than generic names like `UpdateStatus`.

## 11. Validating the Model with Real-World Scenarios

A model should not be approved just by looking at a diagram and saying “looks reasonable.” Bring the model back to concrete scenarios:

1. A normal case.
2. A boundary case.
3. A failure case.
4. An exception requiring human approval.
5. A case involving a policy change over time.

Example for stock reservation rules:

| Scenario | Validation Question |
|---|---|
| Sufficient stock | When does Inventory create the reservation? |
| Insufficient stock | Is partial reservation allowed or is the entire request rejected? |
| Reservation expires | Who detects and releases it? |
| Customer cancels order | Is the reservation released via command or allowed to expire automatically? |
| Two orders contend for the same item | Where is the invariant protected? |

If the model cannot answer a scenario, record the question. Do not fill the gap with an unowned assumption.

### Using Tests as a Dialogue Tool

Acceptance examples or domain tests can help experts give concrete feedback:

~~~text
Given Inventory has 5 sellable units
When two concurrent orders each request to reserve 4 units
Then total confirmed reserved quantity does not exceed 5
And at least one request must be rejected or only partially reserved
~~~

Experts confirm the business outcome; the development team determines the technical mechanism to protect the invariant. Tests make discussions repeatable as the model evolves.

## 12. Recording Decisions and Open Questions

Dialogue often generates more information than the team can decide immediately. Without recording it, the same questions will be debated again and temporary assumptions may be mistaken for facts.

### Decision Log

A decision log can have this structure:

| Field | Content |
|---|---|
| ID | Decision identifier |
| Date | Decision date |
| Context | Related Bounded Context |
| Question | Question to resolve |
| Decision | Confirmed decision |
| Rationale | Reason and evidence |
| Owner | Person with authority to confirm |
| Consequence | Impact on model, workflow, or integration |
| Review trigger | Event prompting reconsideration |

Example:

~~~text
Decision: ORD-DEC-014
Context: Order
Question: Can an order be cancelled after the shipment is dispatched?
Decision: Do not use the standard Cancel Order operation.
          Transition to a Return Request instead.
Rationale: Goods have already been handed over to the carrier.
Owner: Order Operations
Consequence: Order and Return have separate lifecycles.
Review trigger: Change in carrier contract.
~~~

The decision log should record both the rationale and revisit conditions. A decision may hold under current policy without being an eternal truth.

### Assumption Log

If no answer is available yet, record the assumption explicitly:

~~~text
ASSUMPTION: Reservation expires after 15 minutes.
STATUS: Not yet confirmed by Inventory Owner.
IMPACT: Checkout may show out-of-stock prematurely or hold stock too long.
OWNER TO CONFIRM: Inventory Operations.
REVIEW BY: Before completing the checkout flow.
~~~

An assumption must have a status and an owner. Once confirmed, convert it into a decision or rule. When disproven, update the model and related tests.

### Distinguishing Decisions, Assumptions, and Open Questions

- Decision: confirmed by a person with authority.
- Assumption: temporarily used to move forward without sufficient evidence yet.
- Open question: a question without an option yet or without a clear decision maker.
- Observation: something the team saw in real data or actual processes.

Do not label all of these as “requirements.” They carry different levels of certainty.

## 13. Living Documentation That Supports Dialogue

Documentation is useful when it helps everyone share understanding and inspect the model. Documentation cannot replace conversation, but it preserves the outcomes of conversation.

A lean documentation set may include:

| Artifact | Purpose | Typical Maintainer |
|---|---|---|
| Domain Glossary | Terms and definitions by context | Experts and modelers |
| Process Story / Workflow | How processes unfold through examples | Operators and facilitators |
| Event Catalog | Published business facts | Domain team |
| Context Map | Relationships between contexts | Architects and context owners |
| Decision Log | Decisions and rationale | Facilitator / decision owner |
| Assumption & Question Log | Unconfirmed items | Discovery lead |
| Example / Acceptance Criteria | Testable rules | Experts, testers, developers |
| Model Diagram | Entities, VOs, aggregates, and relationships | Domain team |

### Record Only What Is Needed

There is no need to write lengthy minutes after every meeting. Prioritize:
- new or changed definitions;
- impactful decisions;
- examples clarifying rules;
- unresolved questions;
- responsible owners and review dates.

A short note with an owner and status is more useful than a long document that nobody knows is still accurate.

### Linking Documentation to Code and Tests

Whenever possible, use stable IDs to link:
- decision IDs in pull requests or issues;
- event names in the Event Catalog;
- example IDs in acceptance tests;
- context names in package or service documentation.

Links let readers trace from a decision to the model, tests, and implementation. Avoid embedding excessive documentation in code comments if the content can be maintained in a single source with a clear owner.

## 14. Asynchronous Collaboration and Remote Work

Not every expert can attend workshops regularly. Asynchronous collaboration reduces calendar dependency, but it requires concise questions and artifacts that are easy to respond to.

A good feedback request should include:

- brief context;
- one primary question;
- a concrete example;
- options if already identified;
- consequences of each option;
- who needs to respond;
- deadline and reason for the deadline.

Example:

~~~text
Context:
The order has payment authorized, but Inventory has not yet confirmed stock reservation.

Question:
If sufficient stock cannot be reserved, should Payment be captured?

Scenarios:
- Inventory returns full quantity.
- Inventory rejects.
- Inventory times out, though a reservation may have been created.

Need confirmation on:
Business rule and compensating action for each case.

Confirmers:
Payment Owner and Inventory Owner.
~~~

### Do Not Use Chat as the Sole Source of Decisions

An answer in chat can easily get lost among threads. When a decision affects the model or integration, move the outcome into the decision log or official artifact and send the link back to experts for confirmation.

### Prepare Diagrams Readable by Non-Technical Stakeholders

Diagrams should use business names and avoid class or database details unless necessary. If experts cannot understand the diagram, it is a sign the team is using technical language rather than describing the work.

## 15. Handling Disagreements and Multiple Perspectives

Two experts can give different answers without either being wrong. They may work in two different contexts, handle two different customer segments, or look at two stages of the same process.

When disagreements arise:

1. record each interpretation in the speaker’s own terminology;
2. ask for concrete examples for each interpretation;
3. identify the context, role, and timing where it applies;
4. ask who has the authority to decide policy;
5. determine whether this is one shared rule or two context-specific rules;
6. record the decision and its consequences once confirmed by the authorized person.

Do not resolve disagreements by picking the higher-ranking person’s opinion without clarifying scope of responsibility. Nor should you force all teams to use the same model if their work genuinely differs.

### Separating Facts, Policies, and Preferences

Some disagreements stem from mixing three kinds of information:

- Observed fact: the shipment has been picked up by the carrier.
- Policy: after carrier pickup, the order cannot be cancelled via the standard flow.
- Preference: staff want a cancel button in the UI even when it requires exception handling.

Record each separately. Policy requires owner confirmation; preferences can serve as input to experience design.

## 16. Sustaining Dialogue Once the Model Is Deployed

Dialogue does not end when a feature is released. Production data and real behavior can reveal that the model does not yet fully reflect the domain.

Signals to bring back into discovery:

- users frequently keep notes outside the system;
- a manual workaround step keeps recurring;
- multiple support tickets ask about the same concept;
- staff have to edit data after a process completes;
- an event is published, but consumers do not understand its meaning;
- a new rule forces multiple contexts to change simultaneously;
- business reports do not match actual operations.

Do not treat these merely as bugs or UI requests. The model may be missing a state, a concept, a context boundary, or a policy.

### Post-Deployment Feedback Loop

~~~mermaid
flowchart TD
    A[Observe real usage] --> B[Collect examples and issues]
    B --> C[Discuss with operators]
    C --> D[Refine glossary and model]
    D --> E[Update examples and tests]
    E --> F[Change software]
    F --> A
~~~

This loop enables the software and business understanding to evolve together.

## 17. Workshop Example: Clarifying the Delivery Address Change Flow

### Context

A customer may request a delivery address change after placing an order. Involved groups include Customer Support, Order Operations, Warehouse, and Shipping.

### Step 1: Listen to a Real Story

An expert describes a case:
- customer places an order at 09:00;
- warehouse receives preparation request at 09:10;
- customer calls to change the address at 09:15;
- warehouse has not handed over the package yet;
- staff update the address and send a request to regenerate the shipping label.

### Step 2: Identify Events

The group records the facts:
- OrderPlaced
- FulfillmentRequested
- DeliveryAddressChangeRequested
- DeliveryAddressChangeApproved
- ShippingLabelVoided
- ShippingLabelCreated

### Step 3: Clarify Rules

| Rule | Example | Question to Confirm |
|---|---|---|
| Before warehouse processing | Address can be changed directly | Does the address need re-verification? |
| Label created but not dispatched | Old label may need to be voided | Who bears the label cost? |
| Dispatched | Address cannot change via standard flow | Can carrier redirect be requested? |
| Delivered | Address cannot change | Should a Return or Support Case be created? |

### Step 4: Discover Ownership

- Customer Context owns the profile address.
- Order Context owns the address snapshot chosen for the order.
- Warehouse/Fulfillment Context owns preparation status.
- Shipping Context owns the label and carrier handoff status.

When a customer changes an order’s address, Order Context must coordinate the request based on fulfillment state. It should not directly mutate label data inside Shipping Context.

### Step 5: Confirm Model and Events

A command could be `RequestDeliveryAddressChange`. If accepted, Order emits `DeliveryAddressChanged`. Fulfillment and Shipping react according to agreed contracts.

~~~mermaid
sequenceDiagram
    actor Customer
    participant Support as Customer Support
    participant Order as Order Context
    participant Fulfillment as Fulfillment Context
    participant Shipping as Shipping Context

    Customer->>Support: Request address change
    Support->>Order: RequestDeliveryAddressChange
    Order->>Fulfillment: Check fulfillment state
    Fulfillment-->>Order: NotDispatched
    Order->>Order: Approve and update order snapshot
    Order->>Shipping: Void old label / request new label
    Order-->>Support: Address change accepted
~~~

The diagram still needs expert validation: if Shipping rejects creating the new label after Order updated its snapshot, what is the compensating process? Is carrier capacity reservation needed? The workshop should record open questions rather than assuming every step always succeeds.

### Step 6: Save Decisions

The decision log records:
- the latest cutoff point allowing address changes;
- the decision owner for each state;
- which snapshot must be retained;
- which events are emitted;
- how failures in creating a new label are handled;
- the date or trigger to revisit the policy.

After the workshop, the team can create acceptance examples and tests for each branch. Experts review the examples before logic is implemented.

## 18. Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Interviewing experts only once | New rules and exceptions go undiscovered | Maintain dialogue cadence across discovery and iterations |
| Talking only to managers | Operational steps and exceptions are missed | Combine process owners and operators |
| Asking overly broad questions | Lots of information but few decisions | Start from a specific transaction |
| Asking only about the happy path | Model fails on real-world cases | Ask about errors, exceptions, and boundary cases |
| Using technical jargon with experts | Both sides think they agree while meanings differ | Use work language and examples |
| Forcing one definition across the entire org | Masks differences between Bounded Contexts | Record definitions per context and Context Map |
| Treating docs as an immutable source of truth | Documentation quickly becomes stale | Validate and update after each decision |
| Not recording assumptions | Temporary guesses become unchecked rules | Use an assumption log with owners and confirmation dates |
| Writing minutes with no actions | Questions get re-discussed repeatedly | Attach owners, due dates, and decisions |
| Letting developers decide policies alone | Code reflects technical guesswork | Route decisions back to the business owner |
| Waiting until everything is clear to model | Discovery drags on without feedback | Use hypothesis models tested with examples |
| Turning disagreements into personal debates | Misses context-based distinctions | Separate roles, scope, and evidence |
| Never revisiting after deployment | Model fails to learn from reality | Create an operational feedback loop |

## 19. An Applicable Collaboration Process

A collaboration cycle for a capability can follow these steps:

1. **Define the goal:** state the decision or process to understand.
2. **Select participants:** include appropriate operators, domain experts, and decision owners.
3. **Collect examples:** one normal case, one exception, and one failure.
4. **Narrate the process:** identify actors, actions, events, and data.
5. **Clarify language:** agree on terms within the context scope.
6. **Discover rules:** conditions, invariants, policies, timing, and ownership.
7. **Sketch the model:** entities, value objects, aggregates, events, or context boundaries where justified.
8. **Test with examples:** check the model against real and boundary scenarios.
9. **Record decisions:** distinguish decisions, assumptions, observations, and open questions.
10. **Apply to code/tests:** use the same language and examples in implementation.
11. **Review with experts:** confirm the model and observable behavior.
12. **Monitor post-deployment:** feed operational feedback back into discovery.

It is not necessary to finish every step in one session. This is an iterative loop that can run repeatedly as understanding deepens.

## 20. Checklist for an Effective Dialogue Cadence

### Before the Session

- [ ] Goal and scope are clearly written.
- [ ] Both practitioners and authorized confirmers are present.
- [ ] Real examples are included, not just ideal descriptions.
- [ ] Open questions and assumptions to check are listed.
- [ ] Artifacts used in the meeting are understandable to experts.
- [ ] Expected outputs are defined.

### During the Session

- [ ] Start from a concrete situation.
- [ ] Clarify actors, actions, events, and outcomes.
- [ ] Ask about conditions, exceptions, and reasons.
- [ ] Record terms and meanings by context.
- [ ] Distinguish facts, policies, assumptions, and preferences.
- [ ] Test the model with at least one alternate scenario.
- [ ] Flag unagreed points instead of guessing.

### After the Session

- [ ] Decisions have owners and rationale.
- [ ] Open questions have assignees and review dates.
- [ ] Glossary or model is updated.
- [ ] Acceptance examples or tests reflect confirmed rules.
- [ ] Participants have a chance to verify the recorded outcome.
- [ ] Changes affecting other contexts are communicated.
- [ ] A post-deployment review point is scheduled.

## Conclusion

Maintaining regular dialogue with domain experts keeps a DDD model grounded in organizational reality. Effective conversations begin with concrete examples, clarify actors, decisions, rules, and exceptions, and then collaboratively build a verifiable language and model. Event Storming, Domain Storytelling, and Example Mapping turn understanding into shared artifacts; glossaries, decision logs, and assumption logs preserve results without turning documentation into something static. When feedback from code and operations flows back into dialogue, Entities, Value Objects, Aggregates, Domain Events, and Bounded Context boundaries can evolve based on confirmed understanding rather than assumptions.
