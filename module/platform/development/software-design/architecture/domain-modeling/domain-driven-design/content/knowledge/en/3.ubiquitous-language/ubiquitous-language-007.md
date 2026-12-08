# Resolving Language Disagreements Between Teams

In a software project, each team often has its own way of naming concepts they work with every day. Sales staff say "client", support says "user", accounting says "buyer"; all of them might be talking about the same person, or they might be talking about different roles. A harder situation arises when multiple teams use the exact same word yet understand it under different rules. For example, "confirmed order" might mean the customer submitted a request, the system accepted the order, payment was approved, or the warehouse agreed to prepare the goods.

Such disagreements directly affect the software model. If the development team picks a word without clarifying its meaning, class names, states, APIs, and workflows may share the same name while expressing different behaviors. Domain-Driven Design (DDD) addresses this through Ubiquitous Language — a shared language continuously built, used, and refined by domain experts and the development team within the scope of a domain model.

This lesson focuses on spotting disagreements, uncovering the business reasons behind the words, agreeing on phrasing within each bounded context, and keeping that language consistent across source code and inter-team communication.

## 1. Why Are Language Disagreements a Design Problem?

Language is the medium people use to describe concepts, rules, and decisions. When two people use one word yet attach two different meanings to it, they may think they agree when in reality they do not. When each person uses a different word for the same concept, discussions drag on because people constantly have to verify whether they are talking about the same thing.

In software, language disagreements often leave traces in many places:

- Business documents describe one state, while source code uses another name with unclear meaning.
- Two teams both use a `status` field, yet one team considers `CONFIRMED` as request received while the other understands it as payment collected.
- An API uses the term `customer`, while a consuming system treats every login account as a customer.
- Operations staff say "cancel order", while the development team uses the same operation for both pre-payment cancellation and post-transaction refund.
- A change in one team breaks another team's workflow because neither side realized the same term represented different rules.

The consequences go beyond confusing names. The team may build wrong rules, test wrong conditions, create uninterpretable states, or integrate systems with a contract that misrepresents the business. Therefore, resolving language disagreements is part of discovering and designing the domain model, not a late-stage wording cleanup task.

## 2. Identifying Common Types of Disagreements

Before picking terms, determine which kind of disagreement the team is facing. The following types require different handling.

### 2.1. Multiple Words for the Same Concept

Teams may use different words while describing the same concept within the same business scope. For instance, support staff call a person "customer", the product team calls them "buyer", and developers name the class `Account`.

Ask whether those words share the same identity, lifecycle, and rules. If they do, the team can agree on one preferred term in the bounded context while recording synonyms to recognize when reading legacy documents. If the words refer to different roles, do not merge them just to have a single name.

### 2.2. One Word with Multiple Meanings

This is the easiest case to cause misunderstandings. The word "product" in Catalog may be descriptive information for customers to browse; in Fulfillment, what needs managing may be physical stock units, SKU codes, batches, or parcels. Two teams may both say "product" while working with two different models.

One word having multiple meanings is not necessarily wrong. Bounded contexts can have separate models because each context solves a distinct problem set and has its own rules. What must be done is clearly defining the scope where the word has meaning, then expressing relationships between models at integration boundaries.

### 2.3. Thinking You Agree When the Rules Differ

Two teams may both use the phrase "confirmed" without sharing the same conditions for transitioning to that state. The Ordering team may confirm that a purchase request is valid; Payment only considers the transaction done after money is recorded; Fulfillment only begins preparing after stock has been reserved.

This is a disagreement about meaning and rules, which cannot be solved merely by picking a prettier name. The team needs to clarify which event happened, who makes the decision, what conditions must be true, and what the next consequences are.

### 2.4. Vague or Overly Broad Terms

Words like "process", "complete", "valid", "active", or "approved" rarely state exact actions and conditions. A request to "process order" may cover inventory checks, payment capture, packing, and shipping. If source code only has `processOrder()`, readers struggle to know which step the method is responsible for.

Replace generic words with names describing specific actions or states, if the business makes that distinction. For example: `reserveInventory`, `authorizePayment`, `capturePayment`, `prepareShipment`. Specific names expose responsibility boundaries and make business flows easier to verify.

### 2.5. Differences Due to Roles, Workflows, or Languages

A term can be used differently because each team observes the workflow from a different role. Sales cares about buyers and sales opportunities; accounting cares about the party responsible for payment; operations cares about the delivery recipient. In multilingual teams, a Vietnamese word and an English word may not cover the same semantic scope.

In such cases, do not translate word-for-word mechanically. Ask each side to describe real scenarios, their responsibilities, and their rules. Only after understanding the concept should you decide on names in the ubiquitous language.

## 3. Principles for Building a Ubiquitous Language

DDD does not require the entire enterprise to use a single word for every concept. Ubiquitous Language is defined within a bounded context — where a model has consistent meaning. The following principles help the team maintain clarity.

### 3.1. Agree on Meaning Before Agreeing on Names

Do not start a discussion with "what should we name this?". Start with "what is this object, when does it exist, who uses it, who modifies it, and what rules apply?". Once sides understand the same concept, picking a word usually becomes much easier.

A good definition needs concrete examples and boundaries. For instance, "order created" may mean the system recorded the customer's request; it does not yet assert that payment succeeded or the warehouse reserved stock. That description is more useful than a short definition like "order has been processed".

### 3.2. One Clear Meaning per Bounded Context

Within a bounded context, a term should have consistent meaning when used in conversation, documentation, and source code. If the same word is used for two different concepts within the same context, consider renaming or separating concepts explicitly.

Across bounded contexts, the same word can carry different meanings. Catalog and Fulfillment do not have to share one `Product` model. What matters is that each side understands its model and knows how to translate or exchange information with the other.

### 3.3. Use Business Language in Source Code

Ubiquitous Language only has value when it appears in daily development work. Class, method, variable, event, and test names should reflect concepts that domain experts recognize.

For example, if the business distinguishes "authorizing payment" from "capturing money", the source code should express two separate behaviors:

```java
public final class Payment {
    public void authorize() {
        // Validate and request the payment provider to authorize the transaction.
    }

    public void capture() {
        // Request capture of the previously authorized funds.
    }
}
```

The name `process()` does not tell readers which behavior is taking place. The names `authorize()` and `capture()` clarify the business distinction while helping tests express corresponding scenarios. The code example only illustrates naming; actual conditions and lifecycle must follow the Payment context's rules.

### 3.4. Use Examples and Rules to Test Definitions

A definition that looks clear in isolation may fail against real scenarios. Test terms with normal cases, exceptions, edge cases, and debated scenarios.

For the state "order confirmed", ask:

- Can an order be confirmed without a payment result?
- If payment is declined, what is the order state?
- If the warehouse cannot reserve stock, who decides the next step?
- At what points can a customer cancel an order?
- Can staff confirm manually, and how is that action recorded?

These questions force the team to talk about rules rather than just arguing over words.

### 3.5. Treat Language as Part of an Evolving Model

Ubiquitous Language is not an immutable dictionary. As the team discovers more rules, old names may no longer fit. When that happens, update related models, source code, docs, tests, and integration contracts. Changing a term must go hand-in-hand with verifying whether business meaning changed or only the name changed.

## 4. Process for Resolving Language Disagreements

A short yet disciplined process keeps discussions focused on the business and produces verifiable results.

### Step 1: Collect Real Usage

Record the contested word and verbatim sentences from actual work contexts. Gather examples from conversations, forms, reports, screens, operational procedures, APIs, or current source code.

Do not only ask "how do you define this word?". Ask "when was the last time you did this?", "what happened right before?", and "after this step, who does what?". Concrete scenarios usually expose true meaning better than abstract definitions.

### Step 2: Place Interpretations Side by Side

Create a small table comparing who uses the term, which object is referred to, conditions, actions, and outcomes. Highlight similarities and differences.

| Question | Ordering Team | Payment Team |
|---|---|---|
| What does "confirmed" mean? | Purchase request passed checks and was accepted | Transaction was approved by the payment provider |
| Main condition | Order info valid, items orderable | Payment provider returns successful authorization |
| Outcome | Order transitions to accepted state | Transaction transitions to authorized state |
| Responsibility | Manage order lifecycle | Manage payment lifecycle |

If the sides are describing two different events, do not force them into the same state. Use separate names for each event and clarify the relationship between them.

### Step 3: Distinguish Wording Disagreements from Business Disagreements

There are at least three possibilities:

1. **Same concept, different phrasing:** agree on one preferred term and record synonyms.
2. **Different concepts, accidentally using the same word:** give separate names and establish model boundaries.
3. **Unresolved rule or policy:** a business authority must decide the rule; the development team should not try to solve it by renaming alone.

Sometimes a disagreement stems from two teams owning different parts of a workflow. In that case, clarify responsibilities and handoffs between teams, not just the glossary.

### Step 4: Identify Bounded Context Scope

Ask whether both sides are working within the same model. If a term carries different meanings due to different goals and rules, that may indicate two bounded contexts.

For example, `Product` in Catalog has display name, description, categories, and marketing content. In Fulfillment, the unit to handle may be `StockItem` or `SKU`, tied to dimensions, warehouse location, and packability. Catalog cares what customers choose; Fulfillment cares which physical item the warehouse must pick and ship.

Do not split a bounded context solely because two teams use two different words. Consider rules, responsibilities, lifecycles, data ownership, and how models change. Conversely, do not force two models into one just to reduce the number of terms.

### Step 5: Choose Verifiable Terms and Definitions

Within the identified context scope, pick names easily understood by both experts and developers. A definition should answer:

- What does this concept represent?
- Which context does it belong to and who is responsible for it?
- When does its lifecycle begin and end?
- Which rules or conditions apply?
- Which examples belong to this concept, and which cases do not?
- Which similar terms or legacy names must be recognized?

If some questions cannot be answered yet, explicitly note what remains undecided and who is responsible for confirming. Do not turn development-team assumptions into official business definitions.

### Step 6: Update Model, Source Code, and Documentation

Once agreed, update places using that term: domain diagrams, classes and methods, event names, tests, guides, screens, APIs, or integration schemas. If renaming affects live systems, plan compatibility and migration appropriately.

A definition sitting only in meeting minutes is quickly forgotten. Ubiquitous Language needs to be expressed in the artifacts the team uses to build and operate the system.

### Step 7: Verify with Scenarios and Feedback

Review definitions with domain experts using the collected scenarios. Check whether names in source code help readers understand behavior accurately. When a new scenario reveals a contradiction, update the model and record the new decision.

```mermaid
flowchart TD
    A[Detect contested term] --> B[Collect real examples]
    B --> C[Compare interpretations and rules]
    C --> D{Same concept?}
    D -->|Yes| E[Agree on name and definition]
    D -->|No| F[Separate models and context scopes]
    F --> G{Difference due to policy?}
    G -->|Yes| H[Domain expert decides]
    G -->|No| I[Define separate terms per context]
    H --> E
    I --> J[Agree on exchange contract]
    E --> K[Update model, code, tests, docs]
    J --> K
    K --> L[Verify with real scenarios]
```

## 5. End-to-End Example: "Confirmed Order" in E-Commerce

Suppose a company has three teams: Ordering receives orders, Payment processes payments, and Fulfillment prepares shipments. In a meeting, all three teams say "confirmed order". When developers ask which moment counts as confirmed, the answers differ:

- Ordering: the customer submitted the order and mandatory fields passed validation.
- Payment: the transaction has been authorized by the payment provider.
- Fulfillment: the warehouse has reserved the required quantity and can start preparing.

If one shared `CONFIRMED` status is used for all three meanings, the system cannot clearly express cases where an order was received yet payment has not completed, or payment succeeded yet the warehouse could not reserve stock.

### 5.1. Clarifying the Concepts

After discussing concrete scenarios, the teams can agree on expressions within their own scopes:

| Bounded Context | Term | Meaning |
|---|---|---|
| Ordering | `OrderPlaced` | Customer submitted a purchase request and Ordering recorded the order |
| Ordering | `OrderAccepted` | Order passed validation checks under Ordering's responsibility |
| Payment | `PaymentAuthorized` | Payment amount was authorized according to provider results |
| Payment | `PaymentCaptured` | Funds were recorded/collected according to the payment workflow |
| Fulfillment | `InventoryReserved` | Required stock quantity has been reserved for the order |
| Fulfillment | `ShipmentPrepared` | Goods have been prepared according to the shipping workflow |

These names are merely an illustrative model. A business may have a different workflow, such as not requiring authorization before capturing funds, or allowing stock reservation before payment. Final terms must accurately reflect actual policy.

### 5.2. Describing Relationships Between Events

After distinguishing concepts, the teams can describe the coordination flow as follows:

```mermaid
sequenceDiagram
    participant C as Customer
    participant O as Ordering
    participant P as Payment
    participant F as Fulfillment
    C->>O: Submit order request
    O-->>O: Validate and record order
    O-->>P: OrderAccepted
    P-->>P: Request payment authorization
    P-->>F: PaymentAuthorized
    F-->>F: Reserve stock and prepare shipment
    F-->>O: InventoryReserved
```

The diagram helps clarify event names and order in one design option. A real system must explicitly define what happens if payment fails, stock runs out, events arrive late, or events are delivered repeatedly. Those cases are part of the rules and contracts between contexts.

### 5.3. Naming in Source Code by Context Language

Ordering can represent its order-acceptance behavior using names fitting its model:

```java
import java.util.UUID;

record OrderId(UUID value) {}
record OrderAccepted(OrderId orderId) {}

public final class Order {
    private final OrderId id;

    public Order(OrderId id) {
        this.id = id;
    }

    public OrderAccepted accept() {
        // Check conditions under Ordering's responsibility.
        // Transition order status and create OrderAccepted event.
        return new OrderAccepted(id);
    }
}
```

Payment uses its own terms for payment behaviors:

```java
import java.util.UUID;

record PaymentId(UUID value) {}
record PaymentAuthorized(PaymentId paymentId) {}

public final class Payment {
    private final PaymentId id;

    public Payment(PaymentId id) {
        this.id = id;
    }

    public PaymentAuthorized authorize() {
        // Check Payment status and coordinate authorization request.
        return new PaymentAuthorized(id);
    }
}
```

Do not rename Payment's behavior to `confirmOrder()` just to match Ordering's phrasing. Source code must express the responsibility of the context owning the behavior. When integrating, both sides agree on event or API contracts and translate data as needed.

## 6. Keeping Language Clear Between Bounded Contexts

Ubiquitous Language is maintained inside each bounded context. When contexts communicate, the team needs to clarify the meaning of data crossing boundaries. Several common approaches apply.

### 6.1. Context Map and Integration Contracts

A Context Map describes relationships between contexts and helps teams know who supplies information, who consumes it, and how strong dependencies are. Integration contracts must define field names, states, events, versions, and the business meaning of data.

A `status` field in an API should not be described solely by a list of values. The contract must explain what each value signifies, state transition conditions, who may emit it, and what consumers are allowed to infer from it.

### 6.2. Published Language

Published Language is a documented exchange language allowing multiple contexts to understand integration contracts. It often appears in event schemas, APIs, or messages. A Published Language needs to be stable and clearly defined, though that does not mean every context must use the same internal structure.

For example, the integration event `OrderAccepted` can carry `orderId`, acceptance timestamp, and minimal info needed by consumers. Payment does not need to use Ordering's exact `Order` class; it only needs to understand the published contract.

### 6.3. Anti-Corruption Layer

An Anti-Corruption Layer (ACL) is a translation layer preventing the internal model from being dominated by naming, structures, or rules of external systems. ACLs are especially useful when integrating with legacy systems or vendors whose models do not fit the current context's language.

For instance, a legacy system sends `status = 3`, where value 3 means "payment captured". The ACL can translate that value into a clear type and term in the Payment model while handling unrecognized values. Thus, domain logic does not get littered with conditionals depending on external system status codes.

### 6.4. Avoid Sharing Models Just to Share Words

Two contexts sharing a term does not prove they should share one class or one database schema. Each context may require different data, lifecycles, and rules. Share contracts at boundaries when needed, while keeping internal models focused on their own context's responsibilities.

## 7. Maintaining Ubiquitous Language in Daily Work

A workshop can resolve immediate disagreements, but Ubiquitous Language endures only when used in regular activities.

### 7.1. Tie Terms to Development Artifacts

When writing user stories, acceptance criteria, tests, code reviews, and API docs, use agreed terms. If a requirement uses a new word or uses an old word with a different meaning, ask questions before implementing.

Tests can help protect term meanings. For instance, test `cannot_accept_order_without_items` describes a concrete rule better than `invalid_order`. Good test names help readers understand expected behavior and spot when a business definition changes.

### 7.2. Use Concrete Examples in Refinement and Review

When discussing a term, ask for at least one normal example and one exception example. You can use Example Mapping, Event Storming, or other workshop techniques to discover events, rules, and unanswered questions.

The goal of a workshop is not producing a nice list of words. Results must clarify the events, behaviors, conditions, and responsibilities the system must embody.

### 7.3. Record Decisions and Owners

For terms affecting multiple teams, note the context, definition, examples, business confirmer, places used in code or integration contracts, and update date. You do not necessarily need a massive document; a structured glossary or short doc page is enough if the team actually maintains it.

When policy disputes occur, identify who has decision authority. The development team can propose models and point out technical consequences, but should not unilaterally pick a business policy just to make names consistent.

### 7.4. Handle Terminology Changes in a Controlled Way

When a term changes, identify the blast radius: source code, stored data, APIs, events, dashboards, reports, operational guides, and external systems. For contracts actively consumed, you may need a new version, compatibility phase, or data migration.

Not every rename is a model change. Sometimes wording just needs clarifying; other times discovering a new meaning forces changes to states, rules, or context boundaries. Note the type of change so testing covers the right scope.

## 8. Term Recording Template

A glossary entry can use the following structure:

| Field | Content to Record |
|---|---|
| Term | Preferred name used in the context |
| Bounded Context | Scope where the definition is valid |
| Definition | Concise, clear business meaning |
| Examples | Concrete scenarios belonging to the concept |
| Exclusions | Easily confused cases not belonging to the concept |
| Related rules | Conditions, behaviors, lifecycles, or invariants |
| Synonyms / legacy names | Phrasings to recognize when reading old documents |
| Confirmed by | Expert or role responsible for business confirmation |
| Where used | Related model, code, tests, APIs, or events |
| Status | Proposed, agreed, or under review |

Example:

| Field | Illustrative Value |
|---|---|
| Term | `PaymentAuthorized` |
| Bounded Context | Payment |
| Definition | Payment provider has approved the authorization request for the transaction |
| Examples | Card transaction authorized with a provider reference code |
| Exclusions | Funds already collected/captured; inventory already reserved in warehouse |
| Related rules | Emitted only after receiving and validating authorization result |
| Synonyms / legacy names | "Payment confirmed" — legacy phrasing, no longer preferred |
| Confirmed by | Payment business representative |
| Where used | `Payment.authorize()`, event `PaymentAuthorized`, Payment tests |
| Status | Agreed |

Glossary entries are communication tools. They do not replace models, executable rules, or integration contracts. When a definition contradicts actual behavior, the team must investigate and update the model rather than merely editing wording in the table.

## 9. Mistakes to Avoid

- **Voting on words without analyzing meaning:** a word liked by more people does not necessarily describe the business accurately.
- **Forcing the whole enterprise to use one single model:** bounded contexts may need separate phrasings for the same broad concept.
- **Using a glossary instead of conversation:** documents cannot resolve policies that experts have not agreed upon.
- **Renaming classes without changing rules:** code may look cleaner while behavior retains the original ambiguity.
- **Letting terms exist only in docs:** if code, tests, and APIs use different names, the team continues having multiple interpretations.
- **Using technical words instead of business concepts:** names like `Data`, `Info`, `Process`, or `Manager` rarely help readers understand domain responsibilities.
- **Merging distinct states:** `OrderAccepted`, `PaymentAuthorized`, and `InventoryReserved` cannot substitute for one another just because all are casually called "confirmed".
- **Ignoring legacy systems and integration teams:** new terms must be explicitly mapped when data crosses boundaries.
- **Failing to revisit decisions:** models and language must evolve when the business changes or new examples expose contradictions.

## 10. Checklist for a Disagreement Resolution Session

Before wrapping up a discussion, check:

- [ ] Contested word or phrase and actual usage context have been identified.
- [ ] Teams have provided examples, exception scenarios, and related rules.
- [ ] Wording disagreements have been separated from policy or responsibility disagreements.
- [ ] Which bounded context the term belongs to has been identified.
- [ ] Definition has clear boundaries: what is included and what is excluded.
- [ ] Someone is responsible for confirming business decisions.
- [ ] Places needing updates in model, code, tests, docs, and integration contracts are identified.
- [ ] Sides have re-verified the definition against real scenarios.
- [ ] Unresolved points are recorded along with owners and next steps.

## 11. Self-Check Questions

1. Why can two teams using the same word still understand the business differently?
2. How do you distinguish multiple words referring to one concept from one word referring to multiple concepts?
3. Why is it necessary to identify the bounded context before deciding whether a term must be shared?
4. When is a language disagreement actually a disagreement about business policy?
5. Why should examples and exception scenarios be used to test definitions?
6. In which parts of software development should Ubiquitous Language appear?
7. How do Published Language and Anti-Corruption Layers help bounded contexts communicate while preserving separate models?
8. When renaming a term in an API or domain event, what impacts need to be evaluated?
9. What information does a good glossary need to help the team make decisions?
10. If Ordering and Payment both use the word "confirmed" for two different events, how would you reorganize the model and integration contracts?

## Conclusion

Resolving language disagreements starts with understanding how teams actually work, then clarifying concepts, rules, and their scopes. If sides only differ in phrasing for the same concept, unify the term within the bounded context. If the same word represents different concepts or policies, clarify the models and responsibilities rather than forcing them into a shared name.

Ubiquitous Language is only truly useful when domain experts and the development team use it together in communication, models, source code, tests, and integration contracts. When terms are verified with real scenarios and updated alongside the model, the team reduces misunderstandings, detects business boundaries earlier, and changes software with greater confidence.
