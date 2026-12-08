# Preserving Business Examples as Evidence During Refactoring

Refactoring a domain model often changes how code expresses rules, divides responsibilities, or organizes Aggregates. The goal is to make the model easier to understand and evolve while preserving confirmed business behavior. Yet in long-lived systems, many rules exist only in code, historical data, user habits, or domain experts' experience. If a team starts moving classes and renaming methods before understanding those rules, they can accidentally delete an important exception or preserve an old bug as though it were policy.

**Business examples serve as evidence for understanding and verifying behavior during refactoring.** A good example describes context, input data, action, and expected outcome, along with the business rationale and confirmation source. Preserved examples become an automated scenario suite, letting the team compare behavior before and after changing the model.

In Domain-Driven Design (DDD), concrete examples help domain experts and the development team clarify the ubiquitous language, uncover invariants, recognize exceptions, and define model boundaries. This lesson explains how to collect, validate, store, and convert examples into test evidence; how to distinguish accepted behavior from unclear legacy behavior; and how to use that evidence to refactor incrementally without losing business knowledge.

`DOMAIN_DRIVEN_DESIGN` combines strategic design via subdomains, Bounded Contexts, and Context Maps with tactical design via Entities, Value Objects, Aggregates, Repositories, and Domain Events. Business examples must be anchored in their proper context and terminology: the same word can carry different meanings across two contexts, and an outcome valid in one process may not be valid in another.

## 1. Why Preserve Examples During Refactoring?

### 1.1. Existing Code Is Not Always an Accurate Specification

A legacy function can contain:

- Confirmed business rules.
- Exceptions added after a real incident.
- Handling for historical data.
- Workarounds for a legacy integration.
- Undiscovered bugs.
- Accidental behavior caused by query ordering or system timing.

Reading code alone makes it hard to tell which `if` branch is true policy, which is a workaround, and which is a bug. Conversely, asking domain experts only about the ideal process risks missing cases actually occurring in production.

Concrete examples help ask the right questions: "For a 10 million VND expense claim, can a manager in the same department approve it?", "What if the requester is the approver?", "If the expense has already been paid, does the workflow still allow edits?" The answers can expose boundaries and invariants not documented in code.

### 1.2. Refactoring Changes Structure, Not Meaning Without Consent

When moving logic from a large service into Domain Policies and Aggregates, a team may change:

- Class and method names.
- How state is represented.
- Where rules reside.
- How data is computed or passed.
- How data is stored and retrieved.

In a pure refactor, observable outcomes for confirmed scenarios must stay unchanged. If the business wants to change an outcome, that is an intentional behavioral change that must be recorded separately rather than mixed with code cleanup.

### 1.3. Examples Bridge Language and Code

A sentence like "managers can approve valid expenses" is too broad. An example makes it concrete:

> When a Sales employee submits an 8 million VND expense, a Sales manager with a 10 million VND limit who is not the requester may approve it if the claim is in submitted status.

From this example, the team identifies concepts like `Expense`, `Approver`, `Department`, `ApprovalLimit`, `Submitted`, and the `approve` behavior. That is raw material for building the domain model, not just a test line.

## 2. What Is a Business Example and What Should Be Recorded?

### 2.1. An Example Needs Enough Context for Others to Understand

A useful business example typically answers:

1. Which Bounded Context or process does it belong to?
2. Who participates and what roles do they hold?
3. What is the initial state of the objects?
4. What relevant data or conditions are present?
5. Which action is performed?
6. What is the expected outcome?
7. Why is that outcome right for the business?
8. Who confirmed it and when?

Without context, the same input can yield different outcomes with no one knowing why. For instance, a 10 million VND limit may apply to one management level, one tenant, or one expense category.

### 2.2. Writing Examples in Given–When–Then Format

A readable structure:

```text
Given:
  Expense E-101 has been submitted.
  The requester belongs to the Sales department.
  Approver M-10 belongs to the Sales department.
  M-10 has an approval limit of 10,000,000 VND.
  M-10 is not the requester.
  The amount of E-101 is 8,000,000 VND.

When:
  M-10 approves E-101.

Then:
  E-101 transitions to APPROVED status.
  The approver is recorded as M-10.
  The system records the approval timestamp.

Because:
  The expense is within the limit and satisfies separation-of-duties rules.
```

`Because` or an explanation note preserves the business rationale. When a rule is revisited, the team can see why the previous outcome was chosen.

### 2.3. An Example Is More Than Input and Output Data

Inputs and outputs are required for tests, yet a business example also needs context and meaning. For instance, "8,000,000 returns true" fails to tell us:

- Which currency is this?
- Are we checking approval authority or summing totals?
- Is the limit per claim or monthly cumulative?
- Must the department match?
- Can the approver be the requester?

Keep examples at a level domain experts can read and confirm, then map them into test data.

### 2.4. Minimum Metadata for an Example Repository

Each example can be stored with:

| Field | Meaning |
|---|---|
| `exampleId` | Stable identifier linking docs and tests |
| `context` | Bounded Context or process owning the example |
| `scenario` | Short scenario name in business language |
| `given/when/then` | Context, action, and outcome |
| `because` | Business rationale |
| `source` | Workshop, expert, ticket, record, or production observation |
| `owner` | Person responsible for confirmation |
| `confidence` | Confirmed, observed only, disputed, or unknown |
| `decisionDate` | Date the outcome was finalized |
| `modelVersion` | Applied rule or model version if needed |

You do not necessarily need a dedicated example-management platform. Docs, test sources, and an issue tracker can suffice if the team maintains links and decision history.

## 3. Collecting Examples from Multiple Sources

### 3.1. Domain Experts and Operations Staff

Workshops with domain experts clarify official processes, exceptions, and language. However, staff who directly process claims, support customers, or operate the system may know rare cases absent from process manuals.

Ask about specific scenarios that happened rather than simply "what is the rule?". Examples:

- What caused the most recent rejected request?
- Are there cases where users thought they were allowed yet the system rejected them?
- What exception cases have managers approved?
- When data is missing or arrives late, how do staff handle it?
- Are there cases where a decision had to be corrected after completion?

### 3.2. Tickets, Complaints, and Incidents

Support tickets and incidents often provide evidence of actual behavior:

- What input did the user enter?
- What outcome did the system return?
- Was that outcome right or wrong?
- Were any workarounds applied?
- Did a past change cause a bug?

Do not assume every production outcome is the right rule. An incident can be direct evidence that the system violates business expectations.

### 3.3. Historical Data and Audit Logs

Logs, database records, events, and processing histories help reveal the frequency and shape of exceptions. They show what the system did, though they do not prove why it was right.

When using real data as examples, anonymize personal information, strip secrets, and restrict access. Keep only attributes needed to understand the rule.

### 3.4. Existing Code and Legacy Tests

Code, tests, and technical docs help establish current behavior. Use them as observation sources, then ask domain experts whether that behavior is accepted policy.

Old tests may have been written to match the implementation rather than verify business rules. Test names like `shouldReturnTrueForTypeA` usually give far less context than `managerCannotApproveOwnExpense`.

### 3.5. Combining Sources to Increase Confidence

A strong example can be backed by multiple sources:

```text
Example EX-AP-014
  Source 1: Workshop with Finance Lead
  Source 2: Ticket FIN-283 on self-approval
  Source 3: Audit record of a rejected request
  Decision: the creator cannot self-approve
  Confidence: CONFIRMED
```

When sources conflict, document the conflict explicitly and open a question. Never pick one source simply because it is easier to code.

## 4. Classifying Examples Before Using Them as Evidence

### 4.1. Four Important Statuses

Not all collected examples carry the same confidence level:

| Status | Meaning | How to Use During Refactoring |
|---|---|---|
| `CONFIRMED` | Confirmed by domain expert or authorized owner | Use as target behavior specification |
| `OBSERVED` | Seen in code, logs, or production but not yet confirmed right | Use to freeze and understand current behavior |
| `DISPUTED` | Stakeholders give differing interpretations | Retain without unilaterally choosing one outcome |
| `UNKNOWN` | Missing facts or source cannot be determined | Open a question and gather more evidence |

You can add `REJECTED` for behavior confirmed as wrong, or `DEPRECATED` for examples no longer under current policy. What matters is never equating "has happened" with "is allowed to happen."

### 4.2. Distinguishing Current Behavior from Target Behavior

For a given scenario, two outcomes may exist:

- **Observed behavior:** what does the legacy system actually return?
- **Expected business behavior:** what does the business confirm the system should do?

If the two outcomes differ, record the discrepancy as a bug or an unapproved business change. Do not edit characterization tests just to make new code pass without a decision.

### 4.3. Do Not Turn a Single Exception into a Universal Rule

A manager once permitted to approve an over-limit expense may have been a special delegation, not general policy. Record the delegation conditions, expiration, scope, and who approved the exception.

An edge example is highly valuable, yet it can become a rule only after identifying which policy it represents.

## 5. From Examples to Rules and Domain Models

### 5.1. Grouping Examples by Shared Rule

Multiple examples can illustrate the same rule. For instance:

| Example | Varying Facts | Outcome | Derived Rule |
|---|---|---|---|
| EX-01 | 8M, same dept, approver differs from requester | Level 1 approval permitted | Within limit and proper scope |
| EX-02 | 12M, limit 10M | Requires next approval tier | Above limit cannot be approved at this tier |
| EX-03 | Approver is also requester | Rejected | Separation of duties |
| EX-04 | Request not yet submitted | Disallow approval | Only `SUBMITTED` status can be approved |

These are illustrative examples; actual thresholds and outcomes must be confirmed by domain experts. Grouping examples helps separate general rules from specific numbers or actors.

### 5.2. Using Example Mapping to Discover Rules

Example Mapping is a workshop technique that clarifies a user story using:

- **Story:** the action or need under discussion.
- **Rules:** the applicable rules.
- **Examples:** concrete examples illustrating each rule.
- **Questions:** unclear points needing an authorized owner's decision.

Example for the story "Manager approves expense":

```text
Story: Approve expense

Rule 1: Only submitted requests may be approved.
  Example: SUBMITTED -> proceed to authority checks.
  Example: DRAFT -> reject because not submitted.

Rule 2: Requesters cannot self-approve.
  Example: requesterId == approverId -> DENY.

Rule 3: Over-limit expenses require another approval tier.
  Example: amount <= limit -> current tier is eligible.
  Example: amount > limit -> escalate to next tier.

Question: Is the limit per claim or monthly cumulative?
Question: Which date's exchange rate converts foreign-currency expenses?
```

Unanswered questions must stay tracked as action items rather than turned into code assumptions.

### 5.3. Finding Concepts and Terminology from Examples

Examples can reveal that "limit" is not just a number. It may be an `ApprovalLimit` tied to seniority, expense category, organizational unit, effective dates, and currency.

Similarly, "approved" may have several states: eligible for first-tier approval, approved by one tier, final approval granted. A deep model emerges when the team finds concepts and rules that explain multiple examples without scattered `if` branches.

### 5.4. Keep Language Scoped by Bounded Context

A word like `Approved` in the Expense Context may mean an expense claim was approved by an authorized manager; in the Payment Context, `Approved` may mean the card issuer authorized the payment transaction.

Do not share one definition merely because two contexts share a word. Anchor each example to its owning context and record terminology per context.

## 6. Turning Examples into a Test Suite Before Refactoring

### 6.1. Characterization Tests Record Current Behavior

A characterization test is written to observe and document how the system currently behaves. It is especially useful when refactoring legacy code with incomplete documentation.

Process:

1. Pick a realistic scenario.
2. Set up input data and initial state.
3. Call the existing implementation.
4. Record the observed outcome.
5. Name the test after the business scenario.
6. Cross-check the outcome with domain experts to determine whether it is desired behavior.

A characterization test initially answers "what is the old code doing?", not "what should the code do?".

### 6.2. Specification Tests Record Target Behavior

Once an example is confirmed, create a test specifying the desired rule. This test becomes an acceptance criterion for the new model.

You can keep both groups:

- `legacy-characterization`: freezes observed behavior for investigation.
- `domain-specification`: verifies approved target behavior.

If observed behavior is a bug, do not retain the buggy assertion as the final criterion for the new model. Keep the test in a legacy-describing suite or update it once the bug is documented and a clear fix decision is made.

### 6.3. Tests Must Exercise Meaningful Domain Behavior

Do not test only private helpers or class structures. Invoke the use case, domain service, or Aggregate behavior that users and the business actually request.

Examples of good test names:

- `managerCannotApproveOwnExpense`
- `expenseAboveApprovalLimitRequiresHigherApproval`
- `draftExpenseCannotBeApproved`
- `approvalRecordsActorAndDecisionTime`

Names like `testCalculate2` or `shouldReturnFalse` do not help readers understand the policy.

## 7. End-to-End Example: Refactoring an Expense Approval Flow

### 7.1. Legacy Code Context

Suppose a legacy system has a large service:

```java
public boolean approve(ExpenseRow row, UserRow user) {
    if (!"SUBMITTED".equals(row.status)) return false;
    if (row.requesterId.equals(user.id)) return false;
    if (!row.departmentId.equals(user.departmentId)) return false;
    if (row.amount.compareTo(user.limit) > 0) return false;

    row.status = "APPROVED";
    row.approvedBy = user.id;
    row.approvedAt = Instant.now();
    return true;
}
```

This snippet mixes data access, authorization checks, business rules, and state mutation. It may also be missing rules around tenants, delegated authority, currencies, or approval tiers.

Do not immediately split this method into five classes based on intuition. First find and confirm examples proving the behavior to preserve.

### 7.2. Creating a Confirmed Example Table

Suppose domain experts confirm the following rules for the illustrative scope:

| ID | Initial Status | Requester / Approver | Department | Amount / Limit | Target Outcome |
|---|---|---|---|---|---|
| EX-AP-01 | SUBMITTED | Different | Same | 8M / 10M | Approved at current tier |
| EX-AP-02 | SUBMITTED | Different | Same | 12M / 10M | Requires higher approval tier |
| EX-AP-03 | SUBMITTED | Same | Same | 5M / 10M | Rejected for self-approval |
| EX-AP-04 | DRAFT | Different | Same | 5M / 10M | Rejected as unsubmitted |
| EX-AP-05 | SUBMITTED | Different | Different | 5M / 10M | Rejected for wrong scope |

These examples must include tenant, currency, and expense type if those attributes affect real policy. The simplified table represents only the core confirmed examples for the illustrative problem.

### 7.3. Characterization Tests Before Changing Code

First, run the scenarios against the legacy implementation and record actual outcomes. If `EX-AP-02` currently returns `false`, ask: is that right because this tier cannot approve, or wrong because the system must create an escalation step? Returning `false` may fail to distinguish `DENIED` from `REQUIRES_ESCALATION`.

When discrepancies are found, record them:

```text
EX-AP-02
Observed legacy result: DENIED
Expected business result: REQUIRES_HIGHER_APPROVAL
Classification: CONFIRMED LEGACY DEFECT
Decision: Refactor must explicitly represent the escalation state.
```

That keeps the team from confusing preserving behavior with preserving bugs.

### 7.4. Deriving a Deeper Model

From the examples, several concepts emerge:

- `Expense`: Aggregate Root managing the claim lifecycle.
- `ExpenseStatus`: domain status replacing free-form strings.
- `Approver`: scoped business role.
- `ApprovalLimit`: Value Object holding amount and currency.
- `ApprovalPolicy`: policy determining the proper approval tier.
- `ApprovalDecision`: meaningful outcome such as `APPROVED`, `DENIED`, `REQUIRES_ESCALATION`.
- `ApprovalRecord`: evidence of who approved and when.

An explicit decision type might look like:

```java
public enum ApprovalOutcome {
    APPROVED,
    DENIED,
    REQUIRES_HIGHER_APPROVAL
}
```

Do not use a boolean when three outcomes carry distinct business meanings. Final names and boundaries must be confirmed with domain experts.

### 7.5. Writing Specification Tests for the New Model

Illustrative JUnit example:

```java
@Test
void expenseWithinLimitCanBeApprovedByEligibleManager() {
    Expense expense = submittedExpense(
        "EX-AP-01", "employee-1", "sales", "8000000", "VND"
    );
    Approver manager = approver(
        "manager-1", "sales", "10000000", "VND"
    );

    ApprovalOutcome outcome = policy.evaluate(expense, manager);

    assertEquals(ApprovalOutcome.APPROVED, outcome);
}

@Test
void expenseAboveLimitRequiresHigherApproval() {
    Expense expense = submittedExpense(
        "EX-AP-02", "employee-1", "sales", "12000000", "VND"
    );
    Approver manager = approver(
        "manager-1", "sales", "10000000", "VND"
    );

    ApprovalOutcome outcome = policy.evaluate(expense, manager);

    assertEquals(ApprovalOutcome.REQUIRES_HIGHER_APPROVAL, outcome);
}
```

The snippet uses fixture helpers to keep focus on scenarios. In a real codebase, fixtures must build valid Aggregate states without bypassing constructors/factories responsible for protecting invariants.

### 7.6. Refactor Incrementally and Keep Evidence

A safe sequence:

1. Add characterization tests for currently observed cases.
2. Domain experts classify each outcome: right, bug, exception, or unclear.
3. Write specification tests for confirmed behavior.
4. Create domain types such as `ApprovalLimit`, `ApprovalOutcome`, and `ExpenseStatus`.
5. Move one rule out of the large service into the proper policy or Aggregate.
6. Re-run all confirmed examples after each step.
7. Compare old/new results and resolve every discrepancy with an explicit decision.
8. Remove legacy code once no consumers remain and evidence has moved to appropriate tests.

## 8. Selecting an Example Set with Good Coverage

### 8.1. Happy Path Examples

Show how the main process works. This is a starting point, not a complete test suite.

### 8.2. Boundary Examples

If the limit is 10 million, include at least:

- 9,999,999.
- 10,000,000.
- 10,000,001.

They clarify whether the condition is `less than`, `less than or equal`, or another interpretation. Never infer boundaries from variable names; ask domain experts to confirm.

### 8.3. Negative Examples

Show which conditions cause an action to be rejected:

- Wrong status.
- Wrong tenant or unit.
- Insufficient authority.
- Missing required data.
- Value outside valid domain bounds.

### 8.4. Exception Examples

Record special flows such as delegated approvers, emergency expenses, or executive-approved claims. Specify preconditions, authorized actors, scope, and expiration.

### 8.5. Time-Based and Historical Examples

A policy may change by effective date. Include examples before, at, and after policy transition points; also distinguish business effective time from system recording time.

### 8.6. Imperfect Data Examples

Long-lived systems can encounter missing data, deprecated statuses, duplicates, or external data quirks. Examples must show whether the system rejects, quarantines, repairs, or proceeds.

### 8.7. Complementing with Partitioning and Property-Based Testing

Concrete examples cannot enumerate every combination. Partition inputs by factors affecting rules and use property-based tests for universally expressible invariants.

For instance, for any valid quantity:

- Line item quantity is always greater than 0.
- Order total equals the sum of lines under the same rounding policy.
- An already approved expense cannot be approved a second time if policy forbids it.

Business examples explain critical scenarios; property tests explore many more values beyond written examples.

## 9. Maintaining Links Between Examples, Rules, Tests, and Code

### 9.1. Traceability

An example should trace cleanly:

```text
Example ID
   |
   +--> Business rule
   |
   +--> Domain term / model element
   |
   +--> Specification or characterization test
   |
   +--> Use case / Aggregate / Policy
   |
   +--> Decision record and owner
```

Example `EX-AP-03` can link to the rule "requesters do not self-approve," the test `managerCannotApproveOwnExpense`, and `Expense.approve` or its corresponding policy.

### 9.2. Put Stable IDs in Tests

You can include IDs in test names, display names, or tags:

```java
@Test
@DisplayName("EX-AP-03: requester cannot approve their own expense")
void requesterCannotApproveOwnExpense() {
    // Arrange, act, assert
}
```

IDs let you trace back to workshop notes or decision records. Do not cram all metadata into method names; keep long explanations in docs or fixtures.

### 9.3. Record Decisions That Change Behavior

If a refactor changes an outcome, save a short decision record:

- Related examples.
- Old and new behavior.
- Reason for the change.
- Authorized approver.
- Effective time.
- Required migration or rollout.
- Added/modified tests.

This helps future maintainers understand why tests no longer match legacy output.

### 9.4. Update Examples When Business Rules Change

Examples are not immutable forever. When policy changes, keep old versions or decision history if required for audit, while marking clearly which examples apply to the new version. Do not overwrite old content and erase why behavior used to differ.

## 10. Characterization Tests, Golden Masters, and Specification Tests

### 10.1. Characterization Test

Captures current output of legacy code for specific inputs. Fits when behavior is not yet fully understood or when restructuring without intending to alter behavior.

### 10.2. Golden Master Test

A Golden Master (or approval test) saves a large reference output and compares post-change output against it. It is useful for reports, documents, complex calculations, or outputs hard to assert field by field.

However, a golden master can contain non-semantic volatile data such as random IDs, current timestamps, unstable ordering, or local file paths. Intentionally normalize meaningless fields without stripping fields that genuinely need verification.

Do not accept every legacy output merely because it was previously captured. A golden master is a snapshot of current behavior; domain experts must still confirm whether that is the desired result.

### 10.3. Specification Test

Verifies agreed target behavior. Tests are usually named after confirmed rules or examples and serve long-term as executable specifications.

### 10.4. Comparing the Three Types

| Test Type | What It Proves | Limitation |
|---|---|---|
| Characterization | What the current implementation produces for chosen inputs | Does not prove that result is right for the business |
| Golden Master | Whether current output matches a reference output | Brittle if output contains unstable details |
| Specification | Whether the implementation satisfies confirmed target behavior | Finite example sets do not cover every case |

Combine them according to purpose. Do not use one type to completely replace the others.

## 11. Controlling Change During Refactoring

### 11.1. Separate Structural Refactoring from Behavior Changes

A structural change should have a readable diff and preserve outcomes for the confirmed behavior set. If behavior must change, make it a separate change with its own decision and acceptance criteria.

This separation tells the team, when a test fails, whether the cause is a refactoring mistake or a new rule.

### 11.2. Refactor in Vertical Slices

Instead of rewriting an entire module at once, pick one use case or rule group with clear examples. Move behavior in small steps:

1. Protect behavior with tests.
2. Create necessary Value Objects or domain types.
3. Move one rule into a Domain Policy or Aggregate.
4. Update adapters/application services.
5. Run tests and verify persistence/integration.
6. Delete legacy code that is no longer called.

### 11.3. Differential Testing When Two Implementations Can Run

In some systems, old and new implementations can run on controlled inputs and have their results compared. This catches discrepancies quickly, yet requires:

- Never executing side effects twice.
- Fixing time, randomness, and external responses.
- Normalizing non-semantic fields.
- Documenting approved discrepancies.
- Never letting the legacy implementation dictate production outcomes solely because it is the baseline.

### 11.4. Controlled Feature Flags or Shadow Mode

For high-risk changes, run new logic in shadow mode to compare decisions without triggering side effects. Shadow outputs must be logged safely and analyzed against examples. Feature flags support gradual rollout, yet do not replace testing and business sign-off.

## 12. When Examples Conflict or Are Insufficient

### 12.1. Record Questions Instead of Guessing

Example:

```text
Question Q-AP-07:
  Is the approval limit calculated per invoice or monthly total?

Evidence:
  EX-AP-02 shows a single invoice over 10 million requires a higher tier.
  Monthly reports show many small claims lacking enough data to confirm aggregation.

Owner: Finance Policy Owner
Status: OPEN
```

Until answered, do not write a monthly aggregation policy merely because an old table has a column named `monthlyLimit`.

### 12.2. Distinguish Timing Conflicts

Two examples can yield different outcomes because a policy changed. Check effective date, tenant, transaction type, contract version, and state before concluding they conflict.

### 12.3. Distinguish Context Conflicts

"Cancel" in the Order Context may mean requesting order cancellation; in the Fulfillment Context it may mean stopping a delivery instruction; in the Payment Context it may mean voiding authorization or issuing a refund. Anchor examples to their owning context and terminology.

### 12.4. Limit Refactor Scope When Unconfirmed

If a code branch has unclear behavior and high risk, you can keep a legacy adapter or policy narrowly scoped while gathering more evidence. You do not have to refactor every branch in the same release.

## 13. Common Mistakes

**Treating legacy code output as business specification.** It may be a bug or workaround. Separate observed from confirmed before writing final assertions.

**Using only happy path examples.** Bugs often surface at boundaries, exceptions, timing edges, and imperfect data. Add boundary, negative, exception, and historical examples.

**Examples lacking context.** A bare number or boolean fails to state actor, tenant, currency, status, or timestamp. Record Given–When–Then and rationale.

**Letting tests mirror code structure.** Testing private methods or class internals blocks refactoring. Test meaningful domain behavior and use cases.

**Locking down every output detail in golden masters.** Unstable timestamps, IDs, and ordering make tests brittle. Normalize only non-semantic fields.

**Editing tests to pass without a decision.** A failing test may prove refactoring altered behavior. Investigate and record a decision before updating expectations.

**Omitting sources and approvers.** Future readers cannot tell whether an example was an assumption, observation, or approved policy. Store provenance and confidence.

**Mixing business changes into refactors.** Makes it hard to pinpoint why behavior shifted. Separate commits/PRs or decisions by goal.

**Preserving all legacy behavior forever.** Some behavior is a confirmed bug. Mark it and plan controlled retirement.

**Assuming a few examples prove an entire rule.** Finite examples cannot cover every combination. Supplement with invariants, boundary analysis, and property-based tests.

**Ignoring Bounded Contexts.** The same word can carry different meanings. Bind examples to their context and Published Language.

## 14. Process for Using Examples as Evidence During Refactoring

```mermaid
flowchart TD
    A[Choose Bounded Context and use case] --> B[Collect examples from domain experts, operations, tickets, data, and code]
    B --> C[Standardize Given-When-Then and sources]
    C --> D[Classify CONFIRMED / OBSERVED / DISPUTED / UNKNOWN]
    D --> E[Group examples into rules, questions, and domain terms]
    E --> F[Write characterization tests for current behavior]
    F --> G[Domain experts confirm target behavior]
    G --> H[Write specification tests]
    H --> I[Refactor in small slices]
    I --> J[Re-run tests and compare discrepancies]
    J --> K{Discrepancy approved?}
    K -->|No| I
    K -->|Yes| L[Record decision, update model and traceability]
```

Execution steps:

1. Pick a use case with clear boundaries and an owner.
2. Collect real scenarios from domain experts, operations, tickets, data, and code.
3. Record Given–When–Then, rationale, source, and timestamp.
4. Classify examples by confirmation status.
5. Use Example Mapping to group into rules, examples, and questions.
6. Create characterization tests for current behavior.
7. Confirm target behavior and log bugs/exceptions.
8. Write specification tests linked to confirmed examples.
9. Refactor in small steps and re-run the test suite after each change.
10. Analyze all discrepancies, record decisions, and update traceability.
11. Keep a representative example suite alongside the new model to support future changes.

## 15. Checklist

Before and during refactoring a domain model, check:

- [ ] Examples are tied to a specific Bounded Context and use case.
- [ ] Given, When, Then, and business rationale are present.
- [ ] Source, confirmer, timestamp, and confidence level are recorded.
- [ ] Observed behavior is distinguished from accepted behavior.
- [ ] Conflicting or unclear examples are tracked as questions.
- [ ] Happy path, boundary, negative, exception, and historical examples exist.
- [ ] Examples are grouped into rules and domain terms.
- [ ] Characterization tests document legacy behavior.
- [ ] Specification tests reflect confirmed target behavior.
- [ ] Tests verify domain behavior without depending on implementation details.
- [ ] Golden masters intentionally strip unstable fields.
- [ ] Behavior changes have decisions and owner sign-off.
- [ ] Refactoring is broken into small testable steps.
- [ ] Invariants and property-based tests supplement finite examples.
- [ ] Links exist from example ID to rule, test, and model element.
- [ ] Real data used as fixtures has been anonymized and protected.
- [ ] Legacy examples are versioned/retired cleanly when policies change.

## 16. Self-Check Questions

1. Why is legacy code output not automatically a business specification?
2. What information should a Given–When–Then example contain beyond inputs and outputs?
3. How does a characterization test differ from a specification test?
4. When a characterization test captures wrong behavior, how should the team handle it?
5. How does Example Mapping help discover the domain model?
6. Why are boundary and exception examples needed alongside the happy path?
7. What risk do Golden Masters carry when output contains timestamps or random IDs?
8. How do you know whether a word in an example shares the same meaning across two Bounded Contexts?
9. During refactoring, why separate structural changes from behavior changes?
10. How should business examples link to tests and model elements?

**Suggested Answers:**

- Question 1: Legacy code can contain bugs, workarounds, or unconfirmed behavior. It only proves what the system did, not what the business wants.
- Question 2: Context, actor/role, initial state, relevant facts, action, outcome, rationale, and confirmation source.
- Question 3: Characterization records current behavior; specification checks confirmed target behavior.
- Question 4: Keep the observed evidence, classify it as a bug, ask the owner/domain expert, record a decision, and then create or update a specification test for the right behavior.
- Question 5: It organizes Story, Rules, Examples, and Questions to clarify rules, exceptions, and terminology before designing the model.
- Question 6: Rules often break at boundaries, exceptions, and rare states; the happy path alone cannot clarify those conditions.
- Question 7: Tests can fail when non-semantic data changes. Intentionally normalize those fields while preserving fields that actually carry meaning.
- Question 8: Bind examples to their owning context, term definitions, and context contracts; do not infer shared meaning solely from matching names.
- Question 9: Separation reveals whether a test failure came from refactoring breaking behavior or from an approved new policy.
- Question 10: Use an example ID linking to the rule, test name/tag, Aggregate/Policy or use case, and a decision record with an owner.

## Conclusion

Business examples are evidence that helps the development team understand what the system must do and preserve knowledge as the model evolves. Collect examples from domain experts, operations, data, and code; record full context, rationale, and sources; and distinguish observed behavior from confirmed behavior. Characterization tests guard understanding of the legacy system, specification tests guard target rules, and invariant and property-based tests broaden verification coverage. When every example links to rules, terms, tests, and decisions, the team can refactor incrementally, uncover legacy bugs, and deepen the domain model without accidentally losing what the business has already learned.
