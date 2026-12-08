# Reviewing Models with Concrete Scenarios Instead of Just Class Diagrams

In Domain-Driven Design (DDD), a domain model must explain how the business actually operates. A class diagram may show that `Order` is associated with `Customer`, `OrderLine`, and `Payment`, yet it still fails to answer what happens when a customer places an order for the last unit of a product, a payment times out, the warehouse reserves stock successfully but the order is cancelled, or staff process an overdue delivery request.

Therefore, when reviewing a model, use **concrete business scenarios** to test concepts, behaviors, invariants, aggregate boundaries, and relationships between Bounded Contexts. Class diagrams remain useful for discussing structure, but they offer only one perspective. Scenarios show whether the model can explain behavior over time, actor decisions, boundary conditions, and outcomes after each step.

This article guides how to prepare, facilitate, and record a scenario-based model review; how to turn real-world examples into rules, commands, events, and tests; along with an end-to-end example covering ordering, inventory reservation, and payment. The goal is to help domain experts and developers validate the model against real work rather than merely judging class names or relationship arrows.

## 1. Why Viewing Class Diagrams Alone Is Not Enough

A class diagram describes structure at a single point in time: which classes exist, which classes reference which, and what one-to-many or inheritance relationships look like. Yet business operations always unfold over time. A process may start in one state, receive an event, check a policy, transition state, and then create an obligation for another department.

For example, a diagram might show:

```mermaid
classDiagram
    Customer "1" --> "0..*" Order
    Order "1" *-- "1..*" OrderLine
    Order "1" --> "0..1" Payment
    Order "1" --> "0..1" Shipment
```

The diagram above does not answer:

- Can an `Order` exist before a `Payment` exists?
- When does the warehouse reserve stock, and does the reservation expire?
- Is a `Payment` in the `AUTHORIZED` state already considered payment completion?
- If the payment provider processed the request but the response timed out, what should the system do?
- Can one order produce multiple shipments?
- Who is allowed to cancel an order after the shipment has been handed over to the carrier?
- When an operation fails, which state must be preserved for recovery?

If a team looks only at structure, each person can imagine a different process. Subsequent code then often contains assumptions never confirmed by a domain expert.

### 1.1. Structure Does Not Prove Valid Behavior

A class with a `status` field does not tell you which states are permitted. An `Order -> Payment` relationship does not explain how payment can be retried, voided, or captured. An association between `Order` and `Shipment` does not establish whether the relationship is one-to-one or one-to-many in all cases.

Scenarios ask directly: “When an actor does this under these conditions, what must the system decide and how does state change?”

### 1.2. Class Names Can Be Right While Semantics Are Still Wrong

Two people might agree that the system needs a `Reservation` class, yet one understands it as a temporarily held quantity while the other understands it as a commitment with an identity, expiration, and lifecycle state. Identical names are not enough to form a Ubiquitous Language.

When walking through a scenario, domain experts must explain when a reservation is created, who owns it, what causes it to expire, and what action releases it. Those answers are what validate semantics.

### 1.3. Scenarios Expose Missing Parts of the Model

A model might explain the happy path yet lack ways to represent unknown outcomes, duplicate operations, resource contention, or compensating actions. Concrete scenarios surface those gaps before they become production incidents.

## 2. What Is a Scenario-Based Model Review?

A scenario-based model review is a way to inspect a model using one or more scenarios describing actors, goals, initial conditions, actions, business decisions, and expected outcomes. The group uses scenarios to trace through the model and ask which concepts, behaviors, and boundaries represent each step.

A good scenario is more than a short user story sentence. It is concrete enough for participants to agree on:

- Who or which system initiates the action?
- What outcome do they want to achieve?
- What state and data already exist?
- Which conditions must be checked?
- Which context owns the decision?
- What changes and what stays unchanged?
- Which events or notifications are produced?
- If a step fails, how does the system react?

### 2.1. Scenarios Differ from General Use Cases in Detail Level

The use case “Place Order” may describe a broad goal. The scenario “A customer orders two units, the warehouse has only one unit left, and backorders are not allowed” is a concrete example that tests one business branch.

One use case can have many scenarios:

- Successful order placement.
- Out of stock before reservation.
- Two customers concurrently ordering the last unit.
- Payment declined.
- Payment timed out, yet the provider authorized it.
- Customer requests cancellation after shipment has been created.

### 2.2. A Scenario Is Not an Implementation Description

Do not start with “controller calls service A, then repository B.” Describe what the actor does and the business outcome required. Only afterward does the team decide which module, aggregate, application service, event, or adapter carries out each responsibility.

## 3. Structure of a Review-Ready Scenario

The following structure can be used:

| Component | What Needs Clarification | Example |
|---|---|---|
| Name | Prominent outcome or situation | Payment times out after provider has authorized |
| Actor | Person or system initiating | Checkout application / customer |
| Goal | What the actor wants to achieve | Complete order placement without duplicate authorization |
| Trigger | Starting event | Customer clicks confirm order |
| Preconditions | Initial state | Valid draft order, active reservation held |
| Main flow | Normal steps | Send authorization, receive result, confirm order |
| Alternate/exception flow | Other branches or errors | Timeout, decline, reservation expired |
| Business rules | Decision rules | Retries must use the same idempotency key |
| Postconditions | State after processing | Payment has queryable outcome, order is not falsely confirmed |
| Evidence | Verifiable trace | Payment reference, event ID, audit record |

There is no need to force a rigid form for every scenario. This structure helps avoid missing actors, initial states, or verifiable outcomes.

### 3.1. Write Conditions with Concrete Facts

Avoid: “If stock is insufficient, handle appropriately.”

Prefer: “Product SKU-10 has one available unit. Two requests for one unit each arrive nearly concurrently. Only one reservation is accepted; the remaining request receives an insufficient-stock result.”

Concrete facts help the team recognize capacity invariants and concurrency control needs.

### 3.2. Specify Timing and Ordering Explicitly

If a rule depends on time, state exact timestamps and timezone. If two actions can occur concurrently, do not assume a sequential order. Define what must hold true regardless of execution order.

### 3.3. Distinguish Business Outcomes from Technical Outcomes

“HTTP 200” is a technical outcome. “Payment has been authorized” is a business fact. “No response received within 3 seconds” is the caller’s observation—it does not prove payment failed. Scenarios must keep these levels distinct.

## 4. Choosing Scenarios to Test the Model

You do not need to enumerate every imaginable possibility. Choose scenarios that are likely, high-impact, or test an important modeling decision.

### 4.1. Happy Path

Tests the normal end-to-end business flow. It helps spot missing core concepts and steps.

### 4.2. Alternate Path

Tests business-permitted variations, such as cash on delivery or split shipments.

### 4.3. Rejection Path

Tests rejection conditions: out of stock, insufficient credit limit, unauthorized actor, or state disallowing the action.

### 4.4. Boundary Case

Tests exact deadline moments, threshold quantities, single-line orders, amounts at limits, or timezone changes.

### 4.5. Failure/Unknown Outcome

Tests timeouts, duplicate messages, mid-process consumer crashes, unavailable providers, or indeterminate results.

### 4.6. Concurrency Scenario

Tests two actors modifying the same resource or performing the same action simultaneously. This is an effective way to test aggregate boundaries and invariant protection mechanisms.

### 4.7. Policy-Change Scenario

Tests when a rule changes: regional shipping fees, reservation hold durations, credit limits, or cancellation conditions. Where in the model can that change be represented?

### 4.8. Recovery Scenario

Tests how a process resumes after one part has committed and a subsequent part fails. Which context owns compensating actions? Where is workflow state stored?

## 5. Scenario-Based Model Review Process

A review session can be structured in these steps:

1. Pick one use case and one concrete scenario.
2. Invite the domain expert, developers, and relevant operations staff.
3. Read the scenario in business language, confirming the actor and goal.
4. Walk step by step and ask which concept is responsible for each decision.
5. Record before/after state, invariants, and transition conditions.
6. Identify meaningful events, commands, policies, and side effects.
7. Check ownership: which Bounded Context decides, and which only consumes the outcome?
8. Test exception branches, boundary data, and technical failures.
9. Record unanswered questions instead of guessing.
10. Update the model, glossary, scenarios, and tests once agreed.

```mermaid
flowchart TD
    A[Select use case] --> B[Write concrete scenario]
    B --> C[Domain expert confirms semantics]
    C --> D[Walk step by step through model]
    D --> E[Check state, invariants, ownership]
    E --> F{Does model explain it?}
    F -->|Not yet| G[Record gaps and questions]
    G --> H[Propose concept / rule / boundary]
    H --> D
    F -->|Yes| I[Convert to tests and docs]
    I --> J[Re-review related scenarios]
```

### 5.1. One Facilitator, But No Monopoly on Answers

The facilitator keeps the review focused on the scenario, captures terms, and prevents discussion from drifting into framework debates. Domain experts confirm business rules; developers clarify how to represent them in the model; operations staff raise real-world edge cases and recovery procedures.

Do not let developers answer policy questions on behalf of domain experts. Nor should existing diagrams or code be treated as final proof that a rule is right.

### 5.2. Stop When a Question Is Undecided

If the team does not yet know whether an order expires strictly at the deadline or after the deadline, record the question and who has authority to answer it. Do not arbitrarily pick `>` or `>=` and turn it into an unconfirmed business rule.

## 6. End-to-End Example: Ordering, Stock Reservation, and Payment

An online store allows customers to order products. During checkout, the system must reserve inventory, authorize payment, and confirm the order. Each Bounded Context owns its own data and invariants:

- Sales owns Orders and sales commitments.
- Inventory owns stock and reservations.
- Payment owns authorizations, captures, and refunds.
- Shipping owns shipments and delivery progress.

### 6.1. Scenario A — Successful Order Placement

**Initial facts:**

- Customer C-10 orders two units of SKU-10.
- Inventory has five available units.
- Pricing and shipping address are valid.
- Payment provider is available.

**Flow:**

1. Checkout receives the order request.
2. Sales creates or prepares the Order in an appropriate state.
3. Sales requests Inventory to reserve two units with a stable `reservationId`.
4. Inventory confirms the reservation.
5. Sales requests Payment to authorize the required amount.
6. Payment returns the payment reference and authorization status.
7. Sales confirms the Order and stores traceable references.
8. Sales emits `OrderConfirmed` for interested consumers to react.

**Model review questions:**

- Is the Order created before or after stock reservation? If before, what is its initial state?
- Is `Reservation` a separate Entity or part of the `Stock` aggregate?
- Who protects the invariant against reserving more than available quantity?
- Does `PaymentAuthorized` mean funds have already been collected?
- Is the Order confirmed only after both reservation and authorization succeed?
- Which events are facts that occurred and which are merely action requests?

### 6.2. Scenario B — Out of Stock

**Facts:** SKU-10 has only one unit left; the customer requests two units and backorders are not permitted.

Inventory rejects the reservation. Sales must return an appropriate outcome to the customer and must not confirm the Order as if stock had been reserved.

**Questions:**

- Should an Order be created in `REJECTED` or `PENDING` status?
- If a draft Order was already created, is it kept for the customer to edit or closed?
- Should `OrderConfirmed` be emitted? The answer must be no if the order is not confirmed.
- Does Inventory need to persist the rejection or simply return a result to the command?

This scenario tests the boundary between Order and Reservation, as well as the semantics of order statuses.

### 6.3. Scenario C — Payment Timeout After Provider Authorization

**Facts:**

- Inventory has successfully reserved stock.
- Payment receives `AuthorizePayment` and the provider authorizes it.
- The response is lost on the network; Sales experiences a timeout.

Sales cannot conclude that payment failed. It must maintain an unknown-outcome state, query by operation ID, or retry with the same idempotency key. It must not create a new authorization with a different key merely because no response was received.

**Questions:**

- Does Payment persist the operation ID before calling the provider?
- Who owns the outcome lookup process?
- Does Order display `PAYMENT_PENDING`, `PAYMENT_UNKNOWN`, or another status?
- Does the reservation have a deadline, and how is it handled while payment is unknown?
- If the provider confirms authorization succeeded, what is the next step?
- If the provider confirms it was never processed, is it safe to retry?

### 6.4. Scenario D — Two Customers Buying the Last Unit

**Facts:** Inventory has one available unit. Two reservation requests arrive nearly simultaneously.

The only valid outcome is that at most one reservation succeeds. Implementation may use optimistic locking, atomic updates, constraints, or other mechanisms, but the model review must identify the invariant and owner first.

**Questions:**

- Which aggregate protects available quantity?
- If `Reservation` is a separate aggregate, what mechanism prevents two aggregates from claiming the last unit?
- How is the losing request’s outcome represented?
- Can a retry turn a failed request into a success if stock is later released?
- Do we need to distinguish `OUT_OF_STOCK` from `CONCURRENCY_CONFLICT`?

### 6.5. Scenario E — Customer Cancels After Shipment Handover

Shipping has already handed the parcel to the carrier. The customer requests cancellation.

This is no longer a simple `Order.cancel()` operation once goods are in the carrier network. It may require a recall request, delivery refusal, or a separate return/refund process.

**Questions:**

- Can Sales accept the cancellation request while recording `CANCELLATION_REQUESTED`?
- Does Shipping own deciding whether the parcel can be recalled?
- When does Payment issue a refund?
- Who notifies the customer of the final result?
- If recall fails, what is the order’s status?

This scenario can reveal that a single `CANCELLED` enum value was conflating cancellation requested, confirmed cancellation, and the return process.

## 7. Stepping Through the Model: Questions to Ask

When reading a scenario, do not jump immediately to “which class handles this?” Follow these layers of questions.

### 7.1. Questions About Language

- What do domain experts call this action?
- Does the term mean the same thing across all Bounded Contexts?
- Are “placed,” “confirmed,” and “paid” three distinct facts?
- Is any word being used for both a command and an event?

### 7.2. Questions About State and Lifecycle

- Which entities exist before and after the action?
- Which states are allowed?
- What conditions trigger state transitions?
- Are there deadlines, effective dates, or unknown states?
- Can the action be repeated?
- Can it be reversed, and up until what point?

### 7.3. Questions About Invariants

- What must always remain true?
- Who or what could violate it?
- Must the invariant hold within one transaction or across multiple contexts?
- If two commands run concurrently, what is a valid outcome?
- Can an invalid state be expressed through the public API?

### 7.4. Questions About Ownership

- Which context owns the decision?
- Do other contexts need a command, a query, or an event?
- Are consumers re-implementing provider rules on their own?
- Is any internal Entity or ORM model leaking across the boundary?
- Who is responsible when a contract cannot be mapped?

### 7.5. Questions About Persistence and Recovery

- Which state must be saved before calling an external system?
- If the process stops between two steps, how does it resume?
- Which events must be recorded in the same transaction?
- Are retries idempotent?
- Is compensation or reconciliation needed?

## 8. From Scenarios to Commands, Events, and Policies

Scenarios are the language of discussion. Once semantics are confirmed, the group can translate each step into appropriate models and contracts.

Example from Scenario A:

| Sentence in Scenario | Possible Corresponding Domain/Technical Concept |
|---|---|
| Customer requests to place order | `PlaceOrder` command |
| Sales validates the order | `Order` aggregate behavior |
| Request to reserve two units | `ReserveStock` command |
| Inventory confirms stock held | `StockReserved` event/result |
| Payment authorization succeeds | `PaymentAuthorized` event |
| Sales confirms the order | `OrderConfirmed` event |
| System receives no response | `UNKNOWN` outcome, query/retry by operation ID |

Not every step in a scenario needs its own class or event. Name something when it expresses a meaningful concept, decision, or contract. A purely technical step such as JSON serialization does not need to become a domain concept.

### 8.1. Commands Express Intent

`ReserveStock` is a request to perform an action. Inventory may accept or reject it. Do not name that command `StockReserved`, because event names must describe what has already happened.

### 8.2. Events Express Facts

`StockReserved` is emitted only after Inventory has confirmed the reservation. Consumers may react, but must not assume an event is a command forcing every consumer to act the same way.

### 8.3. Policies Explain Decisions

If an order can be confirmed only when the reservation is active and payment authorization is valid, a policy or application workflow can coordinate the outcomes. Each aggregate’s internal invariants remain protected by that aggregate.

## 9. Testing Aggregate Boundaries with Scenarios

A class diagram may show `Order` containing `OrderLine`, yet fail to indicate whether `Payment` or `Reservation` belongs in the same aggregate.

Use scenarios to ask:

- Which data must be updated atomically to preserve invariants?
- Is it necessary to load the entire object graph to execute the behavior?
- Do the two parts have different lifecycles and owners?
- Can they change independently or experience different concurrency loads?
- If one part fails, can the other remain in a valid intermediate state?

For example, `Order` and `InventoryReservation` usually belong to different contexts. One order can create multiple reservations, or a reservation can expire independently. Merging them into one aggregate merely because checkout needs both pulls Inventory invariants into Sales.

### 9.1. Do Not Use Transaction Boundaries to Hide an Unclear Model

One large transaction updating Order, Inventory, and Payment may make the happy path look simple, but if the three contexts have separate owners, that transaction tightly couples boundaries. Failure scenarios will show what happens when one part commits or an external system fails to respond.

### 9.2. Concurrency Scenarios Are a Key Aggregate Test

If two customers buy the last unit at the same time, a model relying solely on reading `availableQuantity` and decrementing it in memory may fail to protect the invariant under concurrency. Verify with integration tests using real persistence/locking once the rule is defined.

## 10. Combining Event Storming and Example Mapping

Scenario-based review works well alongside other collaborative techniques.

### 10.1. Event Storming

Event Storming helps the group arrange domain events along a timeline, then identify related commands, actors, policies, and external systems.

For the ordering example, events might include:

```text
OrderPlaced
StockReserved
PaymentAuthorized
OrderConfirmed
ShipmentCreated
ShipmentDelivered
```

Questions and disagreements can be noted separately. Do not turn every sticky note into an actual event in code; the goal is to discover language and business flow first.

### 10.2. Example Mapping

Example Mapping typically separates:

- Story or use case to understand.
- Business rules.
- Concrete examples proving the rules.
- Unanswered questions.

Example:

| Story | Rule | Example | Question |
|---|---|---|---|
| Cancel order | Cannot cancel via standard flow after shipping handover | Shipment handed over | Is there a recall process? |
| Reserve stock | Cannot reserve beyond available quantity | 1 left, two concurrent requests | Can the losing request retry? |
| Confirm order | Requires valid reservation and payment authorization per policy | Payment timeout | What is the order state during lookup? |

### 10.3. When to Use Which Technique?

Event Storming is suited for exploring broad flows and cross-context relationships. Example Mapping is suited for clarifying rules and examples for a single story. A detailed scenario walkthrough is suited for tracing through the model and verifying each decision. All three can be combined depending on workshop scope.

## 11. Turning Scenarios into Acceptance Tests

Once domain experts confirm a rule, the scenario can be converted into Given-When-Then or tests at the appropriate level.

Example:

```gherkin
Feature: Reserve stock during checkout

  Scenario: Only one customer reserves the last unit
    Given SKU-10 has 1 available unit
    When two checkout requests each reserve 1 unit concurrently
    Then exactly one reservation is accepted
    And available quantity is 0
    And no accepted reservation is duplicated
```

Timeout example:

```gherkin
Scenario: Payment authorization response is lost
  Given an authorization request has operation ID PAY-OP-10
  And the provider has authorized the payment
  When the caller times out before receiving the response
  Then the payment outcome is recorded as unknown
  And a retry uses the same idempotency key
  And no second authorization is created
```

Acceptance tests describe observable behavior. Do not put implementation details like repository names or private method ordering into scenarios.

### 11.1. Scenario Tests Do Not Replace All Other Test Types

An acceptance test can verify an end-to-end flow, but it does not replace unit tests for invariants or integration tests for locking. Keep each test at its proper layer:

- Unit test: behavior and invariants of Entity/Aggregate/Policy.
- Application test: use case orchestration.
- Integration test: transactions, persistence, unique constraints, optimistic locking.
- Contract test: producer/consumer agreement on schema and semantics.
- Acceptance test: business outcomes observable by actors.

## 12. Recording Gaps, Decisions, and Disagreements

A review session is valuable even if not every question is resolved. What matters is capturing what was agreed and what remains open.

### 12.1. Categorizing Findings

- **Confirmed rule:** confirmed by a domain expert.
- **Model gap:** scenario cannot be clearly represented by the current model.
- **Ambiguous term:** a term carries multiple meanings.
- **Ownership gap:** unclear which context/team decides.
- **Technical constraint:** persistence, concurrency, or integration requirement to verify.
- **Open question:** question requiring an authoritative answer.

### 12.2. Record Decisions, Not Just Conclusions

Example:

```text
Decision: Payment timeout is an unknown outcome, not a decline.
Reason: Provider may have committed authorization before response loss.
Model impact: Payment operation stores stable operation ID and status UNKNOWN.
Follow-up: Payment team confirms provider lookup semantics and timeout policy.
Owner: Payment context owner.
```

A good decision records rationale, impact, and an owner. When the domain or provider changes, the team can revisit the assumptions.

### 12.3. Clarify Disagreements Through Examples

If one person says “the order is confirmed when payment succeeds” and another says “the order is confirmed when stock is reserved,” ask each to give an example and explain what “confirmed” means. They may be talking about two different states: `PaymentAuthorized` and `OrderConfirmed`.

Do not settle disagreements by rushing to pick a class name. Identify the actors, decisions, entitlements, and consequences in each case.

## 13. Documentation That Should Come Out of a Model Review

Useful collaboration documentation should reflect confirmed decisions and stay updatable when the model changes.

A lean documentation set may include:

- Scenario catalog: list of key scenarios and owners.
- Domain glossary: terms, definitions, and applicable contexts.
- State transition matrix: states, actions, guards, and outcomes.
- Context Map: Bounded Contexts, relationships, and contracts.
- Decision record: decisions, rationale, assumptions, and impacts.
- Acceptance examples: testable scenarios.
- Open questions: unanswered questions and responsible assignees.

There is no need to create a separate document for every conversation. Prioritize artifacts that help the team understand, implement, test, and operate the domain.

### 13.1. Documentation Must Have Owners and Review Triggers

An unmaintained glossary quickly becomes a source of misunderstanding. Every artifact needs an owner and clear changes that trigger a review.

### 13.2. Do Not Let Diagrams Replace Examples

Diagrams show structure or high-level flows; scenarios show concrete meaning. Good documentation links the two: every major aggregate or event has scenarios demonstrating why it exists.

## 14. Evaluating a Model Across Multiple Scenarios

A model should not be accepted just because it explains one example well. Select a set of scenarios covering key decisions.

| Scenario Group | What to Verify |
|---|---|
| Happy path | Does the model express the core flow? |
| Alternate path | Are business variations expressed naturally? |
| Rejection | Are rules and rejection reasons clear? |
| Boundary/time | Do deadlines, thresholds, and effective times have clear semantics? |
| Concurrency | Are invariants protected under concurrent operations? |
| Duplicate/retry | Are repeated actions safe and deterministic? |
| Failure/recovery | Are partial states and compensations modeled? |
| Cross-context | Are owners, contracts, and mappings clear? |
| Policy change | Can changing rules be localized and tested? |

### 14.1. Not Every Scenario Needs the Same Depth

Simple flows may need only a single Given-When-Then example. Scenarios involving payment timeouts or concurrent reservations require deeper detail because money and inventory are at risk.

### 14.2. Prioritize Scenarios That Expose Invariants

If a scenario could cause overselling, double charging, or confirming invalid orders, it has high review value. Prioritize those cases ahead of UI details that have little impact on the model.

## 15. Signs a Model Has Not Passed Review

- Participants cannot agree on the meaning of a state or term.
- The happy path works, but timeouts, cancellations, or retries cannot be explained.
- A scenario forces callers to mutate internal fields directly.
- No context can be identified as owning the decision.
- It is unclear which aggregate protects an invariant.
- Events are emitted before the action is confirmed.
- Commands, events, and current states are conflated.
- Outcomes cannot be described when two actions happen concurrently.
- Documentation consists only of class diagrams without examples or rules.
- Tests verify implementation details rather than proving business outcomes.

When these signs appear, record model gaps and adjust the model or scenario. Never force a scenario into the current structure merely because a diagram has already been drawn.

## 16. Model Review Anti-Patterns

**Showing only class diagrams.** Participants evaluate class names without checking behavior. Walk through a scenario from trigger to postcondition.

**Starting from the database schema.** Fields and foreign keys reflect storage, not necessarily domain concepts. Ask about business operations first.

**Using vague examples.** “Retry on error” is not enough. Specify what error, whether side effects committed, and which keys are preserved.

**Reviewing only the happy path.** A model can fail immediately upon rejection, timeout, or concurrency. Include alternate and failure scenarios.

**Letting developers decide semantics alone.** Developers can propose models, but domain experts must confirm business rules.

**Showing experts only diagrams.** Diagrams may be distant from everyday language. Tell situations using concrete examples and terms they recognize.

**Confusing HTTP responses with business facts.** A timeout does not mean a command failed; HTTP 200 does not by itself define a domain outcome.

**Turning every step into a class or event.** Create a concept only when it has clear semantics or responsibility.

**Not recording open questions.** The group fills in assumptions to wrap up the review quickly, and code later locks in wrong assumptions.

**Not linking scenarios to tests.** Rules are agreed upon without tests protecting them, letting behavior drift as code changes.

**Unowned documentation.** Scenario catalogs and glossaries quickly grow stale when nobody maintains them.

## 17. Preparing and Facilitating a Review Session

### Before the Review

1. Select one important use case and 2–4 representative scenarios.
2. Gather real facts from operations, support, or domain experts.
3. Prepare the current glossary, Context Map, and relevant models.
4. Highlight assumptions and unanswered questions.
5. Invite people with rule-confirmation authority and people who understand technical execution paths.

### During the Review

1. Read the scenario in business language.
2. Confirm the actor, goal, and preconditions.
3. Step through one step at a time; at each decision ask “who decides and based on which rule?”
4. Record states, events, invariants, and owners.
5. Test an error branch or boundary case.
6. Separate agreed facts from assumptions and open questions.
7. End each scenario with clear postconditions.

### After the Review

1. Update the glossary, model, and Context Map if new decisions were made.
2. Turn confirmed rules into acceptance examples or unit tests.
3. Assign owners and deadlines to open questions.
4. Link scenarios to related tickets or decision records.
5. Re-review affected scenarios whenever the model changes.

## 18. Short Review Notes Example

```text
Scenario: Payment provider timeout after authorization

Confirmed facts:
  - Provider may authorize before the caller receives a response.
  - Timeout does not prove that authorization failed.

Rules:
  - A retry uses the same idempotency key.
  - Payment outcome remains UNKNOWN until queried or confirmed.

Model impact:
  - Payment owns PaymentOperation and provider reference.
  - Sales does not infer payment status from network timeout.

Open questions:
  - Provider lookup consistency delay?
  - Maximum reservation hold duration during UNKNOWN outcome?

Owners:
  - Payment team: provider lookup and idempotency semantics.
  - Sales team: customer-facing order state.
  - Inventory team: reservation expiry policy.
```

These notes are brief yet actionable: they record facts, rules, model impact, questions, and owners. The team does not need to transcribe the entire conversation.

## 19. Evaluation Checklist

Before concluding a model review, check:

- Does the scenario have a concrete actor, trigger, goal, and preconditions?
- Were the main flow and at least one important alternate/failure path examined?
- Are facts about timing, quantities, and ordering clear?
- Have domain experts confirmed terms and rules?
- Does each decision have an owner in the right Bounded Context?
- Are before/after states and invariants identified?
- Are commands, events, and queries kept distinct?
- Do aggregate boundaries protect invariants in real-world situations?
- Were concurrency, duplicates, timeouts, and recovery considered where relevant?
- Are business outcomes distinguished from technical errors?
- Can the model represent the scenario without callers mutating internal state?
- Are open questions and assumptions clearly recorded with owners?
- Are scenarios linked to tests or acceptance criteria?
- Were the glossary, Context Map, and decision records updated?
- Is someone responsible for maintaining the documentation after the review?

## 20. Self-Check Questions

1. Why is a class diagram insufficient to prove a domain model accurately reflects the business?
2. How does a scenario-based model review differ from reading use cases or reviewing code?
3. What components should a scenario contain to effectively validate a model?
4. Why must technical timeouts be distinguished from business outcomes?
5. Which types of scenarios help test a model beyond the happy path?
6. In the ordering example, why does `PaymentAuthorized` not necessarily mean `OrderConfirmed`?
7. How does the scenario of two customers buying the last unit help test invariants and aggregate boundaries?
8. At which steps do Event Storming and Example Mapping support model reviews?
9. How can confirmed scenarios be turned into acceptance tests without locking in implementation details?
10. How should disagreements and open questions be recorded so assumptions do not turn into rules?

## Conclusion

Reviewing a model with concrete scenarios helps a team check whether the domain model explains behaviors, decisions, states, invariants, and business exceptions. Class diagrams remain useful for discussing structure, but scenarios reveal how concepts interact over time and who owns each decision. Choose scenarios with clear facts, walk through main flows and failure paths with domain experts, record rules alongside unanswered questions, and turn confirmed examples into owned tests and documentation. When a model withstands multiple critical scenarios, the team has stronger grounds to trust that it reflects the domain and can continue to evolve.
