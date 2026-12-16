# Evaluating Cases Where Comments Are Required to Understand a Name

A good name lets readers recognize **role and intent** directly at the point of use. Seeing `ok(x, t)` and having to open its declaration to read a comment "`ok` means the refund request is eligible for automatic approval" shows that the name failed to communicate its job. This is a signal worth examining in the **Naming and Intent** chapter of the Code Smell module.

However, **comments are not inherently a code smell**. Comments explaining *why* a decision was made, compatibility constraints, or where a rule originated can be vital. The issue covered here is **a comment having to carry work that a name or code structure should handle**. Read the context, tests, and change history before deciding how to fix it, rather than deleting all comments or mechanically crafting overly long names.

After this lesson, readers will be able to spot ambiguous names, distinguish comments worth keeping from comments masking poor names, apply appropriate Rename Variable/Method or Extract Function refactorings, and prove that renaming did not alter behavior.

## 1. When is "having to read a comment to understand a name" truly concerning?

Consider three lines of code:

```ts
if (ok(request, now)) {
  sendToAutomaticApproval(request);
}
```

The reader cannot tell whether `ok` checks input validity, permissions, payment status, refund eligibility, or a combination of all of them. To understand the statement, they must jump to the definition:

```ts
// ok: refund request is eligible for automatic approval under current policy.
function ok(request: RefundRequest, now: number): boolean {
  // ...
}
```

This comment is not wrong, yet it is **translating the name `ok` into its actual meaning**. If the function appears at 30 call sites, every reader may have to look it up again, or mistakenly assume "ok" only means valid input. When the function changes, modifiers must also remember to keep the comment in sync.

To evaluate, ask:

1. **At the call site, without seeing the comment, can you guess the effect and scope accurately?** `isEligibleForAutomaticRefundApproval` communicates far more clearly than `ok`.
2. **Is the comment restating *what the code does*, explaining *what an abbreviation means*, or stating *why it must be done this way*?** The first two usually point to improving names or structure. The last often deserves to stay.
3. **Does the name lead readers to infer a broader scope than what is actually implemented?** `isValidRefund` sounds like validating the entire request, whereas the code may only check automatic-approval eligibility.
4. **Does misunderstanding affect maintenance?** Check usage volume, caller count, policy churn rate, past bugs, and testing cost.

In a very small scope, `i` is a reasonable name for a familiar loop index; `x` and `y` can be right in published mathematical formulas. Not every short name is a code smell. What matters is whether **readers have enough context to understand accurately and reliably**.

## 2. Example before refactoring: comments "translating" names

Suppose a system supports refund requests with statuses `new`, `approved`, `paid`, and `rejected`. The **example policy** allows automatic approval if all of the following conditions hold:

- The request has status `new`.
- The amount is greater than 0 VND and does not exceed **1,000,000 VND**.
- The evaluation timestamp is not before the creation timestamp.
- The request age does not exceed **7 × 24 hours** (168 hours) from creation, **inclusive of the exact boundary**.

Timestamps are represented as milliseconds since the Unix epoch so tests do not depend on the system clock. Counting 168 hours versus counting calendar days are two different rules; do not change them unintentionally while only renaming.

Here is the kind of code commonly written under time pressure:

```ts
type RefundStatus = "new" | "approved" | "paid" | "rejected";

type RefundRequest = {
  status: RefundStatus;
  amountVnd: number;
  createdAtMs: number;
};

function ok(x: RefundRequest, t: number): boolean {
  // ok: checks whether the request is eligible for automatic refund approval.
  // d is milliseconds from request submission to evaluation time.
  const d = t - x.createdAtMs;

  // m is the amount ceiling for automatic approval, in VND.
  const m = 1_000_000;
  // w is the 7-day evaluation window, in milliseconds.
  const w = 7 * 24 * 60 * 60 * 1000;

  // Check status, amount, and time limit.
  return (
    x.status === "new" &&
    x.amountVnd > 0 &&
    x.amountVnd <= m &&
    d >= 0 &&
    d <= w
  );
}

if (ok(request, nowMs)) {
  sendToAutomaticApproval(request);
}
```

At the final call site, only `ok` appears. Comments have to explain `ok`, `d`, `m`, and `w`. That creates extra reading effort because the business story is already present in comments yet hidden from names. The conditional formula itself may already be right; the first goal is **clarifying intent without changing results**.

| Name in old code | What does the comment have to supply? | Risk |
| --- | --- | --- |
| `ok` | "Eligible for automatic refund approval" | Callers mistake it for general validation |
| `x` | Refund request | Easily confused with other data |
| `t` | Evaluation timestamp, unit ms | Wrong unit used or confused with creation time |
| `d` | Age of request in ms | Significance of negative sign when evaluation precedes creation is obscured |
| `m`, `w` | Amount limit and approval window | Hard to recognize policy while reading comparisons |

Simply saying "just rename it" is still incomplete: verify the exact logic and caller impact before acting.

## 3. After refactoring: letting names and code structure convey intent

One improvement is renaming the function, parameters, and constants while also naming meaningful business conditions. The example continues using `RefundRequest` and `RefundStatus` declared above:

```ts
const AUTOMATIC_APPROVAL_LIMIT_VND = 1_000_000;
const AUTOMATIC_APPROVAL_WINDOW_MS = 7 * 24 * 60 * 60 * 1000;

function isEligibleForAutomaticRefundApproval(
  refundRequest: RefundRequest,
  evaluatedAtMs: number
): boolean {
  const requestAgeMs = evaluatedAtMs - refundRequest.createdAtMs;

  const hasNewStatus = refundRequest.status === "new";
  const isWithinAmountLimit =
    refundRequest.amountVnd > 0 &&
    refundRequest.amountVnd <= AUTOMATIC_APPROVAL_LIMIT_VND;
  const isWithinApprovalWindow =
    requestAgeMs >= 0 &&
    requestAgeMs <= AUTOMATIC_APPROVAL_WINDOW_MS;

  return hasNewStatus && isWithinAmountLimit && isWithinApprovalWindow;
}

if (isEligibleForAutomaticRefundApproval(request, nowMs)) {
  sendToAutomaticApproval(request);
}
```

At the call site, readers can immediately tell which question the function answers. Inside the body, three conditions are named to expose intent. The suffixes `VND` and `Ms` show **units**; `evaluatedAtMs` distinguishes itself from `createdAtMs`. These names do not force readers to open a comment just to look up meanings.

Clear names do not need to be maximally long. If the function lives inside `AutomaticRefundApprovalPolicy`, `isEligible(request, evaluatedAtMs)` may already be clear enough because the class name supplies context. Avoid repeating phrases across every layer solely to prove "names carry meaning".

**Preserving behavior** in this example means:

| Condition | Before | After |
| --- | --- | --- |
| `status === "new"` | Yes | Preserved |
| `amountVnd > 0` | Yes | Preserved |
| `amountVnd <= 1_000_000` | Yes | Preserved |
| `evaluatedAtMs - createdAtMs >= 0` | Yes | Preserved |
| `evaluatedAtMs - createdAtMs <= 7 × 24 hours` | Yes, inclusive of boundary | Preserved |
| Result | `boolean` | `boolean` |

Removing `requestAgeMs >= 0` on the assumption that negative durations "cannot happen", or changing `<=` to `<`, would alter behavior. If business rules genuinely need to reject refunds on the seventh day, that requires a business change and corresponding tests, never bundled into a rename.

Changing `ok` to a descriptive name requires updating all callers and may constitute an API change if exported to other modules. IDE rename or language tooling can update symbols and references; however, string-based lookups, configurations, external JavaScript callers, or public contracts may not update automatically. When an API cannot change immediately, consider a wrapper or a controlled transition plan.

## 4. Do not delete every comment: distinguish "what" from "why"

Comments are most valuable when providing **information that cannot be inferred from code alone**. The table below offers a practical classification, not rigid rules:

| Example comment | What job is it doing? | Action direction |
| --- | --- | --- |
| `// d is request age in milliseconds` | Translates a short name into meaning | Rename `d` to `requestAgeMs`; consider removing redundant comment |
| `// return true if request is eligible` right before `return` | Paraphrases syntax without stating criteria | Name the predicate and meaningful sub-conditions |
| `// retry API because provider occasionally returns 429` | Explains the cause of retry logic | Can keep, verify against provider contract |
| `// apply 168-hour window because policy counts from submission time, not calendar days` | Explains a non-obvious design choice | Keep if it is a confirmed business decision |
| `// TODO: remove after migrating clients from API v1` | Time-bound migration constraint | Keep intentionally, with completion criteria and tracking |
| `// status: paid means payment collected` | Explains a name/value that is already clear | Usually unnecessary; keep only if there is an unexpressed domain nuance |

Example of a comment that remains useful after renaming:

```ts
const AUTOMATIC_APPROVAL_WINDOW_MS = 7 * 24 * 60 * 60 * 1000;

// The example product rule caps at exactly 168 hours from creation;
// do not interpret "7 days" using 00:00 in the reviewer's timezone.
const isWithinApprovalWindow =
  requestAgeMs >= 0 &&
  requestAgeMs <= AUTOMATIC_APPROVAL_WINDOW_MS;
```

`AUTOMATIC_APPROVAL_WINDOW_MS` conveys the value and purpose; the comment explains **why calendar days are not used**. The two complement each other. In real code, a verifiable policy ID, business spec, or architecture decision is more helpful than an unattributed claim. Comments can also explain unusual handling mandated by regulations, third-party APIs, measured performance, or confirmed compatibility quirks.

**Never assume comments are truer than code, or code is truer than comments.** When they conflict, check tests, product contracts, production data, and change history. Old comments can be stale; working code can also violate business specs.

## 5. Common variants of this code smell

### 5.1. Overly broad name requiring a comment to narrow scope

```ts
// valid means eligible for automatic refund, not all refund paths.
const valid = ok(refundRequest, evaluatedAtMs);
```

`valid` suggests general validity; the actual result is only **automatic-approval eligibility**. A name like `eligibleForAutomaticApproval` prevents callers from wrongly concluding that any `false` request cannot be refunded via other paths.

Accurate naming is part of API design: when a name's scope diverges from behavioral scope, bugs happen easily even if the function has comments.

### 5.2. Boolean argument understandable only via a comment

```ts
// true means exclude cancelled orders.
const result = buildOrderReport(orders, true);
```

At the call site, `true` reveals no intent. When the API permits, replace an ambiguous boolean parameter with an options object:

```ts
const result = buildOrderReport(orders, {
  excludeCancelledOrders: true,
});
```

If `buildOrderReport` is part of a shared API, changing the function signature requires updating callers and tests. Sometimes two clearly named methods or an enum also fit well; there is no rule mandating options objects everywhere.

### 5.3. Names omitting units and time references

```ts
// time is timestamp in seconds, deadline is in milliseconds.
function expiresAt(time: number, deadline: number): boolean {
  return time * 1000 >= deadline;
}
```

Only the comment alerts readers that `time` and `deadline` use different units. Clearer naming:

```ts
function hasReachedDeadline(
  currentTimeSeconds: number,
  deadlineEpochMs: number
): boolean {
  return currentTimeSeconds * 1000 >= deadlineEpochMs;
}
```

When multiple units exist, consider dedicated types or a time/units library to avoid passing mismatched numbers. Renaming alone makes errors easier to spot without providing runtime type safety.

### 5.4. Abbreviated variables or "magic numbers" needing translation comments

```ts
// n = max retry attempts.
const n = 3;
// s = milliseconds between attempts.
const s = 500;
```

You can use `MAX_RETRY_ATTEMPTS` and `RETRY_INTERVAL_MS`. Yet **naming a constant does not itself explain why 3 or 500 was chosen**. If limits stem from confirmed SLAs, quotas, or policies, documentation or comments citing the decision source still add value.

### 5.5. Comments masking a block doing too much

```ts
function processRequest(input: RequestData) {
  // validate
  // calculate
  // persist
  // notify
  // ... many interleaved statements ...
}
```

Block comments like "validate/calculate/persist/notify" sometimes signal named responsibilities not yet expressed through code boundaries. Consider Extract Function such as `validateRequest` or `calculateQuote` to make orchestration readable. Before extracting, check side-effect order, shared variables, error handling, and transactions; never turn every commented block into a method merely to reduce line count.

When a method also touches external integrations, the issue may extend beyond vague names into **Long Method** or **Large Class**. When multiple callers duplicate interpretations of an imprecise name, **Duplicate Code** or **Shotgun Surgery** may appear. These links are hypotheses to verify from change history and tests, not automatic deductions from a bad name.

### 5.6. Domain terminology vs. technical terminology

A business team may call a state "reconciled order", while an API provider uses code `SETTLED`. Renaming everything to long self-invented phrases outside the team's shared language still makes code hard to understand. Names should follow confirmed domain concepts and stay consistent within module scope; comments or linked docs explain mappings between external and internal terms.

For example, an adapter can read `providerStatus === "SETTLED"` and map it to `reconciliationState === "matched"` per an existing rule. The two concepts are not automatically synonymous across every system; map only when business requirements confirm it.

## 6. Verification: clearer reading yet identical results

Intention-revealing renames carry low algorithmic risk when done as pure **symbol renames**. Yet when also extracting functions, altering conditions, extracting constants, or changing signatures, behavior must be tested. The following cases use Vitest; assume `ok` is the before version and `isEligibleForAutomaticRefundApproval` is the after version declared alongside `RefundRequest` above.

```ts
import { describe, expect, it } from "vitest";

const createdAtMs = Date.UTC(2026, 0, 1, 0, 0, 0);
const sevenDaysMs = 7 * 24 * 60 * 60 * 1000;

function refundRequest(
  overrides: Partial<RefundRequest> = {}
): RefundRequest {
  return {
    status: "new",
    amountVnd: 500_000,
    createdAtMs,
    ...overrides,
  };
}

const cases = [
  {
    name: "newly created, valid amount",
    request: refundRequest(),
    evaluatedAtMs: createdAtMs,
    expected: true,
  },
  {
    name: "exactly 168 hours, still eligible",
    request: refundRequest(),
    evaluatedAtMs: createdAtMs + sevenDaysMs,
    expected: true,
  },
  {
    name: "one millisecond past 168 hours",
    request: refundRequest(),
    evaluatedAtMs: createdAtMs + sevenDaysMs + 1,
    expected: false,
  },
  {
    name: "evaluated before creation time",
    request: refundRequest(),
    evaluatedAtMs: createdAtMs - 1,
    expected: false,
  },
  {
    name: "amount at exact ceiling",
    request: refundRequest({ amountVnd: 1_000_000 }),
    evaluatedAtMs: createdAtMs,
    expected: true,
  },
  {
    name: "amount over ceiling",
    request: refundRequest({ amountVnd: 1_000_001 }),
    evaluatedAtMs: createdAtMs,
    expected: false,
  },
  {
    name: "amount equals zero",
    request: refundRequest({ amountVnd: 0 }),
    evaluatedAtMs: createdAtMs,
    expected: false,
  },
  {
    name: "already paid",
    request: refundRequest({ status: "paid" }),
    evaluatedAtMs: createdAtMs,
    expected: false,
  },
];

describe("renaming does not alter automatic approval conditions", () => {
  for (const testCase of cases) {
    it(testCase.name, () => {
      expect(ok(testCase.request, testCase.evaluatedAtMs))
        .toBe(testCase.expected);

      expect(
        isEligibleForAutomaticRefundApproval(
          testCase.request,
          testCase.evaluatedAtMs
        )
      ).toBe(testCase.expected);
    });
  }
});
```

These test cases compare **both versions against a specific set of scenarios with expected outputs**, paying special attention to the `<=` boundary, amounts, and negative time differences. They support verification, yet do not prove equivalence for every input, such as `NaN`, values exceeding safe integer bounds, or malformed external payloads. If the task is *rename only*, do not sneak new validation into the existing function; if input safety must be hardened, that is a behavioral change requiring agreement and separate tests.

In a real system, beyond unit tests, inspect **all usage sites** after renaming, especially imports/exports, API contracts, generated code, configuration, and dynamic call paths. If renaming a JSON-serialized field or event name, that may also be a client-facing change rather than an internal rename.

## 7. Verified evaluation and refactoring workflow

A code review can proceed through these steps:

1. **Read the name at the point of use.** Temporarily hide the body and comments of the function to see whether the name answers "which subject, which condition, which result/action?". Never evaluate names solely in the declaration file.
2. **Verify true semantics.** Read code, tests, business docs, and callers. Note limits prone to misreading, such as "eligible for auto-approval" vs. "valid request in general".
3. **Classify comments.** Which parts merely decode names? Which parts explain rationale, exceptional data, contracts, or historical context? Keep information not accurately expressed elsewhere.
4. **Determine rename scope.** Local variables are usually straightforward to rename. Exported functions, overridden methods, external-facing properties, or public terms require checking consumers and compatibility.
5. **Rename using symbol-aware tooling when available.** Prefer Rename Variable/Method; only extract conditions into predicates or Extract Function when current structure genuinely hinders comprehension. Avoid changing algorithms in the same edit.
6. **Verify behavior.** Run existing tests and relevant boundary cases where permitted; verify branches, errors, return values, and side effects. Review external callers and APIs.
7. **Revisit comments.** Remove comments that merely repeat the name once the name is clear, update descriptions of changed facts, and preserve confirmed *why* explanations with lasting value.
8. **Evaluate maintenance impact.** Can someone who did not write the code understand the call site without jumping across files? Did repeated explanations of the same term across modules decrease? Does changing one rule still touch many places?

Do not impose a heavyweight process for every rename of `tmp` to `totalVnd`. These steps are check questions to apply proportionally to scope and risk.

### Using metrics without imposing mechanical thresholds

A few quantitative signals can help prioritize areas of code to review:

| Observable signal | Helpful interpretation | Limitation |
| --- | --- | --- |
| Similar comments "`x means...`" appearing in many places | Concept lacks an agreed name | May reflect legitimately different contexts |
| Function with many short parameters and booleans | Call sites may be hard to read | In math APIs, short names can be conventional |
| Many callers must open definitions to understand a predicate | Reading and review cost increases | Hard to measure directly; requires interviews or observation |
| Bugs caused by misreading `isValid` or units | Strong evidence the name misleads behavior | Must verify root cause rather than blaming naming alone |
| Rule changes trigger comment updates across modules | Knowledge is scattered | May reflect valid business variants across the system |

Metrics such as name length, comment word count, file-jump count, cyclomatic complexity, or coverage **cannot by themselves prove a name is good or bad**. Names must fit their context; reducing comprehension and change cost is what matters.

## 8. Review identification exercises

Examine each scenario and classify it before reading the hint.

**Scenario A — comment translating a name**

```ts
// c: number of verified users this month.
const c = verifiedUsers.filter(
  (user) => user.lastLoginMonth === currentMonth
).length;
```

Rename `c` to `verifiedUsersActiveThisMonthCount` or a shorter name clear enough in scope. Also double-check the terminology "verified" vs. "logged in this month": if `verifiedUsers` already guarantees verification, the result name should only claim what is actually counted, such as `verifiedUsersWhoLoggedInThisMonthCount`. Renaming cannot fix domain-term confusion if the filter condition itself has not been verified.

**Scenario B — comment explaining compatibility reason**

```ts
// Legacy API only accepts seconds; internal data uses milliseconds.
const legacyTimestampSeconds = Math.floor(createdAtMs / 1000);
```

The name already shows the unit, while the comment explains **why the conversion exists**. Keep the comment if the legacy API constraint is real; if the API has changed, verify and remove the outdated rule.

**Scenario C — comment and code contradict each other**

```ts
// Processing fee only applies when amount is under 100000 VND.
const hasProcessingFee = amountVnd <= 100_000;
```

The comment says "under" while code uses `<=`. Before flipping the operator or editing the comment, verify the specification, test at exact `100_000`, and inspect production data. Never guess which side is right.

**Scenario D — short name with sufficient context**

```ts
const points = [3, 5, 8];
for (let i = 0; i < points.length; i++) {
  renderPoint(points[i]);
}
```

`i` is a loop index in a short, clear scope and needs no comment. Changing it to `currentPointIndexInArray` adds noise without adding meaning.

**Scenario E — naming to "look clearer" at the cost of accuracy**

A function `isEligibleForAutomaticRefundApproval` is renamed to `isRefundAllowed` because it is shorter. Callers of the new name may infer that `false` means no refund is permitted under any path. This is a **loss of naming accuracy**, even though length shrank.

## 9. Short checklist before approving changes

- Looking solely at **the call site**, does the name sufficiently convey the subject, action, or condition?
- Is the name overly generic, misleading in scope, or missing essential units/timestamps?
- Is the comment decoding the name and restating syntax, or preserving rationale/decisions not inferable from code?
- Does the new name match actual logic and the team's business language?
- Does renaming affect public APIs, persisted fields, serialization, events, or dynamic calls?
- If structure changed, were conditional branches, boundary values, errors, and side effects preserved per tests?
- What metrics or bug/change evidence show that improving the name reduces maintenance cost?

**Key takeaway:** Whenever a comment is needed to understand a name, treat it as a prompt to inspect **intent not yet communicated through the API or code structure**. Accurate, consistent names help readers grasp behavior at the point of use; comments should retain necessary context and *rationale*. Refactoring is only complete when it both improves comprehension and preserves agreed behavior without inferring code smells solely from mechanical naming rules.
