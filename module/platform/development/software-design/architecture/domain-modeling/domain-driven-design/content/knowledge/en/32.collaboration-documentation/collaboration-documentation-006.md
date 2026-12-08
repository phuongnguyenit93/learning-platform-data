# Detecting When Documentation and Shared Understanding Have Drifted Across Teams

In Domain-Driven Design, model quality depends on the quality of shared understanding about the business. A single term interpreted differently across Product, domain experts, development teams, and operations can cause more defects than a buggy line of code, because each team makes decisions that are correct only under its own private interpretation. Documentation may still look complete, code may still run, and APIs may stay stable, yet teams are talking about different versions of the same domain.

The goal of detecting drift in understanding is to locate where the shared model has fallen out of sync, gather concrete evidence, and bring teams back onto a common language. Documentation in DDD therefore does more than record known facts. It helps teams see which terms have stable meaning, which rules belong to which bounded context, which decisions remain under debate, and which examples are clear enough to verify shared understanding.

## 1. What Is Shared-Understanding Drift Across Teams?

Shared-understanding drift occurs when two or more teams use the same word, process, or concept while assigning different meanings, conditions, or scopes to it. What makes this tricky is that drift rarely announces itself with an explicit statement like “we understand this differently.” It surfaces through questions, examples, rules, and decisions at different points in time.

For example, in an e-commerce system, everyone says “order.” Sales may treat an order as a purchase commitment confirmed by the customer. Fulfillment may treat it as work to execute in the warehouse. Payment cares about the obligation to collect funds. All three interpretations are reasonable inside their respective contexts, but if a document treats `Order` as having one universal meaning across the entire system, the model quickly turns ambiguous.

Three levels of drift should be distinguished:

| Drift Level | Manifestation | Risk |
|---|---|---|
| Terminology | Same term, different definitions | Misleading APIs, class names, and docs |
| Rules | Same term, different applicability conditions | Incorrect business decisions |
| Model | Each team models a different underlying concept | Wrong boundaries and misplaced responsibilities |

Not every difference is a defect. Two bounded contexts may intentionally use the same word with two distinct meanings. What must be caught is when that difference goes unnamed, lacks context boundaries, and leads one team to draw false inferences when communicating with another.

## 2. Where Do the First Warning Signs Appear?

Drifted understanding usually leaves many small clues before causing a major incident. Teams should treat these clues as signals to investigate rather than just tweaking wording in docs.

High-signal indicators include:

- Two meetings use the same term yet reach opposite conclusions.
- Product describes a state missing from code, or code holds a state unexplained in documentation.
- QA writes two conflicting test suites because testers interpret business conditions differently.
- One team asks for an API “to fetch Order,” and the API-owning team asks back “Order in which context?”
- A word appears frequently in docs without examples showing when the concept exists.
- A rule is written with words like “usually,” “may,” or “typically,” while code enforces it as an absolute invariant.
- Newcomers reading docs must ask an expert to understand core terminology.
- A small change in one bounded context repeatedly forces another team to rewrite docs or logic without anyone knowing which contract changed.
- Teams share the same process diagram yet pick different branches when walking through a concrete case.

A single sign is rarely conclusive. The value lies in assembling multiple clues into evidence.

## 3. Distinguishing Documentation Errors from Model Errors

Never assume faulty documentation is the sole cause of drift. At least three sources of understanding can diverge: business understanding, the model in code, and documentation.

```text
                 Business understanding
                    /          \
                   /            \
                  v              v
          Model in code <-----> Documentation
```

Four common situations arise:

| Business Understanding | Code | Documentation | Initial Diagnosis |
|---|---|---|---|
| A | A | A | In sync |
| A | B | B | Model and docs may be legitimizing a wrong understanding |
| A | A | B | Documentation drift |
| A | B | C | Unresolved dispute or unaligned change |

In the last case, updating Markdown first can mask the real issue. Surface the disagreement, determine the business decision and relevant bounded contexts, and only then update the model and docs.

DDD treats neither code as the “sole truth” nor docs as the “sole truth.” Good models emerge from collaboration between domain experts and system builders. Good docs make those decisions readable, inspectable, and updatable.

## 4. Common Types of Understanding Drift

### 4.1. Terminology Drift

Two teams use the same word with different definitions.

```text
Sales: "Customer" = owner of a purchasing account
Support: "Customer" = person contacting the support center
Identity: "Customer" = principal with a verified identity
```

This is why bounded contexts may need separate models. Do not force every context to share a single class merely because the name matches.

### 4.2. Rule Drift

Teams agree on the name yet disagree on the conditions.

For instance, “an order can be cancelled” might mean:

```text
Sales:
  cancellable until handed over to the warehouse

Fulfillment:
  cancellable until picking begins

Payment:
  refundable if the transaction has not yet settled
```

These rules can coexist. Trouble starts when documentation says “Order can cancel” without specifying context and conditions.

### 4.3. State Drift

One team treats states as a linear sequence, while another treats them as independent sets of conditions.

```text
Sales:
Draft -> Confirmed -> Cancelled

Fulfillment:
Ready -> Picking -> Packed -> Shipped

Payment:
Authorized -> Captured -> Refunded
```

`Order = Shipped` does not automatically imply `Payment = Captured`. If docs collapse these states into one unified lifecycle, readers will draw wrong conclusions.

### 4.4. Temporal Drift

One team says “when the order is created,” while another understands it as when the user clicks Submit, when the transaction commits, or when the event reaches a consumer.

Words like “immediately,” “after,” “already,” “in progress,” and “about to” must be tested against an explicit timeline.

### 4.5. Responsibility Drift

Two teams each assume the other owns a decision.

Example:

```text
Pricing decides the selling price?
Sales Order snapshots the price at confirmation?
Promotion decides the discount amount?
Payment only collects the locked-in amount?
```

If docs omit ownership, each team may add partial logic to its own model, creating multiple sources of truth.

### 4.6. Boundary Drift

A concept is shared too broadly, causing rules from different contexts to blend into a single model.

This usually signals a need to re-examine bounded contexts rather than adding another paragraph to the glossary.

## 5. Gathering Evidence Before Editing Docs

When drift is suspected, record observed evidence. A small table works better than a long argument.

| Question | Evidence to Look For |
|---|---|
| Which words are both teams using? | Spoken quotes, docs, API names, class names |
| How does each team interpret the word? | Definitions and concrete examples |
| Where do differences show up? | Cases, states, conditions, timing |
| Who owns the decision? | Bounded context, team, domain capability |
| Is the difference intentional? | Whether a decision has been recorded |
| What happens if left unfixed? | Bugs, rework, integration mismatches, delays |

A simple technique is asking each side to describe the same scenario in three parts: “input,” “condition,” and “result.” If both sides use the same words yet produce two different scenarios, you have concrete proof of semantic drift.

Example:

```text
Scenario: customer cancels order after payment

Sales:
  Input: Order = Confirmed
  Action: Cancel
  Result: Order = Cancelled

Payment:
  Input: Payment = Captured
  Action: Refund
  Result: RefundRequested

Fulfillment:
  Input: Picking = NotStarted
  Action: Stop fulfillment
  Result: FulfillmentCancelled
```

These three descriptions do not conflict if they belong to three distinct contexts. They become a problem when a document treats them as one single lifecycle.

## 6. Using Ubiquitous Language to Detect Semantic Drift

Ubiquitous Language is more than a vocabulary list. Each key term should state its context, meaning, examples, and what must not be inferred from it.

A useful glossary entry might look like:

```markdown
### Order

- Context: Sales
- Meaning: purchase commitment confirmed by Sales.
- Exists when: customer has confirmed line items and commercial terms.
- Not synonymous with: Shipment, Invoice, or Payment.
- Related states: Draft, Confirmed, Cancelled.
- Owner: Sales.
- Example: Order SO-1024 was Confirmed at 10:15.
```

What matters is that the glossary resolves practical questions. If a term is undisputed and affects no decisions, do not bloat documentation into a massive dictionary.

When the same word appears across multiple bounded contexts, specify each context rather than hunting for one system-wide definition. For example, `Customer` in Sales and `Customer` in Support can both be valid models if boundaries and mappings are explicit.

## 7. Bounded Contexts Manage Differences in Meaning

A Bounded Context allows a model to maintain consistent language inside its boundary. When two teams disagree on meaning, ask not only “which definition is right?” but also “which context does this definition hold in?”

```mermaid
flowchart LR
    S[Sales Context<br/>Order = purchase commitment]
    F[Fulfillment Context<br/>Order = work to execute]
    P[Payment Context<br/>Payment = collection obligation]
    S -->|OrderConfirmed| F
    S -->|AmountToCollect| P
```

Here `Order` does not need to become one shared object across all three contexts. Contracts between them should pass only the required information—for example, `OrderConfirmed` can carry `orderId`, line items, and delivery details needed by Fulfillment.

If teams try to settle every disagreement by adding fields to a shared model, that model becomes a dumping ground for multiple contexts’ assumptions. When one context changes, others get dragged along.

## 8. Spotting When Docs Mask Context Boundaries

A document can look thorough while still hiding boundaries if it uses sentences like:

- “Order is paid, packed, and delivered.”
- “Customer has addresses, loyalty points, credit limits, and support history.”
- “Product has price, stock, marketing copy, and access permissions.”

Such statements bundle multiple capabilities into one conceptual subject. Ask:

1. Who is allowed to modify this attribute?
2. Which rules govern changes?
3. Which transaction must preserve invariants?
4. Which team owns changes when rules shift?
5. In what form do other contexts need this data?

If the answers vary by attribute, the model likely spans too many contexts.

## 9. Which Document Is the Source of Truth for Which Decision?

A common cause of documentation drift is failing to define each artifact’s purpose. Glossaries, ADRs, API contracts, and runbooks do not play identical roles.

| Document Type | Primary Question | Primary Audience |
|---|---|---|
| Ubiquitous Language / Glossary | What does this term mean in this context? | All involved teams |
| Domain model note | How are rules and concepts modeled? | Domain + devs |
| ADR | Why did the team choose this decision? | Devs + architects + reviewers |
| API contract | How do two systems exchange data? | Integrating devs |
| Event contract | What does the event mean and what payload is emitted? | Producers + consumers |
| Runbook | How are operational situations handled? | Ops + on-call |
| Test case | Which behaviors must be protected? | Devs + QA |

When a document is used to answer questions outside its purpose, readers easily treat outdated notes as authoritative.

## 10. Using Decision Logs to Preserve Model Change History

Current docs show what the team thinks today, not always why the model looks the way it does. When multiple teams collaborate, recording rationale prevents reopening settled debates.

A simple ADR can capture:

```markdown
# ADR-042: Sales Owns Price at Confirmation Time

## Context
Promotions may change after a customer creates a shopping cart.

## Decision
Sales Order snapshots unit prices and discounts at Confirmed time.
Afterward, catalog changes do not alter the total of a Confirmed Order.

## Consequences
- Sales Order retains a snapshot of commercial terms.
- Catalog must not be queried to recalculate Confirmed Orders.
- Reports must distinguish current catalog price from order price.
```

When another team asks “why does Order store its own price?”, the ADR explains the reason in ways a field comment cannot.

## 11. Detecting Drift via Examples Instead of Definitions Alone

Abstract definitions easily create an illusion of agreement. Concrete examples test understanding.

Each key term should be tested against at least three scenario categories:

1. **Happy path**: standard case.
2. **Boundary case**: near rule edges.
3. **Exception case**: conditions altering behavior.

Example for “Order can be cancelled”:

```text
Case A: Confirmed, not yet handed to Fulfillment
=> Can it be cancelled?

Case B: Picking has started
=> Can it be cancelled, or must a cancellation request be created?

Case C: Payment is already Captured
=> Does Cancel imply Refund?
```

If teams give different answers, do not edit the glossary immediately. Record the answers, determine context and ownership, and then make a decision.

## 12. Event Storming and Workshops Surface Hidden Gaps

When documentation has accumulated multiple versions, an event-based workshop often exposes discrepancies that reading docs misses.

Start with a timeline:

```text
CustomerCreated
      |
OrderPlaced
      |
OrderConfirmed
      |
PaymentCaptured
      |
PickingStarted
      |
ShipmentDispatched
```

Then ask for each event:

- Who emits the event?
- Does it describe a fact that happened or a requested command?
- Which context owns the state transition?
- What data do consumers need?
- Which invariants must hold before the event is emitted?
- What happens if a consumer receives the event late?

If two teams place the same event at two different moments in time, that is a strong signal of temporal drift.

## 13. Distinguishing Commands, Events, and States in Docs

Docs easily drift when these three words are used interchangeably.

```text
Command:
  ConfirmOrder
  => request to perform an action

Event:
  OrderConfirmed
  => fact that has happened

State:
  Confirmed
  => current state of an aggregate/model
```

For example, “when Order is Confirmed, send ConfirmOrder” causes confusion because `ConfirmOrder` is a command and `OrderConfirmed` is an event. Docs should use verbs and nouns consistently so readers know what is a request versus a fact.

## 14. Checking Drift Between Documentation and Code

You do not need to read the entire codebase to spot drift. Pick core concepts and cross-check key points:

```text
Term
   |
   +--> Glossary definition
   |
   +--> Aggregate / Entity
   |
   +--> Application command
   |
   +--> Domain event
   |
   +--> API / message contract
   |
   +--> Test scenario
```

For instance, if docs state `OrderConfirmed` is a fact emitted after transaction commit, yet code publishes the event before commit, that is an architecturally significant divergence. Consumers could receive an event for state never durably saved.

An effective check is picking one scenario and tracing from docs to tests to code:

```java
@Test
void confirms_order_using_current_commercial_terms() {
    Order order = Order.draft(customerId);
    order.addLine(productId, quantity);

    order.confirm(commercialTerms);

    assertThat(order.status()).isEqualTo(OrderStatus.CONFIRMED);
    assertThat(order.total()).isEqualTo(expectedTotal);
}
```

Test names do not replace business docs, but they catch rules documented without matching behavior—or behavior existing without team consensus on meaning.

## 15. Comparing Docs Across Teams with a Semantic Diff

With multiple teams, comparing wording alone is not enough. Build a meaning comparison table:

| Concept | Team A | Team B | Difference | Resolution |
|---|---|---|---|---|
| Order | Purchase commitment | Warehouse work | Different models | Scope by context |
| Customer | Buyer | Contact person | Different scope | Rename or scope by context |
| Cancel | Cancel order | Stop picking | Different timing | Split command/process |
| Paid | Captured | Invoice issued | Different facts | Define separate events |

This table turns “we disagree” into a set of solvable questions.

## 16. A Repeatable Process for Handling Drift

When drift is found, apply a six-step loop:

```text
Detect signal
      |
      v
Collect scenarios and evidence
      |
      v
Identify context + ownership
      |
      v
Agree on term / rule / boundary
      |
      v
Update model + contract + documentation
      |
      v
Add examples or tests to lock in the decision
```

Crucially, never stop at “update the documentation.” If the root cause is an unclear bounded context, editing docs only hides the flaw. If a contract is wrong, fix the contract. If a business rule changed, update both the model and tests.

## 17. Establish Ownership Before Asking Everyone to Share One Model

A great workshop question is: “Who has the authority to decide this?”

```text
Sales
  -> decides whether Order can be Confirmed

Pricing
  -> decides commercial terms when Sales requests pricing

Fulfillment
  -> decides physical fulfillment progress

Payment
  -> decides payment transaction state
```

If one document describes all four decisions under a single `Order` object, readers may assume one aggregate owns all invariants. Transaction boundaries and accountabilities then quickly break down.

DDD tactical design makes far more sense once strategic design clarifies who owns which model.

## 18. When to Rename Instead of Adding Footnotes

Not every drift needs a lengthy explanation. If two concepts are genuinely distinct, renaming can communicate much better.

Example:

```text
Customer
CustomerContact
AccountHolder
Buyer
```

If `Customer` in Support is actually the contact person, calling it `CustomerContact` eliminates many questions. Still, never rename just to dodge debate. Identify domain meaning and context first.

A practical rule of thumb:

> If readers frequently have to remember an exception to understand a name, the name may be too broad.

## 19. When to Keep the Same Name with Different Meanings

Sharing a name is not automatically wrong. Within a bounded context, names should serve that context’s model. If two contexts both have `Customer` yet each needs its own model, keeping the name can make sense.

What is required is making boundaries and mappings explicit:

```text
Sales.Customer
    |
    | CustomerId + selected attributes
    v
Support.CustomerContact
```

At integration boundaries, transfer data according to the consumer’s contract. Do not expose Sales’s full internal model to Support.

## 20. Anti-Pattern: One System-Wide Glossary Without Contexts

A massive glossary with a single definition per term creates a false sense of unity.

Example:

```text
Customer = person who buys products
```

This definition may hold in Sales yet fail in Support, Identity, or Billing.

Glossaries should be scoped:

```text
Sales:
  Customer = buyer account

Support:
  Customer = party represented by a support interaction
```

If an enterprise-level term is required, state clearly whether it is a shared concept or merely a label used for cross-context communication.

## 21. Anti-Pattern: Syncing Docs by Copying Everything

When one context changes, teams sometimes copy its full model into another context’s docs to “stay in sync.” This creates multiple copies of the same knowledge and accelerates documentation drift.

Instead, consumer docs should describe:

- what data the consumer needs,
- what that data means inside the consumer’s context,
- which contract or event delivers it,
- which assumptions the consumer is permitted to make.

Consumers do not need to know the producer’s full internal domain model.

## 22. Anti-Pattern: Using Code Comments to Settle Business Disagreements

A comment like:

```java
// NOTE: order may be cancelled in some cases
```

is insufficient for an important rule. It fails to say what “some cases” are, who decides, and why.

If a rule matters enough to affect invariants, put it into the domain model, tests, and proper docs. Comments should only add rationale that code itself cannot express.

## 23. Anti-Pattern: Docs Describing Implementation Instead of Domain Decisions

Documentation like:

```text
OrderService calls OrderRepository and then publishes a Kafka message.
```

may be factually true about implementation yet leaves unanswered:

```text
Why is Order Confirmed?
Who has the right to Confirm?
Which conditions must hold?
Which event expresses the fact?
What are consumers allowed to infer?
```

DDD documentation should prioritize decisions and domain meaning, covering technical mechanisms afterward when they affect contracts or behavior.

## 24. Using Change Logs to Spot Drift Over Time

Drift often accumulates from many small edits. One decision updates in one sprint, a glossary changes in another, an API keeps an old name, and tests retain old terminology. Months later, nobody knows where divergence began.

A brief change log can record:

```text
2026-03-10
  Sales Order retains a snapshot of commercial terms after Confirmed.

2026-03-12
  Fulfillment no longer re-reads current catalog prices.

2026-03-15
  Event OrderConfirmed adds effectivePrice.
```

Do not log every commit. Log only changes that shift meaning, boundaries, or contracts.

## 25. Using Contracts and Tests to Turn Decisions into Evidence

Every major decision should have at least one mechanism to catch regression: contract tests for integration, domain tests for rules, architecture tests for structure.

Contract example:

```json
{
  "eventType": "OrderConfirmed",
  "orderId": "SO-1024",
  "customerId": "C-77",
  "lines": [
    {
      "productId": "P-10",
      "quantity": 2,
      "effectivePrice": 125000
    }
  ]
}
```

Event docs should explain that `effectivePrice` is the price locked in by Sales Order, not Catalog’s live price. Contract tests guard structure; domain docs guard meaning.

## 26. When Teams Disagree, Move the Debate to Scenarios

Debates over wording drag on easily:

```text
"The Order is paid."
"No, only authorized."
"But the customer already paid."
```

Switch to a scenario:

```text
The payment provider returned authorization success.
Funds have not been captured yet.
Can Sales mark Order as Paid?
Can Fulfillment begin?
```

Scenarios force teams to talk about facts, conditions, and decision authority. Once the answers are clear, terminology usually follows.

## 27. Sample 45-Minute Workshop to Uncover Semantic Drift

A short workshop can follow this structure:

| Duration | Activity | Output |
|---:|---|---|
| 5 min | Pick a disputed scenario | Scope |
| 10 min | Each team describes the scenario separately | Two or more models |
| 10 min | Flag terms with differing meanings | Drift list |
| 10 min | Identify contexts and ownership | Boundaries |
| 5 min | Lock in decision | Rules |
| 5 min | Record docs and examples | Updated artifacts |

The facilitator should ask participants for concrete examples before debating names. This lowers the risk that people agree on words while holding different mental models.

## 28. Sample Documentation Page for a Key Concept

```markdown
# Order — Sales Context

## Meaning
Purchase commitment confirmed by Sales.

## Owner
Sales.

## Lifecycle
Draft -> Confirmed -> Cancelled

## Invariants
- A Confirmed Order does not re-read current catalog prices.
- Total amount is computed from locked-in commercial terms.

## Commands
- ConfirmOrder
- CancelOrder

## Events
- OrderConfirmed
- OrderCancelled

## Integration
Fulfillment consumes OrderConfirmed to create fulfillment work.

## Non-goals
Order does not represent Payment transactions or the Shipment lifecycle.

## Examples
...
```

This template focuses on meaning, ownership, invariants, and boundaries. Readers can grasp the model without reading the entire implementation.

## 29. Reading Docs from Another Team’s Perspective

A simple check is inviting someone from another context to read the doc and answer:

1. Who owns this concept?
2. Am I allowed to modify it?
3. What am I allowed to infer from the event or API?
4. What must I not infer?
5. If a business rule changes, where will I find out?

If readers cannot answer these, the doc likely lacks boundaries or contracts. If they rely on knowledge sitting solely in an expert’s head, the doc does not yet carry shared understanding.

## 30. When Is a Disagreement a Sign of a Better Model?

Not every disagreement is a failure. Clarifying a disagreement can reveal two concepts previously merged by mistake.

Example:

```text
Before:
  OrderStatus = Draft | Confirmed | Paid | Shipped

After:
  SalesOrderStatus = Draft | Confirmed | Cancelled
  PaymentStatus = Authorized | Captured | Refunded
  FulfillmentStatus = Ready | Picking | Packed | Shipped
```

The new model has more states, yet each state has clearer ownership. Complexity now sits inside the right boundaries instead of hiding in one giant enum.

## 31. Checklist for Detecting Shared-Understanding Drift

Before concluding that documentation across teams has drifted, check:

- [ ] Are any terms used without a declared context?
- [ ] Do both teams provide the same example for a given term?
- [ ] Are any rules interpreted with different conditions across teams?
- [ ] Does any lifecycle mix multiple contexts?
- [ ] Are there discrepancies in when an event occurs?
- [ ] Do two teams both assume they own the same decision?
- [ ] Is a model shared solely because names match?
- [ ] Do APIs or events expose a producer’s internal model?
- [ ] Does current documentation record rationales for major decisions?
- [ ] Are tests or contracts protecting those decisions?
- [ ] Can someone from another context read the docs and state boundaries accurately?
- [ ] When a business rule changes, does the team know which docs to update?

If many answers are “no,” the issue is likely larger than a single doc bug.

## 32. Hands-On Exercise: Finding Drift in an E-Commerce System

Suppose four teams exist: Sales, Catalog, Fulfillment, and Payment. Shared docs state:

```text
Order is created when the customer checks out.
Order can be paid and delivered.
Product provides the current price.
When Order is Paid, Fulfillment starts processing.
```

Yet code and meetings reveal:

```text
Sales:
  Price is locked upon ConfirmOrder.

Catalog:
  Price can change at any time.

Payment:
  Paid means funds have been Captured.

Fulfillment:
  Can begin after OrderConfirmed, independent of Payment.
```

Perform these steps:

1. Highlight terms prone to semantic drift.
2. Write scenarios for `checkout`, `ConfirmOrder`, `PaymentCaptured`, and `FulfillmentStarted`.
3. Identify the bounded context owning each state.
4. Separate lifecycles currently collapsed into `Order`.
5. Rewrite a glossary entry for `Order` in Sales.
6. Propose an event contract between Sales and Fulfillment.
7. Write an ADR explaining when prices are locked.
8. Add a test or contract assertion that catches future divergence between docs and behavior.

A good solution need not force all teams onto one model. It must ensure every team knows what its model means, where boundaries sit, and what contracts govern cross-context interactions.

## 33. Conclusion

Detecting drift in understanding is a continuous DDD practice. When multiple teams build a domain together, drift can emerge in terminology, rules, lifecycles, timing, ownership, or boundaries. Documentation makes semantic drift visible, yet docs only have value when tied to the model, decisions, and real examples.

A sustainable workflow starts with evidence: pick a scenario, capture each team’s interpretation, establish contexts and ownership, and settle on terms or rules. When differences are intentional, express them via bounded contexts and contracts. When differences are errors, update the model, docs, and tests together.

Ubiquitous Language is therefore not a demand that everyone use a single word. It is a commitment that every key term holds clear meaning within its context, cross-context differences are named explicitly, and model-changing decisions remain inspectable by others. Documentation then becomes part of the collaborative model rather than a static record trailing behind code.
