# Distinguishing Local Symptom Fixes from Responsibility Boundary Adjustments

In software maintenance, we often see the **symptom** before understanding the **design cause**: a method is too long, two places check the same condition, a class keeps getting edited, or a small requirement changes multiple files. Tweaking a few lines can get the immediate task working. Yet if the rule still lives in the wrong place of responsibility, similar problems will resurface on the next change.

Conversely, seeing a code smell does not automatically mean you need to split classes, move methods, or introduce a new service. Some bugs truly belong to one local case; changing boundaries then makes the system more complex without solving anything extra.

This lesson in the **Diagnostic Mindset** chapter guides how to distinguish two types of intervention: **local symptom fixes** and **responsibility boundary adjustments**. We will use Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery signals to form hypotheses, verify with context, change history, tests, and metrics, and thereby select suitable refactoring.

## Learning Objectives

After this lesson, you will be able to:

1. Accurately describe what was observed, the hypothesized cause, and the problem to solve.
2. Recognize when a local fix suffices and when a rule sits across the wrong boundary.
3. Trace **rule ownership**, **reason to change**, and **dependency direction** before deciding to move code.
4. Pick small refactoring steps protected by tests, and evaluate effectiveness after the change.

## 1. Two Intervention Levels with Different Goals

**Fixing a local symptom** addresses an issue in a limited spot: correcting a wrong condition, removing a redundant branch, renaming a misleading identifier, extracting a calculation for readability, or adding edge-case tests. This intervention makes sense when **the root cause genuinely lives right there** and other components do not have to maintain the same rule alongside it.

**Adjusting responsibility boundaries** changes which component *owns* data, invariants, policies, or behavior and which components *only consume* them. This may involve Extract Class, Move Method, isolating a business policy, encapsulating an interface, or reversing dependency direction. The goal is to avoid having multiple places outside a rule's ownership know and update that rule.

| Perspective | Local symptom fix | Responsibility boundary adjustment |
| --- | --- | --- |
| Primary question | “Which line/branch is wrong or hard to understand?” | “Who should own this decision, and who should only consume the result?” |
| Scope | One function, one branch, one expression, or one integration point. | Relationships among functions, classes, modules, layers, or services. |
| Desired effect | Fix a concrete bug, reduce local clutter, make a step easier to read/test. | Consolidate reasons to change, keep invariants in the right place, reduce coupling and repeated edits. |
| Success signal | Bug is fixed, edge cases have tests, code snippet is clearer. | Next rule change requires fewer edit points, at the single responsible decision owner. |
| Common risk | Masking symptoms while keeping a scattered rule. | Premature abstraction, creating extra wrapper classes and new dependencies. |

These two levels are **not mutually exclusive**. A user-impacting bug may require an immediate small fix; once behavior is protected by tests, the team moves the rule to the proper boundary. Sometimes a simple Extract Function is only the first step of separating responsibilities, not the final solution.

### 1.1. What Is a “Responsibility Boundary”?

A responsibility boundary defines **who holds the authority to decide** a rule and **who depends** on that decision. It does not necessarily align with one file or one class. Sometimes the boundary is a pure function, a policy object, a domain module, or an independent service.

To spot the boundary, answer four questions:

- **Rule:** Which component knows the true/false conditions of a business decision?
- **Data and invariants:** Which component has sufficient information to enforce that rule consistently?
- **Reason to change:** Who owns updates when requirements shift, and which components must change along with them?
- **Dependencies:** Does a consumer need to know how to compute it, or only receive the outcome?

For example, an admin screen is responsible for displaying the “Eligible for refund” status. Yet **whether a payment qualifies for a refund** is a business decision. The screen can display the result without becoming the sole place defining that condition.

## 2. Do Not Confuse Where a Bug Surfaces with Where It Originates

A display bug in the UI is not automatically a UI-layer responsibility bug. A calculation inside an API handler is not automatically an API-controller responsibility. Where we *discover* a problem and where we should *fix the root* can be different places.

Consider the scenario: a customer cannot get a refund even though the payment is still within the allowed window.

| Observation layer | What is seen | Hypothesis to verify |
| --- | --- | --- |
| UI | The “Refund” button is disabled. | UI is computing the condition wrong, or receiving wrong policy data from the API. |
| API | API rejects the refund request. | Eligibility logic may be inconsistent with the screen. |
| Automated job | Refund processing job uses another threshold. | The same business rule may be duplicated across flows. |
| Domain layer | No single component owns the refund policy. | Root cause may be scattered responsibility boundaries. |

If only the button condition is patched, the UI looks better while the API or job may still return a different decision. Conversely, if the API already supplies the right eligibility flag and the UI merely mapped the wrong field, fixing the UI suffices. **Diagnosis must follow the path of the decision**, rather than stopping at the first visible symptom.

### 2.1. Distinguishing Three Questions Often Lumped Together

1. **Where is current behavior wrong?** Reproduce and pinpoint the observable discrepancy.
2. **Why is changing or fixing it difficult?** Examine responsibilities, duplication, and dependency direction.
3. **Which intervention is worth doing right now?** Weigh impact, testing, time, compatibility scope, and maintenance cost.

A severe bug demands fixing behavior; that **does not automatically prove** the whole module needs redesigning. Likewise, code smells can exist while outputs are currently right, yet cause every new rule addition to easily introduce bugs.

## 3. Using Code Smells to Investigate Causes, Not Picking Moves by Name

| Code smell | Typical symptom fix | When to re-examine boundaries? | Distinguishing evidence |
| --- | --- | --- | --- |
| **Long Method** | Extract Function to shorten a method. | Method both orchestrates a flow and decides pricing, permissions, or business state. | Segments change for independent reasons, are hard to test separately, bugs frequently appear in unrelated steps. |
| **Large Class** | Split file, group methods, or extract helpers. | Class owns multiple independent lifecycles/policies, teams collide editing it. | Method groups share little business cohesion; change history forms distinct responsibility clusters. |
| **Duplicate Code** | Use a shared helper for similar lines. | A single rule is defined across multiple flows and has drifted out of sync. | Copies share the same owner, same spec, and must change synchronously. |
| **Feature Envy** | Move function to the class with the most accessed data. | Function enforces another object's invariants rather than merely formatting or coordinating data. | Decision authority belongs to the other object/policy; moving behavior aligns dependencies in the right direction. |
| **Shotgun Surgery** | Script multi-file edits or add config flags everywhere. | One change to **the same rule** forces updating multiple components that shouldn't know rule details. | Multiple commits edit the same condition; bugs occurred from missing an update site. |

Especially with **Shotgun Surgery**, “one request edits many files” is insufficient to conclude. Adding a new field from database through API to UI can touch many files because each layer fulfills its own contract. Yet if every layer **independently calculates the same refund condition**, responsibility may be duplicated.

With **Feature Envy**, “accessing many attributes of another object” is also just a sign. A CSV exporter reading many order fields is reasonable when it merely converts data format; moving the CSV exporter into the domain model would make the model depend backward on the presentation layer.

## 4. End-to-End Case: Scattered Refund Policy

### 4.1. Business Requirement and Current State

Suppose the system specifies: a **PAID** payment is refundable within **30 × 24 hours** from payment time; requested amount must be greater than 0 and not exceed the remaining refundable amount. We intentionally use “30 × 24 hours” so the example has no ambiguity between duration and 30 calendar days.

Payment data:

~~~typescript
type Payment = {
  id: string;
  status: "PAID" | "VOID";
  paidAtMs: number;
  remainingRefundableCents: number;
};

type RefundRequest = {
  paymentId: string;
  requestedCents: number;
};

const REFUND_WINDOW_MS = 30 * 24 * 60 * 60 * 1000;
~~~

Two independent flows share the same check:

~~~typescript
// In the admin screen's logic for rendering the refund button.
function showRefundButton(
  payment: Payment,
  requestedCents: number,
  nowMs: number
): boolean {
  return payment.status === "PAID"
    && nowMs >= payment.paidAtMs
    && nowMs - payment.paidAtMs <= REFUND_WINDOW_MS
    && requestedCents > 0
    && requestedCents <= payment.remainingRefundableCents;
}

// In the server-side refund request handling flow.
function acceptRefundRequest(
  payment: Payment,
  requestedCents: number,
  nowMs: number
): boolean {
  return payment.status === "PAID"
    && nowMs >= payment.paidAtMs
    && nowMs - payment.paidAtMs <= REFUND_WINDOW_MS
    && requestedCents > 0
    && requestedCents <= payment.remainingRefundableCents;
}
~~~

Both functions might sit in different apps or repositories; they are placed side by side here to show the duplicated rule. When policy changed from 30 × 24 hours to 14 × 24 hours, the team updated the server and forgot the UI. Admins saw an enabled button and then received an error from the API.

**Symptom:** Button allows a case that the API rejects.  
**Likely root cause:** UI and server independently decide the same policy.  
**Observed harm:** Both flows return different outcomes when the policy changes.

### 4.2. Quick Symptom Fix Does Not Resolve Ownership

An urgent patch can change the UI constant to 14 days and add a button test. That is a useful fix because it restores current UX. Yet **the next policy change still requires updating at least two places**. If the root cause is a duplicated policy, the structural issue remains unsolved.

Another “code cleanup” move is extracting the condition into a UI helper while leaving the server with its own helper. Lines get shorter, yet decision authority stays scattered. Extract Function within one layer does not prove cross-layer **Duplicate Code** and **Shotgun Surgery** are fixed.

### 4.3. Defining the Right Boundaries

Assign clear roles:

- **RefundPolicy** owns refund eligibility rules and rejection reasons.
- **RefundApplicationService** orchestrates data fetching, policy evaluation, gateway calls, result persistence, and notifications.
- **API** handles HTTP contract conversion, authentication/authorization, and returning the decision.
- **UI** displays refund eligibility returned by the backend while handling UX and async states.
- **Data store and payment gateway** handle persistence, integration, and correctness of money-related operations.

~~~mermaid
flowchart TD
    UI["Admin UI"] --> API["Refund API"]
    API --> APP["RefundApplicationService"]
    JOB["Refund job"] --> APP
    APP --> POLICY["RefundPolicy: decides eligibility"]
    APP --> STORE["PaymentStore: read/write data"]
    APP --> GATEWAY["PaymentGateway: request refund"]
    APP --> NOTICE["NotificationPort: send notification"]
~~~

The diagram emphasizes one point: UI and job may have different **triggers**, yet neither needs to maintain its own copy of refund conditions. The UI should obtain the current decision from the API; during execution, the server must still re-evaluate against the latest data.

### 4.4. Extracting the Rule into a Pure Decision Function

A policy with explicit inputs and no direct I/O is typically easier to test:

~~~typescript
type RefundReason =
  | "PAYMENT_NOT_PAID"
  | "OUTSIDE_WINDOW"
  | "INVALID_AMOUNT";

type RefundDecision =
  | { allowed: true }
  | { allowed: false; reason: RefundReason };

function evaluateRefund(
  payment: Payment,
  requestedCents: number,
  nowMs: number
): RefundDecision {
  if (payment.status !== "PAID") {
    return { allowed: false, reason: "PAYMENT_NOT_PAID" };
  }

  const elapsedMs = nowMs - payment.paidAtMs;
  if (elapsedMs < 0 || elapsedMs > REFUND_WINDOW_MS) {
    return { allowed: false, reason: "OUTSIDE_WINDOW" };
  }

  if (
    !Number.isInteger(requestedCents)
    || requestedCents <= 0
    || requestedCents > payment.remainingRefundableCents
  ) {
    return { allowed: false, reason: "INVALID_AMOUNT" };
  }

  return { allowed: true };
}
~~~

This is the **policy** portion, not the entire refund process. An application service can use the outcome to reject or proceed, while the API supplies the evaluation result to the UI:

~~~typescript
// In preview API: return decision for UI display.
const previewDecision = evaluateRefund(
  currentPayment,
  requestedCents,
  currentTimeMs
);

// In execution handler: fetch latest data and re-evaluate.
const executionDecision = evaluateRefund(
  latestPayment,
  request.requestedCents,
  executionTimeMs
);

if (!executionDecision.allowed) {
  throw new Error(executionDecision.reason);
}

// Next: perform refund and record result
// using proper transactions, idempotency, and error handling.
~~~

Variables in the snippet represent data already fetched by the application service from trusted sources; the code illustrates the call site, not a full money-handling implementation. Real operations must address **concurrency**, **idempotency**, gateway outcomes, and persistence consistency. Isolating the policy **does not replace** those guarantees.

**Focused benefit:** future refund-window updates edit the policy owner, while API, job, and UI consume the decision. If systems deploy separately, design an appropriate contract or policy/version distribution mechanism; do not assume a synchronous network call for every button click.

### 4.5. Verifying the Root Cause Was Fixed

Test the policy against concrete scenarios:

| Scenario | Expected outcome |
| --- | --- |
| PAID payment, current time equals payment time, valid amount. | Allowed. |
| PAID payment at exact 30 × 24 hour mark, valid amount. | Allowed, as the example specifies an inclusive upper bound. |
| Current time 1 ms past deadline. | Rejected for outside window. |
| Current time before payment time. | Rejected for invalid time. |
| VOID payment, valid amount and time. | Rejected for status. |
| Amount zero, negative, non-integer, or exceeding remaining refundable amount. | Rejected for amount. |

Beyond unit tests, check **contract/API tests** so the UI receives identical decisions and reason codes; **integration tests** for the payment recording flow; concurrency tests for two simultaneous refund requests if that is a real risk. Refactoring is only complete when externally observable behavior and integration commitments remain accurate.

## 5. Counter-Example: When a Local Fix Is the Right Choice

Suppose the API already returns the right amount in minor currency units, while the admin page mistakenly displays 125,000 as 1,250,000 due to wrong formatting. There is no evidence that pricing rules sit in the wrong layer; backend data and other channels are all accurate.

Here, fixing the formatter at the UI layer and adding tests for zero, large numbers, and locale formatting is **fit for purpose**. Moving UI formatting into the **Payment** object just because it uses **amountCents** would make the domain model depend on presentation needs.

Another example: a method is long because it runs sequential orchestration steps, yet each step invokes a dedicated policy, a change in one policy does not force editing this method, and flow tests are clear. Extract Function can be used for readability if needed; there is no basis for extracting extra services or altering domain boundaries.

**Pragmatic standard:** If after a local fix there are no remaining duplicated rules, no misplaced reasons to change, and no significant unresolved maintenance cost, there is no need to expand into architectural refactoring.

## 6. Four Tests to Check Responsibility Boundaries

### 6.1. The “Single Reason to Change” Test

Pick a concrete business change, e.g., “refund window shrinks to 14 days.” List places that **must change for the policy** separately from places that **only display the result**. If many places must update the same expression, the rule is likely duplicated.

Yet do not rush to call every multi-file commit Shotgun Surgery: a new API contract may legitimately update DTOs, docs, and UI. What is suspicious is multiple places **independently deciding the same rule**.

### 6.2. The “Invariant Owner” Test

Ask: “If someone violates this condition, which object or component must protect the system?” For instance, an API gateway can validate requests, yet the invariant “never refund beyond remaining amount” belongs to domain logic and payment recording. Putting that check only in the UI is flawed because jobs or other clients can bypass it.

When a rule spans multiple entities, it may belong in a **domain service/policy** instead of forcing it onto a single entity. Do not apply Move Method mechanically just to lower field access counts on one object.

### 6.3. The “Dependency Direction” Test

Does the domain layer need to know HTTP status codes, buttons, CSV formats, or email mechanisms to make a decision? If so, inspect whether infrastructure/presentation details have leaked into the policy.

A generally helpful direction is for I/O-executing components to depend on the policy, while the policy does not know how I/O happens. Still, the policy can need input data supplied by outer layers. **Separating responsibilities does not mean denying data needs**.

### 6.4. The “Test Isolation” Test

Can the rule be verified with simple inputs and outputs without opening database connections, making HTTP calls, or mocking excessive unrelated objects? If not, the rule may be tangled with orchestration and integration.

Yet a high mock count **does not by itself prove a flawed design**. Integration tests naturally require multiple dependencies. Distinguish tests of *rules* from tests of *workflows*.

## 7. What Evidence Is Strong Enough to Propose Boundary Changes?

When spotting a code smell, do not open a refactoring PR described only as “this code is ugly.” Collect traces tied to real cost:

| Evidence | How to verify | Meaning and limitations |
| --- | --- | --- |
| **Change history** | Inspect several commits/PRs editing one policy and the files updated. | Proves edit spread; read each file's purpose to avoid counting valid cross-layer edits. |
| **Rule drift bugs** | Reproduce two channels giving different decisions on the same business data. | Strong evidence of inconsistent policy; still verify both channels should share one policy. |
| **Dependency diagram** | Map call direction, cycles, and where business conditions live. | Exposes boundaries; diagrams do not replace specs and tests. |
| **Testability** | Attempt to write unit tests for the rule without initializing I/O layers. | Uncovers mixed responsibilities; consider the purpose of each test type. |
| **Edit frequency and cost** | Track edit points, review rounds, regression bugs, time to add variants. | Guides prioritization; metrics are influenced by feature complexity. |
| **Structural metrics** | Check function/class length, branch complexity, cohesion, and coupling. | Use to locate reading hotspots; do not treat thresholds as conclusive proof. |

A metric like “files changed per feature” only makes sense once **files changed due to integration contracts** are separated from **files changed because the same business decision was duplicated**. Similarly, shrinking a class from 600 to 250 lines guarantees no improvement if the remainder still holds the wrong responsibility.

## 8. Step-by-Step Diagnostic and Decision Process

### Step 1 — Record a Verifiable Symptom

Example: “After changing the refund window, the admin button still shows as enabled on day 20 while the API rejects it.” Record inputs, outputs, and reproduction environment. Avoid writing “need Extract Class” from the start.

### Step 2 — Trace the Path of a Decision

Follow data from entry point to policy evaluation, persistence, and response. Identify accurately **who decides**, **who displays**, and **who executes consequences**. A small diagram or responsibility table works without immediately erecting new architecture.

### Step 3 — State Competing Hypotheses

- H1: UI simply has a mapping bug on the API result → a local fix may suffice.
- H2: UI and API duplicate a single policy → decision authority must be consolidated.
- H3: Both channels actually enforce two different refund contracts → do not merge conditions blindly.

Then seek evidence that can **eliminate** each hypothesis: business specs, reproduction results, commit history, tests, and policy owners.

### Step 4 — Choose the Lowest Intervention That Fixes the Cause

If the issue is a wrong display expression: fix the expression and test. If a policy sits inside an orchestration method: extract the rule and move it to the right policy/domain module. If layers deploy separately: design an API returning the decision or a cleanly versioned shared contract. Do not spin up a new network service just because two short functions look alike.

### Step 5 — Freeze Behaviors to Preserve

Write tests for normal, boundary, error, and public-contract cases. For legacy code lacking specs, characterization tests capture current behavior, yet must be checked against requirements because old behavior might be wrong. If refactoring touches transactions, events, or side effects, check execution order and error recovery too.

### Step 6 — Make Small Changes, Re-Verify, and Measure Outcomes

Every change should clearly answer: “what decision authority moved, from where to where?”, “how were consumers simplified?”, “what dependencies remain?”. Evaluate by running a sample business change before and after refactoring, not merely comparing line counts.

~~~mermaid
flowchart TD
    A["Spot symptom"] --> B["Reproduce and trace decision"]
    B --> C{"Multiple places hold same decision authority?"}
    C -->|No| D["Local fix + related tests"]
    C -->|Maybe| E["Verify policy, reason to change, owner"]
    E --> F{"Truly the same rule?"}
    F -->|No| D
    F -->|Yes| G["Protect behavior, adjust boundaries"]
    D --> H["Verify outcome and maintenance cost"]
    G --> H
~~~

## 9. Selecting Refactoring Techniques by Confirmed Cause

| Actual cause | Suitable techniques | What to avoid |
| --- | --- | --- |
| Method is long due to steps of **the same flow**, yet hard to read. | **Extract Function**, name steps clearly, improve flow tests. | Creating multiple extra services when there are no separate responsibilities. |
| Application service implements business rules directly. | **Extract Function** for pure logic, then **Move Method** or **Extract Class** into a policy/domain service. | Moving conditions into a helper on the same application service and declaring the responsibility issue solved. |
| Large class holds groups of policies changing independently. | **Extract Class**, **Move Method**, encapsulate consumer interfaces. | Splitting by line count or method name prefix without identifying reasons to change. |
| One rule is defined in multiple places. | Consolidate policy into a single owning source, turn other places into consumers. | Merging rules that only coincidentally share syntax yet have independent lifecycles. |
| Multiple components access data to enforce an invariant themselves. | Move behavior into domain model or suitable policy; expose meaningful domain operations. | Letting domain model depend backward on UI, HTTP, or specific persistence. |
| A change spans multiple layers due to valid data contracts. | Keep boundaries, streamline mapping/contract testing if needed. | Concluding Shotgun Surgery solely from count of edited files. |

Do not treat **DRY (Don't Repeat Yourself)** as a mandate to merge all similar code. Avoid **repeating knowledge or policies that must stay synchronized**, not necessarily every matching syntax. Two mechanisms can share a calculation helper while keeping two configuration policies independent if two business groups change independently.

## 10. Common Failures When “Fixing Design”

### 10.1. Moving Code Without Moving Decision Authority

The team adds **RefundHelper**, yet both UI and API still enforce extra conditions on their own. The result is more classes while still keeping multiple sources of rules. To judge a refactoring, check the **final decision point**, not merely where lines of code sit.

### 10.2. Creating an Overly Broad “Shared” Class

The team dumps every policy into **CommonUtils** or **BusinessService**. Code is no longer duplicated, yet the new model has low cohesion, and changing one workflow easily impacts another. Split by owner and reason to change; the word “common” does not replace defining responsibilities.

### 10.3. Splitting Too Many Intermediate Layers

A simple rule travels controller → handler → manager → adapter → helper → policy, while middle classes merely forward parameters. Each function gets shorter, yet cost of understanding the system rises. Add a boundary only when it brings concrete responsibility, contract, or testability value.

### 10.4. Changing Behavior While Thinking It Is Refactoring

While moving logic, the team accidentally alters rounding rules, time zones, persistence order, or error handling. It is no longer pure behavior-preserving refactoring. Distinguish approved bug fixes from structural changes, with corresponding tests.

### 10.5. Consolidating a Decision While Creating Needless Runtime Dependencies

If several independent services must check the same policy, turning a pure calculation into a synchronous network call can increase latency and runtime coupling. Weigh a versioned policy library, a policy-evaluation API, or server-confirmed decision data. **A single source of truth for rules** does not necessarily mean **a single network call point**.

## 11. Deciding Under Time Constraints

In practice, operations may need restoring before restructuring. Use this order:

1. **Stop the harm:** reproduce the bug, fix the smallest wrong condition, and protect with tests.
2. **Record the unresolved root cause:** list places still duplicating policy or depending across wrong layers; create scoped work with completion criteria.
3. **Assess risk:** does the bug recur, does the area change often, and does it touch money, data, or permissions?
4. **Purposeful refactoring:** once evidence and safety nets are ready, shift responsibilities in reviewable increments.

If evidence is weak and structural change cost is high, the team may choose to keep as-is and note review triggers. That is a responsible engineering decision, provided it is not mistaken for having fixed the root cause.

## 12. Decision Table for Code Reviews

A short note helps the team discuss based on evidence:

| Field | Example entry |
| --- | --- |
| **Symptom** | Refund button appears enabled while API rejects on day 20. |
| **Harm** | Admins fail actions; every window change requires editing multiple flows. |
| **Hypothesis** | UI and server hold two copies of refund eligibility conditions. |
| **Evidence** | Check functions match; window-change PR only updated backend; requirement confirms one shared policy. |
| **Choice** | Fix display first; enforce one server-side policy owner and return decision via API. |
| **Verification** | Unit tests on window boundaries; API contract tests; integration tests on refund flow and concurrency. |
| **Completion criteria** | UI does not define window duration, policy changes edit only the owner, and all related tests/contracts pass. |

This template works equally well when **not** refactoring: document why it is a local bug, evidence that policies are distinct, and conditions under which the team will re-evaluate.

## 13. Self-Practice: Choosing Intervention Level

**Scenario A — Long Method:** Function **processImport** is 180 lines because it reads CSV, validates each row, and builds an error report. CSV import has an independent lifecycle; test coverage is good and steps serve only this workflow. Should it be split into three services?

**Analysis direction:** Insufficient basis. If hard to read, Extract Function can clarify pure steps and improve comprehension/testing; only adjust boundaries if validation rules are mixed across multiple business workflows or updated in multiple places.

**Scenario B — Shotgun Surgery:** A rule limiting failed login attempts is written separately in the login API, admin page, and account-lock job. Twice, changing the rule caused behavior drift. Should we just update the three constants?

**Analysis direction:** Updating constants fixes the immediate symptom, yet evidence shows a scattered rule. Verify policy scope, designate the security/identity component as decision owner, have remaining flows consume the outcome, and add lock-state and integration tests.

**Scenario C — Feature Envy:** Function **renderInvoiceCsvRow** reads ten invoice fields just to export CSV. A reviewer suggests moving it into the domain entity because “it uses too many fields.” Is this reasonable?

**Analysis direction:** Insufficient evidence. This may be a format converter's responsibility. Moving it into the domain entity would make the entity aware of CSV details. If business tax math sits inside, consider extracting **just that calculation** to the right owner while keeping CSV formatting at the presentation/integration layer.

**Scenario D — Large Class:** Class **AccountService** handles registration, membership tiering, marketing emails, and report exports; change history shows three unrelated request groups regularly causing merge/review conflicts. Is splitting the file by line count enough?

**Analysis direction:** No. Identify reasons to change and owners of each policy. Keep the application service orchestrating, move tiering into an appropriate policy, move email/reporting into dedicated adapters or components, and protect each flow's contracts and tests.

## Conclusion

Fixing a local symptom is right when the fault truly stays within one location and responsibility boundaries are already sound. Adjusting boundaries is necessary when **decision authority**, **invariants**, or **reasons to change** are wrongly split, forcing multiple places to understand and edit one policy together. To distinguish the two, trace decision paths, cross-check business rules and change history, verify dependency direction, write protective tests, and measure before–after modification cost. Code smells point out where to investigate; evidence about responsibilities determines what level to fix at.
