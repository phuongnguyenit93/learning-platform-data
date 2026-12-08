# Updating Language and Source Code Together as Understanding Evolves

In a software development project, understanding of the business is rarely complete from the start. Through discussions with experts, observing real workflows, and handling edge cases, the development team may realize that a term currently in use is too broad, two seemingly similar concepts are actually different, or a rule was misunderstood. When that happens, the Ubiquitous Language and the model in source code need to be updated together.

In Domain-Driven Design (DDD), Ubiquitous Language is how domain experts and the development team express concepts, actions, states, and rules within a bounded context. This language appears in daily conversations, business examples, documentation, class names, methods, events, and tests. It is not a glossary drafted once and treated as finished.

When understanding changes, the team needs to confirm the new meaning with people who know the business, adjust the model, update source code and tests, and communicate changes to affected people and systems. Doing this in sync keeps the software reflecting how the business actually operates.

## After This Lesson

You will be able to:

- Recognize signs that the current ubiquitous language has become ambiguous or inaccurate.
- Distinguish renaming for clarity from actual changes in business rules.
- Organize discussions to confirm terms, definitions, examples, and exceptions with domain experts.
- Update the model, source code, tests, and documentation as one coordinated change.
- Manage terminology changes across bounded context boundaries and integration contracts.
- Perform step-by-step, verified refactoring while minimizing system disruption.

## 1. Why Must Ubiquitous Language Evolve with Understanding?

Early on, a team might call every purchase request an `Order`. After digging deeper, domain experts point out that the workflow has three distinct concepts:

- **Order Request:** the customer submits a proposal to purchase products.
- **Accepted Order:** the business agrees to process the request after checking initial conditions.
- **Confirmed Order:** required conditions are satisfied and the order moves to the next fulfillment step.

If the team keeps using a single `APPROVED` state for all three concepts, the code may run fine for some scenarios yet struggle to express new rules. Someone reading `approveOrder()` cannot tell whether that action merely accepts a request, confirms a sales commitment, or approves credit.

Conversely, if experts have agreed on a new meaning while source code keeps old names and behaviors, documentation and software will tell two different stories. New developers may misunderstand, tests may verify the wrong rules, and subsequent changes will continue building on an outdated model.

Therefore, Ubiquitous Language must be treated as part of an evolving model. When a concept is clarified, related expressions need reviewing: speech, examples, diagrams, documentation, source code, tests, and exchange contracts.

### Ubiquitous Language Is Not a Keyword List

A list of terms is only useful when each term is tied to concrete meaning and usage. For example, defining `Order = Purchase order` does not tell you:

- At what point is an order created?
- Who has authority to confirm or cancel?
- Can a paid order still be edited?
- Does "completed" mean payment completed, packing completed, or delivery completed?
- Can a single order be delivered in multiple shipments?

The team needs to agree on both word usage and the rules those words represent. In DDD, Ubiquitous Language is expressed through concrete examples and model behaviors, not just through glosses.

### Ubiquitous Language Is Scoped by Bounded Context

A word can mean different things in different bounded contexts. For example, `Customer` in Sales may represent a buyer and transaction history; in Accounting, `CustomerAccount` may represent the party responsible for payment; in Shipping, `Recipient` is the person receiving the parcel.

Do not force all contexts to use a single class or single definition just to appear uniform. What must be aligned is meaning within each boundary and how meaning translates when communicating across boundaries. A context map helps the team see where language is shared and where contracts and translation layers are needed.

## 2. Signs That Language and Model Need Updating

The following signs often surface in discussions, source code, or operations:

| Sign | Example | What Needs Clarifying |
| --- | --- | --- |
| One word has multiple meanings | "Close order" sometimes means stop accepting edits, sometimes means finished delivery. | Identify distinct states or actions. |
| Multiple words used interchangeably | "Approve", "confirm", "accept" appear together in docs and code. | Determine whether they are synonyms or distinct business steps. |
| Names in code do not reflect the business | `process()`, `handleStatus()`, or `updateFlag()` hide actual actions. | Name after business meaning and outcomes. |
| Rules continually live outside the model | A state is only valid when readers remember a note in a doc. | Move rules into appropriate behaviors, invariants, and tests. |
| Experts and developers interpret differently | Experts say "stock reserved", developers understand "stock issued". | Align definitions and examples before editing code. |
| Exceptions expose a missing concept | Multi-shipment orders cannot be represented by a single delivery state. | Add concepts or separate related lifecycles. |
| Integrations constantly need manual translation | Every time a message arrives from another system, the team asks what `status=2` means. | Clarify contracts and term mappings across contexts. |

Not every wording difference demands a major refactor. Sometimes picking one consistent name suffices. But if a new word signifies a new concept or rule, the team must update the model and corresponding behavior, not merely swap character strings.

## 3. Distinguishing Renaming from Changes in Business Meaning

This is an important step before editing source code. A wording change can fall into one of three cases:

### Case A: Renaming, Meaning Unchanged

The team currently uses `approve()`, yet experts and the team agree `confirm()` expresses it more accurately. Behavior, conditions, and outcomes remain unchanged. This is primarily a naming refactor.

Example:

```java
// Old name: does not clearly state the business meaning
order.approve();

// New name: clearly expresses the agreed action
order.confirm();
```

The team needs to find all usages of the old name, update code, tests, and documentation. If the old name is already a public API or message, a compatibility step is needed rather than changing immediately without notice.

### Case B: An Old Term Splits into Multiple Concepts

Initially, `OrderStatus.APPROVED` was used for both accepting an order and confirming an order. After clarifying the workflow, the team realizes these are two separate decisions with different conditions.

```java
// Old model: one state carries two meanings
enum OrderStatus {
    DRAFT,
    APPROVED,
    CANCELLED
}

// New model: clearly represents two business steps
enum OrderStatus {
    DRAFT,
    ACCEPTED,
    CONFIRMED,
    CANCELLED
}
```

This is a model change, not just a rename. The team needs to determine which old status maps to which new status for existing data, what transition rules are added, and how workflows depending on the old status must change.

### Case C: A Concept Is Merged or Removed

The team may discover `PendingReview` and `WaitingForApproval` are literally two names for the same state within the same bounded context. After confirmation, the team can agree on one term and migrate old data to the new representation.

Do not merge just because two names look similar. If two states have different owners, transition conditions, or consequences, merging them loses business information.

Before editing, answer three questions:

1. Did the business meaning change, or did only the phrasing change?
2. Which rules, states, permissions, or outcomes are affected?
3. Is the change contained within one bounded context, or does it also impact APIs, events, and other systems?

## 4. Process for Updating Language and Source Code Together

A practical loop can be organized as follows:

```mermaid
flowchart TD
    A[Detect unclear term or rule]
    B[Discuss with domain experts]
    C[Agree on definition, examples, and exceptions]
    D[Determine bounded context and impact scope]
    E[Update model and language]
    F[Update source code, tests, and docs]
    G[Verify with business scenarios]
    H[Communicate change to affected teams]
    A --> B --> C --> D --> E --> F --> G --> H
    G -->|Not yet right| B
    H -->|New understanding discovered| A
```

### Step 1: Record the Issue Using a Concrete Scenario

Avoid starting with a vague request like "rename status to be easier to understand". Record a scenario that exposes the ambiguity:

> Sales staff say an order is accepted after checking buyer details. The development team understands that state to mean the warehouse already reserved stock. When the warehouse runs out of stock, the two sides disagree on whether the order is considered confirmed.

A concrete scenario lets everyone see the consequences of the current interpretation. Also record success examples, failure examples, and edge cases to avoid solving only one isolated situation.

### Step 2: Clarify Meaning with Domain Experts

Discuss in business language; do not start from class structures or database column names. Useful questions include:

- Who performs this action and to achieve what outcome?
- What conditions must hold true before the action is performed?
- After the action, what has become a fact?
- In what cases is performing it disallowed?
- If a subsequent step fails, is the previous state restored?
- Are there real-world examples where this term does not apply?

Record both examples and counter-examples. If the two sides do not yet agree, note what remains uncertain and who can confirm it. Do not pick a definition simply because it is convenient for the current implementation.

### Step 3: Determine the Scope of the Term

Determine which bounded context the term belongs to, who owns the model, and which contexts depend on it. The same change might be an internal refactor in Sales yet a contract change for Accounting or Shipping.

For example, `OrderConfirmed` in Sales is not necessarily synonymous with `ShipmentReady` in Shipping. When sending information between two contexts, express each side's event and conditions rather than sharing one ambiguous status.

### Step 4: Update Definitions and the Model

Once agreed, update related representations:

- Terms and definitions in the glossary or ubiquitous language documentation.
- State diagrams, workflows, or domain models if relationships changed.
- Related entities, value objects, aggregates, domain services, or domain events.
- State transition rules and invariants to enforce.
- Business examples and acceptance criteria.

Not every change requires editing all items above. Update only affected parts, but review deliberately so old expressions are not overlooked.

### Step 5: Update Source Code to Match the New Language

Name classes, methods, variables, commands, and events according to the confirmed meaning. Prefer names describing business actions or facts over generic technical names.

For instance, if the business determines "accepting an order" and "confirming an order" are two separate steps, the model can express them as two behaviors:

```java
public final class Order {
    private OrderStatus status;

    public void accept() {
        if (status != OrderStatus.SUBMITTED) {
            throw new IllegalStateException("Only a submitted order can be accepted");
        }
        status = OrderStatus.ACCEPTED;
    }

    public void confirm() {
        if (status != OrderStatus.ACCEPTED) {
            throw new IllegalStateException("Only an accepted order can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

This is an illustrative example. In a real domain, confirmation conditions may depend on payment results, stock reservation, credit checks, or other policies. Those conditions must be verified with domain experts before being placed in the model.

### Step 6: Update Tests and Documentation Alongside the Change

Tests verify whether the new language truly reflects agreed rules. Test scenario names should use business terms:

```java
@Test
void acceptedOrderCanBeConfirmed() {
    Order order = anAcceptedOrder();

    order.confirm();

    assertEquals(OrderStatus.CONFIRMED, order.status());
}
```

At the same time, review:

- Unit tests for model behaviors and invariants.
- Acceptance tests for business examples and exception cases.
- Integration tests for affected APIs, messages, repositories, or adapters.
- Fixtures, sample data, and test scenario names.
- User guides, diagrams, and examples in code reviews.

A test named `shouldUpdateStatus()` conveys less meaning than `cannotConfirmOrderBeforeAcceptance()`. Clear test names help the team spot when language and behavior start drifting apart.

### Step 7: Re-verify with the Business and Communicate Changes

Present the new examples to domain experts for review. Check both normal flows and exceptions: rejected orders, cancelled orders, failed payments, insufficient stock, or duplicate requests.

Once outcomes are right, notify affected teams: developers, testers, operations, business analysts, and owners of related bounded contexts. If the change impacts integration contracts, agree on transition timing and compatibility measures.

## 5. End-to-End Example: Clarifying the Order Lifecycle

Suppose in the first version, the system has method `approveOrder()` and state `APPROVED`. The team thinks this method confirms an order after a customer submits a request.

In a session with domain experts, the team discovers the actual workflow is:

1. Customer submits an order request.
2. Staff checks details and accepts the request.
3. System checks selling terms, pricing, and related constraints.
4. When eligible, the business confirms the order.
5. Warehouse receives a stock reservation request and processes it under inventory workflows.

The team realizes `APPROVED` merges at least two concepts. The right approach is agreeing on definitions and states within the Sales bounded context, then identifying what belongs to Inventory. For example:

| Term | Meaning in Example | Responsible Party or Context |
| --- | --- | --- |
| `OrderSubmitted` | Customer has submitted a purchase request. | Sales |
| `OrderAccepted` | Request has passed initial acceptance. | Sales |
| `OrderConfirmed` | Business has confirmed the order per sales policy. | Sales |
| `StockReservationRequested` | A request has been made to reserve stock for the order. | Sales – Inventory Integration |
| `StockReserved` | Inventory has reserved the requested quantity. | Inventory |

These names are examples only. A business may use different terms or have a different sequence. What matters is that each term has a clear definition, owner, and point of emission.

After agreeing, the team updates:

- The `Order` model to distinguish acceptance and confirmation.
- Behaviors `accept()` and `confirm()` along with state transition conditions.
- Domain events reflecting facts that actually occurred.
- Integration contracts with Inventory to request reservations and receive results.
- Tests for not being able to confirm an unaccepted order, as well as cases where inventory cannot reserve enough stock.
- Shared team documentation and examples.

A key detail: `OrderConfirmed` and `StockReserved` are not two ways of saying the same thing. One event speaks about a sales decision, while the other speaks about an inventory processing outcome. Keeping the two meanings separate helps the team pinpoint responsibilities and handle failures in cross-system workflows accurately.

## 6. Synchronizing Language Across APIs, Domain Events, and External Systems

Ubiquitous Language primarily serves communication and modeling inside a bounded context. When data crosses boundaries, both sides need a clear integration contract. Do not assume the sender's internal class names will always suit the receiver.

### Distinguishing Command, Domain Event, and Integration Event

- **Command:** expresses a request to perform an action, usually using a verb, e.g., `ConfirmOrder` or `ReserveStock`.
- **Domain event:** expresses a fact that occurred inside a bounded context, usually past tense, e.g., `OrderConfirmed` or `StockReserved`.
- **Integration event:** a message published across boundaries for other contexts or systems to react to. It is an external contract and needs stable design.

An internal domain event can be mapped to an integration event with a name and structure suited to consumers. Mapping protects the internal model when the language or structure of integrating systems differs from the current domain.

### When External System Terms Differ from Internal Language

Suppose a payment partner sends status `CAPTURED`, while the Sales bounded context uses the concept "payment collected". An Adapter or Anti-Corruption Layer can translate the status from the external contract into the internal concept. The sales model does not need to carry the partner's exact names or structures everywhere.

When internal definitions change, the team must inspect mappings in the translation layer and exchange contracts. That prevents model changes from leaking unexpectedly and lets each side maintain language suited to its responsibilities.

### Contract Changes Need a Rollout Path

If a field name, enum value, or event structure is already used by consumers, renaming immediately can break integrations. A common rollout path is:

1. Agree on the new meaning and identify affected consumers.
2. Add the new field or contract version in a backward-compatible way if possible.
3. Have the producer emit the new format; consumers update to understand both old and new formats during transition.
4. Monitor usage of the old format and verify consumers have migrated.
5. Stop emitting the old format, then remove legacy support on an agreed schedule.

For events stored in history, do not rewrite the past arbitrarily. Distinguish historical data, current data, and actively published contracts. You can keep old schemas to read historical data, use upcasters to transform on read, or create new versions depending on system requirements.

## 7. Managing Changes in Source Code and Data

### Controlled Refactoring

For changes that are purely internal renames, IDE refactoring tools usually update symbols and references safely. Afterward, run relevant tests and search for leftover strings in documentation, configs, or sample data.

For meaning changes, do not rely solely on rename features. Update behaviors and states in small steps:

1. Add the new model or behavior and tests for the new rules.
2. Switch calling flows to the new model.
3. Migrate existing data if storage structures change.
4. Ensure read, write, and integration flows understand the same definition during transition.
5. Remove the old path once no consumers or data require support.

Do not keep two representations longer than necessary. If both `APPROVED` and `CONFIRMED` coexist, establish clear conversion rules so components do not interpret them differently.

### Be Careful with Names Stored in the Database

Renaming an enum in source code can affect data if the application stores enum names directly, such as the string `APPROVED`. Before changing, check actual storage:

- If stable codes like `A1` are stored, updating interpretation in the application layer may suffice.
- If enum names are stored, a migration or compatible reader is needed.
- If data is shared through tables, views, or reports, check those consumers.

For meaning changes, migrations must map based on business truth. If old data lacks enough information to distinguish two new states, do not guess. You may need an `UNKNOWN` state, a manual review step, or historical logs to determine the state accurately.

### Separate Business Changes from Technical Changes

A language update may entail changes to database tables, APIs, messages, or UI. Clearly describe which changes are:

- Wording changes that preserve existing behavior.
- Changes to business rules or lifecycles.
- Storage structure changes.
- Integration contract changes.

Separating change types helps keep reviews, testing, and deployment focused. A rename can be verified largely through compilation, regression tests, and reference searches; a lifecycle change requires testing states, permissions, transactions, and related workflows.

## 8. Practices That Keep Ubiquitous Language Alive

### Discuss Using Examples and Counter-Examples

Instead of only asking "What does this term mean?", describe concrete scenarios with experts. Examples uncover differences in conditions and outcomes that short definitions miss.

### Name After Domain Meaning

Names like `confirmOrder()`, `reserveStock()`, or `calculateRefund()` state business intent. Names like `process()`, `executeStep()`, or `setFlag()` push critical meaning into comments or external documents.

### Use the Same Terms in Conversation and Tests

When experts say "order confirmed", test scenarios and source code should likewise express `OrderConfirmed` or `confirm()`, if those are the agreed terms. Consistency helps detect early when the model and understanding begin diverging.

### Record Long-Lasting Decisions

A concise glossary can record the term, definition, bounded context, examples, and words not to use interchangeably. For decisions affecting multiple teams or integration contracts, record the rationale, options, and consequences in a decision log or short architecture document.

There is no need to turn every conversation into a lengthy document. Record decisions that help others understand why the model has its current shape and how to use terms accurately.

### Bring Domain Experts into the Feedback Loop

Experts do not only participate during requirements gathering. They need to see examples, acceptance tests, or demos to confirm the new model accurately expresses the business. When they cannot join frequently, the team must agree on who has confirmation authority and how to handle open questions.

### Regularly Review Wording in Code Reviews

Code reviews should check whether class, method, event, and test names reflect agreed terms. When a new name appears, reviewers can ask: has this term been confirmed by an expert, which bounded context does it belong to, and does it overlap in meaning with an existing concept?

## 9. Common Mistakes

- **Editing only the glossary:** documentation uses new words while source code still expresses the old model. Readers have to translate between two terminologies themselves.
- **Only renaming in the IDE:** names change without the team confirming meaning; a complex business concept is treated like a string-replacement task.
- **Forcing every bounded context to use the same word:** contexts with different responsibilities get their models mixed, losing boundaries and distinct semantics.
- **Using technical names instead of business language:** `status=3`, `processFlag`, or `handleEvent` fail to tell which business fact is being represented.
- **Changing integration contracts without coordinating with consumers:** message-receiving systems can fail even if the internal model is right.
- **Merging concepts solely because names are similar:** two states with different conditions or consequences are combined into one, losing information.
- **Keeping old and new terms indefinitely:** the team does not know which name is canonical; data and source code gradually accumulate multiple ways of expressing one meaning.
- **Guessing historical data:** migrations assign new states based on insufficient information, causing the system to record false business facts.

## 10. Checklist for a Language Change

Before completing a change, the team can review:

- [ ] The issue is described using a concrete business scenario.
- [ ] Terms and definitions have been confirmed by someone knowledgeable about the business.
- [ ] Renaming has been distinguished from changes in meaning, state, or rules.
- [ ] The bounded context owning the concept has been identified.
- [ ] Related model, behaviors, and invariants have been updated.
- [ ] Source code, variable names, commands, events, and internal APIs have been reviewed.
- [ ] Tests and business examples use the new language.
- [ ] Documentation and glossary have been updated where needed.
- [ ] Stored data and integration contracts have been evaluated.
- [ ] Consumers and related teams know the migration timeline if there is a breaking change.
- [ ] Results have been re-verified against real scenarios and domain experts.

## Conclusion

Ubiquitous Language in DDD evolves alongside the team's understanding of the business domain. When a term is clarified, the team needs to confirm its meaning and scope, update the model and source code, adjust tests and documentation, and check impacts on bounded contexts and integration contracts. This process turns new understanding into software that can express and enforce business rules accurately, while keeping experts and developers talking about the same reality using consistent concepts.
