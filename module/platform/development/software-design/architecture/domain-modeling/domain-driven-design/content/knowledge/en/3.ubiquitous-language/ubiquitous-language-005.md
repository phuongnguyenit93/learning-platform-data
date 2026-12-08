# Building a Glossary Tied to Context and Usage Examples

In an organization, the same word can be used by multiple teams while carrying different meanings. The sales team refers to an "order" as a purchase commitment with a customer. The warehouse team might use "order" to mean a request to pick, pack, and ship goods. The payments team cares about the amount to collect, payment attempts, and refund transactions. If the development team puts all these interpretations into a single shared model without clarifying boundaries, business rules easily get tangled together.

In Domain-Driven Design (DDD), *Ubiquitous Language* is the language shared by domain experts and the development team when communicating, modeling, writing documentation, and naming things in source code. A *glossary* captures key words, agreed definitions, and examples showing how a word is used in a concrete situation.

However, a DDD glossary must be tied to a contextual scope. A term with a clear meaning in one *Bounded Context* can carry a different meaning in another context. The goal of the glossary is to help everyone understand and use the right words within the scope they are working in, while identifying where meanings must be translated when contexts communicate with one another.

After this lesson, you will be able to:

- Explain why a glossary must specify the context of use.
- Identify the terms, definitions, examples, and relationships required in an entry.
- Build a glossary from conversations with domain experts and real scenarios.
- Spot ambiguous words, synonyms, and cases where a word means different things across Bounded Contexts.
- Keep the glossary synchronized with the model, source code, and inter-team communication.

## 1. What Problems Does a Glossary Solve in DDD?

Language is the tool people use to talk about a domain. When each person uses a word according to their own understanding, a conversation can sound aligned while leading to different decisions.

For example, in an e-commerce meeting, someone says: "The order is completed." This sentence can be interpreted in several ways:

- The order has been successfully placed by the customer.
- The order has been paid in full.
- The goods have been packed and handed over to the carrier.
- The customer has received the goods.
- The return window has ended and the order record is closed.

If the development team only creates a single `COMPLETED` status, the software will not clearly show which milestone the speaker is referring to. Teams may use the same word while expecting different behaviors.

A glossary helps:

**Align meaning.** Each important term has a confirmed definition within a specific scope. When discussing that term, everyone has a common reference point.

**Clarify boundaries.** The glossary records which Bounded Context a term belongs to. This helps avoid assuming that one team's model must be used verbatim by every other team.

**Tie words to behavior.** Usage examples show which sentences, workflows, decisions, events, or rules the term appears in. Definitions are therefore easier to verify than an abstract description.

**Detect conflicts early.** Synonyms, polysemes, inconsistent phrasing, and differences between teams are surfaced for discussion before becoming design flaws.

**Keep models and source code understandable.** When terms are agreed upon, class names, attributes, methods, domain events, and APIs can reflect how the organization actually understands the business.

A glossary does not replace conversations with domain experts. It records what has been clarified so the team can use it consistently and continue refining it as domain understanding evolves.

## 2. Why Must Terms Be Tied to Context?

In DDD, a *Bounded Context* is a boundary within which a domain model and its language have consistent meaning. This boundary is often aligned with a business capability, team responsibility, or part of a system. An organization can have multiple Bounded Contexts, each solving part of the problem with its own model.

Therefore, do not assume a term has only one definition across the entire enterprise. For example, the word "Product" can be understood as follows:

| Context | Term | Meaning in Context |
|---|---|---|
| Product Catalog | Product | Definition of an item offered by the business, including name, description, attributes, and selling options |
| Sales | Order Line Product | Product information recorded at the time of purchase, potentially including locked-in name and price |
| Fulfillment | Stock Item | Physical unit or item code the warehouse needs to locate, pick, and pack |

These three interpretations relate to the same item yet serve different decisions. Catalog cares about published information and sellability. Sales needs to know what the customer agreed to buy at what price. Fulfillment needs to identify the exact physical item to retrieve from the warehouse.

Similarly, "Order" may refer to a purchase commitment in the Sales Context, whereas Fulfillment Context has a request to carry out delivery. The two objects are related but do not necessarily share the same lifecycle or rules.

### Distinguishing a Glossary, Data Dictionary, and API Documentation

These document types can link to one another while answering different questions:

| Document | Primary Question | Typical Content |
|---|---|---|
| Domain glossary | What does this word mean in the business context? | Definition, context, examples, related terms, and accepted usage |
| Data dictionary | What value does this data field store and what is its structure? | Column name, data type, value domain, constraints, and data source |
| API documentation | How do other components call this interface? | Endpoints, requests, responses, error codes, authentication, and versioning |

For example, the domain glossary explains "Delivered Date" as the timestamp when the carrier confirms handing over goods to the recipient under Fulfillment Context rules. The data dictionary might describe field `delivered_at` as a UTC timestamp stored in the database. API documentation describes which response returns this field and when it can be absent.

With only a field name like `status` or `delivered_at`, readers may still fail to understand the business meaning of the data. The glossary supplies that meaning.

## 3. What Information Should an Entry Contain?

There is no need to turn a glossary into a heavy document set. A good entry needs enough information for readers to understand where the term is used, what it means, and how it should be applied.

You can start with the following structure:

| Field | Content to Record | Purpose |
|---|---|---|
| Canonical term | Name agreed upon by the team | Establish consistent phrasing in the context |
| Context | Bounded Context or business scope name | Bound where the definition is valid |
| Definition | Concise, clear business meaning | Answer what the term represents |
| Usage examples | Spoken sentences, scenarios, rules, or events using the term | Test the definition in practice |
| Exclusions / distinctions | Easily confused concepts or cases not covered by the definition | Prevent unintended meaning drift |
| Related terms | Directly related concepts | Help understand the term within the model |
| Name in source code (if any) | Agreed class, type, method, or event name | Connect business language with source code |

For small teams, the first four fields may suffice, adding the remaining fields as needed. Not every term needs a corresponding class or event name.

### Sample Entry

```text
Term: Order
Context: Sales
Definition:
  A purchase commitment recorded when the system accepts a customer's
  purchase request according to sales policy.

Usage examples:
  "Order ORD-1042 has been confirmed with two order lines."
  "An order may only be cancelled if it has not entered a processing
   state where sales policy disallows cancellation."

Exclusions:
  Picking and shipping requests belong to the Fulfillment Context.

Related terms:
  Order Line, Order Placed, Order Cancellation.

Name in source code:
  Order, OrderPlaced.
```

The definition above is an illustrative example. An organization must adjust it to its actual policies and operations. The key point is that the definition has boundaries: Order belongs to the Sales Context and has concrete acceptance conditions.

## 4. Building a Glossary from Business Conversations

A glossary should emerge from the language experts and developers actually use. If an engineer invents names alone and writes them into a document, the result may look technically consistent yet fail to reflect how the business operates.

### Step 1: Select the Context and Scope

First, determine which part of the business the team is modeling. Scope might be Sales, Payment, Fulfillment, or another specific Bounded Context.

Do not start with a mandate to "build a company-wide dictionary" before identifying who uses the model and which decisions need support. A clear scope helps discussions go deep into real terms and rules.

Record:

- The Bounded Context under examination.
- Business capabilities or workflows the context is responsible for.
- Teams and experts participating in confirming terms.
- External contexts exchanging data or events with this context.

### Step 2: Collect Words in Real Scenarios

Observe how experts describe work, handle exceptions, and explain decisions. You can use interviews, workshops, Event Storming, workflow analysis, user stories, and examples from past transactions.

Do not collect only nouns. Domain language also includes:

- **Nouns:** Order, Customer, Shipment, Invoice.
- **Actions:** Place Order, Capture Payment, Dispatch Shipment.
- **States:** Pending Approval, Paid, Dispatched, Delivered.
- **Events:** Order Placed, Payment Captured, Shipment Delivered.
- **Policies and rules:** Return Policy, Credit Limit, Free Shipping Eligibility.
- **Units and measurement concepts:** Billable Weight, Available Quantity, Settlement Amount.

Verbs are particularly useful because they express behavior and decisions. If people only agree on nouns without clarifying what "confirm", "approve", "record", or "complete" mean, the model remains ambiguous.

### Step 3: Spot Ambiguous Words and Alternative Phrasings

When a term appears, ask:

- Is the speaker using this word to refer to an object, action, state, or event?
- Does this word mean the same thing in every scenario?
- Does another team use a different word for the same concept?
- Is there a word that looks identical yet represents two different concepts?
- Are there cases where this term does not apply?

For example, "customer" can mean the buyer, the payer, or the recipient. In a gift purchase, these three roles can belong to three different people. If the system only has one `customer` field, the business definition must be clarified before choosing a data model.

### Step 4: Write Bounded Definitions

A definition should be short yet point out the essence and limits of the term. Avoid using another vague word to explain the term being defined.

An insufficiently clear example:

> An order is an order created by a customer.

This definition repeats the term being explained and does not say when a request becomes an order.

A clearer example in the Sales Context:

> An order is a purchase commitment recorded by the system after a purchase request passes checks and is accepted under sales policy.

The second definition clarifies when an Order comes into existence and its connection to order acceptance policy. If the business has multiple order types with different rules, specify the order type or create more specific terms.

### Step 5: Add Examples and Counter-Examples

Usage examples check whether the definition fits real scenarios. Counter-examples help show what does not belong to the concept, especially for words frequently confused.

Example with the term `Shipment` in the Fulfillment Context:

- Example: "Shipment SH-902 has been handed over to the carrier and has a tracking number."
- Counter-example: "Order ORD-1042 has been paid" does not prove a shipment has been created or left the warehouse.

If a term cannot produce an example sentence that team members interpret the same way, continue discussing instead of rushing it into the agreed-terms list.

### Step 6: Verify Using Scenarios and the Model

Read through the entries with domain experts using a concrete workflow. Check both normal flows and exceptions. Then verify whether the terms align with:

- Business rules and decisions.
- States and state transitions.
- Command names, domain events, and objects in the model.
- Documentation and communication contracts between Bounded Contexts.

If a definition says "an Order is only created after payment succeeds" while scenarios allow placing an order first and paying later, either the definition or the model contradicts reality. The team needs to revise and reconfirm.

## 5. Example Glossary for an E-Commerce System

Suppose an e-commerce business organizes its work into three illustrative Bounded Contexts: Sales, Payment, and Fulfillment. This is just one way to divide things for explanation; actual boundaries depend on the organization and each team's responsibilities.

### 5.1. Terms in the Sales Context

| Term | Definition | Usage Example |
|---|---|---|
| Order | Purchase commitment recorded when a purchase request is accepted per sales policy | "Order ORD-1042 consists of two lines and has a locked-in total." |
| Order Line | A line item in an Order, recording the item, quantity, and accepted pricing terms | "Order Line 2 has a quantity of two." |
| Order Placed | Event indicating the system accepted and recorded an Order | "OrderPlaced is emitted after the order passes required checks." |
| Order Cancellation | Workflow terminating a purchase commitment per Sales cancellation conditions | "Cancellation request was rejected because the order passed the non-cancellable milestone." |

### 5.2. Terms in the Payment Context

| Term | Definition | Usage Example |
|---|---|---|
| Payment | Record processing money collection for a payment obligation referenced from a sales transaction | "Payment PAY-81 is awaiting a result from the provider." |
| Payment Attempt | A single submission of a payment processing request to a payment method or provider | "Payment PAY-81 has a second attempt after the first was declined." |
| Capture | Action recording collection of an authorized amount according to the payment workflow | "Payment was captured for 500,000 VND." |
| Refund | Transaction returning all or part of a collected amount according to refund conditions | "Refund RF-18 returns 100,000 VND for the original transaction." |

In this example, one Payment can have multiple Payment Attempts. Therefore, the two terms should not be used interchangeably. One failed attempt does not necessarily mean the entire payment obligation has permanently failed.

### 5.3. Terms in the Fulfillment Context

| Term | Definition | Usage Example |
|---|---|---|
| Fulfillment Order | Internal request to prepare and deliver part or all of sold goods | "Fulfillment Order FO-32 was assigned to the North warehouse." |
| Picking | Activity of locating and retrieving the exact items and quantities per the fulfillment request | "Picking completes when listed items are fully picked or shortage is recorded." |
| Shipment | Unit of goods packed and handed over for transport, with its own tracking details | "Shipment SH-902 was handed over to the carrier." |
| Delivered | State confirming goods have been handed over to the recipient per accepted delivery proof | "Shipment transitions to Delivered after receiving successful delivery confirmation." |

The entries above show that one Order in Sales can lead to one or more Fulfillment Orders, and one Fulfillment Order can be fulfilled via one or more Shipments depending on operations. These relationships must be confirmed in the real domain; they should not be inferred solely from names.

### 5.4. Cross-Context Term Mapping Table

Some words appear in multiple places without sharing the same definition. A mapping table helps teams understand data and messages when communicating across context boundaries.

| Common Word | Sales | Payment | Fulfillment |
|---|---|---|---|
| Order | Accepted purchase commitment | Reference to an obligation requiring collection | Source generating fulfillment and delivery requests |
| Customer | Person or organization making the purchase | Obligated party or registered payment method holder | May be the requester; recipient may differ |
| Amount | Sales value or amount customer owes per Order | Amount requested to collect, collected, or refunded | May not be a primary concept; Fulfillment cares about quantities and items |

This is a table aligning interpretations, not a requirement that every context share the same `Order`, `Customer`, or `Amount` class. When exchanging data, each context must clearly define what data is sent, what is received, and how to interpret it in its own model.

## 6. Turning Agreed Language into Names in the Model and Source Code

A glossary is only useful long-term when that language is used in daily work. The development team should use confirmed terms when naming objects, behaviors, states, and domain events.

For example, in the Sales Context:

```java
public class Order {
    private OrderId id;
    private List<OrderLine> lines;
    private OrderStatus status;

    public void cancel(CancellationReason reason) {
        // Check Order cancellation policy and conditions.
    }
}
```

The names `Order`, `OrderLine`, `OrderStatus`, and `CancellationReason` express concepts defined in the Sales context. The method name `cancel` expresses the business action the object supports. The method body is illustrative only; concrete rules must come from actual policies.

When an event is emitted, the event name should describe what happened:

```text
OrderPlaced
OrderCancelled
PaymentCaptured
RefundIssued
ShipmentDispatched
ShipmentDelivered
```

These names help readers recognize which behavior the event belongs to. Distinguish an occurred event from a request to perform an action. For example, `CancelOrder` can be a command requesting cancellation; `OrderCancelled` is the event confirming the order was cancelled. Swapping these two names blurs the difference between intent and outcome.

When a name in source code differs from the term in the glossary, check whether it is an intentional distinction or a sign of unaligned language. Not every business word must map one-to-one to a class. However, if an important concept is called by multiple names within the same context, the team should unify the naming or document the reason.

## 7. Handling Synonyms, Polysemes, and Evolving Terms

### Synonyms Within the Same Context

A concept may be called by several phrases like "cancel order", "delete order", and "drop order". These sound similar yet may describe different behaviors:

- Cancel order: terminate a recorded Order according to policy while retaining history.
- Delete draft: remove an object that has not yet become an official Order.
- Remove order line: take an Order Line out of a draft prior to placing the order.

If behaviors differ, use separate terms and write clear definitions. If they truly refer to a single concept, choose one canonical term; list the other phrasings under synonyms for reference, but do not mix them in the model and everyday communication.

### One Word with Multiple Meanings

Words like "complete", "confirm", "processed", or "success" are often too broad. Ask which state changed, which event occurred, and who confirmed the outcome.

Instead of writing `Completed`, you may need more specific terms such as `PaymentCaptured`, `ShipmentDispatched`, `ShipmentDelivered`, or `ReturnClosed`, depending on the domain. Do not invent new names merely to make code longer; names must distinguish milestones that carry different business meanings.

### Different Terms Across Contexts

If Sales calls it `Order` and Fulfillment calls it `Fulfillment Order`, that may accurately reflect each context's distinct responsibility. There is no need to force both teams to share one definition. Instead, the glossary documents the relationship and integration docs explain how information translates between the two models.

When changes happen, determine the scope of impact:

1. Does the new definition apply to one context or multiple contexts?
2. Is this a name change or a change in business meaning?
3. Do models, data, APIs, or already-published events need compatibility with the old understanding?
4. Which teams need to confirm and update documentation?

A change in definition usually has a broader impact than a spelling change. If "Customer" from now on refers to the payer instead of the buyer, related rules and data may need re-evaluation.

## 8. Using the Glossary at Boundaries Between Bounded Contexts

When two contexts communicate, terms from the sending context do not automatically carry the same meaning in the receiving context. For instance, Sales might emit an `OrderPlaced` event with order ID, order lines, and shipping address. Fulfillment receives that information to create a fulfillment request in its own model.

Conceptual flow:

```text
Sales Context
  Order is accepted
       |
       | OrderPlaced
       v
Integration Boundary
  Validate and translate necessary information
       |
       v
Fulfillment Context
  Create Fulfillment Order
  Assign warehouse and prepare goods
```

At this boundary, the team needs to clarify:

- What event does `OrderPlaced` signify, and what are its emission conditions?
- What does the Order ID mean in Sales, and how does Fulfillment store it as a reference?
- Does Sales send a snapshot of the finalized shipping address or only a reference ID to an address?
- Under what circumstances can Fulfillment reject or only partially fulfill the request?
- If details change after the event is emitted, how is the receiving context notified?

Translation can be handled through a translation layer, adapter, or integration mechanism fitting the Context Map. The glossary helps teams know which words belong to the source model, which belong to the target model, and how they relate. It does not replace the integration contract itself, but makes that contract easier to understand.

## 9. Maintaining the Glossary as Part of the Workflow

A glossary is a living document. The domain can change as the business adds products, policies, or workflows. If terms change while the glossary goes un-updated, the document quickly loses value.

Helpful practices include:

- **Assign ownership:** each Bounded Context should have someone coordinating updates and a business authority confirming definitions.
- **Update when the model changes:** when adding a new state, rule, command, or domain event, check if any term needs adding or adjusting.
- **Bring terms into discussions:** during refinement, design reviews, and code reviews, ask whether names reflect agreed definitions.
- **Keep change history:** for important terms, record change dates, reasons, and affected contexts to explain past decisions.
- **Easy to find and edit:** place the glossary where members use it daily, support search, and allow proposing edits.
- **Do not record every ordinary word:** prioritize terms affecting rules, decisions, states, events, or cross-team communication.

In practice, a term may be in a proposed, under-discussion, or agreed state. Distinguishing this status helps avoid treating a temporary phrasing as an official decision.

## 10. Common Mistakes

**Creating one shared dictionary for the entire system.** This approach easily forces teams into an artificial unified model. Tie definitions to Bounded Contexts and document differences across contexts.

**Recording only names and short definitions.** Without examples, teams struggle to verify whether a term is understood properly in real scenarios. Add at least one contextual usage sentence.

**Defining using unexplained terms.** For example, defining "Capture is processing a payment" fails to clarify which step capture is. Describe the action, conditions, and outcome.

**Letting engineers decide business language alone.** The development team can propose phrasing, but domain experts must confirm meanings and exceptions.

**Putting every word into the glossary.** An overly long list containing words without domain significance makes the document hard to search. Focus on words likely to cause misunderstandings or govern the model.

**Failing to sync with source code.** The glossary says `Payment Attempt` while code uses `Transaction`, when the two concepts have different scopes. When meaning drift is detected, resolve and fix it intentionally.

**Treating the glossary as an immutable document.** As policies and models evolve, definitions need re-examination too. Integrate updating into the team's workflow.

## 11. Practice Exercise

An appointment booking platform has three teams: Booking, Billing, and Clinic Operations. Members frequently use the words "Appointment", "Patient", "Payment", and "Completed" without agreeing on their meanings.

Choose one Bounded Context, then build at least five glossary entries. Each entry should include a canonical term, context, definition, and one usage example. Among them, select at least two words likely to have different meanings across contexts.

Starting hints:

| Context | Questions to Clarify |
|---|---|
| Booking | When does a request become a confirmed appointment? How do rescheduling and cancelling differ? |
| Billing | Does "Payment" mean an amount owed, a collection request, or a successfully collected amount? |
| Clinic Operations | Who confirms "Patient arrived", and is it different from "checked in"? |

After writing, ask someone who did not participate in drafting the glossary to read the entries and apply them to a hypothetical scenario. If that person cannot tell which term applies or interprets the outcome differently from the team, refine the definitions and examples.

## Conclusion

A glossary in DDD records the shared language of domain experts and the development team. Each entry should be tied to a Bounded Context, have a clear definition, and include examples showing usage in real scenarios. This approach helps surface ambiguous words, distinguish close concepts, and protect domain meaning in both the model and source code.

An organization can have multiple valid interpretations of the same word in different contexts. By specifying scope and how translations occur between interpretations, teams can collaborate while maintaining models suited to their own business responsibilities. Build the glossary together with experts, verify it with real scenarios, and update it whenever the domain language or model changes.
