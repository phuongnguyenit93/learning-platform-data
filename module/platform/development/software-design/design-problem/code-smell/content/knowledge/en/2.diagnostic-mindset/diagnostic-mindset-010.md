# Recording Unknowns and Verification Criteria Before Editing

## Lesson Objectives

In the **Diagnostic Mindset** chapter, spotting **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy**, or **Shotgun Surgery** is only the starting point. A code smell signals a structure that *may* hurt maintainability; it does not yet prove the root cause, severity of risk, or right refactoring technique. Especially when code involves state, integrations, and business rules, a seemingly small edit can alter observable behavior.

After this lesson, you will be able to:

- Distinguish **known facts**, **hypotheses**, **assumptions**, and **unknowns** while reading code.
- Record open questions in a verifiable format along with impact, evidence sources, and completion criteria.
- Design verification approaches using source code, business docs, call sites, tests, logs/traces, and maintenance metrics.
- Decide when evidence is sufficient to refactor, when to narrow scope, or when to pause a high-risk change.
- Explain why the same code smell sometimes calls for different handling strategies.

The goal is not to fill out a lengthy form. The goal is to **turn uncertainties into explicit questions and concrete checks**, so anyone modifying code knows which contracts they are protecting.

## 1. Why Record “Unknowns” Explicitly?

Consider a comment in a code review:

> “This class is too big; extracting subscription cancellation into a separate service is safe because we're just moving code elsewhere.”

That statement contains at least three unproven points:

1. Which methods in the class genuinely belong to the same responsibility?
2. Which callers, event consumers, or jobs rely on cancellation behavior?
3. Does moving code alter transactions, external side-effect ordering, retries, or state access permissions?

Without writing those questions down, a team easily jumps from **a structural observation** to **a design decision** without an evidence bridge.

An unknowns log is useful because it:

- Prevents reasoning like “found no callers” from turning into “nobody uses this.”
- Keeps a clear boundary between confirmed facts and personal guesses.
- Helps prioritize checking what could break contracts before editing visible code.
- Makes the rationale for choosing or rejecting a refactoring reviewable.
- Allows updating conclusions as new evidence emerges instead of defending an initial hunch.

### Four Types of Statements to Distinguish

| Category | Meaning | Diagnostic example |
| --- | --- | --- |
| **Confirmed observation** | Can point directly to specific data, code, or test results | “Both handlers currently call the same `cancelSubscription` method.” |
| **Hypothesis** | An explanation or prediction that may turn out true or false | “Both handlers may share the same refund policy.” |
| **Provisional assumption** | Something relied upon to continue analysis, not yet fully evidenced | “Assuming the job only processes expired subscriptions.” |
| **Unknown** | An important question currently lacking a certain answer | “When a refund webhook arrives late, where is final status decided?” |

A quality hypothesis needs a **way to be refuted**. For instance: “If API cancellation and expiration cancellation share the same rule, then for identical state and timing, both produce the same refund decision.” Finding just one business-confirmed exception refutes the “same policy” hypothesis.

“Unknown” does not mean “buggy.” It reflects the analyst's current state of knowledge.

## 2. Lock the Change Question Before Researching

Before broadening the search, briefly write down the context:

**What proposal is under review?** Example: “Move subscription cancellation refund rules out of `SubscriptionManager` to reduce class responsibilities and avoid editing multiple spots when policy changes.”

**What behavior must be preserved?** Example: “Do not issue invalid refunds; subscription status, access entitlements, and notifications must reflect confirmed business outcomes.”

**What is the initial verification scope?** Example: “Both API and scheduled job call paths, payment adapter, subscription repository, cancellation event, and discovered consumers.”

A sufficiently specific goal statement distinguishes four kinds of work:

- **Pure refactoring:** changes internal structure while preserving observable contracts.
- **Bug fix:** intentionally changes confirmed faulty behavior.
- **Business change:** updates rules for new requirements.
- **Integration contract change:** APIs/events/schemas may need versioning or a compatibility plan.

These four categories have distinct verification criteria. Never lump them under a vague description like “clean up subscription code.”

## 3. Finding Unknowns in Places Easily Overlooked

Ask questions along the following dimensions. This is a **risk-filtered prompt list**, not a demand to research every item for every function.

| Check dimension | Typical open questions | Why it affects the edit decision |
| --- | --- | --- |
| **Business rules** | Immediate cancel or end-of-period? Prorated refund? | Two similar code blocks may serve different rules |
| **Caller contracts** | Who calls; what return types, error codes, side effects do they rely on? | Changing order or error types can break callers |
| **State and ownership** | Who owns `status`, entitlements, and payment data? | Wrongly placed `Move Method` can scatter invariants |
| **Transactions and concurrency** | Can two cancel requests run at once? What constraints link DB updates and gateway calls? | Splitting logic can expose race conditions or half-done states |
| **Async and retries** | Are events at-least-once? Does the job retry on timeout? | Increases risk of duplicate notifications/refunds |
| **Data compatibility** | Are there legacy records, null fields, or inherited statuses? | New code might only work on fresh sample data |
| **Deployment and ops** | Are there consumers in other repos, feature flags, or old client versions? | Searching one repo does not show the full picture |
| **Tests and observability** | Which error cases lack tests; do logs trace a single request end-to-end? | Cannot yet prove behavior is preserved |

Code smell signs help focus the questions:

- **Long Method:** which branches are independent rules, and which must share a transaction? Does `Extract Function` alter side-effect ordering?
- **Large Class:** which fields are mutated by multiple methods; are there distinct invariant groups? Who may create and update the object?
- **Duplicate Code:** do two syntactically matching blocks share semantics, effective timing, and exception handling?
- **Feature Envy:** does the rule belong to the object holding data or is it orchestration across systems? Does the proposed target object truly enforce invariants?
- **Shotgun Surgery:** which files change together for one rule; does scatter come from duplicated policy, versioned contracts, or channel-specific rules?

Do not conclude “there is a smell” solely from line, method, or file counts. Those numbers help **pick where to investigate**, rather than replacing context.

## 4. Unknowns Log Template

Put a small table in the issue, ticket, or pull request description. Each row should answer: **what we don't know, how it impacts us, what evidence is needed, and when it counts as verified**.

| Field | Useful entry |
| --- | --- |
| **ID / topic** | U-01 – Cancellation refund condition |
| **Specific question** | When canceling an annual subscription mid-term, which cases receive partial refunds? |
| **Current assessment** | One code branch calls the gateway; no clear policy seen yet |
| **Impact if misunderstood** | Incorrect money, customer complaints, accounting mismatch |
| **Evidence required** | Approved policy, call sites, gateway contract, existing tests |
| **Closure criteria** | Rule matrix by plan/timing exists, business owner confirms, representative tests pass |
| **Owner / status** | Assignee; `OPEN`, `VERIFIED`, `REFUTED`, or `DEFERRED` |
| **Source and timestamp** | Code/commit path, doc version, test run, verification date |

### Writing Testable Questions

Weak question: “Is this code okay?”

Better question: “Under two concurrent cancel requests with the same subscription ID, can the system invoke refund twice? Verify by inspecting idempotency keys, storage constraints, and an integration test with two competing flows.”

Weak question: “Surely nobody uses the old event anymore?”

Better question: “Are any consumers currently reading `SubscriptionCancelled` version 1? Verify via schema registry, subscription configs across relevant environments, and integration teams; if data is insufficient, mark scope as unknown.”

**Every open question needs a stopping point**: an artifact strong enough to confirm/refute, an authorized person to answer the business question, or a clear reason why it cannot yet be settled.

## 5. End-to-End Example: Extracting Subscription Cancellation

Suppose we are inspecting the TypeScript snippet below. This is **illustrative code for analysis**, not a complete production design:

```ts
async function cancelSubscription(subscriptionId: string) {
  const subscription = await subscriptionRepo.get(subscriptionId);
  if (!subscription) throw new Error("SUBSCRIPTION_NOT_FOUND");

  if (subscription.status === "CANCELLED") {
    return { status: "CANCELLED" };
  }

  if (subscription.plan === "YEARLY") {
    await billingGateway.refundLastPayment(subscription.accountId);
  }

  subscription.status = "CANCELLED";
  await subscriptionRepo.save(subscription);
  await eventBus.publish({
    type: "SubscriptionCancelled",
    subscriptionId
  });

  return { status: "CANCELLED" };
}
```

A reviewer sees billing logic, persistence updates, and event publishing in one spot. There may be signs of a class carrying too many responsibilities. Yet **it cannot yet be claimed** that simply extracting `RefundService` or moving the method to `Subscription` is safe.

### Record Important Unknowns First

| ID | Unknown / hypothesis | Risk if wrong | Verification method | Completion criteria |
| --- | --- | --- | --- | --- |
| U-01 | Must every annual plan refund the latest payment? | Wrong refund amount; breaks contract rules | Compare cancellation policy, contracts, and business test cases | Confirmed rule matrix for each relevant case |
| U-02 | Should calling again when already cancelled always succeed? | Callers receive unexpected response | Read API contract, call sites, retry tests | Confirmed response and side effects on repeated calls |
| U-03 | How does the gateway support idempotency or timeout reconciliation? | Double refund on retries | Read adapter/integration contract and failure tests | Verified mechanism locking one refund per request |
| U-04 | Do API cancellation and scheduled-job cancellation share the same meaning? | Wrongly merging two distinct policies | Find callers, read inputs and rules of each flow | Behavior comparison table stating commonalities and exceptions |
| U-05 | When `save()` or `publish()` fails after refund, how does the system recover? | Billing, DB, and consumers out of sync | Inspect transactions/outbox, retries, traces, failure tests | Recovery mechanism documented for each failure point |
| U-06 | Who reads `SubscriptionCancelled` events and which fields do they use? | Breaks external consumers | Search schemas, consumers, broker configs, integration owners | Confirmed contracts to preserve or migration plan |

**The initial status of all six items is `OPEN`.** A simple-looking method does not make these questions vanish on their own.

### Example: Updating a Row from Unknown to Evidenced Conclusion

Initially:

```text
ID: U-04
Question: Do API and scheduled job cancellation share the same policy?
Hypothesis: Yes, should share one refund function.
Status: OPEN
```

Suppose after reading docs and asking the business owner, we discover:

- The API handles user-requested cancellations, eligible for refunds under specific conditions.
- The job cancels expired subscriptions and must not issue automatic refunds.

Then, **the “same refund policy” hypothesis is refuted**. Pure operations such as updating status or building events might still be shared, yet all logic cannot be merged into one refund rule.

Record the conclusion as:

```text
ID: U-04
Status: REFUTED
Conclusion: Both flows have different refund policies.
Evidence: <path to policy docs and corresponding tests>
Design implication: Keep refund decisions separate per context;
                    share mechanisms only where contracts truly match.
```

This is a **hypothetical outcome to illustrate updating evidence**, not information about a real system.

## 6. Verify with What? Match Evidence to the Question

No single source is always the most trustworthy in every case. Current code shows what executes, yet does not prove it is the right business behavior. Product docs describe intent, yet may lag behind deployment. Tests lock behavior, yet might merely lock a historical bug.

| Source | Answers well | Limitations to note |
| --- | --- | --- |
| **Reading code and call sites** | Call flows, conditions, mutations, contracts used within repo | Misses cross-repo integrations or dynamic dispatch |
| **Business requirements and owners** | What *should* happen under current rules | Must confirm version, effective dates, and exceptions |
| **Unit / characterization tests** | Current outcomes for concrete inputs | Does not prove alignment with requirements or untested cases |
| **Integration / contract tests** | Adapter, DB, message, and failure-path contracts | Fakes/stubs may not fully mimic external services |
| **Traces, metrics, and logs** | Actual execution paths, frequencies, errors, retries, latency | Reflects observed samples only; cannot prove no other callers exist |
| **Commit history / bug reports** | Past edit rationales, co-changed spots, regression bugs | Causes and policies may have changed over time |
| **Integration / schema docs** | Event names, fields, semantics, compatibility versions | Must cross-check against live producers/consumers |

When recording evidence, note **specific source, version or commit, and verification date**. Saying “checked tests” is not enough for reviewers to re-verify.

### Metrics Assisting Investigation

Several metrics help prioritize which questions need clarifying:

- **Cyclomatic complexity / cognitive complexity:** branch counts and tracking difficulty, highlighting which error paths are easy to overlook.
- **Fan-in / fan-out:** caller and dependency counts, spotting large blast radii.
- **Change coupling:** files frequently edited together when one policy changes.
- **Regression bug history:** types of bugs appearing around a feature during edits.
- **Behavioral test coverage:** whether error branches, retries, concurrency, and integrations are protected.

Metrics do not automatically conclude “split this.” A long pure calculation function can be safer than a short wrapper calling three external systems.

## 7. Turning Unknowns into Verification Criteria Before Editing

Good criteria should be **observable, scoped, and pass/fail**. Compare:

| Vague statement | More concrete verification criterion |
| --- | --- |
| “Preserve behavior” | For the approved cancellation matrix, before/after API returns identical status, error codes, and side effects when doing pure refactoring |
| “No duplicate refunds” | The same cancellation request sent repeatedly or concurrently per defined scenario triggers only one valid gateway refund effect or verified idempotency/reconciliation |
| “Don't break consumers” | Existing event/schema contract tests continue passing; consumers are confirmed not to lose fields or change semantics without a version transition |
| “More maintainable code” | Changing a chosen refund rule only updates the owning policy, related tests pass, without editing corresponding branches in multiple places |
| “All tests are green” | Test inventory covers success, business denial, retry, timeout, post-side-effect failure, and concurrency matching impact scope |

Pre-refactoring verification criteria should split into two groups.

**Group A – Criteria to verify for design decisions:** who owns the rule; whether contexts share semantics; which side effects have ordering constraints; which callers or consumers need contract preservation.

**Group B – Criteria to pass after implementation:** the agreed behavior set yields equivalent outcomes; integration/contract tests do not regress; no unintended shifts in state, events, or timing; relevant operational metrics show no anomalies during rollout per system process.

Do not set an arbitrary “100% coverage threshold” as absolute proof. Right tests for right risks matter more than a pretty percentage that skips failure paths.

### Writing Given – When – Then Tests

Example for repeated cancellation requests, once business confirms idempotency is required:

```text
Given:
  A cancellable subscription and a cancel request with identifier X.
When:
  Two executions of request X run concurrently, or the second retries
  because the first outcome was unclear.
Then:
  No two refunds are generated for the same valid request;
  final status matches the reconciled gateway outcome;
  responses and events follow the confirmed contract.
```

Tests of this kind must simulate concurrency, retries, or controlled adapter responses. A unit test calling sequentially twice usually **is not enough to prove** correctness when two flows race in parallel.

If idempotency policy is not yet confirmed, mark this test as a **planned test pending requirement lock**, rather than treating it as protecting canonical behavior.

## 8. Classifying Clarification Urgency: Blocker or Follow-Up Later?

Not every question warrants delaying a small refactoring. Weigh two factors: **consequence if the assumption is wrong** and **likelihood the edit touches that assumption**.

| Level | Situation | Reasonable handling |
| --- | --- | --- |
| **Decision blocker** | Unclear refund policy, DB–gateway consistency, or public event contract being modified | Halt refactoring touching that boundary until evidence or risk controls are established |
| **Verify within edit scope** | Unclear whether helper has side effects, which callers need old return value | Read implementation/call sites, write protective tests before extracting |
| **Track later** | Unsure whether to rename internal variables or optimize a query outside the edit area | Note and defer; do not expand scope unnecessarily |
| **Unrelated** | Question about another flow that cannot be affected by current change | Note why it is out of scope; no need to make it a blocker |

If the right person cannot be reached yet or integration tests cannot run, you can still execute a **proven-safe small step**, such as extracting a pure calculation with full tests, provided it does not touch unclear contracts. Never mark items `VERIFIED` just to hit a schedule milestone.

### Decision Criteria: Edit Now or Hold

A short decision table helps:

| Question | If the answer is “not yet” |
| --- | --- |
| Are intended behavior and critical invariants identified? | Do not edit business logic yet |
| Are potentially affected callers/consumers confirmed? | Do not alter external contracts or schemas yet |
| Are state ownership and failure paths touched by the edit understood? | Do not move responsibilities holding side effects yet |
| Are there checks or equivalence evidence for critical outcomes? | Narrow the change, add tests/observability |
| Are bug fixes separated from pure refactoring? | Split scope and acceptance criteria |

This table is a thinking aid, not a rigid rule applied blindly to every line of code.

## 9. Connecting the Unknowns Log to Refactoring Choices

Only after locking down information should fixes be chosen along real boundaries.

### Long Method

If a section solely computes fees from inputs with no side effects, `Extract Function` can be applied with a business-meaningful name and locked via unit tests. If statements must share a transaction or rollback order, verify before splitting orchestration.

**What to know:** which data are inputs, which variables mutate, whether side-effect order matters.

### Large Class

`Extract Class` fits when responsibility groups have relatively independent data, invariants, and lifecycles. A new class that merely moves methods while still reading all private state through lots of getters may not clarify responsibilities.

**What to know:** state owners, rules changing together, and callers of each method group.

### Duplicate Code

`Extract Method`, a policy object, or a shared module fits if both places genuinely share the same business contract. Two blocks looking alike yet differing in effective timing, rounding, or failure semantics are not yet the same abstraction.

**What to know:** intentional differences and business variants that must stay distinct.

### Feature Envy

`Move Method` can fit if a method decides primarily based on one object's data and invariants. Avoid pushing network calls or repository access into domain entities just to “bring code closer to data.”

**What to know:** who holds authority to protect the rule and whether moving logic increases coupling.

### Shotgun Surgery

When every policy change forces edits across many files, consider a centralized decision point. Before consolidating, know all rule application paths and related API/event versions. Sometimes the solution is standardizing contracts or update flows, not just creating a shared helper.

**What to know:** whether files change together for one policy or due to independent contracts.

## 10. Practical Workflow Inside a Pull Request

```mermaid
flowchart TD
    A["Receive code smell fix proposal"] --> B["State change and behavior to preserve"]
    B --> C["Record observations, hypotheses, unknowns"]
    C --> D{"Could unknowns break critical contracts?"}
    D -- "Yes" --> E["Gather evidence, confirm rules, add suitable tests"]
    E --> F{"Design conditions met?"}
    F -- "Not yet" --> G["Narrow scope or pause risky portion"]
    G --> C
    F -- "Yes" --> H["Refactor incrementally"]
    D -- "No" --> H
    H --> I["Check behavior, integration, impact area"]
    I --> J["Update unknowns log and final decision"]
```

A practical routine:

1. **Frame the exact reason to edit.** Cite the observed smell and concrete pain: which rule change edits many places, which bug recurs, which test is too hard to write.
2. **Create a short question log.** Write 3–7 questions directly affecting design decisions; each has closure criteria.
3. **Resolve the highest-risk questions first.** Prioritize business rules, external state, retries, concurrency, public APIs, and event contracts.
4. **Record retrievable evidence.** Link to test cases, commits, contracts, or versioned docs; distinguish observations from inferences.
5. **Pick a small refactoring step.** Shift one well-evidenced responsibility boundary, keeping changes revertible and comparable before/after.
6. **Run relevant checks.** Protect outputs, side effects, errors, retries, and consumers within the impact zone.
7. **Update open items.** Mark `VERIFIED` or `REFUTED` once evidenced; `DEFERRED` items need rationale and scope limits.
8. **Describe the decision in the PR.** Explain what changed, why that boundary was chosen, which tests verify it, and what uncertainties remain.

### Copyable Note Template

```markdown
## Proposal
Observed smell: [Long Method/Large Class/Duplicate Code/...]
Actual pain point: [...]
Planned change: [...]
Behavior and contracts to preserve: [...]

## Unknowns
| ID | Question | Risk | Verification method | Status |
| --- | --- | --- | --- | --- |
| U-01 | ... | ... | ... | OPEN |

## Pre-edit Criteria
- [ ] Related business rules are confirmed.
- [ ] Affected callers/consumers and side effects are identified.
- [ ] Tests or other evidence protect critical branches.

## Completion Criteria
- [ ] Behavior is preserved within the agreed refactoring scope.
- [ ] Relevant tests pass and integration contracts are verified.
- [ ] Remaining OPEN items have rationale and scope limits.

## Decision
Approach: [...]
Basis: [link to evidence]
Remaining uncertainties: [...]
```

## 11. Self-Practice Exercise

A system calculates “cancellation fee” in three places: the cancel button in the UI, an expired-account cleanup job, and a webhook handler receiving notifications from the payment provider. The code snippets look similar. A teammate proposes consolidating them into `CancellationFeeCalculator`.

**Try doing three things before proposing code:**

1. Write at least **five unknowns** covering fee policy, timestamps, state, and callers/consumers. For each, note the risk if guessed wrong.
2. Pick **two decision blockers** and write concrete verification criteria, including expected evidence sources.
3. Describe a case where calculation math can be shared and a case where policies must stay separate, even if both code snippets look alike.

**Reference hints:**

- Does the fee apply identically to voluntary cancellation, expiration, and renewal-failure webhooks?
- Is the timestamp determining the fee when the user clicks cancel, when the billing period ends, or when the webhook arrives?
- If a webhook delivers repeatedly or out of order, can the fee be charged twice?
- Do any consumers rely on fees recorded on past invoices? May finalized values be recalculated?
- How does a new policy apply to existing accounts versus historical transactions?

If verification reveals the three flows share the same math function yet differ in timing selection and input data policies, you can extract **shared pure calculation** while keeping **application decisions** in each context. If the rules are truly identical, centralize the policy along with contract tests. Do not choose an option merely because line count decreases.

## Conclusion

A good diagnostic mindset does not require guessing right on the first try. It requires **explicitly recording unknowns, stating the impact of guessing wrong, identifying needed evidence, and setting verification criteria before editing**. That way, handling Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery rests on the system's true responsibilities and contracts. Successful refactoring is recognized by **preserved behavior and clearer, safer future changes**, not merely cleaner-looking structure.
