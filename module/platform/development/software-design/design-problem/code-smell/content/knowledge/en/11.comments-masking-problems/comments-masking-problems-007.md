# Handling Commented-Out Code Together with Version History

A piece of code can disappear from the execution path yet remain right in the middle of a function as a comment. For example, a developer writes `// if (amount >= 300_000) ...` above a new condition `if (amount >= 500_000)` and leaves both there for months. Later readers cannot tell whether the commented block is a retired version, an unfinished experiment, a deployment rollback path, or a sign that the new rule is unverified.

In the **Comments Masking Problems** chapter of module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, this lesson focuses on **how to handle commented-out code and use version history to trace it when needed**. This is a manifestation of the *Comments* or *Commented-out Code* smell: comments may be masking unclear responsibilities, contracts, or change decisions. The goal is not to delete every comment. Comments explaining **why** an unusual decision exists remain valuable; what needs scrutiny is **an inactive copy of code kept directly in source as if it still belonged to the active design**.

Similar to diagnosing *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*, we must observe context, inspect callers, tests, change history, and relevant metrics before choosing small edits. In particular, **Git does not replace verifying the business contract**: retrieving code that once existed does not mean it is right to put back.

## 1. Accurately Recognizing Commented-Out Code

Commented-out code consists of statements that look like executable code placed after comment markers so the normal compiler/interpreter does not run them.

```ts
function calculateShippingFeeVnd(amountAfterDiscountVnd: number): number {
  // if (amountAfterDiscountVnd >= 300_000) {
  //   return 0;
  // }

  if (amountAfterDiscountVnd >= 500_000) {
    return 0;
  }
  return 30_000;
}
```

In this example, the **active rule** is free shipping from **500,000 VND** after discount, not 300,000 VND. The three commented lines containing old logic contribute nothing to fee calculation, yet can trick maintainers into thinking two competing thresholds still exist.

### Common Forms

| Phenomenon | Example | Question to ask |
| --- | --- | --- |
| **Old code kept around** | `// oldFee = amount * 0.05` | Has the old version been committed? Why does it still need to sit here? |
| **A branch temporarily disabled** | `// await sendEmail(order)` | Is there a restore plan, owner, and condition for re-enabling? |
| **A check turned off** | `// if (!authorized) throw ...` | Which security rule or contract applies? Was disabling approved? |
| **Skipped or commented-out test** | `// it("rejects invalid token", ...)` | Is the test still needed? Why is it not running? Does skipping lose behavior protection? |
| **Unfinished experimental code** | `// const alternative = ...` | Is this an idea needing an issue/experiment branch, or just uncleaned scraps? |
| **An old fallback block** | `/* legacy retry path ... */` | Is it a real rollback option or just an outdated version? |

Not every piece of text inside a comment that resembles code is a code smell. For instance, API docs containing `// Example: createOrder({ ... })`, or comments mentioning a function name in design rationale, can still be helpful. **Evaluate the comment's role**; do not delete blindly via regex matches on `//` or `/* */`.

### Distinguishing Four Kinds of Comments

| Type | Role | Typical handling |
| --- | --- | --- |
| **Intent/constraint explanation** | States why something non-obvious is done, contract source, compatibility rule | Keep or update while accurate and not repeating obvious code. |
| **Documentation/example** | Guides API usage or describes a protocol | Keep if accurate; update and test examples if needed. |
| **Commented-out code** | Keeps old or unused statements as comments | Verify why it exists; usually delete from source once traceability is assured. |
| **Tooling directive** | Directives interpreted by compiler, linter, bundler, code generator, or framework by convention | Check impact first; **do not** treat as dead code merely because syntax looks like a comment. |

For example, `// eslint-disable-next-line`, `// @ts-expect-error`, annotation comments read by generators, or conditional directives in certain tools can **affect the build process**. Deleting them can alter check results or code generation even though the app does not execute comment text at runtime. Identify the actual mechanism before editing.

## 2. Why Keeping Dead Code in Comments Causes Harm

### 2.1. Creates Two Competing Versions of "Truth" Inside One Function

Readers have to ask: "Why is the old version here? Should it be restored? Is the new version complete?". That is **comprehension overhead**, even though disabled code consumes zero CPU at runtime. If the comment gives no reason, reading source alone will not reveal which decision is valid.

### 2.2. Easy to Accidentally Restore an Expired Rule

A newcomer might uncomment `//` because the old path looks simpler, inadvertently reintroducing an outdated policy. Old code may have been replaced due to bugs, security requirements, regulations, or changed data semantics; commit history helps find **context**, yet the old code itself does not prove it is still right.

### 2.3. Blurs Responsibility Boundaries

A *Long Method* filled with disabled blocks becomes longer and harder to read than necessary. A *Large Class* mixing old and new approaches makes it hard for reviewers to see true responsibilities. Comments narrating intent in place of clear function names can also hide *Feature Envy* or *Shotgun Surgery*. Removing dead code alone **does not fix** other smells, yet helps reveal live code for accurate investigation.

### 2.4. Causes Misunderstandings in Reviews and Code Searches

Searching for `chargePayment` across the source may return both live calls and disabled old lines. A reviewer might assume a flow still sends emails, checks permissions, or retries, when those statements have actually been disabled.

### 2.5. Does Not Provide a Reliable Rollback Mechanism

Putting an old path in comments is not equivalent to a rollback mechanism. If a change modified one file alongside database migrations, config, client contracts, or changes in another service, merely uncommenting will not restore the system. Production rollback requires matching **deployment versions, data, protocol compatibility, tests, and operational runbooks**.

## 3. What Can Version History Do, and What Can It Not Do?

In a Git-managed repository, **committed and still-reachable content** can usually be recovered via history. Therefore, many disabled blocks do not need to stay inside source files just "in case someone wants to look later".

However, there is a crucial condition:

> **Git only preserves work recorded in reachable history.** Code sitting only in the working tree and never committed **does not automatically have a safe copy in history**. History can also be rewritten, branches deleted, or old data pruned under retention policies.

Hence, advice like "just delete it, Git always keeps everything" is **too absolute**. Better guidance is: **assess the snippet's value, confirm a reliable trace path, and store change rationale in the right place**.

### 3.1. What Information Can Be Looked Up in Git

| Question | How Git can help | Limitation |
| --- | --- | --- |
| How did the code look before? | Inspect file contents at a commit or diff between two commits. | Must know or locate a version still in history. |
| When was the code removed or changed? | `git log -p`, `git log -S`, or `git log -G` by file/string. | Squashed/rebased commits can erase original change boundaries. |
| Who changed the rule and why? | Commit messages, related PRs/issues, and diffs. | Messages are not always thorough; committer is not necessarily business owner. |
| Can the old version be reused? | Retrieve old code for reference or writing tests. | Must **re-verify current contracts**, dependencies, security, and data. |
| Can Git alone roll back the system? | Git retrieves old source code. | Does not automatically restore data schemas, side effects, caches, events, or deployments. |

### 3.2. Common Git Commands When Investigating

Suppose the application's illustrative path is `src/pricing/shipping.ts`. The following commands are **examples**, not things you must run in an exercise just to delete a few comments; command choices depend on how the project manages its repository.

```bash
# View commits that modified the file, along with patches:
git log --oneline -- src/pricing/shipping.ts
git log -p -- src/pricing/shipping.ts

# Find commits that changed the occurrence count of a string:
git log -S'300_000' -p -- src/pricing/shipping.ts

# Find patches where added/deleted lines match a regex:
git log -G'freeShipping|shippingFee' -p -- src/pricing/shipping.ts

# View the file at a found commit:
git show <commit-id>:src/pricing/shipping.ts

# View the diff of a specific commit:
git show --format=fuller <commit-id> -- src/pricing/shipping.ts
```

`git log -S` (pickaxe) finds commits that **changed the number of occurrences** of the search string; it is not a tool to list every commit containing that string. `git log -G` searches patches whose **added/removed lines** match a regular expression. For moved/renamed code, supplement with appropriate file and commit lookups; `git log --follow -- <path>` can trace renames of a single file, yet does not fully substitute for analyzing logic moved across multiple files.

If a command returns no matches, **do not conclude the code never existed**: the string might have differed, the file was renamed, history was truncated, or the commit is absent in a shallow clone.

### 3.3. What Git Cannot "Hold on To" the Way People Assume

- **Uncommitted changes:** cannot be recovered from `git log`. Before deleting an uncommitted experiment, confirm whether that work needs to continue; if yes, use an intentional branch/commit, issue, or design doc per team workflow.
- **Unreachable branches and commits:** history can change via rewrite, squash, force-push, shallow clone, retention, or garbage collection. Local `reflog` is not durable team storage.
- **Why business rules changed:** diffs show *what*; commits/PRs may hint *why*; sometimes specs, architecture decisions, or checking with the owner is still required.
- **Behavior preservation of current code:** reading old versions does not replace unit tests, integration tests, boundary checks, and system observability.

Do not mix two goals: **preserving knowledge of why a decision was made** and **keeping executable code syntax around**. Knowledge belongs in short *why* comments, issues/PRs/ADRs, or contract docs; Git is the right place to inspect specific committed revisions.

## 4. Practical Case: Free-Shipping Threshold Changed

Suppose a store previously offered free shipping from 300,000 VND. Following an approved product decision, the current policy is **free shipping when the post-discount amount is 500,000 VND or more**; below that, the fee is 30,000 VND.

### 4.1. Initial State: Old Code Sitting in Comments

```ts
type Cart = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
}>;

function quoteShippingFeeVnd(cart: Cart): number {
  const afterDiscountVnd =
    Math.max(0, cart.subtotalVnd - cart.discountVnd);

  // Old policy. Might need to re-enable later?
  // if (afterDiscountVnd >= 300_000) {
  //   return 0;
  // }
  // return 30_000;

  if (afterDiscountVnd >= 500_000) {
    return 0;
  }
  return 30_000;
}
```

This is not a function "having two policies". **Only the 500,000 VND condition runs.** The `300_000` block is disabled, so a call with `afterDiscountVnd = 350_000` returns `30_000`.

From this observation, check at least:

1. Is the 500,000 VND policy truly in effect, or an unapproved experiment?
2. Are there tests for values **below, equal to, and above the threshold**?
3. Was the 300,000 VND block already committed in an earlier revision? Is there a PR/issue explaining the change?
4. Does the comment "might need to re-enable" have an owner, timeline, and concrete criteria?
5. Do other parts of the system, such as web/mobile quotes or reconciliation jobs, still use the old threshold?

Once the contract is confirmed and history already holds the old version, keeping disabled lines directly in source usually **adds no safety**.

### 4.2. Establish a Test Baseline for Current Behavior

Before cleaning comments, write a few **characterization tests** for running behavior and **acceptance tests** for the approved policy. When the two conflict, determine whether there is an existing bug or a requirement change; do not silently adjust thresholds inside a cleanup PR.

Vitest example (assuming the function is exported from module `shipping`):

```ts
import { describe, expect, it } from "vitest";
import { quoteShippingFeeVnd } from "./shipping";

describe("shipping fee under current policy", () => {
  it("charges fee when below threshold after discount", () => {
    expect(quoteShippingFeeVnd({
      subtotalVnd: 400_000,
      discountVnd: 50_000,
    })).toBe(30_000); // 350,000 < 500,000
  });

  it("waives fee right at the 500,000 VND threshold", () => {
    expect(quoteShippingFeeVnd({
      subtotalVnd: 550_000,
      discountVnd: 50_000,
    })).toBe(0);
  });

  it("preserves both sides of the boundary", () => {
    expect(quoteShippingFeeVnd({
      subtotalVnd: 499_999,
      discountVnd: 0,
    })).toBe(30_000);

    expect(quoteShippingFeeVnd({
      subtotalVnd: 500_001,
      discountVnd: 0,
    })).toBe(0);
  });

  it("does not let post-discount amount become negative", () => {
    expect(quoteShippingFeeVnd({
      subtotalVnd: 100_000,
      discountVnd: 150_000,
    })).toBe(30_000);
  });
});
```

Note: this problem assumes `subtotalVnd` and `discountVnd` are integer VND already checked for valid domain at the boundary. Clamping post-discount amount at 0 is **existing example behavior**; changing it to reject coupons exceeding subtotal would be a different contract change, not comment cleanup.

### 4.3. After Verification: Delete Disabled Code, Keep Useful Explanation

```ts
function quoteShippingFeeVnd(cart: Cart): number {
  const afterDiscountVnd =
    Math.max(0, cart.subtotalVnd - cart.discountVnd);

  // Threshold is checked against post-discount price, not subtotal.
  // Per current store shipping policy.
  if (afterDiscountVnd >= 500_000) {
    return 0;
  }
  return 30_000;
}
```

The disabled lines are gone. The remaining comment explains an **easy-to-misunderstand choice**: why the threshold checks post-discount price. If code and names are already clear enough, part of the comment can also go; never keep comments merely to narrate statements.

**Expected result of this cleanup step:** running code **does not change**, so observable outputs and side effects remain identical. Tests also guard against accidentally changing `>=` to `>`, confusing `subtotalVnd`, or dropping `Math.max` during editing.

If the edit only removes ordinary comment lines, runtime does not execute them; still verify they are not **tool-meaningful directives** or **content parsed by a generator**. That is why removal decisions must rely on context, not just text search.

### 4.4. Inspect the Diff, Let History Hold Old Code

After the change, the ideal diff shows **only removing disabled code lines**, or adding a short rationale comment, without altering the fee expression.

A clear commit/PR description might read:

> Clean up disabled 300,000 VND shipping threshold code; keep confirmed 500,000 VND policy. Boundary tests for 499,999 VND, 500,000 VND, and 500,001 VND remain green. Reference related product decision if available.

Since this example has no real issue ID, **do not fabricate an ID**. If the team has a real ticket or architecture decision, a genuine link to that document helps future readers find the *why*. Git history helps recover *code content* when investigating.

## 5. Workflow by State of the Disabled Code

No single action fits every comment containing code. Classify as follows:

| State after investigation | Appropriate action | Required evidence |
| --- | --- | --- |
| **Replaced old code, no longer called** | Delete commented block; keep tests and rationale in the right place | Active contract, committed history (if available), small diff, tests. |
| **Unscheduled experimental idea** | Remove from maintained code path; if still valuable, capture in an issue/proposal or experiment branch per workflow | Owner, goal, retention basis, traceability. |
| **Temporarily disabled due to ongoing incident** | Identify ticket, owner, deadline, and resolution criteria; plan fix/restoration | Incident analysis, tests, deployment impact, temporary safeguards. |
| **Feature needing runtime toggle** | Use controlled feature flags/config instead of commenting/uncommenting source | Safe defaults, owner, flag removal plan, tests for needed branches. |
| **Intentional alternative choice** | Use abstraction/strategy with contract and tests if parallel paths genuinely coexist | Two implementations with distinct purposes, selection criteria, tests. |
| **Directive/documentation/example comment** | Keep and update if valid; do not delete as dead code | Know which tool or user depends on it. |
| **Code showing secrets or vulnerabilities** | Follow security incident workflow; do not just delete the comment | Leak assessment, credential rotation/revocation, history and related copies check. |

### 5.1. What If the Disabled Code Was Never Committed?

Do not automatically delete and say "we have Git". Determine whether the snippet is an **experiment to continue**, an **idea needing only prose**, or **valueless code**:

- If the experiment needs keeping to continue work, use an intentional branch or commit per team convention, with clear tests and status info. Avoid pushing half-finished experiments to the main branch.
- If you only need to remember *the problem to solve*, an issue with goals and acceptance criteria beats leaving half a function in comments.
- If the code is genuinely no longer needed and has no reason to be preserved, delete it after checking context; **never commit dead code just to store it**.

Version control helps trace recorded work, yet **cannot replace decisions on managing unfinished work**.

### 5.2. Feature Flags Differ from Commented-Out Code

```ts
// Do not enable features by editing comments and redeploying:
// await notificationService.sendOrderConfirmation(order);
```

If a feature needs toggling during rollout, a configuration flag with a contract may exist:

```ts
if (flags.sendOrderConfirmation) {
  await notificationService.sendOrderConfirmation(order);
}
```

However, **a feature flag is not automatically a good solution**: it adds branches requiring testing, demands safe defaults, config synchronization, and a removal plan once rollout finishes. For an obsolete path no longer needed at all, **deleting code** is usually simpler than creating a permanent flag.

Especially if the operation involves payments, permissions, or transactions, place flags at proper business boundaries with risk controls. Never use feature flags to bypass authentication or perform invalid state transitions.

## 6. Sensitive Case: Disabled Code Hiding a Bug

Consider this snippet in an API:

```ts
async function updateProfile(
  actorId: string,
  profileOwnerId: string,
  changes: ProfileChanges
): Promise<void> {
  // if (actorId !== profileOwnerId) {
  //   throw new Error("Forbidden");
  // }

  await profiles.update(profileOwnerId, changes);
}
```

An authorization check sitting inside a comment **is an urgent risk signal needing verification**, yet is not sufficient basis to conclude simply uncommenting it is the right fix. The API might have moved to trusted authorization middleware at another layer; or disabling the guard may have opened a vulnerability. Trace:

1. Which callers and middleware authenticate/authorize? Does this check apply across every call path, including jobs, tests, and internal routes?
2. Are there admin roles, delegated permissions, tenants, or valid exceptions where `actorId !== profileOwnerId` alone was inaccurate?
3. What do commit history and tickets say about why the guard was disabled?
4. Are there security/integration tests for both allowed and denied access?
5. Who has authority to confirm the active access policy?

**Do not delete the trace and pretend the bug is gone; nor restore the old guard verbatim without knowing the contract.** If missing authorization is discovered, handle it as a **bug/security fix** with proper testing and impact assessment, separate from comment cleanup. This is a textbook illustration of the principle **a code smell is a signal to investigate, not an automatic diagnosis**.

### Comments Containing Secrets Require Separate Handling

If an API key, password, or token appears in commented-out code, merely deleting that line in a new commit **does not remove the secret from earlier commits or existing clones**. Follow the organization's incident response process, including revoking/rotating credentials and handling copies/history as needed. **Never include secrets in lesson materials, commit messages, or public tickets.**

## 7. What Belongs in Comments, Git, Issues, and Tests?

A maintainable design usually avoids large chunks of disabled code while still keeping knowledge in the right places:

| Information to keep | Appropriate place | Why? |
| --- | --- | --- |
| **Previously committed code** | Git history/diffs | Exact revision changes can be traced as long as history remains reachable. |
| **Rationale for the current rule** | Short comments, contract docs, ADRs, or nearby docs | Helps readers understand *why*, without guessing from old code. |
| **Remaining work** | Issue/ticket with owner and completion criteria | Tracks work far better than a vague TODO. |
| **Current behavior** | Unit/integration/contract tests | Catches regressions during refactoring. |
| **Rollback procedures** | Runbooks, deployment workflows, and data plans | Rollback requires much more than old source code. |
| **Unfinished experiments** | Branches, experimental commits, research notes per convention | Avoids misleading maintainers into thinking another live path exists. |

### Good Comments State Reasons, Not Duplicate Statements

Less useful example:

```ts
// If amount is >= 500,000 then free shipping.
if (afterDiscountVnd >= 500_000) return 0;
```

The comment merely repeats the expression. If 500,000 VND is an important business number, a **constant name** also helps:

```ts
const FREE_SHIPPING_THRESHOLD_VND = 500_000;

// Use post-discount price: coupons can push an order below the threshold.
if (afterDiscountVnd >= FREE_SHIPPING_THRESHOLD_VND) {
  return 0;
}
```

This example separates two things:

- **Constant name** clarifies what the number represents.
- **Comment** explains why post-discount price is checked rather than item subtotal.

If the number varies by merchant or time, a configurable policy with an accurate data source may be needed rather than a global constant. That is a separate business design decision, not something to drag into a comment-removal PR.

### When Is a TODO Useful?

```ts
// TODO: replace retry strategy after incident review finishes.
// Tracked in the team's real issue, with owner and acceptance criteria.
```

A TODO can link a point in code to pending work, yet only holds value when backed by a **real tracking path and an accountable owner**. A "fix later" TODO lingering for years without anyone knowing when *later* is can mask deferred problems.

## 8. Connecting Comment Cleanup to Other Code Smells

Disabled blocks can make a function or class look complex, yet sometimes they obscure unclear structure that is actively running:

| Related smell | Relationship to commented-out code | Diagnostic direction |
| --- | --- | --- |
| **Long Method** | Multiple old trials lengthen the function and obscure the live flow. | Exclude disabled code from behavioral analysis; clarify active blocks and consider Extract Function if distinct responsibilities exist. |
| **Large Class** | Class holds old disabled methods mixed with many active features. | Identify APIs/components actually in use; check responsibility boundaries before Extract Class. |
| **Duplicate Code** | A disabled block and a running block may look alike, adding noise to clone detection. | Separate historical copies from logic executing in multiple places; only share when responsibilities match. |
| **Feature Envy** | Comments explaining deep access into another class's data may hide misplaced behavior. | Read running code, data owners, and invariants; do not merely delete comments. |
| **Shotgun Surgery** | A rule previously edited across many files still has old versions in comments. | Find *active paths* expressing the same policy, review bug history, and consider centralizing responsibility. |

The goal is to **clarify what the system actually does**, and only then pick appropriate structural fixes. Deleting comments is not proof that the remaining code is well designed.

## 9. Safe Decision-Making Process

```mermaid
flowchart TD
    A["Spot a commented-out code block"] --> B["Classify: dead code, directive, doc, or temporary path?"]
    B --> C{"Affects build/tools or used by convention?"}
    C -- "Yes" --> D["Keep or adjust per tool contract"]
    C -- "No" --> E["Verify active behavior and policy"]
    E --> F["Inspect callers, tests, and version history"]
    F --> G{"Decision reached on disabled block?"}
    G -- "Not yet" --> H["Clarify owner, ticket, risks, and resolution criteria"]
    H --> F
    G -- "Yes, retire completely" --> I["Ensure tests; delete disabled code"]
    G -- "Needs parallel operation" --> J["Design flag/strategy with contract and tests"]
    I --> K["Review diff, run tests, confirm behavior unchanged"]
    J --> K
    K --> L["Document rationale in commit/PR, stop when sufficient"]
```

### A Short Working Checklist

1. **Observe:** pinpoint which code is disabled and which code still runs. Never assume from a comment that a working fallback exists.
2. **Classify:** identify whether it is old code, an experiment, a directive, documentation, a pending branch, or an incident trace.
3. **Verify context:** inspect callers, contracts, commit/PR history, active policy, and owners.
4. **Protect behavior:** add tests at the appropriate level for outputs, error branches, edge cases, and side effects. For read/write operations, add integration tests when essential.
5. **Choose minimal change:** if old code is no longer needed, delete the comment; if rationale matters, keep the explanation rather than disabled implementation; if a feature must toggle, use a properly designed control mechanism.
6. **Review diff and verify:** inspect the diff to avoid altering live code. Run required build/lint/test/contract checks per project workflow.
7. **Record history properly:** commit/PR states intent, tests run, and links to real docs if present.
8. **Stop at the right time:** do not take the opportunity to change rules, reformat whole files, split services, or build a feature-flag framework when the goal is merely cleaning disabled code.

How many test types to run depends on risk: deleting an ordinary comment in a pure helper differs from cleaning commented code around user authentication, payments, migrations, or compiler directives.

## 10. Situations When Not to Delete Immediately

**Comment valuable for explaining unusual compatibility.** For instance, an old client demands data in a non-natural order; a short comment with contract source may be needed. Yet keeping an old disabled implementation is unnecessary.

**Directives recognized by tools.** Type-checking directives, generator annotations, or pragmas placed in comments can change builds. Read tool/contract docs before editing.

**Code in documentation or error-case tests.** A block displayed intentionally to illustrate an invalid case is not "dead code"; it is data/documentation.

**Active incident handling with a critical temporary path.** When recovery has an owner, emergency runbook, and clear timeframe, do not delete traces before coordinating. Still, comments must not be treated as a safe production rollback mechanism; move toward reliable controls.

**Uncertain whether old code was committed.** Before deleting, clarify if unfinished work needs intentional saving. Never assume everything is automatically in Git.

**Disabled block suggests a serious bug.** Commented-out validation, monetary limit checks, data guards, or error handling require prompt investigation with an owner. Deleting comment lines without resolving functional/security issues is not a meaningful fix.

## 11. Practice Exercise: Removing Old Code Without Altering the Contract

An order-handling fee service:

```ts
type Checkout = Readonly<{
  payableVnd: number;
  customerTier: "regular" | "gold";
}>;

function calculateHandlingFeeVnd(checkout: Checkout): number {
  // Old campaign:
  // if (checkout.customerTier === "gold") {
  //   return 0;
  // }

  const baseFeeVnd = checkout.payableVnd < 100_000
    ? 10_000
    : 5_000;

  return baseFeeVnd;
}
```

Under the current hypothetical specification, **handling fee does not depend on membership tier**. Orders under 100,000 VND pay 10,000 VND; orders 100,000 VND or more pay 5,000 VND.

**Question 1:** Which code is executing? How much does a `gold` buyer with 80,000 VND currently pay?

**Question 2:** If the old campaign block was already committed, should it remain as a comment? If it was never committed and a new campaign is planned for launch, what must be clarified?

**Question 3:** Describe a minimal cleanup diff and the needed behavioral tests. Should `< 100_000` be changed to `<= 100_000` in the same step?

**Question 4:** If Business confirms the free fee for `gold` **must still be active**, is the right action "delete comment" or handling it as a functional bug?

### Reference Solutions

**Question 1:** The `gold` branch is disabled; current code branches on `payableVnd`. For 80,000 VND, the fee is **10,000 VND** even when `customerTier` is `gold`.

**Question 2:** If the old campaign is no longer active, delete the disabled block after confirming history and active contract. If product plans still exist, move requirements, launch milestone, owner, and acceptance criteria into a tracking tool; do not leave an unverified branch sitting in comments for months.

**Question 3:** Keep the executing part intact:

```ts
function calculateHandlingFeeVnd(checkout: Checkout): number {
  const baseFeeVnd = checkout.payableVnd < 100_000
    ? 10_000
    : 5_000;
  return baseFeeVnd;
}
```

Simple tests:

```ts
import { expect, it } from "vitest";
import { calculateHandlingFeeVnd } from "./handling-fee";

it("does not apply the old gold campaign", () => {
  expect(calculateHandlingFeeVnd({
    payableVnd: 80_000,
    customerTier: "gold",
  })).toBe(10_000);
});

it("preserves values on both sides and right at the threshold", () => {
  for (const [payableVnd, expectedFeeVnd] of [
    [99_999, 10_000],
    [100_000, 5_000],
    [100_001, 5_000],
  ]) {
    expect(calculateHandlingFeeVnd({
      payableVnd,
      customerTier: "regular",
    })).toBe(expectedFeeVnd);
  }
});
```

This example assumes the function is exported from module `handling-fee` and inputs are valid integer VND. Changing `<` to `<=` moves **100,000 VND** from 5,000 VND to 10,000 VND, making it a **behavior change**, not comment cleanup.

**Question 4:** If free handling for `gold` is still an active requirement, the disabled branch may be a bug. Confirm the spec and impact, build acceptance tests for `gold` customers, fix behavior, verify the system, and clearly document the change. **Never bundle a business bug fix into a commit that only claims "remove comment".**

### Self-Check Exercise

Review a real piece of code your team maintains (without sharing secret data). Classify every comment longer than one line: *rationale*, *documentation*, *directive*, or *disabled code*. For each disabled block, record:

- Original reason (confirmed or still guessed).
- Active contract and protecting tests.
- Whether history is traceable.
- Who is responsible for deciding to delete, keep, or turn into a real feature.
- Smallest reviewable step and how to verify behavior did not change.

If you cannot answer the core points, keep investigating instead of bulk-deleting with search-and-replace.

## 12. Review Checklist When Deleting Commented-Out Code

1. **Is this genuinely disabled code?** Could it be a directive, documentation, example, or data read by another tool?
2. **Is running behavior clear?** Do we know which path is active and which exists only in comments?
3. **Who confirmed the active business rule?** Is there any discrepancy between old code, new code, and specification?
4. **Is old code committed and retrievable?** Are we confusing Git history with uncommitted edits?
5. **Is there an important reason worth keeping as knowledge?** Should it live in an explanatory comment, issue, PR, or ADR instead of disabled code?
6. **Are there security or operational risks needing separate handling?** Guards, tokens, migrations, events, retries, or rollbacks?
7. **Do tests protect the right behavior?** Outputs, boundaries, errors, side effects, and key callers?
8. **Is the diff truly minimal?** Did deleting comments accidentally alter conditions, rounding, call order, or schemas?
9. **Is there a proper toggle mechanism if needed?** Does a feature flag have an owner and removal plan, or was it added just to keep old code?
10. **Does change history have enough context?** Commit/PR explains rationale, test evidence, and decision sources when available.
11. **Do we know when to stop?** No need to redesign an entire architecture when the goal is merely clarifying source via a verified cleanup step.

**Conclusion:** Commented-out code is usually an **unresolved trace**, not a reliable versioning or rollback method. To handle it safely, classify the comment's role accurately, confirm the active contract, rely on **Git history for recorded code**, and use **tests to protect behavior**. Delete outdated code when backed by sufficient evidence, keep useful explanations, and move live requirements into proper work-tracking or feature-control mechanisms. Good refactoring makes active code easier to understand **without turning a comment cleanup into an unintended business change**.
