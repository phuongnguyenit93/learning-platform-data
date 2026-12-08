# Managing a Business Concept with Multiple Model Representations

In an enterprise, the same person or thing can be viewed by multiple departments for different purposes. Sales cares about the buyer, transaction history, and loyalty membership. Accounting cares about the party responsible for payment, invoices, and receivables. Shipping cares about the recipient, phone number, and delivery address. Everyone may be talking about the same real-world customer, yet each department needs a different model to do its job.

Domain-Driven Design (DDD) addresses this situation by defining **bounded contexts**: boundaries within which a model and language have consistent meaning. Each bounded context can represent the same real-world concept in a way suited to its responsibilities, rules, and lifecycle. When contexts communicate, they need explicit contracts and translation mechanisms to preserve meaning.

This does not mean every team can arbitrarily duplicate data. Each model needs an owner, an authoritative data source for each kind of information, and defined synchronization mechanisms. The goal is to protect the semantics of each domain while managing the connections across models.

## After This Lesson

You will be able to:

- Explain why a real-world concept can have multiple valid models across different bounded contexts.
- Distinguish real-world concepts, domain models, and integration contracts.
- Identify the model owner and authoritative data source for each type of information.
- Design identifier, attribute, and event mappings across contexts.
- Choose appropriate integration patterns such as Anti-Corruption Layer, Published Language, or Shared Kernel.
- Recognize risks of global shared models, shared databases, and undisciplined data synchronization.

## 1. A Real-World Concept Does Not Require Just One Model

Consider the concept of "customer". In everyday conversation, people may use this word as if it refers to a single object. When bringing it into software, however, the question to ask is: who is the customer in this specific piece of work, what responsibilities do they have, and under what rules are they managed?

For example, a buyer may place an order on behalf of a company. In that case:

- Sales needs to know who is placing the order, login account, membership tier, and purchase history.
- Accounting needs to know the legal entity responsible for paying, invoicing details, tax ID, and credit limit.
- Shipping needs to know the recipient of a specific parcel, contact phone number, and delivery address at delivery time.

One giant `Customer` record could hold all the fields above, yet it does not resolve differences in meaning. It also causes changes in one department to ripple into others. DDD lets each bounded context build its own model:

| Bounded context | Models That May Be Used | Core Business Question |
| --- | --- | --- |
| Sales | `Customer`, `BuyerProfile`, `Membership` | Who is buying and what are their purchasing benefits? |
| Accounting | `BillingAccount`, `LegalEntity`, `Debtor` | Who is liable for payment and who should be invoiced? |
| Shipping | `Recipient`, `DeliveryAddress`, `DeliveryContact` | Who receives this parcel, where, and how to contact them? |
| Customer Support | `SupportContact`, `CustomerCase` | Who is requesting support and what issue needs resolution? |

These models may relate to the same individual or organization. However, they do not necessarily share the same attributes, identifiers, lifecycles, or rules. A buyer may choose a delivery address different from the invoice registration address; the person ordering may not be the paying legal entity; the recipient may change from shipment to shipment.

### Distinguishing Thing, Model, and Exchange Mechanism

The following three things are often confused:

- **Real-world concept:** the person, organization, product, order, or event observed and handled by the business.
- **Domain model:** how a bounded context represents the necessary aspects of that concept to execute business rules.
- **Integration contract:** the published data structure and meaning allowing another context to communicate with the current context.

For example, an individual may have a real-world legal name. Sales may store a display name and contact preferences in `CustomerProfile`; Accounting stores the invoice name in `LegalEntity`; Shipping stores the recipient name on each `Shipment`. The contract sending data from Sales to Accounting must specify which field is legal name and which is display name. You cannot simply send a `name` field and hope the receiver guesses its meaning.

## 2. Bounded Contexts Protect Model Meaning

A **bounded context** is the boundary within which a domain model and ubiquitous language are defined consistently. Inside the boundary, terms need clear enough meaning for domain experts, developers, and testers to share the same understanding.

If Sales uses `Customer` to refer to the buyer, all behavior in that context must follow this understanding. Accounting can use `BillingAccount` to refer to the account responsible for payment. Both models can link via an identifier or contract without being merged into a single shared class.

Bounded context boundaries are not synonymous with:

- A database table.
- A schema or a Java package.
- A group of UI screens.
- A microservice required to have its own process and server.

A bounded context can be deployed as a module in a modular monolith or as an independent service. The core requirement is model ownership and language consistency. Deployment approach should be chosen based on practical needs.

### Scoped Ubiquitous Language

In DDD, Ubiquitous Language is developed inside a bounded context. A term can mean something different in another context; that is not necessarily an error. Errors arise when teams do not know which meaning a term carries or when exchange contracts fail to make differences explicit.

For example, "active customer" in Sales might mean someone who bought within the past 12 months. In Accounting, "active account" might mean an account that is not suspended and can still incur transactions. The two definitions serve different rules. Forcing a single shared `active` flag causes sides to misread each other's state.

### One Bounded Context Can Contain Multiple Related Models

Having multiple models does not only happen across departments. Within the same bounded context, a concept may be represented by a write model, a read model, or a structure serving a specific use case. However, distinguish that from bounded context boundaries: different read models do not automatically create new bounded contexts. Context boundaries are tied to consistent language, responsibilities, and domain models.

## 3. Identifying Owners and Authoritative Data Sources

When multiple models represent related facets of the same concept, a critical question is: who has the authority to decide which information is true?

One system does not have to own all data about a customer. Ownership should be assigned per type of information or business decision:

| Information | Possible Owner | Reason |
| --- | --- | --- |
| Membership tier and reward points | Sales or Loyalty | Determined by customer loyalty policies. |
| Legal details on invoices | Accounting | Must comply with invoicing rules and payment obligations. |
| Delivery address for a specific shipment | Shipping or delivery order | May differ from profile address and must be preserved per shipment. |
| Login credentials | Identity / Access | Serves authentication and access control. |
| Support ticket history | Customer Support | Serves intake and issue resolution workflows. |

These are example divisions; actual owners depend on the organization and workflows. A bounded context can reference data from another context, provided it knows which source has authority to change that data.

### Authoritative Data Source Does Not Mean Only One Copy

A context can store a copy or projection of data owned by another context to support fast queries or independent operation. That copy may lag behind updates and must record its source, update timestamp, and how incoming events are processed.

For example, Sales can store a projection of legal name and payment account status to show staff. Accounting remains the authority to alter legal details. If Sales staff need to update the invoice name, the application must send a request to Accounting's workflow instead of silently updating the local copy.

### Avoiding a Global Customer Model

A `GlobalCustomer` shared by every module often starts with the intent to avoid duplication. Over time, it accumulates dozens of fields and statuses understood by only a few teams. Each team must wait for other teams to agree before changing anything, while a single field may carry different meanings in different places.

Share data only when meaning is truly shared and ownership is clear. If a cross-system identifier is needed, an appropriate reference code or identity service can be used; this does not force every context to share one domain model.

## 4. Linking Models via Identifiers and Mapping

Separate models still need to know how they relate to one another. Two issues must be solved: identifying objects and translating meaning.

### Internal Identifiers and Reference Identifiers

Each bounded context can issue its own identifiers according to its needs:

```text
Sales Customer ID:       C-1042
Billing Account ID:      BA-7781
Shipping Recipient ID:   R-5509
```

The IDs above may relate to the same person or organization, yet they are not the same identifier and do not necessarily have a one-to-one relationship. One Sales customer may have multiple billing accounts; one billing account may serve multiple buyers; one shipment may have a recipient different from the account holder.

When linking is needed, contracts can carry reference identifiers understood by the recipient. A mapping table or linking service can manage relationships between IDs if the business requires it. You must define who creates the link, when it takes effect, whether it can change, and how to handle merged or split records.

Avoid using email addresses or phone numbers as stable identifiers if the business allows them to change, be shared, or be reassigned. Identifiers should reflect the system's identity policies.

### Mapping Is Not Just Renaming Fields

Suppose Sales sends:

```json
{
  "customerId": "C-1042",
  "displayName": "Nguyen Van A",
  "contactEmail": "a@example.test"
}
```

Accounting might need a different contract:

```json
{
  "billingAccountId": "BA-7781",
  "legalName": "Cong ty ABC",
  "taxCode": "0312345678"
}
```

The two payloads cannot directly substitute for each other. `displayName` is not automatically `legalName`; `customerId` is not automatically `billingAccountId`. Sender and receiver need mapping rules based on agreed meaning, data sources, and identity relationships.

### Point-in-Time Data vs. Current Data

Some information must be stored as a snapshot at transaction time. For example, the shipping address of a confirmed order may need to be preserved even if the customer profile later updates its default address. If every order reads the current address from the customer profile, historical transactions can be altered unintentionally.

Therefore, when mapping models, determine which data is a reference to current information and which data is a historically meaningful snapshot. This is a business decision about lifecycle and responsibility, not merely storage optimization.

## 5. Choosing Appropriate Integration Styles Between Bounded Contexts

DDD provides several ways to organize relationships between contexts. Choices depend on control, degree of coupling, and teams' coordination capacity.

### Anti-Corruption Layer (ACL)

An **Anti-Corruption Layer** is a translation layer protecting a bounded context's model from unsuitable external models or contracts. The ACL receives data from another system, interprets its meaning, and translates it into internal concepts. When sending data outward, it can also translate internal models into contracts understood by the recipient.

For example, a payment partner returns `CAPTURED`, `AUTHORIZED`, and `VOIDED`. Sales might only need business concepts such as "funds collected", "payment authorized", and "authorization voided". An adapter/ACL translates status codes and handles structural differences without forcing every entity in Sales to depend on the partner's API.

ACL is especially useful when integrating legacy systems, external vendors, or an upstream whose model does not fit the internal domain. It should sit near the integration boundary with clear mapping tests. If translations scatter throughout the application, the team loses track of where meaning is governed.

### Published Language and Open Host Service

A bounded context can publish a **Published Language** through a stable contract. An **Open Host Service** is the interface or set of services a context exposes for multiple consumers to integrate with.

For example, Accounting publishes `BillingAccountStatusChanged` events with clear definitions of account status and schema versions. Sales can consume that event to update projections shown to staff. Contracts should describe meaning, identifiers, emission timing, and compatibility rules—not just list field names.

### Customer-Supplier and Conformist

In a **Customer-Supplier** relationship, upstream provides data or capabilities to downstream. Downstream is the consumer and can state its needs; both teams must align on priorities and how contracts evolve.

In a **Conformist** relationship, downstream accepts upstream's model or contract because it lacks sufficient control to request changes. In this case, downstream can use an ACL to shield its internal model from direct coupling.

### Shared Kernel

A **Shared Kernel** is a small part of a model or codebase jointly shared and jointly owned by two contexts/teams. It can reduce redefining truly common concepts, though it introduces coordination costs: changes require mutual review, testing, and coordinated releases.

Shared Kernel is not an excuse to throw every entity into a `common` library or build a global customer model. Share only small, stable parts with shared meaning; if two contexts have differing rules, keep models separate.

### Partnership or Separate Ways

In a **Partnership**, two teams depend mutually on each other and need frequent coordination to achieve shared goals. In **Separate Ways**, two business areas rarely need integration; staying independent can be cheaper and simpler than building a connection just to share unneeded data.

There is no single right relationship style for every context. A context map should reflect real relationships, ownership, and coordination costs between teams.

## 6. End-to-End Example: One Customer Across Sales, Accounting, and Shipping

Suppose an individual buys goods for Company ABC. They log in with a personal account, select the company as the paying party, and enter an office shipping address.

Each context has an appropriate model:

```mermaid
flowchart LR
    subgraph Sales[Sales Bounded Context]
        Buyer[Customer / BuyerProfile]
        Order[Order]
    end
    subgraph Billing[Accounting Bounded Context]
        Account[BillingAccount / LegalEntity]
        Invoice[Invoice]
    end
    subgraph Shipping[Shipping Bounded Context]
        Recipient[Recipient]
        Shipment[Shipment]
    end
    Buyer -->|Buyer info and account reference| Account
    Order -->|Invoice creation request| Invoice
    Order -->|Order delivery details| Shipment
    Shipment --> Recipient
```

The workflow might proceed as follows:

1. Sales identifies the person placing the order as `Customer C-1042` and creates an `Order`.
2. The customer selects Company ABC as the payer. Sales sends an invoicing request with the linked billing account reference.
3. Accounting loads `BillingAccount BA-7781`, verifying legal name, tax ID, and invoicing rules according to its own policies.
4. Sales generates delivery details for the order. Shipping receives the recipient and delivery address for that specific dispatch, then creates a `Shipment`.
5. When the default address on the customer profile changes later, snapshot info on already confirmed orders stays preserved under historical policy. New orders can use the new default address.

In this example, one individual is the buyer and contact, Company ABC is the party liable for payment, and another employee can be the recipient. If the system collapsed all three roles into one `Customer`, the model would fail to express real-world scenarios.

### Updating Information and Feedback Across Contexts

Suppose Accounting changes a billing account's status because legal documents expired. Accounting owns account rules and data, so it can emit an integration event:

```json
{
  "eventType": "BillingAccountStatusChanged",
  "eventId": "evt-9001",
  "billingAccountId": "BA-7781",
  "status": "SUSPENDED",
  "occurredAt": "2026-11-18T02:00:00Z"
}
```

Sales receives the event, maps the status to its own model, and updates the account projection. For example, Sales can display "billing account unavailable" and block new orders per agreed policy. Sales does not need to duplicate Accounting's entire model or decide when the account gets reactivated.

If an order is in flight when the account is suspended, the workflow needs an explicit business decision: should the order be blocked, flagged for manual review, or allowed to continue because payment obligation was already established? You cannot deduce the answer solely from a status name.

## 7. Illustrating Mapping in Source Code

Data types in each context should express its own language. The example below illustrates an adapter translating a contract from Accounting into the model used by Sales:

```java
// Contract received from the Accounting bounded context
public record BillingAccountStatusChanged(
    String billingAccountId,
    String status
) {}

// Internal status type of the Sales bounded context
public enum PaymentAccountAvailability {
    AVAILABLE,
    UNAVAILABLE,
    REVIEW_REQUIRED
}

public record SalesAccountReference(
    String billingAccountId,
    PaymentAccountAvailability availability
) {}

// Adapter/ACL translating semantics from external contract
public final class BillingEventTranslator {
    public SalesAccountReference translate(BillingAccountStatusChanged event) {
        PaymentAccountAvailability availability = switch (event.status()) {
            case "ACTIVE" -> PaymentAccountAvailability.AVAILABLE;
            case "SUSPENDED", "CLOSED" -> PaymentAccountAvailability.UNAVAILABLE;
            default -> PaymentAccountAvailability.REVIEW_REQUIRED;
        };

        return new SalesAccountReference(
            event.billingAccountId(),
            availability
        );
    }
}
```

This is a simplified example. In production systems, validated data types or schemas should be used for contracts; versioning, unrecognized values, duplicate events, and translation errors should be handled; and every mapping case should be tested. An `UNKNOWN` or review-required status is usually safer than silently treating an unknown value as valid.

Crucially, `PaymentAccountAvailability` expresses Sales's needs. If Accounting introduces a new status, the adapter decides how Sales interprets it; the Sales model does not have to change for every internal enum name in Accounting.

## 8. Synchronizing Data Without Losing Ownership

When multiple contexts store copies or projections of data, the system needs clear synchronization rules.

### Synchronizing via APIs or Commands

When asking a context to perform an action, send a command or call a business-meaningful API. For instance, Sales requests Accounting to verify a billing account. Accounting can accept, reject, or return a result requiring further action.

A command represents what should be done; it does not guarantee the action succeeded. Outcomes should be returned via response or event after the owning context finishes processing.

### Synchronizing via Integration Events

When a fact has occurred and other contexts need to know, integration events can update projections or trigger downstream steps. For example, `BillingAccountStatusChanged` indicates an account's status changed.

Consumers should process events idempotently (able to receive duplicates without producing wrong results), record processed event IDs when necessary, and account for event ordering. When data updates and message publication must stay consistent, the transactional outbox is a commonly used implementation technique.

### Accepting Data Latency

With asynchronous integration, consumer copies may not update immediately. UIs and workflows must know when data was last updated and how to act when info is not yet ready. If the business requires an immediate decision against authoritative data, call the owning context or design an appropriate confirmation workflow.

Do not rely on a potentially stale copy to make high-consequence decisions without assessing latency tolerance. Conversely, making synchronous calls to every context for every screen creates runtime coupling and cascading failures.

### Do Not Write Directly to Data Owned by Another Context

If Sales needs to change the legal invoice address, Sales should send a request to Accounting. Directly editing Accounting's table bypasses the rules, validations, and audit history that context is responsible for protecting.

A physical database can be shared in some architectures, yet logical ownership must stay clear. Other contexts should not depend on internal table structures or modify the owner's data themselves.

## 9. When to Share a Model, When to Keep Them Separate?

There is no need to create a separate model for every phrasing difference. Teams should decide based on meaning, rules, and ownership.

| Situation | Typically Appropriate Approach |
| --- | --- |
| Two contexts share the same concept, meaning, rules, and can coordinate changes | Consider a small Shared Kernel with clear joint ownership. |
| A context consumes data from an external system with a different model | Use Published Language or integration contract, paired with ACL if internal model needs protection. |
| Upstream controls contract; downstream must accept upstream's model | Conformist relationship; consider a translation layer to limit dependency spread. |
| Contexts have different responsibilities and rules despite talking about the same person/org | Keep separate models, linked via identifiers and contracts. |
| Two business areas rarely need to exchange info | Consider Separate Ways rather than creating unnecessary integration. |

Questions to help decide:

- Are parties talking about the same concept with the same rules?
- Who has authority to change data and who is accountable when data is wrong?
- If one side changes its model, does the other side need to change too?
- Is the shared portion small and stable?
- Is the coordination cost of maintaining a shared model lower than the mapping cost?
- Can exchange contracts stay stable even when internal models change?

If contexts have different languages and rules, keeping separate models usually makes boundaries clearer. Mapping cost is an intentional cost to protect model independence; weigh it against the coupling and coordination cost of sharing one model.

## 10. Common Mistakes

- **Creating a global `Customer` class:** every context has to carry fields and rules unrelated to its responsibilities.
- **Assuming the same person must have the same ID and structure:** contexts can have different identifiers and one-to-many relationships.
- **Renaming fields without changing meaning:** `displayName` is passed where `legalName` is expected, making data look valid while being wrong in business terms.
- **Equating a shared database with a shared model:** being able to access the same table does not mean contexts share ownership or language.
- **Letting consumers update producer data:** rules and audit history of the owning context are bypassed.
- **Building an oversized `common` library:** separate models get tightly bound to a shared set of data types changing across multiple teams.
- **Implicit mapping scattered in multiple places:** the same external status gets interpreted differently across services or modules.
- **Asynchronous sync without handling duplicates or out-of-order events:** projections and workflows can end up updated wrongly.
- **Using snapshots as current data:** historical transaction info gets overwritten when the source profile changes.
- **Splitting contexts solely because there are two teams or two tables:** model boundaries must be based on language, responsibilities, and business rules.

## 11. Practical Workflow

When discovering a concept with multiple representations, a team can proceed in this sequence:

1. **Collect real examples:** record how departments use terms, actions, states, and data.
2. **Determine semantics per location:** ask each group what the concept means, who uses it, and which rules apply.
3. **Define bounded contexts:** clarify boundaries, model owners, and ubiquitous language for each context.
4. **Identify authoritative data sources:** decide which context owns each type of information or business decision.
5. **Design relationships:** select appropriate reference IDs, snapshots, APIs, commands, or integration events.
6. **Design translations:** place mapping or ACL at integration boundaries; define handling for missing, invalid, and unknown data.
7. **Test contracts and rules:** verify mappings, ownership, duplicate events, latency, and key business scenarios.
8. **Document the context map and decisions:** help teams know dependencies, contracts, and accountable owners.
9. **Monitor as models evolve:** review consumers, contract versions, and historical data whenever a context updates its language.

## Conclusion

In DDD, a real-world concept can be represented by multiple models across different bounded contexts because each context has its own language, responsibilities, and rules. For models to collaborate accurately, teams must identify data owners, linking identifiers, exchange contracts, and where translation occurs. Keeping semantic boundaries clear allows each context to evolve in step with its business domain, while context maps and integration mechanisms maintain the necessary connections among them.
