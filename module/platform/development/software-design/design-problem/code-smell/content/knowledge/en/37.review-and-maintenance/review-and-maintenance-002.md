# Describing Smells with Evidence Rather Than Personal Style Judgments

## Learning Objectives

After this lesson, you can:

- Write code review comments grounded in observable behavior, data paths, dependencies, tests, and change history.
- Distinguish **facts**, **interpretations**, **potential impacts**, and **requests** so readers can verify each part.
- Describe code smells with concrete examples instead of labels like "bad code," "poorly written," or "not clean."
- Distinguish reproducible defects from potential risks and hypotheses needing verification.
- Ask clarifying questions before concluding that a method, class, or module has misplaced responsibilities.
- Point out counter-evidence and context that could make a structure reasonable.
- Make review requests with narrow scope, verification criteria, and clear technical rationale.
- Respond to disagreements by jointly checking contracts, callers, tests, and data instead of debating preferences.
- Choose the appropriate comment severity: blocker, required before merge, improvement suggestion, or logged for tracking.
- Document decisions and trade-offs clearly enough for future maintainers to understand why the team kept or changed a design.

## 1. Why Do Reviews Need Evidence?

A code smell is a signal that code structure may make understanding, testing, or changing difficult. A smell does not automatically prove a bug, nor does it mean the author made a mistake.

In a review, a statement like "this method is so ugly" does not tell the author what is happening, nor does it help another reviewer verify the remark. A statement like "this method calculates fees, writes an invoice, and sends an email; the fee calculation test currently has to initialize an email adapter" describes a verifiable situation.

**A useful comment describes what can be observed, explains the associated risk, and proposes a way to verify.**

Evidence-based reviews help:

- Focus on software behavior and risk.
- Avoid turning personal style differences into mandatory rules.
- Help authors understand why a change is needed.
- Allow others to reproduce or refute the comment.
- Reduce circular arguments around words like "clean," "elegant," or "best practice."
- Preserve valid exceptions when business or architectural context requires them.
- Build a decision history reusable the next time the code changes.

A reviewer's intuition that code is hard to understand may be right, yet without pointing to a location, data path, or impact, the comment remains hard to act on. Conversely, a short comment can be very powerful if it points to a specific branch, a failing test, or an unwanted dependency.

## 2. Four Layers of a Technical Comment

A review comment can be separated into four layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Fact** | What is present in the diff/code/tests? | The method calls the repository and email sender in the same flow |
| **Interpretation** | What might that indicate? | Two responsibilities may be tightly coupled |
| **Impact** | What is the concrete risk or cost? | Fee tests must spin up an email adapter; email failures can break fee tests |
| **Request/verification** | What should be done or checked next? | Can pure calculation be separated and payment/email checked at a separate boundary? |

Not every comment needs all four sentences. For an obvious bug, you can state the reproduction directly and request a fix. For design questions, keep a clear line between what is observed and what is hypothesized.

### 2.1. Example: From Judgment to Evidence

**Unhelpful comment**

> This class is terrible and violates SOLID. Please clean up the code.

Problems:

- Does not point to a specific method or behavior.
- Does not state which SOLID principle or why.
- Does not describe the impact.
- Does not specify completion criteria.
- Easily makes the author feel personally judged.

**Actionable comment**

> In `CheckoutService.submit()`, a single method checks coupons, calls the payment gateway, and writes invoices. Tests for coupon rules currently have to construct both a payment fake and a repository. This may indicate that policy and side-effect orchestration are coupled. Can the coupon decision be extracted into a pure policy, keeping payment and persistence in the application service? If all three steps must share one transaction boundary, please document that constraint so we can review how to separate them.

The second comment provides location, evidence, hypothesis, impact, and a proposal. It also leaves room for a valid transaction constraint.

### 2.2. Distinguishing Observation from Inference

Example:

- Observation: the class has 18 constructor dependencies.
- Inference: the class may be taking on multiple responsibilities.
- Impact to verify: changing one rule may force tests to construct many unrelated collaborators.
- Counter-evidence: the class might be an intentional composition root or application orchestrator.

Do not write "the class has 18 dependencies so it is definitely a Large Class." The number is data; responsibility must be verified via methods, reasons to change, callers, and tests.

## 3. A Short Process for Writing Evidence-Based Comments

Before posting a comment, follow these steps:

1. **Pinpoint location:** relevant file, class, method, branch, or line of code.
2. **Reproduce or trace:** what input enters, which methods are called, what data/side effects appear?
3. **Identify contract:** is this behavior a business requirement, API, transaction, or agreed internal rule?
4. **State facts:** describe current code/tests without labeling people.
5. **State risk:** explain the concrete impact if the structure remains or changes.
6. **Look for counter-evidence:** is there a valid reason requiring the current structure?
7. **Propose a small step:** ask a question or suggest a verifiable change.
8. **Set severity:** blocker, must fix, suggestion, or note.
9. **Re-check the comment:** can the author tell which file/test to look at and what satisfies the comment?

### 3.1. Self-Check Questions Before Sending

- Can I point to a specific location?
- Have I run tests or read callers, or am I guessing?
- Did I describe consequences rather than just saying "hard to maintain"?
- Is there another reasonable explanation for this structure?
- Am I asking for correct behavior or imposing a naming/formatting preference?
- Could my suggestion introduce unnecessary abstractions, dependencies, or migrations?
- Can I state clearly what evidence would change my mind?

If you lack evidence, ask a question or frame it as a hypothesis to investigate.

## 4. Describing Smells by Observable Signals

A code smell is usually identified from multiple combined signals. Do not rely on a single metric or single construct as a conclusion.

### 4.1. Long Method

**Observable signals:**

- The method has multiple phases with different intermediate data and goals.
- There are many conditional branches belonging to different decisions.
- Different parts of the method change for different business requirements.
- Testing one small decision requires preparing data for the entire flow.
- A block of code can be named separately to express a business step.

**Weak comment:**

> This method is too long, split it up.

**Evidence-based comment:**

> In `processRefund()`, refund eligibility checking, refund amount calculation, and calling the payment provider live in the same method. Tests for the refund limit must set up an HTTP client. Can we separate the eligibility policy from the refund dispatch step so rules can be tested independently? Keep the current order of validating before calling the provider.

**Counter-evidence to check:**

- Does the method express a continuous algorithm that is easy to read from top to bottom?
- Do the steps truly share one responsibility?
- Would splitting the method produce generic names or make the flow harder to trace?

### 4.2. Large Class

**Observable signals:**

- Groups of methods serve different use cases.
- Groups of fields/dependencies are only used by part of the class.
- Parts of the class change under different requirements and owners.
- Tests for one behavior group must set up dependencies for another group.
- A small change frequently forces edits to many unrelated tests.

**Weak comment:**

> This class violates the Single Responsibility Principle.

**Evidence-based comment:**

> `OrderManager` has a group of methods updating order status, a group generating PDFs, and a group sending notifications. The three groups use three separate sets of dependencies; status update tests have to initialize a renderer. These groups appear to have different reasons to change. Could we consider extracting document generation and notification adapters while keeping use-case orchestration here?

**Counter-evidence to check:**

- Is this a composition root or a façade designed for orchestration?
- Does the class actually own the decisions or merely delegate?
- Would splitting complicate transactions or lifecycles?

### 4.3. Duplicate Code

**Observable signals:**

- The same predicate or formula appears in multiple places.
- Code blocks change together across multiple commits.
- Updating a rule requires finding and editing multiple implementations.
- Tests show two places that should produce identical results could drift.

**Weak comment:**

> Copy-pasted code. Create a common util.

**Evidence-based comment:**

> `CheckoutPolicy` and `InvoicePolicy` use the same condition to determine whether a coupon has expired. Two recent PRs had to edit both places; current tests lack a shared fixture for expiration timing. Could we confirm both flows share the same semantics and then extract a shared policy? If invoices require a snapshot at finalization time, reading that snapshot should stay at the invoice boundary.

**Counter-evidence to check:**

- Do two syntactically similar blocks have different semantics?
- Do they belong to different bounded contexts or owners?
- Would merging create unwanted dependencies?

### 4.4. Feature Envy

**Observable signals:**

- A method reads many fields/getters of another object.
- Decisions are made based on data owned by another object.
- The method needs to know extensive internal details of a collaborator.
- Changing the other object's data structure forces edits to a method in the current class.

**Weak comment:**

> This method is in the wrong class.

**Evidence-based comment:**

> `calculateEligibility()` reads `status`, `expiresAt`, `region`, and `renewalMode` from `Subscription` and makes the eligibility decision itself. All these fields belong to subscription state. Could this rule move into behavior on `Subscription` or a policy taking `Subscription` as input? Check whether the policy also needs account data and current time before moving.

**Counter-evidence to check:**

- Is this an application service coordinating multiple aggregates?
- Does the rule depend on data from multiple owners?
- Would moving the method drag persistence or wrong-layer policies into the entity?

### 4.5. Shotgun Surgery

**Observable signals:**

- Changing one rule requires editing multiple modules.
- Multiple implementations of the same policy can drift apart.
- A small change triggers multiple PRs or release coordination.
- Commit history shows the same group of files repeatedly changing together when a rule changes.

**Weak comment:**

> Bad architecture, fix this properly.

**Evidence-based comment:**

> When changing the refund limit, the team had to update refund, invoice, and reporting. Two modules recompute the same rule; historical reporting also has a path using the current policy. Could we verify the owner of the refund policy and distinguish transaction snapshots from rules for new transactions before consolidating the logic?

**Counter-evidence to check:**

- Do the modules truly share the same semantics?
- Is the fan-out caused by copied policy or by a public contract requiring updates across consumers?
- Are there data migrations or compatibility constraints to preserve?

## 5. Java Example: Writing Review Comments from Actual Flow

Suppose a subscription renewal service has the following method:

~~~java
import java.time.LocalDate;

final class RenewalService {
    boolean renew(Subscription subscription) {
        if (subscription == null) {
            throw new IllegalArgumentException("subscription");
        }

        if (subscription.status() != Status.ACTIVE) {
            return false;
        }

        if (!subscription.expiresAt().isBefore(LocalDate.now())) {
            return false;
        }

        long amount = subscription.renewalAmount();
        PaymentResult payment = paymentGateway.charge(
            subscription.customerId(),
            amount
        );

        if (!payment.success()) {
            repository.recordFailure(
                subscription.id(),
                payment.reference()
            );
            return false;
        }

        repository.extend(
            subscription.id(),
            subscription.expiresAt().plusMonths(1)
        );
        emailSender.sendRenewalConfirmation(subscription.id());

        return true;
    }
}
~~~

The method above assumes fields `paymentGateway`, `repository`, and `emailSender`. It handles eligibility, payment, persistence, and notification in a single flow.

### 5.1. Judgment-Only Comment

> This method is messy. SRP violation. Please refactor.

The comment does not state:

- Which branch poses a risk?
- Which tests are affected?
- How are transaction/payment/email related?
- Which behaviors must the refactor preserve?
- What should the author do first?

### 5.2. Evidence-Based Comment

> In `renew()`, eligibility, charging, persistence, and email notification sit inside the same method. Tests for eligibility currently have to set up `paymentGateway` and `emailSender`, even when not verifying those side effects. Could `RenewalPolicy` be extracted taking subscription and current date as inputs, keeping charging/persistence in the application flow? If notification must live inside the same transaction/outbox flow, preserve that contract and check the corresponding integration tests.

The comment does not claim the method is definitely wrong. It states test-setup evidence, a hypothesis about responsibilities, and a direction for verification.

### 5.3. One Refactoring Option for Discussion

~~~java
import java.time.LocalDate;

final class RenewalPolicy {
    boolean isEligible(Subscription subscription, LocalDate today) {
        return subscription != null
            && subscription.status() == Status.ACTIVE
            && subscription.expiresAt().isBefore(today);
    }
}

final class RenewalService {
    private final RenewalPolicy policy;
    private final SubscriptionRepository repository;
    private final PaymentGateway paymentGateway;
    private final NotificationPublisher notificationPublisher;
    private final java.time.Clock clock;

    RenewalService(
        RenewalPolicy policy,
        SubscriptionRepository repository,
        PaymentGateway paymentGateway,
        NotificationPublisher notificationPublisher,
        java.time.Clock clock
    ) {
        this.policy = policy;
        this.repository = repository;
        this.paymentGateway = paymentGateway;
        this.notificationPublisher = notificationPublisher;
        this.clock = clock;
    }

    boolean renew(Subscription subscription) {
        LocalDate today = LocalDate.now(clock);

        if (!policy.isEligible(subscription, today)) {
            return false;
        }

        PaymentResult payment = paymentGateway.charge(
            subscription.customerId(),
            subscription.renewalAmount()
        );

        if (!payment.success()) {
            repository.recordFailure(
                subscription.id(),
                payment.reference()
            );
            return false;
        }

        repository.extend(
            subscription.id(),
            subscription.expiresAt().plusMonths(1)
        );

        notificationPublisher.publishRenewalConfirmation(
            subscription.id()
        );
        return true;
    }
}
~~~

This is only an illustrative design direction, not an immediately applicable patch. It assumes the types and contracts exist. Before choosing it, verify:

- Is the notification published post-commit or inside an outbox?
- Does the payment call have an idempotency key and retry behavior?
- Should the subscription be re-read inside a transaction?
- Which business timezone does the clock use?
- If payment succeeds but persistence fails, how is recovery handled?
- Must the old `RenewalService` API be preserved for existing callers?

Without answers, the reviewer should ask for clarification rather than asserting the option above is right.

## 6. Writing Comments by Severity

Not every piece of feedback is a blocker. Consistent severity levels help authors know what must be resolved before merge.

| Level | When to Use | How to Write |
| --- | --- | --- |
| **Blocker** | Confirmed bug, data loss, security issue, or contract violation | State reproduction, consequence, and required fix condition |
| **High** | Major risk with strong evidence that may cause regressions | State data path/tests/consumers and request verification |
| **Medium** | Concrete maintainability or testability cost without a current defect | Propose a small change and explain the benefit |
| **Low / Nit** | Minor agreed readability/convention detail with small impact | Cite the specific rule or convention |
| **Suggestion** | Non-mandatory improvement direction | Phrase as a question or invitation to consider |
| **Question** | Missing context or unclear contract | Ask about rationale, callers, or expected behavior |

Severity should be based on impact and certainty, not on strong wording.

### 6.1. When Is a Comment a Blocker?

Examples:

- A branch lets unauthorized users read sensitive data.
- A retry can produce duplicate payments.
- A migration deletes data without a backup/forward plan.
- A public API is changed while consumers actively use it.
- A test proves an important boundary fails and the regression is reproduced.

Do not use blocker solely because the reviewer prefers a different naming style.

### 6.2. When Should Suggestion Be Used?

Examples:

- A method name could be more specific, though it causes no misunderstanding now.
- Guard clauses could reduce nesting, though current code remains clear.
- A helper could be extracted for reuse, though no second need exists yet.
- A metric suggests watching a code area, though no impact evidence exists yet.

Suggestions must leave room for the author to weigh options. Do not disguise mandatory demands with assertive phrasing, or vice versa.

## 7. Neutral Language: What to Write and What to Avoid

| Avoid | Write Instead |
| --- | --- |
| "This code is ugly." | "This branch handles both validation and persistence; the two behaviors could be tested separately." |
| "You don't understand SRP." | "The class has two groups of methods changing for two different requirements." |
| "This is the wrong way to do it." | "Under the current contract, this approach may miss the request retry case." |
| "Don't write code like this." | "In this module, convention requires injecting the repository via constructor so tests can substitute it." |
| "Code is too complex." | "The method has three nesting levels and two payment-calling branches; tests currently do not cover the timeout branch." |
| "Make a util." | "Two callers apply the same predicate; if semantics match, the policy can live at a shared owner." |
| "You copy-pasted." | "These two blocks share the same condition and output; changing the rule currently requires updating both." |
| "This is amateur." | "I don't see tests or contracts protecting null/empty cases at this boundary." |
| "Make the code cleaner." | "Could we name the fee calculation steps so readers distinguish subtotal, discount, and taxable amount?" |
| "Obviously wrong." | "When the input is today's expiration date, this condition returns false; is that the intended behavior?" |

### 7.1. Avoid Attributing Motives or Competence

Do not write:

- "You're lazy with tests."
- "You always do this."
- "The previous author didn't know how to design."
- "Everyone knows this is bad practice."

Reviews evaluate the diff and code risk. If there is a process or ownership issue, discuss it separately with the person in charge rather than attributing character traits to the author.

### 7.2. Use Questions When Context Is Unclear

Good questions are not beating around the bush. They pinpoint exactly what is unknown:

- "Which jobs call this method outside the API path?"
- "Must invoices keep a snapshot of the policy version once a transaction is finalized?"
- "Do any consumers depend on the current event ordering?"
- "Do both bounded contexts share the same definition of expiration date?"
- "Which test protects the case where payment succeeds but repository times out?"

Once answered, update the comment. Do not keep defending an old hypothesis when new evidence refutes it.

## 8. What Evidence Is Strong Enough?

Not every comment needs a complete reproduction. However, the strength of the wording must match the evidence.

### 8.1. Evidence Ladder

| Evidence Level | Example | Phrasing |
| --- | --- | --- |
| Direct observation | Code has two repository writes | "The method currently issues two write operations..." |
| Reproducing test | Specific test input fails | "Test X fails with input Y; expected A, actual B." |
| Cross-checkable trace/log | Trace shows email called before commit | "Trace on a sample request shows..." |
| Change history | Multiple PRs edited two policies together | "In the N change sets checked..." |
| Metric | Fan-out/complexity exceeds baseline | "Metrics suggest this area is worth reviewing..." |
| Unverified inference | Possible Feature Envy | "This may indicate...; need to check callers..." |
| Style opinion | Reviewer prefers a formatting style | "I prefer...; this is only a suggestion." |

Do not elevate metrics or inferences into facts. Nor should a clear reproduction be watered down with "maybe."

### 8.2. Using Minimal Examples

A comment can include input and output:

~~~text
Input:
- status = ACTIVE
- expiresAt = 2026-03-10
- today = 2026-03-10

Observed:
- isEligible() returns false

Question:
- Does the contract specify that a subscription expiring today remains active until end of day?
- If yes, this boundary test needs to protect it clearly; if no, document the rule/timezone so callers understand.
~~~

Minimal examples let everyone discuss the exact same behavior instead of inferring from method names.

### 8.3. Do Not Share Sensitive Data in Comments

When using logs, traces, or production samples:

- Redact/mask tokens, secrets, emails, phone numbers, and personal identifiers.
- Do not paste full production payloads without authorization.
- Use sanitized fixtures or fake IDs.
- Excerpt only the data needed to prove the point.
- Follow the organization's access controls and retention policies.

Good evidence must be verifiable without exposing unnecessary data.

## 9. Look for Counter-Evidence Before Concluding

A fair review looks for both evidence supporting and evidence refuting a hypothesis.

Hypothesis example: "`OrderService` is a Large Class."

Supporting evidence:

- PDF generation methods and status update methods have different owners.
- The renderer dependency is used only by the PDF method group.
- Status tests must construct the renderer.
- Commit history shows the groups change independently.

Counter-evidence:

- `OrderService` is an application orchestrator by design.
- The methods belong to one transaction and one use case.
- The renderer is injected via an adapter and status tests do not actually need to instantiate it.
- Splitting the class would expose domain objects or create dependency cycles.

A reasonable conclusion might be:

> There are signs worth revisiting the PDF method group, though not yet enough evidence to split the entire `OrderService`. For now, let's check how tests initialize dependencies and clarify ownership of document generation.

Counter-evidence does not weaken the reviewer. It sharpens proposals and reduces unnecessary refactoring.

## 10. Review Comment Examples by Situation

### 10.1. Comment on Long Method

**Context:** `importCustomer()` reads a CSV file, normalizes data, checks duplicates, writes to the database, and sends emails.

Comment:

> In `importCustomer()`, CSV parsing and database writes sit in the same flow. When testing validation of a single data row, fixtures must create a repository and email sender. Can parsing/validation be separated as pure logic to test row by row? Keep the current validation order and duplicate-handling policy.

Evidence to attach:

- Current test setup.
- One valid input and one invalid input.
- Which side effects must be preserved.
- How duplicate behavior is verified.

### 10.2. Comment on Duplicate Code

**Context:** Two services both calculate expiration dates but use different timezones.

Comment:

> Both expiry calculation snippets share the same form, but one uses the tenant's timezone and the other uses UTC. Before extracting a shared helper, confirm the intended semantics. If the two contracts differ, keep separate boundaries and name them clearly; if the rule is identical, a single policy taking an explicit `ZoneId` can be used.

This comment avoids merging code purely for syntactic similarity.

### 10.3. Comment on Feature Envy

**Context:** `ReportService` reads multiple `Invoice` fields to compute overdue status.

Comment:

> `isOverdue()` reads `dueDate`, `paidAmount`, and `status` from `Invoice` and makes the decision itself. If the overdue rule belongs to the invoice lifecycle, the behavior could move to `Invoice` or an `InvoicePolicy`. Before moving, check whether reports require a separate timezone and as-of date.

### 10.4. Comment on Shotgun Surgery

**Context:** Changing the retry limit requires editing payment, billing, reconciliation, and tests.

Comment:

> The retry limit is declared in four places and recent commits tend to update them together. Could we confirm whether this is one shared policy or four separately owned configurations? If semantics match, choose an owner and contract; if they differ by bounded context, give them distinct names and document why they stay separate.

### 10.5. Comment on Global Data

**Context:** Tests pass individually but fail when the suite runs in parallel due to static mutable configuration.

Comment:

> Test A mutates `PricingConfig.discountPercent` and does not restore it afterward. When the suite runs in parallel, Test B can read the modified config. Could config be passed via constructor or state reset in fixtures? Also confirm production paths do not mutate global config between requests.

### 10.6. Comment on Dead Code

**Context:** An old method has no references in the IDE.

Comment:

> No direct call sites for `legacyCalculateFee()` appear in current source search. Before deleting, check reflection, DI registration, scheduled jobs, scripts, or consumers outside the repository. If no callers remain, the method and tests protecting only the old implementation can be removed.

Do not conclude dead code solely because the IDE finds no references.

## 11. Review Conversations During Disagreements

Review is a collaborative activity to reduce risk. Disagreements should be resolved with contracts and evidence.

### 11.1. Example: Reviewer Suspects Feature Envy

**Reviewer:**

> `calculateRenewalDate()` reads multiple fields of `Subscription`. Can this method move to `Subscription`? I want to check who owns this rule.

**Author:**

> The rule also depends on the tenant's billing calendar, not just subscription data. `Subscription` has no knowledge of tenant config.

**Reviewer:**

> Thanks for the context. Could it stay in a `RenewalPolicy` taking `Subscription` and `BillingCalendar` as inputs? I want to ensure the policy has one tested place without pulling tenant dependencies into the entity.

**Outcome:**

Both adjust the hypothesis: the method need not belong to the entity. A separate policy can be the proper owner. Review succeeds when dependencies and responsibilities become clearer, not when the reviewer wins an argument.

### 11.2. Example: Author Objects to Splitting a Class

**Reviewer:**

> The PDF method group has different dependencies and reasons to change from order state. It looks worth splitting.

**Author:**

> This is a small module, and PDFs are generated inside the same transaction to ensure consistent snapshot data.

**Reviewer:**

> The transaction boundary is an important constraint. Could orchestration stay in the application service while moving rendering into a collaborator invoked within the same transaction context? Check whether the adapter needs access to the managed entity or can accept an immutable snapshot.

**Outcome:**

No mechanical splitting. The team defines boundaries based on transactions and ownership.

### 11.3. When Is a Business Decision Maker Needed?

If the debate involves:

- Discount application order.
- Invoice locking timing.
- Retry or grace period policies.
- Access permissions.
- Data retention.
- Consumer contracts.

Reviewers and authors should not pick semantics by preference. Log the question, list options, and invite business/architecture owners to decide.

## 12. Writing Verifiable Comments

A good comment should contain at least one of the following forms of evidence:

### 12.1. Reproduction

~~~text
Reproduction:
1. Create an ACTIVE subscription with expiresAt = 2026-03-10.
2. Set the test clock to 2026-03-10 UTC.
3. Call isEligible().
4. Observe result false.

Expected behavior:
Unspecified; need to confirm same-day expiration policy.

Review request:
Add a boundary test and document timezone/contract before changing the condition.
~~~

### 12.2. Dependency Path

~~~text
Observed dependency path:
CheckoutTest
  -> CheckoutService
      -> InvoiceRepository
      -> PdfRenderer
      -> EmailSender

Impact:
Tests for coupon policy must instantiate unrelated adapters.

Question:
Can pure policy be separated from orchestration to test coupons without setting up PDF/email?
~~~

### 12.3. Change History

~~~text
Observed history:
- 4 change sets modified the same coupon predicate in checkout and invoice.
- One fix missed invoice and produced differing totals.

Risk:
The rule may be scattered.

Request:
Verify whether both flows share semantics and owner before extracting a shared policy.
~~~

### 12.4. Contextualized Metric

~~~text
Observed metric:
- Fan-out: 16 dependencies
- Baseline for modules in the same role: 5-8
- 6 dependencies are used only in PDF methods

Interpretation:
There may be a distinct responsibility group.

Request:
Check callers and transaction boundaries before proposing Extract Class.
~~~

Do not use this metric template without actually measuring. The values are only formatting examples.

## 13. Certainty Levels and Phrasing

| Certainty | Signal | Phrasing |
| --- | --- | --- |
| High | Clear reproduction or contract violation | "Test X reproduces..." / "Contract Y requires..." |
| Medium | Multiple matching signals but partial context missing | "Signals suggest..." / "Could be..." |
| Low | Only metrics or readability impressions | "Worth checking..." / "I'd like to understand..." |

Do not use "definitely," "always," or "never" if the evidence is a single example. Nor should a reproduced bug be softened with "perhaps."

### 13.1. Stating Conditions That Refute the Hypothesis

Example:

> I suspect this is Duplicate Code because both policies use the same predicate and rounding. If invoices intentionally lock the rule at issuance time while checkout always uses the latest policy, the two semantics may differ. Please verify versioning before merging them.

Refutation conditions tell others what information needs to be supplied.

## 14. From Review Comment to Decision and Follow-Up

Not every comment leads to refactoring in the current PR.

### 14.1. Possible Outcomes

- **Fix now:** confirmed bug or contract violation.
- **Refactor in this change:** directly related structure with a safety net.
- **Create follow-up:** real issue, but current scope is too wide.
- **Document exception:** structure kept due to specific constraints.
- **Monitor:** signals exist but insufficient evidence.
- **No change:** counter-evidence shows current structure is appropriate.

### 14.2. What Does a Follow-Up Item Need?

If creating a debt item:

- Location/module and use case.
- Observed facts.
- Risks and impact.
- Evidence and confidence level.
- Unknowns.
- Owner and review trigger.
- Completion criteria.

Do not create vague "clean up code" items and leave them unowned in the backlog.

### 14.3. Closing Comments with Evidence

When the author updates the PR, the reviewer should verify exactly what was requested:

- Do the new tests reproduce the case?
- Have dependencies changed as intended?
- Is existing behavior preserved?
- Were new contracts or migrations introduced?
- Was the impact reduced, or merely shifted to another class?

If a comment is resolved with a sound explanation, record the context and close the comment. Do not demand code changes just to hold onto an initial stance.

## 15. Non-Judgmental Review Checklist

### 15.1. Before Commenting

- [ ] Identified relevant location and behavior.
- [ ] Read necessary callers or tests.
- [ ] Separated facts from hypotheses.
- [ ] Checked contracts and business constraints.
- [ ] Considered counter-evidence.
- [ ] Evaluated impact rather than just looking at metrics.
- [ ] Kept proposals within review scope.

### 15.2. While Writing Comments

- [ ] Used neutral language focused on code.
- [ ] Pointed to specific inputs/branches/dependencies/tests.
- [ ] Explained risks or costs.
- [ ] Stated clear questions or verification requests.
- [ ] Chose severity proportional to evidence.
- [ ] Distinguished mandatory requests from suggestions.
- [ ] Avoided attributing motives or competence to the author.

### 15.3. When Finishing the Review

- [ ] Blockers are resolved or have an owner decision.
- [ ] Follow-ups have owners and triggers.
- [ ] Exceptions have documented rationale.
- [ ] Related contracts and tests are updated.
- [ ] No comments remain open solely over style disagreements.
- [ ] The review verdict accurately reflects remaining evidence.

## 16. Common Mistakes

1. **"This code is ugly."** Does not identify a signal or impact.
2. **"Violates SOLID."** Does not name the specific principle, responsibility, or dependency.
3. **"Long method so it must be split."** Line count alone does not prove multiple responsibilities.
4. **"Class with many dependencies is a Large Class."** It could be an orchestrator or composition root.
5. **"Two similar snippets must become a common util."** Semantics and owner must be verified.
6. **"Feature Envy means moving the method into the entity."** The policy may depend on multiple owners.
7. **"High fan-out is always bad."** Module role determines how to interpret the metric.
8. **"No call sites means dead code."** Reflection, jobs, and external consumers may invoke it.
9. **"Reviewers must supply a complete solution."** Sometimes questions and evidence are the right step before choosing a solution.
10. **"Author disagreeing means resisting review."** The reviewer may be missing context.
11. **"Longer comments are more convincing."** Comments need sufficient evidence, not every passing thought.
12. **"Every suggestion must be fixed immediately."** Do not turn preferences into blockers.
13. **"Metric above threshold is a bug."** A metric is a signal, not a behavioral failure.
14. **"Passing tests prove there are no smells."** Tests may not verify responsibilities or change fan-out.
15. **"Code review is where the whole system gets redesigned."** Keep scope focused and create follow-ups when needed.
16. **"Renaming variables is mandatory refactoring."** Request only if names mislead or violate agreed conventions.
17. **"Previous authors knew nothing."** Avoid personal historical judgments; consider constraints at the time the code was written.
18. **"Best practices always apply."** Consider context, compatibility, and trade-offs.
19. **"No evidence means no problem."** Investigation or monitoring may be needed.
20. **"One incident means a rewrite is needed."** A small fix or containment may suffice.
21. **"Review comments are verdicts."** Comments are part of a verification process.
22. **"Must win the debate."** The goal is reducing risk and clarifying decisions.
23. **"All comments should use the same severity."** Severity depends on impact and certainty.
24. **"All cleanup belongs in the current PR."** Broad scope increases risk and hurts reviewability.
25. **"If the author changed what was asked, no re-check is needed."** Actual results must be verified.

## 17. Practice Exercises

### Scenario A — Comment on a Long Method

An 80-line method validates requests, calculates fees, saves orders, and sends emails. The reviewer wants Extract Method.

Write a comment containing:

- Specific location/behavior.
- Evidence from tests or dependencies.
- Impact if left unchanged.
- A question or proposal.
- Counter-evidence that could change your mind.

### Scenario B — Two Similar Snippets

Checkout and invoice share the same coupon predicate but differ in evaluation timing.

Answer:

1. Which facts have been observed?
2. Which semantics remain unclear?
3. What would prove this is Duplicate Code?
4. What would prove these are two separate contracts?
5. Write a comment without immediately demanding a common util.

### Scenario C — High Fan-Out Metric

An application service has 17 dependencies yet coordinates only a single use case.

Write:

- One sentence stating the fact.
- One hypothesis about responsibility.
- One piece of counter-evidence.
- One caller/test check.
- Appropriate severity and rationale.

### Scenario D — Test Failure Due to Event Ordering

After refactoring, an event is published before commit. The reviewer has a trace showing a consumer reading data that does not exist yet.

Write a blocker comment including reproduction, impact, and acceptance criteria.

### Scenario E — Author Objects

The author says the long method reflects a continuous algorithm and splitting it will make the flow harder to follow.

Write a response asking about contracts, tests, and algorithm structure. State what evidence would make you agree to keep it as-is.

### Scenario F — Old Code Without References

The IDE finds no call sites for a legacy method.

List indirect invocation paths to check before deletion and write a comment with the appropriate certainty level.

### Synthesis Exercise — Rewrite Five Comments

Rewrite the following using the fact → impact → request template:

1. "This code is super messy."
2. "This class violates SRP."
3. "Stop copy-pasting."
4. "This method is stupid."
5. "Refactor to make it cleaner."

Each new comment must:

- Point to a location or behavior.
- Provide evidence or state what needs verification.
- State a concrete impact.
- Propose a verifiable next step.
- Avoid judging the author's competence or motives.

## Takeaways

**Code smell review evaluates software structure risk, not personal style or competence.** Point to specific locations, inputs, dependencies, tests, history, or metrics; separate facts from inferences; explain impacts; look for counter-evidence; and propose small, verifiable steps. Match severity to consequences and certainty. Ask questions when context is missing; create owned, triggered follow-ups when issues exceed PR scope. **A good comment enables authors and other reviewers to jointly inspect a technical issue, even when their coding styles differ.**
