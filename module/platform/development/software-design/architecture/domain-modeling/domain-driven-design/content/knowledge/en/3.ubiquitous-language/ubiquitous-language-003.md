# Distinguishing Synonyms, Polysemes, and Similarly Named Concepts

In Domain-Driven Design (DDD), Ubiquitous Language helps domain experts and the development team communicate about the same model using terms with clear meanings. However, language in an organization often evolves organically over many years. One concept may be called by multiple names, one word may carry multiple meanings, and two different concepts may have very similar names. If the team fails to recognize these situations, discussions easily lead to misunderstandings, and the model and source code may misrepresent the business.

Therefore, building a Ubiquitous Language is not just compiling a glossary. The team needs to investigate in what situations words are used, who uses them, which concept they refer to, what rules attach to that concept, and what scope makes the meaning valid. Together with domain experts, the team then decides which terms should be used in each bounded context, which terms are merely legacy names or aliases, and which concepts need to be clearly separated.

This lesson focuses on three common phenomena: **synonyms**, **polysemes**, and **concepts with similar names**. Properly distinguishing these three phenomena helps the team name the model accurately, reduce ambiguity in communication, and keep the language in source code aligned with the business.

## 1. Why Do We Need to Distinguish Terms?

A business term is not just a UI display label. It typically represents a concept, a responsibility, a state, or a rule. When names are unclear, the team can make wrong decisions even when everyone thinks they are talking about the same thing.

Consider the requirement: "Update customer account". This phrase could refer to changing login credentials, updating customer profile details, adjusting a credit limit, or modifying a receivable ledger account. If the team starts designing a `CustomerAccount` object without clarifying the meaning, the model may lump different responsibilities into one place.

Confusion over terminology often leads to the following issues:

- **Wrong model scope:** a concept is placed in the wrong bounded context or merged with another concept.
- **Wrong business rules:** the team applies conditions belonging to one meaning to another meaning.
- **Wrong identity and lifecycle:** two objects are treated as one even though they are created, modified, or terminated under different rules.
- **Hard-to-understand code:** class, method, and event names do not clearly indicate the behaviors they represent.
- **Error-prone integration:** two contexts exchange the same word, but each side interprets the payload according to a different model.
- **Inaccurate tests:** test examples and conditions reflect the author's interpretation rather than confirmed policy.

Ubiquitous Language reduces these risks by clarifying a term's meaning within a specific scope of use. The goal is not to force the entire organization to use one word for every situation, but to ensure people working within the same model understand terms the same way.

## 2. Synonyms: Multiple Ways to Refer to the Same Concept

**Synonyms** are words or phrases with the same or nearly the same meaning. In a business environment, a single concept may be called by several names due to departmental habits, system history, wording on forms, or regional differences.

For example, one team may say "purchaser", another says "buyer", while both refer to the exact same role in the same workflow. A legacy system might call an object "purchase slip", while current staff routinely call it "order". These names may be aliases for the same concept, but the team needs to verify before merging them.

### 2.1. When Are Two Words Truly Synonyms?

Do not conclude that two words are synonyms simply because they often appear in the same sentence or are used interchangeably in a few conversations. Check whether they refer to the exact same concept within the same bounded context.

Several questions help verify this:

1. Do both names refer to the same object or role in the same business scenario?
2. When replacing one name with the other in agreed rules, does the outcome change?
3. Do both names share the same identity, key attributes, lifecycle, and responsibilities?
4. Do users of both names expect the system to perform the exact same behavior?
5. Is the difference merely in naming habit, spelling, or history, or does it reflect a real business difference?

If the answers show that both names refer to the same concept and can be substituted within that scope without changing meaning, the team can choose one canonical name and record the others as aliases.

### 2.2. Choosing a Canonical Term

Within a bounded context, the team should choose one primary term to use consistently across discussions, documentation, models, and source code. The canonical term should:

- Be understood and accepted by domain experts.
- Accurately express the concept's responsibility and meaning.
- Fit how users actually talk about their work.
- Be distinguishable from neighboring concepts.
- Work naturally when naming related behaviors, states, and events.

Old names or alternative phrasings can still be documented in the terminology dictionary to support searching documents, reading legacy data, or communicating with external systems. However, the team should explicitly mark whether they are aliases, historical names, or terms used only in another context.

Example:

| Recorded Term | Decision in Sales Context | Reason |
| --- | --- | --- |
| Order | Canonical term | Agreed name for a customer's confirmed purchase commitment |
| Purchase Slip | Legacy alias, used only when reading old forms/legacy systems | In the current workflow, it refers to the same concept as Order |
| Purchase Requisition | Separate term if referring to an internal purchase request | Creator, approval flow, and lifecycle may differ from Order |

This table is an illustrative example. An organization may use the words above with different meanings; decisions must be based on how the business actually operates.

### 2.3. Beware of Near-Synonyms

Two words may be close in meaning yet not interchangeable in every case. For instance, "cancel order" and "return order" can both result in the customer not keeping purchased goods, but they typically refer to two different workflows:

- **Cancel order** usually happens before delivery obligations are completed; the order may not yet be prepared, may be in processing, or may be awaiting confirmation.
- **Return order** usually starts after goods have been shipped or received by the customer; it may entail inspecting item condition, restocking inventory, and issuing a refund.

If these two terms are treated as synonyms, the system might allow an action inappropriate for the current state or skip inspecting returned goods. When differences in conditions, responsibilities, or outcomes are discovered, the team should treat them as two separate concepts or behaviors.

A useful check is the **substitution test**: take a concrete business sentence and replace term A with term B. If the new sentence changes permissions, state, outcomes, or user expectations, the two words are not full synonyms in that context.

## 3. Polysemes: One Word Carrying Multiple Meanings

**Polysemes** are words or phrases with multiple meanings. The meanings may be related or have evolved through usage in different areas. Within an organization, a familiar word may be used by different departments to refer to different concepts.

For example, the word "account" might be used to talk about:

- A login account used to authenticate a user.
- A customer account used to manage relationships and transaction details.
- A receivable ledger account in accounting operations.

These meanings may relate to the same customer or the same user, but their purposes, data, ownership, and rules differ. A single `Account` class can easily become a dumping ground for unrelated responsibilities.

### 3.1. Polysemes Within One Context vs. Across Multiple Contexts

If a word has multiple meanings within the same bounded context, it is a sign that naming needs clarification or change. A model with clear language should not let the same term refer to two different concepts within the same scope, unless context always disambiguates it and sharing the name is truly intentional.

Across bounded contexts, the same word can legitimately carry different meanings. For instance, "customer" in the CRM context may be an individual or organization with whom the business maintains a relationship; in the billing context, "customer" may be the entity legally responsible for payment under a contract; in the shipping context, the recipient may be someone else entirely.

DDD does not require contexts to force these models into a single global definition. Each bounded context has its own model and language. What matters is that the team recognizes the difference and defines how to translate when information crosses context boundaries.

### 3.2. Distinguishing Polysemy from Multiple Attributes of the Same Concept

Sometimes a word appears to have multiple meanings when it actually describes different facets of the same concept. For example, "customer address" might refer to a contact address, a billing address, or a shipping address. Determine whether these are distinct address roles or simply one address reused across situations.

If each address type has its own validation rules, usage timing, edit permissions, or change history, the team should name them explicitly like `BillingAddress` and `ShippingAddress` in the appropriate model. If they are literally the same address displayed under two UI labels, there is no need to create two concepts just because there are two labels.

### 3.3. Do Not Confuse Polysemes with Homonyms

In linguistics, homonyms are words with the same pronunciation or spelling whose meanings are unrelated. In modeling work, whether the phenomenon is called polysemy or homonymy, the practical problem remains that one label can cause listeners to think of different concepts.

The team does not need to debate linguistic classification in every case. What needs to be done is documenting each meaning, its scope of use, and clearer terms if sharing a single word causes confusion within a bounded context.

## 4. Concepts with Similar Names

Another case occurs when two different concepts share similar names. They may share a root word, follow a similar naming pattern, or differ only by a modifier. Because the names look alike, the team easily merges them into one object or confuses their behaviors.

Examples in purchasing and warehouse operations:

- **Purchase Order:** a commitment or request to buy sent to a supplier.
- **Goods Receipt:** a record that physical goods have actually been received at the warehouse.
- **Put-away / Stock-in Note:** a document or operation recording goods placed into a storage location/warehouse per internal procedures.

The three concepts relate to the same workflow yet are not necessarily one thing. A purchase order may be created before goods arrive; a goods receipt is created when physical goods arrive; a stock-in note may record placing goods into storage bins. One purchase order may be received across multiple deliveries, and one delivery may require multiple inspection or put-away steps.

### 4.1. Comparing by Responsibility and Lifecycle

When two names look similar, compare characteristics that matter to the model:

| Criterion | Questions to Clarify |
| --- | --- |
| Purpose | Which business need does this concept address? |
| Creator | Who or which process creates it? |
| Timing | At what stage of the workflow does it appear? |
| Identity | Does it have its own identifier and get tracked independently? |
| Lifecycle | What states does it have and when does it end? |
| Rules | What are the conditions to create, edit, confirm, or cancel it? |
| Ownership | Which department or bounded context owns it? |
| Relationships | Which concepts does it link to, and in a one-to-one, one-to-many, or many-to-many relationship? |
| Outcome | What events, obligations, or changes does it produce? |

If these criteria differ significantly, similar names are no reason to merge two concepts. Conversely, if differences lie only in phrasing or displayed data fields, the team may be looking at the same concept from two angles.

### 4.2. Similar Names Do Not Imply an Inheritance Relationship

In object-oriented design, teams sometimes see two names sharing a root word and immediately create an inheritance hierarchy. For instance, `PurchaseOrder` and `SalesOrder` both end with `Order`, but that does not prove they are two subtypes of a shared business class.

Purchase orders and sales orders may have different creators, responsible parties, states, confirmation conditions, and pricing rules. Sharing a parent class is only justified when there is a meaningful business abstraction and genuinely shared invariants. Lexical similarity does not automatically create a modeling relationship.

## 5. Distinguishing the Three Phenomena in Practice

The following table helps guide the team on how to handle confusing terms when discovered.

| Phenomenon | Signs | Key Question | Common Handling |
| --- | --- | --- | --- |
| Synonyms | Multiple names refer to one concept within a context | Can the names be substituted without changing meaning and rules? | Pick one canonical term; record other names as aliases or legacy names |
| Polysemes | One name is used for multiple meanings | Which concept and in which context is each usage referring to? | Clarify meaning by context; use more specific names if ambiguous within the same context |
| Similarly named concepts | Similar names that may refer to different objects | Do their purpose, identity, lifecycle, and rules differ? | Define separately; choose names that clarify differences and relationships |

It is not always possible to classify immediately from a single sentence. The team needs to examine the scenario, speaker, and action being described. If evidence is insufficient, record the unanswered question instead of guessing.

## 6. Process for Clarifying Terms

The following process can be used in business interviews, EventStorming, Domain Storytelling, Example Mapping, or modeling sessions.

### Step 1: Capture Words Verbatim

Record the exact words participants use, including terms in conversations, forms, reports, APIs, or current systems. Note who uses the word, which department they belong to, in what situation, and what action they are describing.

Do not rush to standardize words the moment you hear them. Changing a word too early may inadvertently erase a distinction that business practitioners are trying to express.

### Step 2: Place the Word in a Concrete Scenario

Ask the speaker to walk through a real case: who performs it, which object is affected, what state it was in beforehand, what action takes place, and what the result is. The same word can take on a different meaning when appearing in a different workflow.

For example, when hearing "create account", ask whether that means creating login credentials for a user, opening a receivable account for a customer, or creating a customer profile in CRM. Concrete scenarios help the team see the real concept behind the words.

### Step 3: Compare Terms

If there are multiple words, compare whether they refer to the same object, role, or behavior. Use the substitution test and compare rules, states, permissions, and lifecycles.

If one word is used with multiple meanings, list each meaning along with its context and examples. If multiple concepts have similar names, compare their purpose, creator, identity, and outcomes.

### Step 4: Determine Context Boundaries

Ask whether the difference reflects two different business models. A word can legitimately carry two meanings across two bounded contexts. In that case, keep each context's definition clear and define how they communicate.

If two meanings appear inside the same context and cause confusion, the team should choose clearer terms for each concept. Do not expect readers to guess from surrounding UI screens or variable names.

### Step 5: Agree on Canonical Terms and Aliases

Domain experts confirm the meaning and appropriate phrasing. The development team checks whether the name works well in the model, source code, APIs, and tests. Explicitly document the canonical term, accepted aliases, legacy names to recognize, and easily confused terms to avoid.

If experts do not yet agree, record the different interpretations and identify who has the authority to decide. Do not turn one individual's phrasing into a shared convention without confirmation.

### Step 6: Validate with Examples and Counter-Examples

Put the chosen term into several business sentences and concrete scenarios. Ask users whether the phrasing matches reality. Check normal cases, exceptions, and cases where two concepts are easily confused.

For example, if the team defines "cancel order" and "return order" as two separate behaviors, test an undelivered order, a delivered order, and a partially delivered order. If the model cannot express different outcomes, the definition or boundary still needs review.

### Step 7: Put Terms into the Model and Source Code

Use the canonical term in corresponding entity, value object, aggregate, method, event, and test names. If a context receives data from another context under a different name, translate it at the integration boundary and document the mapping.

For example, the sales context might emit `OrderCancelled`, while the warehouse context needs to handle a request to stop picking. The warehouse context does not have to change its entire internal model just to match the sales context's names; it needs to understand the event contract and translate it into its own language.

### Step 8: Maintain and Update the Dictionary

When workflows, policies, or systems change, terms may change too. The team needs to update definitions, aliases, examples, and cross-context mappings. Legacy names may still be needed to read historical data or support system transitions, but their usage status must be clearly marked.

## 7. Recording Terms in the Ubiquitous Language Dictionary

A useful glossary does not just have two columns for "word" and "definition". It needs to provide enough context so readers know how to use the word and distinguish it from related concepts.

An entry can include the following fields:

| Field | Meaning |
| --- | --- |
| Canonical term | Agreed name used within the bounded context |
| Definition | Concise business meaning, sufficient to distinguish from other concepts |
| Bounded context | Scope where this definition applies |
| Examples | One or more scenarios where the term is used properly |
| Counter-examples | Cases easily confused that do not belong to this concept |
| Aliases | Other names referring to the same concept, if any |
| Easily confused terms | Related concepts that must be distinguished |
| Related rules | Key conditions, states, or behaviors |
| Confirmed by | Person or role responsible for confirming meaning |
| Term status | Active, legacy, integration-only, or pending verification |

Example entry:

| Field | Illustrative Value |
| --- | --- |
| Canonical term | Order |
| Definition | Purchase commitment recorded in the sales workflow |
| Bounded context | Sales |
| Examples | Customer submits a purchase request and the system records an order |
| Counter-examples | Warehouse picking request after a sales order is confirmed |
| Aliases | Purchase slip (legacy name in some forms) |
| Easily confused terms | Purchase requisition, picking slip, delivery note |
| Related rules | Can only be cancelled when satisfying policy based on order state |
| Confirmed by | Sales domain expert |
| Term status | Active |

This illustrative definition does not apply to every business. Each team needs to build its dictionary based on its own domain and bounded contexts.

## 8. Expressing Distinctions in Design and Source Code

Ubiquitous Language should be reflected in source code so that conversation and software express the same model. Naming does not replace good design, but clear names help readers understand intent and expose where the model is still ambiguous.

### 8.1. Use Specific Names When a Word Has Multiple Meanings

Suppose the system has both login accounts and receivable accounts. The name `Account` standing alone does not tell which domain it belongs to.

```java
public class UserLoginAccount {
    // Authentication details and user access status.
}

public class CustomerReceivableAccount {
    // Credit limit, balance, and customer receivable obligations.
}
```

Specific names help readers recognize that two concepts carry different responsibilities. Within a codebase, the team can use packages or bounded contexts to clarify scope and avoid repeating overly long names everywhere.

### 8.2. Name Behaviors After Business Outcomes

Method names should express actions and meanings recognized by business users. If cancelling an order and returning items are two separate workflows, do not lump both into an ambiguous method like `closeOrder()`.

```java
public class Order {
    public void cancel(CancellationReason reason) {
        // Check cancellation policy according to order status.
    }
}

public class ReturnRequest {
    public void acceptReturnedItems() {
        // Confirm returned goods according to the receiving workflow.
    }
}
```

The code snippet only illustrates naming. Actual rules, permissions, and coordination between aggregates must be determined together with domain experts.

### 8.3. Keep Each Context's Own Language

Suppose the sales context uses the concept `Order`, while the warehouse context manages `PickingTask`. An event from sales can be translated into a request to create or stop a picking task. This mapping needs to happen explicitly at the integration boundary.

```text
Sales context                         Warehouse context
--------------                         -----------------
OrderCancelled  --------------------->  StopPickingRequest
OrderConfirmed  --------------------->  CreatePickingTask
```

The warehouse context may store a reference to the sales order ID for traceability, yet the warehouse model still describes picking work using warehouse concepts. This approach keeps each context's language aligned with its responsibilities.

If the receiving context must translate many terms or structures from the sending context, the team can place an Anti-Corruption Layer at the boundary to protect the internal model from external representations. This layer translates meaning according to the integration contract; it is not a place to hide an unclarified business definition.

## 9. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Immediately merging two similar-sounding words as synonyms | Different rules may get combined | Check substitutability, lifecycle, and responsibilities |
| Assuming each concept has only one name enterprise-wide | Ignores valid differences between bounded contexts | Define terms per context and establish mappings when integrating |
| Using the same word for multiple concepts in one context | Readers do not know which behavior is being discussed | Choose more specific names and clearly define each concept |
| Inferring inheritance relationships from names | Technical model fails to reflect business relationships | Check shared invariants, responsibilities, and behaviors before creating hierarchies |
| Recording definitions without examples | Readers interpret the definition in different ways | Add examples, counter-examples, and edge cases |
| Choosing a term just because it already exists in the database | Legacy technical names dictate the current model | Cross-check against business language and map old names when needed |
| Failing to record aliases and historical terms | Hard to search documents, reports, or legacy data | Clearly document aliases, origins, and usage status |
| Updating names in code without updating communication and docs | Parties continue using inconsistent terminology | Synchronize dictionary, documentation, code, and tests |

One sign that terminology is not yet clear is when meetings constantly require asking "which kind do you mean?" or everyone uses a different name for the same operation. The team should view this as an opportunity to improve the model, rather than just asking people to memorize a new phrasing.

## 10. Practical Principles

When working with synonyms, polysemes, and similarly named concepts, the team should maintain the following principles:

- **Always ask about the usage scenario.** Words only have clear meaning when tied to a speaker, action, object, and workflow.
- **Distinguish names from concepts.** Two different names may refer to one concept; two similar names may refer to two different concepts.
- **Verify through rules and lifecycles.** Identity, permissions, states, and business outcomes provide better evidence than word similarity.
- **Standardize within a bounded context.** A term needs consistent meaning in its context; another context may have its own model and phrasing.
- **Retain useful aliases.** Old names and alternative phrasings may be needed for communication, search, or integration, but must be clearly marked.
- **Use examples and counter-examples.** They help experts and developers verify that everyone understands the same concept.
- **Let domain experts confirm meaning.** The development team can spot ambiguity and propose phrasing, but business meaning must be confirmed by the appropriate people.
- **Put decisions into source code.** Class, method, event, and test names should reflect agreed terms.
- **Update when the model changes.** The ubiquitous language dictionary is a living document that needs updating alongside the business and software.

Properly distinguishing synonyms, polysemes, and similarly named concepts helps the team build a more accurate model. One word may have several aliases, one name may be used with different meanings across contexts, and similar names may represent separate lifecycles. When the team checks meaning via scenarios, rules, and context boundaries, ubiquitous language becomes a tool to clarify the model and help software faithfully reflect the business.

## 11. Self-Check Questions

1. Why are two words frequently used in the same conversation not necessarily synonyms in the business model?
2. State the questions used to verify whether two names refer to the same concept within a bounded context.
3. Why do "cancel order" and "return order" usually need to be modeled as separate behaviors?
4. What meanings can the word "account" carry in an enterprise system? What naming approach helps reduce ambiguity?
5. Why can the same term legitimately have different definitions between two bounded contexts?
6. When two concepts have similar names, what characteristics should the team compare before deciding to merge or separate them?
7. Why is the shared root word in `PurchaseOrder` and `SalesOrder` insufficient to conclude they should inherit from the same class?
8. What information should an entry in the ubiquitous language dictionary contain besides the name and definition?
9. How does an Anti-Corruption Layer support language translation between contexts?
10. Pick a term currently used across multiple departments, list its meanings or phrasings, and propose how to standardize it in each bounded context.
