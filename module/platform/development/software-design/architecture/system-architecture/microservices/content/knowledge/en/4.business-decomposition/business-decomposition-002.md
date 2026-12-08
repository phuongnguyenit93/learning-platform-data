# Surveying Domain Processes, Actors, and Language

## 1. Why Survey the Domain Before Decomposing Microservices?

In Microservices design, business decomposition begins with **how the enterprise creates value, makes decisions, and coordinates work**. Artifacts immediately visible in code—such as controllers, database tables, endpoints, and screens—are merely technical manifestations of an underlying business model. Using them prematurely as the basis for splitting services easily leads to a system with many services where features still have to be modified, tested, and deployed together.

**Surveying domain processes, actors, and language** is a structured discovery activity aimed at answering three questions:

1. **Processes:** Through which steps, decisions, and exceptions is a business outcome produced?
2. **Actors:** Who initiates, executes, approves, bears responsibility for, or receives the result of each step?
3. **Domain language:** What concepts, states, and rules do domain practitioners use, and where does each concept have an exact meaning?

These three perspectives complement one another. Processes reveal work and handoff points; actors reveal authority and accountability; language reveals the knowledge model behind each decision. Survey findings provide inputs for identifying **subdomains**, **bounded contexts**, data owners, and candidate service boundaries. Not every process step, role, or noun should become a microservice.

### 1.1. Distinguishing Foundational Terms

- **Domain:** the problem area that the software serves, such as e-commerce, banking, or fleet management.
- **Business process:** a sequence of activities and decisions aimed at an outcome, such as from when a customer places an order until successful delivery.
- **Business capability:** a relatively enduring ability an organization needs, such as order management, inventory reservation, payment collection, or shipping.
- **Subdomain:** a specialized problem area within a domain, with distinct knowledge and rules. It can be classified as a core, supporting, or generic subdomain depending on competitive value and domain characteristics.
- **Bounded context:** a boundary within which domain terms, models, and business rules are understood consistently. A word can carry a different meaning when crossing this boundary.
- **Microservice:** a deployment/operational unit with clear business responsibility; it may implement one bounded context or an appropriate portion of it, with no mandatory one-to-one mapping rule.

These concepts sit at different levels of abstraction. A process often **cuts across multiple capabilities**; a bounded context defines where a model has meaning; a service is a deployment choice. Keep this distinction clear during discovery.

## 2. Defining Survey Scope and Questions to Resolve

An effective survey starts with a **concrete business outcome**, rather than the question "how many services should we split into?". For example:

> Understand the order placement and payment processing workflow from the moment the customer confirms the cart until the order is accepted or cancelled, including inventory reservation, payment failure, and reservation expiration.

This scope has a starting point, an ending point, and scenarios to observe. It can expand when major dependencies surface, but boundaries must be written down so the session does not turn into a discussion about the entire enterprise.

### 2.1. Inputs to Gather

- Business objectives, expected outcomes, and metrics such as processing time, success rate, order failure rate, or refund rate.
- Participants: domain experts, front-line operators, product owners, customer support, engineers, and representatives of integrated systems.
- Existing documentation: operating procedures, business policies, partner contracts, input forms, reports, incident runbooks, and real transaction samples.
- Case data: sample records of successful, failed, cancelled, delayed, amended, or disputed cases.
- Constraints: response times, regulations, authorization rules, operating hours, approval thresholds, partner dependencies, and audit requirements.

Existing documentation and software are useful, but may reflect **how it is currently implemented**, not how the business truly ought to operate. Always ask what is a mandatory rule, what is a temporary workaround, and what only exists due to legacy system limitations.

### 2.2. Surveying Both Current State and Target State

Distinguish between:

- **As-is:** what users and systems actually do today, including manual steps and workarounds when errors happen.
- **To-be:** what the business wants to change or optimize.
- **Domain invariant:** a rule that must always hold, even if workflows or UIs change.
- **Implementation constraint:** current technical/infrastructure limitations that may change in the future.

For example: "Accounting staff downloads a CSV and then marks orders as paid" is a current operational procedure. "Do not confirm payment collected without valid payment evidence" is the domain invariant worth preserving when designing the new system.

## 3. Surveying Actors: Identifying Roles, Authority, and Accountability

An **actor** is a person, role group, external system, or automated agent that interacts with a process to trigger an action, decision, or piece of information. An actor is not synonymous with a user account, department, or service name.

One person may play multiple roles; one role may be fulfilled by multiple people; one system may represent multiple business parties.

### 3.1. Common Types of Actors

| Actor type | Example in e-commerce | What to survey |
| --- | --- | --- |
| Initiator | Customer placing an order | Goals, data provided, rights to cancel/edit |
| Business executor | Warehouse staff, delivery courier | Actual actions, decision authority, verification rules |
| Approver | Manager approving high-value refunds | Approval criteria, evidence, audit trail |
| Supervisor / monitor | Customer support agent | Information needed to view, permitted actions |
| Partner system | Payment gateway, shipping carrier | Contracts, reliability, latency, asynchronous notifications |
| Automated agent | Reservation expiry job, fraud detector | Trigger conditions, timing, repeatability |
| Outcome recipient | Customer receiving notifications, reporting system | Data needed, timing, allowed staleness |

For each actor, document **what they want to achieve**, **permitted actions**, **data they supply/consume**, **decisions they have authority to make**, and **who holds final accountability**. These questions often expose critical security and business ownership boundaries.

### 3.2. Business Roles and Access Permissions Are Two Different Layers

"Support agent" is a role; "permitted to issue refunds up to a given threshold" is an authorization policy. Do not infer full permissions from a role title without asking about exception rules, delegation, approval tiers, and emergency scenarios.

For example, customer support may **initiate a refund request**, while only the Payment/Refund domain executes the rules determining the allowed refund amount and records the transaction. A manager may approve exceptions; that approval should carry its own audit trail and business state.

### 3.3. Illustrative Actor Table

| Actor | Triggers or participates in | Key decision authority | Outcome of interest |
| --- | --- | --- | --- |
| Customer | Placing, tracking, cancelling orders | Accepting price, address, and payment method | Valid order, clear status updates |
| Warehouse staff | Processing pick/reservation requests | Confirming physical stock condition within assigned scope | Inventory accuracy |
| Payment provider | Processing or notifying transaction results | Approving/declining transactions under partner contract | Evidenced payment state |
| Customer support | Handling modification/cancellation requests | Deciding within granted policy limits | Resolving customer issue |
| Scheduler | Detecting expired reservations | Triggering handling per expiration policy | Stock not held indefinitely |

Such a table facilitates discussions about authority, though it is not yet sufficient to split services: processes and data models must also be cross-checked.

## 4. Surveying Processes: From Actions to Domain Events

A process is a chain of **trigger → activity/decision → outcome → handoff or completion**. Surveyors must capture both the normal flow and exceptional flows. A process typically spans longer than a single database transaction and may cross multiple bounded contexts.

### 4.1. Minimum Structure of a Process Step

| Survey field | Question to answer |
| --- | --- |
| Goal | What value does this step create or what risk does it eliminate? |
| Trigger | Which event, request, or point in time triggers it? |
| Actor | Who requests, who executes, who decides? |
| Input | Which preconditions, data, and evidence are required? |
| Command/Action | Who asks the system to do what? |
| Policy/Invariant | Which rules allow, reject, or alter the outcome? |
| Outcome/Event | What has happened and can be confirmed? |
| Owner | Who holds the data and is accountable for the result? |
| Failure/Alternative | Can it be delayed, duplicated, fail, cancel, undo, or require approval? |
| Timing | Must the result return immediately, within minutes, or can it run later? |

For instance, "reserve stock" takes an order ID and a list of SKUs/quantities as input, applies the policy checking available stock, and results in **InventoryReserved** or **InventoryReservationRejected**. Someone using the order entry screen should not decide inventory status by directly reading and modifying warehouse tables.

### 4.2. Distinguishing Actions, Events, and States

- **Command:** an intent to perform something, e.g., **ReserveInventory**, **CapturePayment**, **CancelOrder**. A command can fail.
- **Domain event:** a business fact that has occurred, e.g., **InventoryReserved**, **PaymentCaptured**, **OrderCancelled**. Past-tense naming separates it from a request.
- **State:** the current condition of an object or process, e.g., **PENDING_PAYMENT**, **RESERVED**, **CANCELLED**.
- **Policy:** a rule deciding the reaction to an event, e.g., "after 15 minutes without payment, release reserved stock", if this is genuinely a business rule.

The phrase "paid" requires special clarification: has the customer clicked pay, has the payment gateway authorized it, has the transaction been captured, or has accounting reconciled it? Each milestone carries different business consequences. Discovery adds value when it uncovers places assumed "everyone understands" that actually carry multiple meanings.

### 4.3. Mapping Main Flows and Exception Flows

You can begin with a simple map:

~~~text
Customer places order
  -> Check order validity?
      | No -> Reject / request correction
      | Yes
  -> Request inventory reservation
      | Out of stock -> Notify cannot fulfill / end
      | Reserved successfully
  -> Request payment
      | Succeeded -> Confirm order -> Hand off to shipping
      | Failed -> Cancel or allow retry -> Release inventory
      | Unknown -> Await verification -> Reconcile / expire
~~~

Every branch must have an accountable party, explicit states, and termination conditions. Pay particular attention to cases often missed when only asking about the "happy path": duplicate requests, customer closing the browser, late webhooks, stock changing between checks, manual operator overrides, unresponsive partners, and tasks re-running after an outage.

### 4.4. Using Swimlanes to Expose Handoff Points

Swimlanes place each activity inside the lane of an actor or business capability. They expose **handoffs**: who hands off to whom, what information passes across, wait times, and error-handling responsibility. Whenever a step requires a second person's approval or confirmation from a partner system, that handoff is often worth examining as a communication contract or authority boundary.

Do not interpret "one lane = one microservice". Lanes depict responsibilities at the level being surveyed. One department may operate multiple capabilities; one capability may involve multiple actors; and a process spanning multiple lanes may still execute within a single deployable system.

## 5. Eliciting Domain Knowledge from Experts and Operators

Critical knowledge rarely appears in official diagrams. It lives in how staff explain exception handling, unwritten rules used by approvers, or patterns in customer complaints.

### 5.1. Complementary Information Sources

**Structured interviews:** ask a domain expert to walk through a real case end-to-end, who decides, what evidence is used, and where the outcome is recorded.

**Job shadowing / observation:** directly observe how one normal transaction and one abnormal transaction are handled. Note off-system steps such as phone calls, Excel spreadsheets, emails, or waiting for approvals.

**Document and data analysis:** compare official policies against transaction logs, summary reports, error lists, and sample support tickets. Discrepancies must be brought back to discuss with domain experts.

**Cross-role workshops:** bring sales, operations, finance, product, and engineering to the same table to align terminology and locate cross-process intersections.

**Event Storming:** explore timelines of domain events and business decisions; well-suited when processes involve multiple actors, exceptions, and cross-capability dependencies.

Each method compensates for the blind spots of others. Interviewing managers alone can miss how staff improvise when tools fall short; reading code alone can mistake current technical workarounds for business rules.

### 5.2. Interview Question Sets

For process operators:

1. What triggers this work? Who notifies you?
2. How did a recent case unfold step by step?
3. What information do you need before making a decision?
4. When do you reject a request or escalate it to someone else?
5. Which cases are hardest, take the longest, or require manual intervention?
6. What happens if a partner/system responds slowly or two people act simultaneously?
7. When is the work considered done? Who confirms that?
8. Which terms do newcomers commonly misunderstand?

For business owners:

1. Which rules must never be violated?
2. Which rules change frequently by campaign, product, or market?
3. What conditions require approval, and who has approval authority?
4. What is the consequence of doing something wrong, late, or twice?
5. What evidence is required for auditing, reconciliation, or dispute resolution?
6. Which activities create competitive advantage, and which can be standardized?

For engineering and integration teams:

1. Which system is currently the source of truth for each key piece of data?
2. Does anyone access another system's database directly or rely on exported files?
3. Which changes typically force multiple teams to release simultaneously?
4. Do integration contracts guarantee ordering, timing, uniqueness, or only at-least-once delivery?
5. Are there intermediate states, retry mechanisms, and post-incident recovery procedures?

Record answers tied to **specific scenarios and sources**. When two people offer different interpretations, treat it as a finding to clarify, not a discrepancy to scrub from survey notes.

## 6. Domain Language: Building a Ubiquitous Language

**Ubiquitous Language** is the set of business terms shared by domain experts and software builders when discussing, modeling, writing examples, and designing interfaces. Its purpose is to prevent unrecognized ambiguity where one word has multiple meanings, or one concept goes by multiple names.

A shared language does not force the entire enterprise into **one global data model**. In DDD, a term may legitimately differ across bounded contexts. What is needed is a precise definition **inside each context**, along with explicit translation rules when crossing into another context.

### 6.1. Recording Terminology by Scenario

| Term | Definition to verify | Example clarifying questions |
| --- | --- | --- |
| Order | A recorded purchase request; status and validity governed by business rules | Does an order exist before payment? |
| Stock reservation | Temporarily setting aside stock for a specific request | How long is it held? Can it be extended? |
| Available stock | Quantity that can be committed under warehouse policy | Does it subtract stock currently reserved? |
| Payment succeeded | A transaction milestone under Payment rules | Does success mean authorized, captured, or settled? |
| Cancel order | Terminating or reversing a purchase request | Can it still be "cancelled" after handoff to shipping? |
| Refund | Returning part or all of a captured amount | Does refund completion mean the return request is closed? |

This table illustrates questions to ask, not default definitions applicable to every business.

### 6.2. Keeping a Short Profile per Term

For key concepts, record:

- **Official name and common aliases:** including bilingual or local/English equivalents if used interchangeably.
- **Usage context:** which team uses it and in which process step.
- **Definition and examples:** one case that fits the concept and one counterexample.
- **States and transitions:** especially for orders, payments, refunds, and inventory holds.
- **Related rules/invariants:** conditions that must hold before/after state changes.
- **Source of truth:** who has authority to confirm or mutate the value.
- **Easily confused terms:** similar-looking words with different meanings in another context.

For example, **Confirmed Order** in the Order Context may mean the seller agrees to fulfill the request, whereas **Confirmed Transaction** in the Payment Context represents a monetary state. If a system shares a single **CONFIRMED** enum for both without specifying context, teams easily misdesign APIs and reports.

### 6.3. Recognizing Divergent Language Across Contexts

The same word "customer" can take on distinct aspects:

- In **Sales/Order**, the customer is the purchasing party with contact details and order history.
- In **Billing**, the customer may be the party liable for payment, with invoicing details.
- In **Support**, the customer is the requester seeking help, with verification status and interaction history.

Do not cram every meaning into one giant **Customer** object and force all services to update the same schema. Each bounded context can own a model tailored to its purpose; when communicating, specify the identifiers and exact semantics of data crossing contracts.

### 6.4. Using Domain Language in Examples and Contracts

Use case, event, and endpoint names should express **business behavior** rather than mere CRUD operations. For example:

- **ReserveInventory** expresses the intent to hold stock; **InventoryReserved** states that it happened.
- **RequestRefund** differs from **RefundApproved**, **RefundSubmitted**, or **RefundSettled**.
- **CancelOrder** is a request that can be rejected if the order has passed an allowed cutoff; **OrderCancelled** is the confirmed outcome.

Event emission timing and truth conditions must be agreed upon. Do not emit **PaymentCaptured** merely because a capture request was sent, before actual capture evidence arrives.

## 7. Event Storming Workshops to Discover Cross-Domain Processes

Event Storming visualizes what happens in a domain by placing business events along a timeline, then identifying actors, commands, policies, and hotspots. No specialized tools are required; a long wall with sticky notes or an online whiteboard works equally well.

### 7.1. How to Facilitate

**Step 1 — Pick a real story:** e.g., "a customer orders two products, pays successfully, and receives delivery"; agree on start and end points.

**Step 2 — Write domain events:** name facts that happened, such as **OrderPlaced**, **InventoryReserved**, **PaymentAuthorized**, **OrderConfirmed**, **ShipmentCreated**. Arrange chronologically; do not decide services or databases yet.

**Step 3 — Fill in the gaps:** who requested the event, with which command, under which policy, using what information? Mark steps that only "might" happen.

**Step 4 — Add exception branches:** out of stock, payment declined, delayed payment, cancellation request after stock hold, concurrent requests competing for the same stock, duplicate events.

**Step 5 — Identify decision points and hotspots:** where experts disagree on terminology, where business risk is high, where data synchronization or external waits occur.

**Step 6 — Group clusters with consistent models:** locate groups of events, policies, and data sharing language and ownership; these form candidate bounded contexts.

**Step 7 — Capture open questions:** who will verify, what evidence is needed, and which design decisions depend on the answer.

### 7.2. Illustrative Preliminary Output

~~~text
Customer
  |
  v
[Place Order] --OrderPlaced-->
  |
  v
[Reserve Stock] --InventoryReserved / InventoryReservationRejected-->
  |
  v
[Request Payment] --PaymentAuthorized / PaymentDeclined-->
  |
  v
[Confirm Order] --OrderConfirmed-->
  |
  v
[Request Delivery] --ShipmentRequested-->

Exceptions:
- ReservationExpired -> release stock -> evaluate order cancellation
- PaymentDeclined -> allow retry or cancel
- PaymentCallbackReceived multiple times -> handle idempotently
- ShipmentFailed -> report error and route to exception workflow
~~~

This is a map of **business events and interactions**, not a claim that every box corresponds to a service. Event names, ordering, and decision authority must be validated against real cases.

### 7.3. What to Capture During the Workshop

- **Disagreements:** two teams interpret "completed order" differently.
- **Risk hotspots:** money could be captured without recording the order due to a late callback.
- **Unclear rules:** how long is stock held and who can extend the hold?
- **External integrations:** the payment gateway does not guarantee immediate responses.
- **Strong consistency points:** two transactions attempting to reserve the last unit in stock.
- **Time dependencies:** after how long must the system reconcile?
- **Separation opportunities:** Payment has distinct rules and data from Order.

Do not gloss over hard questions just to produce a "clean" diagram. Conflicts are precisely where new language boundaries or explicit rules are needed.

## 8. End-to-End Example: Surveying an Online Ordering Process

Suppose a retail company operates a large application handling ordering, inventory, payments, and shipping. The goal is to understand the domain to identify which parts can operate more autonomously, without yet deciding microservice count.

### 8.1. Defining the Story and Actors

**Main scenario:** a customer selects products, confirms the address, places an order, the system reserves stock, collects payment, and hands off to shipping.

**Involved actors:** customer, support agent, warehouse staff, payment provider, shipping carrier, expiration scheduler, and a manager authorized to handle exceptions.

**Expected outcomes:** a purchase request with a verified state; inventory is not over-committed; collected funds are accurately recorded; only eligible orders are dispatched for delivery.

### 8.2. Sequence of Behaviors to Survey

| Stage | Actor/request | Possible events or outcomes | Rules to verify |
| --- | --- | --- | --- |
| Order placement | Customer submits request | OrderPlaced / OrderRejected | Price at placement time, address, purchase limits |
| Stock reservation | Order flow requests warehouse | InventoryReserved / ReservationRejected | Available stock, hold duration, concurrency contention |
| Payment | Order flow requests payment | PaymentAuthorized / PaymentDeclined / Unknown | Deduplication, callback authentication, timeout window |
| Order confirmation | Flow evaluates conditions | OrderConfirmed | Are both stock hold and payment confirmation required? |
| Handoff | Flow requests shipping | ShipmentRequested / ShipmentRejected | Dispatch eligibility, address, and schedule |
| Cancel/exception | Customer, support, or job | OrderCancelled / CompensationRequested | Cancellation eligibility, refunds, stock release |

What matters is capturing the language and rules confirmed by the business. For example, one model may allow ordering before stock is available, while another accepts orders only after reserving stock. Do not treat an illustrative flow as a universal rule.

### 8.3. Digging into Exceptions to Uncover Boundaries

**Two customers buy the last unit.** Who has authority to decide which request gets the reservation? The answer usually sits in the inventory model holding update authority over available quantities. If Order reads stock and decrements it directly, it is executing warehouse domain logic and risks overselling under concurrent requests.

**Customer is charged, but Order has not received notification.** Payment and Order hold two different kinds of truth. You must survey the "verifying" state, reconciliation rules, and handling of delayed callbacks. You cannot assume "no response received = payment failed".

**Customer cancels while in transit.** "Cancel order" may differ from "return request". Ask at what point shipping can no longer be directly reversed, who authorizes returns, and who decides refunds. This scenario may reveal a separate **Return/Refund** context distinct from Order status.

**Duplicate webhooks.** If a payment provider delivers the same notification multiple times, the system must recognize duplicate transactions and avoid crediting payment or confirming the order repeatedly. An idempotency policy is part of business and integration obligations and must be documented.

**Reservation expired just as payment completed.** Drawing a straight line "reserve stock then pay" is insufficient. Define priority policies, reconciliation owners, and compensating actions when the order cannot be confirmed.

Abnormal scenarios often expose **who owns the truth** more clearly than normal flows.

### 8.4. Terms Emerging from the Scenario

| Concept | Where it appears | Distinction to clarify |
| --- | --- | --- |
| Order | Establishing purchase intent and order lifecycle | Distinct from payment collection transactions |
| Reservation | Recording stock temporarily allocated to a request | Distinct from physical goods issue |
| Available Stock | Quantity commitable under policy | Distinct from physical shelf count |
| Payment Attempt | A single attempt to pay | Distinct from the final payment of an order |
| Settlement | Completing a reconciliation/payout milestone per partner | Distinct from payment request authorization |
| Shipment | Delivery operations | Distinct from overall order status |
| Refund | Transaction returning money | Distinct from physical customer goods return |

Once terms are aligned, they can be used across use cases, events, and API documentation; each context retains the right to use its own tailored model.

### 8.5. Sketching Candidate Bounded Contexts

From the process and language above, initial candidates can be outlined:

- **Order Context:** purchase intent, ordered line items, confirmation criteria, and order lifecycle.
- **Inventory Context:** available stock, reservations, stock release, and commitment-limit policies.
- **Payment Context:** payment attempts, transactions, payment states, and result reconciliation.
- **Shipping Context:** delivery orders, waybills, and transit statuses.
- **Return/Refund Context (needs further survey):** return requests, acceptance criteria, and refund processing depending on business scale.

These are merely **boundary hypotheses** to validate against business consistency needs, change frequency, ownership, and operational cost. A small organization can keep these contexts inside one modular monolith; another organization may have good reasons to deploy some contexts as microservices.

## 9. From Survey Findings to Business Decomposition Hypotheses

Once you have process diagrams, actor tables, and a glossary, the next task is finding clusters with **high internal cohesion** and **low external change coupling**. Do not decide based on table counts, API counts, or the number of steps in a process.

### 9.1. Signs of a Good Boundary

1. **A cohesive rule group changing together:** invariants and states have business reasons to sit close together.
2. **Consistent language:** the same term has a stable meaning inside the boundary.
3. **Defined data ownership:** one authoritative place holds write and interpretation rights for the primary truth.
4. **Natural exchange contracts:** external callers can request capabilities or subscribe to events without knowing internal tables.
5. **Clear team accountability:** a team has sufficient domain knowledge to build, operate, and own outcomes.
6. **Alignment with consistency requirements:** data needing local transactions sits inside a sensible boundary; cross-domain interactions have explicit coordination mechanisms.
7. **Independent deployment value:** important changes can proceed on their own cadence at acceptable cost.

For instance, the rule "do not reserve beyond available stock" should live with reservation and available stock management. If every change to reservation logic requires modifying Order, Checkout, and Inventory simultaneously, revisit how decision authority is allocated.

### 9.2. Context Map: Clarifying Relationships Between Domains

When two bounded contexts must collaborate, specify **what information crosses the boundary, who is the source of truth, and how terms are translated**.

Example:

~~~text
Order Context
  | request reservation: orderId, SKU, quantity
  v
Inventory Context
  | result: reservationId, RESERVED / REJECTED
  v
Order Context

Payment Context
  | transaction notice: paymentId, orderId, verified status
  v
Order Context
~~~

Order needs to know the **reservation outcome**; it does not need to write to Inventory's **available_quantity** column. Order needs to know **payment status sufficient to decide the order**; it does not need to retain Payment's entire internal reconciliation model. When contexts use different names or formats, a data and term translation layer can sit at the integration boundary.

### 9.3. Decisions to Defer During Discovery

- Final container count, repository names, or package structure.
- Message broker, framework, or database engine choices.
- Rigid rules like "one noun = one service" or "one actor = one service".
- Making every task asynchronous.
- Immediate physical extraction before independent deployment needs or operational readiness exist.

Technical factors can be noted as constraints, without letting them replace domain understanding.

## 10. Artifacts to Produce After a Discovery Cycle

A useful survey produces outputs that allow others to verify explanations, rather than leaving behind unannotated diagrams.

### 10.1. Scope Statement

~~~text
Process: Order placement and payment confirmation
Start: Customer submits purchase request
End: Order is confirmed, rejected, or cancelled with reason
Business outcomes: Reliable order state;
                   no over-commitment of inventory;
                   payments are reconciled
Out of scope for this survey: Delivery route optimization
Exceptions to analyze: Out of stock, slow payment,
                       duplicate callbacks, reservation expiry
~~~

### 10.2. Actor and Decision Map

For each role, include job description, triggers, actions, approval authority, data accessed, expected outcomes, and verification contact. For partner systems, add protocol limits, latency, and how final outcomes are determined.

### 10.3. Branched Process Map

Diagrams or tables should show start/end states, events, commands, accountable roles, branching rules, failure paths, compensating actions, and timeouts. Use BPMN, swimlanes, Event Storming, or sequence tables—whichever conveys full meaning clearly.

### 10.4. Context-Scoped Glossary

Each key term has a definition, example, owner, related states, and easily confused meanings. Unresolved terms are marked with open questions and the authority responsible for finalizing the definition; never force two meanings together without evidence.

### 10.5. Decision Log and Open Questions

Example:

| Issue | Impact | Who needs to confirm | How to verify |
| --- | --- | --- | --- |
| Stock hold duration | Expiry flow and late-payment handling | Warehouse ops + product | Review current policy, sample expired orders |
| What does "payment succeeded" mean? | Order state and Payment integration | Finance + payments integration | Read partner contracts, status fields |
| Who can authorize partial refunds? | Authorization and Refund rules | Support + finance | Review approval flows, real cases |
| Are backorders allowed? | Inventory consistency boundary | Business + warehouse | Check pre-order products and customer priority |

This log ensures decomposition hypotheses remain **grounded in business needs**, avoiding technical guesses turning into unowned rules.

### 10.6. Candidate Context and Data Ownership Table

| Candidate context | Capability | Source-of-truth data | Key collaborations |
| --- | --- | --- | --- |
| Order | Order lifecycle management | Order, order lines, confirm/cancel decisions | Inventory, Payment, Shipping |
| Inventory | Stock and reservation management | Stock, reservations | Order, Warehouse |
| Payment | Payment transaction management | Payment attempts, transactions, reconciliation results | Order, Payment provider |
| Shipping | Handoff and delivery management | Shipments, tracking state | Order, shipping carriers |

Ownership is determined by **business meaning and write authority**, not merely where cached copies live. For example, Order may store a projection of payment status for display, while Payment owns the payment source of truth.

## 11. A Sample Survey Workflow for Design Teams

A short, iterative series of sessions can be organized per high-value process:

**Session 1 — Define scenarios and actors.** Pick a clear business outcome, list participants, what each wants, gather real cases, and agree on scope.

**Session 2 — Walk the real flow.** Map actions/events from trigger to outcome; observe approvals, handoffs, waits, and manual steps. Add exception branches.

**Session 3 — Clarify language and rules.** Cross-check contested terms, determine states, invariants, and sources of truth. Write verifiable business examples for each critical rule.

**Session 4 — Cluster and propose boundary hypotheses.** Find clusters with consistent models and responsibilities; record dependencies, contracts, strong-consistency needs, and areas tolerating delayed processing.

**Session 5 — Validate with domain owners.** Walk through one successful case and one failure case to confirm diagrams accurately capture intent. Record decisions, unanswered questions, and data needing further investigation.

This sequence is for reference; sessions can be merged or split depending on complexity. When new answers emerge, revisit and update the process map and glossary. Domain discovery is an iterative learning and refinement process, not a one-off meeting.

## 12. Common Pitfalls and How to Avoid Them

### 12.1. Treating Screens or Databases as the Domain Map

An "Order Management" screen might show payment, inventory, and shipping details. It is a user-facing view, not proof that all displayed data belongs to one context. Likewise, a wide table with many columns does not mean a single domain owns all rules governing those columns.

**Remedy:** ask for the source of truth, business behavior, and who holds write authority; separate display projections from owned data.

### 12.2. Describing Only the Happy Path

Ignoring ambiguous payment outcomes, expired holds, duplicate requests, or cancellations after shipping starts leaves out the parts containing the most critical business rules.

**Remedy:** always capture at least one success case, one failure case, one delayed case, one duplicate case, and one manual-intervention case to clarify alternative paths.

### 12.3. Equating Department Names with Bounded Contexts

Org charts reflect people management; one department may run multiple capabilities, and one capability may span multiple departments. Boundaries may align when reflecting true ownership, but should not be derived mechanically.

**Remedy:** verify terminology, invariants, data, and rate of change before proposing contexts.

### 12.4. Enforcing One Definition Across All Contexts

Terms like "customer", "confirmed", or "completed" can legitimately mean different things in Sales, Payment, and Shipping. Forcing a shared entity or enum typically creates deep coupling and integration misunderstandings.

**Remedy:** scope terms to contexts; document mappings and semantic translations wherever data crosses boundaries.

### 12.5. Naming Events Before Understanding Outcomes

"ProcessPayment" does not state whether payment succeeded, is in flight, or failed. Emitting events prematurely or using vague wording causes consumers to make wrong decisions.

**Remedy:** separate requests from completed facts; clarify the verification source, emission conditions, and exact semantics of each state.

### 12.6. Splitting Services Inside the Workshop

Turning every event, table, or actor into a microservice produces fragmented designs with inflated latency and network chatter. Workshops aim to learn the domain and identify candidate boundaries, not finalize deployment topology.

**Remedy:** group by model, ownership, consistency boundaries, and independent change value. Contexts can remain modules before separate deployment is warranted.

### 12.7. Treating Unverified Survey Docs as "Truth"

A model drawn solely by engineers may look tidy while missing real policies or diverging from operator terminology.

**Remedy:** record example sources, confirming stakeholders, and open questions; walk real cases back past domain experts for verification.

## 13. Practice Exercise: Surveying the Ticket Booking Domain

Imagine an event ticketing platform with three screens: **Book Tickets**, **Payment**, and **Seat Management**. Managers say "tickets are held for 10 minutes", support staff say "tickets are locked", and the payment provider returns status "processing".

### Part A — Identify Actors

List buyers, event organizers, support staff, payment gateway, and expiration processor. For each actor, record their goal, decision authority, data needed, and what they must not do on their own.

### Part B — Map the Process

Outline a flow from seat selection to ticket issuance. Add at least four cases: two buyers selecting the same seat; hold expiration; delayed payment gateway response; customer cancelling after funds are captured.

For each step, document trigger, command, event, state, policy, and who handles exceptions.

### Part C — Clarify Language

Write definitions with examples for **Available Seat**, **Seat Hold**, **Seat Lock**, **Ticket Issued**, **Payment Succeeded**, and **Ticket Cancelled**. Point out where two terms are currently used interchangeably despite having different meanings.

### Part D — Propose Bounded Context Hypotheses

Identify capabilities with distinct ownership and data, such as Booking, Seat Inventory, and Payment; describe each side's source-of-truth data and two key interaction contracts. Present one business change executable within a single context and one requiring coordination across multiple contexts.

The exercise is complete when you can use **one success scenario and one failure scenario** to clearly explain who decides, which data proves the outcome, and what each term means in its context. You do not need to decide how many containers to run.

## 14. Key Takeaways

- **Process surveying** exposes behaviors, decisions, exceptions, wait times, and handoffs that create business value.
- **Actor surveying** distinguishes initiators, decision authorities, and outcome owners.
- **Domain language surveying** aligns definitions per context and reveals where one word carries different meanings.
- **Event Storming, interviews, observation, and real-case verification** complement one another in uncovering domain knowledge.
- **Bounded contexts and microservice candidates** emerge after understanding rules, ownership, data, and rates of change; individual processes, actors, or entities do not predetermine deployment boundaries.
- A useful survey enables traceability from **business scenario → rules and terms → owners → boundary hypotheses**, followed by ongoing validation before implementing architecture.
