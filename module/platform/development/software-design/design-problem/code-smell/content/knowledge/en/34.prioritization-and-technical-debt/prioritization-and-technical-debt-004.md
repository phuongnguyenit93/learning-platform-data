# Distinguishing Valuable Improvements from Cosmetic Code Polishing

> **Chapter:** Prioritization and Technical Debt  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks around responsibility and maintainability; verify with context, tests, and metrics, then choose appropriate refactoring techniques instead of making mechanical fixes.

A piece of code may look unattractive yet still meet current needs reliably. Another piece may look tidy, sport pretty class names, and have fewer lines yet cause bugs whenever policy changes. Therefore, **not all refactorings carry equal value**. A worthwhile improvement is a change that reduces risk, lowers the cost of change, improves testability, or paves the way for a specific product goal. Cosmetic polishing changes appearance without evidence that users, the engineering team, or the system benefit.

Code smells are signals to investigate, not orders to fix. A Long Method may make a rule hard to test; Duplicate Code may cause a policy to be updated inconsistently in one place; a Large Class may accumulate multiple reasons to change. Yet a long method, a small duplication, or a class with many fields is not by itself enough to conclude immediate refactoring is needed.

A good refactoring decision starts from an **observable problem**: changes take long because multiple copies must be edited, bugs repeat due to inconsistent policies, tests must boot a full database to check one calculation, or an upcoming feature forces edits across multiple layers. We weigh expected value against cost, risk, and uncertainty, then choose the smallest change sufficient to solve the problem.

This lesson explains how to prioritize code improvements based on evidence, evaluate technical debt via the "interest" paid on subsequent changes, distinguish goal-driven refactoring from purely aesthetic cleanup, and verify whether an improvement produces real outcomes.

After this lesson, you will be able to:

- Distinguish code smells, technical debt, functional bugs, and style preferences.
- Identify refactoring value through change friction, defect risk, testability, operations, and product needs.
- Estimate the "principal" and "interest" of technical debt with suitable evidence.
- Compare benefit, cost, risk, uncertainty, and cost of delay.
- Choose what to do now, alongside a feature, record for revisit, or deliberately leave unrefactored.
- Prioritize by impact and changeability rather than merely counting smells, lines of code, or complexity scores.
- Plan small refactorings with clear tests, scope, and completion criteria.
- Record technical debt in the backlog with owners, triggers, risks, and revisit conditions.
- Evaluate post-refactoring outcomes using change time, defect count, change amplification, and test reliability.
- Avoid metric gaming, sprawling cleanups, and evidence-free rewrites.

## 1. What Is Valuable Refactoring?

Refactoring is changing the internal structure of code while preserving observable behavior according to a defined contract. The value of refactoring lies in its **impact on work and risk**, not in making code look more modern.

A valuable refactoring typically serves one or more goals:

- **Reducing defect risk:** a critical policy is no longer duplicated across multiple places.
- **Lowering cost of change:** a requirement only needs editing in the proper owner rather than hunting through and updating multiple modules.
- **Improving testability:** business rules can be verified without starting a database or network.
- **Reducing coupling:** ORM, API, or SDK changes no longer force domain code to change.
- **Clarifying responsibilities:** callers know where policy is decided versus where data is merely mapped.
- **Improving operations:** fewer resource leaks, faulty retries, timeouts, or hard-to-trace errors.
- **Unblocking a concrete feature:** architecture is adjusted just enough so a defined requirement can ship safely.
- **Lowering comprehension and review cost:** maintainers locate rules, invariants, and tests faster.

### 1.1. What Is Cosmetic Polishing by Preference?

A change may be mere preference if the primary justification sounds like:

- "I prefer this class to be shorter."
- "This variable name doesn't match how I usually name things."
- "We could switch to a newer pattern so it looks modern."
- "This block could use an interface."
- "The tool flagged complexity above threshold, so we have to split it right now."
- "I want the whole directory to share one style even though no concrete problem exists."

Those opinions are not automatically wrong. Naming, formatting, and consistency can reduce reading cost. Yet they belong within **shared team conventions and practical impact**. Do not turn personal preference into broad, high-risk refactoring without verification criteria.

### 1.2. Appearance Improvements Can Still Create Value

Do not assume "cosmetic" means useless. A consistent naming convention reduces misunderstandings; an automated formatter cuts review arguments; extracting a complex expression into a named function can make invariants visible.

The dividing line is a **link to an explainable benefit**:

| Change | Purely Cosmetic When | Valuable When |
| --- | --- | --- |
| Rename method | Merely reflects naming taste | Old name hides behavior or misleads callers |
| Format code | Creates large unnecessary diffs | Automated formatting lets reviews focus on logic |
| Extract Function | Splits a few lines solely to shrink line count | Names a business decision or creates a test seam |
| Introduce Interface | Adds an abstraction for every class | Isolates an external dependency or protects an owned contract |
| Reduce complexity | Only makes a metric look prettier | Clarifies policy branches and cuts boundary bugs |
| Remove duplicate | Merges any syntactically similar blocks | Unifies the same rule that frequently drifts when edited |
| Adopt a new pattern | Chosen because the pattern is popular | Solves an observed variation or lifecycle problem |

## 2. Code Smells Are Not Automatically Technical Debt

A code smell is a signal suggesting structure might cause difficulty. Technical debt is **future cost or risk arising from an engineering decision**. The two concepts relate, yet are not synonymous.

- A Long Method is not necessarily debt if it is stable, has a clear contract, and does not impede change.
- Duplicate Code can be debt if the same policy must be updated in multiple places and has already caused defects.
- A framework dependency inside domain code may not cause bugs today yet increases technology-swap or test cost.
- A temporary shortcut can be intentional debt if the team understands the trade-off, sets an owner, and defines a repayment trigger.
- An active bug is a quality issue requiring resolution; do not merely drop it into a "technical debt" backlog to defer it.

### 2.1. Distinguishing Types of Work

| Type | Core Question | Example | How to Handle |
| --- | --- | --- | --- |
| **Bug/incident** | Does behavior violate the current contract? | Two policy copies return different results | Fix bug and test; optionally refactor to prevent recurrence |
| **Feature work** | What new behavior is required? | Add a payment method | Build to contract and control risk |
| **Targeted refactoring** | Which goal does current structure obstruct? | Extract policy to add a rule safely | Tie to a feature, defect, or change cost |
| **Technical debt** | What cost/risk does the current decision add? | ORM model leaking into domain | Record, prioritize, and repay on trigger |
| **Cosmetic cleanup** | What practical benefit does the change bring? | Renaming many variables by taste | Follow conventions in small scope if benefit is clear |
| **Tech upgrade** | What do support, security, or compatibility require? | End-of-life runtime | Prioritize by security, operations, and deadline |

### 2.2. "Debt" Does Not Mean All Old Code Must Change

An older module can be stable, rarely changed, and well tested. A brand-new module may already suffer tight coupling from a flawed initial design. Code age is not a measure of technical debt.

More useful questions:

- Are requirements slowed or harder to deliver because of this structure?
- Have bugs occurred due to inconsistent copies?
- How many places must be edited for each change?
- Do tests require unnecessary infrastructure dependencies?
- Do small edits cause regressions in unrelated areas?
- Are dependencies or components end-of-life, creating security/operational risks?

## 3. Understanding "Principal" and "Interest" of Technical Debt

The technical debt metaphor usually has two parts:

- **Principal:** the effort and risk needed to fix the current structure.
- **Interest:** the extra cost paid every time the team continues working on that structure.

For example, a fee-calculation policy is duplicated across four modules. Principal is verifying semantics, writing tests, creating a shared policy, and migrating callers. Interest is the time spent on each change finding four copies, reviewing four diffs, testing four flows, and handling the risk of missing one copy.

### 3.1. How Technical Interest Manifests

| Form of "Interest" | Observable Evidence |
| --- | --- |
| **Change amplification** | One change requires editing many indirectly related files/modules |
| **Rework** | PRs need revisions due to misunderstanding structure or missing callers |
| **Regression risk** | Defects appear elsewhere after a local change |
| **Testing cost** | Unit tests must start DB/network to check a pure policy |
| **Review cost** | Reviewers spend time tracing hidden dependencies and state |
| **Incident cost** | Recurring outages due to inconsistent config, retries, or policies |
| **Onboarding cost** | Newcomers must ask multiple people where rules live |
| **Operational cost** | Slow builds, brittle deploys, resource leaks, or poor observability |
| **Opportunity cost** | Important features wait because structure must be untangled first |

Not every cost can be measured accurately in hours or money. Start with occurrence counts, severity, and concrete examples. Avoid fabricating false precision from sparse data.

### 3.2. When Does Paying Down Debt Pay Off?

Repaying debt usually creates value when:

- An upcoming feature touches the exact area carrying debt.
- A bug has recurred because of the current structure.
- Security, data, or operational risk exceeds acceptable thresholds.
- Cost per change is rising, evidenced across multiple PRs.
- Tests cannot protect behavior at the required feedback speed.
- A dependency is nearing end-of-life or incompatibility.

You can defer when code rarely changes, carries no critical risks, has high fix cost, and no goal needs to touch it. Recording the decision and revisit trigger prevents deferral from turning into neglect.

## 4. A Framework for Evaluating Refactoring Value

Before bringing a smell into a sprint, write a structured problem statement:

> When **[change or situation]**, **[current structure]** causes **[observable cost/risk]**, leading to **[impact]**. The planned refactoring changes **[what]** to improve **[verifiable outcome]**.

Example:

> When changing the order-cancellation deadline, the team must update three policy copies and once missed the worker. Extracting the policy into a tested domain function reduces eligibility decision points to one, while keeping API and worker response handling separate.

This statement can be tested. "This class isn't clean" specifies neither the problem nor the outcome.

### 4.1. Six Evaluation Lenses

| Lens | Question |
| --- | --- |
| **Impact** | If left unfixed, who or what is affected? |
| **Likelihood** | How often does the problematic situation happen? |
| **Change friction** | How many extra steps does the structure add to a concrete change? |
| **Cost to fix** | How much effort, testing, and coordination is needed? |
| **Risk of refactor** | Which contracts or side effects could break? |
| **Confidence** | How solid are current evidence and tests? |

You do not need numeric scores for every criterion. Low/medium/high ratings with supporting evidence work well. For large changes, split unknowns into a short discovery spike before committing.

### 4.2. Impact and Likelihood

A smell may occur rarely yet carry severe consequences. For example, an authorization path runs infrequently, yet if wrong can allow unauthorized access. Conversely, a formatting helper called millions of times that only slows code review by seconds is unlikely to be top priority.

Risk evaluation should weigh:

- Severity of consequences.
- Likelihood under real-world conditions.
- Detectability before users are impacted.
- Blast radius across users/data/systems.
- Ability to roll back or recover.

### 4.3. Cost of Delay

A refactoring can gain value by unblocking a feature or lowering risk before a deadline. Ask: **if we wait one more cycle, what becomes more expensive?**

- Upcoming changes continuing to update multiple copies.
- A dependency reaching end-of-life on a fixed date.
- A migration altering many modules while boundaries remain blurry.
- A recurring incident.
- A feature blocked because tests cannot isolate policy.

If no event or change is approaching and the code is stable, cost of delay may be low. Do not prioritize solely because a smell has existed for a long time.

## 5. Decision Example: Same Smell, Different Value

Suppose two classes are both around 180 lines long with many branches.

### Situation A — Long Method in the Payment Flow

- The method mixes eligibility, authorization, capture, retry, and audit logging.
- A recent incident happened due to an accidental retry after provider capture.
- Tests must call the sandbox SDK to verify pure conditions.
- A new provider is coming soon.
- The team spends long review cycles on every edit.

This is a high-priority candidate due to **financial and side-effect risk**, upcoming changes, and evidence of cost. Extract pure policy, provider adapter, and orchestration; no need to rewrite the entire payment module.

### Situation B — Long Method in a Rarely Changed Internal Report

- The method is long, yet runs only monthly.
- Logic is stable, has integration tests, and has zero incidents.
- No new feature touches the module.
- Refactoring requires changing multiple output formats and risks breaking historical reports.

Record it, yet do not prioritize now. Next time a new report is added, evaluate refactoring just the touched part. **Equal line counts do not mean equal remediation value.**

## 6. Illustrative Priority Table

The table below supports discussion rather than acting as a universal formula:

| Candidate | Evidence | Impact If Left As-Is | Cost/Risk to Fix | Illustrative Decision |
| --- | --- | --- | --- | --- |
| Order cancellation policy copied in API and worker | One policy mismatch, two edits in recent PRs, new feature needs deadline change | High | Medium, boundary testable | Prioritize with feature |
| Domain imports ORM-generated model | Schema edits break domain and use-case compilation | Medium to high, depends on schema churn | Medium/high due to many callers | Extract adapters per use case |
| Slightly long address-name formatting helper | No bugs, rare edits, readable | Low | Low, yet unlocks no goal | Defer or keep as-is |
| End-of-life runtime dependency | EOL notice published, disclosed vulnerabilities | High, clear deadline | High, requires migration | Plan and prioritize |
| Test fixtures repeating a few lines | Does not hurt readability, independent tests | Low | Wrong abstraction may hurt test readability | Refactoring optional |

### 6.1. Grouping by Decision Type

- **Do now:** critical risk, recurring incidents, security/operational deadlines, or feature blocker.
- **Do with feature:** structure impedes an active requirement; refactoring narrows to the changed area.
- **Backlog with trigger:** evidence exists, yet repayment cost is unjustified right now.
- **Do not do:** no clear benefit, abstraction raises coupling, or code already fits current needs.

"Do not do" is a valid engineering decision when backed by rationale and revisited if context shifts.

## 7. Evaluating a Cosmetic Cleanup Proposal

Before accepting a broad cleanup PR, ask the author to clarify:

1. What problem is being solved?
2. Are there concrete examples of bugs, slow changes, hard tests, or misunderstandings?
3. Which files actually need changes to solve the problem?
4. Is there a smaller change delivering the same benefit?
5. Which observable behavior must remain unchanged?
6. Which tests protect that behavior?
7. After refactoring, what does the team expect to become easier?
8. What are the risks and rollback plan?

### 7.1. Example: Renaming Across an Entire Module

A PR renames hundreds of variables from `data` to specific names. If current names cause confusion at key spots, targeted renaming makes sense. Renaming everything just because the author dislikes `data`, however, can:

- Produce huge diffs that obscure logic reviews.
- Cause merge conflicts.
- Make `blame`/history harder to trace.
- Neither alter contracts nor reduce defects.
- Increase risk of accidental edits at call sites.

Better practice is renaming misleading symbols within the scope already being edited, keeping diffs small, and stating concrete readability gains.

### 7.2. Example: Extracting an Interface for Every Class

A team wants interfaces for every class to make them "easy to mock." The result is single-implementation interfaces that protect no real boundary and must always change in lockstep with their class.

If a dependency has side effects or sits at a boundary, an abstraction can help. If a pure function just adds two numbers, testing it directly is simpler. **Mockability is not an independent goal**; tests should verify real contracts with minimal indirection.

### 7.3. Example: Cutting Complexity via Mechanical Splitting

Splitting one switch into ten one-line methods can lengthen the call graph without making decisions easier to follow. Extraction should name a concept, policy, or meaningful step. If a new method merely forwards arguments, question whether the abstraction earns its keep.

## 8. Example of Valuable Refactoring: Consolidating a Duplicated Cancellation Policy

Suppose a system allows order cancellation within 24 hours of creation. Both API and worker have separate check implementations. The API uses `<=`, while the worker uses `<`, so right at the 24-hour mark they disagree.

### 8.1. Illustrative Contract

- The cancellation window is 24 hours from `createdAtEpochMs`.
- An order may only be cancelled if status is `PENDING`.
- At the exact expiration timestamp, cancellation is no longer valid.
- Current time is passed in explicitly rather than reading the system clock inside the policy.
- API maps the decision to an HTTP response.
- Worker maps the decision to skip/retry.
- The example omits timezones by using epoch milliseconds; real systems must standardize precision and clock sources.

### 8.2. Before Refactoring: Two Copies with Different Boundary Conditions

```ts
type Order = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  createdAtEpochMs: number;
}>;

function canCancelFromApi(
  order: Order,
  nowEpochMs: number
): boolean {
  const ageMs = nowEpochMs - order.createdAtEpochMs;
  return order.status === "PENDING"
    && ageMs <= 24 * 60 * 60 * 1000;
}

function canCancelFromWorker(
  order: Order,
  nowEpochMs: number
): boolean {
  const ageMs = nowEpochMs - order.createdAtEpochMs;
  return order.status === "PENDING"
    && ageMs < 24 * 60 * 60 * 1000;
}
```

Both snippets look nearly identical yet differ at the boundary. Looking only at code style, a reviewer might view them as equivalent styles. A test right at the 24-hour mark reveals policy inconsistency.

### 8.3. Test Exposing the Bug Before Refactoring

```ts
import { describe, expect, it } from "vitest";

const createdAt = 1_000_000;
const deadline = 24 * 60 * 60 * 1000;

const pendingOrder: Order = {
  id: "ORD-1",
  status: "PENDING",
  createdAtEpochMs: createdAt
};

describe("cancellation policy before refactor", () => {
  it("reveals inconsistent decision at exact deadline", () => {
    const now = createdAt + deadline;

    expect(canCancelFromApi(pendingOrder, now)).toBe(true);
    expect(canCancelFromWorker(pendingOrder, now)).toBe(false);
  });
});
```

This test documents the inconsistency, not the final desired behavior. The product/domain owner must confirm the authoritative contract. In this example, the stated contract is **expired at the exact deadline**, so the API is wrong.

### 8.4. After Refactoring: One Pure Policy with Explainable Outcomes

```ts
type CancellationDecision =
  | { allowed: true }
  | {
      allowed: false;
      reason: "ORDER_NOT_PENDING" | "CANCELLATION_WINDOW_EXPIRED";
    };

const CANCELLATION_WINDOW_MS = 24 * 60 * 60 * 1000;

function evaluateCancellation(
  order: Order,
  nowEpochMs: number
): CancellationDecision {
  if (order.status !== "PENDING") {
    return { allowed: false, reason: "ORDER_NOT_PENDING" };
  }

  if (!Number.isSafeInteger(nowEpochMs)
      || !Number.isSafeInteger(order.createdAtEpochMs)
      || nowEpochMs < order.createdAtEpochMs) {
    throw new Error("Invalid cancellation time");
  }

  const deadline = order.createdAtEpochMs + CANCELLATION_WINDOW_MS;
  if (!Number.isSafeInteger(deadline)) {
    throw new Error("Invalid cancellation time");
  }

  if (nowEpochMs >= deadline) {
    return {
      allowed: false,
      reason: "CANCELLATION_WINDOW_EXPIRED"
    };
  }

  return { allowed: true };
}
```

The policy accepts explicit time, avoids calling the clock, and performs no I/O. It returns a `reason` so callers decide how to respond according to their own contracts. Returning reasons also makes tests and logs explainable.

### 8.5. Callers Keep Their Own Communication Responsibilities

```ts
function toHttpCancellationResponse(
  decision: CancellationDecision
): { status: number; body: unknown } {
  if (decision.allowed) {
    return { status: 200, body: { cancelled: true } };
  }

  if (decision.reason === "ORDER_NOT_PENDING") {
    return { status: 409, body: { code: "ORDER_NOT_CANCELLABLE" } };
  }

  return { status: 409, body: { code: "CANCELLATION_WINDOW_EXPIRED" } };
}

function shouldWorkerCancel(
  decision: CancellationDecision
): boolean {
  return decision.allowed;
}
```

API and worker still handle results differently. What is shared is the **business decision**, not HTTP status codes or worker workflows.

### 8.6. Contract Tests After Refactoring

```ts
describe("evaluateCancellation", () => {
  it("allows cancellation before the 24-hour deadline", () => {
    expect(evaluateCancellation(
      pendingOrder,
      createdAt + deadline - 1
    )).toEqual({ allowed: true });
  });

  it("rejects cancellation at the exact deadline", () => {
    expect(evaluateCancellation(
      pendingOrder,
      createdAt + deadline
    )).toEqual({
      allowed: false,
      reason: "CANCELLATION_WINDOW_EXPIRED"
    });
  });

  it("rejects cancellation after the deadline", () => {
    expect(evaluateCancellation(
      pendingOrder,
      createdAt + deadline + 1
    )).toEqual({
      allowed: false,
      reason: "CANCELLATION_WINDOW_EXPIRED"
    });
  });

  it("rejects an order that is no longer pending", () => {
    expect(evaluateCancellation(
      { ...pendingOrder, status: "PAID" },
      createdAt + 1000
    )).toEqual({
      allowed: false,
      reason: "ORDER_NOT_PENDING"
    });
  });

  it("rejects invalid or backwards time", () => {
    expect(() => evaluateCancellation(
      pendingOrder,
      Number.NaN
    )).toThrow("Invalid cancellation time");

    expect(() => evaluateCancellation(
      pendingOrder,
      createdAt - 1
    )).toThrow("Invalid cancellation time");
  });
});
```

### 8.7. Why Is This Refactoring Valuable?

- There is concrete evidence of a duplicated policy and a boundary discrepancy causing a bug.
- There is an explicit business contract confirmed by the owner.
- Two callers need the same decision yet keep separate outputs/communication.
- Pure policy tests run fast without API or worker runtimes.
- Features changing the cancellation window edit only one policy and its tests.
- Blast radius can be controlled by migrating callers one at a time.

This refactoring is valuable because it lowers risk and change amplification—not merely because it cuts line count.

## 9. Verifying Benefits Before and After Implementation

A proposal should define a **baseline** before refactoring and how outcomes will be measured afterward.

### 9.1. Choosing an Appropriate Baseline

| Goal | Possible Baseline |
| --- | --- |
| Reduce policy locations | Number of implementations deciding the same rule |
| Reduce change amplification | Files/modules edited per change of the same type |
| Reduce copy-drift bugs | Related bugs/incidents in the prior period |
| Improve testability | Dependencies required to boot, test runtime, stability |
| Shorten review time | Review duration and rounds for comparable changes |
| Lower operational risk | Retries, timeouts, resource leaks, or rollbacks |
| Clarify ownership | Places holding decisions and published contracts |

Define the time window and comparison sample. If a module changes only once per quarter, you cannot conclude review time fell sustainably from a single PR.

### 9.2. What to Measure After Refactoring?

- Did the number of policy decision points drop as intended?
- Do callers still recompute the same rule?
- Do new tests protect boundary and error cases?
- Do subsequent changes touch fewer files/callers?
- Did new abstractions make the dependency graph more complex?
- Did mapping or transaction boundaries introduce new bugs?
- Do reviewers understand owners and contracts faster?

If the original goal was cutting change amplification yet the number of edited modules stayed flat, revisit the abstraction or measurement. **Do not declare success simply because the PR merged.**

### 9.3. Avoid Context-Free Metric Targets

Targets like "cut complexity by 20%," "drive duplication to 0%," or "keep every class under 100 lines" push teams to optimize numbers instead of quality. Warning thresholds help locate candidates; they do not replace review.

## 10. Estimating Effort, Risk, and Uncertainty

Refactoring estimates go beyond edited file counts. Account for understanding contracts, building tests, migrating callers, rollout, and compatibility.

### 10.1. Cost Components

- **Discovery:** locating owners, callers, side effects, history, and current behavior.
- **Safety net:** writing characterization/contract tests and preparing fixtures.
- **Implementation:** structural changes, abstractions, data mapping.
- **Migration:** migrating callers, schemas, or persisted state.
- **Validation:** integration, end-to-end, performance, and security checks.
- **Rollout:** feature flags, compatibility, canary, monitoring, or rollback.
- **Coordination:** aligning with module owners, API consumers, or operations.

A small refactoring in line count can still take heavy effort if it touches public APIs or persisted data.

### 10.2. Assessing Refactoring Risk

| Risk | Verification Question |
| --- | --- |
| Behavior drift | Could outputs, rounding, errors, or ordering change? |
| Compatibility | Will existing callers keep working? |
| Data migration | Does persisted data need format updates? |
| Concurrency | Do state, transactions, or locking change? |
| Security | Are authorization, tenant isolation, or secrets affected? |
| Performance | Are allocations, queries, or network calls added? |
| Observability | Are logs/metrics/traces lost or semantically altered? |
| Rollback | Can we revert to the prior version without data loss? |

### 10.3. Reduce Uncertainty Before Committing

If dependency usage is unclear, run a short discovery/spike:

- Search imports and callers.
- Read history and contracts.
- Run existing tests.
- Trace one representative flow.
- Confirm the owner.
- Prototype a small vertical slice.

Spikes need concrete questions and outputs. Do not let "research" run open-ended without stop criteria.

## 11. Using Priority Matrices and Scoring

Some teams use scoring to order backlogs. This works well when **criteria are defined and calibrated together**, yet scores are not absolute truth.

### 11.1. Qualitative Rating Scale

| Level | Impact | Evidence | Cost/Risk |
| --- | --- | --- | --- |
| Low | Minor inconvenience, few people affected | Isolated example, no defects | Small scope, unclear benefit |
| Medium | Slows one team or one flow | Multiple related PRs/tests/incidents | Several callers, needs regression tests |
| High | Affects data, security, money, availability, or critical features | Incidents, recurring defects, deadline, or clear policy | Wide blast radius, hard migration or rollback |

High impact does not automatically mean refactoring everything at once. Immediate mitigation followed by safe incremental slices may be needed.

### 11.2. Using Scores for Relative Comparison

You can tabulate:

- Value/impact.
- Likelihood.
- Change frequency.
- Cost of delay.
- Effort.
- Refactor risk.
- Confidence.

If the team scores items, agree on weights and state assumptions explicitly. For instance, a security risk may jump ahead despite large effort. **Never apply one formula blindly across every domain**, and never treat qualitative numbers as scientific probabilities.

### 11.3. RICE/WSJF and Limits When Applied to Technical Debt

Product prioritization frameworks such as RICE or WSJF highlight reach, impact, confidence, effort, or cost of delay. However, technical debt rarely measures user reach and benefit like user-facing features. A rare yet catastrophic risk should not drop to the bottom simply because probability is low or no incident has happened yet.

If used:
- Ensure security/data risks have dedicated gates.
- Record confidence and evidence sources.
- Avoid double-counting the same benefit across criteria.
- Review outcomes with owners rather than sorting blindly by score.
- Allow justified overrides and document decisions.

## 12. How Should Technical Debt Be Managed?

A useful technical debt backlog is not a list of "bad code." Each item should describe **current cost, future interest, trigger, and repayment criteria**.

### 12.1. Technical Debt Record Template

| Field | What to Record |
| --- | --- |
| Title | Specific problem, not just a smell name |
| Location/owner | Module, package, accountable team |
| Evidence | PRs, incidents, tests, metrics, or callers |
| Impact | Consequence if left as-is |
| Interest | Extra cost incurred per change |
| Principal/effort | Estimated effort to resolve |
| Risk | Behavior, compatibility, migration, security |
| Trigger | Feature, deadline, incident, or dependency change |
| Option | Fix now, do with feature, mitigate, keep as-is |
| Acceptance | Criteria proving the issue decreased |
| Review date | When to revisit if untouched |

### 12.2. Example of a Good Debt Item

**Title:** Consolidate order-cancellation policy currently implemented separately in API and worker.

- **Evidence:** Two implementations have different boundary conditions; tests reproduce divergence at the 24-hour mark.
- **Impact:** API and worker can make opposite decisions for the same order.
- **Interest:** Every cancellation-window edit must modify and verify two places.
- **Owner:** Order Domain team.
- **Trigger:** Planned cancellation-policy update on the current roadmap.
- **Effort:** Extract pure policy, write boundary tests, migrate two callers.
- **Risk:** Behavior difference at exact deadline; owner must confirm contract.
- **Acceptance:** Single policy decides eligibility; API and worker map the same result; boundary tests pass.

### 12.3. Example of a Weak Debt Item

> "Refactor OrderService because the class is too big and code isn't clean."

This item lacks evidence, owner, impact, trigger, and completion criteria. It can linger in the backlog forever because nobody knows when it matters.

## 13. Safe Ways to Pay Down Debt

### 13.1. Refactor Alongside a Feature

If a new feature must edit a smelly module, that is often the right moment to fix relevant structure. Restrict scope to **the path the feature needs**, add tests first, and avoid sprawling across the entire module.

### 13.2. Refactor in Vertical Slices

Instead of migrating the whole system at once, pick one caller/use case, route it through the new abstraction, test, and deploy. Then migrate the next caller.

### 13.3. Use Strangler or Adapters When Compatibility Is Needed

If an old API or module has many consumers, introduce the new boundary and migrate consumers gradually. Keep compatibility adapters during transition, monitor usage, and remove old paths once callers are gone.

### 13.4. Separate Bug Fixes from Refactoring When Behavior Is Wrong

If a duplicated block contains a bug, confirm the intended behavior first. You can:
- Write a test reproducing the bug.
- Fix the behavior.
- Refactor structure separately with protective tests.
- Or combine them if scope is small and reviewable.

Never silently change behavior inside a PR labeled "refactor" without calling it out clearly.

### 13.5. Keep As-Is When Repayment Cost Exceeds Expected Interest

Some small, stable duplicates belong to modules with different owners. Merging them can introduce shared dependencies and harder releases. Document the rationale for keeping them separate when appropriate; do not pay down debt merely to lower a metric.

## 14. Signs of Misguided Prioritization and Metric Gaming

### 14.1. Prioritizing by Easily Measured Numbers

Picking only smells with high line counts or complexity can miss security risks, small duplicated policies, or end-of-life dependencies. Easy-to-measure metrics do not equal big impact.

### 14.2. Refactoring Just to Boost Coverage

Raising coverage via trivial tests or heavy mocking may fail to protect real behavior. Measure **contracts, boundaries, and error paths**, not just lines executed.

### 14.3. Splitting Classes to Hit Line Limits

Turning one 300-line class into three 100-line classes does not automatically improve design. If all three share the same reasons to change and remain tightly coupled, class size looks better while coupling stays untouched.

### 14.4. Excluding Clones from Scanners

Adding unjustified exclusions to clean up a duplication dashboard is metric gaming. Legitimate exclusions require an owner, scope, rationale, and controls over generated sources.

### 14.5. Rewriting to Erase Debt

Rewrites bring high risk because historical behavior, edge cases, and undocumented contracts get lost. Choose rewrites only with strategic justification, migration plans, compatibility, and clear resourcing. Incremental slicing is usually safer.

### 14.6. Skipping Post-Refactoring Measurement

If the goal was cutting change time yet subsequent PRs go unmeasured, the team never knows whether the benefit materialized. Record baselines and revisit after several equivalent changes.

## 15. Decision Workflow for Whether to Refactor

```mermaid
flowchart TD
    A["Identify code smell or cleanup proposal"] --> B["State scenario causing cost/risk"]
    B --> C["Gather evidence: PRs, bugs, tests, metrics, callers"]
    C --> D{"Real issue or upcoming goal exists?"}
    D -- "No" --> E["Keep as-is or record revisit trigger"]
    D -- "Yes" --> F["Estimate impact, likelihood, and cost of delay"]
    F --> G["Estimate effort, blast radius, and refactor risk"]
    G --> H{"Expected benefit worth cost/risk?"}
    H -- "Unclear" --> I["Short spike to reduce uncertainty"]
    I --> F
    H -- "Not yet" --> E
    H -- "Yes" --> J["Write contract tests and bound small scope"]
    J --> K["Refactor in slices"]
    K --> L["Run tests, review diffs, and check side effects"]
    L --> M{"Improvement criteria met?"}
    M -- "No" --> N["Adjust or roll back"]
    N --> G
    M -- "Yes" --> O["Re-measure and update debt register"]
```

### Step 1 — Describe the Problem Instead of Naming a Smell

Do not start from "Large Class." Describe which change is hard, which bug occurred, or which feature is blocked.

### Step 2 — Gather Evidence

Inspect callers, tests, PR history, defects, metrics, and operations. Include counter-evidence: stable code, infrequent edits, or reasons to keep separate.

### Step 3 — Identify Owners and Contracts

Who owns the policy? Which inputs/outputs/errors/side effects must stay intact? Are consumers or persisted data affected?

### Step 4 — Consider Alternatives

You can fix a bug directly, add tests, add an adapter, migrate one call site, log debt, or do nothing. Refactoring is not the only option.

### Step 5 — Compare Value, Effort, Risk, and Uncertainty

Estimate qualitatively with supporting evidence. If information is missing, run a spike with concrete questions.

### Step 6 — Pick the Smallest Scope Delivering Value

Target one policy, one caller, or one boundary. Do not expand into module-wide cleanup unless it serves the goal.

### Step 7 — Lock Behavior with Tests

Test outputs, boundaries, errors, authorization, transactions, ordering, and side effects per contract. Use characterization tests when existing behavior must be understood first.

### Step 8 — Refactor and Review Incrementally

Keep diffs reviewable; run relevant tests; check import graphs and blast radius. Separate bug fixes from structural edits when it clarifies review.

### Step 9 — Measure Results

Compare against baseline: copy count, policy decision points, change time, test dependencies, defects, or operations. Note measurement limits.

### Step 10 — Update the Technical Debt Decision

Mark as repaid, partially reduced, intentionally accepted, or awaiting trigger. Record owner and review date.

## 16. Practice Exercises

### Exercise A — Long but Stable Method

A 220-line method has high complexity, yet has not changed in 18 months, has full tests, and has zero bugs. Should it be refactored immediately?

*Hint:* Evidence is not strong enough. Check readability, testability, and planned changes. You can keep it as-is and revisit when a feature touches it.

### Exercise B — Duplicated Policy Causing an Incident

An 8-line policy is copied across three workers. An incident occurred because one worker was not updated. How should it be prioritized?

*Hint:* High impact and evidence despite small line count. Confirm the contract, create an owned policy, test boundaries, and migrate callers one by one.

### Exercise C — Renaming Hundreds of Variables

A PR renames variables repo-wide because the author prefers different names. How can review risk be reduced?

*Hint:* Identify genuinely misleading names, bound scope, follow shared conventions, and avoid sweeping mechanical diffs. If purely preference, it is not required.

### Exercise D — Technical Debt Without a Trigger

A module uses the ORM directly in domain code, yet there is no plan to switch databases. Should it be decoupled right away?

*Hint:* Check testability, schema churn, security, and feature roadmap. Log a debt item with a concrete trigger if current benefit is insufficient; do not assume swapping ORMs is a guaranteed goal.

### Exercise E — End-of-Life Dependency

A library has an end-of-life notice and a vulnerability affecting the current version. Should it be grouped with cosmetic cleanups?

*Hint:* No. This is a security/operational risk with its own deadline and impact. Prioritize mitigation/upgrade per advisory, compatibility, and tests.

### Exercise F — Complexity Drops Yet Code Gets Harder to Understand

After refactoring, method complexity drops, yet there are 12 one-line helpers and heavy forwarding. Is it a success?

*Hint:* Do not rely on complexity alone. Check whether names express concepts, call graph clarity, cohesion, testability, and reviewability.

### Exercise G — Cleanup Inside a Feature

A new feature must modify high-churn Duplicate Code. Should cleanup share the same PR?

*Hint:* Yes, if refactoring directly supports the feature, scope is small, tests protect it, and the diff stays reviewable. Call out any behavior change explicitly.

### Exercise H — Clone Across Two Bounded Contexts

Two modules share similar code, yet have different owners and release cadences. Should a shared package be created?

*Hint:* Not automatically. Compare semantics, contracts, and dependency cost. Keeping them separate, sharing specifications/test vectors, or sharing only truly stable parts may work better.

### Exercise I — Backlog with 80 "Technical Debt" Items

No item has an owner or evidence. Where should the team start?

*Hint:* Triage by incidents, change friction, security, dependency deadlines, and feature roadmap. Rewrite priority items with impact, interest, triggers, and acceptance criteria; close or merge zero-value items.

### Exercise J — Priority Score for a Low-Probability Security Risk

A vulnerability has low exploitation likelihood yet severe consequences. A general scoring formula ranks it last. Should the team follow the score?

*Hint:* Never mechanically. Security/data risks require dedicated prioritization policies, threat models, and advisories. Document overrides and rationale.

### Exercise K — Refactoring Without Tests

A team wants to split a payment service without contract tests and without knowing provider retry semantics. What comes first?

*Hint:* Discovery and characterization tests; check idempotency, timeouts, partial success, and reconciliation. Run a spike before committing to a broad refactoring.

### Exercise L — Not Refactoring as a Decision

Formatting logic repeats in two places, each with its own locale/contract, zero bugs, and rare changes. Should a shared helper be extracted?

*Hint:* No, if the abstraction adds dependencies or blurs semantics. Record the reason for keeping them separate if someone might mechanically merge them later.

### Refactoring / Technical Debt Decision Card

```text
Proposal:                   Problem name and module
Trigger:                    Feature, incident, deadline, or planned change
Evidence:                   PRs, defects, tests, metrics, callers, owner
Behavior to preserve:       Inputs, outputs, errors, side effects, boundaries
Impact:                     Users, data, security, operations, delivery
Likelihood:                 Frequency and triggering conditions
Interest:                   Extra cost per change
Principal/effort:           Discovery, tests, implementation, migration
Refactor risk:              Compatibility, concurrency, performance, rollback
Confidence:                 High/medium/low and evidence sources
Option:                     Now / with feature / backlog trigger / keep
Smallest scope:             Policy, caller, adapter, or module
Tests/guardrails:           Contract, boundary, integration, architecture
Acceptance:                 Observable outcome after change
Review trigger:             Date, feature, or incident for revisit
Owner:                      Accountable person/team
```

## Key Takeaways

**Prioritize refactoring by observable problems and value, not by code-smell counts or personal taste.** Code becomes a priority only when its structure raises risk, cost of change, testing/operational cost, or blocks a specific goal. Evaluate **impact, likelihood, technical interest, principal cost, blast radius, uncertainty, and cost of delay**; treat metrics as supporting evidence rather than targets. When benefit is unclear, keep as-is, log a debt item with an owner and trigger, or run small discovery. When refactoring, lock behavior with tests, choose a small scope, migrate callers incrementally, and re-measure outcomes. An improvement is valuable when **a future change becomes safer, easier to understand, or less costly**, not merely when code looks prettier.
