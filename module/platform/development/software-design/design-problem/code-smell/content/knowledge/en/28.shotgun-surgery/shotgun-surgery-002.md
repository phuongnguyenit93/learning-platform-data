# Using Change History to Find Dispersed Rules

> **Chapter:** Shotgun Surgery  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; verify with context, tests, and metrics, then choose suitable refactoring techniques instead of making mechanical edits.

A seemingly small request — "shorten the standard order-cancellation window from 24 hours to 12 hours" — can trigger edits across the customer-facing API, support tools, automated workers, and multiple tests. If each component independently evaluates `now - placedAt <= window`, the developer must remember to update every copy. Missing a single location allows the same order to be cancellable from one channel while rejected on another.

That is the kind of risk the **Shotgun Surgery** code smell warns about: **one reason to change** forces developers to make **many small edits across many places**, usually because knowledge or responsibility lacks a clear owner.

However, a commit touching ten files **is not enough to prove** Shotgun Surgery. Adding a feature can legitimately require updating the domain, API schema, UI, migration, documentation, and tests. A formatter or renaming campaign can also touch hundreds of files without having anything to do with dispersed rules.

This lesson uses **change history (Git history)** as a source of evidence: investigating changes with the same intent, checking **which pieces are frequently edited together**, inspecting the semantics of each diff, and then identifying which rule is duplicated or misplaced. The desired outcome is not a pretty co-change chart, but **a hypothesis about rule ownership, tests to verify it, and a controlled refactoring plan**.

This is a methodology lesson, not a Git analysis report of a real repository. All commit hashes, example paths, and statistics below are **constructed for illustration**, not queried from a learner's actual project.

After this lesson, you will be able to:

- Distinguish **Shotgun Surgery**, **Duplicate Code**, and **Divergent Change** by reason to change.
- Use `git log`, `git show`, `git blame`, `git log -S/-G`, and file history to gather evidence of dispersion.
- Build a **commit × decision-site matrix**, separating co-changes caused by a shared policy from co-changes caused by infrastructure or formatting.
- Use **co-change**, number of edit sites, and Jaccard metrics to guide investigation without inferring causation from correlation alone.
- Recognize counter-evidence such as channel-specific policies, historical versions, and override permissions.
- Move **one verified shared rule** to its responsible owner while preserving distinct contracts at each caller.
- Write TypeScript/Vitest tests for outcomes, boundary conditions, error precedence, and side effects before and after refactoring.
- Evaluate changes using hypothetical historical scenarios and maintenance data, not merely by fewer files changed.

## 1. Why is change history more useful than looking at one file?

When reading one file, we see the **current** structure. Shotgun Surgery, however, is about **change dynamics**: where a past decision forced the team to edit, why they edited it, and where things were missed.

Consider two groups of commits:

- **Group A:** changes the cancellation window from 48 → 24 hours, editing the same window-calculation expression in Customer API, Support API, and batch worker.
- **Group B:** adds a `cancellationReason` column to the database, request schema, response mapper, UI, and tests.

Both may edit multiple files. Yet Group A suggests **one cancellation rule implemented separately in multiple places**, whereas Group B may be a **cross-layer data contract** implemented with proper responsibilities. You cannot conclude from diff size alone.

### A three-layer observation model

| Evidence layer | What do we see? | What remains unknown? |
| --- | --- | --- |
| **Current code** | Three functions all compare `nowMs - placedAtMs` against a time window | Do they actually share **the same policy**? |
| **Git history** | Window-change commits usually touch all three functions | Was it a shared rule or a broad formatting/refactoring PR? |
| **Business + tests + callers** | Three channels are confirmed to apply the standard cancellation policy | Are there valid overrides, version exceptions, or separate auth rules? |

Only by combining all three layers do we have grounds to propose **a single authoritative source for the rule**.

### How Shotgun Surgery differs from nearby smells

| Smell | Core question | Signal in history |
| --- | --- | --- |
| **Shotgun Surgery** | One reason to change forces editing **many places**? | Many files/modules edited together for a single small request |
| **Divergent Change** | **One place** is edited for too many unrelated reasons? | One class appears in many independent types of commits |
| **Duplicate Code** | Is the same calculation/instruction sequence copied? | A bug or formula is fixed repeatedly across copies |
| **Feature Envy/Misplaced Behavior** | Does a rule sit away from its data/owner? | Many callers change when one entity invariant changes |
| **Long Method/Large Class** | Does encapsulation obscure a single responsibility? | One small change touches many branches inside one method/class |
| **Repeated Conditionals** | Is the same type code checked in multiple places? | Adding one variant forces adding many `case` branches |

Smells can coexist: a duplicated rule is **Duplicate Code**, which causes a requirement to edit multiple copies and leads to **Shotgun Surgery**. Yet **changing together** does not automatically mean **the same rule**.

## 2. Identify "one reason to change" before counting commits

A good starting point is not "which file is edited most often?", but a meaningful question:

> When the standard order-cancellation policy changes, how many places must understand and modify the formula deciding whether an order may still be cancelled?

Reasons to change may include:

- Changing the **standard cancellation window** from 48 hours to 24 hours.
- Changing the **boundary**: is cancellation still allowed at exactly 24 hours, or already expired?
- Adding a **non-cancellable status** after handoff to the shipping carrier.
- Adding an **exception for booked orders** under a separate policy.
- Adjusting **UI messaging** about the cancellation deadline without changing backend rules.

The first three changes may belong to one **core policy**; the latter two require analysis to see whether they truly belong to the same policy.

### From business requirement to "decision points"

List the places that **independently decide** the condition, rather than listing every file containing the word `cancel`:

1. Customer API has `if (status !== "PLACED")` and compares the time window.
2. Self-service support portal has the same two conditions.
3. Worker checks whether orders are eligible for auto-cancellation under the same policy.
4. UI only renders the cancel button based on the server snapshot and **should not** be an authoritative source.
5. Repository only loads/saves orders; event publisher only emits events and **does not** compute deadlines itself.
6. Tests assert the conditions; tests updated alongside a policy are necessary, **not duplicated runtime responsibility**.

This breakdown prevents confusing a **legitimate multi-layer change** with multiple places **independently implementing one decision**.

## 3. Gathering Git evidence: find commits, read diffs, trace lines

The commands below **are examples for learners to run in an authorized repository**; this lesson does not run Git or read any repository outside the lesson scope. Replace `src/...` with your project's real paths and adjust time ranges to match available data.

### 3.1. Finding changes over time

```bash
# List commits and changed files in the relevant code area.
git log --since="2026-01-01" --date=short \
  --pretty=format:'%h %ad %s' --name-only -- src/orders/

# Inspect the diff of a commit suspected of a business-rule change.
git show --stat --oneline 8f31a21
git show --format=fuller 8f31a21 -- src/orders/
```

The examples use `\` line continuation common in Bash-style shells. In PowerShell, **write the command on one line** or use PowerShell's line-continuation syntax rather than copying Bash backslashes.

The goal of `git show` is to locate **specific code fragments** changing together: conditions, constants, error mappings, tests, and the reason in the commit/PR. A commit touching API, worker, and tests that **only renames a method** is not evidence of a duplicated rule.

### 3.2. Finding commits that changed a string or expression

```bash
# Pickaxe: commits that change the occurrence count of this string.
git log -S 'CANCELLATION_WINDOW_MS' -- src/orders/

# Regex in diffs: changed lines matching the pattern.
git log -G 'placedAtMs|WINDOW_EXPIRED' -- src/orders/
```

Important distinction:

- `-S "text"` finds changes that **increase/decrease the occurrence count** of a string; if a usage is edited while the total occurrence count stays the same, it may not be returned.
- `-G "regex"` finds diffs with **added/removed lines** matching the regex; useful when multiple constant names or syntactic variations exist.
- Neither **understands business meaning automatically**, nor do they catch every change across renames, generated code, or policies in external systems.

Do not search only for `24 * 60 * 60 * 1000`: one place might use `Duration.ofHours(24)`, another a config key `cancel_window_hours`. Trace the **concept** and its mappings, not just literals.

### 3.3. Finding who edited a snippet and why in context

```bash
# Lines 15-35 are illustrative; determine the actual range.
git blame -L 15,35 -- src/orders/customer-cancel.ts

# Inspect a file's history, following renames when possible.
git log --follow -- src/orders/customer-cancel.ts
```

`git blame` shows **the most recent commit that touched the current line** as Git tracks it; it **does not prove that person created the rule** or why the decision was right. Lines can be moved, formatted, squashed, cherry-picked, or auto-generated. Read the commit/PR/ticket and surrounding code before concluding.

### 3.4. Observing changes by file or by code region?

- **File level:** "API file and support file often change together" — easy to find, but noisy.
- **Method/hunk level:** "Two expressions checking `placedAtMs` were edited in the same way" — stronger evidence.
- **Business-decision level:** "Both apply the same standard cancellation window" — verify with owner/tests.
- **Runtime-behavior level:** "Both channels accept/reject at the exact same boundary" — verify with tests.

Therefore, start at the file level to **narrow the area**, then inspect method-level diffs and compare against the contract. Do not treat a co-change heatmap as an automatic verdict.

## 4. Change-history example: the same decision appearing in many places

Suppose an illustrative repository contains the following locations:

| Symbol | Location | Reasonable responsibility |
| --- | --- | --- |
| **A** | `customer-cancel.ts` | Validate and orchestrate customer requests |
| **B** | `support-self-service-cancel.ts` | Orchestrate standard cancellation in the support channel |
| **C** | `auto-cancel-worker.ts` | Select jobs matching the same standard eligibility |
| **D** | `order-repository.ts` | Load/save order data |
| **E** | `cancel-policy.test.ts` | Protect the rule and boundary points |
| **F** | `cancel-ui.ts` | Display info/action buttons based on backend result |

The commits below are **simulated data** for learning analysis; hashes and dates do not refer to any real Git repository.

| Illustrative commit | Change intent | A | B | C | D | E | F |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `8f31a21` | Change standard deadline 48 → 24 hours | ✓ | ✓ | ✓ |  | ✓ | ✓ |
| `2be0d64` | Fix off-by-one at exact 24-hour boundary | ✓ | ✓ | ✓ |  | ✓ |  |
| `6cd91af` | Prevent cancelling SHIPPED orders | ✓ | ✓ | ✓ |  | ✓ | ✓ |
| `d4a39f0` | Run formatter/rename across the module | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `f313dc0` | Grant support agents a special override |  | ✓ |  |  | ✓ |  |
| `13eac21` | Change repository data mapping |  |  |  | ✓ | ✓ |  |

### What conclusions are justified?

- The first three commits are **strong candidates**: the same rule change touched A/B/C, and E/F changed to reflect the outcome. Inspect **hunks** to confirm A/B/C themselves contain the same expression.
- The formatter commit marks every column yet **does not prove** dispersed business logic; exclude it from the policy study set.
- The support-override commit touching only B does not mean B was "forgotten" or wrong. It is a **role/channel-specific policy** if confirmed by the contract.
- Repository may only need changes when schemas change; **do not** force every D edit into the same policy refactoring.
- Test E appearing alongside policy changes is **proper and necessary**, not duplicated business responsibility.
- UI F may need copywriting/visibility updates; this does not prove UI should own the cancellation formula.

The key is **classifying reasons and hunks**. Do not treat "A, B, and C often appear together" as sole proof to merge code.

## 5. Co-change matrices raise questions; they do not answer for humans

Some repository analysis tools build a **co-change** graph: each node is a file/module, and an edge connects two nodes if they often appear in the same commits. Graphs help find where to look, yet cannot know **why**.

### 5.1. An illustrative sketch

```mermaid
flowchart LR
    R["One request: change standard cancellation policy"] --> A["Customer API: calculates window itself"]
    R --> B["Support self-service: calculates window itself"]
    R --> C["Auto-cancel worker: calculates window itself"]
    A --> X["Risk of omission/inconsistency"]
    B --> X
    C --> X
    R --> T["Tests, UI, docs: contract updates"]
```

Here A/B/C are **decision-bearing sites**, whereas test/UI updates can be **legitimate consequences** of a contract change. Do not use "one commit should only edit one file" to judge design quality.

### 5.2. An illustrative metric: Jaccard co-change index

Suppose among **12 commits filtered to the standard-cancellation topic**, A appears in 7 commits, B in 6 commits, and both A and B appear together in 5 commits.

\[
J(A,B) = \frac{|C_A \cap C_B|}{|C_A \cup C_B|}
       = \frac{5}{7 + 6 - 5}
       = \frac{5}{8} = 0{,}625
\]

Where `C_A` and `C_B` are the sets of **selected** commits touching A and B. The ratio 0.625 only says that **the two files frequently appear together in the analyzed set**. It does not prove a formula was copied, nor does it establish causation or guaranteed benefit from merging files.

**When using this metric, explicitly state:**

- Which time range was selected and why?
- Are merges, reverts, squashes, generated code, and formatters included?
- Could one large commit "connect" every file?
- Is data incomplete due to shallow clones, repository migrations, or rewritten history?
- Were commits filtered by **business intent** or merely by keywords?
- Is a large file edited often for many unrelated reasons?

You can also compare **change breadth** (how many components must be edited in a policy change), **churn**, missed-branch bug counts, and test flakiness. All of these are **supporting signals**, not automatic verdict thresholds.

## 6. Reading diffs at rule level: which copies are truly equivalent?

Suppose after reading history we confirm that all three execution paths A/B/C enforce **one standard order-cancellation contract**:

1. Only `PLACED` status is eligible.
2. Elapsed time since placing the order **must not exceed** 24 hours.
3. **At exactly 24 hours, cancellation is still allowed**.
4. When status is invalid, API paths return the status error before the expiry error.
5. The worker only needs to decide **eligible or not**, without throwing an HTTP error.
6. Agent authorization and override permissions are a **separate contract**, not part of this shared check.

We will write TypeScript to observe these scattered points.

### 6.1. Data types for the case study

```ts
type OrderStatus = "PLACED" | "SHIPPED" | "CANCELLED";

type OrderSnapshot = Readonly<{
  id: string;
  placedAtMs: number;
  status: OrderStatus;
}>;

const CANCELLATION_WINDOW_MS = 24 * 60 * 60 * 1000;
```

Assume `placedAtMs` and `nowMs` are valid Unix milliseconds, records are parsed/validated at the boundary, and the clock is read at the right time. The example does not define a policy for future timestamps; adding a `nowMs < placedAtMs` validation would be a **separate business change**, not an automatic code-cleanup step.

### 6.2. Before: two channels both check locally and throw

```ts
function assertWebCancellationBefore(
  order: OrderSnapshot,
  nowMs: number
): void {
  if (order.status !== "PLACED") {
    throw new Error("Order is not cancellable");
  }
  if (nowMs - order.placedAtMs > CANCELLATION_WINDOW_MS) {
    throw new Error("Cancellation window expired");
  }
}

function assertSupportSelfServiceBefore(
  order: OrderSnapshot,
  nowMs: number
): void {
  if (order.status !== "PLACED") {
    throw new Error("Order is not cancellable");
  }
  if (nowMs - order.placedAtMs > CANCELLATION_WINDOW_MS) {
    throw new Error("Cancellation window expired");
  }
}
```

The two functions have different names because they sit in two channels, yet their business logic is **identical under the verified contract**. If the policy changes from 24 → 12 hours, updating one and forgetting the other creates divergent behavior.

### 6.3. Before: worker repeats the condition as a Boolean

```ts
function canAutoCancelBefore(
  order: OrderSnapshot,
  nowMs: number
): boolean {
  return order.status === "PLACED"
    && nowMs - order.placedAtMs <= CANCELLATION_WINDOW_MS;
}
```

The worker does not `throw`; it needs `true/false` to select an order for the next step. Searching only for identical code text could **miss this duplicate** because the expression uses `<=` and `&&` instead of `>` with two error branches.

This is why examining history and **semantics** matters: the same policy can be expressed in multiple syntactic forms.

### 6.4. Matrix to preserve

| Order | Time | Web/support API | Worker |
| --- | --- | --- | --- |
| `PLACED` | Within window | Allowed | `true` |
| `PLACED` | Exactly `placedAt + 24h` | Allowed | `true` |
| `PLACED` | `placedAt + 24h + 1ms` | `Cancellation window expired` | `false` |
| `SHIPPED` | Within window | `Order is not cancellable` | `false` |
| `CANCELLED` | Within window | `Order is not cancellable` | `false` |
| `SHIPPED` | Expired | **Status error first** | `false` |

The two API paths have an **error contract**, and the worker has a **selection contract**, yet all share one **eligibility decision**. Do not force every caller to use the same error type if that is not required.

## 7. From historical evidence to a single policy owner

One solution after confirming the shared rule is creating a **CancellationEligibilityPolicy** or a pure domain function with a clear API returning a result carrying the rejection reason.

### 7.1. A decision contract that preserves error details

```ts
type CancellationAssessment =
  | Readonly<{ eligible: true }>
  | Readonly<{
      eligible: false;
      reason: "WRONG_STATUS" | "WINDOW_EXPIRED";
    }>;

function assessStandardCancellation(
  order: OrderSnapshot,
  nowMs: number
): CancellationAssessment {
  if (order.status !== "PLACED") {
    return { eligible: false, reason: "WRONG_STATUS" };
  }

  if (nowMs - order.placedAtMs > CANCELLATION_WINDOW_MS) {
    return { eligible: false, reason: "WINDOW_EXPIRED" };
  }

  return { eligible: true };
}
```

**Why not return just a Boolean?** For the worker, a Boolean suffices. The API, however, must preserve **the failure reason** and precedence order. A discriminated result lets both share **one decision**, while adapters decide how to present it to each caller.

This policy is pure: no database calls, no hidden `Date.now()`, no user-permission checks, no event emission. It takes a **verified snapshot** and caller-supplied timestamp, making boundary testing straightforward.

### 7.2. Adapters preserving API channel errors

```ts
function assertStandardCancellation(
  order: OrderSnapshot,
  nowMs: number
): void {
  const assessment = assessStandardCancellation(order, nowMs);

  if (assessment.eligible) return;

  if (assessment.reason === "WRONG_STATUS") {
    throw new Error("Order is not cancellable");
  }

  throw new Error("Cancellation window expired");
}

function assertWebCancellationAfter(
  order: OrderSnapshot,
  nowMs: number
): void {
  assertStandardCancellation(order, nowMs);
}

function assertSupportSelfServiceAfter(
  order: OrderSnapshot,
  nowMs: number
): void {
  assertStandardCancellation(order, nowMs);
}

function canAutoCancelAfter(
  order: OrderSnapshot,
  nowMs: number
): boolean {
  return assessStandardCancellation(order, nowMs).eligible;
}
```

`assertWebCancellationAfter` and `assertSupportSelfServiceAfter` are **compatibility adapters illustrating legacy caller paths**. If they only forward and are not public contracts, once all callers migrate they can be removed in favor of calling `assertStandardCancellation` directly at the appropriate boundary. **Do not solve Shotgun Surgery by adding dozens of useless Middle Men.**

At the same time, if support agents **are allowed to override** the time window under a separate permission, you need a use case/decision flow that distinguishes **standard self-service** from **admin override**. Do not use a shared policy to accidentally strip a valid exception.

### 7.3. Ownership diagram after centralizing the rule

```mermaid
flowchart LR
    W["Customer cancellation API"] --> P["assessStandardCancellation"]
    S["Support self-service"] --> P
    J["Auto-cancel selection"] --> P
    P --> O["OrderSnapshot + nowMs"]
    W --> E["Separate HTTP error mapping + auth"]
    S --> A["Separate support permission + audit"]
    J --> Q["Separate queue/job orchestration"]
```

Changing the window from 24 → 12 hours now has **one source expressing the decision**. You may still need to update **tests, documentation, and notifications**, yet you do not have to edit three separate runtime formulas. That is what we want to reduce.

### 7.4. When should the policy live on Order instead of a helper?

You can consider `order.assessCancellationAt(nowMs)` if `Order` is a domain entity owning status and placement timestamp with a clear lifecycle. A pure function or policy object also makes sense when the same rule runs across **snapshots, read models, workers, and domain services**.

Choose the owner by **responsibility, data, and reason to change**; do not dump logic into an all-purpose `utils` folder, and do not force all cancellation logic onto an entity that would then have to know APIs, databases, and event buses.

## 8. Preserving application contracts: a shared policy does not replace orchestration

After consolidating the decision, callers still have their own jobs:

- Web API: authenticate/authorize, load order, read clock, check eligibility, persist, and return appropriate HTTP errors.
- Support self-service: similar, but with a verified support context.
- Worker: scan data to **select jobs**; when actually acting, it must still recheck against the latest state.
- Repository: persist/load data, versioning, or transactions.
- Publisher/outbox: guarantee event semantics per system design.

An illustrative application service showing boundaries:

```ts
interface OrderRepository {
  load(id: string): Promise<OrderSnapshot>;
  save(order: OrderSnapshot): Promise<void>;
}

type OrderCancelledEvent = Readonly<{
  type: "OrderCancelled";
  orderId: string;
  cancelledAtMs: number;
}>;

interface OrderPublisher {
  publish(event: OrderCancelledEvent): Promise<void>;
}

interface Clock {
  nowMs(): number;
}

class StandardCancellationService {
  constructor(
    private readonly repo: OrderRepository,
    private readonly events: OrderPublisher,
    private readonly clock: Clock
  ) {}

  async cancel(orderId: string): Promise<void> {
    const order = await this.repo.load(orderId);
    const nowMs = this.clock.nowMs();

    assertStandardCancellation(order, nowMs);

    await this.repo.save({ ...order, status: "CANCELLED" });
    await this.events.publish({
      type: "OrderCancelled",
      orderId,
      cancelledAtMs: nowMs
    });
  }
}
```

Here the service maintains the order **load → clock → policy → save → publish**, while the policy only decides eligibility. That is separation of responsibilities, not "every cancellation path must go through one omnipotent class."

**Important limitation:** `save` followed by `publish` is not automatically atomic; two concurrent requests can both read `PLACED` and both publish, or the DB save succeeds while publish fails. A real system needs transactions/optimistic locking, conditional updates, outbox/idempotency, or an equivalent contract-backed solution. **Refactoring a policy does not by itself fix concurrency or guarantee event delivery.**

## 9. Before/after tests: rules, errors, and timing

Change history only tells us **which spots may be related**. To refactor safely, tests must guard an **independent contract**. TypeScript examples use Vitest; `...Before` and `...After` functions are named distinctly so they can be compared in the same document.

### 9.1. Concrete test data

```ts
import { describe, expect, it } from "vitest";

const placedAtMs = Date.UTC(2026, 0, 10, 12, 0, 0);
const inWindowMs = placedAtMs + 60 * 60 * 1000;
const atCutoffMs = placedAtMs + CANCELLATION_WINDOW_MS;
const overCutoffMs = atCutoffMs + 1;

const placedOrder: OrderSnapshot = {
  id: "ORDER-101",
  placedAtMs,
  status: "PLACED"
};
```

`atCutoffMs` is **exactly 24 hours**, independent of the test runner's timezone; here the policy uses elapsed milliseconds. If the actual business rule says "until the end of the local day" rather than 24 elapsed hours, define a different time specification and test DST/timezones accordingly.

### 9.2. Testing all three decision paths against one contract table

```ts
const cancellationCases = [
  {
    name: "PLACED before deadline",
    order: placedOrder,
    nowMs: inWindowMs,
    eligible: true,
    error: null
  },
  {
    name: "PLACED at exact deadline",
    order: placedOrder,
    nowMs: atCutoffMs,
    eligible: true,
    error: null
  },
  {
    name: "PLACED 1 ms past deadline",
    order: placedOrder,
    nowMs: overCutoffMs,
    eligible: false,
    error: "Cancellation window expired"
  },
  {
    name: "SHIPPED within deadline",
    order: { ...placedOrder, status: "SHIPPED" as const },
    nowMs: inWindowMs,
    eligible: false,
    error: "Order is not cancellable"
  },
  {
    name: "SHIPPED past deadline: status error takes precedence",
    order: { ...placedOrder, status: "SHIPPED" as const },
    nowMs: overCutoffMs,
    eligible: false,
    error: "Order is not cancellable"
  }
] as const;

describe("standard cancellation eligibility contract", () => {
  it.each(cancellationCases)(
    "$name",
    ({ order, nowMs, eligible, error }) => {
      const decision = assessStandardCancellation(order, nowMs);

      expect(decision.eligible).toBe(eligible);
      expect(canAutoCancelBefore(order, nowMs)).toBe(eligible);
      expect(canAutoCancelAfter(order, nowMs)).toBe(eligible);

      const checks = [
        () => assertWebCancellationBefore(order, nowMs),
        () => assertSupportSelfServiceBefore(order, nowMs),
        () => assertWebCancellationAfter(order, nowMs),
        () => assertSupportSelfServiceAfter(order, nowMs)
      ];

      for (const check of checks) {
        if (error === null) {
          expect(check).not.toThrow();
        } else {
          expect(check).toThrow(error);
        }
      }
    }
  );
});
```

Tests with **explicit expected outcomes** detect when both before and after implementations share a bug. Expired `SHIPPED` specifically tests **error precedence**: a refactor that accidentally checks the deadline before status will return the wrong error.

### 9.3. Testing decision reasons instead of Booleans alone

```ts
describe("cancellation decision reasons", () => {
  it("returns reason WINDOW_EXPIRED when past deadline", () => {
    expect(assessStandardCancellation(
      placedOrder,
      overCutoffMs
    )).toEqual({
      eligible: false,
      reason: "WINDOW_EXPIRED"
    });
  });

  it("returns reason WRONG_STATUS for SHIPPED", () => {
    expect(assessStandardCancellation(
      { ...placedOrder, status: "SHIPPED" },
      overCutoffMs
    )).toEqual({
      eligible: false,
      reason: "WRONG_STATUS"
    });
  });

  it("keeps the exact 24-hour mark valid", () => {
    expect(assessStandardCancellation(
      placedOrder,
      atCutoffMs
    )).toEqual({ eligible: true });
  });
});
```

If an external API must use versioned error codes or localized text, the adapter should map `reason` to that contract. The policy itself should not return HTTP statuses, UI strings, or localized text.

### 9.4. Testing I/O boundaries when integrating the policy into a service

```ts
function serviceFixture(
  initial: OrderSnapshot,
  nowMs: number
) {
  let stored = { ...initial };
  const trace: string[] = [];
  const emitted: OrderCancelledEvent[] = [];

  const repo: OrderRepository = {
    async load(id) {
      trace.push("load:" + id);
      return { ...stored };
    },
    async save(next) {
      trace.push("save:" + next.status);
      stored = { ...next };
    }
  };

  const events: OrderPublisher = {
    async publish(event) {
      trace.push("publish:" + event.type);
      emitted.push({ ...event });
    }
  };

  const clock: Clock = {
    nowMs() {
      trace.push("clock");
      return nowMs;
    }
  };

  return {
    repo, events, clock, trace, emitted,
    stored: () => ({ ...stored })
  };
}

describe("standard cancellation orchestration", () => {
  it("saves before publishing event; reads clock once", async () => {
    const f = serviceFixture(placedOrder, inWindowMs);
    const service = new StandardCancellationService(
      f.repo, f.events, f.clock
    );

    await service.cancel(placedOrder.id);

    expect(f.stored().status).toBe("CANCELLED");
    expect(f.trace).toEqual([
      "load:ORDER-101",
      "clock",
      "save:CANCELLED",
      "publish:OrderCancelled"
    ]);
    expect(f.emitted).toEqual([{
      type: "OrderCancelled",
      orderId: "ORDER-101",
      cancelledAtMs: inWindowMs
    }]);
  });

  it("expired order neither saves nor publishes", async () => {
    const f = serviceFixture(placedOrder, overCutoffMs);
    const service = new StandardCancellationService(
      f.repo, f.events, f.clock
    );

    await expect(service.cancel(placedOrder.id))
      .rejects.toThrow("Cancellation window expired");

    expect(f.trace).toEqual(["load:ORDER-101", "clock"]);
    expect(f.stored().status).toBe("PLACED");
    expect(f.emitted).toEqual([]);
  });
});
```

The fake repository returns snapshots by value and `save` writes by value, **without simulating ORM tracking or transactions**. Integration tests with real storage/queues are needed if contracts require concurrency, idempotency, rollback, or event guarantees. The test here protects **the ordering and decision** of the illustrative use case.

### 9.5. Change-history tests must test the rule, not the commit

Do not write a test like "a new commit may only modify one file." Refactoring to centralize a policy may still legitimately require updating tests, UI, and API schemas. Write **business tests** covering cases that caused past bugs:

- Exactly 24 hours **is allowed**; 24 hours + 1 ms **is not allowed**.
- Invalid statuses are always rejected.
- Two channels applying the standard policy make **the same decision**.
- The worker does not select an order that the API would reject under the same policy.
- Authorization, overrides, transactions, and event side effects stay at their proper layers.

If a historical commit fixed a "forgot the worker branch" bug, put **that case** into the regression suite instead of pinning the count of changed files.

## 10. Places you should **not** merge even when they change together in Git

### 10.1. Each layer has a different responsibility

A new feature may require updating API DTOs, domain rules, database migrations, UI, and tests. That can be a **well-designed cross-layer change**, not a dispersed rule. Centralize **duplicated decisions**, rather than forcing every layer into one file.

### 10.2. Channels intentionally have different policies

For example:

- Customer self-cancellation: must be within 24 hours.
- Support agent with override permission: may cancel late in special situations and requires auditing.
- Auto-cancel worker: may be constrained by a different schedule cutoff or operational reason.

If history proves they **change independently**, do not create a `CancellationEverythingPolicy` with dozens of `isAdmin`, `isWorker`, `ignoreLimit` flags just to keep all `if`s in one place.

A better solution keeps **the shared standard policy**, while the **override** path has its own policy/use case with a clear contract.

### 10.3. Tests and documentation "changing together" are a healthy consequence

After changing a policy, tests, support docs, UI copy, and analytics dashboards may need updates to match the contract. This is not evidence for deleting tests or making the UI read constants directly from runtime entities.

### 10.4. Generated files and schema bindings

A commit changing a schema may touch many generated files. Do not automatically label it Shotgun Surgery; identify **the codegen source** and authoritative definitions. File counts from codegen do not reflect independent business-decision sites.

### 10.5. Large commits caused by work organization, not coupling

A PR combining cleanup, formatting, renames, and bugfixes creates spurious co-change. Conversely, a team may split one feature across multiple PRs so dependent files do not appear in the same commit. Therefore trace **PR/ticket chains and reasons for edits**, not commit adjacency alone.

### 10.6. Syntactically identical rules in different domains

Two modules both using `nowMs - createdAtMs > 24h` may check **order cancellation deadline** and **payment confirmation deadline** — identical expressions with different contracts, owners, and change trajectories. Do not merge them into a system-wide `isExpired24h` helper just because the code strings match.

### 10.7. Historical data using policy versions

An order confirmed before the cancellation window changed may need to keep **the old rule** by contract. Simply switching every reference to the new constant can corrupt historical data. Determine effective dates, policy versions, or snapshots and test them, rather than concluding solely from files having changed together.

## 11. Investigation workflow before refactoring

```mermaid
flowchart TD
    A["Choose a specific business change"] --> B["Find related commits/PRs"]
    B --> C["List touched files, methods, and hunks"]
    C --> D["Filter formatters, renames, generated files, migrations"]
    D --> E["Build a commit x decision-site matrix"]
    E --> F{"Do sites share policy semantics?"}
    F -- "Unclear" --> G["Inspect callers, tests, domain owner, exceptions"]
    G --> F
    F -- "No" --> H["Keep separate boundaries and document why"]
    F -- "Yes" --> I["Specify contract + write characterization tests"]
    I --> J["Create shared policy/owner and migrate callers"]
    J --> K["Test boundaries, errors, I/O, auth, and integration"]
    K --> L{"Fewer decision sources without breaking contracts?"}
    L -- "No" --> M["Review owner, scope, or roll back change"]
    M --> J
    L -- "Yes" --> N["Remove duplicates, update tests/docs"]
```

### Step 1 — Pick one small change with a clear trail

Prioritize requirements that have previously caused missed-update bugs: changing fees, cancellation deadlines, classification conditions, business thresholds, enum variants. Do not start by analyzing every file in the repo to merge everything.

### Step 2 — Gather historical evidence with enough context

Find commits via PRs/tickets or domain keywords, collect the changed-file list, and inspect diffs. If history was squashed/rebased, inspect PR discussions; if the repo lacks history, note the limitation and rely on tests, callers, and current code instead. Never invent "changed together" claims without evidence.

### Step 3 — Classify hunks into groups

For instance `Policy implementation`, `Policy caller/adapter`, `Validation`, `Persistence`, `UI presentation`, `Tests`, `Generated formatting`. Only hunks that **independently make the same decision** are primary candidates for centralization.

### Step 4 — Sketch a change graph annotated with causes

Record who calls whom and where the formula lives. A co-change edge should carry a note like **"changed 24-hour cutoff in both A and B"**, rather than simply "changed in the same commit."

### Step 5 — Verify the policy is truly shared

Interview/review with the owner if needed; cross-check acceptance criteria, tests, historical data, and override permissions. Refuse to merge if two meanings differ. **Do not infer a shared contract merely because three methods share the name `canCancel`.**

### Step 6 — Lock behavior before moving

Write tests for exact boundaries, errors, validation order, side effects, and historical exceptions. If the old version had a bug, separate **characterization of the bug** from **regression of the desired behavior** so reviewers see an intentional bug fix rather than calling everything pure refactoring.

### Step 7 — Move one decision point to a clear owner

Create a policy/domain method with minimal inputs and meaningful outputs, avoiding accepting a `RequestContextEverything` or calling the database from the formula. Migrate callers one by one, keep compatibility adapters when needed, and remove duplicates once every path uses the new owner.

### Step 8 — Verify according to risk scope

Unit test the policy; integration/contract test the API and worker; if databases, queues, transactions, or multiple instances are involved, test the corresponding behavior. Never use a pure-function test to claim multi-transaction consistency is solved.

### Step 9 — Test-drive a future requirement

Simulate "24 hours → 12 hours" or "make `PACKED` status non-cancellable." After refactoring, **how many implementations must change**, and do any callers still check window/status themselves? Tests, UI, and documentation may still need edits **because they are part of the contract**, yet there should not be multiple uncontrolled sources calculating the policy.

### Step 10 — Record decisions and limitations

Document the policy owner, allowed callers, channel exceptions, time source, versions, related tests, and reasons for **not** merging other branches. This decision log prevents future maintainers from recreating duplicates when adding features.

## 12. Verifying side effects and execution boundaries

A cancellation-eligibility rule can be pure, whereas **executing cancellation** typically mutates data and emits events. Moving code from three callers into one policy must not silently alter contracts outside the decision itself.

| Scope | Risk when consolidating code | Appropriate verification |
| --- | --- | --- |
| **Clock** | Each caller invokes `Date.now()` multiple times or at different moments | Inject/fix clock; test at exact cutoff |
| **Error precedence** | Boolean worker forced to throw or API changes reason | Test each adapter and combined invalid-status + expired cases |
| **Authorization** | Pure policy assumed to check permissions | API/worker keep auth/permissions from trusted sources |
| **Status persistence** | Two requests both read `PLACED` and both cancel | Optimistic lock/conditional update; integration race tests |
| **Event publication** | Save succeeds while publish fails, or publish happens before commit | Transaction/outbox/idempotency per contract |
| **Multi-tenant** | Policy or repository uses a mutable global `currentTenant` | Explicit context/tenant-scoped queries and isolation tests |
| **Worker selection** | Selects eligible orders from stale snapshot without rechecking | Revalidate at write time; ensure atomicity |
| **UI** | Shows cancel button using client clock and assumes cancellation will succeed | Backend remains the final decision authority |
| **Historical rules** | New policy applied to orders finalized before effective date | Policy version/effective date and legacy-data tests |
| **API compatibility** | Legacy callers expect different errors/response shapes | Adapters/versioning/contract tests |

**Do not equate "reducing three `if`s to one `if`" with "a concurrency-safe system."** Refactoring can reduce rule drift; persistence and event delivery still require guarantees designed at the right layers.

## 13. Anti-patterns when using history

### 13.1. Merging files just because they often commit together

Co-commits can stem from codegen, formatters, package moves, migrations, or schema updates. Before extracting an abstraction, verify **hunks, bugs, reasons to change, owners, and tests**.

### 13.2. Searching only for identical code snippets

One place writes `elapsed <= limit`, another writes `elapsed > limit` and throws. Text search may miss the equivalence. History of changing the same policy is a clue to read **semantics**, not just literals.

### 13.3. Declaring a trend from one commit

One large commit is a starting point, not statistics. Look for **multiple changes on the same theme** or recurring bugs, then test the hypothesis; if history is insufficient, state your confidence level clearly.

### 13.4. Ignoring non-simultaneous changes

A team may ship the API in this PR and the worker in the next PR. Not appearing in the same commit does not prove independence. Inspect linked tickets/PRs, release trains, and rollout phases.

### 13.5. Using unfiltered co-change metrics

A formatter config file appearing in every commit can connect all modules in the graph. Filter migrations/mechanical edits, account for commit size, and analyze at method level before inferring coupling.

### 13.6. Choosing an overly broad abstraction

Seeing a cancellation rule in three places and creating a `GlobalCancellationManager` holding auth, DB, retries, email, UI messages, worker schedules, and policy turns the original problem into a **Large Class** and potentially **Global Data**. Split responsibilities: pure policy, separate use cases/adapters.

### 13.7. Merging channels with real exceptions

Support agents granted override permissions should not be forced through a self-service policy without a valid path. Separate **shared parts** from **intentional differences**, and test permissions and auditing.

### 13.8. Changing policy during a refactor without stating it

If while centralizing a 24-hour window you casually change it to 12 hours, a failing test might be due to the business change rather than Move Method. Lock a baseline first and separate rule edits from structural moves whenever possible.

### 13.9. Using `git blame` to assign personal blame

`blame` serves **technical history** tracing, not finding who "caused the bug." The latest commit may merely be formatting or moving code. Use the output to locate context and requirements, never to blame individuals.

### 13.10. Optimizing for "one commit = one file"

Even after centralizing a policy, a new requirement still updates tests, docs, UI, or migrations. What we want to reduce is **the number of sites independently implementing the same decision**, not the total file count allowed in a commit.

### 13.11. Ignoring limitations of historical data

Shallow clones, rewritten Git history, repository splits, squashes, and cross-package moves can obscure traceability. Note confidence limits and gather additional evidence from tests, contracts, and persisted business decisions.

### 13.12. Placing a shared policy on the wrong owner

Putting cancellation conditions in `utils/time.ts` or a singleton imported by every module does not clarify ownership. Choose a home that owns **order-cancellation semantics**, testability/versioning, and clean inputs, not merely an easy-to-import file.

## 14. Metrics to track before and after

| Metric | What does it measure? | Interpretation caveat |
| --- | --- | --- |
| **Decision sites for the same policy** | How many functions calculate standard cancellation eligibility themselves? | Adapters calling the shared policy are not duplicates |
| **Change breadth for one policy** | How many implementations must be edited for a deadline change? | Tests/UI/docs still have legitimate reasons to change |
| **Filtered co-change / Jaccard** | Do locations often change together for the same topic? | Correlation does not prove causation |
| **Missed-caller bug count** | Did any path still use an old rule after release? | Absence of reports does not prove absence of bugs |
| **Review time for policy changes** | Can reviewers locate all side effects? | Also depends on team size and process |
| **Boundary-condition tests** | 24h, 24h+1ms, invalid status, error precedence | High coverage does not guarantee all contracts are right |
| **Functions reading implicit current time** | Clock coupling easily creates divergent behavior | Not every `Date.now()` call is problematic |
| **Policy dependency count** | Does the policy pull in auth/DB/events? | Legitimate dependencies may still exist |
| **External-repo consumers** | API migration risk when changing functions | Having no internal callers does not mean a public contract is safe |
| **Active rule versions** | Do historical orders require different policies? | Multiple versions may be a legitimate requirement |

### How to compare responsibly

A useful summary:

> "Before: three sites A/B/C independently calculated the same cancellation deadline; two historical bugs came from one site not being updated. After: one authoritative policy, A/B/C consume results via adapters; boundary/worker/API tests pass. UI, tests, and docs still update when contracts change."

An **insufficient** summary:

> "Before touched 12 files; after touched 3 files, so it is definitely better."

Total file count is a coarse metric easily skewed by test organization, formatters, and commit practices. State **which responsibilities were consolidated** and **which contracts remain accurate**.

## 15. Practice exercises

### Exercise A — Classifying a multi-file commit

A PR adds the `PAID` status to orders, modifying the database schema, API, UI, domain logic, and tests. Based solely on the PR touching five layers, should it be labeled Shotgun Surgery?

*Hint:* No. This may be a legitimate cross-layer contract change. Check whether **each layer is making the same business decision** or simply fulfilling its own responsibility.

### Exercise B — Finding clues in history

Three commits changing the cancellation deadline all modified the same `now - placedAt <= window` expression in the web API, support tool, and worker. What evidence is this, and what must be done before consolidating?

*Hint:* Strong hypothesis of **a dispersed rule**. Read the diffs, check override permissions, historical data, and tests before assigning a shared owner.

### Exercise C — High co-change that is not a smell

A `generated-client.ts` file appears in almost every API-change commit alongside schema files. Jaccard is very high. Why should you not immediately conclude Shotgun Surgery?

*Hint:* The client may be **generated from the schema**, which is normal. Identify the authoritative source, generated files, and the codegen pipeline.

### Exercise D — Two differently worded expressions with the same meaning

`canAutoCancel` returns `elapsed <= window`, while Customer API throws when `elapsed > window`. What might an exact-string search tool miss?

*Hint:* The same invariant written in two forms. Use deadline-change history, tests, and semantics to verify rather than searching literals alone.

### Exercise E — Different rules per channel

An internal document allows admins to cancel late with special permission and a mandatory audit reason. Should admins and self-service customers be forced through the exact same Boolean policy?

*Hint:* No. Share standard conditions if appropriate; handle overrides with a separate policy/use case that has its own contract, permission checks, and auditing. One function with `skipAllChecks` can be dangerous.

### Exercise F — The exact 24-hour mark

A policy-centralizing PR changes `elapsed > 24h` to `elapsed >= 24h`. Tests checking 1 hour and 48 hours both pass. Why is there still a regression?

*Hint:* Exactly 24 hours used to be valid and is now rejected. Add `atCutoffMs` and `atCutoffMs + 1` tests with a fixed Clock.

### Exercise G — Worker selects from a stale snapshot

The worker uses the shared policy to select eligible orders, yet before writing `CANCELLED`, another request transitions the order to `SHIPPED`. Does centralizing the policy guarantee safety by itself?

*Hint:* No. Revalidate against current state and guard writes with transactions/optimistic locking/conditional updates; test concurrency against real storage.

### Exercise H — History has only one giant commit

The repo squashed the entire development phase into a single commit. What can co-change tell you?

*Hint:* Very little. Note the history limitation and inspect current code, callers, tests, architecture, and PRs/tickets if available. Never fabricate a "previously edited together" commit trail.

### Exercise I — Inheritance and ownership

A reviewer suggests putting `assertStandardCancellation` into a base controller so both the web API and support API inherit it. Does this solve the root of Shotgun Surgery?

*Hint:* It may reduce immediate duplication, yet introduces coupling through inheritance and does not help the worker use the policy. Consider a small domain method/policy via **composition**, keeping auth/HTTP responsibilities in controllers.

### Exercise J — Rules appearing in tests and documentation

After refactoring, every deadline change requires updating one policy, several regression tests, help articles, and UI notices. Can this still be called Shotgun Surgery?

*Hint:* Not based on file count alone. Centralizing the policy reduced **decision sources**, while updating tests/docs/communication is a legitimate responsibility of a contract change.

### Exercise K — Historical data by effective date

Last year orders were placed under a 48-hour window; now it is 24 hours. When restoring an old order, the new policy expires it earlier than promised to the customer. What does code-change history suggest?

*Hint:* A policy commit may be a change with an **effective date/version**, not necessarily retroactive. Clarify the historical contract, snapshots, or policy versions instead of merging into one constant applied to all orders.

### Exercise L — Wrong-target metrics

A team sets a KPI: "after refactoring, each commit may edit at most 2 files." What could happen?

*Hint:* Developers may skip tests/docs or split PRs artificially. Measure **number of rule sources and missed-update bugs**, rather than treating total file count as an absolute target.

### Investigation worksheet from Git history to refactoring

```text
Business change:          Change standard cancellation window / fix boundary
History source:           Commits + PRs/tickets + diffs (not filenames alone)
Simulated evidence:       8f31a21, 2be0d64, 6cd91af
Same-decision sites:      Customer API, Support self-service, Worker
Legitimate update sites:  UI, tests, docs, API contract
Filtered noise:           Formatters, renames, generated files, unrelated migrations
Shared rule:              PLACED and elapsed <= cancellation window
Boundary:                 Exactly 24h valid; 24h+1ms invalid
Errors to preserve:       WRONG_STATUS before WINDOW_EXPIRED
Exceptions to separate:   Admin override, historical policy versions
Proposed owner:           Standard cancellation domain policy
Solution:                 Decision result + adapters at each caller
Keep out of policy:       Auth, HTTP status, DB, event bus, transactions
Tests:                    API/worker contracts, clock boundary, I/O trace
Additional checks:        Concurrency, outbox, tenant, API compatibility
Before/after metrics:     Policy decision sites, missed-update bugs, co-change
Evidence limits:          History may be missing/squashed; no personal blame
Done criteria:            Single decision source, callers honor contracts
```

## Summary

**Use change history to locate dispersed rules, not to conclude that every multi-file commit has Shotgun Surgery.** Start from **one meaningful reason to change**, locate commits/PRs and inspect method-level diffs, build a **commit × decision-site** matrix, and filter noise from formatters, codegen, migrations, and legitimate multi-layer changes. Only when **semantics, ownership, and contracts** confirm a decision is implemented redundantly should you centralize it in a suitable policy/domain method while preserving channel-specific adapters. Use **boundary, error, caller, I/O-ordering, and integration tests** to ensure behavior does not silently regress. Co-change, Jaccard, churn, and edited-file counts guide investigation, yet never replace domain understanding. The goal is **fewer duplicated decision sources, lower risk of missed updates, and clearer responsibilities**, not merely smaller commits.
