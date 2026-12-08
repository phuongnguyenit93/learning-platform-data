# Turning Workshop Outcomes into Examples, Terminology, and Testable Hypotheses

EventStorming helps domain experts and development teams explore together how a domain operates through events, decisions, roles, and real-world scenarios. A workshop can generate many sticky notes, timelines, questions, and valuable debates. However, the workshop board is merely a trace of the discovery process. Without synthesis and verification, the team easily confuses personal opinions with agreed rules, confuses hypotheses with facts, or introduces ambiguous terms into the software model.

In Domain-Driven Design (DDD), EventStorming outcomes must be turned into actionable knowledge: concrete business examples, context-specific glossaries, confirmed event and rule lists, along with hypotheses and open questions assigned to accountable owners for verification. These outputs bridge workshop insights to the Ubiquitous Language, domain model, acceptance criteria, and Strategic Design or Tactical Design decisions.

This lesson focuses on post-workshop work: cleaning up and structuring outcomes, creating testable examples, standardizing terminology, managing hypotheses, verifying with evidence, and maintaining traceability between discoveries and design decisions.

## 1. Why Can't the Raw Workshop Board Be Used as the Model?

During a workshop, participants write quickly to externalize knowledge, ask questions, challenge assumptions, and adjust understanding. A sticky note may be an event, command, role, policy, screen, external system, question, or unconfirmed idea. Colors and positions facilitate discussion, yet by themselves they do not prove any content is true.

An EventStorming board typically contains:

- Events recounted from experience or documentation.
- Commands and decisions thought to produce events.
- Roles, users, or systems performing actions.
- Policies or automated processes reacting to events.
- External systems and integration points.
- Questions, conflicts, assumptions, and hotspots.
- Ideas about states, data, aggregates, or bounded contexts.

These items vary in reliability. Someone may misremember timing; two departments may use the same word with different meanings; a technical solution may be mistaken for a business rule. Therefore, the team must separate **what was observed**, **what was confirmed by an authorized person**, **what is assumed**, and **what is unknown**.

A good post-workshop outcome is not necessarily a spotless diagram. It is a body of knowledge with provenance, examples, confirmation status, and clear next steps.

## 2. Identifying Information Types on an EventStorming Board

Before synthesizing, categorize notes by their role in the business model. Sticky note colors typically follow common EventStorming conventions, though each team may adapt them. Read both content and context, rather than classifying solely by color.

| Information Type | Question It Answers | How to Recognize |
|---|---|---|
| Domain Event | What happened that is meaningful to the business? | Usually written in past tense, e.g., `OrderConfirmed` |
| Command | Who or which component requests an action? | Usually an imperative verb, e.g., `ConfirmOrder` |
| Actor/Role | Who initiates or is responsible for the action? | Buyer, warehouse clerk, accountant, payment system |
| Policy/Process | Which event triggers the next action and under what rule? | "When payment is recorded, send order confirmation request" |
| Read Model/View | What information does the decision-maker need to see? | Available stock screen, pending orders list |
| External System | Where does an external system or organization participate? | Payment provider, shipping carrier |
| Hotspot/Question | What is unclear, conflicting, or risky? | "What if payment arrives after the reservation expires?" |
| Aggregate/Boundary candidate | Which data and rules must remain consistent together? | A group of notes sharing a lifecycle and invariants to protect |

Not every note becomes an element of the domain model. A screen may merely be a display view; a data-entry step may be an implementation detail; a remark may be an assumption needing verification. Classification clarifies meaning before deciding whether to keep, merge, rename, or discard.

## 3. Post-Workshop Synthesis Process

Synthesis should happen while participants still remember the context of the discussion. Exact timing depends on workshop scale, yet avoid letting the board and fragmented decisions sit idle too long.

### Step 1: Preserve the Original Trace

Save photos or exports of the workshop board, date and time, scope, participants, and facilitator. Record decisions finalized during the session, points lacking consensus, and parts left unfinished due to time constraints.

Do not directly edit the original record just to make it look consistent. Create a separate synthesis document and maintain references to original note positions or IDs. When reinterpretation is needed, readers can trace back to the original context.

### Step 2: Separate Content by Type

Group notes into events, commands, actors, policies, read models, external systems, and hotspots. If a note could belong to multiple types, record a question needing confirmation. For example, "Payment succeeded" is an event if it describes what happened; "Pay" may be a command if the user requests executing the transaction.

### Step 3: Standardize Names While Preserving Differences

Merge duplicate notes, fix typos, and choose clear phrasing. However, do not merge two terms merely because they share a name. If the same word is used in two contexts, record both usages and investigate whether it represents one concept or two separate models.

### Step 4: Reconstruct Flows and Branches

Arrange events according to confirmed chronological and causal relationships. Record conditional branches, failure flows, compensating actions, and late-arriving events. If ordering is unclear, represent it as a question instead of picking a sequence arbitrarily.

### Step 5: Create Concrete Examples

For each important rule or decision, write one or more scenarios with input data, conditions, actions, and outcomes. Add boundary examples and counterexamples to test interpretations.

### Step 6: Build a Glossary and Hypothesis List

Define terms in context, noting synonyms, easily confused concepts, and confirmers. Each hypothesis should include existing evidence, impact if wrong, verification method, and accountable owner.

### Step 7: Re-validate with Experts

Send the synthesis to participants and business authorities. Walk through concrete examples and ask them to confirm or correct. Clearly record what is confirmed, what is temporarily accepted, and what remains debated.

### Step 8: Convert into Inputs for Design and Development

Link outcomes to business stories, acceptance criteria, tests, domain models, and architectural decisions. Do not put an unverified hypothesis into code as an official rule.

## 4. Turning Domain Events into Clearly Defined Events

A Domain Event describes something meaningful to the business that has happened. Event names usually use the past tense to show the occurrence has been recorded, such as `OrderConfirmed`, `StockReserved`, or `RefundRequestApproved`.

### 4.1. Checking Whether a Note Is Truly an Event

Ask:

- Has this already happened, or is it still just a request?
- Can the moment it happened be determined?
- Is there a role or context responsible for recording it?
- Does it change business understanding or state?
- Do stakeholders need to know about this event to make subsequent decisions?

"Confirm order" is usually a command or action. "Order confirmed" is the event after the action succeeds. "Order pending confirmation" is a state, not an event. This distinction helps the team avoid emitting events before business outcomes are truly confirmed.

### 4.2. Writing Event Definitions

A useful definition should include:

- Canonical event name.
- Business meaning and conditions for the event to occur.
- Owning and emitting context.
- Timestamp at which the event is considered to have occurred.
- Minimum data needed to identify the event.
- Events or decisions that can happen before and after it.
- Variants, exceptions, and cases where the event is not emitted.

Example:

| Attribute | Illustrative Definition |
|---|---|
| Name | `Order Confirmed` (`OrderConfirmed`) |
| Owning Context | Sales Context |
| Meaning | Order has passed business criteria to be accepted for processing |
| Conditions | Order info is valid, payment policy and fulfillment capability have been checked per regulations |
| Timestamp | When the confirmation decision is successfully recorded |
| Reference Data | Order ID, confirmation timestamp, version or decision code if needed |
| Does Not Mean | Goods have been shipped or customer has received the goods |

The "Does Not Mean" definition is especially helpful when a term is easily over-interpreted. It prevents consumers from inferring a result the event does not guarantee.

### 4.3. Spotting Duplicate or Overly Granular Events

Two notes may represent the same event phrased differently. Conversely, one note may conflate multiple distinct events. Compare conditions, owners, timing, and business consequences before merging.

For example, `OrderReceived` and `OrderConfirmed` may be two events if receiving only records the request while confirming is the acceptance decision. If the business uses them synonymously, standardize on one term. Do not keep both merely because they appeared in two spots on the board.

A technical operation like "record updated" is usually not a domain event if it carries no business meaning. Keep it in technical logs without necessarily bringing it into the domain language.

## 5. Turning Commands and Policies into Testable Rules

A Command describes a request to perform an action. A Policy describes how the system or organization reacts when an event occurs. Both must be translated into concrete conditions and outcomes.

### 5.1. Clarifying Commands

For each command, record:

- Who or which component sends the command?
- What is the business goal of the command?
- Which conditions must be satisfied?
- Who has authority to request or approve it?
- What are the success outcomes and rejection reasons?
- Can the command be sent repeatedly? If so, how is that handled?

For example, `ReserveStock` needs quantity, location, order reference, desired expiration, and stock conditions. It does not guarantee a reservation will definitely be created. Outcomes may be accepted, rejected, or indeterminate due to communication failure.

### 5.2. Clarifying Policies

A Policy typically follows the form: "When [event], if [condition], [actor or system] executes [command]". Example:

> When `PaymentRecorded` occurs, if the order is still valid and not cancelled, Sales Context sends an order confirmation request.

To turn this statement into a testable rule, ask:

- Which payment event counts as the authoritative source?
- Which statuses count as "order still valid"?
- If the order is cancelled concurrently, which decision takes precedence?
- If sending the command fails, do we retry or route to manual handling?
- If the event arrives twice, does it confirm multiple times?
- Who owns the policy and who is permitted to change it?

A Policy can belong to one context or be part of a cross-context coordination workflow. Do not lump all policies into one place merely because they share the "when event then command" pattern.

## 6. Turning Scenarios into Business Examples

Concrete examples verify whether everyone interprets a rule the same way. An abstract statement like "loyal customers receive a discount" is insufficient for software development. You need to know which customers qualify, when tier is evaluated, discount rate, rounding rules, and return scenarios.

### 6.1. Structure of a Good Example

An example should describe:

1. **Context:** who participates and when does the scenario start?
2. **Data:** which values are involved?
3. **Conditions:** which rules apply?
4. **Action:** who sends the command or makes the decision?
5. **Outcome:** which events, states, or responses are produced?
6. **Explanation:** why is that outcome correct according to the business?

An example does not need every field in the system. Include only the data needed to clarify the rule.

### 6.2. Using Positive Examples, Counterexamples, and Boundary Values

For each important rule, create:

- A positive example that meets conditions and is accepted.
- A counterexample that fails conditions and is rejected.
- Examples right at value or time boundaries.
- Examples with missing, invalid, or late data.
- Examples with two competing or concurrent actions.

Example of a 10-minute stock reservation policy (numbers are illustrative only):

| Scenario | Time Payment Is Recorded | Outcome to Verify |
|---|---|---|
| Payment before deadline | 9 minutes after stock reservation | Can proceed to confirm order if other conditions pass |
| Payment right at expiration | Exactly at the 10-minute mark | Must specify clearly whether time comparison is strictly before or no later than deadline |
| Payment after deadline | 11 minutes after stock reservation | May reject, reconcile, or refund per policy |
| Duplicate callback | Two notifications for the same transaction | Do not record payment twice |
| Indeterminate result | Provider times out | Must query or reconcile before concluding failure |

These examples expose concepts needing definition such as effective timestamp, payment source of truth, reservation, and idempotency. Do not pick the business outcome yourself if experts have not confirmed it.

### 6.3. Turning Examples into Acceptance Criteria

Once an example is confirmed, it can be expressed as Given/When/Then acceptance criteria:

```gherkin
Feature: Confirm order after payment

  Scenario: Payment is recorded while order is still valid
    Given the order is awaiting payment
    And the stock reservation is still valid
    When the system records payment succeeded
    Then the order is confirmed
    And the system records the OrderConfirmed event

  Scenario: Duplicate payment notification is delivered
    Given the payment transaction has already been recorded
    When the system receives another notification for the same transaction
    Then the transaction is not recorded a second time
```

This is a structural example. Specific conditions and outcomes must be based on rules confirmed by experts. Acceptance criteria should be clear enough for both business and technical roles to evaluate pass/fail.

## 7. Building a Glossary from Workshop Language

The Ubiquitous Language must emerge from how domain experts actually talk about the business, then be standardized and used consistently in discussions, documentation, and source code.

### 7.1. Collecting Term Variants

Record:

- Terms appearing on the board.
- Synonyms or local phrasings.
- Abbreviations and legacy system names.
- Naming used by different departments.
- Words that look alike yet refer to different concepts.
- New terms proposed during the workshop yet not confirmed.

Do not delete old names too early. They can help when searching documentation, talking with long-tenured users, or mapping historical data.

### 7.2. Defining Terms in Context

A glossary should include these fields:

| Field | Purpose |
|---|---|
| Canonical Term | Name chosen by the team for use within the context |
| Definition | Specific business meaning |
| Bounded Context | Where this definition applies |
| Synonyms | Other terms currently in use |
| Easily Confused Concepts | Similar terms to distinguish |
| Examples | Scenarios illustrating usage |
| Source | Workshop, documents, interviews, or supporting data |
| Confirmer | Authorized expert or role |
| Status | Confirmed, provisional, under debate |

Example:

| Term | Definition | Context | Distinction |
|---|---|---|---|
| Order Created | Purchase request recorded with an identifier | Sales | Does not yet mean accepted |
| Order Confirmed | Order has passed business criteria for processing | Sales | Distinct from shipped order |
| Reservation | Stock quantity temporarily held for a reference | Inventory | Not synonymous with stock issued from warehouse |
| Payment Recorded | Payment result recognized per an authoritative source | Payment | Distinct from user merely initiating payment |

### 7.3. Handling a Term with Multiple Meanings

If the same word is used differently across contexts, do not force everyone onto one definition. Examples:

- Sales uses "Customer" to mean the person or organization buying goods.
- Support uses "Customer" to mean the person contacting for assistance.
- Finance uses "Account Holder" to mean the legal entity responsible for payment.

Concepts may relate to the same real-world entity yet carry different roles and rules. Clearly document definitions per context and specify how to reference or translate between them.

## 8. Recording Hypotheses and Unresolved Points

A workshop often generates many unanswered questions. Rather than ignoring them or deciding unilaterally, turn them into testable hypotheses.

### 8.1. Distinguishing Levels of Knowledge

| Status | Meaning | Example |
|---|---|---|
| Observed | Direct evidence of something that occurred | Logs record payment callback arriving twice |
| Confirmed | Authorized person and appropriate evidence confirmed the rule | Finance confirms the reconciliation source is the basis for recording payment |
| Hypothesis | Plausible explanation without sufficient evidence yet | Duplicate callbacks caused the double-recorded transaction |
| Open Question | Insufficient facts or no decision yet | How is payment arriving after reservation expiry handled? |
| Provisional Decision | Approach approved within a limited scope or timeframe | Temporarily hold order for reconciliation; review after one month |
| Refuted | Verified and found incorrect | Logs show duplicate transaction came from internal retry, not callback |

A statement many people agree on in a workshop is not automatically a confirmed rule. Record who confirmed it, based on what source, and its applicability scope.

### 8.2. Writing Testable Hypotheses

A good hypothesis follows this structure:

> We believe that [claim] within [scope] because of [existing evidence]. If true, we expect to observe [outcome]. This can be tested by [method] with [people or data sources].

Example:

> We believe that duplicate payment callbacks may cause double recording in the Sales Context because logs show two processing runs with the same transaction code. If this hypothesis is true, double-recorded orders will share the same transaction reference and have events arriving within a short window. This can be tested by cross-referencing callback logs, the payment ledger, and event history of sample orders.

This hypothesis does not claim duplicate callbacks are the final root cause. It specifies what to check and what data can confirm or refute it.

### 8.3. Categorizing Open Questions

Questions can fall into one of these categories:

- **Semantics:** what does a term or status mean?
- **Rules:** which conditions permit or reject an action?
- **Authority:** who can decide or grant exceptions?
- **Timing:** what are effective timestamps, deadlines, and event ordering?
- **Data:** what are the source of truth, identifiers, and accuracy?
- **Integration:** which system emits info, who consumes it, and how are errors handled?
- **Strategy:** which subdomain or bounded context owns a capability?
- **Design:** which aggregate boundaries or responsibilities need testing via examples?

Categorization helps choose the right people and verification methods. Policy questions need authorized experts; error-frequency questions may need log analysis; language questions may need interviews across multiple roles.

### 8.4. Prioritizing Hypotheses by Impact

Not every hypothesis needs immediate resolution. Prioritize based on:

- Consequence if misunderstood: money, authority, data, customer commitments, or compliance.
- Blast radius: one operation, one process, or multiple contexts.
- Level of uncertainty and quality of current evidence.
- Testability: are data, experts, or test scenarios available?
- Blocking impact: is this decision blocking design or release?
- Cost of delay: are deadlines, new policies, or live transactions affected?

A high-risk, easily testable hypothesis should take priority over a low-impact question that is hard to answer quickly.

## 9. Verifying Hypotheses Using Multiple Sources of Evidence

Do not merely re-ask the same person who stated the hypothesis and treat their reply as independent verification. Choose methods suited to the claim type.

### 9.1. Interviewing Domain Experts

Suitable for clarifying meaning, authority, policies, and rare situations. Present concrete examples, ask experts to predict outcomes, and ask why. If experts give different results, record the difference and check whether applicability scopes differ.

### 9.2. Observing Actual Processes

Shadow people performing the work, checking their validation steps, spreadsheets, manual coordination, and exception handling. Observation reveals gaps between documentation, verbal accounts, and actual behavior. Ask why steps are done; do not assume current habits represent desired policy.

### 9.3. Inspecting Data and System History

Logs, event history, reports, transaction data, and change histories can verify frequency, ordering, and impact. Determine the data's source, retention period, completeness, and limitations. Not finding a case in logs does not prove it never happens if logging is incomplete.

### 9.4. Cross-Checking Documentation and Regulations

Operating procedures, contracts, policies, guidelines, and partner documentation can confirm or refute a hypothesis. Record version numbers and effective dates. Outdated documents may not reflect currently enforced policies.

### 9.5. Running Experiments or Simulations

For complex rules, build example sets, simulations, or prototypes for experts to review outcomes. For instance, simulate payment transactions arriving before, at, and after reservation expiry to confirm policy. Prototypes clarify understanding yet do not by themselves prove that behavior is official policy.

### 9.6. Recording Verification Results

Each verification check should record:

- Hypothesis tested.
- Method and evidence source.
- Participants or data providers.
- Observed results.
- Limitations of the evidence.
- Conclusion: confirmed, rejected, revised, or insufficient data.
- Rules, examples, glossary entries, or models needing updates.

## 10. Managing Provenance and Traceability

When a rule in code is questioned later, the team needs to know which example it came from, which expert confirmed it, and which hypothesis it was based on. Therefore, maintain links among artifacts.

A simple traceability chain:

```mermaid
flowchart TD
    W[EventStorming Workshop] --> F[Discovery / Sticky note]
    F --> H[Hypothesis or question]
    H --> V[Verification evidence]
    V --> E[Confirmed examples and rules]
    E --> G[Glossary / Ubiquitous Language]
    E --> A[Acceptance Criteria / Tests]
    G --> M[Domain model]
    A --> M
    M --> D[Design decisions]
```

Each artifact should have a stable ID or reference path. Examples:

- `WS-02-NOTE-041`: original note from the workshop.
- `Q-018`: question about late payments.
- `H-007`: hypothesis about duplicate callbacks.
- `EX-023`: confirmed example on handling duplicate payments.
- `TERM-012`: definition of `PaymentRecorded` in Payment Context.
- `ADR-006`: design decision on idempotency.

Codes are only an illustrative convention. What matters is being able to trace back from decisions to evidence and from evidence to workshop context.

## 11. End-to-End Example: Synthesizing EventStorming for an Ordering Process

Suppose a workshop explores an online ordering flow with participation from sales, warehouse, finance, customer support, and the development team. The workshop board contains these notes:

- Customer submits order.
- Order is created.
- Stock is reserved.
- Customer pays.
- Payment succeeds.
- Order is confirmed.
- Warehouse prepares goods.
- Order is handed over to carrier.
- Customer requests cancellation.
- Payment callback arrives twice.
- What happens if payment arrives after stock reservation expires?

### 11.1. Classifying and Standardizing Notes

| Workshop Note | Proposed Type | Synthesis Action |
|---|---|---|
| Customer submits order | Command or actor action | Clarify official command and submission conditions |
| Order is created | Domain Event | Determine when the order gets an ID and initial status |
| Stock is reserved | Domain Event | Identify context owning reservation and holding conditions |
| Customer pays | Command / external activity | Distinguish payment request from payment outcome |
| Payment succeeds | Domain Event from authoritative source | Identify provider, transaction reference, and recording time |
| Order is confirmed | Domain Event | Clarify conditions and deciding person/context |
| Warehouse prepares goods | Command or process step | Identify initiator and any start/end events |
| Order handed over to carrier | Domain Event | Distinguish carrier handover from customer delivery |
| Customer requests cancellation | Command | Clarify which statuses permit cancellation |
| Callback arrives twice | Observation or hotspot | Inspect logs and deduplication mechanism |
| Payment arrives after deadline | Open Question | Form hypothesis and ask authorized person to decide |

### 11.2. Creating Confirmed Examples and Open Questions

Suppose the finance expert confirms that a transaction only counts as a recorded payment when there is a success status from an organization-approved payment source and a valid transaction reference. The team can create an example:

**Example EX-023:** Order `ORD-1001` is awaiting payment with a valid reservation. Payment Context records transaction `TX-901` as successful and emits `PaymentRecorded`. Sales Context receives the event, checks that the order is still valid, and confirms the order. This example still needs confirmation from the sales expert regarding valid order conditions.

Questions still open:

- If `PaymentRecorded` arrives after the reservation expires, is the order reopened, rejected, or refunded?
- If callbacks repeat with the same transaction reference, which context is responsible for preventing double recording?
- If the warehouse already released stock before payment was recorded, can stock be re-reserved or must a different process run?
- Can the customer cancel the order after paying yet before the warehouse prepares goods?

Do not write assumed answers as official rules. Assign each question to an authorized role with a verification method.

### 11.3. Preliminary Glossary

| Term | Preliminary Definition | Context | Status |
|---|---|---|---|
| OrderCreated | Order has an identifier and is recorded in sales | Sales | Needs initial status confirmation |
| StockReserved | A quantity of stock held for an order reference | Inventory | Needs duration and scope confirmation |
| PaymentRecorded | Payment recorded per authoritative source | Payment | Provisionally confirmed with Finance |
| OrderConfirmed | Order passed conditions for processing | Sales | Needs full condition confirmation |
| ShipmentHandedOver | Goods handed over to shipping carrier | Fulfillment | Must distinguish from Delivered |
| OrderCancelled | Order cancelled per business rules | Sales | Needs state-specific consequences clarified |

### 11.4. Moving to Tests and Models

Once examples are confirmed, the team can convert them into acceptance criteria and behavioral tests. Events help identify state transitions; stock reservation and order confirmation rules feed invariant analysis; late-payment questions may lead to reconciliation or compensation workflows.

However, do not deduce aggregates solely from sticky note positions. Check which data must change consistently, who owns the rules, and real transaction boundaries. Similarly, two events appearing close together on a timeline do not prove they belong in the same bounded context.

## 12. Post-Workshop Artifact Templates

### 12.1. Event Sheet

```text
Event ID:
Canonical event name:
English name (if used in code/integration):
Business definition:
Owning Bounded Context:
Emission conditions:
Effective timestamp:
Required reference data:
Related events/commands:
Cases where event is not emitted:
Workshop source:
Confirmer:
Status:
```

### 12.2. Business Example Sheet

```text
Example ID:
Short name:
Test objective:
Context:
Input data:
Applicable conditions:
Action/command:
Expected outcome:
Business explanation:
Counterexample or boundary case:
Related rules/terms:
Source and confirmer:
Status:
```

### 12.3. Glossary Sheet

```text
Term ID:
Canonical term:
Definition:
Bounded Context:
Synonyms/legacy names:
Easily confused concepts:
Usage examples:
Evidence source:
Confirmer:
Status:
Review date:
```

### 12.4. Hypothesis Sheet

```text
Hypothesis ID:
Hypothesis statement:
Scope:
Existing evidence:
Missing evidence:
If true, expected outcome:
If false, impact:
Verification method:
Accountable owner:
Answer due date:
Verification result:
Conclusion: CONFIRMED / REJECTED / REVISED / UNKNOWN
Artifacts to update:
```

### 12.5. Decision Sheet

```text
Decision ID:
Issue to decide:
Options:
Related evidence and examples:
Authorized decision-maker:
Decision:
Rationale and trade-offs:
Applicable scope:
Effective date:
Conditions for revisiting:
Affected models/documents:
```

## 13. Validating Outcomes with Participants

Post-workshop review sessions should not merely ask people to read a document and say "looks right". Present the examples and ask them to predict outcomes. This reveals ambiguous terms or unspoken rules.

A validation session can follow this sequence:

1. Restate the original workshop goal and scope.
2. Present standardized events and explain why they qualify as events.
3. Walk through the main flow and exception branches.
4. Test the glossary using examples and easily confused concepts.
5. Review priority hypotheses, current evidence, and data to collect.
6. Confirm decision-makers and decision deadlines.
7. Record what is confirmed, what is provisional, and what remains debated.

If two experts give different answers for the same example, do not pick an answer yourself. Investigate whether they are talking about two segments, two points in time, two roles, or a genuine policy conflict. A dedicated session with an authorized decision-maker may be needed.

## 14. Organizing Artifact Management and Updates

EventStorming outcomes are living documents. When rules change or hypotheses are verified, the team needs to update related artifacts and preserve decision history.

### 14.1. Assigning Responsibilities

Roles can be assigned as:

- **Facilitator:** keeps workshop structure and ensures all viewpoints are heard.
- **Scribe/Knowledge curator:** synthesizes notes, glossary, examples, and source links.
- **Domain expert:** confirms business meanings and rules.
- **Product owner/process owner:** prioritizes questions and coordinates decisions.
- **Developer/architect:** evaluates modeling feasibility, integration, and testing.

One person may cover multiple roles in a small team, yet business confirmation accountability must remain clear.

### 14.2. Managing Versions and Changes

When a definition changes, record the date, reason, confirmer, and affected examples. If a term is already used in APIs or historical data, assess compatibility impact. Do not silently edit definitions in a way that leaves readers unaware the model changed.

### 14.3. Reviewing Unresolved Hypotheses

Periodically review the open question list. Update status, owners, deadlines, and new evidence. Close a hypothesis once confirmed or refuted; if it cannot be verified, document the reason and the decision to accept risk or defer.

## 15. Common Synthesis Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Treating every sticky note as fact | Assumptions become rules | Attach confirmation status and source to each finding |
| Merely transcribing the workshop board | Lacks definitions, examples, and owners | Structure into events, rules, glossary, examples, and hypotheses |
| Standardizing by erasing differences | Loses signals about multiple models or contexts | Keep variants and context-specific definitions |
| Confusing command with event | System may publish events before actions succeed | Separate requests, outcomes, and states |
| Writing examples only for the happy path | Misses exceptions and boundary values | Add counterexamples, late, duplicate, and concurrent cases |
| Treating meeting consensus as verification | Rules lack authority or evidence | Verify with experts and appropriate independent sources |
| Failing to record provenance | Cannot trace why the model exists | Use IDs linking workshop → hypothesis → example → decision |
| Locking in aggregates from the diagram | Transaction boundaries deduced prematurely | Check invariants, lifecycles, and data ownership |
| Leaving open questions unowned | Important findings get forgotten | Assign owners and verification deadlines |

## 16. Output Quality Checklist After EventStorming

Before treating workshop outcomes as reliable design input, verify:

- [ ] Original records, scope, date, and participants are saved.
- [ ] Notes are classified by event, command, actor, policy, read model, external system, and hotspot.
- [ ] Event names express what happened; commands express action requests.
- [ ] Duplicate meanings, distinct meanings, and timing relationships have been reviewed.
- [ ] Important rules have positive examples, counterexamples, and boundary cases.
- [ ] Glossary has definitions by bounded context and confirmers.
- [ ] Hypotheses are separated from observations and confirmed decisions.
- [ ] Every key hypothesis has a method, owner, and verification deadline.
- [ ] Evidence and conclusions trace back to workshop notes.
- [ ] Relevant experts have reviewed examples and definitions.
- [ ] Acceptance criteria or tests are linked to confirmed rules.
- [ ] Modeling decisions are not deduced solely from sticky note positions.

## 17. Connecting to Subsequent DDD Steps

Synthesized EventStorming outputs complement domain discovery and Ubiquitous Language building. Examples clarify rules and become acceptance criteria. The glossary helps developers use the same terms as experts. Lists of events, commands, and policies provide material for analyzing domain behavior.

Confirmed events and rules can be used to find invariants, lifecycles, and aggregate boundaries. Terms with different meanings or differing ownership are clues for examining subdomains, bounded contexts, and context maps. Unresolved hypotheses must be verified before becoming major design decisions.

EventStorming does not automatically generate a correct domain model. Its value lies in helping many people surface knowledge together, see differences, and ask good questions. Synthesizing, creating examples, standardizing terminology, and verifying hypotheses turn those discoveries into knowledge that can be used, tested, and maintained throughout software development.
