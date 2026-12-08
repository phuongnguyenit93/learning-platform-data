# Identifying Actors, Actions, Outcomes, and Required Information

## Why Discover These Four Elements?

Domain-Driven Design (DDD) starts from understanding how the business actually operates. The development team needs to know who is trying to get what work done, which actions they perform, which outcomes count as success, and what information is needed to make decisions. If the team only collects a list of screens, APIs, or data fields, it may build software that matches UI descriptions yet misses how the organization gets work done.

In the **Domain Discovery** chapter, identifying actors, actions, outcomes, and information turns fragmented stories into a verifiable picture. These four elements form the foundation for Ubiquitous Language between domain experts and developers. They also help the team spot rules, handoffs, exceptions, and responsibility boundaries before diving deep into domain model design.

Treat this as a systematic way of questioning when exploring a process. Not every process has exactly one actor, one action, or one outcome. A real-world scenario usually involves multiple participating roles, multiple processing steps, and multiple outcome branches.

After this lesson, learners can:

- Distinguish actors, actions, outcomes, and information within a business scenario.
- Describe a workflow using the language of domain experts.
- Uncover rules and exceptions governing actions.
- Document business outcomes clearly enough for all parties to confirm.
- Use discovery outputs as inputs for subsequent DDD modeling activities.

## Four Elements to Identify

### 1. Actor: Who Participates in or Initiates the Work?

An actor is a role with a goal or responsibility in a business scenario. An actor can be:

- **Humans:** customer, sales staff, warehouse staff, accountant, manager.
- **Organizations or partners:** bank, carrier, supplier, regulator.
- **External systems:** payment gateway, identity verification service, or partner platform.
- **A time- or event-triggered process:** e.g., an end-of-day reconciliation job. In this case, clearly note whether the initiating actor is a schedule, an external event, or an operations role accountable for it.

Describe actors by **role**, not merely by an individual's name, login account, or screen. One person can hold multiple roles; multiple people can also share one role. Roles are what matter to the business model.

During analysis, distinguish these responsibilities:

- The person or organization initiating the request.
- The person directly performing a step.
- The person authorized to decide or approve.
- The person receiving or impacted by the outcome.
- A system or partner supplying information or executing part of the work.

These responsibilities may belong to the same actor, yet do not assume so by default. For example, a customer submits a refund request, customer care checks eligibility, a manager approves exception cases, and accounting executes the refund.

**Discovery questions:** Who wants this work done? Who initiates it? Who has decision authority? Who performs it? Who receives the outcome? Are any external partners or systems involved?

### 2. Action: What Is the Actor Doing and Trying to Achieve?

An action describes what an actor does to achieve a business goal. Express it as a verb tied to a concrete object, such as:

- Submit an order request.
- Confirm delivery details.
- Approve a refund.
- Reserve a room.
- Reconcile a payment.

An action typically has components needing clarification:

1. **Intent:** what does the actor want to achieve?
2. **Trigger:** what causes the action to start?
3. **Preconditions:** what must be true before the action is accepted?
4. **Information used:** what does the actor need to know or supply?
5. **Decision rules:** what criteria determine whether the action is accepted, rejected, or routed elsewhere?
6. **Outcome:** after the action, which business state changes?

Avoid describing actions solely as UI gestures like "click Save button" or technical details like "call POST API." Those descriptions may help when designing UI or systems, yet fail to state business intent. Ask what the user is trying to accomplish when pressing that button.

In DDD, a request expressing intent to change domain state can be viewed as a **command**. For example, "Submit Order" is a request to execute an action. A command may be accepted or rejected depending on business rules. Not every observed action must become a command in the software model; this phrasing helps the team clarify business intent and decisions.

**Discovery questions:** What is the actor doing? Why are they doing it? What triggers the action? Which conditions must be satisfied? Under what cases is the action rejected or requires another person's intervention?

### 3. Outcome: What Changes After the Action?

An outcome is what matters to the business after an action or sequence of actions takes place. Outcomes must be concrete enough for parties to confirm whether work completed, failed, or transitioned to another state.

An outcome can be:

- A request accepted, approved, or rejected.
- An order transitioning from awaiting confirmation to confirmed.
- A payment authorized or declined.
- An appointment booked, rescheduled, or canceled.
- A shipment packed and handed over to the carrier.
- An exception escalated to an authorized handler.

Distinguish **business outcome** from technical response. An "HTTP 200" status, a database row written, or a "Saved" UI toast does not necessarily prove the business goal succeeded. Ask what changed in reality and who recognizes that change.

In DDD, an outcome that has occurred and matters to the domain can often be expressed as a **domain event**. Event names should describe what happened, typically in the past tense: "Order Confirmed," "Payment Approved," "Shipment Handed Over."

Distinguishing command and domain event:

| Perspective | Command | Domain Event |
|---|---|---|
| Meaning | Request to perform something | Record of what has happened |
| Phrasing | Imperative verb phrase | Past-tense event statement |
| Example | Submit order | Order submitted |
| Possibility | Can be rejected | Describes a fact that occurred |

Not every outcome needs to emit a domain event in the final design. Use this concept to spot meaningful business changes, then decide which events need modeling or publishing to other contexts.

**Discovery questions:** How do we know the work is done? Which state changed? Who confirms the outcome? Does the outcome create follow-up obligations or work? If it fails, what is the state and handling?

### 4. Required Information: What Must Be Known to Act and Decide?

Required information is the data or knowledge an actor uses to perform an action, check conditions, and evaluate outcomes. Understand the business meaning of information before thinking about data types or storage.

Information can be categorized by purpose:

- **Input information:** provided by customers, staff, or partners, e.g., item quantity, delivery address, refund reason.
- **Reference information:** looked up to make decisions, e.g., price lists, return policy, credit limits, delivery zones.
- **State information:** shows current status, e.g., sellable stock count, payment status, or approval status.
- **Derived information:** calculated or produced during processing, e.g., total amount, discount amount, confirmation code.
- **Result information:** returned to the actor or used to trigger the next step, e.g., order ID, estimated delivery window, or rejection reason.

For each piece of information, ask further:

- Who supplies it or is accountable for its accuracy?
- Where does it come from and is it reliable?
- Is it mandatory in all cases, or only conditionally?
- Can its value change over time? At decision time, do we need the current value or the value at transaction time?
- If missing, wrong, or conflicting, how does the business handle it?

Specifically, do not assume every field on a form is mandatory business information. A field may serve only UI, reporting, or integration. Conversely, some information vital to business decisions does not appear directly on forms, such as the policy effective at transaction time.

**Discovery questions:** What does the actor need to know before acting? Which info influences the decision? Who owns the source of info? When info changes, does the outcome change?

## Discovering a Workflow Step by Step

The four elements are interconnected. An actor has a goal, performs an action, uses information, and produces an outcome. Business rules decide which actions are allowed and which outcomes can occur. When investigating, follow a concrete scenario from start to finish rather than asking broadly about the whole system.

### Step 1: Lock In Scope and Scenario

Pick a scenario with a relatively clear start and end, e.g., "a customer places an order with home delivery." State the business goal and what is out of scope. If the conversation drifts into returns, warehouse management, or accounting, note the link but split it into a separate scenario for deep analysis.

### Step 2: Identify Actors and Goals

List participating roles. For each role, note goal, responsibilities, and decision authority. Check whether one role is being conflated with another simply because the same person performs both.

### Step 3: Narrate Each Action

Ask domain experts to tell a recent real case. Record each action in the structure "role + verb + object." Ask what triggers the next step, who receives it, and what decisions are made.

### Step 4: Record Information and Rules

At each action, log supplied info, lookup info, and calculated info. Ask why that info is needed. If a value decides the outcome, find the associated rule and identify who can change the rule.

### Step 5: Identify Outcomes and States

Describe what happens after each action. Use verifiable business language, e.g., "order confirmed" instead of "system processed successfully." Record failed, rejected, pending, or approval-required outcomes.

### Step 6: Find Exceptions and Verify

Do not ask only about the standard process. Ask what happens when info is missing, payment fails, stock is short, a partner stops responding, or an approver is absent. Then walk back through the recorded flow with domain experts, using real examples and counter-examples to confirm.

## Example: Customer Placing an Online Order

Suppose the team is exploring the ordering workflow at an online store. This is an illustrative example; specific policies must be confirmed with the actual enterprise.

### Identifying Actors, Actions, Information, and Outcomes

| Actor / Role | Action | Required Information | Business Outcome |
|---|---|---|---|
| Customer | Submit order request | Products, quantities, recipient info, delivery address, payment method, promo code if any | Order request received with reference ID |
| Order processor or order handling capability | Check and decide order acceptance | Order details, applicable prices, fulfillment availability, sales policy | Order accepted, rejected, or routed to exception handling |
| Payment gateway | Execute payment or authorization request | Amount, transaction details, reference ID, permitted authentication data | Payment approved or declined |
| Warehouse staff | Prepare and hand over goods | Confirmed order, items to pick, storage locations, packing requirements | Goods prepared and handed over to carrier |
| Carrier | Receive and deliver parcel | Address, recipient details, parcel ID, delivery requirements | Parcel picked up, in transit, delivered successfully, or delivery failed |

In an enterprise, some steps may be automated or handled by other roles. This table describes business responsibilities to discover, not an assertion that every organization shares the same staffing structure.

### Clarifying Business Decisions

When the customer submits an order, the team needs to ask:

- Which price applies: price when the customer added items to cart or price when submitting the order?
- Can promo codes be combined with other promotions?
- If sellable quantity is insufficient, is the order rejected, backordered, or split into multiple deliveries?
- How are addresses outside the service area handled?
- When is an order considered confirmed: after data validation, after stock reservation, or after payment approval?
- If the payment gateway does not respond, can we retry and how do we prevent double-charging/recording payment twice?

These questions expose governing rules and policies. Answers must come from someone knowledgeable and authorized in the business; developers should not invent policies by guessing.

### Expressing the Flow Using Commands and Domain Events

Part of the flow can be recorded with these intent-and-outcome pairs:

| Intent / Command | Possible Outcome / Domain Event |
|---|---|
| Submit order | Order submitted |
| Confirm order | Order confirmed |
| Request payment authorization | Payment approved or Payment declined |
| Hand over parcel | Parcel handed over to carrier |

These names are phrasings for discussion and discovery. When modeling, the team must agree on the meaning, trigger conditions, and ownership of each event. For instance, "Order submitted" is not synonymous with "Order confirmed"; these two events represent two distinct business milestones.

## Discovery Capture Template

You can use the following table in interviews, workshops, or when reviewing workflows with domain experts:

| Step | Actor / Role | Goal and Action | Information Used | Rule / Decision | Outcome and Next Step |
|---|---|---|---|---|---|
| 1 | Who initiates? | What do they want to accomplish? | What must be supplied? | Initial conditions? | What is recorded? |
| 2 | Who receives? | What is checked or handled? | Which source is looked up? | Acceptance criteria? | Accept, reject, or wait? |
| 3 | Who decides? | Approve or handle exception? | What evidence is required? | Who has authority? | What decision is made? |
| 4 | Who receives outcome? | Perform next step? | What handoff info is needed? | Completion condition? | What is the final state? |

When a scenario branches, add rows for each branch rather than forcing all cases into one linear flow. You can note unclear cases separately to verify in the next discussion.

A short record per action can follow this template:

~~~text
Scenario:
Initiating actor:
Executing / deciding actor:
Goal:
Action:
Preconditions:
Input information and source:
Reference information:
Business rules:
Success outcome:
Alternative / exception outcomes:
Outcome recipient:
Terms to standardize:
Points to verify:
~~~

## Questioning Techniques in Discovery Sessions

Instead of asking "Which data fields does the system need?", ask experts to walk through a concrete case and ask step by step:

**About actors**

- Who typically starts this work? Are there cases where someone else starts on their behalf?
- Who has authority to approve, reject, or modify decisions?
- Are there partners or departments involved that are often overlooked?

**About actions**

- What need does this action address?
- What causes you to perform it at that moment?
- Can this step be skipped? If so, under what conditions?
- What causes the action to stop or transfer to someone else?

**About information**

- What do you need to know to decide?
- Where does the information come from and who is accountable for it?
- What if the information is unavailable or inconsistent?
- Is there information that must remain fixed as of transaction time?

**About outcomes**

- What proves the work is finished?
- Who needs to be notified or continue processing?
- What different outcomes exist besides success?
- When a created outcome must be amended or canceled, how does the workflow run?

Use examples and counter-examples to test definitions. If the expert says "completed order," ask whether a paid but undelivered order counts as completed. If the two sides interpret it differently, that signals a need to clarify terms or separate business states.

## From Discovery Results to DDD Models

Identifying actors, actions, outcomes, and information is not yet designing classes or databases. It is input for the team to understand the business domain and model at the appropriate step.

- **Ubiquitous Language:** roles, actions, states, rules, and events are captured using terms domain experts use. Every term needs a clear definition and accompanying examples.
- **Subdomain:** business capability groups can emerge when grouping actions and rules serving one business goal. Discovery helps the team see what is core, supporting, or generic capability.
- **Bounded Context:** when a term or rule carries different meanings across business groups, that can signal distinct model boundaries. Do not force every department into one model just because they mention the same word.
- **Context Map:** after identifying contexts, the team can clarify dependencies, data exchange, and how contexts collaborate.
- **Entity, Value Object, and Aggregate:** knowledge about identity, rules, invariants, and lifecycles helps spot domain concepts potentially needing modeling. Do not turn every noun in an interview into an entity or every group of fields into an aggregate.
- **Repository and Domain Event:** once model boundaries and responsibilities are understood, the team decides how to retrieve domain objects and which events must be published to other parts of the system.

A supporting technique is **Event Storming**. The team and domain experts can place domain events in chronological order, then add commands, actors, policies, and related external systems. Points with heavy debate, many exceptions, or differing interpretations are usually where deeper discovery is needed. Event Storming facilitates discussion; it does not replace verifying rules and responsibilities with knowledgeable domain people.

## Common Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Treating screens or accounts as actors | Misses real roles and responsibilities | Record business roles and their goals |
| Describing actions by UI gestures | Fails to understand business intent behind gestures | Use business verbs and objects |
| Treating technical responses as business outcomes | Unknown if business work truly completed | Identify states and changes recognized by experts |
| Recording only the happy path | Software mishandles rejections, waits, and exceptions | Ask about failure and boundary cases |
| Treating all data fields as mandatory | Model gets dictated by current forms | Ask which info affects decisions and under what conditions |
| Merging multiple roles because one person performs them | Blurred accountability and authority | Analyze by role, not individual identity |
| Rushing to turn nouns into entities or DB tables | Model reflects data structure instead of domain rules | Verify identity, lifecycle, behavior, and invariants first |
| Assuming a term has the same meaning everywhere | Ubiquitous Language becomes ambiguous | Record examples, definitions, and usage contexts |

## Completion Criteria for a Discovery Pass

A scenario is explored well enough to move to the next analysis step when the team can clearly answer:

1. When does the scenario start and what is the business goal?
2. Which roles initiate, execute, decide, and receive outcomes?
3. Which actions does each role perform and why?
4. What information is supplied, looked up, or generated; what are its sources and reliability?
5. Which rules decide whether an action is accepted, rejected, or forwarded?
6. What success, failure, pending, and exception outcomes can occur?
7. Have key terms been confirmed by domain experts with illustrative examples?

If answers remain unclear, clearly record assumptions and who needs to verify them. A good model starts from verified understanding, not from details developers guess on their own.

## Conclusion

Identifying actors, actions, outcomes, and information is a foundational approach to domain discovery in Domain-Driven Design. These four elements help the team understand who does what, what they need to know, which rules they follow, and what changes they produce. When verified against real scenarios and aligned terminology, discovery outputs become a reliable basis for identifying subdomains, bounded contexts, and building an appropriate domain model.
