# Event Storming as a Tool for Discovering Behaviors and Events

> **Topic:** Software Design Architecture System Architecture Microservices  
> **Knowledge branch:** Business Decomposition  
> **Focus:** Using Event Storming with domain experts to uncover what actually happens in a system, the causes of changes, operational rules, responsibility boundaries, and open questions before making architectural decisions.

## 1. Why Do We Need Event Storming?

When starting system design, development teams often ask right away: "What services should we have?", "Which database tables?", "Which APIs?". Such questions easily push technical models ahead of business understanding. A diagram containing only entities like `Order`, `Payment`, and `Inventory` does not show **what causes them to change state**, who makes decisions, or which exception cases cause the workflow to fail.

**Event Storming** is a collaborative workshop technique associated with Domain-Driven Design (DDD), in which participants describe the behavioral flow of a business domain through **events that have already happened**. People start from statements like "Order has been placed", "Payment has been declined", "Goods have been handed over". From that chain of events, the group traces commands, roles, policies, invariants, dependencies, and ambiguities.

The primary goal is **discovering and building shared understanding**. The results can inform designing a monolith, a modular monolith, or a microservices system. Putting many events on a wall **does not automatically mean** you must implement event sourcing, an event bus, or split each area into a microservice.

### After This Lesson, Learners Can

- Distinguish business domain events from commands, states, queries, and infrastructure signals.
- Prepare, facilitate, and interpret the results of an Event Storming workshop.
- Move from event sequences to business rules, hotspots, aggregates, candidate bounded contexts, and inter-area interactions.
- Recognize which parts of the discovery board can become architectural decisions and which remain hypotheses to validate.
- Identify failure scenarios, asynchronous handling, and risks when integrating through events.

## 2. Core Mindset: Telling the Story of What Happened

A **domain event** is an important business fact that has occurred within a defined context. Event names are typically phrased in the past or past-perfect tense:

- "Order has been created."
- "Credit limit has been approved."
- "Seat has been reserved."
- "Refund request has been rejected."

Events should be expressed in language that domain experts understand. They state **what happened**, not orders telling someone what to do.

| Concept | Example | Discovery question |
| --- | --- | --- |
| **Domain event** | Order has been confirmed | What just happened? What significance does it have to the business? |
| **Command / intent to act** | Confirm order | Who or what requests the action? Can it be rejected? |
| **Actor** | Customer, warehouse staff | Who initiates or participates? |
| **Policy / reactive rule** | When payment succeeds, request stock preparation | Which event triggers the next action? Are there conditions? |
| **Aggregate / invariant holder** | Order | Which rule must hold at the moment a command is accepted? |
| **Read model / query view** | Order tracking screen | What information does the user need to view before deciding? |
| **External system** | Payment gateway, shipping carrier | Which parts sit outside the team's control? |
| **Hotspot** | Stock runs out during payment | Where are disagreements, risks, exceptions, or unanswered questions? |
| **Bounded context (candidate)** | Order Management, Inventory, Payment | Within what scope do terms and rules hold consistent meaning? |

Card types, shapes, and sticky-note colors are **workshop conventions**, not rigid properties of DDD. Many teams use orange for domain events, blue for commands, purple for policies, yellow for actors, and red or pink for hotspots. Put a legend on the board and prioritize clarity over debating colors.

### Events Must Be Worth Telling

`OrderRowInserted` describes how data is persisted; `OrderPlaced` describes a business transition. `ButtonClicked` is usually just a UI interaction; `RefundRequested` expresses meaningful intent in the refund workflow. Not every field update needs to appear as an event on the board.

Depending on the business domain, a term might be an event in one context yet merely a technical step in another. Ask: **If this event happens, does someone in the business care or need to do something different?**

## 3. Three Levels of Event Storming

Event Storming is typically organized at three levels of detail; you do not need to run all three in a single session.

### 3.1. Big Picture: Seeing Across the Whole Journey

**Goal:** build a broad view of a process or an entire business domain; uncover terminology, phases, misunderstandings, and hotspots.

- Invite representatives across functions: business, operations, customer support, product, engineering, and direct stakeholders.
- Widen the scope enough to expose handoff points and dependencies.
- Use a timeline from left to right, earlier to later; accept multiple branches and loops.
- Do not decide yet whether each event becomes a message, topic, table, or API.

**Outputs:** behavioral map, questions needing validation, shared vocabulary, and independently changing areas that may become bounded contexts.

### 3.2. Process Modeling: Understanding a Specific Flow

**Goal:** unpack the chain actor → command → decision → event → policy → command for a critical workflow.

- Pick a narrow scenario such as order placement and payment.
- Add conditions, error branches, expirations, cancellations, retries, and manual handling.
- Identify who is accountable at each step and where information must be displayed.
- Clarify reactions that must be synchronous versus those that can be delayed in business terms.

**Outputs:** a flow ready to discuss with BAs, product owners, and developers; acceptance or rejection rules for actions.

### 3.3. Software Design: Connecting Behavior to Implementation Models

**Goal:** dive inside a bounded context to propose aggregates, command handlers, policies, read models, event contracts, and cross-boundary interactions.

- Ask which invariant rules must hold within a single transaction.
- Distinguish internal domain events from integration events published externally.
- Clarify sources of truth, data ownership, and consistency requirements.
- Design in detail only areas sufficiently understood and needed for actual implementation.

**Outputs:** one or more candidate design models, decisions to record, and assumptions requiring validation through prototypes or production data.

## 4. Preparing the Workshop

### 4.1. Formulate a Guiding Question

A good workshop should have a sufficiently specific purpose. For example:

> "From the moment the customer clicks Place Order until delivery completes or a refund is issued, what business events occur, who decides, and how is it handled when payment succeeds but stock is no longer available?"

Avoid vague goals like "Design the new microservices system". A behavior-discovery goal prevents the team from overlooking users and exceptions.

### 4.2. Select Scope and Participants

- **Scope:** start point, end point, involved roles, key variants; explicitly list what is out of scope for this session.
- **Domain experts:** people who actually operate the process and know exceptions and manual workarounds.
- **Facilitator:** keeps momentum, asks clarifying questions, does not impose solutions.
- **Scribe:** captures/photographs the map, hotspots, questions, decisions, and terminology after the session.
- **Technical members:** ask about causes, responsibilities, and consistency; hold off on prescribing technology prematurely.

If only engineers attend without people who understand day-to-day operations, the diagram easily reflects internal assumptions of the build team.

### 4.3. Minimal Tools and Conventions

Use a long paper wall or collaborative whiteboard such as Miro or FigJam; prepare sticky notes, markers, a legend area, scope frame, and hotspot zone. For remote workshops, designate someone to manage speaking turns, zoom into the active area, and save snapshots after each round.

Agree upfront:

1. Events are phrased in the **past tense** using business terminology.
2. The timeline flows left to right; parallel branches sit on separate rows.
3. Unresolved disagreements are flagged as hotspots rather than erasing dissenting views.
4. Notes can be moved, merged, or renamed as new understanding emerges.
5. During the first round, **do not debate code, database tables, or service names**.

## 5. Facilitation Process from Events to Boundaries

### Step 1 — State the Context and Start/End Points

The facilitator explains the guiding question, main actors, and start/end bounds. For example: starts when the cart is submitted as an order request; ends when the order is successfully delivered, cancelled, or refunded. If bounds are unclear, place a hotspot "Process boundary needs alignment".

### Step 2 — "Storm" Events in the Voice of the Business

Give everyone a few minutes individually to write down domain events they recall. Each note has **one thing that happened**. Encourage capturing rare cases too:

- Cart has been submitted as an order.
- Order has been placed.
- Payment has been accepted.
- Inventory reservation request has been rejected.
- Order has been cancelled due to expiration.
- Parcel has been returned.

Do not block seemingly duplicate events; this stage prioritizes surfacing differing interpretations.

### Step 3 — Assemble the Timeline and Exception Branches

Together, arrange events in sequence. Ask "What happened right before this?", "Does this always follow that step?", "Are there parallel branches?", "How long can we wait at most?".

Do not force everything into a straight line. Many workflows involve asynchronous outcomes, timeouts, manual reviews, or customers changing their minds mid-way. Draw both success and failure paths clearly.

### Step 4 — Identify Commands and Actors

For each significant event, ask "Who wanted this to happen?" and "Which command was requested?". A command expresses future intent and can be rejected. For example:

- Actor **Customer** sends command **Place Order**.
- The system accepts the command and produces event **Order Placed**.
- Actor **Warehouse Staff** sends command **Confirm Packing**.
- If rules are met, event **Order Packed** occurs.

Not every event requires a user-issued command. A timer, scheduled job, or notification from an external system can also trigger state changes.

### Step 5 — Find Policies and Automated Reactions

Ask: "After X happens, what does the system or organization usually do?", "What condition skips or redirects the next action?".

Examples:

- **When Order Placed**, policy checks payment eligibility and **Requests Payment**.
- **When Payment Accepted**, policy **Requests Stock Reservation**.
- **When Stock Reservation Failed**, policy **Requests Order Cancellation** and potentially **Requests Refund**, depending on payment state.
- **When Order Payment Expired**, policy **Cancels Unpaid Order**.

A policy describes cause and effect; it is not automatically a service, message consumer, or workflow engine. If multiple competing reactions exist, keep them on the board and mark questions about order and conditions.

### Step 6 — Identify Required Read Views, External Systems, and Constraints

Ask business practitioners what they need to see before acting: sellable quantity, payment history, shipping status, rejection reasons, reservation deadlines. Those are candidate **read models** or operational screens.

Mark external systems such as payment gateways, ERPs, and shipping carriers; describe what our system observes directly versus what arrives only via callbacks or reconciliation. Call out constraints: "Do not ship goods before payment is confirmed", "One refund request must not be executed twice".

### Step 7 — Flag Hotspots, Group Responsibilities, and Spot Bounded Contexts

Place hotspots where debate or risk appears:

- "If money was captured but stock hold fails, who triggers the refund?"
- "Payment confirmation arrives late; how do we handle orders that already expired?"
- "Does 'confirmed' mean the same thing to sales and the warehouse?"
- "Who is allowed to move an order from Cancelled back to Restored?"

Next, cluster events, commands, and rules sharing the same language and accountable unit. These clusters are **candidate bounded contexts**, to be validated by business cohesion, data ownership, change patterns, consistency boundaries, and team ownership.

### Step 8 — Lock Down Understandings and Follow-Up Actions

At the end, each hotspot needs at least one owner to investigate or a verifiable source. Save the board with version/date, glossary, agreed decisions, and open questions. Promote architectural hypotheses into formal decisions only once sufficient evidence exists.

## 6. End-to-End Example: E-Commerce Order Placement

Assume a platform involving customers, sales, warehouse, a payment gateway, and a shipping carrier. The product lets customers place orders, pay online, pack, ship, and cancel/refund under certain conditions.

### 6.1. Big Picture Event Map

A minimal happy path:

~~~text
[Customer submits order request]
          |
          v
(Order has been placed)
          |
          v
(Payment request has been initiated)
          |
          v
(Payment has been accepted)
          |
          v
(Inventory has been reserved)
          |
          v
(Order has been moved to preparation)
          |
          v
(Parcel has been handed over to carrier)
          |
          v
(Order has been delivered)
~~~

Parentheses in the diagram denote business events; the top line is the initiating action. In a real workshop, this diagram usually includes side branches and asynchronous steps.

Important branches not to omit:

- **Payment declined** → customer may retry; expired → order cancelled.
- **Payment succeeded but stock reservation failed** → needs cancellation policy and refund handling.
- **Reservation hold timed out** → warehouse releases stock; order may need re-placement.
- **Carrier rejects parcel** → retry request or switch carrier.
- **Customer requests cancellation** after handoff → may route to returns workflow instead of instant cancellation.
- **Late or duplicate payment webhooks** → must separate business state from technical notification count.

### 6.2. Adding Commands, Actors, and Policies

| Source/trigger | Command or decision | Possible outcomes | What needs clarification |
| --- | --- | --- | --- |
| Customer clicks confirm | Place order | Order placed / Order placement rejected | Are price and quantity still valid? |
| Order has been placed | Request payment | Payment request created | Is cash on delivery supported? |
| Payment gateway confirms | Record payment | Payment accepted | Which source confirms the final outcome? |
| Payment has been accepted | Reserve inventory | Inventory reserved / Reservation failed | Which order gets priority for scarce stock? |
| Inventory has been reserved | Request order preparation | Order moved to preparation | Who is responsible for packing? |
| Reservation failed | Request cancel and refund | Order cancelled; refund requested | Is refund automatic or approval-gated? |
| Goods handed over | Update delivery status | Order delivered / Delivery failed | How reliable are carrier tracking events? |

Note: the table shows one **illustrative scenario** for exploration, not a universal rule. Some businesses **reserve stock before payment** to reduce refunds, while others collect payment first and verify fulfillment afterward. Event Storming reveals these differences so the team chooses the model that fits its business.

### 6.3. Reading a Segment of Behavior in Deeper Detail

~~~text
Actor: Customer
  → Command: Place order
  → Check: valid cart items, active prices, serviceable address?
  → Event: Order has been placed

Policy: When order has been placed
  → Command: Create payment request
  → Event: Payment request has been created

External system: Payment gateway
  → Payment outcome signal
  → Command: Record successful payment
  → Event: Payment has been accepted

Policy: When payment has been accepted
  → Command: Reserve inventory
  → Event: Inventory has been reserved
     or Event: Inventory reservation failed
~~~

A pivotal question: **Who is the source of truth for "Payment has been accepted"?** If this event belongs to the Payment context, the Order context should react via an explicit contract instead of reading payment tables directly. If payment includes pending and reconciliation steps, reflect those states on the discovery board.

### 6.4. Questions to Capture as Hotspots

1. Can an order be paid multiple times during retries? How are multiple payment attempts distinguished from a captured payment?
2. If a request times out while the gateway actually captured funds, who reconciles it?
3. When stock is short, are partial shipments, backorders, or full cancellations allowed?
4. If the customer requests cancellation right as the order moves to packing, who decides precedence?
5. Does "delivered" mean the carrier reported success or the customer physically signed for receipt?
6. When a refund fails, is there a manual workflow or automatic retry?
7. When an order using a voucher is refunded, how is the voucher restored?

These questions reshape business models and communication design, making them far more urgent than early debates about frameworks.

## 7. From Event Map to Business Boundaries

Event Storming surfaces **clusters of behavior tied to shared rules and language**. Those clusters serve as starting points for discussing bounded contexts.

| Candidate bounded context | Typical language and responsibilities | Representative domain events |
| --- | --- | --- |
| **Ordering** | order lifecycle, order acceptance criteria, cancellation | OrderPlaced; OrderCancelled |
| **Payments** | payment requests, capture results, refunds | PaymentAccepted; RefundCompleted |
| **Inventory** | sellable quantity, reservations, stock release | InventoryReserved; ReservationRejected |
| **Fulfillment** | packing, handoff, warehouse dispatch | OrderPacked; ParcelHandedOver |
| **Shipping** | transit, delivery, redelivery | DeliveryFailed; OrderDelivered |

Follow up with boundary questions:

- **Language:** do "order", "payment succeeded", and "in stock" carry different definitions across departments?
- **Decision authority:** which area has permission to accept or reject a command?
- **Data ownership:** who is the final authoritative source for a fact?
- **Consistency:** which rules must hold immediately in one transaction, and which tolerate delayed updates?
- **Rate of change:** do policies usually change together or independently?
- **Organization:** which team holds the knowledge and operational ownership for that responsibility?

**A bounded context is not synonymous with a microservice.** Several contexts can be modules inside one modular monolith; one context can also comprise multiple deployables for scale or operational reasons. The Event Storming board decomposes the **business domain**, while deployment decisions weigh transactions, latency, load, release independence, team structure, and operational cost.

### 7.1. Aggregates and Invariants: Don't Choose by Nouns Alone

In Ordering, you might discover rules such as:

- A cancelled order cannot move directly to shipped status.
- Do not accept the `ConfirmOrder` command when the line item list is empty.
- A valid cancellation request must not be processed twice to inflate the refund amount.

An **aggregate** is the consistency boundary around a group of states and invariants protected during command handling. These rules help evaluate whether `Order` is the right aggregate root and which states belong in the same transaction. Do not automatically conclude that every event containing the word "Order" belongs to one aggregate, or that one aggregate equals one service.

### 7.2. Examining Relationships Between Contexts

For example, Ordering needs to know Payment confirmed payment; Inventory needs to receive reservation requests; Shipping needs handoff information. When contexts communicate, clarify:

- Which context **asserts the truth** and which **consumes the truth**?
- Does the receiver need all data or just a minimal field set?
- How quickly must the receiver react; is slight delay acceptable?
- If the producer changes its contract, who is impacted?
- If both sides use "confirmed" with different meanings, is an anti-corruption layer needed to translate terminology?

Answering these questions is far more valuable than drawing arbitrary arrows between services.

## 8. Translating to Design Without Confusing Concepts

### 8.1. Domain Events Differ from Integration Events

A **domain event** records a fact within a domain model. It may remain an internal object driving behavior and state updates. An **integration event** is a published message/contract allowing other contexts to learn about a meaningful change.

Not every domain event belongs on a message broker. When publishing externally, select stable fields and meanings. Example:

~~~text
Name: PaymentCaptured
Meaning: The Payment context confirms it successfully captured funds for a transaction.
Suggested fields:
  eventId        : unique identifier of the event
  paymentId      : payment transaction identifier
  orderId        : order reference
  amount         : captured amount
  currency       : currency code
  occurredAt     : timestamp when the business event occurred
  schemaVersion  : contract version
~~~

This field list is illustrative, not a ready-to-ship design. Clarify data access permissions, identifiers, replayability, time zones, and monetary precision. Avoid broadcasting personal data or sensitive payment secrets in widely consumed messages.

### 8.2. Event Storming Does Not Mandate Event Sourcing

| Concept | Intended purpose |
| --- | --- |
| **Event Storming** | Collaborative technique to discover and model business behavior |
| **Event-driven architecture** | Architecture allowing components to react to event notifications |
| **Event sourcing** | Persisting state as an append-only event log as the primary data source |
| **CQRS** | Separating command/write models from read models where justified |

You can run Event Storming and then build a CRUD system using standard transactions. Conversely, choosing event sourcing introduces dedicated considerations for projections, schema evolution, replay, data deletion, auditing, and operations; the workshop alone does not settle those trade-offs.

### 8.3. Risks to Design For When Reacting Asynchronously

If you choose messages/events to connect contexts, the workshop map tells you **when to react**; your architecture must additionally solve:

- **Reliable publishing:** avoid committing state in a transaction while failing to publish the event; consider transactional outbox or equivalent.
- **Duplicate delivery:** many brokers provide at-least-once delivery; consumers must be idempotent via event IDs or business keys, never assuming exactly-once delivery.
- **Ordering:** define ordering requirements per payment/order key rather than assuming global ordering across the whole system.
- **Retries and persistent failures:** backoff, retry caps, dead-letter storage for investigation, and task recovery procedures.
- **Eventual consistency:** UIs may display "processing" states while awaiting updates; agree on acceptable latency.
- **Observability:** correlation IDs, distributed tracing, business-context logs, and latency/error-rate metrics.
- **Contract evolution:** schema versioning, compatibility guarantees, and consumer migration paths.
- **Security:** publish only necessary data, enforce read/write authorization, and set appropriate retention policies.

These are design concerns **after** business meaning is clear, not details to clutter the Big Picture wall with.

### 8.4. Long-Running Processes: Orchestration or Choreography?

Payment, reservation, preparation, and delivery can span multiple contexts outside a single system-wide ACID transaction. Event Storming reveals steps, compensating actions, and stop conditions. For implementation, consider:

- **Choreography:** each context reacts to significant events; fits simple flows with clear relationships; too many implicit reactions become hard to trace.
- **Orchestration / process manager:** a component tracks progress and issues corresponding commands; fits long workflows with complex states and timeouts; avoid turning it into a monolith holding all business rules.
- **Saga / compensating actions:** for distributed steps, refunds or reservation releases may be needed when a later step fails. A compensating action is a new business action, not a "database rollback" across services.

The choice depends on complexity, ownership, observability, and error-control requirements.

## 9. Questioning Techniques for Deep Discovery

Facilitators must create room for domain practitioners to explain, especially when the same phrase is interpreted multiple ways. A helpful question set:

**Questions about time and causality**

- What must happen beforehand for this event to be valid?
- Is this event immediate, potentially delayed, or subject to manual confirmation?
- Under what circumstances does it never occur?
- If two events arrive nearly simultaneously, which takes precedence?

**Questions about decisions and accountability**

- Who has authority to accept or reject this action?
- Which rules apply? Are approved exceptions possible?
- When errors occur, who is notified and who is authorized to fix them?
- Which department owns the accuracy of this information?

**Questions about language**

- What is being "confirmed", and by whom?
- Does this word mean the same thing in warehouse, payments, and customer support?
- Are two different terms describing the exact same event?
- Is a single generic term masking two distinct behaviors?

**Questions about counter-examples**

- Did any case last week deviate from the standard process?
- If the payment gateway reports something different from the settlement statement, what does operations do?
- When the outcome is unknown, is the user allowed to retry or must they wait?

Use concrete examples with timestamps and actors instead of keeping discussions purely abstract.

## 10. Sample 120-Minute Workshop Plan

A reference schedule for discovering an order placement flow:

| Duration | Activity | Expected output |
| --- | --- | --- |
| 0–10 min | State goal, scope, sticky-note conventions | Shared understanding of the guiding question |
| 10–25 min | Individual silent domain event writing | Initial multi-perspective set of events |
| 25–45 min | Assemble timeline and branches | Behavior flow told as a cohesive story |
| 45–60 min | Surface hotspots and term disagreements | List of issues needing deeper exploration |
| 60–75 min | Add actors, commands, policies | Causal relationships and decision points |
| 75–95 min | Identify invariants, external systems, read models | Accountability points and input views |
| 95–110 min | Cluster candidate bounded contexts | Hypothetical boundary lines |
| 110–120 min | Finalize open questions and owners | Saved map with concrete next actions |

Complex processes may need half a day or multiple sessions. It is better to split into a Big Picture session followed by targeted Process Modeling sessions around hotspots rather than forcing every detail into one session.

### Facilitator Role Throughout the Session

- Let domain experts speak before engineers propose solutions.
- Invite quieter participants to validate flows and exceptions; prevent one group from defining the entire business.
- When the team debates without data, log a hotspot and assign an owner.
- Whenever a table name, endpoint, or broker comes up, ask what business behavior that mechanism serves.
- Explicitly mark "current as-is" branches separately from "desired future improvements" so they are not accidentally mixed.
- Keep the board fluid; notes can be moved and renamed as the group learns.

## 11. Actionable Outputs After the Workshop

A sticky-note map is a shared learning medium. To turn understanding into architecture work, capture these concrete artifacts:

### 11.1. Business Glossary

| Term | Working definition | Context | Open questions |
| --- | --- | --- | --- |
| OrderPlaced | Purchase request accepted by the system for further processing | Ordering | Is price locked at this exact moment? |
| PaymentSucceeded | Gateway confirms funds have been captured | Payments | Must we wait for end-of-day settlement? |
| InventoryReserved | Quantity set aside for an order for a time window | Inventory | Can the reservation window be extended? |

Where definitions remain unconfirmed, mark them as **hypotheses** with the person responsible for confirming; never silently treat unverified terms as standard.

### 11.2. Candidate Bounded Contexts and Relationships Table

For each area, document: business purpose, language, owned commands, published events, source-of-truth data, dependencies on other areas, and consistency questions. Draw a context map once relationships are sufficiently clear.

### 11.3. Owned Hotspot Register

~~~text
HOTSPOT-01: Payment succeeded but stock reservation failed
Impact: funds may be captured without ability to fulfill the order
Unknown: auto-refund or route to manual handling queue?
Confirming owner: Payments representative + operations
Evidence needed: reconciliation flow, refund policy, failure volume data
Status: pending verification
~~~

Never build standard flows on top of unresolved hotspots.

### 11.4. Architectural Hypotheses and Decisions

Example hypothesis:

> "Ordering and Inventory can be separated into distinct modules because each has its own rules and source of truth. Initially try a modular monolith to preserve fast iteration; consider process separation only when independent deployment or scaling needs are proven."

Tailor to actual context, recording rationale and evaluation criteria. For finalized decisions, write a short ADR: **context → choice → rationale → consequences → revisit triggers**. Event Storming supplies inputs to ADRs rather than replacing engineering judgment.

## 12. Common Mistakes and How to Handle Them

| Symptom | Consequence | Workshop correction |
| --- | --- | --- |
| Starting with microservice, table, or API names | Prematurely locks technical boundaries | Return to what happened, who decides, and business rationale |
| Writing events in imperative form, e.g., "Send email" | Confuses commands with facts | Ask "Has the email been sent?" and identify who requested it |
| Describing only the happy path | Misses real failure behavior | Ask about timeouts, cancellations, retries, duplicate callbacks, manual steps |
| Treating every note as a message/topic to build | Creates unnecessary complexity | Separate discovery notes from integration contracts |
| Merging identically spelled terms with different meanings | Blurs responsibility boundaries | Place definitions and contexts alongside each term |
| One person monologuing the whole session | Biased map | Reserve silent individual writing time; poll each role in turn |
| Prolonged stalemates without progress | Wastes time without evidence | Tag a hotspot, assign an owner, move forward |
| Turning every noun into a service | Tiny services with tangled communication | Group by behavior, rules, consistency, and team ownership |
| Using technical events like "RowUpdated" as primary language | Obscures business meaning | Rephrase into events domain practitioners can verify |
| Failing to record the map and decisions | Workshop fails to inform implementation | Archive map, glossary, action owners, ADRs, and open questions |

## 13. Practice Exercise

**Context:** a clinic booking platform allows patients to select a time slot; a slot can be held for 10 minutes; patients can cancel; clinics can reschedule; a confirmation message is sent once the appointment is accepted.

**Requirements:**

1. Write at least eight domain events in business language, including failure branches.
2. Place events on a timeline, separating branches for successful booking, hold expiration, and clinic rescheduling.
3. Pick three events and identify which command/actor/policy leads to or reacts after them.
4. Flag at least five hotspots, especially two patients holding the same slot, delayed notifications, and last-minute cancellation requests.
5. Propose candidate bounded contexts, justifying boundaries via rules and responsibilities.
6. Identify one invariant that must be protected immediately and one outcome that can update asynchronously.
7. Write a short hypothetical ADR choosing either a modular monolith or microservices; state conditions that would reverse the decision.

**Valid event hints:** "SlotHeld", "SlotHoldExpired", "AppointmentConfirmed", "BookingRequestRejected", "AppointmentCancelled", "ClinicRescheduledAppointment", "ConfirmationNotificationSent". Add behaviors tied to the problem's policies rather than treating these names as the complete workflow.

One angle on the invariant: at any point in time, for the same doctor and time slot, there must never be two conflicting **confirmed** appointments. SMS notification can occur after confirmation; failed deliveries need status tracking and retry handling, without putting SMS sending inside the appointment confirmation transaction.

## 14. Checklist for Applying to a Real Project

Before the workshop:

- [ ] Guiding question, clear scope, and practitioners who understand real operations are lined up.
- [ ] Whiteboard/canvas, symbol legend, and scribe are prepared.
- [ ] Agreement that events represent things that happened and infrastructure design waits until later.

During the workshop:

- [ ] Both normal flows and failure, delay, timeout, and cancellation branches are captured.
- [ ] For key events, actors, commands/policies, and decision rules are identified.
- [ ] Hotspots are surfaced rather than hidden, and contested terms are logged.
- [ ] Candidate boundaries are based on behavior and responsibility, not database tables alone.
- [ ] Business practitioners have confirmed what they truly know and flagged uncertainties.

After the workshop:

- [ ] Map, glossary, and owned question list are saved.
- [ ] One or two critical flows are selected for deeper modeling.
- [ ] Bounded context hypotheses are kept distinct from service extraction decisions.
- [ ] Consistency, latency, operability, and integration are evaluated as design progresses.
- [ ] ADRs are finalized only when backed by sufficient evidence and documented trade-offs.

## 15. Key Takeaways

Event Storming places **behavior, time, and business decisions** at the center of the conversation. Starting with events that have already happened uncovers stories that functional requirement lists or database ERDs routinely miss. Once commands, actors, policies, exceptions, and language boundaries are clear, the team has solid material to decompose the business domain and choose an architecture.

The greatest value of the workshop is aligning stakeholders on how the process actually works and what remains unknown. The event model is a tool for learning and communication; choosing among a monolith, modular monolith, and microservices is the next design step grounded in actual system needs.
