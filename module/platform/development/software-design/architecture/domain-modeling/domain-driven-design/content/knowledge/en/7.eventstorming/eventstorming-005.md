# Identifying Unclear Points, Conflicts, and Areas Needing Further Exploration

In Domain-Driven Design (DDD), EventStorming helps multiple roles explore a business process together by arranging events along a timeline. The value of the session does not lie solely in producing a process diagram. When events, actions, decisions, and exceptions are placed side by side, the team can see gaps in information, conflicting interpretations, and areas requiring deeper discussion with domain experts.

These points are commonly called **hotspots** — focal points needing attention. A hotspot can be an unanswered question, two roles describing the same situation differently, a rule with unclear conditions, a manual handling step, or an external dependency not yet understood. Identifying and addressing hotspots helps the team avoid turning assumptions into rules in the domain model, while pinpointing the exact topics that need further investigation.

## 1. EventStorming and the Role of Hotspots

**EventStorming** is a collaborative workshop technique introduced by Alberto Brandolini, using visual notes to explore how a business operates. Participants usually start with domain events that have happened, arrange them chronologically, and then add commands, roles, policies, external systems, and other necessary information.

Common note types in EventStorming:

| Element | Meaning | Example |
| --- | --- | --- |
| **Domain Event** | Business occurrence that has happened, usually named in the past tense. | `OrderPlaced`, `PaymentReceived`, `ShipmentDispatched`. |
| **Command** | Request to perform an action. | `PlaceOrder`, `ConfirmPayment`, `CancelOrder`. |
| **Actor** | Person or role initiating an action. | Customer, warehouse operator, support agent. |
| **Policy** | Rule or reaction triggered by an event. | When payment is confirmed, request stock reservation. |
| **Read Model** | Information read to support a decision or action. | Order status screen, list of sellable stock. |
| **External System** | External system participating in the process. | Payment gateway, shipping carrier. |
| **Aggregate** | Model boundary responsible for handling commands and protecting invariants. | `Order`, `Payment`, `Shipment`. |
| **Hotspot** | Question, disagreement, risk, or point not yet clearly understood. | "When payment arrives late, is the order held or auto-cancelled?" |

Note colors can vary across variants or practice groups. A common convention is orange for Domain Event, blue for Command, yellow for Actor, purple for Policy, and pink or red for Hotspot. The team should agree on a legend before starting; the meaning of each element matters more than the color.

A hotspot is neither a mistake by participants nor proof that the current model is wrong. It marks a spot where understanding is not yet solid enough to make a decision. Seeing a hotspot is a positive outcome of the workshop because the team has exposed something previously hidden in isolated conversations.

## 2. Why Identify Unclear Points and Conflicts?

A business process told aloud often sounds linear: the customer places an order, pays, the warehouse packs it, and the carrier delivers it. Yet upon asking closely, the team may uncover many questions:

- Is the order created when the customer clicks place order or after payment succeeds?
- At what point does the warehouse reserve stock, and for how long?
- If payment fails yet money was still deducted, who handles it?
- If only part of the order is delivered, is the order completed?
- Who has authority to cancel an order after the parcel has been handed over to the carrier?
- Can statuses from the payment gateway or shipping carrier arrive late or repeatedly?

If the team skips these questions, each person may make their own assumption. A developer may understand "delivered" as having left the warehouse, while customer support understands it as received by the customer. One person thinks an order can only be cancelled before packing, while another thinks it can be cancelled up until handover. When those assumptions are implemented into different parts, the system will exhibit inconsistent behavior.

Identifying hotspots helps the team:

- Distinguish what has been confirmed from what is still only a hypothesis.
- Detect conflicting business rules across roles or departments.
- Uncover manual steps, exceptions, and dependencies not yet visible in the model.
- Identify the right domain experts or stakeholders to ask further.
- Prioritize investigation by impact and risk.
- Avoid designing Entities, Aggregates, states, or integrations based on uncertain information.

## 3. Common Types of Hotspots

Not every question mark on the map is the same. Categorizing hotspots helps the team choose an appropriate investigation method and know who needs to participate.

### 3.1. Missing Information or Unclear Meaning

The team does not yet know what an event, state, or term actually means.

For example: staff say "the order has been processed", yet it is unclear whether it was approved, packed, handed over, or delivered to the customer. This is a signal to clarify the ubiquitous language and business milestones.

Prompting questions:

- At what exact moment does the event happen?
- Who confirms that event?
- What conditions must hold before the event happens?
- Are there examples that do not count as this event?

### 3.2. Conflicts Between Interpretations

Two roles or departments describe the same situation yet produce different outcomes.

For example: sales believes customers can cancel an order before goods leave the warehouse; the warehouse believes cancellation is only possible before packing starts. The team needs to determine whether this is a terminology misunderstanding, different policies by item type, or a genuine conflict in the process.

Do not immediately pick the opinion of the person with the higher title or the one who spoke first. Record each interpretation, examples, and who has authority to confirm the policy.

### 3.3. Unclear Rules or Policies

The team knows a decision is made, yet does not understand the conditions or owner.

For example: "high-value orders need approval". It is necessary to clarify the value threshold, how total amount is calculated, which role has approval authority, response deadlines, and what happens upon rejection.

### 3.4. Missing Events or Transition Steps

An event appears without clarity on what action produced it, or a command does not lead to an explained outcome.

For example: the map has `ShipmentDelivered` yet lacks information on how the carrier confirms delivery. Events like `DeliveryAttempted`, `ProofOfDeliveryReceived`, or another verification step may be missing.

This is a sign to check the actual flow; it does not mean the team must add a new event immediately.

### 3.5. Exception Branches and Failure Handling

The map only describes the happy path without showing what happens when a step is rejected, times out, or fails.

For example: the payment gateway does not respond. How long is the order kept in a pending state? Is there a retry? If the customer attempts payment again, could the system record two transactions? Who handles it when the final outcome remains unknown?

### 3.6. External Dependencies or Unclear Boundaries

A step needs data or a decision from another system, partner, or department, yet the map does not show responsibilities and contracts.

For example: the shipping system sends status `DELIVERED`, yet the team does not know whether it was updated by the driver, by barcode scan, or confirmed by the customer. The team needs to clarify data source, meaning, and reliability.

### 3.7. Manual Steps or Workarounds

Staff regularly use spreadsheets, phone calls, emails, or off-system actions to complete work.

For example: when a payment transaction cannot be determined, staff must contact the bank and manually update order status. This may be an unsupported rule, an integration limitation, or a mandatory control mechanism.

### 3.8. Timing, Ordering, and Consistency Issues

The team is unclear on event ordering, latency, deadlines, or how duplicate events are handled.

For example: `PaymentReceived` might arrive after `OrderExpired`. The team needs to know when payment counts as valid, whether restoring the order is allowed, and how late funds are handled.

### 3.9. Disagreements Over Decision Authority and Responsibility

Two roles each think the other is responsible, or both think they hold decision authority.

For example: warehouse staff think customer support must approve order cancellations; customer support thinks the warehouse must confirm whether goods can be retrieved. Decision authority, required data, and responsibility handoff points must be defined.

## 4. Signs to Spot Hotspots Directly on the Map

When reading an EventStorming timeline, watch for gaps and mismatches among elements. Common signs:

| Sign on the Map | What May Be Missing | Investigation Question |
| --- | --- | --- |
| A Domain Event with unclear creator or trigger | Actor, Command, or triggering policy | Who performed the action leading to the event? |
| A Command with no subsequent outcome | Rejection conditions, outcome events, or failure handling | Can the command be rejected? When is it considered successful? |
| Two events with inconsistent ordering | Timing rules or dependencies | Which event must happen first? Can they happen concurrently? |
| The same word used for multiple states | Unclear ubiquitous language | How do those states differ? |
| A step requiring many manual operations | Missing rules, data, or integration | Why does the system not support this step? |
| A policy without specific conditions | Unclear thresholds, permissions, or exceptions | Who decides and based on what criteria? |
| Multiple departments giving different results | Policy conflict or context difference | Is this the same process or two separate contexts? |
| An event depending on a partner | Unclear contract and source of truth | Who emits the event, when does data arrive, and is it reliable? |
| Unclear what happens after an exception | Missing compensation branch or pending state | Who recovers, refunds, or resumes processing? |

A sign does not automatically prove a modeling error. For example, a Command without a subsequent Domain Event may be designed to return a synchronous result or be rejected immediately. Ask those who understand the business and technical owners before concluding.

## 5. Recording Hotspots Clearly

Hotspots should be written so others can understand the issue and continue investigating without having to listen to the entire meeting again.

### 5.1. Write Specific Questions, Avoid Early Conclusions

Writing "When payment is confirmed after the order expires, what is the handling policy?" is more useful than writing "Need to add a late payment status". The first expresses what is unknown; the second already assumes a solution.

### 5.2. Separate Facts, Hypotheses, and Decisions

For each hotspot, the team should distinguish:

- **Fact:** what was observed or confirmed from records and participants.
- **Hypothesis:** an explanation that could be true yet has not been confirmed.
- **Open question:** what needs further asking or checking.
- **Decision:** a conclusion confirmed by an authorized person.

Example:

| Category | Content |
| --- | --- |
| Fact | There are payment transactions confirmed by the bank after order expiration time. |
| Hypothesis | The payment gateway sends webhooks with a delay. |
| Open question | Does policy accept late payments? |
| Decision | None yet; needs confirmation with payment and operations leads. |

### 5.3. Record the Hotspot's Position on the Timeline

Place the hotspot near the event, command, or policy it relates to. If the question affects multiple parts of the process, link it to multiple points or state the scope clearly. This helps the team know which parts to revisit once an answer arrives.

### 5.4. Record Who Needs to Participate and Needed Evidence

A hotspot may need domain experts, frontline operations staff, policy owners, partners, or integration engineers. Specify who to ask and which records to inspect, such as transaction logs, contracts, regulations, or real examples.

### 5.5. Avoid Cramming Multiple Questions into One Hotspot

If a note contains questions about cancellation rights, refund methods, stock reservation deadlines, and carrier liability all at once, the team will struggle to track which question has been resolved. Split them into smaller related questions, then link them to the same process area.

## 6. Process for Handling Hotspots After Detection

Identifying unclear points is only the first step. The team needs to turn them into targeted investigation activities and update the model once results arrive.

### Step 1: Pause Conclusions and Record Unclear Points

When disagreement or missing facts arise, mark a hotspot and write a neutral question. Do not delete conflicting notes merely to make the map look tidier.

### Step 2: Identify Type and Scope of Impact

Categorize the hotspot: terminology, rule, exception, timing, responsibility, external dependency, or model boundary. Identify which events, commands, roles, or Bounded Contexts it affects.

### Step 3: Gather Evidence

Ask people directly executing the work, policy decision-makers, and system owners. When possible, inspect real records, logs, contracts, or observe the process. Look for normal examples, exceptions, and rejected cases alike.

### Step 4: Compare Interpretations

Place explanations side by side. Determine whether they differ because:

- The same term is used for different meanings.
- Policies differ by customer type, product, or channel.
- One department is describing a different step in the same process.
- The actual process changed while documentation was not updated.
- There is a genuine conflict over decision authority or goals.

Do not force interpretations into a single rule if they belong to different Bounded Contexts or have different applicability conditions.

### Step 5: Confirm Rules and Ownership

Record exact conditions, outcomes, exceptions, who holds decision authority, and effective timing. If consensus cannot be reached yet, keep the hotspot open and record who will decide and when an answer is needed.

### Step 6: Update EventStorming and the Model

After reaching conclusions, update related events, commands, policies, roles, or relationships. If differences in language and rules across groups emerge, review Bounded Context boundaries and coordination approaches. Not every hotspot results in a new element in the model.

### Step 7: Validate with Examples and Monitor

Walk back through the discussed scenarios, including normal flows, exceptions, and edge cases. Convert confirmed rules into suitable tests. After deployment, monitor whether similar workarounds or disputes still occur.

```mermaid
flowchart TD
    A[Detect gap or disagreement] --> B[Mark hotspot and write question]
    B --> C[Categorize and determine scope of impact]
    C --> D[Gather examples and evidence]
    D --> E[Compare interpretations across roles]
    E --> F{Confirmed decision exists?}
    F -->|No| G[Record owner and open question]
    G --> D
    F -->|Yes| H[Update map and model]
    H --> I[Validate with examples and tests]
    I --> J[Monitor in operations]
```

## 7. End-to-End Example: Late-Payment and Partial-Delivery Order

Suppose a team is running EventStorming for an online store's order processing flow. The initial map has the event sequence:

```text
OrderPlaced
    -> PaymentRequested
    -> PaymentReceived
    -> OrderConfirmed
    -> ShipmentDispatched
    -> OrderDelivered
```

Walking through real scenarios, support staff raise two cases: a customer was charged yet the payment gateway sent confirmation late; and an order had three line items yet only two were handed over to the carrier. The team begins marking hotspots at the relevant points.

### 7.1. Hotspot on Late Payment

**What is known:** `OrderPlaced` and `PaymentRequested` occur; the order has a payment timeout window. Some transactions are confirmed by the bank after that deadline.

**What is unclear:**

- Does the order automatically expire when the timeout passes?
- If funds are confirmed after order expiration, is the order restored?
- If stock is no longer available, are the funds refunded automatically or handled manually?
- Can webhooks arrive repeatedly or out of order?
- Which source is considered the final truth about the transaction: payment gateway, bank, or reconciliation system?

**Who needs to participate:** payment experts, financial operations, Order team, payment gateway integration team, and warehouse.

**Evidence to find:** transaction records, request and response timestamps, webhook logs, reconciliation procedures, and refund policy.

The team may add a hypothesis to verify, such as `PaymentConfirmationReceivedLate`, yet should not make it an official Domain Event before agreeing whether this event carries independent business meaning or is merely a technical detail about message arrival time.

### 7.2. Hotspot on Partial Delivery

**What is known:** orders have multiple line items; the warehouse can ship partial quantities; the system currently only represents one delivery status at the order level.

**What is unclear:**

- Does each order line have its own delivery lifecycle?
- Is the order considered complete when the last line is delivered or when a portion is delivered?
- Can the customer cancel unshipped lines?
- How are shipping fees and promotions allocated?
- Which department is responsible for communicating partial delivery status?

**Who needs to participate:** warehouse staff, shipping coordinators, customer support, pricing/promotions leads, and Order team.

**Evidence to find:** previously handled partially shipped orders, packing procedures, handover manifests, cancellation policy, and fee calculation rules.

### 7.3. Recording Hotspots and Post-Investigation Decisions

A tracking table can be created as follows:

| ID | Hotspot | Type | Impact Level | Initial Status |
| --- | --- | --- | --- | --- |
| H-01 | Payment confirmed after order expires | Timing, policy, integration | High: can result in collecting money without a valid order | Open |
| H-02 | Partial delivery yet only order-level status exists | Model, process, language | High: impacts cancellation, refunds, and customer support | Open |
| H-03 | Unclear who confirms successful delivery | Responsibility, external dependency | Medium: impacts reliability of delivery status | Open |

After investigation, suppose the team confirms:

1. Expired orders transition to `EXPIRED`; late payments must be reconciled and refunded per policy, without automatically restoring the order.
2. Each order line can have its own delivery progression; order status is aggregated from line statuses and business rules.
3. The carrier provides handover and delivery confirmations; the system must store the source along with status receipt time to handle late updates.

The team updates the event map, clarifies responsibilities among Order, Payment, Inventory, and Shipping, and then writes tests for the agreed scenarios. These decisions are only hypothetical outcomes for the example; a real project must confirm policies with authorized decision-makers.

## 8. Prioritizing Areas Needing Further Exploration

A workshop can produce more hotspots than can be investigated immediately. The team needs to prioritize by risk and information value, rather than necessarily resolving them in the order they appeared on the wall.

### 8.1. Assessing Impact Level

Consider these criteria:

- **Business impact:** if misunderstood, does it cause financial loss, SLA breaches, customer impact, or operational disruption?
- **Blast radius:** how many Bounded Contexts, teams, or customer groups are affected?
- **Likelihood:** is the situation rare or frequent?
- **Uncertainty:** does the team have clear evidence or is it relying on many assumptions?
- **Cost of delay:** without an answer, which design or delivery decisions are blocked?
- **Verifiability:** can records be checked quickly, the right person asked, or a quick experiment run to reduce uncertainty?

### 8.2. Using an Impact and Uncertainty Matrix

| | Low Uncertainty | High Uncertainty |
| --- | --- | --- |
| **High Impact** | Confirm with evidence and turn into rules/tests; avoid letting clear decisions be forgotten. | Prioritize early investigation, invite the right decision-makers, and gather evidence. |
| **Low Impact** | Record and handle in normal workflow when appropriate. | Monitor or timebox exploration; dig deeper only if additional signals emerge. |

This matrix is a discussion aid, not a scientific scoring scale. An infrequent issue with very large consequences may still warrant high priority.

### 8.3. Creating a Follow-Up Discovery List

After the workshop, the team can group hotspots by topic to plan ahead:

- Payment and refund policies.
- Inventory reservation, release, and reconciliation rules.
- Order and order-line lifecycles.
- Cancellation rights, returns, and dispute handling.
- Contracts with payment gateways and shipping carriers.
- Decision authority across sales, warehouse, and customer support.
- Terminology and boundaries among Bounded Contexts.

Each area should list questions to answer, participants, evidence to collect, and a review date. Do not let the hotspot list become an unowned backlog.

## 9. Distinguishing Disagreements, Assumptions, and Decisions

During a workshop, different opinions can appear simultaneously. The team needs to preserve the origin and status of each piece of information.

| Information Status | Meaning | How to Record |
| --- | --- | --- |
| Confirmed fact | Supported by records, observation, or confirmation by a responsible person. | Record source and context. |
| Assumption | Temporary explanation to continue discovery. | Label as assumption and note who must verify it. |
| Differing opinions | Roles give non-matching interpretations or outcomes. | Record each viewpoint separately with supporting examples. |
| Open question | Not enough data or decision yet to conclude. | Write specific question, who to ask, and review deadline. |
| Agreed decision | An authorized person confirmed the rule or choice. | Record content, scope, confirmer, and effective date. |

A vote in the workshop can reveal the degree of consensus, yet does not replace business decision authority. When policy conflicts arise, escalate to the responsible owner rather than treating majority vote as truth.

## 10. Mistakes When Handling Hotspots

### 10.1. Deleting Hotspots to Make the Map Look Complete

A clean map that hides unresolved questions can lull the team into thinking it understands the process. Keep open hotspots and clarify their status.

### 10.2. Turning Every Question into a Feature Request

"We do not know who has authority to cancel an order" does not mean adding a cancel button. First clarify authority, policy, and responsibility.

### 10.3. Picking the Loudest Person's Opinion

Participants may hold different views because they handle different parts of the process. Seek examples and authorized confirmers; do not use confidence level as evidence.

### 10.4. Assuming All Events Happen Sequentially

Distributed systems can receive messages late, duplicated, or out of order. The map needs to show important timing relationships and uncertain cases.

### 10.5. Confusing Technical Details with Domain Events

`WebhookReceived` may be a technical event; `PaymentConfirmed` may be the business event meaningful to the payment model. A technical detail should appear on a business map only when it affects a decision or outcome participants care about.

### 10.6. Collapsing Differences Across Bounded Contexts

Two departments can use the same word while their models serve different goals. Do not force a single definition across the entire enterprise. Define scopes and how mapping works across boundaries.

### 10.7. Failing to Revisit and Verify After the Workshop

Recorded hotspots without an owner will persist unresolved. Every important question needs an owner, next step, and way to verify the answer.

### 10.8. Treating the Map as a Complete Domain Model

EventStorming supports discovery and communication. The map requires further analysis to determine Entities, Value Objects, Aggregates, Domain Events, Bounded Contexts, and appropriate contracts. Do not translate every note directly into a class or service.

## 11. Organizing the Workshop Wrap-Up

Before ending, the facilitator should spend time reviewing hotspots and aligning on handoff outputs. A useful EventStorming session must produce clear next actions.

You can follow this sequence:

1. Walk back through the timeline and check key events.
2. Read each hotspot, remove duplicate questions while preserving meaningful differences.
3. Confirm which hotspots were answered during the session and who confirmed them.
4. Group remaining open questions by topic and related Bounded Context.
5. Prioritize issues based on impact, uncertainty, and cost of delay.
6. Assign owners, required experts, evidence to gather, and response deadlines.
7. Agree on how the map, documentation, and tests will be updated once conclusions arrive.

Outputs should include the annotated map with legend, list of open hotspots, confirmed decisions, and follow-up investigation plan. Photos of the map can be saved, provided key notes remain legible and retrievable after the workshop.

## 12. Checklist for Identifying and Handling Hotspots

### During the Workshop

- [ ] Events are arranged in sequence and named to express what happened.
- [ ] Key commands, roles, and policies are clarified.
- [ ] Terms with multiple interpretations are marked.
- [ ] Manual steps, exceptions, and external dependencies are represented.
- [ ] Conflicts over decision authority, conditions, and outcomes are recorded.
- [ ] Hotspots are placed near the related process area.
- [ ] Facts, assumptions, and open questions are distinguished.

### After the Workshop

- [ ] Each important hotspot has a specific question and scope of impact.
- [ ] Required participants and evidence to gather are identified.
- [ ] Items are prioritized by impact, uncertainty, and cost of delay.
- [ ] Confirmed decisions have an accountable owner and effective timing.
- [ ] The map is updated after investigation.
- [ ] Key examples are converted into tests where appropriate.
- [ ] Unresolved hotspots have an owner and review date.

## 13. Conclusion

In EventStorming, a hotspot is a signal that the team needs to learn more before treating a rule or interpretation as true. They can arise from ambiguous terminology, conflicting policies, missing events, exception branches, manual steps, external dependencies, or issues of timing and responsibility.

The team handles hotspots by writing specific questions, separating facts from assumptions, gathering examples and evidence, inviting the right people to confirm, and then updating the map and model. When hotspots are prioritized and followed through to completion, EventStorming becomes an ongoing business discovery loop that continues beyond the workshop, helping the DDD model reflect verified understanding and clearly expose what still remains to be learned.
