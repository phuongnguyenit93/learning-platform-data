# Designing One Shared Model for Every Context

In Domain-Driven Design (DDD), one of the common design mistakes is trying to create a single domain model and use it across every department, every workflow, and every bounded context. The initial intent often seems reasonable: if the whole enterprise talks about Customer, Order, Product, or Account, why not define one Customer class, one Order class, and one shared schema for all systems to use?

The problem is that the same word in a business does not necessarily carry the same meaning, responsibilities, and lifecycle across every context. Sales cares about prospective buyers, commercial relationships, and purchasing terms. Support cares about contact identity, interaction history, and support eligibility. Billing cares about the party responsible for payment, payment methods, and risk. Those perspectives may refer to the same person or organization, yet they serve different business rules.

DDD encourages a clear model inside each bounded context. Each context has its own ubiquitous language, responsibilities, and consistency boundary. Contexts collaborate through purposefully designed contracts and integration mechanisms. The goal is to keep the model close enough to the context's business while controlling translation and information exchange between contexts.

## 1. Why Does a Global Model Sound Attractive?

A shared model is often proposed to solve practical problems:

- Avoiding duplicate definitions of Customer, Product, or Address.
- Sharing a single database schema and API.
- Reducing the number of DTOs and mappings.
- Keeping data uniform across systems.
- Allowing a change to be deployed once and used everywhere.
- Creating the impression that the entire enterprise has a single source of truth for every concept.

These goals have value, yet the "one model for all" solution often conflates two distinct issues: sharing data and sharing business meaning. Two contexts may need to exchange the same identifier or certain attributes without needing to share an object model or be governed by the same rules.

For example, both Sales and Customer Support need to know the customer's name and customer ID. That does not mean Sales must carry ticket status, support priority level, or SLA policy inside its domain model. Likewise, Support does not need to understand all the scoring, pipeline, or discount terms Sales uses to manage sales opportunities.

## 2. The Same Term Does Not Guarantee the Same Concept

Ubiquitous Language is the shared language between domain experts and the development team within a single model. It does not mean every department must force every usage of a word into one global definition.

One word can have multiple valid meanings:

| Term | Sales | Customer Support | Billing |
|---|---|---|---|
| Customer | Buyer or organization in a commercial relationship | Contact needing assistance | Party responsible for payment |
| Account | Customer profile / sales opportunity | Access profile or support profile | Receivable account or billing account |
| Order | Purchase request and commercial status | Referenced subject when handling complaints | Basis for charging and reconciliation |
| Product | Item offered for sale | Product the customer uses and needs help with | Item code used for invoicing |
| Address | Delivery address or sales contact address | Verified contact address | Regulatory billing address |

These definitions do not necessarily conflict. They describe different aspects of the same business world. When forced into a single shared class, that class easily becomes a bag of fields and states that not every context understands or is authorized to change.

## 3. Bounded Contexts Allow Models to Have Clear Boundaries

A Bounded Context is the boundary within which a domain model and its language have consistent meaning. Inside the context, a term should have a clear definition and rules must work together coherently.

For example:

~~~mermaid
flowchart LR
    subgraph Sales["Sales Context"]
        SC[Sales Customer]
        SO[Sales Order]
        OP[Opportunity]
    end
    subgraph Support["Support Context"]
        UC[Support Contact]
        TK[Support Ticket]
        SLA[SLA Policy]
    end
    subgraph Billing["Billing Context"]
        BP[Billing Party]
        INV[Invoice]
        PAY[Payment]
    end
    Sales -->|Customer reference / sales facts| Support
    Sales -->|Order submitted contract| Billing
~~~

Each context can define its own Customer or Order type, because each type serves a different model. When data needs to be exchanged, a context sends a contract with clear meaning rather than sharing entire domain objects.

This does not mean creating one microservice per bounded context. A bounded context is a model and language boundary. It can be deployed within a module, a modular monolith application, or a group of services depending on operational needs.

## 4. A Shared Model Turns Into a Place of Compromise

When one class must serve multiple contexts, it typically accumulates attributes and states:

~~~java
public class Customer {
    private UUID id;
    private String name;
    private String email;

    // Sales
    private String leadSource;
    private String salesOwner;
    private String customerTier;

    // Support
    private boolean supportEnabled;
    private String supportSegment;
    private Integer priorityLevel;

    // Billing
    private String taxNumber;
    private String billingStatus;
    private String creditTerm;

    // Identity / access
    private String loginName;
    private boolean locked;
}
~~~

This class looks convenient, yet cannot answer:

- Which context owns each attribute?
- Who has the right to change a field?
- Which fields are required in each workflow?
- Which state is valid for Sales but meaningless for Billing?
- Does a Support change force Sales to update dependencies?
- Do two contexts share the same definition of an active customer?

When these questions lack clear answers, the shared model becomes a container of compromises. It ends up with many nullable fields, behavior-controlling booleans, enums with values understood by only some contexts, and caller-dependent validation.

## 5. Example: Customer Across Multiple Bounded Contexts

Suppose a business has three needs:

**Sales** manages leads, commercial accounts, segments, owners, and sales terms.

**Support** manages contacts, contact channels, identity verification, tickets, and support priority levels.

**Billing** manages parties responsible for payment, invoice details, tax IDs, credit limits, and receivable status.

Instead of one global Customer class, each context has its own model:

~~~java
// Sales context
public record SalesCustomer(
        SalesCustomerId id,
        String displayName,
        SalesSegment segment,
        SalesOwnerId owner,
        SalesRelationshipStatus relationshipStatus
) {}

// Support context
public record SupportContact(
        SupportContactId id,
        ExternalCustomerRef customerRef,
        String preferredName,
        VerifiedContactChannel contactChannel,
        SupportEligibility eligibility
) {}

// Billing context
public record BillingParty(
        BillingPartyId id,
        LegalName legalName,
        TaxIdentifier taxIdentifier,
        BillingAddress billingAddress,
        CreditStatus creditStatus
) {}
~~~

These models can link via a reference identifier or an integration contract. They do not need the same fields, the same lifecycle, or the same validation.

One real-world person or organization may correspond to one SalesCustomer, multiple SupportContacts, and one BillingParty. That relationship should be expressed according to business rules and an identity strategy, rather than assuming it is always one-to-one.

## 6. Not All Duplicate Data Is a Mistake

In traditional database design, duplicate data is usually treated as something to avoid. In DDD, distinguish between:

- Data replicated without clear synchronization rules.
- Data intentionally copied so a context owns its own model.
- Data snapshots needed to preserve the meaning of a historical transaction.

For example, when an Order is confirmed, the system may store a snapshot of product name, unit price, and delivery address at placement time. If the catalog changes later, the historical invoice still needs to reflect the conditions at transaction time.

This snapshot is not pointless duplication. It protects the historical meaning of the Order. However, it must be clear which data is a snapshot, which is a reference to the current source, and which needs synchronization.

## 7. Distinguishing Shared Model from Shared Contract

Two contexts needing to integrate does not mean they must import the same domain classes.

A **Shared domain model** typically forces the consumer to depend on the provider's internal structure and concepts.

A **Shared contract** defines the information exchanged and its meaning. The contract may be an API request/response, event schema, message, or file exchange.

For example, Billing only needs information about a confirmed order:

~~~java
public record OrderSubmittedV1(
        UUID eventId,
        UUID orderId,
        String customerReference,
        BigDecimal totalAmount,
        String currency,
        Instant submittedAt
) {}
~~~

Billing can translate this contract into its own model:

~~~java
public final class InvoiceDraft {
    private final InvoiceId id;
    private final BillingPartyId billTo;
    private final Money amountDue;
    private InvoiceStatus status;

    // constructor and behavior belonging to the Billing context
}
~~~

The contract describes meaningful data at the boundary. InvoiceDraft is Billing's own domain model. The consumer does not need to know which tables store the Order aggregate, how many OrderLine objects exist, or what internal method names are used.

## 8. Context Map Helps Describe Relationships Between Models

A Context Map illustrates how bounded contexts relate and integrate. It helps answer which context supplies information, which consumes it, what contract both sides coordinate through, and whether a translation layer is needed.

A simple diagram:

~~~mermaid
flowchart LR
    S[Sales Context] -->|OrderSubmitted event| B[Billing Context]
    S -->|Customer reference| C[Support Context]
    B -->|InvoiceIssued event| S
    C -->|Support case outcome| S
~~~

This diagram does not specify every technical detail, yet helps the team discuss:

- Who is upstream and who is downstream?
- Does the consumer depend on the provider's internal model?
- Does the contract have versioning and compatibility rules?
- Is an Anti-Corruption Layer needed to translate concepts?
- Is there any part of the model both sides genuinely need to co-develop?

The Context Map should be maintained alongside the actual architecture. An outdated diagram or one reflecting only an intended organization chart can mislead readers about ownership.

## 9. Anti-Corruption Layer Protects the Consumer's Model

An Anti-Corruption Layer (ACL) is a translation layer that helps a context convert an external contract or model into concepts fitting its internal model. It prevents upstream jargon, structures, and rules from leaking into the downstream domain model.

For example, an external CRM system emits:

~~~json
{
  "partyCode": "P-1007",
  "lifeCycle": "A",
  "segmentCode": "ENT",
  "primaryContact": {
    "fullName": "Nguyen Van A",
    "mobile": "0900000000"
  }
}
~~~

The Support context may not use segment or lifecycle concepts in the CRM's sense. The ACL maps the data to its own model:

~~~java
public final class CrmContactTranslator {
    public SupportContact translate(CrmPartyDto source) {
        return SupportContact.imported(
                new ExternalCustomerRef(source.partyCode()),
                source.primaryContact().fullName(),
                VerifiedContactChannel.unverifiedMobile(
                        source.primaryContact().mobile()
                )
        );
    }
}
~~~

The example above is illustrative; in a real system, contact verification, handling unrecognized states, and mapping errors must be defined according to Support's policies.

An ACL does more than rename fields. It translates meaning and can reject or quarantine data that cannot be validly represented in the internal model.

## 10. When Should You Use a Shared Kernel?

DDD includes the Shared Kernel pattern allowing two contexts to share an agreed-upon portion of a model or code developed jointly. This pattern is not advice to build one enterprise-wide shared domain library.

A Shared Kernel is only appropriate when:

- The shared part is small and has stable meaning.
- Both teams have clear decision authority and a coordinated change process.
- Every change is understood and approved by both sides.
- The shared part does not drag in dependencies on a single context's internal model.
- Coordination benefits outweigh synchronization costs.

For example, two contexts may agree on an identifier format or a small technical value library. However, sharing an entire Customer aggregate, Order lifecycle, or Pricing policy usually creates heavy coupling.

A Shared Kernel must be treated as a joint commitment. If one team changes code and the other is unexpectedly impacted, the shared part is turning into an unmanaged dependency.

## 11. A Shared Database Does Not Mean a Shared Domain Model

Two bounded contexts might temporarily share one physical database for operational reasons, yet that does not mean they should edit the same tables or import the same entities.

For example, a modular monolith may share PostgreSQL while separating schemas or module ownership:

~~~text
Database
 ├── sales schema
 │    ├── sales_customer
 │    └── sales_order
 ├── support schema
 │    ├── support_contact
 │    └── support_ticket
 └── billing schema
      ├── billing_party
      ├── invoice
      └── payment
~~~

What matters is write authority and business responsibility. One context should not directly update another context's internal tables merely because it can connect to the database. To exchange data, use application interfaces, events, purposefully published views, or a managed data contract.

A shared database can create coupling at the schema and deployment levels. Bounded contexts still need clear ownership to avoid letting the shared database erase model boundaries.

## 12. Shared DTOs Are Not Always a Problem

Do not take an extreme stance that every shared class is wrong. A pure DTO at a technical boundary can be shared if it is genuinely a stable contract and contains no behavior/domain policies.

However, distinguish between:

- Domain entities/value objects with identity, invariants, and behavior.
- API DTOs used to receive or return data.
- Integration events used to announce events that occurred.
- Persistence records used for storage.
- Read models used to serve queries.

These have different purposes and lifecycles. Using one class for all purposes causes changes in one layer to bleed into another.

For example, an API response may need UI-specific fields that the domain does not need. A domain value object may enforce invariants while a JSON DTO only needs to represent data. Separating them allows each layer to evolve according to its own needs.

## 13. Shared Models Increase Coupling Over Time

Suppose Billing wants to add a disputed receivable status. If Billing uses a global Customer model, the change may lead to:

1. Adding a field or enum value to the shared Customer.
2. Updating the shared package and version.
3. Rebuilding consumers.
4. Fixing mappings or validations in Sales and Support.
5. Investigating places that might misinterpret the new status.
6. Deploying in a compatible order.

A local change becomes a multi-context change. The cost is not only lines of code; it is investigation, coordination, testing, and release.

If Billing owns its own BillingParty, the disputed status can be added to Billing's model without forcing Sales or Support to change. Only when that information needs to be exchanged does Billing publish an appropriate contract.

## 14. Shared Models Often Lead to Bloated Enums and Nullable Fields

When multiple contexts share one model, context-specific states are often crammed into the same enum:

~~~java
public enum CustomerStatus {
    LEAD,
    PROSPECT,
    ACTIVE,
    DORMANT,
    SUPPORT_BLOCKED,
    PAYMENT_OVERDUE,
    UNDER_REVIEW,
    DELETED
}
~~~

Not every state has the same owner or meaning. Sales may interpret ACTIVE as an ongoing commercial relationship. Support may need to know whether the contact is still eligible for support. Billing may need to distinguish overdue accounts.

A global enum forces every context to know about states it does not own. Similarly, a class with many nullable fields makes validation depend on the calling context:

~~~java
if (customer.getTaxNumber() != null
        && customer.getSupportEnabled() != null
        && customer.getSalesOwner() != null) {
    // Unclear which context considers this a valid Customer.
}
~~~

Separate models allow each context to express its valid states with appropriate data types and behavior.

## 15. Separating Models Does Not Mean Splitting Identities Arbitrarily

When each context has its own model, you need to decide how to identify and link objects.

A common strategy is:

- Each context has its own internal identity.
- Contexts store an external reference or business identifier for linking.
- An identity mapping service or integration process manages relationships when needed.
- Contracts publish stable identifiers that consumers are permitted to use.

For example:

~~~java
public record SalesCustomerId(UUID value) {}
public record SupportContactId(UUID value) {}
public record BillingPartyId(UUID value) {}
public record EnterprisePartyRef(String value) {}
~~~

Do not assume internal IDs must be identical just because they describe the same real-world customer. One-to-one, one-to-many, or many-to-one relationships must be determined by business rules, legal contracts, and data reconciliation processes.

## 16. How Is Changing Data Synchronized Between Contexts?

Separating models means each context can own its own representation. When an event needs to be shared, the provider publishes a contract:

~~~text
Sales Customer Updated
          |
          v
CustomerProfileChanged
          |
          +--> Support updates its contact projection
          |
          +--> Billing updates its billing reference
~~~

The consumer decides how to interpret and update its own model. Not every field changed in the provider must be copied to the consumer.

Determine:

- What business meaning does the event have?
- Which fields are required?
- Is the event a fact that occurred or a command requesting work?
- Does the consumer need ordered processing?
- How is duplicate delivery handled?
- Can old events be replayed?
- Which data is sensitive and must not be shared?
- How does the consumer react when receiving an unsupported schema version?

A good event publishes a meaningful fact in the provider's language. Consumers should not have to infer meaning from a database table having just been updated.

## 17. Eventual Consistency Must Fit the Business

When each context owns its own model and transactions, data between them may update asynchronously. This is eventual consistency.

For example, after Sales confirms an Order, Billing receives the event and creates an InvoiceDraft. For a brief period, the Order is already submitted while the InvoiceDraft does not yet exist.

This is acceptable if the business permits invoicing to happen afterward. If the user must be certain the invoice was created before confirming another action, the use case needs an explicit workflow and feedback.

Do not split models just to reduce coupling and then ignore intermediate states. Determine:

- Which state represents pending?
- Who owns retry decisions?
- What happens if a consumer fails persistently?
- Is compensation needed?
- When is the process considered complete?
- How do users see unsynchronized state?

Separating bounded contexts is an ownership decision; eventual consistency is a synchronization timing decision. They are related, yet cannot be equated.

## 18. Application Services Orchestrate Rather Than Sharing Domain Objects

A use case may need data from multiple contexts. The application layer or a process manager can orchestrate without forcing the contexts' domain models to depend directly on one another.

For example:

~~~java
public final class SubmitOrderHandler {
    private final OrderRepository orders;
    private final CustomerEligibilityPort eligibility;
    private final EventPublisher events;

    public void handle(SubmitOrder command) {
        Order order = orders.getRequired(command.orderId());
        CustomerEligibility result =
                eligibility.check(order.customerReference());

        order.submit(result);
        orders.save(order);
        events.publishAll(order.pullDomainEvents());
    }
}
~~~

This example illustrates how orchestration uses a port to obtain a decision or data from another context. In a real implementation, define timeouts, upstream errors, idempotency, transactions/outbox, and semantics of the eligibility result.

The key point is that the application service coordinates the use case; each aggregate still protects invariants within its own model. There is no need to pass a global Customer aggregate into Order.

## 19. Distinguishing Domain Model, Read Model, and API Model

Another cause of global models is using the same object for all read and write needs.

In a DDD system:

| Model | Purpose | Characteristics |
|---|---|---|
| Domain model | Protect invariants and express behavior | Entity, Value Object, Aggregate, policy |
| Read model | Answer queries and support display | Can be denormalized, optimized per screen/report |
| API model | Client contract | Driven by versioning and communication needs |
| Integration model | Exchange between bounded contexts | Event/message/DTO with clear semantics |
| Persistence model | Store and restore data | Driven by mapping and storage strategy |

A screen may need customer name, total revenue, latest ticket, and payment status. That does not mean a Customer aggregate must hold all of that data. A read model can aggregate data from multiple contexts without turning them into a shared domain model.

## 20. Signs a Shared Model Has Become an Anti-Pattern

Re-examine the design when several signs appear:

- A common/domain package is imported by every bounded context.
- An entity has many fields used by only one context.
- An enum contains states belonging to different lifecycles.
- Validation changes based on caller or boolean flags.
- One context must deploy just because another context added an unrelated field.
- Consumers directly read the provider's internal tables.
- An ORM entity simultaneously acts as API DTO, event schema, and domain object.
- All contexts must align on the same release schedule for the shared model.
- A small change triggers multiple pull requests in unrelated contexts.
- Class names match, yet teams argue over different meanings.
- No owner can be identified for a field or behavior.
- Context-specific models are merely wrappers around a large shared object.

A small common library containing stable technical types is not automatically an anti-pattern. The problem is sharing domain semantics and change authority without clear ownership.

## 21. Process for Breaking Free of a Shared Model

Do not split all classes at once. Start with one concept causing coupling and one real business change.

### Step 1: Identify Contexts Using the Model

Find consumers of the class, schema, or package. Record which context reads, which writes, and which use cases depend on it.

### Step 2: Gather Actual Usage from Domain Experts

Interview people in Sales, Support, Billing, or Fulfillment. Ask how they define Customer, Account, and Order, and what business decisions are made using those concepts.

### Step 3: Record Behavioral Differences

List fields, states, validations, lifecycles, and invariants per context. Do not compare attribute names alone.

### Step 4: Define Ownership

Every rule and piece of data has one responsible context. If multiple contexts need the same information, identify the provider and the published contract.

### Step 5: Design Separate Models

Create Entities, Value Objects, and Aggregates tailored to each context's language and invariants. Do not copy the entire shared class and merely rename it.

### Step 6: Design Contracts

Publish only the data consumers genuinely need. Define semantics, versioning, compatibility, identity, and errors.

### Step 7: Build an ACL or Translator

Translate contracts into internal models. Place mapping logic with business meaning where appropriate and handle invalid data explicitly.

### Step 8: Migrate Consumers Incrementally

Pick one use case, switch to the new model, test, and deploy. Temporary adapters may be maintained during migration, with the goal of removing the old path.

### Step 9: Narrow Access to the Shared Model

Once consumers migrate, shrink the shared model's public API. Prevent new contexts from adding dependencies on it.

### Step 10: Verify and Remove the Legacy Model

Check ownership, data, contracts, tests, and deployments. Only remove the shared model when no consumers still depend on it.

## 22. Refactoring Example: From Global Customer to Separate Models

Initial design:

~~~text
common-domain
  └── Customer
       ├── sales fields
       ├── support fields
       ├── billing fields
       └── access fields

Sales ---------+
Support -------+----> common-domain.Customer
Billing -------+
Identity ------+
~~~

Target design:

~~~text
Sales Context
  └── SalesCustomer

Support Context
  └── SupportContact

Billing Context
  └── BillingParty

Identity Context
  └── UserIdentity

Integration Contracts
  ├── CustomerReference
  ├── CustomerProfileChanged
  └── BillingPartyRegistered
~~~

A migration path might include:

1. Keeping published identifiers intact so consumers do not break.
2. Creating a separate model and mapper for one context.
3. Migrating read paths first if risk is low.
4. Migrating write ownership and ensuring a single authoritative writer.
5. Publishing events or providing API contracts for consumers.
6. Migrating remaining consumers in batches.
7. Monitoring data drift, duplicate events, and mapping errors.
8. Stopping updates to the shared model once no writers remain.
9. Deleting the shared package or schema after verifying no dependencies remain.

If dual writes must be maintained during transition, include reconciliation, idempotency, and a clear retirement plan. Prolonged dual writes should not become the default architectural state.

## 23. Integration Patterns and How to Choose

| Pattern | When Appropriate | Things to Watch |
|---|---|---|
| Customer/Supplier | Upstream can accommodate downstream contract needs | Both sides must align on priorities and change schedules |
| Conformist | Downstream accepts upstream model because translation cost is too high or provider has full authority | Upstream model may bleed into consumer |
| Anti-Corruption Layer | Consumer must shield its model from external semantics | Mapping and maintenance cost |
| Open Host Service | Provider publishes a stable interface for multiple consumers | Must manage versioning and compatibility |
| Published Language | Multiple contexts need to share understanding of a public contract | Contract should not become a global domain model |
| Shared Kernel | A small part genuinely needs joint development | Requires tight ownership and change coordination |
| Separate Ways | Integration cost exceeds exchange value | May involve intentional data or feature duplication |

No single pattern is always best. Selection depends on upstream control, consumer needs, rate of change, translation cost, and how much the models differ.

## 24. Misconceptions to Avoid

**"An enterprise should only have one Customer."** The real world may have one person or organization, yet contexts may need multiple models to express different relationships and responsibilities.

**"Multiple models guarantee inconsistent data."** Data can be synchronized via contracts, events, references, or snapshots. What is required is clear ownership and semantics, not identical object classes.

**"Every context must rebuild everything from scratch."** Contracts, technical libraries, or controlled Shared Kernels can be shared. Only avoid sharing domain models when semantics and lifecycles differ.

**"A Bounded Context must be a microservice."** A bounded context is a model boundary. It can be deployed as modules inside one application or across multiple services.

**"Splitting models means duplicating every field."** Each context only needs data serving its use cases and invariants. Projections, references, and snapshots can be used purposefully.

**"An ACL is just a mapper."** An ACL also protects semantics and decides how to handle incompatible data, unknown states, or upstream rules.

**"One shared schema always lowers costs."** Initial cost may be low, yet coupling and coordination costs can grow over time.

## 25. Measuring Impact After Splitting Models

After replacing a shared model with context-specific models, measure outcomes rather than just counting new classes:

- Number of changes that can be made in one context without editing others.
- Time needed to find the true owner of a rule.
- Number of consumers affected when a provider changes internal implementation.
- Number of breaking contract changes and time to resolve them.
- Effort spent mapping and handling incompatible data.
- Defect rate caused by semantic misunderstandings between contexts.
- Ease of onboarding a developer into one context.
- Frequency of synchronized cross-context releases required.
- Accuracy of synchronized data and ease of reconciliation.

Splitting models may increase mappings or contracts, yet still lowers overall cost when contexts evolve more independently. Evaluate both the new integration cost and the old coupling cost.

## 26. Shared Model Review Checklist

- [ ] Each bounded context has a clear ubiquitous language and concept definitions.
- [ ] Every domain rule has an owning context.
- [ ] Shared classes do not accumulate fields used by only a few contexts.
- [ ] Enums and states do not mix different lifecycles.
- [ ] Domain models are separated from API DTOs, integration events, and persistence records.
- [ ] Consumers receive only needed data through clear-meaning contracts.
- [ ] Contracts have owners, versions, and compatibility rules.
- [ ] ACLs are used when upstream semantics differ from the internal model.
- [ ] Shared Kernels are small, owned, and governed by a coordinated change process.
- [ ] Shared databases do not let other contexts write directly to internal data.
- [ ] Identities and cross-context mappings are clearly defined.
- [ ] Eventual consistency is accepted by the business and has an error-handling process.
- [ ] Read models are designed for query needs rather than forced into domain aggregates.
- [ ] There is a migration and retirement path for the legacy shared model.
- [ ] Coupling, integration effort, and mapping errors have been measured after the change.

## 27. Connection to Other DDD Concepts

The mistake of using one model for every context often stems from not distinguishing strategic design from tactical design. Strategic design identifies subdomains, bounded contexts, and relationships between contexts via a Context Map. Tactical design builds Entities, Value Objects, Aggregates, Repositories, and Domain Events inside a specific model.

Ubiquitous Language must be consistent within a context; the same term can be translated into a different concept in another context. Aggregates protect internal invariants, while contracts and domain events allow aggregates/contexts to collaborate without sharing entire object graphs. ACLs protect a consumer's model when upstream uses a different language or structure.

Good design does not require every context to hold completely different data. It requires each context to own a model suited to its responsibilities and rules, while publishing necessary information across deliberate boundaries. Teams can then change one part of the business without dragging the whole enterprise into a single model edit.

## 28. Conclusion

A domain model shared across every context often erases meaningful differences between departments and processes. It produces oversized classes, nullable fields, mixed enums, caller-dependent validations, and coupling that turns a local change into a multi-context ripple.

DDD addresses this by placing models inside bounded contexts, using context-appropriate ubiquitous language, and establishing clear ownership. Contexts integrate via contracts, events, APIs, ACLs, or purposefully managed Shared Kernels. They can share identities, data, or certain technical types without sharing domain objects and invariants.

Start from the question "what does this context need to understand and decide?" rather than "how can everywhere use the same class?". When models accurately reflect each context's responsibilities and cross-boundary exchanges are explicitly designed, the system becomes easier to understand, changes propagate less, and business language becomes useful in daily work.
