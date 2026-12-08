# Iterating Domain Learning When New Scenarios Emerge

In Domain-Driven Design (DDD), domain discovery does not end after the first interview or when the team finishes drawing a domain model. Understanding of the business builds gradually through conversations, real-world examples, operational decisions, and feedback as the software is used. When a new scenario emerges, the team needs to revisit what it believes to be true, determine whether that scenario changes business understanding, and update the model when sufficient evidence exists.

This process is commonly called **iterative domain discovery**. Each iteration starts from a concrete question or scenario, moves through discussions with people who know the business, clarifies rules, and finishes by verifying the new understanding in the model, language, and software. As a result, the domain model continually reflects the team's current understanding instead of becoming an outdated blueprint that source code is forced to obey.

## 1. Why Must Domain Learning Continue?

Initial requirements usually describe the common flow. Once the system enters production, the team encounters rarer yet high-impact cases: customers changing their minds, late payments, partial shipments, a partner returning unexpected data, or recently adjusted policies.

A new scenario may reveal that:

- The team only partially understood an existing rule. For instance, "orders can be canceled" lacked conditions regarding timing and already-shipped items.
- A business concept is missing from the model. For instance, the business distinguishes "reserved stock" from "dispatched stock," yet the current model has only one `RESERVED` state.
- A term is being used with multiple meanings. For instance, "order completed" could mean packed, handed over to carrier, or received by the customer.
- A rule holds only within one context. For instance, prices displayed in the catalog may change, whereas prices on ordered line items must be preserved to protect transaction history.
- Boundaries or relationships between business areas need re-examination. For instance, the refund process has its own policies and cannot be handled as a simple step inside the order lifecycle.

If these signals are ignored, the team may scatter isolated conditional branches across source code without understanding the business cause. Those branches make the model harder to explain and turn future changes risky.

Therefore, treat the domain model as understanding open to verification and adjustment. A new scenario does not automatically mean the old model was wrong; it is an opportunity to identify the scope the current model explains and what knowledge is still missing.

## 2. Signals That Trigger a New Discovery Iteration

Not every UI change request or technical bug warrants reopening domain discovery. The team should watch for signals indicating that rules, concepts, decisions, or business boundaries are not yet fully understood.

| Signal | Question to Ask | Example |
| --- | --- | --- |
| Operational exception appears | Which condition makes the normal flow no longer hold? | Warehouse can only ship part of the ordered quantity. |
| Users explain things differently from team assumptions | Which term or rule is understood differently? | Staff say "processed" when they mean handed over to the carrier. |
| Policy changes | Since when does the new rule apply and to whom? | Promotional orders have a different cancellation window than standard orders. |
| External system returns unexpected result | Is this an integration bug or a valid business state? | Payment gateway reports transaction awaiting confirmation after the user left the page. |
| A decision keeps getting asked repeatedly | What fact or behavior is missing from the model? | Staff must always look up manually why an item is held. |
| Two departments use the same word in two ways | Are there two different models or contexts? | "Active customer" in sales differs from the criteria in customer care. |
| Business tests cannot be phrased clearly | Which preconditions and expected outcomes have not been agreed upon? | Cannot determine when an order is considered completed. |

Signal sources can include support calls, job observation, incident reports, operational data, legal requirements, partner meetings, or testing feedback. The key is tracing the signal back to concrete scenarios and business rules.

## 3. The Domain Discovery Loop

A discovery iteration should be small enough to tackle one concrete question, yet thorough enough to understand its impact on the model. It can be organized into seven steps.

### Step 1: Record the Scenario and Reason for Investigation

Describe what happened in neutral language. Note who encountered the scenario, what goal they were pursuing, the state of related objects, actions taken, and observed outcomes.

Avoid jumping to conclusions like "need to add a new state" or "the API is broken." Those are solution hypotheses. First record the event and what the team does not yet understand.

A short scenario record can include:

- **Context:** which department, role, or channel is handling it?
- **Goal:** what outcome did the participant want to achieve?
- **Initial state:** what state were the business objects in?
- **Sequence:** what actions occurred, and in what order?
- **Actual outcome:** what did the system and users observe?
- **Unclear points:** which rules, terms, or decisions need verification?

Example: "Warehouse staff received a request to cancel an order of three items. Two items were already handed over to the carrier, while the third item remains in the warehouse. Staff do not know whether the cancellation applies to the entire order or only the unhanded portion." This record shows the problem to explore without imposing a solution.

### Step 2: Gather Timeline Details and Concrete Examples

Talk with the person handling the scenario directly and the person authorized to decide policy. Whenever possible, observe the work or inspect a processed record. A broad answer like "usually we cancel orders" is insufficient to understand conditions and exceptions.

Ask along the sequence:

1. What happened immediately before this moment?
2. Who has authority to make the decision?
3. What information or policy do they rely on?
4. What options existed and why was that option chosen?
5. If one condition changes, does the outcome differ?
6. Are there similar cases handled differently?
7. What do customers, staff, or other systems need to be notified of?

Ask experts for at least one success example, one rejected example, and one boundary case if the business makes such distinctions. Concrete examples expose words like "sent," "confirmed," or "in stock" that may conceal multiple distinct states.

### Step 3: Compare Against the Current Model and Understanding

Place the new scenario next to the team's current model, terminology, and rules. Ask whether the scenario is already explained by the model, and if so, by which rule.

Initial findings can be categorized as follows:

| Finding Type | Meaning | Initial Action |
| --- | --- | --- |
| Anticipated variant | The new scenario is just different data or input combination; existing rules still explain it accurately. | Add examples and tests; no model change needed yet. |
| Unclear rule | Team knows desired outcome yet lacks conditions or order of application. | Continue asking experts, clarify exceptions and decision authority. |
| Missing concept or state | Model cannot express a distinction meaningful to the business. | Clarify terms, lifecycles, and related behavior. |
| Context difference | Same term or data carries different meanings across departments. | Examine Bounded Context boundaries and model translation. |
| External dependency | Outcome depends on a partner, authority, or another system. | Define contract, pending states, failures, and handling responsibilities. |
| Old assumption no longer holds | Policy or operations have changed. | Record new decision, applicability scope, and effective date. |

Categorization is only an orientation step. One scenario can simultaneously expose a missing rule and a context difference. Do not choose a technical solution before knowing the business root cause.

### Step 4: Clarify Language and Rules

Bring key words into the conversation and ask parties to explain meanings using examples. If two people use the same word to point to two different states, name them separately or clearly define usage scope.

For instance, the team might uncover three distinct milestones:

- `Packed`: items have been packed in the warehouse.
- `HandedOver`: parcel has been handed over to the carrier.
- `Delivered`: customer has received the items.

If the business confirms these are three separate events, the model must preserve that distinction. Merely renaming a state without understanding state transition rules will not solve the problem.

When clarifying rules, record conditions, exceptions, decision-makers, and timing. A statement like "orders can be canceled before delivery" needs follow-up questions: is "delivery" leaving the warehouse or customer receipt? Is partial cancellation allowed? How are incurred fees handled? Who confirms the request?

### Step 5: Update the Model at the Right Scope

After aligning on new understanding, identify which part of the model needs adjustment. Depending on the finding, changes can occur at several levels:

- **Ubiquitous Language:** add terms, definitions, or examples to eliminate ambiguity.
- **Rules and behavior:** clarify conditions, limits, or outcomes of an action.
- **Entity or Value Object:** add a concept with identity, or model a value needing validation as one unit.
- **Aggregate:** adjust consistency boundaries if an action must protect an additional invariant within the same transaction.
- **Domain Event:** express a meaningful business occurrence for other parts to react to.
- **Bounded Context or Context Map:** re-examine boundaries and relationships if two groups use different models or need a new integration contract.

Not every finding requires adding an Entity, state, or service. Sometimes fixing one rule, renaming one behavior, adding examples, or recording a decision suffices. Pick the smallest change sufficient for the model to express the business accurately.

### Step 6: Verify Against Old and New Examples

Bring the updated model back to domain experts for review. Phrase rules as concrete examples so everyone confirms outcomes together.

Test at least three scenario groups:

1. **Common flow:** everyday behavior continues working properly.
2. **New scenario:** the updated rule accurately explains the newly discovered case.
3. **Boundary or rejected cases:** the system rejects actions when conditions are unsatisfied.

Agreed examples can be turned into automated tests. For rules with many condition combinations, decision tables or example-based tests help the team spot missing cases. Tests verify agreed understanding; they do not replace asking experts when rules remain vague.

### Step 7: Monitor Outcomes and Keep Learning

After updating the model and software, monitor whether staff still perform manual workarounds or ask the same question again. Watch business errors, support tickets, rejected cases, and feedback from related contexts.

If new cases still remain unexplained, open the next discovery iteration. If the rule works smoothly, preserve examples and decisions so future team members understand why the model is expressed as it is.

```mermaid
flowchart TD
    A[New scenario detected] --> B[Record incident and questions]
    B --> C[Gather examples with experts]
    C --> D[Compare against current model]
    D --> E[Clarify terms and rules]
    E --> F[Update model if needed]
    F --> G[Verify old, new, and boundary examples]
    G --> H[Monitor in operations]
    H -->|Unclear points or new cases remain| B
    H -->|Understanding confirmed| I[Record decisions and examples]
```

## 4. End-to-End Example: Re-Learning Order Cancellation Rules

Suppose a team builds an e-commerce system. The initial model has `Order` with two main behaviors: `confirm()` to confirm an order and `cancel()` to cancel an order. The team understood that an order can only be canceled before delivery to the customer.

After running in production for a while, warehouse staff report a case where an order has three line items. Two items were already handed over to the carrier, while the remaining item is still in the warehouse. The customer requested to cancel the whole order. Staff cannot perform this because the system only supports full-order cancellation.

### 4.1. Recording What Is Known and Unknown

The team logs the facts:

- The order is confirmed.
- There are multiple line items in the same order.
- Part of the goods has been handed over to the carrier.
- The remaining goods are still managed by the warehouse.
- The customer requested canceling the whole order.

Unanswered questions:

- Does the customer have the right to cancel the unhanded portion?
- Can the two handed-over items be recalled or must they go through the return process?
- Is an order treated as a single unit or does each line item have its own fulfillment lifecycle?
- How much money needs refunding and who confirms the refund?
- How does partial cancellation affect shipping fees or promotions?

The team holds off on adding a `PARTIALLY_CANCELLED` state because they do not yet know whether the business allows that action and what it means.

### 4.2. Discussing with Experts and Uncovering Rules

Through discussions with operations staff and policy owners, the team confirms:

1. Customers can cancel line items not yet handed over to the carrier.
2. Handed-over line items no longer belong to the order cancellation workflow; if the customer does not want them, the request follows the post-delivery return workflow.
3. One order can contain multiple line items at different fulfillment stages.
4. Prices and promotions of ordered lines must be preserved to calculate refundable amounts per policy.

The team also discovers the word "delivered" was used inconsistently earlier: warehouse staff meant handed over to the carrier, while customer care meant received by the customer.

### 4.3. Updating Language and Model

Ubiquitous Language is clarified with `HandedOver` (handed over to carrier) and `Delivered` (received by customer). The team determines cancellation behavior must state its scope: cancel all eligible remaining parts or cancel a specific line item.

An illustrative model might express behavior at the `Order` level like this:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;

    public CancellationResult cancelUnhandedLines() {
        List<OrderLine> eligibleLines = lines.stream()
                .filter(OrderLine::canBeCancelled)
                .toList();

        if (eligibleLines.isEmpty()) {
            return CancellationResult.nothingToCancel();
        }

        eligibleLines.forEach(OrderLine::cancel);
        return CancellationResult.cancelled(eligibleLines);
    }
}
```

This snippet only illustrates how to express behavior. `OrderLine::canBeCancelled` must be defined according to agreed rules, such as the line not being handed over and not locked by another process. Refund calculation, event emission, and persistence must be thoroughly designed in a real system.

If canceling lines needs to be known by other departments, the model can emit an event like `OrderLinesCancelled`. Payment uses that info to compute refunds; warehouse uses it to release reserved stock. Contracts between Bounded Contexts must clearly define payload data, duplicate message handling, and what happens if one side is temporarily unavailable.

### 4.4. Verifying and Recording Decisions

The team and experts verify examples:

| Scenario | Expected Outcome |
| --- | --- |
| No line items handed over yet | Eligible lines can be canceled per policy. |
| Some lines handed over, some not | Cancel only eligible lines; handed-over lines follow return process if customer declines receipt. |
| All lines handed over | Cannot cancel via pre-delivery flow; guide customer to use appropriate return workflow. |
| Line item locked by another active process | Reject or require conflict resolution per agreed rule. |

Examples become tests for cancellation behavior. The team records term definitions, partial cancellation policy, active assumptions, and decision effective date. After deployment, the team monitors rejected cancellation requests and cases still needing manual staff intervention.

Through this example, one new scenario led to clarifying language, line-level rules, and collaboration across Order, Inventory, and Payment. The team did not just add a conditional branch—they understood why the workflows must be distinguished.

## 5. Bringing New Understanding into Language, Model, and Code

Discovery delivers lasting value only when results are stored where the team actually uses them. Do not write meeting minutes only to leave the model and code holding the old understanding.

### 5.1. Updating Ubiquitous Language

When a new term appears or an old word has multiple meanings, update the relevant context's glossary and use agreed phrasing across discussions, documentation, class names, methods, and tests.

A glossary entry should record:

- Name used in context.
- Brief definition and examples.
- Nearby terms to distinguish.
- Applicable context and confirming owner when needed.

Do not force the entire enterprise to use one name if Bounded Contexts have distinct valid meanings. When exchanging across boundaries, clearly define mapping between models.

### 5.2. Updating the Model and Invariants

If new understanding alters validity conditions of an action, identify the Aggregate or domain service responsible for protecting that condition. If only data presentation changes, the domain model may not need changes.

A useful question is: "If a developer invokes this behavior in an invalid state, can the model prevent it or clearly represent the outcome?" If the rule only lives in UI notes or a controller, the model may not yet be protecting the business.

### 5.3. Updating Contracts Between Contexts

When a new scenario affects multiple Bounded Contexts, discuss with owners of the involved contexts. Determine who is source of truth for each piece of data, who emits events, who reacts, and how late or invalid info is handled.

For example, Order may own order status, Inventory owns stock status, and Payment owns payment transaction status. Never let one context arbitrarily mutate another context's internal state. Coordination must pass through explicit contracts like commands, APIs, or Domain Events.

### 5.4. Keeping Links Between Decisions and Tests

Each key rule should have one or more confirmed examples and corresponding tests. When policy changes, the team can trace which tests need updating and why.

Tests should use business terminology so non-coders can still understand the verified behavior. For example, a test name like `cannotCancelLineAfterHandedOver` expresses the rule far clearer than a generic name like `testStatus3`.

## 6. Avoiding Learning Patterns That Distort the Model

### 6.1. Do Not Turn Every Rare Case into a New Concept

A case with different data is not necessarily a new concept. Before adding a state or Entity, ask whether existing rules already cover it. If the difference is only input values, the model may not need changes.

### 6.2. Do Not Deduce Rules from One Person or One Occurrence

One staff member may use a temporary workaround or interpret policy by personal habit. Verify with the accountable business owner and compare against processed cases. When parties disagree, record the unresolved discrepancy instead of picking one interpretation yourself.

### 6.3. Do Not Confuse Technical Errors with Business Rules

A failed request might stem from timeouts, malformed data, or external service outages. Yet a transaction being pending, rejected, or approved can also be valid business states. Determine whether the system hit an operational error or is expressing a business progression.

### 6.4. Do Not Just Add Conditionals in Source Code

A new `if` statement might make the immediate case pass, yet if the team skips updating language and rules, future developers will not know why that condition exists. Put decisions back into the proper model and save confirming examples.

### 6.5. Do Not Change a Global Model for One Context

If two departments use the same word with two meanings, altering a shared class can break the other department's model. First clarify Bounded Contexts, ownership, and data translation between them.

### 6.6. Do Not Treat the Model as Immutable After Deployment

The model may need to evolve as the enterprise learns new things. Changes require rationale, examples, and proper migration plans, yet do not keep a wrong concept just because it is already deployed.

## 7. Organizing Discovery Within the Development Team

To keep domain learning regular, the team can weave it into daily development workflows:

1. **Create a place to log business questions:** save scenarios, discovery sources, and unknowns; avoid recording conclusions before verification.
2. **Invite the right participants:** include direct operators, policy experts, and owners accountable for relevant models.
3. **Use examples instead of abstract descriptions:** walk through data, states, actions, and outcomes of a real case, anonymized if needed.
4. **Clarify discussion boundaries:** identify which context is being explored and which contexts are affected.
5. **Record decisions and uncertainties:** specify rules, scope, confirming owner, and effective date.
6. **Turn outcomes into verifiable changes:** update models, contracts, documentation, and tests accordingly.
7. **Review post-release:** check whether the new understanding solved the scenario and whether it created new issues elsewhere.

Event Storming, Domain Storytelling, or example analysis workshops can support this work. They help multiple roles see events, actions, policies, and handoffs together. However, workshop outputs still require confirmation and translation into concrete language, models, and tests.

## 8. Checklist for a New Domain Learning Iteration

Before closing a discovery iteration, the team can self-check:

- [ ] Scenario is described using observable facts with a confirming source.
- [ ] Goal, roles, initial state, sequence, and outcome are identified.
- [ ] Knowledgeable business people were asked about common examples, exceptions, and rejected cases.
- [ ] Scenario was compared against the current model, terminology, and rules.
- [ ] Facts, hypotheses, and confirmed decisions are clearly distinguished.
- [ ] Bounded Context scope and affected parties are identified.
- [ ] Ubiquitous Language and related rules were updated as needed.
- [ ] Old, new, and boundary examples have been verified.
- [ ] Tests or integration contracts were updated if behavior changed.
- [ ] Decision, confirming owner, and effective time have been saved.
- [ ] Monitoring exists to track results after changes go live.

A checklist is a conversation aid, not a mechanical ritual. If insufficient info exists to confirm a rule, document open questions and who needs to help resolve them.

## 9. Conclusion

In DDD, domain discovery is a continuous activity. Each new scenario lets the team test old assumptions, uncover unclear terms, spot missing rules, or refine ill-fitting model boundaries. An effective learning loop starts with a concrete incident, collaborates with people who know the business, checks against the model, updates at the right scope, and re-verifies with examples.

Results must appear cohesively in Ubiquitous Language, the domain model, contracts between Bounded Contexts, and tests. When the team sustains this loop, software evolves alongside business understanding and operations, and the domain model remains a shared tool for domain experts and developers to think, communicate, and make decisions.
