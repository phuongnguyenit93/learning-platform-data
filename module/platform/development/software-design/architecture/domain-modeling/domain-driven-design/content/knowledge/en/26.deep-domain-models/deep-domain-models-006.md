# Trimming Model Parts That Do Not Serve the Required Decisions

A good Domain Model is not a complete replica of the business world. It is a selective model that helps the system express and execute the decisions a Bounded Context is responsible for. When a model contains too many attributes, relationships, states, and abstractions that do not affect business decisions, readers struggle to see what actually matters. Every change also becomes costly because many parts must be updated even when the core rule has not changed.

In Domain-Driven Design (DDD), trimming the model does not mean impoverishing business understanding or arbitrarily deleting data. It is the process of identifying which decisions must be supported, finding the concepts and rules that genuinely participate in those decisions, and removing or relocating details outside the model's responsibility. The model can be smaller in concept count yet deeper in semantics: each concept has a clear role, behaviors have accurate names, and invariants are protected in the right places.

## 1. A Domain Model Exists to Support Business Decisions

A system may store vast amounts of data about a customer, order, or loan. Yet not all of that data needs to appear in the Domain Model of every Bounded Context.

Consider a credit underwriting system. The decision to make is:

> Should this credit facility be granted to the applicant, at what limit, and under what terms?

To support that decision, the model may need:

- Verified eligible income.
- Current debt obligations.
- Relevant payment history.
- Risk tier per credit policy.
- Maximum permitted limit.
- Underwriting status and outcome.

A staff UI screen may additionally need profile avatar, preferred language, login history, mailing address, and other data. Those fields may matter for other use cases, yet they do not necessarily belong in the credit decision model.

Packing everything into one `Applicant` Aggregate simply because all of it describes one person turns the model into a giant data bucket rather than a model with clear responsibilities.

### 1.1. Questions to Test a Concept

For every concept, attribute, or relationship in the model, ask:

1. Which business decision does it participate in?
2. Which invariant does it protect?
3. Which rule or policy does it help express?
4. If it is removed from this model, does the decision change or lose explainability?
5. If that data is still needed, which Bounded Context, read model, or storage system owns it?

If no specific role can be identified, that concept warrants scrutiny. It may be UI-only data, a persistence detail, technical metadata, or a misunderstood concept.

### 1.2. A Model Is Not an Enterprise-Wide Data Schema

One person can be represented differently across Bounded Contexts:

| Bounded Context | Central Concept | Question to Support |
|---|---|---|
| Customer Care | Customer Profile | What info do agents need to assist the customer? |
| Credit Assessment | Credit Applicant | Does the application satisfy credit policy? |
| Billing | Bill-to Party | Who is responsible for payment? |
| Identity | Account / Principal | Is this identity authenticated? |

Contexts can share a reference identifier without sharing a giant Entity carrying every attribute. Each model selects the concepts aligned with its responsibility.

## 2. Distinguishing a Deep Model from a Wide Model

A wide model can contain many classes, fields, and relationships while still failing to express important rules. A deep model focuses on a few meaningful concepts, each helping express multiple related decisions.

| Wide but Shallow Model | Deep and Focused Model |
|---|---|
| Many DTOs and Entities mirroring every column | A few domain concepts with clear responsibilities |
| Services inspect and mutate many fields directly | Behavior lives inside Entity/Aggregate or Domain Service |
| Status can be assigned arbitrarily | State transitions are protected by invariants |
| Relationships exist just because data is related | Relationships exist because rules require them |
| Every screen shares one model | Read models are designed around query needs |
| Abstractions added for every variation | Abstractions appear only when carrying business meaning |

Depth is not measured by pattern count or class hierarchy depth. A small Value Object like `CreditLimit` can deepen the model if it consolidates limit meaning, currency, and rules into one clear concept.

## 3. Start from Decisions, Not from Field Lists

When receiving a feature request, the easiest path—and the easiest way into a wide model—is asking: "Which fields does the screen need?" That question is useful for APIs or read models, yet insufficient for designing a Domain Model.

Start by describing the decision:

- Who makes the decision?
- In what situation is the decision made?
- What are the valid options?
- Which facts can change the outcome?
- Which rules constrain the options?
- What must the system explain or record after the decision?

Example in credit underwriting:

| Decision | Influencing Facts |
|---|---|
| Does the application pass initial eligibility? | Regulatory age, product type, verification status |
| Does repayment capacity meet the threshold? | Eligible income, debt obligations, living expenses per policy |
| Which risk tier does it fall into? | Payment history, permitted credit bureau data, risk model |
| What is the maximum credit limit? | Repayment capacity, product policy, legal caps |
| Is the application approved or rejected? | Step outcomes and approval authority |

A field belongs in the decision model only if it matters to one or more of these rules, or is required to explain, audit, and reconstruct the decision.

## 4. Tracing from Decisions to Concepts

A useful technique is building a traceability table:

| Decision | Rule | Domain Concept | Behavior |
|---|---|---|---|
| Compute repayment capacity | Recurring obligations must be calculated per policy | Income, DebtObligation, RepaymentCapacity | `calculateCapacity()` |
| Determine credit limit | Cannot exceed product cap or repayment capacity | CreditLimit, ProductPolicy | `determineLimit()` |
| Approve application | Only eligible applications with proper authority may be approved | CreditApplication, ApprovalAuthority | `approve()` |
| Reject application | Must include a valid reason code | Decision, RejectionReason | `reject()` |

If an attribute cannot be linked to any decision, rule, or audit requirement, it may not belong in this model.

Not every concept needs its own class. A simple value can remain a field if it has no distinct semantics or behavior. Conversely, a rule-bearing concept reused across places may deserve to become a Value Object or Domain Service.

## 5. Example Before Trimming: An Applicant Aggregate Holding Too Much Data

Suppose initially the system creates an `Applicant` class holding all data found across various systems:

~~~java
public class Applicant {
    private ApplicantId id;
    private String fullName;
    private String preferredName;
    private String avatarUrl;
    private String language;
    private String email;
    private String phone;
    private Address homeAddress;
    private Address mailingAddress;
    private List<LoginRecord> loginHistory;
    private List<SupportTicket> supportTickets;
    private List<EmploymentRecord> employmentHistory;
    private List<IncomeRecord> incomeRecords;
    private List<DebtRecord> debtRecords;
    private List<PaymentRecord> paymentHistory;
    private CreditScore creditScore;
    private CreditStatus status;
    private BigDecimal requestedAmount;
    private BigDecimal approvedAmount;
    private Instant lastLoginAt;
    private Instant createdAt;
    private Instant updatedAt;
}
~~~

This class mixes customer profile data, identity, customer care, login history, employment, income, debt obligations, and credit decisions. It can cause changes in one context to impact other contexts.

The problem is not an absolute count of fields. The problem is that the fields serve different goals and do not share one set of invariants.

For example:

- Changing display language should not alter underwriting logic.
- Adding a support ticket should not require loading entire credit history.
- Updating an avatar should not write to an Aggregate undergoing underwriting.
- Changing debt obligations can affect repayment capacity and must be verified per credit rules.

## 6. Trimming the Model by Responsibility

Instead of keeping an `Applicant` that holds everything, identify which model owns the credit decision. An illustrative model could be:

~~~java
public final class CreditApplication {
    private final CreditApplicationId id;
    private final ApplicantReference applicant;
    private final RequestedCredit requestedCredit;
    private final VerifiedFinancialPosition financialPosition;
    private CreditDecision decision;

    public CreditDecision assess(CreditPolicy policy) {
        if (decision != null) {
            throw new ApplicationAlreadyDecided();
        }

        RepaymentCapacity capacity =
                financialPosition.calculateCapacity(policy);

        decision = policy.decide(requestedCredit, capacity);
        return decision;
    }
}
~~~

This model focuses on the application and credit decision. `ApplicantReference` may contain only the identifier needed to link to the context owning customer profiles. Presentation details like avatar or language do not need to live inside this Aggregate.

This is a conceptual example. In a real system, you must decide whether `CreditPolicy` is a Domain Service, Policy object, or injected collaborator, and determine whether assessment belongs to the Aggregate lifecycle or another use case.

### 6.1. What Is Kept?

- Application identifier.
- Reference to the applicant.
- Requested credit amount.
- Verified financial position.
- Decision and rationale.

### 6.2. What Is Moved Out?

- Avatar and language: Customer Profile or read model.
- Login history: Identity/Security context.
- Support tickets: Customer Care context.
- Display info for application lists: query projection.
- Storage details like technical `createdAt`/`updatedAt`: persistence metadata if devoid of business meaning.

### 6.3. What Must Not Be Deleted from the System?

Trimming an Aggregate does not mean deleting source data. Login history may be needed for security; support records may be needed for customer care; photos and addresses may be needed for another use case. They simply do not belong inside the credit decision model.

## 7. Distinguishing Decision Data from Display Data

A piece of data may be needed for a screen without being needed for a decision. That does not make the data useless; it simply points to a separate read model.

For example, an application list screen might display:

- Applicant name.
- Profile avatar.
- Application code.
- Requested amount.
- Processing status.
- Assigned officer.
- Last updated time.

A query service can combine data from Credit Assessment and Customer Profile into a projection:

~~~java
public record CreditApplicationListItem(
        String applicationId,
        String applicantName,
        String avatarUrl,
        BigDecimal requestedAmount,
        String status,
        String assignedOfficer,
        Instant updatedAt
) {}
~~~

A projection serving UI display does not need to be an Aggregate. It can be assembled from multiple sources, optimized for queries, and updated via a read-model strategy.

### 7.1. Command Models and Read Models Have Different Goals

| Command/Domain Model | Read Model |
|---|---|
| Protects decisions and invariants | Returns data convenient for queries |
| Holds business behavior | Typically a data projection |
| Focuses on Aggregate consistency | Can accept eventual consistency |
| Keeps only facts needed for behavior | Can aggregate across multiple contexts |
| Changes with domain rules | Changes with display and reporting needs |

Do not stuff display fields into an Aggregate just to avoid writing a query projection. Likewise, do not use a read model as the source of truth for critical decisions if it may lag.

## 8. A Concept Should Exist When It Has Semantics

Trimming does not mean deleting every small class. A concept is worth keeping when it helps express meaning or protect a rule that primitive types do not capture cleanly.

For example, instead of using `BigDecimal` for every monetary value:

~~~java
public record Money(
        BigDecimal amount,
        Currency currency
) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new CurrencyMismatch();
        }
        return new Money(amount.add(other.amount), currency);
    }
}
~~~

`Money` carries domain meaning: an amount is always bound to a currency, and addition checks matching currencies. This is a useful abstraction.

Conversely, creating an `ApplicantDisplayLabel` class that merely wraps a `String`, carries no distinct rules or semantics, and is used in one place may add no value. Decide based on meaning, not a desire for "one class per field."

### 8.1. Signs an Abstraction Adds Value

- It has a business name understood by experts.
- It carries its own rules or invariants.
- It groups related operations into one concept.
- It prevents misusing types or units.
- It makes Aggregate behavior clearer.
- It is reused across places with the same semantics.

### 8.2. Signs an Abstraction May Be Redundant

- It merely renames a primitive type without adding semantics.
- It has no behavior, invariants, or clear boundary.
- It exists solely to comply with a pattern.
- It adds pass-through layers without clarifying the use case.
- It always changes alongside the single class that uses it.

An abstraction can start small and earn its keep as rules emerge. Do not anticipate every future variation upfront.

## 9. Removing Relationships That Do Not Serve Decisions

Relationships between Entities carry a cost too. A model can end up with bidirectional associations across `Applicant`, `Address`, `SupportTicket`, `LoginRecord`, `Payment`, and `Product` simply because they all relate to the same person.

Before adding a relationship, ask:

- Which behavior needs to traverse this relationship?
- Which Aggregate owns the related object's lifecycle?
- Do we need to load the entire object or just its ID?
- Can the relationship be queried through a repository/read model instead?
- Does adding the relationship expand the consistency boundary?

For example, `CreditApplication` usually only needs `ApplicantId` rather than holding the entire `Customer` Aggregate. When displaying the customer's name, a query service can retrieve it from Customer Profile.

~~~java
public record ApplicantReference(ApplicantId value) {
    public ApplicantReference {
        Objects.requireNonNull(value);
    }
}
~~~

Referencing by ID keeps ownership boundaries clear. It also prevents one Aggregate from depending directly on the lifecycle of an Aggregate in another context.

## 10. Do Not Put Every Fact into One Aggregate

An Aggregate is a consistency boundary protecting invariants. If an Aggregate contains too many unrelated facts, transactions and concurrent updates become heavy.

For example, `CreditApplication` does not need to embed the entire Customer Profile and Login History. It only needs verified financial facts and an applicant reference.

Signs an Aggregate is too wide:

- A UI change locks or writes to a core business Aggregate.
- Multiple user groups edit unrelated parts concurrently.
- The Aggregate must load a large graph to perform a small behavior.
- Rules for one object are largely unrelated to the remaining objects.
- A transaction routinely drags on because it updates data outside the decision.

However, do not split an Aggregate solely to reduce field count. If objects must change atomically to preserve an invariant, they may need to remain in the same consistency boundary.

## 11. Distinguishing Input Data, Verified Data, and Decision Outcomes

Within a business workflow, the same piece of information can carry different levels of trust.

Examples:

- The applicant declares an income of 40 million VND/month.
- The system verifies an income of 36 million VND/month.
- Policy accepts only 34 million VND/month after adjustments.

Do not store all of these in one `income` field and overwrite it at each step. The concepts have different semantics:

~~~java
public record DeclaredIncome(Money monthlyAmount) {}

public record VerifiedIncome(
        Money monthlyAmount,
        VerificationReference evidence
) {}

public record EligibleIncome(Money monthlyAmount) {}
~~~

The model may need all three values if the system must explain decisions, audit, or handle disputes. If the use case has no need to distinguish them and no traceability requirement, keeping all representations at the Domain level may be unnecessary.

The key is not to trim by erasing meaningful distinctions.

## 12. Which Decisions Need Explanation?

Some business decisions must explain why the system chose an outcome. In that case, decision reasons are domain facts, not secondary metadata.

For example, a credit rejection may require:

- Rejection reason code.
- Applied policy version.
- Permitted input indicators.
- Evaluation timestamp.
- Person or system making the decision.

~~~java
public record CreditDecision(
        DecisionOutcome outcome,
        CreditLimit approvedLimit,
        List<DecisionReason> reasons,
        PolicyVersion policyVersion,
        Instant decidedAt
) {}
~~~

If laws, audits, or internal policies require storing these facts, do not strip them just because they do not participate in the final arithmetic calculation. They serve explainability and proof of the decision.

Model trimming must account for required operational, compliance, and audit decisions, not just the user's immediate action.

## 13. Distinguishing Technical Metadata from Business Facts

Several fields commonly appear in Entities:

| Field | Where Might It Belong? | Question to Ask |
|---|---|---|
| `createdAt` | Persistence or Domain | Does creation time carry business meaning or only technical tracking? |
| `updatedAt` | Persistence | Does any rule depend on the last update time? |
| `version` | Persistence/concurrency | Is it used to protect concurrent updates? |
| `approvedAt` | Domain | Must we prove the exact approval timestamp? |
| `approvedBy` | Domain/audit | Is the approver's identity meaningful and required? |
| `correlationId` | Application/Integration | Does it serve workflow tracing? |
| `rowVersion` | Persistence | Is it an optimistic locking detail? |

Do not remove a field solely because its name looks technical. If the business uses approval time to compute deadlines or needs the approver's identity for audits, that is a meaningful domain fact.

Conversely, a field serving ORM needs does not have to appear in the Domain Model. It can stay in the Persistence Entity and mapping layer.

## 14. Do Not Trim by Moving Rules Out of the Domain

A misguided reaction when trying to shrink a Domain Model is stripping behavior out of Aggregates and putting all conditions into an Application Service.

Poor example:

~~~java
public void approve(CreditApplication application) {
    if (application.getStatus() != PENDING) {
        throw new IllegalStateException();
    }
    if (application.getIncome().compareTo(minimumIncome) < 0) {
        throw new IllegalStateException();
    }
    application.setStatus(APPROVED);
}
~~~

The Application Service is checking status and income rules itself. Other use cases can forget or apply them inconsistently.

Keep behavior in the domain model:

~~~java
public void approve(CreditDecision decision, ApprovalAuthority authority) {
    if (status != ApplicationStatus.PENDING) {
        throw new ApplicationNotPending(status);
    }
    if (!authority.canApprove(decision)) {
        throw new ApprovalLimitExceeded();
    }
    this.decision = decision;
    this.status = ApplicationStatus.APPROVED;
}
~~~

This example is illustrative; in a real design, underwriting assessment may be separated from final approval behavior. The goal is to keep invariants where they are protected, not scatter them as `if` checks.

## 15. Avoid Modeling Processes with a Set of Booleans

A shallow model often accumulates flags:

~~~java
public class CreditApplication {
    boolean submitted;
    boolean verified;
    boolean assessed;
    boolean approved;
    boolean rejected;
    boolean cancelled;
}
~~~

Multiple booleans permit contradictory combinations such as `approved=true` and `rejected=true`. They also fail to express valid ordering.

If a process has a state machine, use a semantic status and transition behaviors:

~~~java
public enum ApplicationStatus {
    DRAFT,
    SUBMITTED,
    VERIFYING,
    ASSESSED,
    APPROVED,
    REJECTED,
    WITHDRAWN
}
~~~

An enum does not enforce rules by itself. The Aggregate must still decide which transitions are valid and what data must be present at each step.

Not every status has to live inside one enum. If a concept has an independent lifecycle, it may belong as a separate Entity or Aggregate. Let business semantics decide.

## 16. Splitting the Model by Bounded Context

An effective way to trim is placing each concept in the context that owns it rather than keeping one shared model across the entire system.

Example:

~~~mermaid
flowchart LR
    subgraph Customer["Customer Care Context"]
        CP[Customer Profile]
        ST[Support History]
    end
    subgraph Credit["Credit Assessment Context"]
        CA[Credit Application]
        FP[Verified Financial Position]
        CD[Credit Decision]
    end
    subgraph Identity["Identity Context"]
        ID[Account and Principal]
    end
    CP -->|Applicant reference| CA
    ID -->|Authenticated identity| Credit
    FP --> CA
    CA --> CD
~~~

The diagram illustrates responsibilities. Customer Care owns support profile info; Identity owns authenticated identity; Credit Assessment owns credit facts and decisions. Contexts communicate via contracts or appropriate references rather than sharing one giant Aggregate.

### 16.1. Do Not Split Contexts Table by Table

Splitting contexts does not mean creating one service per Entity. A Bounded Context reflects language and model boundaries, not arbitrary technical boundaries.

If two groups of concepts always change together under the same business policy, they may belong in the same context. If they have different rules, ownership, and rates of change, evaluate separate boundaries.

## 17. Placing Non-Decision Data in the Right Model

When removing a field from a Domain Model, decide where it goes:

| Data Category | Potentially Suitable Location |
|---|---|
| Screen display data | Read DTO / Projection |
| Search data | Search index or query model |
| ORM metadata | Persistence Entity |
| Authentication info | Identity Context |
| Support history | Customer Care Context |
| Mandatory audit | Audit store or audit model |
| Integration data | Integration contract |
| Analytics data | Analytics/Warehouse |

Do not blindly dump everything into a JSON column or metadata bag. Data with business meaning needs a clear owner and lifecycle policy.

## 18. When Must Secondary Data Still Remain in the Model?

Some data looks indirect to the calculation yet remains essential:

### 18.1. Explaining Decisions

Rejection reasons, policy version, and verification evidence may be needed to explain why the system reached an outcome.

### 18.2. Reconstructing State at Decision Time

If policies change over time, the system may need to store a snapshot of input facts or the applied policy version. Storing only the final result can make auditing past decisions impossible.

### 18.3. Auditing and Compliance

Actor identity, timestamp, request origin, and change trails may be legal or internal mandates.

### 18.4. Recovery and Integration

Correlation ID, message ID, or version may not belong to the domain language, yet are needed in Application/Infrastructure for retries, replays, and observability.

What matters is placing data in the right layer. Not every piece of data needed by the system belongs inside a Domain Entity.

## 19. Signs a Model Has Too Many Unnecessary Details

Consider trimming when you see:

- An Aggregate has many fields never used by any behavior.
- Multiple Entities exist solely to mirror database tables or JSON.
- Domain Services mostly copy data between DTOs.
- Application Services contain many `if` branches checking the same rule.
- An unrelated edit forces loading and saving a large Aggregate.
- Bidirectional relationships exist without serving any behavior.
- One class carries responsibilities from multiple Bounded Contexts.
- Every screen shares the exact same object model.
- Abstractions lack business language or distinct rules.
- Newcomers reading the model cannot answer which decision it protects.

One telltale sign: if you justify a field with "we might need it later," record that assumption and wait for actual demand instead of putting it into the core model automatically.

## 20. Signs You Have Over-Trimmed

Excessive trimming also creates a shallow model:

- Aggregates are reduced to getters/setters.
- Business rules are pushed out to Controllers or Application Services.
- Money, quantities, rates, or durations are represented as unitless primitives.
- Reasons or evidence are omitted even when decisions require explanation.
- One generic status replaces multiple concepts with distinct lifecycles.
- Data required to enforce an invariant is separated from the Aggregate.
- Contexts must guess meaning from raw IDs or status codes.

The goal is not the fewest fields. The goal is a model with enough semantics to make and explain required decisions without carrying another context's responsibilities.

## 21. Refactoring the Model Safely

Do not delete fields or relationships on gut feeling. Proceed systematically:

1. List current decisions and use cases.
2. Trace fields, methods, and associations to those decisions.
3. Spot fields with no consumer or rule using them.
4. Check whether data is needed for audit, reporting, integration, or history.
5. Identify which other context or model will own the data if moved out.
6. Create replacement read models or contracts if use cases still need the data.
7. Move behaviors and invariants back into the right Entity/Aggregate/Domain Service.
8. Delete abstractions or associations only after no callers remain.
9. Update tests around behavior and decisions, not just class structure.
10. Review changes with domain experts to confirm the model still expresses the right language.

### 21.1. Work by Use Case Slice

Instead of refactoring all of `Applicant` at once, start with the `AssessCreditApplication` use case:

- Identify data actually used.
- Create domain types for rule-bearing values.
- Move the decision into the domain model.
- Separate display data from the Aggregate.
- Run tests for decision scenarios.
- Then tackle the remaining use cases.

This reduces risk and lets the team observe the benefits of the new model.

## 22. Testing the Model Around Decisions

Tests should express rules and outcomes, not merely check getters/setters.

Example:

~~~java
class CreditApplicationTest {
    @Test
    void rejectsApplicationWhenRepaymentCapacityIsInsufficient() {
        CreditPolicy policy = policyWithMinimumCapacity(0.35);
        VerifiedFinancialPosition position =
                financialPositionWithCapacity(0.20);
        CreditApplication application =
                CreditApplication.pending(
                        new CreditApplicationId("CA-1"),
                        RequestedCredit.of(100_000_000),
                        position
                );

        CreditDecision decision = application.assess(policy);

        assertEquals(DecisionOutcome.REJECTED, decision.outcome());
        assertTrue(decision.reasons().contains(
                DecisionReason.INSUFFICIENT_REPAYMENT_CAPACITY
        ));
    }
}
~~~

This example is illustrative; factories and domain types are assumed to already exist. Good tests state which decision was made and why. If a test only asserts that a `status` field changed, it can miss that the model stopped protecting the rule.

### 22.1. Test What Was Moved Out

When trimming, also verify that use cases continue working:

- Screens can still fetch avatars from the Customer Profile projection.
- Audits still record actor and timestamp.
- APIs still return required fields.
- Credit decisions still carry sufficient facts and reasons.
- Contexts do not access each other's persistence models directly.

This proves shifting responsibilities did not break system capabilities.

## 23. Working with Domain Experts

You cannot spot redundant concepts simply by reading code. A seemingly unused field may represent a rare yet crucial exception. A seemingly technical rule may actually be a business policy.

When talking with experts, ask:

- Which facts does this decision depend on?
- Which facts can alter the outcome?
- Are there exceptions that must be distinguished?
- Why must reasons or evidence be stored?
- Which concepts carry distinct meaning in the department's language?
- If this information is dropped, can the decision still be explained later?

Use concrete examples and edge scenarios instead of simply asking "is this field needed?". Domain experts may not care about class names, yet they understand conditions, exceptions, and consequences of decisions.

## 24. A Complete Comparison Example

Suppose the initial requirement is "staff can approve credit applications." A shallow model might lead to:

~~~java
public void approve(String applicationId) {
    Applicant applicant = repository.find(applicationId);
    applicant.setApproved(true);
    applicant.setStatus("APPROVED");
    repository.save(applicant);
}
~~~

This code does not tell us:

- Is the application eligible?
- Who has authority to approve this limit?
- How is the limit determined?
- Where are rejection reasons recorded?
- Can a rejected application be re-approved?
- Which policy was applied?

A more focused model:

~~~java
public final class CreditApplication {
    private final CreditApplicationId id;
    private final RequestedCredit requestedCredit;
    private final VerifiedFinancialPosition financialPosition;
    private ApplicationStatus status;
    private CreditDecision decision;

    public void decide(
            CreditPolicy policy,
            ApprovalAuthority authority,
            Instant now
    ) {
        requireStatus(ApplicationStatus.ASSESSED);

        CreditDecision proposed =
                policy.evaluate(requestedCredit, financialPosition);

        if (proposed.isApproved()) {
            authority.requireCanApprove(proposed);
        }

        this.decision = proposed.withDecisionTime(now);
        this.status = proposed.isApproved()
                ? ApplicationStatus.APPROVED
                : ApplicationStatus.REJECTED;

        raise(new CreditApplicationDecided(id, decision));
    }
}
~~~

The example expresses a meaningful decision. It contains no avatar, login history, or support tickets because those data points do not help decide credit approval. Yet it retains verified financial facts, policy, authority, outcome, and decision time.

In a real design, you must determine whether `ApprovalAuthority` checks organizational roles or business limits, which evaluation rules `CreditPolicy` owns, and whether assessment and approval are two distinct use cases. These questions must be resolved using the domain's real language and rules.

## 25. Decision Flowchart: Should a Concept Stay in the Domain Model?

~~~mermaid
flowchart TD
    A[New concept or field] --> B{Affects business decision?}
    B -->|Yes| C{Has distinct rules or semantics?}
    C -->|Yes| D[Keep in Domain Model with clear type/behavior]
    C -->|No| E[Keep as appropriate input data]
    B -->|No| F{Required for audit, compliance, or history?}
    F -->|Yes| G[Keep in appropriate audit/history model]
    F -->|No| H{Needed by read or display use cases?}
    H -->|Yes| I[Move to Read Model/Projection]
    H -->|No| J[Exclude from this model]
~~~

This diagram is a prompt for asking questions, not an automated rule. A concept may be needed across multiple models with different representations. What to avoid is keeping it inside an Aggregate solely because it exists somewhere in the system.

## 26. Checklist for Trimming a Domain Model

- [ ] Each Aggregate has a defined business responsibility and invariants.
- [ ] Key behaviors are named in the domain language.
- [ ] Each field maps to a decision, rule, explanation, or traceability need.
- [ ] Display data is not stuffed into Aggregates merely for reuse.
- [ ] Relationships between Entities exist because behavior needs them, not merely because data is related.
- [ ] Aggregates do not absorb data belonging to other Bounded Contexts.
- [ ] Value Objects are used when distinct semantics or rules exist.
- [ ] Primitives do not strip away units, kinds, or business meaning.
- [ ] Rules are not pushed out to Controllers or Application Services just to shrink the Domain.
- [ ] Audit, compliance, and decision explanation data remain intact.
- [ ] Read Models/Projections have clear ownership and data sources.
- [ ] Persistence metadata sits in the appropriate layer.
- [ ] Field removal checks dependent consumers and use cases.
- [ ] Tests describe decisions, invariants, and edge cases.
- [ ] Domain experts confirm the model still expresses decisions accurately.

## 27. Conclusion

Trimming model parts that do not serve the required decisions is the process of clarifying a Domain Model's responsibilities. Start from the decisions a Bounded Context must support, trace back to required rules, concepts, and facts, and place everything else in the right model—such as read projections, persistence metadata, audit stores, or the context that owns the data.

A deep model is not the model with the fewest fields. It is the model with sufficient semantics to protect and explain decisions without carrying unrelated details. When each Aggregate has a clear boundary, each Value Object expresses real meaning, and each behavior protects a specific rule, the system becomes easier to understand, less coupled, and able to evolve alongside the business language.
