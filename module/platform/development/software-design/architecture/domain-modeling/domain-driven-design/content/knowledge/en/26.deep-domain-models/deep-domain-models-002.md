# Making Constraints, Processes, and Policies Explicit Concepts

A deep domain model does not merely have many entities, value objects, or services. It expresses how the business actually operates: what must always be true, which policy governs a decision, which steps a process passes through, and why an action is allowed or rejected. This knowledge often lives scattered across experts' spoken explanations, operational documents, spreadsheets, conditions in source code, and staff experience. The job of Domain-Driven Design (DDD) is to discover, name, and bring them into the model in a way that can be discussed, tested, and evolved.

When rules exist only as conditional branches or informal notes, the model is usually shallow: classes hold data while important behavior resides in generic services, controllers, or unrelated code snippets. A deep model makes those critical concepts explicit. Constraints can be expressed as invariants or specifications; policies can become policy objects; processes can become state transitions or process coordinators; behavior involving multiple concepts can belong in a domain service. Those concepts help the codebase speak the same language as the business.

However, not every condition needs its own class. The goal is not to increase the number of abstractions, but to clarify business understanding and place responsibilities where they belong. This lesson shows how to uncover hidden rules, turn them into domain concepts, connect them with entities, value objects, aggregates, services, and processes, and then verify whether the model has genuinely become deeper or merely more complex.

## 1. What Is a Deep Model?

A **deep domain model** is a model that captures the important rules, decisions, and structure of the business through meaningful concepts. When a model is deep enough, a reader can understand why an action is valid, why a state transition is rejected, and which policy produced an outcome.

A shallow model often exhibits these signs:

- Entities mainly contain getters/setters and data.
- Business rules are scattered across controllers, application services, or utility functions.
- Multiple conditional blocks are repeated to check the same policy.
- State is mutated directly without behavior expressing business intent.
- Class and method names lean technical, such as Manager, Processor, Helper, or UpdateStatus.
- Domain experts must verbally explain rules that the source code does not reveal.

A deep model may include:

- Entities and aggregates protecting invariants.
- Value objects expressing concepts and value constraints.
- Specifications expressing checkable conditions.
- Policies expressing decision rules or handling strategies.
- Domain services representing behavior that does not naturally belong to a specific entity.
- State machines or processes describing multi-step lifecycles.
- Domain events recording meaningful facts.

This is not a mandatory checklist of components. A deep model is judged by how well it expresses and protects the business, not by the number of patterns used.

### 1.1. Depth Comes from Understanding, Not Class Structure

A class with dozens of methods does not necessarily form a deep model if its names and behavior fail to reflect the business. Conversely, a small aggregate with a few accurately named behaviors, clear invariants, and properly placed policies can be a very strong model.

Depth emerges when the team uncovers a previously hidden concept, understands it clearly, and brings it into the design. For example, instead of just having a condition "customer must have a good payment history," the team discovers the concept of **CreditStanding**, the factors that determine it, and the policy that uses the assessment result. The model gains a useful business concept, not merely another wrapper around a boolean.

## 2. Finding Knowledge Hidden in the Business

A domain model should not be designed solely by looking at the database or UI requirements. Those sources show what the system stores and how users interact with it, but they do not necessarily explain the underlying rules.

The team can uncover knowledge from:

- Interviewing domain experts and operations staff.
- Tracing a real-world process from start to finish.
- Analyzing exception cases and past process failures.
- Reviewing spreadsheets, forms, contracts, and regulations currently in use.
- Observing how staff make decisions when data is incomplete.
- Analyzing support tickets, complaints, and situations requiring manual handling.
- Reading existing source code to find repeated conditions, without treating legacy code as the business source of truth.

### 2.1. Ask Why, Not Just What Action Happens

If an expert says "the staff member clicks the approve button," ask:

- What conditions allow an application to be approved?
- Who has authority to approve?
- Are there limits on amount or customer type?
- Are there cases requiring two approvers?
- What happens if data changes while waiting for approval?
- If an application is rejected, can the requester supplement it and resubmit?

These questions can reveal several concepts: CreditApprovalPolicy, ApprovalLimit, AuthorizedApprover, PendingReview, Rejected, and Resubmission. They help the team realize that "approving" is not merely updating a boolean column.

### 2.2. Finding Rules Through Exception Cases

Normal cases are often easy to describe in one sentence. Exception cases expose the boundaries of rules:

- An order meets the free-shipping threshold, yet the address is outside the service zone.
- A customer has sufficient credit limit, yet has an overdue balance.
- A contract is still active, yet a mandatory condition has been revoked.
- Payment is authorized, yet the response arrives after the order was cancelled.
- A staff member has approval authority, yet they created the application themselves.

Record the rule, the reason, and the expected outcome. Do not rush to turn every exception into a code branch; first determine whether they belong to the same concept or are independent rules.

### 2.3. Use Concrete Examples to Validate Understanding

Instead of asking broadly "how does the discount policy work?", present concrete cases and calculate outcomes together with the expert. For example:

| Customer Segment | Order Total | Region | Promo Code | Outcome to Determine |
| --- | ---: | --- | --- | --- |
| Member | 1,200,000 VND | Inner city | None | Is shipping free? |
| Member | 700,000 VND | Inner city | Yes | Does it meet the threshold? |
| Regular customer | 1,500,000 VND | Remote area | Yes | Does the promotion apply? |
| Member | 1,500,000 VND | Unsupported area | Yes | Which condition takes priority? |

These examples help uncover missing conditions, conflicts, or unaligned precedence rules.

## 3. Classifying Knowledge: Constraints, Policies, and Processes

A useful way to clarify a model is to classify business statements. Three common categories are:

**Constraint (invariant):** a condition that must always hold or must hold at a specific checkpoint. For example, order quantity must be positive; total amount is non-negative; a shipped order cannot revert to draft status.

**Policy:** a rule that decides an action or outcome based on context. For example, member customers receive tiered discounts; high-risk applications require additional approval.

**Process (workflow):** a sequence of actions and states over time, often involving multiple steps, participants, or systems. For example, opening an account requires identity verification, underwriting, approval, and activation.

| Knowledge Category | Identifying Question | Potentially Suitable Representation |
| --- | --- | --- |
| Constraint | What must never be violated? | Invariant, domain validation, value object, database constraint |
| Policy | According to which rule do we choose an outcome/action? | Policy, specification, domain service |
| Process | What happens before/after and where does the state stand? | State transition, process manager, saga |
| Fact that occurred | Which business event has completed? | Domain event |

A statement can span multiple categories. For instance, "do not ship an unpaid order" is both an invariant of the fulfillment process and a condition in the policy allowing shipment creation. The team must determine where the rule is owned and when it is checked.

## 4. Turning Constraints into Explicit Invariants

An **invariant** is a rule that must always be protected within the scope of the model or transaction to which it belongs. An invariant should not merely be a comment; it needs to be enforced at the point where state can change.

Examples in an order:

- Every line item must have a quantity greater than 0.
- The total amount must be calculated from the line items and applied pricing rules.
- A confirmed order must not have its line items arbitrarily modified.
- An order cannot be shipped unless fulfillment conditions are met.

### 4.1. Determine the Scope of the Invariant

Ask which objects the rule must protect and whether it must hold immediately. If an invariant lies within one aggregate, the aggregate root is usually the right place to enforce it. If an invariant spans multiple aggregates or bounded contexts, another coordination, transaction, or consistency mechanism may be required.

For example, "an order cannot have empty lines" can be protected inside the Order aggregate. However, "total reserved quantity cannot exceed warehouse inventory" may span multiple orders and an Inventory aggregate; it needs to be protected in the context owning inventory, not solely by a check inside Order.

### 4.2. Place Behavior on the Object Owning the Invariant

For example, instead of letting an application service mutate status directly:

~~~java
public void confirm(Order order) {
    if (order.getLines().isEmpty()) {
        throw new IllegalStateException("Order is empty");
    }
    order.setStatus(OrderStatus.CONFIRMED);
}
~~~

let the aggregate express the behavior:

~~~java
public final class Order {
    private OrderStatus status;
    private final List<OrderLine> lines;

    public void confirm() {
        if (status != OrderStatus.SUBMITTED) {
            throw new OrderCannotBeConfirmedException(status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmedException();
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

This example places the confirmation rule alongside the state it protects. In a real system, additional conditions such as locked pricing, confirmation authority, or stock reservation outcomes may be needed depending on the business.

### 4.3. Distinguish Invariants from Input Validation

Not all validation is an invariant:

- Checking whether a string matches an email format is structural validation.
- Checking that a confirmed order cannot have its price modified is a lifecycle/domain invariant.
- Checking whether an actor has permission to execute a command is authorization.
- Checking whether a promo code is still valid is a business rule or policy.

Different checks can appear at different layers, but responsibilities must remain distinct. Validation at the API layer does not replace invariants inside the domain model.

## 5. Bringing Domain Concepts into Value Objects and Entities

Some constraints can be made explicit using value objects. For example, instead of using an integer for quantity and hoping every caller checks for positivity, the team can create `Quantity` to guarantee valid values upon construction.

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than zero");
        }
    }
}
~~~

Then behaviors accepting `Quantity` can rely on this foundational constraint. Value objects consolidate value rules and prevent repeated validation.

Another concept with its own identity and lifecycle may be an entity. For instance, `CreditApplication` has status, requester, submission time, review rounds, and an approval decision. It is not merely a record holding a few fields.

### 5.1. Names Must Reflect Real Concepts

If experts use the term "available credit limit," you can model `AvailableCreditLimit` instead of a double variable named `remaining`. If the business distinguishes "effective date" from "record creation date," use distinct named types to avoid mixing semantics.

Do not create value objects for every data type. Create them when a concept carries its own rules, units, formatting, or sufficiently important meaning.

## 6. Turning Conditions into Specifications

A **specification** expresses a condition that can be evaluated against an object or context. It answers the question "does this object satisfy the condition?"

Examples:

- Is the order eligible for free shipping?
- Is the application eligible for automatic approval?
- Is the contract still in effect on the transaction date?
- Is the customer allowed to buy on credit?

A specification helps name a complex condition and reuse it across multiple places sharing the same semantics.

~~~java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}

public final class EligibleForFreeShipping
        implements Specification<ShippingContext> {

    private final Money minimumOrderTotal;

    public EligibleForFreeShipping(Money minimumOrderTotal) {
        this.minimumOrderTotal = minimumOrderTotal;
    }

    @Override
    public boolean isSatisfiedBy(ShippingContext context) {
        return context.buyerSegment() == BuyerSegment.MEMBER
                && context.orderTotal().isAtLeast(minimumOrderTotal)
                && context.deliveryZone().supportsFreeShipping();
    }
}
~~~

The name `EligibleForFreeShipping` expresses a business condition. Readers can understand the meaning without decoding three comparisons.

### 6.1. Composing Specifications

Conditions can be combined with AND, OR, or NOT. For example, a customer is eligible when they are a member and the order meets the threshold, or when they have a corporate contract granting free shipping:

~~~text
(IsMember AND OrderTotalReachedThreshold)
OR
(HasFreeShippingContract)
~~~

Composite specifications can be built, but only when composition adds meaning and is reused or clarifies intent. For a simple one-off condition, a direct expression is often easier to read.

### 6.2. Specifications Differ from Validation

A specification typically expresses a domain condition evaluable across multiple contexts. Validation may simply check input format or completeness. For example, "is the postal code properly formatted" differs from "is the address inside a zone supported by the delivery service."

## 7. Turning Decisions into Policies

A specification indicates whether a condition is satisfied; a policy typically decides which action or outcome to apply based on one or more conditions.

For example, `CreditApprovalPolicy` might decide:

- The application is auto-approved.
- The application requires manual specialist review.
- The application requires senior approval.
- The application is rejected for failing minimum conditions.

~~~java
public enum CreditDecision {
    AUTO_APPROVED,
    MANUAL_REVIEW,
    SENIOR_APPROVAL_REQUIRED,
    REJECTED
}

public record CreditAssessment(
        CreditDecision decision,
        String reasonCode
) {}

public interface CreditApprovalPolicy {
    CreditAssessment assess(CreditApplicationFacts facts);
}
~~~

A policy can return a domain result type rather than a boolean. This helps explain the decision and assists the application layer in coordinating the next step.

### 7.1. Separate Input Data from the Policy

A policy should receive the facts required to make a decision. It should not load entities from a database itself or call specific external APIs. The application service can gather data via repositories/ports and pass an appropriate snapshot.

### 7.2. Policies Can Change Over Time

If a decision depends on a policy effective by date or contract, you must identify the effective time and version. An application evaluated under the submission date's policy should not be reinterpreted under a new policy if the business requires preserving historical outcomes.

You can store the policy version, effective date, or input snapshot required to explain the decision later.

## 8. Turning Multi-Object Behavior into a Domain Service

When a business operation is meaningful yet does not naturally belong to a specific entity or value object, a domain service may be the right place.

For example, pricing an order may depend on:

- Buyer segment.
- Order lines and quantities.
- Active price list.
- Promotional campaigns.
- Discount limits.

No single entity owns this entire operation. An `OrderPricingService` can take domain data, apply policies, and return a `PriceQuote`.

~~~java
public final class OrderPricingService {
    private final DiscountPolicy discountPolicy;

    public OrderPricingService(DiscountPolicy discountPolicy) {
        this.discountPolicy = discountPolicy;
    }

    public PriceQuote calculate(OrderPricingFacts facts) {
        Money subtotal = facts.lines().stream()
                .map(OrderLinePricing::lineTotal)
                .reduce(Money.zero(facts.currency()), Money::add);

        Money discount = discountPolicy.calculate(facts, subtotal);
        return new PriceQuote(subtotal, discount, subtotal.subtract(discount));
    }
}
~~~

A domain service represents a domain operation; a policy represents a decision rule used within that operation. Not every policy needs a wrapping domain service, and not every domain service needs a policy object.

## 9. Turning Processes into Explicit State Transitions

A business process is often described as a sequence of steps: create, submit, review, approve, activate. If the code only has a `status` field updated arbitrarily, the lifecycle becomes unclear and invalid state transitions slip through easily.

Model:

- Meaningful states.
- Events or commands triggering state transitions.
- Preconditions for transitioning.
- Permitted actors or roles.
- Effects of the state transition.
- Terminal states and resubmission capabilities.

Example lifecycle for `CreditApplication`:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: SubmitApplication
    Submitted --> UnderReview: StartReview
    UnderReview --> Approved: Approve
    UnderReview --> Rejected: Reject
    UnderReview --> MoreInformationRequired: RequestInformation
    MoreInformationRequired --> Submitted: Resubmit
    Approved --> Activated: ActivateCredit
    Rejected --> [*]
    Activated --> [*]
~~~

The diagram is illustrative. Actual states must reflect the organization's process and authorities. For example, `Suspended` or `Withdrawn` states may be needed if the business has those cases.

### 9.1. State Transitions Must Have Named Behaviors

Instead of allowing a status setter, provide behaviors such as `submit()`, `approve()`, `reject()`, `requestMoreInformation()`, or `activate()`. Each behavior checks the current state and required preconditions.

### 9.2. A State Machine Is Not Always a Framework

An entity can check states inside its own methods. Only bring in a state machine library when the number of states/transitions is complex enough, needs configuration, or requires tooling support. The goal is to clarify the lifecycle, not to introduce a framework.

## 10. Distinguishing Internal Processes from Cross-Context Workflows

A process can reside entirely within one aggregate or one bounded context. In that case, state transitions and an application service may suffice.

If a process spans multiple bounded contexts and involves waiting periods, retries, timeouts, or compensation, a Process Manager/Saga may be needed. A Process Manager persists coordination state and sends commands to participants; each participant still protects its own invariants.

Example account opening flow:

1. Identity verifies identity.
2. Risk assesses risk level.
3. Credit approves credit limit.
4. Account creates the account.
5. Notification sends notification.

The Process Manager tracks progress and coordinates the next step. It does not directly mutate the databases of Identity, Risk, or Credit.

Do not use a Process Manager for a short process that fits in a single transaction. Choose the mechanism based on actual scope and complexity.

## 11. Turning Occurred Events into Domain Events

When a business-meaningful behavior completes, a domain event can record that fact. Examples:

- `CreditApplicationSubmitted`.
- `CreditAssessmentCompleted`.
- `CreditApplicationApproved`.
- `CreditLimitActivated`.

Events allow other parts of the system to react without directly accessing the source aggregate. They also highlight key lifecycle milestones.

Events should be named for what happened, carry sufficient data for interpretation, and remain immutable once recorded. If an outcome changes, record a new compensating/adjustment event rather than mutating the old event.

Not every field change requires a domain event. Create events only when the occurrence is meaningful to the business or other components.

## 12. End-to-End Example: Credit Assessment Model

Suppose a business lets customers buy on credit. Initially, the system has a service:

~~~java
public boolean canBuyOnCredit(Customer customer, BigDecimal amount) {
    if (customer.getDebt().compareTo(customer.getLimit()) >= 0) {
        return false;
    }
    if (customer.getOverdueDays() > 30) {
        return false;
    }
    if (amount.compareTo(new BigDecimal("50000000")) > 0
            && !customer.isVip()) {
        return false;
    }
    return true;
}
~~~

This code contains several rules but does not tell us:

- How the remaining limit is calculated.
- Whether overdue debt includes disputed balances.
- Which currency the 50 million threshold applies to and whether it varies by contract.
- How VIP customers are defined.
- When ineligible, whether to reject or route to manual review.
- As of what point in time the decision is effective.

Through conversations with experts, the team discovers these concepts:

- `CreditProfile`: the customer's credit profile.
- `CreditExposure`: total credit obligations currently counted.
- `AvailableCreditLimit`: remaining available limit.
- `OverdueAccount`: overdue balance per accounting definition.
- `CreditStanding`: credit standing level.
- `CreditApprovalPolicy`: decision policy.
- `CreditAssessment`: assessment outcome with reason.
- `CreditApplication`: credit request with its own lifecycle.

The model can be organized as follows:

~~~mermaid
classDiagram
    class CreditApplication {
        +submit()
        +approve()
        +reject()
        +requestMoreInformation()
    }
    class CreditProfile {
        +customerId
        +creditStanding
    }
    class AvailableCreditLimit {
        +amount
        +currency
    }
    class CreditApprovalPolicy {
        +assess(facts)
    }
    class CreditAssessment {
        +decision
        +reasonCode
    }
    CreditApplication --> CreditProfile
    CreditProfile --> AvailableCreditLimit
    CreditApprovalPolicy --> CreditAssessment
~~~

The diagram shows only the main concepts, not a full class diagram. Relationships and aggregate boundaries must be confirmed according to how data is owned and changed.

### 12.1. Value Object Expressing the Limit

~~~java
public record AvailableCreditLimit(Money value) {
    public AvailableCreditLimit {
        Objects.requireNonNull(value);
        if (value.isNegative()) {
            throw new IllegalArgumentException(
                    "Available credit limit cannot be negative");
        }
    }
}
~~~

This type expresses a concrete concept and enforces a basic constraint. Rules for calculating the available limit may require a domain service or policy depending on the participating data.

### 12.2. Policy Returning a Decision with a Reason

~~~java
public final class CreditApprovalPolicy {
    public CreditAssessment assess(CreditFacts facts) {
        if (facts.hasDisqualifyingOverdueDebt()) {
            return CreditAssessment.rejected("OVERDUE_DEBT");
        }

        if (facts.availableLimit().isLessThan(facts.requestedAmount())) {
            return CreditAssessment.rejected("LIMIT_EXCEEDED");
        }

        if (facts.requiresSeniorApproval()) {
            return CreditAssessment.manualReview("HIGH_VALUE_REQUEST");
        }

        return CreditAssessment.autoApproved();
    }
}
~~~

This is a structural illustration, not a ready-to-use credit policy. Actual conditions, thresholds, and precedence must be confirmed with experts and versioned if they change over time.

### 12.3. Aggregate Managing Application Lifecycle

`CreditApplication` can verify status before accepting a decision:

~~~java
public void approve(CreditAssessment assessment, ActorId approver) {
    if (status != CreditApplicationStatus.UNDER_REVIEW) {
        throw new InvalidCreditApplicationTransition(status);
    }
    if (!assessment.isApprovable()) {
        throw new CreditAssessmentNotApprovableException();
    }
    this.decision = CreditDecision.APPROVED;
    this.approvedBy = approver;
    this.status = CreditApplicationStatus.APPROVED;
    recordEvent(new CreditApplicationApproved(id, approver));
}
~~~

The policy evaluates conditions; the aggregate protects the application lifecycle and invariants. The application service coordinates loading data, invoking the policy, and saving the aggregate. Each concept has its own responsibility.

## 13. Placing Rules in the Right Location

One of the hardest decisions in building a deep model is choosing where to put each rule. You can use this reference table:

| Responsibility Type | Question | Typically Suitable Place |
| --- | --- | --- |
| Basic value rule | Is this value valid on its own? | Value object |
| State change rule | Is this object allowed to transition states? | Entity/aggregate |
| Invariant within aggregate | Which objects must stay consistent together? | Aggregate root |
| Reusable condition | Does the candidate satisfy a condition? | Specification |
| Decision rule | Which policy produces the decision? | Policy/domain service |
| Behavior not belonging to one entity | Which concepts does this operation involve? | Domain service |
| Use case orchestration | How to load data, invoke domain behavior, manage transactions? | Application service |
| Long-running workflow | What step is next, who are we waiting on, how do timeouts work? | Process Manager/Saga |
| Technical integration | How to send HTTP, messages, or store files? | Infrastructure adapter |

This is a guide, not a rigid law. A policy can be implemented as a composition of specifications; a domain service can use value objects; an aggregate can record domain events.

## 14. Separating Policy from Configuration Data

Not every policy should be hard-coded as fixed numbers in code. Parameters such as discount thresholds, promotional durations, or segment limits may need to change over time.

The team should distinguish:

- **Rules:** how factors are combined to reach a decision.
- **Parameters:** values used by rules, such as a 10% threshold or 30 days.
- **Policy version:** a set of rules/parameters effective during a time period.
- **Change authority:** who can edit parameters and the approval process for changes.

A policy can accept parameters from validated configuration:

~~~java
public record CreditPolicyTerms(
        Money maximumAutoApprovalAmount,
        int maximumOverdueDays,
        LocalDate effectiveFrom,
        LocalDate effectiveTo,
        String version
) {}
~~~

Do not turn all rules into dynamic expression strings in a database without a clear need for a rule engine. Core rules require code review, versioning, testing, and auditing. Dynamic configuration must also be validated before use.

## 15. Making the Model Explainable

A business decision often needs to answer "why?". If a policy only returns a boolean, the system knows the decision but cannot explain it.

Instead of:

~~~java
boolean approved = policy.isEligible(facts);
~~~

you can return a result:

~~~java
public record PolicyDecision(
        DecisionOutcome outcome,
        List<DecisionReason> reasons,
        String policyVersion
) {}
~~~

This result can help:

- Display rejection reasons to users or staff.
- Support dispute handling.
- Record audit logs.
- Compare results across policy versions.
- Test boundary cases.

Store only necessary reasons and avoid exposing internal details or sensitive data inappropriate for the recipient.

## 16. Knowledge Crunching and Continuous Model Refinement

**Knowledge crunching** is the process where the development team and experts jointly explore, test, and refine domain understanding. A model should not be treated as a fixed blueprint created once and merely implemented.

A typical loop includes:

1. Pick a specific business process or problem.
2. Collect real examples and exception cases.
3. Identify terms, constraints, decisions, and states.
4. Propose a model and name concepts.
5. Discuss with experts to confirm or refute the understanding.
6. Write tests expressing the agreed rules.
7. Implement the model and observe it in operation.
8. Update the model as new knowledge is discovered.

### 16.1. Use Event Storming to Discover Processes

Event storming can help the team visualize domain events, commands, actors, policies, and related systems. From the event sequence, the team can uncover:

- Which step produces a business fact.
- Which decision triggers the next step.
- Who is responsible for an action.
- Which condition causes the flow to branch.
- Which aggregate or bounded context owns the data.

Event storming is a discovery and communication tool; it does not automatically produce the right domain model. Findings must be verified with experts and realized into appropriate concepts.

### 16.2. Find Concepts Through the Expert's Language

When an expert repeatedly uses a noun with distinct meaning, check whether it is an unmodeled domain concept. Examples: "available credit limit," "billing cutoff date," "underwriting round," "delivery batch," "credit standing."

When an expert uses a key verb, check whether it corresponds to a clear behavior: "reconcile," "allocate," "renew," "revoke," "suspend," "escalate for approval."

Not every noun needs a class and not every verb needs a service. The goal is to find concepts that carry distinct rules, identity, lifecycle, or communication value.

## 17. Testing to Reinforce the Model

A concept is only truly useful when the team can verify its behavior. Tests do not merely confirm that code runs; they document business understanding.

### 17.1. Testing Invariants

Examples:

- Cannot confirm an empty order.
- Cannot add a line item to a shipped order.
- Available credit limit cannot be negative.
- Cannot approve an already rejected application.

### 17.2. Testing Specifications and Policies

Use decision tables to test each condition and outcome. Include true, false, boundary, and inter-policy conflict cases.

### 17.3. Testing State Transitions

Test every permitted transition and verify rejection of invalid transitions. If multiple actors exist, test their respective permissions.

### 17.4. Testing Processes

If a process spans multiple contexts, test the happy path, timeouts, retries, duplicate events, late-arriving events, and compensation.

### 17.5. Testing in the Domain Language

Test names should describe business scenarios, for example:

- `shouldRejectCreditApplicationWhenOverdueDebtExceedsPolicy`
- `shouldRequireSeniorApprovalForHighValueRequest`
- `shouldNotConfirmAnEmptyOrder`
- `shouldReleaseReservationWhenPaymentIsDeclined`

Test names like `test1` or `checkStatus` do not preserve domain knowledge.

## 18. Avoiding Over-Modeling and Meaningless Abstractions

Making a model deep does not mean creating a class for every sentence in a business document. An overly abstract model can be harder to understand than the original conditional code.

Signs of over-modeling:

- A simple condition used once has multiple interfaces and implementations.
- Classes merely forward calls without adding meaning or protecting rules.
- Abstraction names are unrecognizable to domain experts.
- Every data field is wrapped in an object despite having no distinct semantics.
- Changing a small rule requires editing too many classes.
- Readers must jump across many files to understand a simple decision.

### 18.1. Keep Conditions Simple When They Truly Are Simple

If a rule is "quantity must be greater than 0" and has only one interpretation, validation inside `Quantity` may suffice. There is no need for `PositiveQuantityPolicy`, `QuantityEligibilitySpecification`, and `QuantityValidationManager` to coexist.

### 18.2. Split When There Are Distinct Meanings and Reasons to Change

If the free-shipping policy has multiple conditions, can be modified by operations, needs explainable outcomes, and has multiple versions over time, a policy object adds value. If it is just a stable, simple condition, an expression inside a domain method may be better.

### 18.3. Evaluate by Changeability

Ask: when the business changes, can the team pinpoint the right place to modify? Are there tests describing the rule? Does the change ripple into unrelated parts? If the answers improve after modeling, the abstraction has value.

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Modeling only nouns from the database | Misses business rules and decisions | Explore behavior, exceptions, and reasons |
| Scattering rules across controllers/services | Duplicated and conflicting rules | Place invariants, policies, and behavior in the right concepts |
| Using booleans for complex decisions | Cannot explain reasons or next branches | Return a result type with outcome/reasons |
| Putting all rules in one DomainService | Service becomes a dumping ground for all logic | Separate invariants, policies, specifications, and entity behavior |
| Turning every condition into a Specification | Excessive abstraction and poor readability | Split only when a condition has distinct semantics or is reused |
| Using setters to change status | Bypasses transitions and invariants | Provide behaviors like approve, cancel, activate |
| Placing domain rules in mappers or DTO validation | Other flows can bypass rules | Protect invariants in the domain model |
| Mixing parameters with policy rules | Unclear which changes require review/versioning | Separate policy logic, terms, and effective period |
| Not storing the applied policy version | Cannot explain historical decisions | Store policy version or required snapshot |
| Using Process Manager for short processes | Adds unnecessary complexity | Choose based on long-running coordination needs |
| Creating many classes just to apply patterns | Model becomes more complex than the business | Keep abstractions small and meaningful |
| Not validating terminology with experts | Code names fail to reflect ubiquitous language | Review model using examples and business questions |

## 20. Process for Bringing Constraints, Processes, and Policies into the Model

Teams can follow this sequence when evolving part of a domain model:

### Step 1: Pick an Important Decision or Process

Choose a frequent scenario, one with many exceptions, or one that causes errors if handled incorrectly. Do not try to model the entire domain at once.

### Step 2: Collect Real Examples

Record normal cases, boundary cases, rejected cases, and how staff handle cases manually. Confirm examples with experts.

### Step 3: Find Meaningful Nouns and Verbs

Highlight concepts, behaviors, states, and decisions. Cross-check against the bounded context's Ubiquitous Language.

### Step 4: Classify the Knowledge

Identify what is an invariant, validation, specification, policy, process, domain service, and fact/event. Document scope and ownership.

### Step 5: Choose Where to Place Responsibilities

Put value rules in value objects, invariants in aggregates, evaluable conditions in specifications, decisions in policies, and use case orchestration in the application layer.

### Step 6: Model States and Transitions

If there is a lifecycle, define states, transition behaviors, actors, preconditions, and terminal states. If the process spans contexts and is long-running, evaluate the need for a Process Manager.

### Step 7: Name and Check the Language

Read class/method names as a business sentence. Ask experts whether the names express the intended concepts and outcomes.

### Step 8: Write Tests from Examples

Turn decision tables and scenarios into tests. Include invalid conditions and conflict cases.

### Step 9: Deploy and Observe

Integrate the model into use cases, monitor rejected cases, manual-handling workflows, and discrepancies between expectations and operations.

### Step 10: Refine as New Knowledge Arrives

When new terms or rules emerge, update the model, tests, and documentation. Do not keep an abstraction merely because it took effort to write; the model must continue serving current understanding.

## 21. Practical Principles

When making constraints, processes, and policies explicit concepts, teams should remember:

- **Discover the business before designing classes.** Ask for reasons, exceptions, and how decisions are made.
- **Classify knowledge accurately.** Constraints, policies, specifications, and processes serve different purposes.
- **Keep invariants next to the state they protect.** The aggregate root controls changes within the aggregate.
- **Use value objects for rule-bearing value concepts.** Do not let generic numbers or strings carry too much implicit meaning.
- **Use specifications for named conditions.** Extract when a condition has distinct semantics or needs reuse.
- **Use policies for business decisions.** Return reasoned outcomes when explanations are needed.
- **Use domain services for behavior not naturally belonging to one entity.** Keep responsibilities focused and use domain types.
- **Model lifecycles via behavior.** Avoid arbitrary status updates through setters.
- **Use Process Managers only for long-running coordination.** Do not add them for a simple flow.
- **Record facts via domain events when meaningful.** Do not turn every technical mutation into an event.
- **Store policy versions when historical explanations are needed.** Past decisions must be understood under the rules that applied.
- **Test with business examples.** Tests are where agreed understanding is preserved.
- **Avoid over-modeling.** Abstractions must clarify the business or reduce ripple changes.
- **Refine continuously.** A model is the outcome of learning, not an immutable blueprint.

A deep domain model turns rules that once lived in spoken explanations, spreadsheets, and conditional branches into named concepts with clear responsibilities. Invariants protect state, specifications express conditions, policies explain decisions, state transitions clarify lifecycles, and processes coordinate long-running steps. When these concepts are discovered with experts, placed within the right boundaries, and tested with real examples, the domain model becomes an expression of the business that can evolve alongside organizational understanding.

## 22. Self-Check Questions

1. How does a deep domain model differ from a shallow model in its ability to express and protect the business?
2. Why can you not discover a domain model merely by looking at a database schema?
3. Which questions help uncover hidden rules in an approval process?
4. Distinguish invariant, specification, policy, and process using the credit example.
5. Why should invariants be protected at the aggregate root rather than only checked in a controller?
6. When should a concept become a value object versus an entity?
7. How does a specification differ from a policy? How might a policy use multiple specifications?
8. When should a domain service be used for a business operation?
9. How do state transitions prevent invalid status changes?
10. When does a process need a Process Manager instead of a simple application service or event handler?
11. Why might a policy decision need to store a reason code, version, and effective timestamp?
12. How do knowledge crunching and event storming support model evolution?
13. What signs indicate that a team is over-modeling?
14. Pick a process in your own business domain and identify the constraints, policies, states, domain events, and concepts to bring into the model.
