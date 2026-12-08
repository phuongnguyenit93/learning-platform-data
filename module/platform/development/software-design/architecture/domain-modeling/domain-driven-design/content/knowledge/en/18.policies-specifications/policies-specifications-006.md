# Expressing Rejection Reasons Instead of Returning Only a Boolean

In Domain-Driven Design (DDD), many business decisions require more than a simple "yes" or "no." When a request is rejected, users, application services, or downstream workflows often need to know **why the decision was denied** so they can fix input data, choose the next action, explain the outcome, or record an audit trail.

A method returning only `boolean` can suffice for a simple internal check. However, when the outcome represents a meaningful business decision—such as credit approval, promotion eligibility, order confirmation, or refund authorization—returning only `true`/`false` discards critical information.

The principle is to **represent outcomes and rejection reasons with a semantically meaningful data type**. Reserve booleans for questions that genuinely only need true/false; use structured results whenever callers need to understand, act on, or present the reasons.

## 1. Limitations of Boolean Results

### 1.1. Booleans Report the Outcome Without Explaining the Decision

Example:

~~~java
public boolean canApprove(CreditRequest request) {
    return request.amount().compareTo(availableCredit) <= 0
        && !accountBlocked
        && customerIsVerified;
}
~~~

When this method returns `false`, the caller does not know:

- Did the requested amount exceed the credit limit?
- Is the account blocked?
- Has the customer not completed verification?
- Did multiple conditions fail simultaneously?
- Which condition can the user fix?
- Does this need manual review by staff?

Callers often end up re-running each check elsewhere just to construct an error message. That duplicates rules and risks divergence between where the decision is made and where it is explained.

### 1.2. Booleans Encourage Guessing the Cause

~~~java
if (!policy.canApprove(request)) {
    if (request.amount().compareTo(availableCredit) > 0) {
        showMessage("Over credit limit");
    } else if (accountBlocked) {
        showMessage("Account is blocked");
    } else {
        showMessage("Not eligible");
    }
}
~~~

The presentation code is re-implementing the policy's logic. If the policy changes check order or adds a new condition, displayed messages may no longer match the actual decision.

A single source of truth should evaluate conditions and produce reasons. The application layer should simply forward that outcome to the UI, API, or next workflow step.

### 1.3. Booleans Cannot Express Multiple Outcome Types

In business workflows, outcomes may include:

- Approved.
- Rejected for one specific reason.
- Rejected for multiple independent reasons.
- Undetermined due to missing data.
- Requires review by an authorized person.
- Request conflicts with current state.

Not all of these cases should collapse into `false`. For example, "insufficient credit limit" is a conclusive business decision; "credit check service unreachable" is a technical error preventing the system from reaching a conclusion.

## 2. When Is a Boolean Still Appropriate?

There is no need to replace every boolean with a complex Result hierarchy. A boolean remains appropriate when:

- The question only drives an internal control branch.
- Callers do not need explanations or distinct handling by cause.
- The condition is a simple, stable predicate with no dedicated rejection semantics.
- The outcome is not displayed to users or logged as a business decision.

Examples:

~~~java
public boolean isEmpty() {
    return lines.isEmpty();
}

public boolean contains(ProductId productId) {
    return lines.stream()
        .anyMatch(line -> line.productId().equals(productId));
}
~~~

These are simple property checks or queries. Callers only need true or false.

By contrast, if `canRefund()` decides whether a refund is permitted and the UI must show why it was denied, consider a method like `evaluateRefund()` returning a semantically rich result.

## 3. Representing Decisions with Semantic Result Types

### 3.1. Separating Accepted and Rejected Outcomes

A result type can explicitly model both branches:

- **Accepted / Approved:** the request is approved.
- **Rejected / Denied:** the request is rejected with at least one reason.

Example using Java sealed interfaces and records:

This example uses sealed interfaces, which require Java 17 or newer; records became a standard feature in Java 16.

~~~java
public final class CreditApprovalPolicy {

    public Decision evaluate(
            CreditRequest request,
            CreditProfile profile) {

        List<RejectionReason> reasons = new ArrayList<>();

        if (profile.isBlocked()) {
            reasons.add(new RejectionReason(
                RejectionCode.ACCOUNT_BLOCKED,
                Map.of()
            ));
        }

        if (request.amount().compareTo(profile.availableCredit()) > 0) {
            reasons.add(new RejectionReason(
                RejectionCode.CREDIT_LIMIT_EXCEEDED,
                Map.of(
                    "requested", request.amount().toPlainString(),
                    "available", profile.availableCredit().toPlainString()
                )
            ));
        }

        if (reasons.isEmpty()) {
            return new Approved();
        }
        return new Rejected(reasons);
    }

    public sealed interface Decision
            permits Approved, Rejected {
    }

    public record Approved() implements Decision {
    }

    public record Rejected(
            List<RejectionReason> reasons
    ) implements Decision {
        public Rejected {
            reasons = List.copyOf(reasons);
            if (reasons.isEmpty()) {
                throw new IllegalArgumentException(
                    "A rejection must have at least one reason"
                );
            }
        }
    }

    public record RejectionReason(
            RejectionCode code,
            Map<String, String> parameters
    ) {
        public RejectionReason {
            Objects.requireNonNull(code);
            parameters = Map.copyOf(parameters);
        }
    }

    public enum RejectionCode {
        ACCOUNT_BLOCKED,
        CREDIT_LIMIT_EXCEEDED,
        ORDER_ALREADY_COMPLETED
    }
}
~~~

This example assumes `request` and `profile` are already validated, share the same currency, and expose the corresponding accessors. The key point is that the policy produces both the decision and its reasons right where the rules are evaluated.

### 3.2. Avoid Contradictory Result States

A weak design might use:

~~~java
public record Decision(
    boolean approved,
    String rejectionReason
) {}
~~~

This type permits nonsensical combinations:

- `approved = true` yet `rejectionReason` is non-empty.
- `approved = false` yet `rejectionReason` is null or empty.
- `approved = false` yet the reason is an arbitrary string with no stable code.

Sealed types or distinct types such as `Approved` and `Rejected` make valid states explicit. The `Rejected` constructor can guarantee at least one reason is always present.

If using a single record, add validation and typing to eliminate invalid combinations. However, when the two branches have clearly different structures, distinct result types are usually easier to read.

### 3.3. Using Result/Either When Both Success and Failure Carry Data

Some codebases use general types such as `Result<T, E>` or `Either<E, T>`:

- `T` represents the success value.
- `E` represents the error or failure reason.

Conceptual example:

~~~text
Result<ApprovedCredit, Rejection>

Success(ApprovedCredit)
Failure(Rejection)
~~~

This type is helpful when an operation returns either a success payload or a structured failure outcome. Still, clarify whether `Failure` means a business rejection, a validation error, or a technical failure. Avoid using one vague `Error` type for every situation.

If a project does not already use a `Result/Either` library, do not add a dependency solely for this pattern. A sealed interface, record, or small result class is often enough.

## 4. Modeling Rejection Reasons

### 4.1. Use Stable Reason Codes

Rejection reasons should have stable identifiers, such as:

| Code | Business Meaning | Possible Action |
|---|---|---|
| `ACCOUNT_BLOCKED` | Account is not eligible to transact | Contact support if permitted |
| `CREDIT_LIMIT_EXCEEDED` | Requested amount exceeds available credit | Lower the amount or request a limit increase |
| `CUSTOMER_NOT_VERIFIED` | Profile verification is incomplete | Complete verification process |
| `PROMOTION_EXPIRED` | Promotion is no longer effective | Select an active promotion |
| `MINIMUM_ORDER_NOT_MET` | Order is below minimum value | Add eligible items |
| `REFUND_WINDOW_CLOSED` | Request is outside the refund period | Contact support if policy permits exceptions |

Reason codes let other layers branch by code instead of comparing message strings. They also support analytics, tracking policy changes, and keeping contracts stable.

### 4.2. Separate Reason Codes from Display Messages

Do not embed translated UI sentences directly in the domain model:

~~~java
new RejectionReason("You have exceeded your credit limit");
~~~

Such messages depend on language, communication channel, and product copywriting. The domain should return a code with the necessary parameters:

~~~java
new RejectionReason(
    RejectionCode.CREDIT_LIMIT_EXCEEDED,
    Map.of(
        "requested", "15000000",
        "available", "10000000"
    )
);
~~~

The presentation layer or adapter can map codes into Vietnamese, English, or any other language. APIs can return reason codes and parameters; UIs render localized text from them.

### 4.3. Parameters Must Have Clear Semantics and Bounds

Parameters supply contextual facts explaining the reason, such as:

- Requested amount.
- Remaining limit.
- Expiration date.
- Minimum required order value.
- Ineligible product ID.

Include only data that the recipient actually needs. Avoid leaking sensitive personal data, anti-fraud secrets, tokens, authentication data, or internal object dumps.

When a reason depends on a numeric value, specify its unit, currency, timezone, or reference timestamp. The number `100` has no clear meaning without knowing whether it is money, a percentage, or a quantity.

### 4.4. Do Not Use Free-Text Strings as the Primary Contract

Strings like `"Not enough credit"` are quick to write but hard to maintain:

- Wording can change without notifying consumers.
- Consumers must parse text to decide how to react.
- Localization produces different text across languages.
- Grouping reasons consistently for analytics becomes error-prone.

Descriptive text can be included for logging or debugging, while structured reason codes and parameters should form the primary contract.

## 5. One Reason or Multiple Reasons?

### 5.1. Return One Reason When Only One Primary Cause Matters

Some decisions have a sequential evaluation order or a primary blocker:

- Promo code does not exist.
- Request has expired.
- Order status forbids cancellation.

In these cases, returning the first reason can be clearer and avoid unnecessary computation.

Example:

~~~java
public Optional<RejectionReason> evaluateCancellation(Order order) {
    if (order.status() == OrderStatus.COMPLETED) {
        return Optional.of(new RejectionReason(
            RejectionCode.ORDER_ALREADY_COMPLETED,
            Map.of()
        ));
    }
    return Optional.empty();
}
~~~

This example assumes `RejectionReason` and `RejectionCode` are defined. `Optional` explicitly conveys that evaluation may yield no rejection reason.

### 5.2. Return Multiple Reasons When Conditions Are Independent

For a registration form or review application, users usually want to see every fixable issue at once:

- Missing identity document A.
- Incomplete address.
- Invalid start date.
- Terms not accepted.

Returning only the first error forces users to resubmit repeatedly. Returning a collection of reasons improves user experience and reduces round-trips.

~~~java
List<RejectionReason> reasons = new ArrayList<>();

if (!application.hasIdentityDocument()) {
    reasons.add(reason(IDENTITY_DOCUMENT_REQUIRED));
}
if (!application.hasValidAddress()) {
    reasons.add(reason(ADDRESS_INVALID));
}
if (!application.termsAccepted()) {
    reasons.add(reason(TERMS_NOT_ACCEPTED));
}

return reasons.isEmpty()
    ? new Accepted()
    : new Rejected(reasons);
~~~

This illustrates a policy body; `IDENTITY_DOCUMENT_REQUIRED`, `ADDRESS_INVALID`, `TERMS_NOT_ACCEPTED`, and `reason()` must be defined in the corresponding model. Collect multiple conditions into one list only when they are independent and safe to evaluate together.

### 5.3. Do Not Always Return Everything

Some reasons should not be collected indiscriminately:

- Reasons dependent on an earlier prerequisite that are meaningless if the prerequisite fails.
- Reasons requiring expensive queries or external service calls.
- Reasons unsafe to disclose to the caller.
- Reasons that could expose anti-fraud rules or internal details.
- Reasons governed by policy precedence.

For example, if an account is locked under a fraud investigation, a public API might return only a generic code like `REQUEST_NOT_ALLOWED`. Internal details are recorded in an audit log or exposed only to authorized staff.

Choosing between single and multiple reasons depends on business intent, evaluation cost, and the recipient's right to know.

## 6. Distinguishing Business Rejections, Validation Errors, and Technical Failures

Not every failure is a business rejection reason.

| Outcome Type | Meaning | Example | Typical Handling |
|---|---|---|---|
| Business rejection | System evaluated and denied the request | Over credit limit, refund window closed | Return decision with reason codes |
| Input validation failure | Input fails structural or format rules | Missing order ID, negative quantity | Return field or request error |
| Domain invariant violation | Behavior invoked in an invalid state | Confirming an already Completed order | Reject behavior; may indicate caller bug or flow conflict |
| Technical failure | Infrastructure or dependency prevented evaluation | Database timeout, credit service unreachable | Retry, fallback, report system error |
| Concurrency conflict | State was modified by another transaction | Order cancelled during confirmation attempt | Reload and re-evaluate, or return conflict |

### 6.1. Business Rejections Are Often Normal Outcomes

If a customer requests a refund past the deadline and the policy returns `REFUND_WINDOW_CLOSED`, the system executed the business decision properly. This is not necessarily an exception.

The application layer can accept the result, pass the structured response back, and let the user choose another action.

### 6.2. Exceptions Are for Abnormal Conditions or Contract Violations

Exceptions can be appropriate when:

- An internal invariant is broken due to a programming bug.
- A mandatory dependency is unreachable.
- Persistence or a message broker fails.
- An operation is invoked in a state disallowed by the contract due to caller misuse.

Still, there is no absolute rule forbidding exceptions for business rejections. The choice depends on the use case contract. When rejection is an expected outcome callers must handle directly, explicit result types generally keep control flow cleaner.

### 6.3. Never Turn Technical Failures into Business Rejections

If the credit check service times out, do not return `CREDIT_LIMIT_EXCEEDED`. The system does not yet know whether the credit limit is sufficient.

Evaluation outcomes can represent separate branches:

- Approved.
- Rejected with reasons.
- `UnableToEvaluate` or technical failure propagated across the application boundary.

This avoids wrong decisions and allows proper retry or manual fallback.

## 7. Policy and Specification

In DDD, both Policies and Specifications organize rules, but their usage differs.

### 7.1. Policies Make Decisions

A Policy expresses a rule or policy deciding what is permitted to happen.

Examples:

- Credit approval policy.
- Refund policy.
- Promotion application policy.
- Order confirmation policy.

When callers need rejection reasons, the policy should return a semantically meaningful result rather than a plain boolean.

### 7.2. Specifications Describe Conditions

A Specification encapsulates a condition evaluable against an object. It typically has the form `isSatisfiedBy(candidate)` and supports `AND`, `OR`, or `NOT` combinations.

~~~java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}
~~~

A boolean works well when a Specification only answers a predicate, such as filtering orders above a monetary threshold.

If you need to explain why a candidate fails, you can introduce an evaluation API:

~~~java
public interface ExplainableSpecification<T> {
    Evaluation evaluate(T candidate);
}
~~~

Here `Evaluation` can hold a pass/fail flag and a list of reasons. Not every Specification needs explainability; add it only when callers have an explicit business need.

### 7.3. Avoid Side Effects in Specifications

A Specification evaluating conditions should behave predictably. Calling `isSatisfiedBy` must not write to databases, send emails, lock accounts, or mutate state.

If a decision requires actions, let the application service or domain behavior execute them after receiving the decision.

## 8. Placing Reason Generation Responsibility in the Right Layer

### Domain Model or Policy

The owner of the rule must determine both the condition and its corresponding reason code. This is the source of truth for decision semantics.

### Application Layer

The application layer orchestrates the use case:

- Invokes the policy or domain behavior.
- Decides whether to proceed, stop, request additional info, or route for approval.
- Passes the result through an output port or API adapter.
- Does not recompute reasons by duplicating conditions.

### Presentation / API Adapter

The adapter is responsible for:

- Mapping reason codes to localized messages.
- Mapping outcomes to HTTP statuses or response schemas.
- Redacting sensitive reasons based on caller permissions.
- Formatting currency amounts, dates, and values by locale.

### Logging and Auditing

Logs and audits serve different purposes:

- Logs aid operational diagnostics.
- Audits record significant decisions, timestamps, actors, and supporting evidence per retention policy.

Do not rely on unstructured log text as the sole record for explaining past decisions.

## 9. Exposing Rejection Reasons Through APIs and UIs

The domain model must not depend on HTTP, while APIs can translate outcomes into appropriate contracts.

Response example:

~~~json
{
  "decision": "REJECTED",
  "reasons": [
    {
      "code": "CREDIT_LIMIT_EXCEEDED",
      "parameters": {
        "requested": "15000000",
        "available": "10000000"
      }
    }
  ]
}
~~~

The UI can use the code to render localized messages and next-step guidance. If automated clients consume it, reason codes must be stable and documented.

### 9.1. Mapping HTTP Statuses by API Contract

There is no single HTTP status code for all business rejections. Options to consider:

| Situation | Possible HTTP Status | Notes |
|---|---:|---|
| Invalid request payload | 400 or 422 | Depends on API conventions |
| Request conflicts with current state | 409 | e.g., completed order cannot be cancelled |
| Unauthorized / forbidden action | 403 | Avoid leaking privileged information |
| Resource missing or caller not permitted to know | 404 | Can prevent revealing existence |
| Dependency or system error | Appropriate 5xx | Do not turn timeouts into business rejections |

A rejected business decision does not have to map to HTTP 4xx in every API. Design status codes, response bodies, and reason codes as a consistent contract with clients.

### 9.2. User Messages Should Be Actionable

Good user messages clarify:

- What was denied?
- Which reasons are they permitted to see?
- What can they do next?
- Should they contact support or wait for review?

For example, `MINIMUM_ORDER_NOT_MET` can show the remaining amount required. `ACCOUNT_BLOCKED` may simply instruct the user to contact support without disclosing security details.

Never expose stack traces, database table names, class names, SQL queries, or raw technical exceptions to end users.

## 10. Tracing and Explaining Decisions

For critical decisions such as credit, insurance, refunds, or approvals, storing only a reason code may not suffice. You may need to record:

- ID of the request or evaluated subject.
- Timestamp and policy version.
- Actor or system requesting the decision.
- Approval/rejection outcome.
- Authorized reason codes for storage.
- Input facts needed to explain the decision.
- Person or workflow that executed the subsequent step.

Avoid storing excessive personal or secret data solely for auditing. Follow access controls, retention limits, and data privacy policies.

When policies evolve over time, recording the policy version or identifier explains why a historical request followed the rules active at that time.

## 11. Example: Evaluating Refund Eligibility

Suppose a refund policy has these conditions:

- The order has been paid.
- The order is not under review/locked for processing.
- The request falls within the refund deadline.
- The requested amount does not exceed the remaining refundable balance.

### 11.1. Returning Only a Boolean

~~~java
public boolean canRefund(Order order, RefundRequest request) {
    return order.isPaid()
        && !order.isUnderReview()
        && !request.requestedAt().isAfter(order.refundDeadline())
        && request.amount().compareTo(order.refundableAmount()) <= 0;
}
~~~

When it returns `false`, callers cannot tell what message to show or whether staff can consider an exception.

### 11.2. Returning a Decision with Reasons

The `RefundDecision` type can follow the same two-branch structure as `Decision` above. The `reason` helper builds a `RejectionReason` from the code and parameters:

~~~java
public RefundDecision evaluate(
        Order order,
        RefundRequest request) {

    List<RejectionReason> reasons = new ArrayList<>();

    if (!order.isPaid()) {
        reasons.add(reason(NOT_PAID));
    }
    if (order.isUnderReview()) {
        reasons.add(reason(ORDER_UNDER_REVIEW));
    }
    if (request.requestedAt().isAfter(order.refundDeadline())) {
        reasons.add(reason(REFUND_WINDOW_CLOSED));
    }
    if (request.amount().compareTo(order.refundableAmount()) > 0) {
        reasons.add(reason(AMOUNT_EXCEEDS_REFUNDABLE_BALANCE));
    }

    if (reasons.isEmpty()) {
        return new RefundAllowed();
    }
    return new RefundRejected(reasons);
}
~~~

Both examples apply the same deadline rule: a request made right at the deadline timestamp is accepted. This example assumes the conditions can be evaluated independently. In practice, if an order has not been paid, checking the refundable balance may be meaningless; a policy may short-circuit early or return only actionable reasons.

### 11.3. Application Layer Handling the Outcome

The application service receives the outcome and decides the next step:

- If allowed, create the refund instruction and save within the appropriate transaction.
- If rejected, return reason codes to the adapter.
- If manual review is needed, create a separate review request per policy.
- If payment service failure prevented evaluation, report a technical failure and apply retry/fallback.

The policy only evaluates conditions. Calling the payment gateway, saving the refund request, or sending notifications belongs to orchestration and integration components.

## 12. Common Design Mistakes

**Returning a boolean and re-checking in the UI.** Logic gets duplicated and messages can diverge from the real decision. Let the policy emit reasons during evaluation.

**Using exceptions for every rejection.** Control flow becomes hard to read when rejection is an expected outcome. Consider explicit result types for business rejections.

**Merging technical errors with business rejections.** A timeout does not mean the customer is ineligible. Keep failure categories separate so retries and reporting stay accurate.

**Returning plain text messages only.** Strings are unstable, hard to localize, and hard to handle programmatically. Use reason codes with semantic parameters.

**Exposing all internal reasons to end users.** This can leak security rules, fraud checks, or private data. Apply visibility rules based on caller permissions.

**Collecting too many reasons.** Some conditions depend on prior ones or are expensive to evaluate. Evaluate and return only reasons useful to the recipient.

**Allowing a rejected result with zero reasons.** Result types should enforce the invariant that `Rejected` always carries at least one reason.

**Using unstable reason codes.** Renaming codes casually breaks clients, reports, and historical records. Manage codes as part of the contract.

**Putting policy logic in controllers.** Controllers should never recompute business conditions. Delegate to policies or domain behaviors.

**Writing audits as free-form log lines.** When historical decisions require explanation, store structured records with policy versions and timestamps.

## 13. Process for Designing Rejection Results

1. Identify the business decision to be made.
2. List acceptance conditions and who owns each condition.
3. Separate independently evaluable conditions from order-dependent conditions.
4. Identify which user or system will consume the outcome.
5. Choose single vs. multiple reasons based on actionability and security.
6. Define stable reason codes and semantic parameters.
7. Separate business rejections from input validation, invariant violations, and technical failures.
8. Model result types so contradictory state combinations are impossible.
9. Let the application layer orchestrate, and let adapters translate codes into messages or API responses.
10. Test decisions, reasons, priority order, and visibility permissions.

~~~mermaid
flowchart TD
    A["Request to evaluate"] --> B["Policy / Specification checks conditions"]
    B --> C{"Eligible?"}
    C -->|Yes| D["Accepted / Approved"]
    C -->|No| E["Produce reason codes and parameters"]
    E --> F["Check visibility permissions and reason count"]
    F --> G["Rejected with reasons"]
    D --> H["Application layer orchestrates"]
    G --> H
    H --> I["API / UI / Workflow / Audit"]
~~~

## 14. Self-Check Checklist

**On the decision**

- Is a boolean result genuinely sufficient for all callers?
- Does the decision carry business significance requiring explanation?
- Are conditions evaluated in the place that owns the rule?
- Is a rejection distinguished from an inability to evaluate?

**On reasons**

- Does every reason have a stable reason code?
- Are codes clear in domain terms and independent of display language?
- Do parameters have clear names, units, and value types?
- Are sensitive data and non-disclosable internal details excluded?
- Does `Rejected` always guarantee at least one reason?
- Is it clearly decided whether to return the first reason or multiple reasons?

**On architecture**

- Does the Policy or Specification generate outcomes instead of letting the UI guess?
- Does the application layer orchestrate without duplicating conditions?
- Do adapters handle localization and API mapping?
- Are technical failures isolated for retry/fallback handling?
- Does auditing capture structured data and policy versions where needed?

**On testing**

- Does every rejection condition have a test asserting its reason code?
- When multiple conditions fail together, is the returned list of reasons verified?
- Are sensitive reasons hidden from unauthorized callers?
- Are changes to policies, reason codes, or contracts managed in a controlled way?

Expressing rejection reasons allows the domain model to state its decisions clearly, avoids duplicating rules in the UI, and provides a reliable foundation for downstream workflows. Booleans remain useful for simple predicates; when a decision must be understood, explained, and acted upon, return a semantic result paired with structured reasons.
