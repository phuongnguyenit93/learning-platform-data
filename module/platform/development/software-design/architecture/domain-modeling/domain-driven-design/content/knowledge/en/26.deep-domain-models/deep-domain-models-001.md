# Discovering Implicit Concepts from Repeated Rules and Exceptions

An initial domain model often starts with visible concepts such as Customer, Order, Product, or Subscription. As the domain is explored more deeply, the development team often encounters conditions repeated across multiple places: the same set of checks on status, duration, contract type, entitlements, or exceptions. If developers only keep adding `if` statements to services, the model gradually turns into a collection of scattered data fields and conditional branches.

In Domain-Driven Design (DDD), repeated rules and exceptions can be a sign of an unnamed domain concept. That concept might be a policy, a time period, an eligibility condition, a lifecycle, a classification, or a business decision. When modeled properly, it groups rules that share the same meaning into one place, helps domain experts and the development team share a common understanding of the concept, and makes the model express the rationale behind a decision.

This lesson uses a subscription cancellation flow to illustrate how to discover implicit concepts from repeated rules and exceptions, name them, choose an appropriate representation, and validate the model with domain experts. The policies in the example are solely for illustrating modeling techniques; actual rules must be confirmed with the business owner.

## Learning Objectives

After this lesson, you will be able to:

- Recognize repeated rules and exceptions that conceal a domain concept.
- Distinguish between code statement duplication and genuinely sharing the same business meaning.
- Discover terminology using examples, counterexamples, and questions for domain experts.
- Turn scattered groups of conditions into an appropriate Value Object, Policy, Specification, Domain Service, or state machine.
- Design a model that expresses both the decision and the reason for the decision.
- Place concepts in the right Aggregate and Bounded Context.
- Avoid premature abstraction or meaningless generic policy classes.
- Validate the model using decision tables, unit tests, and business examples.
- Recognize when a model is deep enough to simplify how the business is expressed.

## 1. What Is an Implicit Concept?

An implicit concept is a business idea that influences multiple decisions but is not yet explicitly represented in the model or the ubiquitous language.

It often shows up as:

- Multiple services checking the same group of conditions.
- Several exception branches repeated by contract type, customer, or timing.
- Multiple primitive fields having to be combined to form a single meaning.
- A group of statuses and transitions handled in scattered places.
- A decision that takes several sentences to explain, yet in code is reduced to a single boolean.
- Domain experts regularly using one term to describe several related rules, while the code has no corresponding concept.

For example, a subscription system might check:

- Whether the subscription is on a trial or paid.
- Whether the customer is on a monthly plan, an annual plan, or an enterprise contract.
- Whether the cancellation request was submitted before or after the renewal date.
- Whether it is within the cancellation notice period.
- Whether a refund is granted for the unused portion of the service.
- Whether cancellation takes effect immediately or at the end of the billing cycle.

If these checks appear across controllers, billing services, support tools, and batch jobs, the system may be missing a concept such as **Cancellation Terms** or **Cancellation Policy**.

An implicit concept does not necessarily become a new Entity. It could be a Value Object, a policy, a state transition rule, or a Domain Service. The goal is to find the right business meaning, not to increase the number of classes.

## 2. Signals from Repeated Rules and Exceptions

Seeing two similar pieces of code does not automatically mean you must create an abstraction. What matters is whether those pieces of code share the same business reason and change for the same reasons.

### The Same Rule Appearing in Multiple Places

For example:

```java
// SubscriptionController
if (subscription.isTrial()
        || subscription.planType() == PlanType.MONTHLY) {
    // cancel now or at period end
}

// BillingService
if (subscription.isTrial()
        || subscription.planType() == PlanType.MONTHLY) {
    // calculate refund
}

// SupportCancellationTool
if (subscription.isTrial()
        || subscription.planType() == PlanType.MONTHLY) {
    // show available cancellation option
}
```

The code looks similar, but there is not yet enough evidence to know whether all three places express the same rule. One place may decide when service ends; another calculates the refund amount; the third determines what options a support agent has. You need to ask whether they use the same policy or merely happen to check the same two fields.

### Exceptions Continuously Added

A stronger signal is when every new customer type or contract type requires modifying multiple `if` branches at the same time:

- Trial plans can be cancelled immediately.
- Monthly plans end at the close of the paid cycle.
- Annual plans have a review window after renewal.
- Enterprise contracts require advance notice.
- Some contracts have separately approved special terms.

When exceptions appear frequently, the question is no longer "where do we add another `if`?" but "what concept or policy is governing these cases?"

### Booleans and Primitives Carrying Too Much Meaning

Fields like `isTrial`, `isEnterprise`, `daysSinceRenewal`, `hasRefund`, and `cancelImmediately` can be signs that the model does not yet express enough concepts.

For instance, a boolean `cancelImmediately` does not explain why cancellation is immediate, from what point in time it takes effect, who is allowed to choose it, or whether a refund is needed. A clearly structured `CancellationDecision` expresses much more information.

### A Rule Requires Many Facts to Explain

If a domain expert has to say "when the customer is on an annual plan, if the request is submitted within the period after renewal and the contract is not in the exception group...", they may be describing a named window or term.

Listen for the nouns and phrases experts use regularly: notice period, renewal period, review window, effective date, refund entitlement, special terms. Those phrases can lead to specific Value Objects or Policies.

## 3. Discovering Concepts Through Examples and Counterexamples

Do not start by picking a design pattern. Start by collecting real-world scenarios and understanding the reason behind each decision.

### Building a Scenario Table

Suppose a domain expert describes an illustrative subscription cancellation policy as follows:

| Scenario | Effective Cancellation Time | Refund | Reason |
| --- | --- | --- | --- |
| On trial | Immediately when request is accepted | No refund for uncollected charges | Trial can be stopped immediately |
| Paid monthly plan | End of current cycle | No refund for remaining cycle | Usage right has been granted for the cycle |
| Annual plan within post-renewal window | Immediately after acceptance | Unused portion may be refunded per terms | Has a dedicated review period |
| Enterprise contract | After notice period | Per contract terms | Requires time for service transition |
| Contract with approved exception | Per approved decision | Per approved decision | Custom terms have an owner |

This table is not the final model. It is a tool to uncover ambiguities.

### Asking About Reasons, Boundaries, and Exceptions

For each row, ask the domain expert:

- Why is this case handled differently?
- Who has the authority to approve an exception?
- Which event starts the period: sign-up date, activation date, or renewal date?
- Is the final day included?
- Is the cancellation timestamp when the request is received or when the cycle ends?
- If a request arrives exactly on the boundary, which rule applies?
- If the customer switches plans mid-cycle, which terms are in effect?
- Do terms change over time?
- Do we need to store the policy version used for past decisions?

The answers help uncover concepts such as Billing Period, Renewal Window, Notice Period, Refund Entitlement, and Approved Exception.

### Finding Counterexamples

A model that only explains the happy path is not enough. Look for cases that look similar yet yield different outcomes:

- Two customers on the same annual plan, where one just renewed and the other is past the review window.
- Two requests submitted on the same day, where one arrives before the cutoff time in the contract's time zone.
- A trial subscription that has already converted to a paid plan.
- An enterprise contract with an addendum modifying the notice period.
- A cancellation request that is accepted while the refund is pending review.

Counterexamples pinpoint exactly which condition makes the difference. Without counterexamples, the development team easily lumps cases with different meanings into a single shared abstraction.

## 4. From Scattered Conditions to the Cancellation Terms Concept

After collecting scenarios, you may notice that many decisions rely on a related group of terms:

- Contract type.
- Notice period.
- Post-renewal review window.
- Effective time.
- Refund rule.
- Applied terms version.

This group can be modeled as **Cancellation Terms**. It is a concept with its own structure and meaning, rather than a collection of disconnected fields.

For example:

```java
public record CancellationTerms(
    PlanKind planKind,
    NoticePeriod noticePeriod,
    RenewalReviewWindow renewalReviewWindow,
    RefundRule refundRule,
    ZoneId contractTimeZone,
    int policyVersion
) {}

public enum RefundRule {
    NO_REFUND,
    UNUSED_SERVICE,
    CONTRACT_DEFINED
}
```

The component types also express domain meaning:

```java
public record NoticePeriod(Period value) {
    public NoticePeriod {
        if (value.isNegative()) {
            throw new IllegalArgumentException(
                "Notice period cannot be negative"
            );
        }
    }

    public Instant effectiveAt(Instant requestedAt, ZoneId contractZone) {
        return requestedAt.atZone(contractZone)
            .plus(value)
            .toInstant();
    }
}

public record RenewalReviewWindow(Duration value) {
    public RenewalReviewWindow {
        if (value.isNegative()) {
            throw new IllegalArgumentException(
                "Review window cannot be negative"
            );
        }
    }

    public boolean contains(Instant renewedAt, Instant requestedAt) {
        Instant windowEndsAt = renewedAt.plus(value);
        return !requestedAt.isBefore(renewedAt)
            && requestedAt.isBefore(windowEndsAt);
    }
}
```

Instead of passing `int noticeDays`, `long reviewHours`, and a `String timezone` across many methods, the model clearly states that these are a notice period, a review window, and a contract time zone.

Value Objects should be immutable and protect their own validity invariants. However, do not create wrappers for every primitive if it carries no domain meaning or has no rule to enforce.

### New Concepts Can Change the Language

After modeling, conversations can shift from:

"Enterprise plans add 30 days, unless the customer has an exception."

to:

"This subscription applies the Notice Period from the contract's Cancellation Terms; exception cases must have an Approved Cancellation Exception."

The second phrasing makes the concepts and responsibilities clearer. It helps experts verify whether the model captures the intended meaning.

## 5. Modeling Decisions with a Policy

Cancellation Terms describe the terms. Yet the use case still needs to decide how to apply those terms to a specific subscription and request.

This is where a **Policy** can fit. A Policy represents a named decision rule or strategy in the domain language.

A policy can return a complete decision:

```java
public record CancellationRequest(
    Instant requestedAt,
    CancellationReason reason,
    UserId requestedBy
) {}

public sealed interface CancellationDecision
    permits CancellationApproved, CancellationDenied {}

public record CancellationApproved(
    Instant effectiveAt,
    Money refundAmount,
    String reasonCode,
    int policyVersion
) implements CancellationDecision {}

public record CancellationDenied(
    String reasonCode,
    int policyVersion
) implements CancellationDecision {}
```

Policy contract:

```java
public interface CancellationPolicy {
    CancellationDecision decide(
        Subscription subscription,
        CancellationRequest request
    );
}

public interface RefundCalculator {
    Money unusedAmount(
        Subscription subscription,
        Instant requestedAt,
        CancellationTerms terms
    );
}
```

An illustrative implementation:

```java
public final class StandardCancellationPolicy
        implements CancellationPolicy {

    private final RefundCalculator refunds;

    public StandardCancellationPolicy(
        RefundCalculator refunds
    ) {
        this.refunds = refunds;
    }

    @Override
    public CancellationDecision decide(
        Subscription subscription,
        CancellationRequest request
    ) {
        CancellationTerms terms = subscription.cancellationTerms();
        if (!subscription.isActive()) {
            return rejected(
                "SUBSCRIPTION_NOT_ACTIVE",
                terms.policyVersion()
            );
        }

        if (subscription.isTrialAt(request.requestedAt())) {
            return accepted(
                request.requestedAt(),
                Money.zero(subscription.currency()),
                terms.policyVersion(),
                "TRIAL_CANCELS_IMMEDIATELY"
            );
        }

        if (terms.renewalReviewWindow().contains(
                subscription.lastRenewalAt(),
                request.requestedAt())) {
            Money refund = refunds.unusedAmount(
                subscription,
                request.requestedAt(),
                terms
            );

            return accepted(
                request.requestedAt(),
                refund,
                terms.policyVersion(),
                "WITHIN_RENEWAL_REVIEW_WINDOW"
            );
        }

        if (terms.planKind() == PlanKind.ENTERPRISE) {
            Instant effectiveAt = terms.noticePeriod()
                .effectiveAt(request.requestedAt(),
                             terms.contractTimeZone());

            return accepted(
                effectiveAt,
                Money.zero(subscription.currency()),
                terms.policyVersion(),
                "NOTICE_PERIOD_APPLIES"
            );
        }

        return accepted(
            subscription.currentPeriodEndsAt(),
            Money.zero(subscription.currency()),
            terms.policyVersion(),
            "END_OF_PAID_PERIOD"
        );
    }

    private CancellationDecision rejected(String code, int version) {
        return new CancellationDenied(code, version);
    }

    private CancellationDecision accepted(
        Instant effectiveAt,
        Money refund,
        int version,
        String code
    ) {
        return new CancellationApproved(effectiveAt, refund, code, version);
    }
}
```

This code illustrates the structure; time and refund calculation functions must be implemented according to actual business policy. In production, you should not hard-code every plan kind in a single class if terms can be configured, change independently, or are owned by different business groups.

### Why Does a Policy Return a Decision Instead of a Boolean?

A `canCancel()` method only answers yes or no. Yet the business needs to know more:

- When does cancellation take effect?
- Is there any refund?
- Which terms were applied?
- Why was the request accepted or rejected?
- Which policy version produced the result?

`CancellationDecision` captures a meaningful result, helping the application layer execute the right next step and helping audits explain the decision.

## 6. Distinguishing Policy, Specification, and Domain Service

These patterns can participate together in modeling, yet they answer different questions.

| Pattern | Primary Question | Typical Result |
| --- | --- | --- |
| Value Object | What meaning and rules does this concept or value carry? | An immutable value, e.g., NoticePeriod |
| Policy | According to which rules should a decision be made? | Decision, terms, or chosen action |
| Specification | Does the object satisfy a specific condition? | true/false, composable |
| Domain Service | Which domain behavior coordinates multiple objects and does not naturally belong to one Entity? | Domain result or state change |
| State Machine | Which state transitions are allowed from one state to another? | Valid transition or rejection |

### When to Use a Specification?

If a condition is named and can be reused independently, a Specification may fit:

```java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}

public final class WithinRenewalReviewWindow
        implements Specification<Subscription> {

    private final Clock clock;

    public WithinRenewalReviewWindow(Clock clock) {
        this.clock = clock;
    }

    @Override
    public boolean isSatisfiedBy(Subscription subscription) {
        return subscription.cancellationTerms()
            .renewalReviewWindow()
            .contains(subscription.lastRenewalAt(), clock.instant());
    }
}
```

A Specification answers a single question. It does not necessarily calculate a refund, pick an effective date, or decide the next step. If code starts chaining dozens of specifications into a complex policy without clear domain language, re-evaluate the abstraction.

### When to Use a Domain Service?

If computing a decision requires coordinating Subscription, billing schedule, contract terms, and transaction history, a Domain Service may fit. It should still use named domain concepts rather than turning into a utility class containing generic `if` helpers.

### When to Use a State Machine?

If exceptions relate to states and transitions, model the lifecycle rather than merely adding conditions to a policy.

For example:

```mermaid
stateDiagram-v2
    [*] --> TRIAL
    TRIAL --> CANCELLED: cancel immediately
    TRIAL --> ACTIVE: convert to paid
    ACTIVE --> CANCELLATION_SCHEDULED: request accepted
    CANCELLATION_SCHEDULED --> CANCELLED: effective date reached
    ACTIVE --> SUSPENDED: payment failure
    SUSPENDED --> ACTIVE: payment recovered
    SUSPENDED --> CANCELLED: cancellation accepted
```

A state machine helps answer which state transitions are permitted. Policy decides the terms and timing; Aggregate protects the transition. All three should not simultaneously own the same rule in conflicting ways.

## 7. Placing Concepts in the Right Aggregate and Bounded Context

When an implicit concept is discovered, you must determine who owns it.

In the Subscription Context:

- Subscription owns the subscription lifecycle.
- Cancellation Terms define the applicable cancellation terms.
- Cancellation Policy decides timing and outcome according to the terms.
- The Subscription Aggregate protects transitions to `CANCELLATION_SCHEDULED` or `CANCELLED`.

The Billing Context may have its own Refund Policy to decide how to execute the refund. Even though both contexts use the word "refund," the rules and meanings can differ. Subscription decides contractual entitlement; Billing executes and records the refund transaction.

You should not create a `UniversalPolicy` or a shared domain library just because two contexts have similarly named fields. Share terminology as needed via an Integration Contract, while letting each context keep its own model and decision authority.

### A Concept Can Be an Entity, Value Object, or Policy Depending on Lifecycle

- If terms have identity, modification history, and are managed independently, they may be a separate Entity or Aggregate.
- If terms are an immutable set of values attached to a contract, they may be a Value Object.
- If the concept describes how to make a decision, it may be a Policy.
- If it only represents an eligibility/ineligibility condition, it may be a Specification.

Do not decide the object type based solely on its name. Ask whether it has identity, who changes it, what its lifecycle looks like, and which invariants must be protected.

## 8. Preserving the Policy Version That Produced a Decision

A rule can change over time. For example, the Notice Period for new contracts is 30 days, while older contracts have 45 days. If the system only reads current configuration when processing an old request, it may apply the wrong terms.

There are two common approaches:

- Store a snapshot of the effective terms on the Subscription/Contract at signing or activation.
- Store `policyVersion` and sufficient references to reconstruct the exact policy that was applied.

A decision should include explanatory data:

- `subscriptionId`.
- `requestedAt`.
- `effectiveAt`.
- `policyVersion`.
- `reasonCode`.
- refund decision/reference.
- actor or request source.
- timestamp when the decision was recorded.

The request timestamp should be recorded by the application layer from a trusted `Clock` and passed into the domain request; do not blindly trust an arbitrary client-supplied timestamp. If terms take effect by calendar date, distinguish the business date from the system recording timestamp. Do not use `LocalDate.now()` or the server's default timezone for all contracts. Use an injected `Clock` for testing and determine the timezone from the terms.

### Time Windows Need Defined Boundaries

A window from time A to B should clearly specify whether B is included. You can use a half-open interval `[A, B)` so that an instant belongs to only one interval, avoiding two policies applying at the boundary.

```java
public record TimeWindow(Instant startsAt, Instant endsAt) {
    public TimeWindow {
        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("Invalid time window");
        }
    }

    public boolean contains(Instant instant) {
        return !instant.isBefore(startsAt)
            && instant.isBefore(endsAt);
    }
}
```

Time rules must be confirmed with domain experts, especially when contracts use calendar dates, local timezones, holidays, or billing cutoff times.

## 9. From a Shallow Model to a Deep Model

A shallow model often mirrors data while leaving critical rules in external services:

```java
public void cancel(Subscription subscription, Instant now) {
    if (subscription.status() != ACTIVE) {
        throw new IllegalStateException();
    }

    if (subscription.isTrial()) {
        subscription.setStatus(CANCELLED);
    } else if (subscription.planType() == ENTERPRISE) {
        subscription.setCancellationDate(now.plus(30, DAYS));
        subscription.setStatus(CANCELLATION_SCHEDULED);
    } else if (subscription.planType() == ANNUAL
            && daysSinceRenewal(subscription, now) <= 14) {
        subscription.setStatus(CANCELLED);
        refundService.refundUnusedPeriod(subscription);
    } else {
        subscription.setCancellationDate(
            subscription.currentPeriodEndsAt()
        );
        subscription.setStatus(CANCELLATION_SCHEDULED);
    }
}
```

This code mixes multiple decisions: cancellation eligibility, effective time, status, refunds, and payment integration. As more exceptions arrive, the method keeps growing and becomes hard to test.

A deep model clarifies the concepts:

```java
CancellationDecision decision =
    cancellationPolicy.decide(subscription, request);

if (decision instanceof CancellationDenied denied) {
    return CancellationRejected.of(denied.reasonCode());
}

CancellationApproved approved = (CancellationApproved) decision;
subscription.scheduleCancellation(approved);

repository.save(subscription);
```

The application layer orchestrates; the Policy expresses how decisions are made; the Subscription Aggregate protects the transition. Executing the refund can become a command or event sent to Billing after the decision is committed, following the appropriate workflow.

A deep model does not necessarily have more classes. It is deep when a single call expresses rich domain meaning and important rules sit in the right place.

## 10. Using Exceptions to Find Concepts, Not to Duplicate `if` Branches

Exceptions often reveal an unmodeled dimension of classification. For example, "enterprise contracts are handled differently" may indicate the system needs a Contract Terms concept. Yet you should not create a subclass for every special customer if the exception is merely approved data.

Classify exceptions:

- **Stable differences by business type:** may be a policy type or strategy.
- **Differences by contract data:** may be a Value Object/Entity holding terms.
- **Differences by state:** may be a state transition or invariant.
- **Approved exceptions:** may be an Approved Exception with identity, approver, reason, and expiration.
- **Differences by timing:** may be a Time Window, Effective Date, or Temporal Policy.
- **Differences by event source:** may be rules handling commands from different actors.

An exception should become a separate concept only when its meaning, owner, and lifecycle are sufficiently clear. Otherwise, it may simply be a parameter or condition of the existing policy.

## 11. Validating Concepts with Domain Experts

After creating the model, return to the original scenarios and ask experts to confirm:

- Does the name Cancellation Terms match how they refer to the terms?
- Does Notice Period mean the same thing for monthly and enterprise contracts?
- When does the Renewal Review Window start?
- Does the Refund Rule belong to the cancellation decision or the Billing process?
- Who is authorized to approve an Approved Exception?
- When a policy changes, do existing contracts retain the old terms?
- Are there any cases in the example table that the model cannot yet explain?

If experts have to re-explain things using terms completely different from the model, the team may be imposing technical names rather than discovering the domain language.

A good model makes conversations shorter and more precise. Experts can say "this subscription is within its Notice Period" or "the request is outside the Renewal Review Window," and developers understand the corresponding decision and state.

## 12. Testing Rules and Exceptions

Rules discovered from examples should become test cases. A decision table helps ensure no branches are missed:

| Plan | Status | Request Time | Expected Outcome |
| --- | --- | --- | --- |
| Trial | TRIAL | Before trial end | Cancel immediately |
| Monthly | ACTIVE | Within paid period | Cancel at end of period |
| Annual | ACTIVE | Within renewal window | Apply refund rule |
| Annual | ACTIVE | Outside renewal window | Cancel per end-of-period terms |
| Enterprise | ACTIVE | Any valid time | Apply notice period |
| Any | CANCELLED | After already cancelled | Reject or return idempotent result per use case |

Example test for a time window:

```java
class TimeWindowTest {
    @Test
    void includesStartButExcludesEnd() {
        Instant start = Instant.parse("2026-01-01T00:00:00Z");
        Instant end = Instant.parse("2026-01-15T00:00:00Z");
        TimeWindow window = new TimeWindow(start, end);

        assertTrue(window.contains(start));
        assertTrue(window.contains(
            Instant.parse("2026-01-14T23:59:59Z")
        ));
        assertFalse(window.contains(end));
    }
}
```

Useful test categories:

- **Example-based tests:** verify each agreed scenario and exception.
- **Boundary tests:** instants right before, exactly at, and right after a boundary.
- **Property-based tests:** properties that always hold, e.g., `effectiveAt` is never earlier than `requestedAt` if policy requires.
- **Aggregate tests:** status cannot transition to `CANCELLED` when the transition is disallowed.
- **Policy tests:** same input and same policy version produce the same decision.
- **Contract tests:** integration outcomes and error codes are published accurately.
- **Regression tests:** legacy exceptions retain expected behavior after adding a new policy.

Tests do not replace confirming rules with experts. A test can cement a misunderstanding if the initial example was wrong.

## 13. Common Mistakes

- **Creating abstractions just because code looks duplicated:** two identical conditional snippets may carry different business meanings.
- **Naming concepts after code structure:** names like `ConditionGroup2` or `CommonValidator` do not help experts understand the model.
- **Using a boolean for a multi-dimensional decision:** `canCancel` does not state effective time, refund, or reason.
- **Leaving all rules in Application Services:** Aggregates and Policies lose their protective role, and rules are easily bypassed by other callers.
- **Creating a God Policy:** one class handling every contract type and every exception becomes a tangled hub that is hard to change.
- **Creating subclasses for each data exception:** contract-specific terms may fit better as a Value Object or versioned configuration.
- **Using Specification for every `if`:** not every condition needs its own class.
- **Confusing Policy with Specification:** Specification checks a condition; Policy can make decisions and return richer outcomes.
- **Ignoring time and timezones:** a rule with the right date but wrong timezone can produce wrong decisions.
- **Not storing the policy version:** makes it hard to explain why the same request produced different outcomes at two different times.
- **Using one shared model across all Bounded Contexts:** the same word "Cancellation" can carry different meanings in Subscription, Billing, and Support.
- **Modeling too early:** creating a rigid abstraction before having enough examples and counterexamples makes the model hard to evolve.

## 14. Process for Discovering and Deepening the Model

When you see repeated rules or exceptions, follow this sequence:

1. **Collect real scenarios.** Record success, failure, and exception examples.
2. **Group by business reason.** Distinguish similar-looking code from decisions sharing the same meaning.
3. **Find the expert's terminology.** Ask what they call the rule, duration, terms, or decision.
4. **Find counterexamples.** Pinpoint the boundary causing two similar cases to produce different outcomes.
5. **Identify the owner.** Clarify which Aggregate and Bounded Context hold responsibility.
6. **Choose the model form.** Value Object for meaningful values; Policy for decisions; Specification for conditions; Domain Service for coordinating behavior; state machine for lifecycles.
7. **Name using domain language.** Names must be understood by both experts and developers.
8. **Write a decision table.** List inputs, conditions, outcomes, reasons, and timing.
9. **Validate with experts.** Walk through both examples and counterexamples.
10. **Bring rules into the model.** Ensure callers cannot bypass invariants.
11. **Write tests and observe.** Test boundaries, policy versions, and exceptions.
12. **Adjust as new understanding emerges.** A domain model evolves through discovery, not as a one-time fixed blueprint.

Review checklist:

- [ ] Are there repeated rules or exceptions sharing the same business meaning?
- [ ] Have they been confirmed with examples and counterexamples?
- [ ] Does the new concept have a name in the expert's language?
- [ ] Are ownership and Bounded Context clearly defined?
- [ ] Does the chosen model form match identity, lifecycle, and responsibilities?
- [ ] Are rules free from duplication across multiple application services?
- [ ] Can decisions be explained using reason codes and policy versions?
- [ ] Do time rules have clear boundaries and timezones?
- [ ] Does the Aggregate protect transitions and invariants?
- [ ] Are there tests for exceptions and boundary times?
- [ ] Does the model simplify how the business is expressed?
- [ ] Have you avoided creating abstractions merely to make code look uniform?

## Conclusion

Repeated rules and exceptions are often clues pointing to an unnamed domain concept. Use real scenarios, counterexamples, and conversations with experts to uncover meaning before choosing an implementation form. A group of conditions may become a Value Object, Policy, Specification, Domain Service, or state machine depending on the question it answers and the lifecycle it owns.

A deep model is not measured by the number of classes or patterns. It is recognized by its ability to clearly express business decisions, keep rules in the right Aggregate/Bounded Context, and give exceptions names, reasons, and tests. When code shifts from scattered `if` branches to concepts that experts actually use, the model becomes a tool for understanding and evolving the business more safely.
