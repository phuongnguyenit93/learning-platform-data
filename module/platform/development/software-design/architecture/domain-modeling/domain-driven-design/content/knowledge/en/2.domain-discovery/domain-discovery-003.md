# Gathering Rules, Exceptions, Terms, and Unresolved Discrepancies

In Domain-Driven Design (DDD), the software model needs to reflect how the business actually operates. To build such a model, the development team must discover how domain experts name things, make decisions, apply rules, and handle situations outside the normal flow. This work does not stop at documenting the current workflow. The goal is to clarify the meaning and boundaries of business concepts while uncovering assumptions or disagreements that could cause the software to behave incorrectly.

Gathering rules, exceptions, terms, and unresolved discrepancies is a vital part of **domain discovery**. The collected results help the team build a Ubiquitous Language, identify rules that must be protected in the domain model, and establish a foundation for subsequently identifying subdomains, bounded contexts, and tactical design elements such as entities, value objects, aggregates, repositories, and domain events.

## 1. Goals of the Discovery Activity

At the end of a discovery round, the team should be able to answer these questions:

- What outcome is the business trying to achieve, who participates, and what event starts or ends a process?
- Which conditions must always hold? Who has authority to change them, and under what circumstances do they change?
- What special cases occur in reality? How must the system and staff handle them?
- What is the exact meaning of a term within the scope under investigation? Are there synonyms, local phrasings, or different meanings in other departments?
- Where do parties understand things differently? Who has decision authority, and what evidence is needed to finalize understanding?
- What has been confirmed, what is still a hypothesis, and what still requires investigation?

The team does not need to resolve every question immediately. What matters is making the unknown visible, assigning an owner, and setting clear next steps. An unanswered question documented transparently is more useful than an assumption baked into source code as if it were truth.

## 2. Distinguishing Five Types of Information to Collect

Business discussions often mix events, workflows, rules, policies, and implementation details. Without separating them, the team can easily turn a scenario description into a universal rule or mistake a technical limitation for a business requirement.

| Information Type | Meaning | Guiding Question |
|---|---|---|
| Events and context | What happened, who was involved, timing, and outcome | What just happened? Who knows or is accountable for it? |
| Workflow | Steps and decisions leading to an outcome | In what sequence does this happen? Where are the branches? |
| Business rules | Conditions or constraints determining valid state | What must be true? When is something allowed or forbidden? |
| Policies | Choices or parameters that can vary by organization, product, time, or market | Who decides how to handle it? When can this value change? |
| Technical constraints | Limitations of systems, integrations, data, or infrastructure | Is this a business requirement or a limitation of the current solution? |

For example, "an order must have at least one line item" may be a business rule. "The order is sent to the warehouse after successful payment" is a workflow step, if that is a confirmed policy. "Stock reservation duration is 10 minutes" may be a configurable policy. "The payment service sends notifications at most three times" is an integration constraint to verify with the provider. These pieces of information relate to one another, yet should not be recorded as one single type of rule.

## 3. Preparing Before Gathering

### 3.1. Choose an Investigable Scope

Do not start with an overly broad question like "How does the sales system work?". Choose a business capability or slice with recognizable inputs and outcomes, such as:

- Receiving and confirming orders.
- Allocating inventory to orders.
- Calculating delivery fees.
- Processing refund requests.
- Reconciling payments.

State the scope in one sentence: "We are exploring how [role] turns [input/event] into [outcome], under [key constraints]." This helps participants know what belongs in the session and what should be logged as separate questions.

Exploration scope is not synonymous with an already identified bounded context. During discussions, the team may discover a word or rule is understood differently across departments. That is a signal to investigate model boundaries, not an immediate conclusion to split contexts.

### 3.2. Invite the Right Participants

A manager can explain goals and policies, but people handling records directly often know exceptions and actual practices. Depending on scope, speak with:

- People performing the daily work.
- People approving or accountable for decisions.
- People assisting when the process fails.
- Policy managers or business owners.
- Representatives of departments receiving outcomes from the workflow.
- External system specialists when integrations affect the business.

Do not assume a single individual can represent every role. If two people describe the same workflow differently, record the difference and investigate whether it stems from authority, transaction type, timing, or inconsistent understanding.

### 3.3. Prepare Evidence and Questions

Where access is permitted, prepare forms, manuals, reports, anonymized sample data, processing histories, or relevant system screens. These sources help participants recall concrete situations. However, current documentation and software are only evidence of how work is currently recorded; they do not automatically prove it is the correct or desired business rule.

Prepare several open-ended questions, then drill down using real examples. Avoid leading answers in questions, such as "Orders are always canceled after 10 minutes, right?". A more neutral phrasing is "After an order is created, what happens if the customer hasn't paid within 10 minutes?"

## 4. Gathering Business Rules

Business rules describe conditions, limits, or decisions an organization uses to determine whether an action or state is valid. Rules can involve authority, quantities, deadlines, states, calculations, processing order, or relationships across multiple objects.

### 4.1. Ask Starting from Real Decisions

Instead of asking generally "What are the rules?", ask participants to recount a recent decision:

1. How did the situation begin?
2. What information did the handler have at that time?
3. What did they have to decide?
4. What condition led them to pick this option over another?
5. What happens if the condition is not satisfied?
6. Is anyone allowed an exception or to override the decision?
7. Does the decision require recording a reason or evidence?

A specific decision often exposes hidden rules that participants do not think of when asked directly. Keep asking "Why?" and "Under what case does that stop being true?" until conditions and applicability scope are identified.

### 4.2. Clarify the Structure of a Rule

A sufficiently clear rule typically has these components:

- **Scope:** which transaction types, customers, products, regions, or stages does it apply to?
- **Conditions:** which conditions must hold before the rule takes effect?
- **Constraints:** what is permitted, mandatory, or forbidden?
- **Outcome:** what state, decision, or action is produced?
- **Exceptions and authority:** who may handle it differently, under what condition, and must a reason be recorded?
- **Source and validity:** who confirmed the rule, since when is it effective, and when is it reviewed?

Rules can be captured using the structure "When [condition], [role/system] must [action or outcome], unless [confirmed exception]." Do not force every rule into one sentence if doing so loses meaning. For calculation rules, clearly record units, rounding methods, order of application, and numeric examples.

### 4.3. Finding Boundaries and Invariants

The following questions often uncover critical constraints:

- What is the minimum or maximum value? Is the boundary value itself inclusive?
- What must always remain true throughout the object's lifecycle?
- Can two actions occur simultaneously? If so, which action takes priority?
- Can a confirmed decision be changed? Who can change it and what history must be saved?
- Does the rule differ by customer type, contract, region, or time?
- If input data is missing, wrong, or arrives late, what does the business want the system to do?

Constraints that must always be protected within a transactional boundary are useful clues later when identifying aggregates and invariants. However, not every rule belongs inside a single aggregate. Some rules belong to policies, cross-department workflows, or decisions requiring data from multiple bounded contexts.

### 4.4. Distinguishing Rules from Changeable Policies

The rule "a delivered order cannot return to an undelivered state" may be a lifecycle constraint. The policy "unpaid orders are held for 10 minutes" may vary by sales channel or campaign. When recording, ask who owns changing it, whether changes need approval, and whether changes apply to in-flight transactions or only new ones.

If a number can be adjusted without changing core business meaning, consider recording it as a parameter or policy. If changing the number changes how business validity is understood, clarify the rule and authority before deciding how to model it.

## 5. Gathering Exceptions and Edge Cases

Exceptions are not just system errors. In business, an exception can be a valid yet rare case, a special policy, an incident needing recovery, or a situation with no agreed handling yet. Describing only the common happy path causes the model to miss the parts that generate the most disputes and rework.

### 5.1. Find Exceptions by Changing One Condition at a Time

After participants describe the normal flow, change one factor at a time:

- Missing or invalid data.
- Value exactly at, below, or above a threshold.
- Actor lacks authority.
- A step is rejected, fails, or is canceled.
- Events arrive late, duplicated, or out of order.
- Two people or two systems update the same object simultaneously.
- External partner stops working or returns an ambiguous result.
- Customer changes the request after the workflow has progressed far.
- Rules or policies change while a transaction is still in progress.

For each situation, ask: "What must happen next?", "Who is accountable?", "Can it be retried?", "If retried, will it cause duplicate side effects?", and "When must it be escalated to an authorized person?"

### 5.2. Categorizing Handling Approaches

| Scenario Category | Characteristics | What Needs Clarification |
|---|---|---|
| Valid variant | A different flow permitted by the business | Applicability conditions, outcomes, and authority |
| Rule violation | Input or request fails conditions | Where rejected, what message, whether editing is allowed |
| Recoverable error | Can retry or resume after remediation | Retry conditions, attempt limits, duplicate prevention |
| Indeterminate outcome | Unknown whether external action succeeded | Reconciliation method, status checks, safe handling |
| Case requiring human decision | Existing rules cannot be applied automatically | Approval role, deadline, evidence to save |
| Situation lacking policy | Parties have not agreed or never encountered it | Decision-maker, deadline for decision, impact of delay |

Categorization stops the team from lumping every problem into one generic error message. A request rejected by a rule, a transaction awaiting reconciliation, and a case needing approval are three distinct business states.

### 5.3. Asking About Recovery Processes

For exceptions, knowing the end result is not enough. Investigate how the business returns to a stable state:

- Who detects the issue and who gets notified?
- Which step can processing resume from, or must it restart?
- Must already executed actions be undone or compensated?
- Is saving history, reasons, approvers, or vouchers required?
- If it cannot be handled immediately, what state is the object in and who monitors it?
- When an external system resends a notification, how do you avoid recording the same outcome multiple times?

These answers may lead to domain events, intermediate states, compensation workflows, or integration requirements. Record the business need first before selecting a technical solution.

## 6. Discovering and Standardizing Terminology

Ubiquitous Language is one of the foundations of DDD. Domain experts and developers must use the same terms with the same meanings when discussing the model and system behavior. Variable names, class names, APIs, documentation, and conversations should reflect this language.

### 6.1. Do Not Infer Meaning from Names Alone

When hearing words like "order," "customer," "contract," "confirmed," or "completed," do not rush to assign a familiar definition. Ask:

- What do business people use this word to refer to?
- When does this object start existing and when does it end?
- How does it differ from a similar concept?
- What states exist? Who is allowed to transition states?
- Is the same word used by another department with a different meaning?
- Are there words that sound similar yet are actually two distinct concepts?

For example, "customer" in sales may mean the buyer, in support may mean the contact person, and in accounting may mean the legal entity responsible for payment. These may be three roles or three different models. The team needs to identify usage context before deciding whether a single concept can be shared.

### 6.2. Recording a Context-Specific Glossary

A useful glossary should have at least these columns:

| Attribute | Content |
|---|---|
| Standard term | Word or phrase agreed upon by the team |
| Definition | Specific meaning within the scope under study |
| Context | Workflow, department, or bounded context where the term has this meaning |
| Synonyms / aliases | Existing alternative names and how they are treated |
| Distinctions | Similar concepts that are not identical |
| Example | A concrete case verifying understanding |
| Confirming owner | Role or expert responsible for confirming |
| Status | Confirmed, provisional, or still under debate |

Do not force an enterprise-wide dictionary if the same word means different things across contexts. In DDD, that difference can be a sign that models need to stay separate and integrate across a clear boundary.

### 6.3. Tying Terminology to Behavior

A definition describing only a noun is rarely enough. Ask what actions the object can perform, what events it receives, what rules it obeys, and how its state changes. For instance, if "confirmed order" differs from "received order," the team needs to pinpoint which event or decision changes the state and which role holds authority to do it.

When terms are used consistently across examples, rules, events, and models, they become part of the Ubiquitous Language rather than just a vocabulary list.

## 7. Recording Unresolved Discrepancies and Assumptions

Unresolved discrepancies appear when parties offer different definitions, rules, or handling approaches; when documentation contradicts reality; or when nobody yet has decision authority. Do not pick the interpretation most convenient for coding and treat it as a business decision.

### 7.1. Distinguishing Disagreement from Missing Information

- **Missing information:** insufficient facts to answer yet. Example: unknown whether the payment provider resends callbacks.
- **Context-dependent difference:** each party is right within their own scope. Example: sales and accounting use "customer" for two different roles.
- **Rule disagreement:** parties propose different handling for the same situation.
- **Documentation vs. reality conflict:** documentation describes one method while staff practice another.
- **Missing policy:** the organization has not yet decided how to handle a situation.
- **Developer assumption:** something inferred from current UI, data, or code that has not been confirmed by domain experts.

Proper classification helps select the right person and verification method. Missing information may require checking data; a policy disagreement requires an authorized decision-maker.

### 7.2. Using an Open Questions Log

Each unresolved point should be recorded as a separate entry, using a template like:

| Field | Content to Record |
|---|---|
| Question ID | Short code for referencing in notes, models, and tickets |
| Scenario | Specific example giving rise to the question |
| Interpretations | Each interpretation and the people or roles supporting it |
| Available evidence | Documents, data, workflows, or examples checked |
| Impact | Effects on customers, operations, data, or design |
| Decision-maker | Role authorized to finalize handling |
| Next step | Interview, data check, workshop, or experiment |
| Due date | Time when decision is needed so related work is not blocked |
| Status | Open, verifying, decided, or provisionally accepted |

If a temporary decision is needed to keep work moving, clearly record its scope, approver, review date, and how generated data will be handled. Never let a temporary assumption turn into a permanent rule just because it was implemented.

### 7.3. Prioritizing Questions by Impact

Not every open question needs immediate resolution. Prioritize by:

- Severity if misunderstood: financial loss, wrong access permissions, corrupted data, breached commitments, or customer experience impact.
- Breadth of impact: one role, one process, or multiple departments.
- Reversibility: whether a decision is easy to change or creates hard-to-recover data.
- Blocking degree: whether the question blocks defining the model or completing the main flow.
- Decision timing: whether a policy takes effect by a specific date, contract, or campaign.

Questions affecting financial correctness, authorization, terminal states, and data integrity usually require early verification.

## 8. Useful Discovery Techniques

No single technique fits every domain. Combining approaches helps cross-check information and uncover missed parts.

### 8.1. Scenario-Based Interviews

Ask participants to narrate a real case from start to finish. Use follow-up questions to uncover decisions, rules, exceptions, and terms. Prioritize recent examples with clear outcomes. After the interview, send key points back for participants to confirm or correct.

### 8.2. Work Observation

Observing people executing the process uncovers hidden steps, side spreadsheets, off-system communication, and undocumented checks. When observing, ask the reason for an action instead of just logging clicks. A manual step might be a business rule, a workaround for system limits, or an obsolete habit; verify before modeling.

### 8.3. Event Storming

Event Storming is a workshop technique using domain events to collaboratively explore workflows and language. The group typically starts with events that happened, arranges them on a timeline, and then adds commands, roles, policies, external systems, and hotspots.

For example, events in an ordering flow might be `Order Created`, `Stock Reserved`, `Payment Recorded`, `Order Confirmed`, and `Stock Released`. While ordering events, the team may realize a step does not always happen, two events can arrive out of order, or a decision depends on another department.

A workshop's value lies not only in the final diagram but also in the questions surfaced: which event is a business fact, who emits it, what condition triggers it, and do parties understand it the same way? Clearly record debated points instead of forcing consensus inside the meeting.

### 8.4. Example Mapping

Example Mapping helps break down a business story using four groups of information:

- **Story:** what goal does the user or role want to achieve?
- **Rules:** what conditions govern the story?
- **Examples:** what concrete cases prove the rules?
- **Questions:** what is unclear or undecided?

Concrete examples expose vague wording. If the team says "loyal customers get a discount," ask about specific customers eligible for the discount, when membership tier is evaluated, how discount is computed, and refund cases. If consistent examples cannot be given, the rule may not be clear enough.

### 8.5. Cross-Checking Documentation, Data, and Current Systems

Operational guides, forms, reports, transaction histories, and source code can provide additional evidence. Cross-check them against practitioners' accounts. If data shows an exception happens frequently yet documentation omits it, bring it back to discussions to confirm its meaning and desired handling.

Current source code reflects decisions made by people who built the earlier system. It may contain valid rules, outdated rules, or workarounds. Do not treat current software behavior as the final definition of the business domain.

## 9. End-to-End Example: Discovering the Ordering Process

Suppose the team is exploring an online ordering process with electronic payment. This is an illustrative example; the numbers and policies below are assumptions for practicing questioning and must be confirmed with domain experts before use in a real system.

### 9.1. Describing the Normal Flow

Participants describe: the customer submits an order, the system reserves stock, the customer pays, the order is confirmed, and the warehouse prepares delivery. The team logs the events and asks about conditions at each step.

```mermaid
flowchart TD
    A[Customer submits order] --> B[Create order awaiting payment]
    B --> C[Temporarily reserve stock]
    C --> D{Payment succeeds before deadline?}
    D -->|Yes| E[Confirm order]
    D -->|No| F[Reservation expired]
    F --> G[Release stock]
```

The diagram depicts only a hypothesis of the main flow. Before treating this as the domain model, the team must confirm reservation timing, timeout duration, the meaning of "payment succeeds," and order confirmation conditions.

### 9.2. Asking Questions to Clarify Rules

| Topic | Discovery Questions | Information to Confirm |
|---|---|---|
| Order creation | Is the order created when the customer clicks place order or after data validation? | Event starting order lifecycle and creation conditions |
| Stock reservation | When is stock reserved? Whole order or per line item? | Reservation scope and handling of short-stock orders |
| Deadline | When does reservation duration start? Does it vary by channel? | Baseline timestamp, unit, and applicable policy |
| Payment | Is the provider's success callback or reconciliation result the final basis? | Source of truth and handling of indeterminate outcomes |
| Confirmation | Who or which component has authority to confirm the order? | State transition conditions and authority |
| Order cancellation | In which states can the customer cancel? | Cancellable states and related consequences |

Suppose the expert confirms a sample policy: stock is held for 10 minutes from when the payment request is created; only orders with confirmed payment move to preparation. The team still needs to ask what happens when payment arrives right at expiration, or when the payment notification arrives late.

### 9.3. Finding Exceptions

| Scenario | Questions to Clarify | Why It Matters |
|---|---|---|
| Two customers buy the last item simultaneously | Which transaction reserves the stock? Can the system over-confirm stock? | Inventory consistency and priority order |
| Payment succeeds after reservation expires | Is the order reopened, rejected, or refunded? What if stock was sold to someone else? | Avoid confirming unfulfillable orders |
| Provider sends callback twice | Does the system record it once or twice? | Avoid duplicating payments or events |
| Callback arrives before request creation finishes processing | What data can link the outcome to the order? | Handling out-of-order events |
| Only part of the items are in stock | Ship partially, wait for restock, or cancel all? | Uncover allocation and delivery policies |
| Order is packed but customer requests cancellation | Who decides and who bears incurred costs? | Boundary between warehouse operations and customer care |

The team does not invent resolutions for these cases. Each case is logged in the open questions register, linked to an authorized decision-maker. Once policy is confirmed, the team updates the rules, examples, and event flow accordingly.

### 9.4. Clarifying Terminology

In this example, "place order," "create order," "reserve stock," "confirm order," "payment succeeded," and "cancel order" might be used interchangeably in daily speech. The team needs to define them separately:

- **Create order:** action creating a record and identifier for the purchase request. Must confirm what state the order enters after this action.
- **Reserve stock:** temporarily allocating inventory quantity to avoid giving the same quantity to another transaction. Must confirm whether reservation reduces sellable stock or changes physical stock.
- **Payment succeeded:** outcome recognized by the business as money received. Must identify authoritative data source and reconciliation method.
- **Confirm order:** decision allowing the order to advance to the next processing step. Should not be assumed synonymous with order creation or receiving a payment callback.
- **Cancel order:** ending or halting order processing for a specific reason and condition. Must distinguish cancellation before payment, after payment, and after warehouse processing.

If the warehouse uses "confirm" to mean the warehouse received the pick order, while sales uses it to mean payment was accepted, the team should keep contexts distinct and consider different names in the model.

### 9.5. From Discoveries to DDD Model

Once information is confirmed, the team can use it as input for design steps:

- Agreed terms and definitions become part of the Ubiquitous Language.
- Events such as `Order Created`, `Stock Reserved`, and `Order Confirmed` help describe meaningful changes in the domain.
- Rules on reserved quantities, order states, and state transitions are candidates for analyzing invariants and aggregate boundaries.
- Time-bound reservation policy may require an expiration model and release behavior.
- Payment events from providers and warehouse workflows may belong to different models or bounded contexts, requiring clear information exchange definitions.

These are clues for analysis, not final design conclusions. Decisions on aggregates, repositories, or context maps must be based on discovered data consistency boundaries and rules.

## 10. Note Templates for Discovery Sessions

To avoid fragmented information, the team can use a consistent note structure. You do not need to fill every field in the first session; clearly mark what is unknown.

### 10.1. Rule Card

```text
Rule ID:
Short name:
Scope / context:
Rule statement:
Applicable conditions:
Expected outcome:
Confirmed exceptions:
Authorized role:
Valid example:
Invalid example:
Confirmation source:
Confirmation date and status:
```

### 10.2. Exception Card

```text
Scenario ID:
Triggering event:
State before occurrence:
Abnormal condition:
Current behavior:
Desired business behavior:
Accountable owner:
Recovery / reconciliation method:
Impact if unhandled:
Unresolved points:
```

### 10.3. Glossary Card

```text
Term:
Definition in context:
Usage context:
Synonyms or aliases:
Easily confused concepts:
Concrete example:
Confirming owner:
Status:
```

### 10.4. Open Question Card

```text
Question ID:
Originating scenario:
Current interpretations:
Evidence checked:
Impact of each interpretation:
Decision-maker:
Next verification step:
Decision deadline:
Status:
Final decision and confirmation date:
```

## 11. Verifying Discovery Results

Information gathered from a single interview should not yet be treated as a confirmed model. Cross-check by playing it back to participants and walking through concrete examples.

### 11.1. Testing with Examples and Counter-Examples

For every important rule, have at least one satisfying example and one non-satisfying example. For threshold rules, test values just below, at, and just above the threshold. For time-limited workflows, test before deadline, at exact expiration, and after deadline. For state-dependent rules, test states before and after the action.

If two experts give different outcomes for the same example, the rule is still unclear or there is a context difference. Go back to the open questions log.

### 11.2. Checking Consistency

Cross-check the glossary, rules, examples, events, and workflows. One term should not have two different definitions in the same context without an explained reason. One event should not be described as both "already happened" and "can be rejected" if the team hasn't distinguished commands from events. A rule should not depend on data whose source the workflow has not yet identified.

### 11.3. Confirming Decision Authority

The person describing a workflow is not always the person authorized to change policy. Record the confirming role and evidence source. If no owner exists, that is an organizational issue to surface; developers should not claim decision authority on behalf of the business.

### 11.4. Turning Results into Actionable Inputs

After each discovery round, update:

- Context-specific glossary and disputed terms.
- List of rules with scope, conditions, outcomes, and examples.
- List of exceptions with recovery methods or handlers.
- Open questions log, owners, and decision deadlines.
- Confirmed workflow diagrams or event timelines, with hypotheses flagged.
- Business examples that can later become acceptance criteria or behavioral tests.

This is a living document. When policies change or the team discovers new situations, update related definitions and examples, and notify everyone using that language.

## 12. Common Discovery Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Interviewing only managers | Misses actual handling and exceptions | Combine decision-makers with frontline practitioners |
| Describing only the happy path | Lacks behavior for failures, delays, or conflicts | Use boundary scenarios and counter-examples |
| Accepting vague words | Model and code share names with different meanings | Ask for definitions, contexts, examples, and contrasting concepts |
| Treating current system as source of truth | Carries legacy bugs and technical limits into new model | Cross-check system behavior against policy and business reality |
| Resolving disagreements unilaterally | Developers silently decide business policy | Log the question, impact, and authorized decision-maker |
| Lumping all exceptions into errors | Fails to distinguish rejection, retry, reconciliation, and approval | Categorize scenarios and describe recovery |
| Creating a global glossary too early | Masks differences between bounded contexts | Tie definitions to context and preserve differing usages |
| Writing rules without examples | Fails to detect differing interpretations | Test with valid, invalid, and boundary values |
| Not recording source and confirming owner | Unknown confidence level or who to ask again | Save source, role, status, and confirmation date |

## 13. Suggested Structure for a Discovery Session

For a small scope, the team can hold a 60–90 minute working session. Duration can vary by complexity and number of roles.

| Reference Time | Activity | Expected Outcome |
|---|---|---|
| 5–10 minutes | Confirm goal, scope, and participating roles | Everyone understands which part is being explored |
| 10–20 minutes | Walk through a real case end-to-end | Event timeline and major decisions |
| 15–20 minutes | Probe deeply into conditions and rules | List of rules, scope, and examples |
| 10–15 minutes | Test exception scenarios and boundary values | List of exceptions and unclear handling |
| 10 minutes | Finalize terms and differing interpretations | Draft context-specific glossary |
| 5–10 minutes | Prioritize open questions and assign verifiers | Owners and next steps |

Have one facilitator asking questions, one note-taker, and people with relevant domain knowledge. The note-taker must clearly separate confirmed content from hypotheses or personal opinions. After the session, send a brief summary for participants to confirm before using it as design input.

## 14. When Can You Move to the Next Design Step?

The team can move to model analysis when:

- Scope and business goals are described clearly enough.
- Key terms have context-bound definitions and examples.
- Important rules have conditions, outcomes, and confirming owners.
- High-impact exceptions are described with handling approaches or questions needing decisions.
- Unresolved points are logged, assigned owners, and assessed for impact.
- Stakeholders have reviewed major conclusions and confirmed them or pointed out remaining debates.

There is no need to wait for every minor question to be resolved. However, assumptions affecting data integrity, authorization, money, terminal states, or customer commitments must be clarified before design depends on them.

Once this foundation is in place, the team can proceed to identify subdomain and bounded context boundaries, build a context map, and then analyze tactical concepts like entities, value objects, aggregates, repositories, and domain events. Design decisions should trace back to confirmed business rules, examples, and language. That is how you keep the domain model reflecting the business rather than merely reflecting data structures or current code organization.
