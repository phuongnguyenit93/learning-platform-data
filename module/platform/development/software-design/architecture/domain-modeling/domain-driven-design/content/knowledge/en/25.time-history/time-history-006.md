# Retroactive Rules and How to Adjust Completed Events or Transactions

In Domain-Driven Design (DDD), a completed event or transaction is usually part of business history. For example: an order has been confirmed, an invoice has been issued, a payment has been recorded, membership benefits have been granted, or a payroll period has been closed. Later, the business may discover incorrect data, receive late-arriving information, or issue a policy that takes effect from a point in the past.

When that happens, the system must handle **retroactive rules** and adjust completed outcomes. The core challenge is distinguishing an event that genuinely occurred from recorded information about that event, determining which rule was effective at the relevant point in time, and recording the change in an explainable and auditable way.

A helpful principle is preserving the trail of what happened and recording fixes or adjustments as new business actions. The system may update active state or produce new outcomes, yet it must retain who changed what, why, from when it takes effect, and which transactions are affected.

## 1. What Is a Retroactive Rule?

A retroactive rule is a rule applied to a past period or past event, even though the decision or information giving rise to the rule only becomes known in the present.

Examples:

- Tax authorities announce a new tax rate effective from the start of last month.
- A business discovers a customer already qualified for a membership tier earlier, yet the system updated late.
- An already issued invoice had the wrong unit price due to inaccurate input data.
- An employee's start date is adjusted, affecting already accrued annual leave.
- A payment is reported successful after the system had timed out and marked it failed.
- A warranty policy is amended to apply to products sold during a defined past period.

The common thread is that previously recorded outcomes may need to be re-evaluated or adjusted.

### Retroactivity does not mean rewriting history arbitrarily

Distinguish:

- **Prospective/current change:** new rule or data applies only from now on.
- **Late-arriving fact:** the event happened earlier, yet the system received the information later.
- **Data correction:** the prior record did not accurately reflect the truth that occurred.
- **Retroactive adjustment:** a new decision takes effect for a past time period.
- **Business compensation:** creating a new transaction to reverse or offset a previous transaction's effect.

These cases can produce identical arithmetic results yet carry different business meanings and audit requirements. The system must know which kind it is handling.

## 2. Distinguishing Effective Time from Recorded Time

A vital foundation for handling retroactive data is distinguishing two time axes.

**Valid time / Effective time** is the point in time or interval during which an event or fact is effective in the business world.

**Transaction time / Recorded time** is when the system records or becomes aware of that fact.

For example, an employee actually started work on March 1, yet HR enters the information into the system on March 10:

| Attribute | Value |
|---|---|
| Effective date | 01/03 |
| Recorded at | 10/03 |
| Meaning | Employment effective date is 01/03; system only knew from 10/03 |

With only a single `createdAt` or `updatedAt` field, the system struggles to distinguish when the fact took effect from when the information was written to the database.

### Data model example

    EmploymentPeriod
      employeeId
      validFrom
      validTo
      recordedFrom
      recordedTo
      source
      reason

`validFrom` and `validTo` represent the business time interval. `recordedFrom` and `recordedTo` represent the period during which the system treats a data version as known information.

This is the idea behind bitemporal data models. Not every domain needs all four fields, yet businesses needing to answer both "what was true at that time?" and "what did the system know at that time?" usually need an equivalent storage structure.

### OccurredAt, effectiveAt, and recordedAt

With events, multiple timestamps may appear:

- `occurredAt`: when the event is deemed to have occurred.
- `effectiveAt`: from when the change takes business effect.
- `recordedAt`: when the system received or stored the information.
- `processedAt`: when a consumer processed the information.

These timestamps are not necessarily equal. Clearly define the semantics of each field instead of using one generic timestamp for every purpose.

## 3. Late-Arriving Information Differs from Retroactive Changes

A late-arriving event is not necessarily a retroactive decision. The event may have occurred on time, while network, batch, or source-system delays caused the notification to arrive late.

Example:

- The payment provider approved the payment at 10:00.
- The callback was delayed and reached the system at 10:07.
- Order Service timed out at 10:02 and displayed pending or temporarily failed.

When the callback arrives, the system must update according to the fact that happened at 10:00. This is a late-arriving fact. It should not be treated as a brand-new payment transaction at 10:07.

Conversely, if the business decides on the 10th that a new policy applies starting on the 1st, that is a retroactively effective rule change.

| Situation | Effective time | Recorded time | Nature |
|---|---|---|---|
| Delayed payment callback | When provider processed it | When callback was received | Late-arriving fact |
| Entering start date late | Actual employee start date | Date HR entered it | Late-arriving fact or correction |
| Tax policy issued on 10th, effective 1st | 1st | 10th | Retroactive policy |
| Fixing mistyped unit price | Original transaction time or defined effective time | Time of correction | Correction |
| Refunding after capturing payment | Time of refund | Time refund was recorded | New compensating transaction |

Distinguishing properly helps the system preserve business timestamps and avoid accidentally skewing temporal reports.

## 4. How Should Completed Events Be Preserved?

A completed transaction may already have produced several consequences:

- An invoice was sent to the customer.
- Funds were transferred or booked.
- Goods were delivered.
- Loyalty points were awarded.
- Period reports were closed.
- Another context received an integration event and updated its data.

Mutating old records directly can destroy evidence of what happened and make it impossible to explain why an earlier report differs from the current report.

An auditable design typically keeps:

1. The original event or transaction.
2. Identification of which record needs fixing.
3. Old value and new value, or the delta.
4. Reason and justification for the adjustment.
5. Initiating user or workflow.
6. Effective time and recorded time.
7. Link to the original transaction.
8. Outcomes and events emitted from the adjustment.

This does not force every table to be append-only. Certain active data can still be updated. However, for events with historical or financial significance, there must be sufficient change history or adjustment records to reconstruct and explain them.

## 5. Distinguishing Correction, Adjustment, and Compensation

Three common handling approaches serve different purposes.

### Correction — fixing incorrect information

Correction is used when recorded data does not match reality or authoritative information.

Examples: an invoice had the wrong customer tax ID; a contract start date was mistyped; an address was wrong due to a mapping bug.

Correction must identify which record was wrong and what the accurate value is. Depending on the domain, the system may create a new version, write a correction record, or issue an amended document.

### Adjustment — adjusting an outcome

Adjustment is used when recording a delta or a supplementary business change after the original transaction.

Examples:

- An invoice adding an omitted service fee.
- Charging or refunding a price difference.
- Adjusting a balance due to a retroactively effective policy.
- Recording payroll differences for an already closed period.

The original transaction remains intact; the adjustment links to the original transaction and represents the delta.

### Compensation — offsetting action

Compensation is a new business action to reverse or balance the impact of an earlier action.

Examples:

- Refunding a captured payment.
- Releasing a reservation to free held stock.
- Issuing a credit note to reduce payment obligation.
- Posting a reversal entry to offset an accounting entry.

Compensation does not erase the fact that the earlier action took place. It records another action related to the original one.

| Aspect | Correction | Adjustment | Compensation |
|---|---|---|---|
| Problem | Misrecorded data or fact | Outcome needs change/addition | Prior effect needs reversal or balancing |
| Original record | Keep history and mark corrected/superseded per domain | Keep intact | Keep intact |
| New record | Correction/version record | Adjustment transaction | Reversal/refund/compensation transaction |
| Example | Fixing a mistyped effective date | Recording a fee difference | Refunding collected payment |
| Meaning | Establishes accurate information | Records the adjustment portion | Records an offsetting action |

Do not pick an approach solely on technical convenience. Business semantics and legal/accounting rules determine which record type to create.

## 6. When Can a Record Be Updated vs. When Should Additional Events Be Recorded?

Not all data must be append-only. A customer profile may allow updating the current display name, whereas an issued invoice must preserve a trail and follow a dedicated adjustment workflow.

Consider these criteria:

- Does the data represent an event that already occurred?
- Is there an auditing or reconciliation obligation?
- Have other systems already consumed that data?
- Does editing alter the meaning of historical reports?
- Are there related documents or accounting entries?
- Is reconstructing state at a past point in time required?

If it is an important historical fact, consider appending correction/adjustment events and keeping the original fact. If it is current descriptive data, updating a new version may work as long as needed history is retained.

### Example: customer profile and invoice

- Customer Profile: display name may be updated; if auditing is needed, keep version history.
- Issued Invoice: do not silently modify issued amounts or details; the domain may require a credit note, debit note, or replacement document per workflow.
- Order Draft: can be edited directly while unconfirmed.
- Completed Order: changes may require a dedicated adjustment or cancellation use case.

This boundary must be defined in the domain model and policies, not left to a generic update endpoint.

## 7. Determining Which Rule Is Effective at Which Point in Time

When a policy changes, the system must determine which rule applies to a past event.

Example, shipping fee policy:

- Policy version 1 is effective from day 1 to day 14.
- Policy version 2 is issued on day 10 yet takes effect from day 8.
- Orders placed on day 6 were calculated under version 1.
- Orders placed on day 9 may need re-evaluation under version 2 if policy specifies retroactive application.

Distinguish:

- date the policy was published;
- date the policy takes effect;
- date the system updated the policy;
- which transactions fall within scope;
- whether transitional clauses or exceptions exist.

Do not assume every new policy applies to every past transaction. Domain experts must define scope, effective dates, exceptions, and how completed transactions are handled.

### Store the policy version when making decisions

Important decisions should store a trace of the rule used:

    PricingDecision
      orderId
      quotedAmount
      currency
      policyId
      policyVersion
      effectiveAt
      decidedAt

When auditing is needed, the system can explain which policy version calculated the initial price and which policy governed later adjustments.

If policies are stored as mutable configuration without versions, reconstructing old decisions may no longer be accurate.

## 8. Bitemporal Modeling

In some domains, storing just `effectiveAt` and `recordedAt` is not enough. You need to know the interval during which a fact was effective and the interval during which the system considered that version of the fact to be true.

Example:

| Version | Valid from | Valid to | Recorded from | Recorded to |
|---|---|---|---|---|
| Address A | 01/01 | 01/04 | 01/01 | infinity |
| Address B | 01/04 | infinity | 12/04 | 20/04 |
| Address C (retroactive fix) | 01/04 | infinity | 20/04 | infinity |

This example should be understood as temporal versions of the same fact: on 12/04 the system believed Address B was effective from 01/04; on 20/04 that information was found wrong and corrected to Address C, also effective from 01/04.

Bitemporal queries can answer:

- Which address is effective on 05/04 according to current understanding?
- On 15/04, which address did the system believe was effective on 05/04?
- On what date did the system receive the correction?
- Which version did the correction supersede?

Bitemporal modeling is useful in insurance, HR, tax, contracts, credit, and domains needing to explain the system's knowledge history. It increases complexity, so it does not need to be applied to every table.

## 9. Interval-Based Validity Rules

Many policies apply over an interval rather than at a single point in time:

- a contract effective from date A to date B;
- a member holding Gold tier during a period;
- tax rates applying to invoices within a period;
- insurance premiums changing by effective start date;
- benefits calculated by tenure duration.

Clear boundary conventions must be established. A common approach is half-open `[validFrom, validTo)`, meaning `validFrom` is included while `validTo` is excluded. Two consecutive intervals can connect without overlapping.

Example:

    Period A: [2026-01-01, 2026-04-01)
    Period B: [2026-04-01, 2026-07-01)

01/04 belongs to Period B. This convention avoids gaps or overlaps caused by making both ends inclusive.

If the domain uses calendar dates, standardize on the business timezone. If using `Instant`, resolve the exact UTC point in time. Do not convert `LocalDate` to `Instant` without a timezone.

## 10. Workflow for Handling a Retroactive Request

An adjustment request should go through a dedicated use case rather than a generic update command.

Suggested workflow:

1. Receive the adjustment request and identify the original transaction.
2. Authenticate the requesting user or authorized role.
3. Determine processing type: correction, adjustment, or compensation.
4. Identify the effective date or affected time interval.
5. Collect justification, reason, and supporting reference documents.
6. Resolve applicable policy version and transaction scope to evaluate.
7. Recalculate outcomes or deltas.
8. Check current state and concurrency.
9. Write the adjustment/correction transaction linked to the original record.
10. Emit events and update relevant projections.
11. Return the result, reference ID, and processing status.

Not every request is automatically approved. Some adjustments may require approval, dual control, or manual workflows.

### Dedicated commands for adjustment operations

Examples:

    CorrectEmploymentStartDateCommand
    AdjustInvoiceAmountCommand
    RefundPaymentCommand
    RecalculateMembershipBenefitsCommand

Command names express intent and change type. They allow authorization, auditing, and workflows to vary by type.

## 11. Example: Adjusting an Issued Invoice

Suppose an invoice was issued for a total of 1,000,000 VND. Later, a service fee of 100,000 VND is discovered to have been omitted.

Do not silently change the old invoice total to 1,100,000 if the invoice has already been issued and history must be preserved. Depending on regulations and business procedures, the system can create an adjustment document increasing it by 100,000 or issue a replacement invoice.

Conceptual model:

    Invoice
      invoiceId
      issuedAt
      originalTotal
      status = ISSUED

    InvoiceAdjustment
      adjustmentId
      originalInvoiceId
      amountDelta = +100000
      reason
      effectiveAt
      recordedAt
      approvedBy

History enables explaining:

- For what amount the original invoice was issued.
- Why the adjustment arose.
- How much was added.
- Who approved it and when.
- How the current amount receivable is computed.

Exact document issuance procedures must follow financial regulations and company policies. The DDD model must faithfully represent the document concepts the business requires.

### Do not edit the original total to make current reports right

A report can calculate the current amount receivable as the original invoice total plus valid adjustments:

    outstandingAmount =
        invoice.originalTotal
        + sum(approvedAdjustments)
        - sum(allocatedPayments)

Historical reports at a time prior to the adjustment remain reproducible.

## 12. Example: Payment Refunds and Offsetting

A payment was confirmed successful by the provider. Later, the customer is approved for a 200,000 VND refund.

A refund is a new action, not deleting the original payment:

    PaymentCaptured
      paymentId
      amount = 500000
      capturedAt

    RefundIssued
      refundId
      originalPaymentId
      amount = 200000
      reason
      issuedAt

The refunded amount can be computed from successful refunds. The original payment remains evidence that 500,000 VND was collected.

If the provider times out during refunding, the system needs an idempotency key and status reconciliation with the provider. Never create a new refund merely because the client missed a response.

If the refund is declined, that is an outcome of the refund workflow; do not record it as if funds were refunded.

## 13. Event Sourcing and Adjustment Events

In Event Sourcing, Aggregate state is built from a sequence of events. Event history is the source for rebuilding state, so directly editing old events usually breaks append-only semantics and auditability.

You can append events representing corrections or compensations:

    InvoiceIssued
    InvoiceAmountCorrected
    InvoiceAdjustmentApproved
    RefundIssued

Or with event sourcing, a new event can represent a prior fact being superseded:

    EmploymentStartDateRecorded
    EmploymentStartDateCorrected

Projections must understand correction event semantics to update current state. Upon replay, the exact same event sequence must reconstruct state according to defined rules.

### What must a correction event reference?

A correction event should carry sufficient details:

- Identity of the corrected fact or event.
- Old value or superseded version.
- New value.
- Effective time.
- Recorded time.
- Reason code.
- Executing actor or workflow.
- Correlation/causation IDs.

Embedding full old and new payloads is not always necessary. Balance auditability with protecting sensitive data.

### Projections and historical reporting

Multiple projections may be needed:

- Current state: active state after all corrections.
- As-of valid time: data effective on a given date.
- As-known-at time: data the system knew at a point in time.
- Financial ledger: original and adjustment entries.
- Audit view: who corrected what, why, and when.

Do not assume a single current-state table answers every historical question.

## 14. Adjustments in Ledgers and Financial Operations

In accounting, posted ledger entries are typically not deleted or silently edited. Mistakes are handled via adjusting entries or reversing entries, obeying applicable accounting principles and regulations.

Example:

- Original entry records 1,000,000 revenue.
- Revenue is discovered to need a 100,000 reduction.
- Record an adjusting entry reducing by 100,000, linked to the original entry and relevant period.

A ledger model should preserve:

- Journal entry ID.
- Account.
- Debit/credit.
- Currency.
- Effective date or accounting date.
- `PostedAt`.
- Source transaction reference.
- Adjustment/reversal reference.
- Reason and approval reference.

Total debits and credits must balance per ledger rules. Adjusting an entry does not mean altering original transaction history.

This is a conceptual example and does not replace accounting guidelines or legal regulations for specific document types.

## 15. When an Adjustment Affects Multiple Bounded Contexts

A correction can impact several contexts.

For example, a customer's contract start date is corrected retroactively:

- Customer Management updates contract history.
- Billing recalculates fees.
- Entitlement updates benefits.
- Reporting updates figures.
- Notification may need to inform relevant parties.

Do not try to hold one database transaction open across all contexts. Each context processes a local transaction and emits events or results to a process manager.

    ContractEffectiveDateCorrected
              |
              v
       Retroactive Adjustment Process
          /       |        \
         v        v         v
      Billing  Entitlement Reporting
         |        |         |
         v        v         v
      result    result     result
          \       |        /
           v      v       v
          Adjustment Completed / Needs Review

The Process Manager tracks steps, retries, deadlines, and outcomes. If a step fails, the workflow can resume later or escalate to manual handling. Compensation is executed only if the business specifies it is needed and a corresponding offsetting action exists.

### Adjustment workflow states

A workflow can have states:

    REQUESTED
       -> VALIDATING
       -> APPROVED
       -> APPLYING
       -> COMPLETED

Other branches:

    VALIDATING -> REJECTED
    APPLYING -> PARTIALLY_APPLIED
    PARTIALLY_APPLIED -> RETRYING
    PARTIALLY_APPLIED -> MANUAL_REVIEW

Do not mark the workflow completed when only one context has updated. Define clear completion criteria for the entire adjustment process.

## 16. Recalculating Completed Results

A retroactive change may require recalculating multiple dependent results.

For example, adjusting an employment start date can affect:

- Accrued leave days.
- Tenure.
- Bonus levels.
- Allowances.
- Insurance benefits.

Identify which outcomes are derived data that can be recomputed, and which outcomes are finalized decisions or transactions requiring dedicated adjustments.

### Distinguishing derived data from recorded transactions

- Projections or report totals can usually be rebuilt from facts and adjustments.
- Issued invoices usually require adjustment documents per business rules.
- Captured payments require refunds/reversals via the provider.
- Current entitlements can be recomputed, yet already consumed benefits may need separate handling.

Do not delete all old results and recalculate if doing so destroys evidence of decisions that were actually executed.

### Dependency graph

When recalculating, know which data depends on the corrected fact:

    Employment Start Date
          |
          +--> Tenure
          |      +--> Bonus eligibility
          |
          +--> Leave accrual
          |
          +--> Insurance coverage

A dependency graph clarifies impact scope and processing order. In large systems, events or workflows can propagate changes and track per-step outcomes.

## 17. Permissions, Approvals, and Adjustment Controls

Retroactive adjustments can impact money, entitlements, or statutory reports. Not every user should be permitted to perform them.

A policy may require:

- The requester holds permission for the transaction type.
- An adjustment reason is mandatory.
- Supporting evidence documents are attached or referenced.
- Adjustment amounts exceeding a threshold require second-person approval.
- Self-approval by the creator is disallowed.
- Actor, approver, and timestamps are recorded.
- Completed adjustments cannot be edited without creating a subsequent correction workflow.

These rules can sit in Application Policies or domain policies depending on semantics. The Aggregate must guard critical state transitions such as approve, reject, apply, and complete.

### Distinguishing requester, approver, and executor

An adjustment may be requested by a user, approved by a manager, and executed by an automated worker. Auditing must retain those identities separately rather than having a single `updatedBy` field.

## 18. Concurrency and Idempotency in Adjustments

Two adjustment requests may target the same original transaction simultaneously. If both read the same state and apply concurrently, the system can miscalculate deltas or exceed limits.

Consider:

- Optimistic locking on the Aggregate or adjustment target.
- Unique constraints for external references or idempotency keys.
- Rules limiting single application of certain adjustment types.
- Re-evaluation when versions change.
- Locking or serializing per invoice/payment/contract when necessary.
- Avoiding retries against stale data.

For example, two requests simultaneously refund 200,000 VND from a 300,000 VND payment. Without checking total successful refunds, the system might allow refunding 400,000 VND.

An invariant can be:

    totalSuccessfulRefunds(paymentId) <= capturedAmount(paymentId)

The invariant must be enforced where the `Payment` or `Refund` aggregate is owned via appropriate transaction/concurrency control.

An idempotency key prevents the same request from executing twice due to timeouts. It does not by itself resolve two distinct requests that together exceed a limit; the domain must still check invariants.

## 19. Publishing Events and Updating Projections After Adjustments

When a correction or adjustment commits, other contexts may need notification.

An event should express what occurred:

    InvoiceAdjusted
    PaymentRefunded
    ContractEffectiveDateCorrected
    MembershipEligibilityRecalculated

Events may carry:

- Event ID.
- Aggregate ID.
- Adjustment ID.
- Original transaction reference.
- Effective time.
- Recorded time.
- Adjustment type.
- Amount delta or state version.
- Reason code if permitted to share.

Write events to an outbox in the same transaction as the adjustment to avoid committed state with missing messages.

Consumers need idempotency, versioning, and handling for late-arriving events. If the event is only a change notification, consumers can reload current state. If the event carries deltas, consumers must handle sequences/gaps properly.

## 20. Preserving Explainability and Auditability

A completed adjustment must be able to answer:

- Which transaction was affected?
- Which information was deemed wrong or changed?
- What took effect from which date?
- When did the system record the adjustment?
- Which rule or policy version was applied?
- Who requested and who approved it?
- How was the delta calculated?
- Which contexts have finished processing?
- Are any steps failed or pending?
- How are the original record and the adjustment linked?

An audit record can include:

    AdjustmentAudit
      adjustmentId
      targetType
      targetId
      originalVersion
      newVersion
      effectiveAt
      recordedAt
      reasonCode
      requestedBy
      approvedBy
      correlationId

Do not log just a free-text string like "fix data" without target, reason, and reference. Stable reason codes support reporting and controls, while narrative descriptions can add detail.

## 21. APIs and UI for Retroactive Requests

An adjustment API should clearly signify that it is a dedicated use case. Avoid generic `PUT` endpoints that replace the entire state of a completed transaction.

Example:

    POST /api/invoices/{invoiceId}/adjustments

    {
      "type": "INCREASE",
      "amount": "100000",
      "currency": "VND",
      "effectiveAt": "2026-03-01",
      "reasonCode": "SERVICE_FEE_OMITTED",
      "reference": "CASE-4821"
    }

The API should:

- Authenticate the actor and adjustment permissions.
- Validate request structure.
- Normalize amount, currency, and effective date.
- Create a dedicated command.
- Resolve the original transaction and applicable policy.
- Require approval if needed.
- Return the adjustment ID and workflow status.
- Provide endpoints to look up history and processing status.

For multi-context workflows, the API can return `202 Accepted` with the adjustment ID if the request was accepted but not yet finished. Clients can poll workflow status rather than assuming every context updated synchronously.

## 22. Testing Retroactive Rules

Testing must cover time, history, and adjustment impacts.

| Scenario | Expected Outcome |
|---|---|
| Fact recorded on time | Effective time and recorded time align |
| Fact effective in past, entered late | Both timestamps are preserved |
| Correction supersedes a fact version | Old version history remains queryable |
| Adjustment increasing/decreasing value | Original transaction is not lost |
| Refund exceeding captured amount | Rejected |
| Two competing adjustments | Concurrency control prevents exceeding limits |
| Duplicate request with same idempotency key | No duplicate adjustment created |
| New policy with retroactive effect | Only in-scope transactions are evaluated |
| Adjustment event delivered twice | Consumer does not apply twice |
| One context fails processing | Workflow records incomplete state and supports retry |
| As-of query | Returns results accurate to both valid time and recorded time |

### Testing boundary points

If a policy takes effect from `01/04`, test:

- `31/03 23:59:59` in the business timezone.
- `01/04 00:00:00`.
- Policy end point.
- Transactions recorded late whose `effectiveAt` falls inside the period.

Do not use the system clock directly in domain tests. Pass evaluation timestamps or use a `Clock` abstraction so tests are repeatable.

## 23. Common Mistakes

### Directly mutating completed transactions

Destroys traces of what happened and makes reconciliation with documents or external systems difficult.

### Using updatedAt instead of effectiveAt

Cannot distinguish when an event took effect from when the system updated data.

### Applying a new policy to the entire past

Failing to check scope, effective dates, transitional clauses, or exceptions.

### Confusing late-arriving events with retroactive decisions

A late event may simply be information about an event that already happened. Do not create a new transaction at the event receipt time.

### Using compensation to cover up data errors

Refunds or reversals do not replace correcting erroneous facts. Choose the action type based on root cause and business semantics.

### Rebuilding projections and treating history as fixed

Current projections can be rebuilt, yet issued invoices, payments, or decisions still need dedicated adjustment workflows.

### Not storing policy versions

After configuration changes, the system cannot explain why old decisions were made.

### Allowing adjustments without reasons or approvals

Makes fraud detection, auditing, and accountability difficult.

### Not handling duplicate or concurrent adjustments

Can over-refund, double-record deltas, or corrupt balances.

### Marking workflows complete too early

One context finishing does not mean all related contexts have updated.

### Treating rollbacks as reversals of external transactions

Database rollbacks do not claw back payments, emails, shipments, or published messages. Meaningful compensating actions are needed.

## 24. Process for Designing an Adjustment Mechanism

When designing a retroactive use case, follow this sequence:

1. **Identify the original fact:** which event happened and which transaction completed?
2. **Classify the request:** late-arriving fact, correction, policy change, adjustment, or compensation?
3. **Define time:** `occurredAt`, `effectiveAt`, `recordedAt`, and affected time interval.
4. **Identify ownership:** which Bounded Context owns the fact or invariant?
5. **Identify policy:** which version applies, and are there exceptions or approvals?
6. **Determine scope:** one Aggregate, multiple Aggregates, or multiple contexts?
7. **Compute the change:** new outcome, delta, or compensating action.
8. **Protect concurrency:** versioning, idempotency keys, and invariants.
9. **Record history:** link original record, adjustment, reason, actor, and approver.
10. **Coordinate impacts:** outbox, events, process manager, or saga.
11. **Track completion:** per-step status and final outcome.
12. **Reconcile and test:** as-of reports, audits, duplicates, retries, and partial failures.

## 25. Retroactive Rules Checklist

Before permitting adjustments to a completed transaction, verify:

- Are the original event and its identity clearly identified?
- Is this a late-arriving fact, correction, adjustment, or compensation?
- Is effective time separated from recorded time?
- Are time intervals and boundary rules clear?
- Are the policy version and applicable scope determined?
- Is the original transaction preserved and linked to the adjustment?
- Are reason, justification, and actor explicit?
- Is approval or dual control required?
- Could an adjustment exceed limits via duplicate or competing requests?
- Are idempotency and optimistic/pessimistic concurrency designed?
- Are there external side effects requiring compensation or reconciliation?
- Do dependent contexts receive events after commit?
- Does the workflow track per-context processing status?
- Can projections and reports be reconstructed as of a point in time?
- Are appropriate retention, privacy, and audit policies in place?
- Are there tests for boundary times, late events, corrections, and partial failures?

## 26. Conclusion

Retroactive rules allow a business to apply new information or policies to a past period without erasing the trail of what actually happened. To handle them properly, a system must distinguish effective time from recorded time, late-arriving information from retroactive decisions, and corrections from adjustments or compensations.

In DDD, express adjustments as named, authorized, rule-governed use cases. Maintain links to original transactions, store reasons and policy versions, protect concurrency and idempotency, and coordinate effects across contexts using appropriate events or workflows. For data needing to explain knowledge history, bitemporal modeling enables querying both what was effective and what the system knew at each point in time.

This approach keeps business history auditable, allows current outcomes to be adjusted under control, and ensures bounded contexts retain ownership over their own data and invariants.
